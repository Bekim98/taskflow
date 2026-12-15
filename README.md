# TaskFlow

Multi-tenant project management backend (Jira/Trello-lite).

- Auth: PBKDF2 password hashing, HS256 JWT (stdlib implementation)
- Multi-tenancy: workspaces with role-based access (owner/admin/member/viewer)
- Projects, tasks, priorities, assignees
- Workflow state machine (todo -> in_progress -> review -> done, blocked)
- Kanban board, workspace stats, audit/activity log
- FastAPI REST API, SQLite with FK constraints + indexes
- Pytest suite, Dockerfile, GitHub Actions CI

```bash
pip install -r requirements.txt
pytest -q
uvicorn taskflow.api:app --reload   # /docs
```
