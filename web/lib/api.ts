const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Task = { id: number; title: string; status: string; priority: number; assignee_id: number | null };
export type Board = Record<string, Task[]>;
export type Workspace = { id: number; name: string; role: string };
export type Project = { id: number; name: string };
export type Member = { id: number; email: string; role: string };
export type Stats = { by_status: Record<string, number>; total: number; completion_rate: number };

export const COLUMNS = ["todo", "in_progress", "blocked", "review", "done"] as const;

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export function getToken(): string | null {
  return typeof window === "undefined" ? null : localStorage.getItem("tf_token");
}
export function setToken(t: string | null) {
  if (t) localStorage.setItem("tf_token", t); else localStorage.removeItem("tf_token");
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {}),
    },
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).error ?? msg; } catch {}
    throw new ApiError(res.status, msg);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  register: (email: string, password: string) => req("/auth/register", post({ email, password })),
  login: (email: string, password: string) =>
    req<{ access_token: string }>("/auth/login", post({ email, password })),
  workspaces: () => req<Workspace[]>("/workspaces"),
  createWorkspace: (name: string) => req<{ id: number }>("/workspaces", post({ name })),
  projects: (ws: number) => req<Project[]>(`/workspaces/${ws}/projects`),
  createProject: (ws: number, name: string) =>
    req<{ id: number }>(`/workspaces/${ws}/projects`, post({ name })),
  members: (ws: number) => req<Member[]>(`/workspaces/${ws}/members`),
  addMember: (ws: number, email: string, role: string) =>
    req(`/workspaces/${ws}/members`, post({ email, role })),
  stats: (ws: number) => req<Stats>(`/workspaces/${ws}/stats`),
  board: (p: number) => req<Board>(`/projects/${p}/board`),
  createTask: (p: number, title: string, priority: number, assignee_id: number | null) =>
    req<{ id: number }>(`/projects/${p}/tasks`, post({ title, priority, assignee_id })),
  move: (t: number, status: string) =>
    req(`/tasks/${t}/status`, { method: "PATCH", body: JSON.stringify({ status }) }),
};
