# Plan Parser Backend

FastAPI backend for uploading and parsing architectural plans.

## Quick Start

```bash
cd apps/backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

## API Docs

Swagger UI: http://localhost:8000/docs

## Docker

```bash
docker build -t plan-parser-backend .
docker run -p 8000:8000 plan-parser-backend
```
