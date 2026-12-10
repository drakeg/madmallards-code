"""Download a reviewed project snapshot without touching the original repo."""
import hashlib
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.workspaces import workspace_root


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "workspaces"
    repo = root / "demo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "app.py").write_text("answer = 1\n")
    (repo / "README.md").write_text("# Demo repository\n")
    (repo / "image.png").write_bytes(b"\x89PNG\r\n\x1a\nTEST")
    (repo / ".env").write_text("TOP_SECRET=never-export")
    (repo / "secret.key").write_text("SENSITIVE_PRIVATE_KEY")
    (repo / ".git").mkdir()
    (repo / ".git" / "config").write_text("private clone URL")
    (repo / "link.txt").symlink_to(tmp_path / "outside.txt")
    (tmp_path / "outside.txt").write_text("not part of project")
    app.dependency_overrides[workspace_root] = lambda: root
    try:
        with TestClient(app) as browser:
            yield browser, repo
    finally:
        app.dependency_overrides.clear()


def request(sha=None, proposal="answer = 2\n", path="src/app.py"):
    return {
        "path": path,
        "baseline_sha256": sha or hashlib.sha256(b"answer = 1\n").hexdigest(),
        "proposed_content": proposal,
    }


def test_reviewed_zip_changes_only_target_and_preserves_source(project):
    browser, repo = project
    response = browser.post("/api/v1/workspaces/demo/export-reviewed", json=request())
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/zip")
    assert "demo-reviewed.zip" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = set(archive.namelist())
        assert names == {
            "demo/src/app.py", "demo/README.md", "demo/image.png",
        }
        assert archive.read("demo/src/app.py") == b"answer = 2\n"
        assert archive.read("demo/README.md") == b"# Demo repository\n"
        assert archive.read("demo/image.png") == b"\x89PNG\r\n\x1a\nTEST"
        payload = b"".join(archive.read(name) for name in names)
        assert b"TOP_SECRET" not in payload
        assert b"SENSITIVE_PRIVATE_KEY" not in payload
        assert b"private clone URL" not in payload
        assert b"not part of project" not in payload
    assert (repo / "src" / "app.py").read_text() == "answer = 1\n"
    assert not (repo / "src" / "__pycache__").exists()


@pytest.mark.parametrize(("payload", "expected"), [
    (request(sha="0" * 64), 409),
    (request(proposal="answer = 1\n"), 422),
    (request(path="../README.md"), 400),
    (request(path=".env"), 400),
    (request(path="link.txt"), 403),
    (request(path="nonexistent.py"), 404),
])
def test_invalid_reviewed_export_cannot_modify_files(project, payload, expected):
    browser, repo = project
    response = browser.post("/api/v1/workspaces/demo/export-reviewed", json=payload)
    assert response.status_code == expected
    assert (repo / "src" / "app.py").read_text() == "answer = 1\n"


def test_zip_size_and_count_limits_fail_closed(project, monkeypatch):
    from app import reviewed_export
    browser, _ = project
    monkeypatch.setattr(reviewed_export, "MAX_EXPORT_FILES", 1)
    assert browser.post("/api/v1/workspaces/demo/export-reviewed", json=request()).status_code == 413
    monkeypatch.setattr(reviewed_export, "MAX_EXPORT_FILES", 1500)
    monkeypatch.setattr(reviewed_export, "MAX_EXPORT_BYTES", 10)
    assert browser.post("/api/v1/workspaces/demo/export-reviewed", json=request()).status_code == 413


def test_reviewed_export_requires_validated_proposal_and_admin_button(project):
    browser, _ = project
    html = browser.get("/").text
    js = browser.get("/static/workspaces.js").text
    assert 'id="download-reviewed-zip"' in html
    assert "reviewedContent" in js
    assert '"/export-reviewed"' in js
    assert "Preview the diff again" in js
    assert browser.get("/api/v1/workspaces/demo/export-reviewed").status_code == 405
