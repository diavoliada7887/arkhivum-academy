FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home academy
COPY backend/ .
USER academy
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
