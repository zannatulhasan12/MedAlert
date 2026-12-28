# MedAlert

AI-Powered Medicine and Pharmacy Management Platform.

## Tools

- Python 3.13, FastAPI, SQLAlchemy
- Node.js 26, React, TypeScript, Vite, Tailwind CSS
- PostgreSQL 19

## First-time setup (Windows PowerShell)

1. Create a PostgreSQL user `medalert_app` and a database `medalert` owned by it.
2. Copy `.env.example` to `.env` and put the real password in it. Never commit `.env`.
3. Install the packages:

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\frontend
npm.cmd install
```

## Run the app

Use two terminals, both starting in the project folder.

Backend, at http://127.0.0.1:8000/docs

```powershell
cd backend
.\.venv\Scripts\python.exe -m fastapi dev app/main.py
```

Frontend, at http://localhost:5173

```powershell
cd frontend
npm.cmd run dev
```

## Run the tests

Run `.\.venv\Scripts\python.exe -m pytest` in `backend` (PostgreSQL must be running)
and `npm.cmd test` in `frontend`.

## Progress

| Phase | Status |
|---|---|
| 1. Development environment and foundation | Implemented and tested |
| 2. System architecture and database design | Designed |
| 3. Authentication and user management | Implemented and tested |
| 4 to 14 | Planned |
