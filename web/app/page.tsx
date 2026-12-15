"use client";
import { useCallback, useEffect, useState } from "react";
import AuthForm from "@/components/AuthForm";
import KanbanBoard from "@/components/KanbanBoard";
import { useBoardSocket } from "@/lib/useBoardSocket";
import { api, ApiError, Board, getToken, Member, Project, setToken, Stats, Workspace } from "@/lib/api";

export default function Home() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [ws, setWs] = useState<Workspace | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [board, setBoard] = useState<Board>({});
  const [members, setMembers] = useState<Member[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState(2);
  const [assignee, setAssignee] = useState<number | null>(null);

  const fail = (e: unknown) => {
    if (e instanceof ApiError && e.status === 401) { setToken(null); setAuthed(false); return; }
    setError(e instanceof Error ? e.message : "Error");
  };

  const loadWorkspaces = useCallback(async () => {
    try {
      const list = await api.workspaces();
      setWorkspaces(list);
      setWs((cur) => cur ?? list[0] ?? null);
      setAuthed(true);
    } catch (e) { fail(e); }
  }, []);

  useEffect(() => {
    if (!getToken()) { setAuthed(false); return; }
    loadWorkspaces();
  }, [loadWorkspaces]);

  const loadWs = useCallback(async (w: Workspace) => {
    try {
      const [p, m, s] = await Promise.all([api.projects(w.id), api.members(w.id), api.stats(w.id)]);
      setProjects(p); setMembers(m); setStats(s);
      setProject((cur) => p.find((x) => x.id === cur?.id) ?? p[0] ?? null);
    } catch (e) { fail(e); }
  }, []);

  const loadBoard = useCallback(async (p: Project) => {
    try { setBoard(await api.board(p.id)); } catch (e) { fail(e); }
  }, []);

  useEffect(() => { if (ws) loadWs(ws); }, [ws, loadWs]);
  useEffect(() => { if (project) loadBoard(project); else setBoard({}); }, [project, loadBoard]);

  const live = useBoardSocket(
    project?.id ?? null,
    useCallback(() => {
      if (project) loadBoard(project);
      if (ws) api.stats(ws.id).then(setStats).catch(fail);
    }, [project, ws, loadBoard]),
  );

  const canEdit = ws ? ["owner", "admin", "member"].includes(ws.role) : false;
  const isAdmin = ws ? ["owner", "admin"].includes(ws.role) : false;

  async function move(taskId: number, status: string) {
    setError("");
    try {
      await api.move(taskId, status);
      if (project) await loadBoard(project);
      if (ws) setStats(await api.stats(ws.id));
    } catch (e) { fail(e); }
  }

  async function addTask(e: React.FormEvent) {
    e.preventDefault();
    if (!project || !title.trim()) return;
    try {
      await api.createTask(project.id, title.trim(), priority, assignee);
      setTitle("");
      await loadBoard(project);
      if (ws) setStats(await api.stats(ws.id));
    } catch (e) { fail(e); }
  }

  async function newWorkspace() {
    const name = prompt("Workspace name");
    if (!name) return;
    try {
      const { id } = await api.createWorkspace(name);
      const list = await api.workspaces();
      setWorkspaces(list);
      setWs(list.find((w) => w.id === id) ?? null);
    } catch (e) { fail(e); }
  }

  async function newProject() {
    const name = prompt("Project name");
    if (!name || !ws) return;
    try { await api.createProject(ws.id, name); await loadWs(ws); } catch (e) { fail(e); }
  }

  async function invite() {
    const email = prompt("User email (must be registered)");
    if (!email || !ws) return;
    const role = prompt("Role: admin / member / viewer", "member") ?? "member";
    try { await api.addMember(ws.id, email, role); await loadWs(ws); } catch (e) { fail(e); }
  }

  if (authed === null) return <p className="p-8">Loading...</p>;
  if (!authed) return <AuthForm onDone={loadWorkspaces} />;

  return (
    <main className="max-w-7xl mx-auto p-4 space-y-4">
      <header className="flex flex-wrap items-center gap-3 justify-between">
        <h1 className="text-2xl font-bold">TaskFlow</h1>
        <div className="flex flex-wrap gap-2 items-center">
          <select className="border rounded px-2 py-1 bg-white" value={ws?.id ?? ""}
            onChange={(e) => setWs(workspaces.find((w) => w.id === Number(e.target.value)) ?? null)}>
            {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name} ({w.role})</option>)}
          </select>
          <button onClick={newWorkspace} className="border rounded px-2 py-1 bg-white">+ Workspace</button>
          {isAdmin && <button onClick={invite} className="border rounded px-2 py-1 bg-white">Invite</button>}
          <button onClick={() => { setToken(null); setAuthed(false); }} className="text-sm text-slate-500">Logout</button>
        </div>
      </header>

      {error && <p className="bg-red-100 text-red-700 rounded px-3 py-2 text-sm">{error}</p>}

      {!ws ? (
        <p className="text-slate-600">Create your first workspace to get started.</p>
      ) : (
        <>
          {stats && (
            <section className="bg-white rounded-lg shadow-sm p-4">
              <div className="flex justify-between text-sm mb-1">
                <span>{stats.total} tasks</span>
                <span>{Math.round(stats.completion_rate * 100)}% done</span>
              </div>
              <div className="h-2 bg-slate-200 rounded">
                <div className="h-2 bg-emerald-500 rounded" style={{ width: `${stats.completion_rate * 100}%` }} />
              </div>
            </section>
          )}

          <section className="flex flex-wrap gap-2 items-center">
            {projects.map((p) => (
              <button key={p.id} onClick={() => setProject(p)}
                className={`px-3 py-1 rounded-full text-sm ${project?.id === p.id ? "bg-indigo-600 text-white" : "bg-white border"}`}>
                {p.name}
              </button>
            ))}
            <span className={`ml-auto text-xs px-2 py-1 rounded-full ${live ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-500"}`}>
              {live ? "● Live" : "○ Offline"}
            </span>
            {isAdmin && <button onClick={newProject} className="px-3 py-1 rounded-full text-sm border border-dashed">+ Project</button>}
          </section>

          {project && canEdit && (
            <form onSubmit={addTask} className="flex flex-wrap gap-2">
              <input className="border rounded px-3 py-2 flex-1 min-w-[200px]" placeholder="New task title"
                value={title} onChange={(e) => setTitle(e.target.value)} />
              <select className="border rounded px-2 bg-white" value={priority} onChange={(e) => setPriority(Number(e.target.value))}>
                {[1, 2, 3, 4].map((p) => <option key={p} value={p}>P{p}</option>)}
              </select>
              <select className="border rounded px-2 bg-white" value={assignee ?? ""}
                onChange={(e) => setAssignee(e.target.value ? Number(e.target.value) : null)}>
                <option value="">Unassigned</option>
                {members.map((m) => <option key={m.id} value={m.id}>{m.email}</option>)}
              </select>
              <button className="bg-indigo-600 text-white rounded px-4">Add</button>
            </form>
          )}

          {project ? (
            <KanbanBoard board={board} members={members} canEdit={canEdit} onMove={move} />
          ) : (
            <p className="text-slate-600">{isAdmin ? "Create a project to start." : "No projects yet."}</p>
          )}
        </>
      )}
    </main>
  );
}
