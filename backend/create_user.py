import sys,getpass
from app import db,PH
if len(sys.argv)!=2: raise SystemExit('Usage: python create_user.py USERNAME')
p=getpass.getpass('Password: ')
if len(p)<12: raise SystemExit('Minimum 12 characters')
with db() as c: c.execute('INSERT INTO users(username,password_hash) VALUES(%s,%s)',(sys.argv[1],PH.hash(p)))
print('User created')
