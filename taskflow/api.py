import asyncio
import os

from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, Header, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .db import connect
from .errors import TaskFlowError, Unauthorized
from .hub import Hub
from .security import decode_token
from .services import TaskFlow

SECRET = os.getenv("TASKFLOW_SECRET", "dev-secret-change-me")
hub = Hub()
tf = TaskFlow(
    connect(os.getenv("DATABASE_URL") or os.getenv("DB_PATH", "taskflow.db")),
    SECRET,
    on_event=hub.publish,
)
app = FastAPI(title="TaskFlow API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(TaskFlowError)
async def handle(_: Request, exc: TaskFlowError):
    return JSONResponse({"error": str(exc)}, status_code=exc.status)


def current_user(authorization: str = Header(default="")) -> int:
    if not authorization.startswith("Bearer "):
        raise Unauthorized("missing token")
    try:
        return decode_token(authorization[7:], SECRET)
    except ValueError as exc:
        raise Unauthorized(str(exc))


class Cred(BaseModel):
    email: str
    password: str


class Name(BaseModel):
    name: str


class Member(BaseModel):
    email: str
    role: str = "member"


class NewTask(BaseModel):
    title: str
    priority: int = 2
    assignee_id: int | None = None


class Move(BaseModel):
    status: str


@app.post("/auth/register", status_code=201)
def register(c: Cred):
    return {"id": tf.register(c.email, c.password)}


@app.post("/auth/login")
def login(c: Cred):
    return {"access_token": tf.login(c.email, c.password), "token_type": "bearer"}


@app.post("/workspaces", status_code=201)
def create_ws(b: Name, u: int = Depends(current_user)):
    return {"id": tf.create_workspace(u, b.name)}


@app.post("/workspaces/{ws}/members", status_code=204)
def add_member(ws: int, b: Member, u: int = Depends(current_user)):
    tf.add_member(u, ws, b.email, b.role)


@app.post("/workspaces/{ws}/projects", status_code=201)
def create_project(ws: int, b: Name, u: int = Depends(current_user)):
    return {"id": tf.create_project(u, ws, b.name)}


@app.get("/workspaces/{ws}/stats")
def stats(ws: int, u: int = Depends(current_user)):
    return tf.stats(u, ws)


@app.get("/workspaces/{ws}/activity")
def activity(ws: int, u: int = Depends(current_user)):
    return tf.activity(u, ws)


@app.post("/projects/{p}/tasks", status_code=201)
def create_task(p: int, b: NewTask, u: int = Depends(current_user)):
    return {"id": tf.create_task(u, p, b.title, b.priority, b.assignee_id)}


@app.get("/projects/{p}/board")
def board(p: int, u: int = Depends(current_user)):
    return tf.board(u, p)


@app.patch("/tasks/{t}/status", status_code=204)
def move(t: int, b: Move, u: int = Depends(current_user)):
    tf.move_task(u, t, b.status)


@app.get("/workspaces")
def my_workspaces(u: int = Depends(current_user)):
    return tf.list_workspaces(u)


@app.get("/workspaces/{ws}/projects")
def projects(ws: int, u: int = Depends(current_user)):
    return tf.list_projects(u, ws)


@app.get("/workspaces/{ws}/members")
def members(ws: int, u: int = Depends(current_user)):
    return tf.list_members(u, ws)


@app.websocket("/ws/projects/{project}")
async def project_socket(websocket: WebSocket, project: int, token: str = ""):
    try:
        user = decode_token(token, SECRET)
    except ValueError:
        await websocket.close(code=4401)
        return
    allowed = await run_in_threadpool(tf.can_view_project, user, project)
    if not allowed:
        await websocket.close(code=4403)
        return
    await websocket.accept()
    hub.bind_loop(asyncio.get_running_loop())
    hub.add(project, websocket)
    try:
        while True:
            await websocket.receive_text()  # keep-alive pings from the client
    except WebSocketDisconnect:
        pass
    finally:
        hub.remove(project, websocket)
