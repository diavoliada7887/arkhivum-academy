import os, json, secrets, hashlib, random
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from uuid import UUID
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, HTTPException, Request, Response, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT=Path(__file__).parent
DATA=json.loads((ROOT/'questions.json').read_text())
BANK=DATA['bank']
TERMS=DATA['terms']
PH=PasswordHasher()
def db():
    return psycopg.connect(os.environ['DATABASE_URL'],row_factory=dict_row)
@asynccontextmanager
async def lifespan(app):
    with db() as c:
        c.execute((ROOT/'schema.sql').read_text())
    yield
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

@app.middleware('http')
async def guard(req, call_next):
    if req.method not in ('GET','HEAD','OPTIONS'):
        if req.headers.get('origin') != os.environ['PUBLIC_ORIGIN']:
            return Response(status_code=403)
        if not req.headers.get('content-type','').startswith('application/json'):
            return Response(status_code=415)
    res=await call_next(req)
    res.headers['Cache-Control']='no-store'
    res.headers['X-Content-Type-Options']='nosniff'
    res.headers['X-Frame-Options']='DENY'
    return res

def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def user(req:Request):
    token=req.cookies.get('academy_session','')
    with db() as c:
        row=c.execute('SELECT users.id,username FROM sessions JOIN users ON users.id=sessions.user_id WHERE token=%s AND expires>now()', (digest(token),)).fetchone()
    if not row: raise HTTPException(401,'Требуется вход')
    return row

class Login(BaseModel):
    username:str=Field(max_length=80)
    password:str=Field(max_length=256)
@app.post('/api/login')
def login(body:Login,res:Response):
    with db() as c:
        row=c.execute('SELECT * FROM users WHERE username=%s',(body.username,)).fetchone()
        try:
            if not row or not PH.verify(row['password_hash'],body.password): raise HTTPException(401,'Неверный логин или пароль')
        except VerificationError: raise HTTPException(401,'Неверный логин или пароль')
        token=secrets.token_urlsafe(32)
        c.execute('DELETE FROM sessions WHERE expires<=now()')
        c.execute("INSERT INTO sessions VALUES(%s,%s,now()+interval '7 days')",(digest(token),row['id']))
    res.set_cookie('academy_session',token,httponly=True,secure=os.environ.get('COOKIE_SECURE','true')=='true',samesite='strict',max_age=604800)
    return {'username':row['username']}
@app.post('/api/logout')
def logout(req:Request,res:Response,u=Depends(user)):
    with db() as c: c.execute('DELETE FROM sessions WHERE token=%s',(digest(req.cookies['academy_session']),))
    res.delete_cookie('academy_session')
    return {'ok':True}
@app.get('/api/me')
def me(u=Depends(user)): return {'username':u['username']}
def question(j):
    if 0<=j<len(BANK): return BANK[j]
    if 10000<=j<10000+len(TERMS):
        t=TERMS[j-10000];return ['Терминология',t[0],t[0]+' — что это?',t[1],*[x[1] for x in TERMS if x[0]!=t[0]][:2],t[3]]
    raise HTTPException(404,'Вопрос не найден')
def attempts(u):
    with db() as c: return c.execute('SELECT question_id,answer,correct,elapsed_ms,created_at,event_id FROM attempts WHERE user_id=%s ORDER BY id',(u['id'],)).fetchall()
@app.get('/api/questions')
def questions(mode:str='blitz',topic:str='',u=Depends(user)):
    hist=attempts(u)
    ids=list(range(len(BANK))) if mode!='terms' else list(range(10000,10000+len(TERMS)))
    if topic: ids=[j for j in ids if question(j)[0]==topic]
    by={}
    for h in hist: by.setdefault(h['question_id'],[]).append(h)
    random.shuffle(ids)
    if mode=='errors': ids=[j for j in ids if j in by and not by[j][-1]['correct']]
    if mode=='commands': ids=[j for j in ids if question(j)[0]=='Команды Linux']
    if mode=='blitz':
        groups=[[],[],[],[]]
        for j in ids:
            a=by.get(j,[])
            k=1 if not a else 0 if not a[-1]['correct'] else 2 if datetime.now(timezone.utc)-a[-1]['created_at']>timedelta(days=7) else 3
            groups[k].append(j)
        groups[0].sort(key=lambda j:sum(not h['correct'] for h in by[j]),reverse=True)
        picked=[]
        for g,n in zip(groups,[8,6,4,2]): picked+=g[:n];del g[:n]
        rest=sum(groups,[]);random.shuffle(rest);ids=picked+rest[:20-len(picked)];random.shuffle(ids)
    out=[]
    for j in ids:
        q=question(j); options=q[3:6];random.shuffle(options)
        out.append(dict(id=j,topic=q[0],prompt=q[2],options=options,command=q[0]=='Команды Linux'))
    return out
class Answer(BaseModel):
    question_id:int
    answer:str=Field(max_length=2000)
    elapsed_ms:int=Field(ge=0,le=86400000)
    event_id:UUID
def normalize(s): return ' '.join(s.strip().split())
@app.post('/api/answer')
def answer(body:Answer,u=Depends(user)):
    q=question(body.question_id)
    correct=normalize(body.answer)==normalize(q[3])
    with db() as c:
        c.execute('INSERT INTO attempts(user_id,question_id,answer,correct,elapsed_ms,event_id) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(user_id,event_id) DO NOTHING',(u['id'],body.question_id,body.answer,correct,body.elapsed_ms,body.event_id))
        row=c.execute('SELECT question_id,answer,correct FROM attempts WHERE user_id=%s AND event_id=%s',(u['id'],body.event_id)).fetchone()
        if row['question_id']!=body.question_id or row['answer']!=body.answer: raise HTTPException(409,'Повтор идентификатора')
    return dict(correct=row['correct'],expected=q[3],explanation=q[6])
@app.get('/api/report')
def report(u=Depends(user)):
    out=[]
    for h in attempts(u):
        q=question(h['question_id']);out.append({**h,'topic':q[0],'question':q[2],'expected':q[3],'explanation':q[6]})
    with db() as c: legacy=c.execute('SELECT payload FROM legacy_imports WHERE user_id=%s',(u['id'],)).fetchone()
    return {'username':u['username'],'attempts':out,'legacy_archive':legacy['payload'] if legacy else None}
@app.post('/api/import')
async def import_old(req:Request,u=Depends(user)):
    raw=await req.body()
    if len(raw)>2000000: raise HTTPException(413,'Файл слишком большой')
    try: payload=json.loads(raw)
    except ValueError: raise HTTPException(400,'Некорректный JSON')
    if not isinstance(payload,dict): raise HTTPException(400,'Ожидается объект')
    with db() as c: c.execute('INSERT INTO legacy_imports VALUES(%s,%s) ON CONFLICT(user_id) DO NOTHING',(u['id'],Jsonb(payload)))
    return {'ok':True,'note':'Архив сохранён отдельно; не влияет на адаптивную выборку'}
@app.get('/api/health')
def health():
    with db() as c: c.execute('SELECT 1')
    return {'ok':True}
@app.get('/')
def home(): return FileResponse(ROOT/'web.html')
