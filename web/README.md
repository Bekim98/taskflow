# TaskFlow Web

Next.js 14 (App Router) + TypeScript + Tailwind frontend for the TaskFlow API.

```bash
cp .env.example .env.local
npm install
npm run dev     # http://localhost:3000
```
Start the API first (`uvicorn taskflow.api:app --reload` on port 8000).

Features: auth, workspaces, projects, drag & drop Kanban, role-aware UI, progress stats.

Live updates: the board subscribes to `/ws/projects/{id}` and refreshes whenever anyone creates or moves a task.
