CREATE TABLE users(
  id BIGSERIAL PRIMARY KEY, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
CREATE TABLE workspaces(
  id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE members(
  workspace_id BIGINT REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK(role IN ('owner','admin','member','viewer')),
  PRIMARY KEY(workspace_id, user_id));
CREATE TABLE projects(
  id BIGSERIAL PRIMARY KEY, workspace_id BIGINT REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL);
CREATE TABLE tasks(
  id BIGSERIAL PRIMARY KEY, project_id BIGINT REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'todo',
  priority INTEGER NOT NULL DEFAULT 2, assignee_id BIGINT REFERENCES users(id),
  created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE activity(
  id BIGSERIAL PRIMARY KEY, workspace_id BIGINT, user_id BIGINT,
  action TEXT, detail TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE INDEX idx_tasks_project ON tasks(project_id, status);
