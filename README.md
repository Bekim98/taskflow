# TaskFlow

![CI](https://github.com/Bekim98/taskflow/actions/workflows/ci.yml/badge.svg)

Full-stack, multi-tenant project management app (Jira/Trello-lite) with real-time Kanban boards.


## Features
- JWT authentication with PBKDF2 password hashing (stdlib implementation)
- Workspaces with role-based access control (owner / admin / member / viewer)
- Projects, tasks, priorities and assignees
- Workflow state machine (todo, in_progress, blocked, review, done) that rejects invalid transitions
- Real-time board updates over WebSockets
- Workspace statistics and an audit/activity log
- Next.js + Tailwind frontend with drag & drop Kanban board

## Tech stack
- Backend: Python, FastAPI, WebSockets
- Database: PostgreSQL (SQLite for local tests), SQL migrations with a small custom runner
- Frontend: Next.js 14, TypeScript, Tailwind CSS
- Infra: Docker Compose, GitHub Actions CI (tests run against SQLite and PostgreSQL)

## Run with Docker
```bash
docker compose up --build
```
Frontend: http://localhost:3000 and API docs: http://localhost:8000/docs

## Run locally
```bash
pip install -r requirements.txt
pytest -q
uvicorn taskflow.api:app --reload
cd web && cp .env.example .env.local && npm install && npm run dev
```

## Architecture
- `taskflow/services.py` holds the business logic and knows nothing about HTTP or WebSockets.
- `taskflow/db.py` is a thin adapter that runs the same code on SQLite and PostgreSQL.
- `taskflow/hub.py` fans out board events to clients watching a project.
- `migrations/` contains versioned SQL per dialect.
