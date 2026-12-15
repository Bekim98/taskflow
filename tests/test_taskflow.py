import os
import time
import pytest
from taskflow.db import connect
from taskflow.errors import Conflict, Forbidden, Unauthorized
from taskflow.security import create_token, decode_token, hash_password, verify_password
from taskflow.services import TaskFlow


BACKENDS = ["sqlite"] + (["postgres"] if os.getenv("TEST_DATABASE_URL") else [])


@pytest.fixture(params=BACKENDS)
def tf(request):
    if request.param == "postgres":
        db = connect(os.environ["TEST_DATABASE_URL"])
        db.truncate_all()
    else:
        db = connect(":memory:")
    return TaskFlow(db, "secret")


@pytest.fixture
def world(tf):
    owner = tf.register("owner@x.com", "password123")
    dev = tf.register("dev@x.com", "password123")
    viewer = tf.register("view@x.com", "password123")
    ws = tf.create_workspace(owner, "Acme")
    tf.add_member(owner, ws, "dev@x.com", "member")
    tf.add_member(owner, ws, "view@x.com", "viewer")
    p = tf.create_project(owner, ws, "Website")
    return tf, owner, dev, viewer, ws, p


def test_password_and_token():
    assert verify_password("abc12345", hash_password("abc12345"))
    assert not verify_password("nope", hash_password("abc12345"))
    assert decode_token(create_token(7, "s"), "s") == 7
    with pytest.raises(ValueError):
        decode_token(create_token(7, "s"), "other")
    with pytest.raises(ValueError):
        decode_token(create_token(7, "s", ttl=-1), "s")


def test_login(tf):
    tf.register("a@b.com", "password123")
    assert decode_token(tf.login("A@b.com", "password123"), "secret") == 1
    with pytest.raises(Unauthorized):
        tf.login("a@b.com", "wrong")
    with pytest.raises(Conflict):
        tf.register("a@b.com", "password123")


def test_rbac(world):
    tf, owner, dev, viewer, ws, p = world
    with pytest.raises(Forbidden):
        tf.create_project(dev, ws, "nope")
    with pytest.raises(Forbidden):
        tf.create_task(viewer, p, "nope")
    assert tf.create_task(dev, p, "ok")
    outsider = tf.register("o@x.com", "password123")
    with pytest.raises(Forbidden):
        tf.board(outsider, p)


def test_workflow_state_machine(world):
    tf, owner, dev, viewer, ws, p = world
    t = tf.create_task(dev, p, "feature", priority=1, assignee=dev)
    with pytest.raises(Conflict):
        tf.move_task(dev, t, "done")
    for s in ("in_progress", "review", "done"):
        tf.move_task(dev, t, s)
    assert [x["id"] for x in tf.board(viewer, p)["done"]] == [t]


def test_stats_and_activity(world):
    tf, owner, dev, viewer, ws, p = world
    a, b = tf.create_task(dev, p, "a"), tf.create_task(dev, p, "b")
    for s in ("in_progress", "review", "done"):
        tf.move_task(dev, a, s)
    st = tf.stats(viewer, ws)
    assert st["total"] == 2 and st["completion_rate"] == 0.5
    assert tf.activity(owner, ws)[0]["action"] == "task.moved"


def test_listings(world):
    tf, owner, dev, viewer, ws, p = world
    assert tf.list_workspaces(dev) == [{"id": ws, "name": "Acme", "role": "member"}]
    assert tf.list_projects(viewer, ws)[0]["name"] == "Website"
    assert {m["email"] for m in tf.list_members(owner, ws)} == {"owner@x.com", "dev@x.com", "view@x.com"}


def test_migrations_are_idempotent():
    db = connect(":memory:")
    assert db.migrate() == []
    assert db.execute("SELECT COUNT(*) c FROM schema_migrations").fetchone()["c"] == 1


def test_role_update_upserts(world):
    tf, owner, dev, viewer, ws, p = world
    tf.add_member(owner, ws, "dev@x.com", "admin")
    roles = {m["email"]: m["role"] for m in tf.list_members(owner, ws)}
    assert roles["dev@x.com"] == "admin"


def test_events_emitted(world):
    tf, owner, dev, viewer, ws, p = world
    seen = []
    tf.on_event = lambda project, ev: seen.append((project, ev))
    t = tf.create_task(dev, p, "live")
    tf.move_task(dev, t, "in_progress")
    assert [e["type"] for _, e in seen] == ["task.created", "task.moved"]
    assert seen[1][0] == p and seen[1][1]["to"] == "in_progress"


def test_can_view_project(world):
    tf, owner, dev, viewer, ws, p = world
    outsider = tf.register("out@x.com", "password123")
    assert tf.can_view_project(viewer, p)
    assert not tf.can_view_project(outsider, p)
    assert not tf.can_view_project(owner, 999)
