from .errors import Conflict, Forbidden, NotFound, TaskFlowError, Unauthorized
from .security import create_token, hash_password, verify_password

ROLE_RANK = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}
TRANSITIONS = {
    "todo": {"in_progress"},
    "in_progress": {"todo", "review", "blocked"},
    "blocked": {"in_progress"},
    "review": {"in_progress", "done"},
    "done": {"in_progress"},
}


class TaskFlow:
    def __init__(self, conn, secret: str, on_event=None) -> None:
        self.db, self.secret = conn, secret
        self.on_event = on_event

    def _emit(self, project: int, event: dict) -> None:
        if self.on_event:
            self.on_event(project, event)

    def can_view_project(self, user: int, project: int) -> bool:
        try:
            self._require(self._project_ws(project), user, "viewer")
            return True
        except TaskFlowError:
            return False

    # ---- auth
    def register(self, email: str, password: str) -> int:
        if len(password) < 8 or "@" not in email:
            raise TaskFlowError("invalid email or password too short")
        try:
            cur = self.db.execute("INSERT INTO users(email,password) VALUES(?,?)",
                                  (email.lower(), hash_password(password)))
        except self.db.IntegrityError:
            raise Conflict("email already registered")
        self.db.commit()
        return cur.lastrowid

    def login(self, email: str, password: str) -> str:
        row = self.db.execute("SELECT * FROM users WHERE email=?", (email.lower(),)).fetchone()
        if not row or not verify_password(password, row["password"]):
            raise Unauthorized("wrong credentials")
        return create_token(row["id"], self.secret)

    # ---- permissions
    def _role(self, ws: int, user: int) -> str:
        r = self.db.execute("SELECT role FROM members WHERE workspace_id=? AND user_id=?",
                            (ws, user)).fetchone()
        if not r:
            raise Forbidden("not a member of this workspace")
        return r["role"]

    def _require(self, ws: int, user: int, minimum: str) -> str:
        role = self._role(ws, user)
        if ROLE_RANK[role] < ROLE_RANK[minimum]:
            raise Forbidden(f"requires {minimum}")
        return role

    def _log(self, ws, user, action, detail=""):
        self.db.execute("INSERT INTO activity(workspace_id,user_id,action,detail) VALUES(?,?,?,?)",
                        (ws, user, action, detail))

    # ---- workspaces
    def create_workspace(self, user: int, name: str) -> int:
        cur = self.db.execute("INSERT INTO workspaces(name) VALUES(?)", (name,))
        ws = cur.lastrowid
        self.db.execute("INSERT INTO members VALUES(?,?, 'owner')", (ws, user))
        self._log(ws, user, "workspace.created", name)
        self.db.commit()
        return ws

    def add_member(self, actor: int, ws: int, email: str, role: str) -> None:
        self._require(ws, actor, "admin")
        if role not in ROLE_RANK or role == "owner":
            raise TaskFlowError("invalid role")
        u = self.db.execute("SELECT id FROM users WHERE email=?", (email.lower(),)).fetchone()
        if not u:
            raise NotFound("user not found")
        self.db.execute(
            "INSERT INTO members(workspace_id,user_id,role) VALUES(?,?,?) "
            "ON CONFLICT(workspace_id,user_id) DO UPDATE SET role=excluded.role",
            (ws, u["id"], role))
        self._log(ws, actor, "member.added", f"{email}:{role}")
        self.db.commit()

    # ---- projects / tasks
    def create_project(self, actor: int, ws: int, name: str) -> int:
        self._require(ws, actor, "admin")
        cur = self.db.execute("INSERT INTO projects(workspace_id,name) VALUES(?,?)", (ws, name))
        self._log(ws, actor, "project.created", name)
        self.db.commit()
        return cur.lastrowid

    def _project_ws(self, project: int) -> int:
        r = self.db.execute("SELECT workspace_id FROM projects WHERE id=?", (project,)).fetchone()
        if not r:
            raise NotFound("project not found")
        return r["workspace_id"]

    def _task(self, task: int):
        r = self.db.execute("""SELECT t.*, p.workspace_id FROM tasks t
                               JOIN projects p ON p.id=t.project_id WHERE t.id=?""", (task,)).fetchone()
        if not r:
            raise NotFound("task not found")
        return r

    def create_task(self, actor: int, project: int, title: str, priority: int = 2,
                    assignee: int | None = None) -> int:
        ws = self._project_ws(project)
        self._require(ws, actor, "member")
        if not 1 <= priority <= 4:
            raise TaskFlowError("priority must be 1-4")
        if assignee is not None:
            self._role(ws, assignee)
        cur = self.db.execute(
            "INSERT INTO tasks(project_id,title,priority,assignee_id) VALUES(?,?,?,?)",
            (project, title, priority, assignee))
        self._log(ws, actor, "task.created", title)
        self.db.commit()
        self._emit(project, {"type": "task.created", "task_id": cur.lastrowid, "by": actor})
        return cur.lastrowid

    def move_task(self, actor: int, task: int, new_status: str) -> None:
        t = self._task(task)
        self._require(t["workspace_id"], actor, "member")
        if new_status not in TRANSITIONS.get(t["status"], set()):
            raise Conflict(f"cannot move {t['status']} -> {new_status}")
        self.db.execute("UPDATE tasks SET status=? WHERE id=?", (new_status, task))
        self._log(t["workspace_id"], actor, "task.moved", f"{task}:{t['status']}->{new_status}")
        self.db.commit()
        self._emit(t["project_id"], {"type": "task.moved", "task_id": task,
                                     "from": t["status"], "to": new_status, "by": actor})

    def board(self, actor: int, project: int) -> dict[str, list[dict]]:
        self._require(self._project_ws(project), actor, "viewer")
        board = {s: [] for s in ("todo", "in_progress", "blocked", "review", "done")}
        rows = self.db.execute(
            "SELECT * FROM tasks WHERE project_id=? ORDER BY priority, id", (project,))
        for r in rows:
            board[r["status"]].append(dict(r))
        return board

    def stats(self, actor: int, ws: int) -> dict:
        self._require(ws, actor, "viewer")
        rows = self.db.execute("""SELECT t.status, COUNT(*) c FROM tasks t
            JOIN projects p ON p.id=t.project_id WHERE p.workspace_id=? GROUP BY t.status""", (ws,))
        counts = {r["status"]: r["c"] for r in rows}
        total = sum(counts.values())
        done = counts.get("done", 0)
        return {"by_status": counts, "total": total,
                "completion_rate": round(done / total, 3) if total else 0.0}

    def activity(self, actor: int, ws: int, limit: int = 50) -> list[dict]:
        self._require(ws, actor, "viewer")
        rows = self.db.execute(
            "SELECT * FROM activity WHERE workspace_id=? ORDER BY id DESC LIMIT ?", (ws, limit))
        return [dict(r) for r in rows]

    def list_workspaces(self, user: int) -> list[dict]:
        rows = self.db.execute("""SELECT w.id, w.name, m.role FROM workspaces w
            JOIN members m ON m.workspace_id=w.id WHERE m.user_id=? ORDER BY w.id""", (user,))
        return [dict(r) for r in rows]

    def list_projects(self, actor: int, ws: int) -> list[dict]:
        self._require(ws, actor, "viewer")
        rows = self.db.execute("SELECT id, name FROM projects WHERE workspace_id=? ORDER BY id", (ws,))
        return [dict(r) for r in rows]

    def list_members(self, actor: int, ws: int) -> list[dict]:
        self._require(ws, actor, "viewer")
        rows = self.db.execute("""SELECT u.id, u.email, m.role FROM members m
            JOIN users u ON u.id=m.user_id WHERE m.workspace_id=?""", (ws,))
        return [dict(r) for r in rows]
