"""Shared host workspaces must never be exposed to non-admin accounts."""
import hashlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import auth
from app.auth import current_user_id, require_workspace_admin
from app.main import app
from app.models import Base, User
from app.workspaces import workspace_root


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'users.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        db.add(User(id="admin-1", username="admin", password_hash="dummy", is_admin=True, is_active=True))
        db.add(User(id="member-1", username="member", password_hash="dummy", is_admin=False, is_active=True))
        db.commit()
    workspace = tmp_path / "workspaces" / "demo"
    workspace.mkdir(parents=True)
    (workspace / "README.md").write_text("Confidential source")
    monkeypatch.setattr(auth, "auth_session_factory", lambda: factory)
    identity = {"id": "member-1"}
    app.dependency_overrides.pop(require_workspace_admin, None)
    app.dependency_overrides[current_user_id] = lambda: identity["id"]
    app.dependency_overrides[workspace_root] = lambda: workspace.parent
    try:
        with TestClient(app) as browser:
            yield browser, identity, factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.parametrize(("method", "path", "payload"), [
    ("get", "/api/v1/workspaces", None),
    ("get", "/api/v1/workspaces/demo/tree", None),
    ("get", "/api/v1/workspaces/demo/file?path=README.md", None),
    ("post", "/api/v1/workspaces/demo/proposals", {}),
    ("post", "/api/v1/workspaces/demo/ai-proposal", {}),
])
def test_member_cannot_enumerate_or_access_workspace(client, method, path, payload):
    browser, _, _ = client
    response = getattr(browser, method)(path, **({"json": payload} if payload is not None else {}))
    # Invalid body can be rejected at validation before dependency resolution.
    assert response.status_code in (403, 422)
    if response.status_code == 422:
        assert method == "post"


def test_admin_can_browse_but_disabled_admin_cannot(client):
    browser, identity, factory = client
    assert browser.get("/api/v1/workspaces").status_code == 403
    identity["id"] = "admin-1"
    assert browser.get("/api/v1/workspaces").status_code == 200
    assert browser.get("/api/v1/workspaces/demo/file?path=README.md").json()["content"] == "Confidential source"
    with factory() as db:
        user = db.scalar(select(User).where(User.id == "admin-1"))
        user.is_active = False
        db.commit()
    assert browser.get("/api/v1/workspaces").status_code == 403


def test_no_workspace_authorization_when_database_unavailable(client, monkeypatch):
    browser, identity, _ = client
    identity["id"] = "admin-1"
    def broken():
        raise RuntimeError("db disconnected")
    monkeypatch.setattr(auth, "auth_session_factory", broken)
    # Database errors are not silently converted into admin permission.
    with pytest.raises(RuntimeError):
        browser.get("/api/v1/workspaces")


def test_reviewed_zip_export_is_admin_only(client):
    browser, identity, _ = client
    request = {
        "path": "README.md",
        "baseline_sha256": hashlib.sha256(b"Confidential source").hexdigest(),
        "proposed_content": "# Safe edited copy",
    }
    route = "/api/v1/workspaces/demo/export-reviewed"
    assert browser.post(route, json=request).status_code == 403
    identity["id"] = "admin-1"
    result = browser.post(route, json=request)
    assert result.status_code == 200, result.text[:200]
    assert result.headers["content-type"].startswith("application/zip")
