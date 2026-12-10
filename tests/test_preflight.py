"""Syntax-only preflight verifies baselines without executing proposed code."""
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.workspaces import workspace_root


@pytest.fixture
def client(tmp_path):
    root = tmp_path / "workspaces"
    repo = root / "demo"
    repo.mkdir(parents=True)
    (repo / "main.py").write_text("print('original')\n")
    (repo / "settings.json").write_text('{"enabled":true}')
    (repo / "Cargo.toml").write_text('[package]\nname = "demo"\n')
    (repo / "sample.xml").write_text("<root/>")
    (repo / "index.js").write_text("function x() {}")
    (repo / ".env").write_text("SENSITIVE=1")
    app.dependency_overrides[workspace_root] = lambda: root
    try:
        with TestClient(app) as browser:
            yield browser, repo
    finally:
        app.dependency_overrides.clear()


def check(browser, file, original, proposal):
    return browser.post("/api/v1/workspaces/demo/preflight", json={
        "path": file, "baseline_sha256": hashlib.sha256(original.encode()).hexdigest(),
        "proposed_content": proposal,
    })


@pytest.mark.parametrize(("path", "old", "new", "language"), [
    ("main.py", "print('original')\n", "answer = 42\n", "Python"),
    ("settings.json", '{"enabled":true}', '{"enabled": false}', "JSON"),
    ("Cargo.toml", '[package]\nname = "demo"\n', '[package]\nname = "test"\n', "TOML"),
    ("sample.xml", "<root/>", "<root><child/></root>", "XML"),
])
def test_supported_valid_syntax_returns_pass_not_execution(client, path, old, new, language):
    browser, repo = client
    response = check(browser, path, old, new)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["status"] == "passed"
    assert report["language"] == language
    assert report["executed_code"] is False
    assert report["baseline_verified"] is True
    assert (repo / path).read_text() == old


@pytest.mark.parametrize(("path", "old", "bad", "language"), [
    ("main.py", "print('original')\n", "def bad(:\n  pass", "Python"),
    ("settings.json", '{"enabled":true}', '{"enabled":}', "JSON"),
    ("Cargo.toml", '[package]\nname = "demo"\n', "[package\nname=4", "TOML"),
    ("sample.xml", "<root/>", "<root>", "XML"),
    ("sample.xml", "<root/>", "<!DOCTYPE root><root/>", "XML"),
])
def test_malformed_syntax_reports_errors_without_executing(client, path, old, bad, language):
    browser, repo = client
    response = check(browser, path, old, bad)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["status"] == "failed"
    assert report["language"] == language
    assert report["executed_code"] is False
    assert len(report["message"]) <= 220
    assert (repo / path).read_text() == old


def test_unsupported_type_reports_not_checked_not_passing(client):
    browser, _ = client
    response = check(browser, "index.js", "function x() {}", "broken {")
    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "not_checked"
    assert report["language"] == "unsupported"
    assert report["executed_code"] is False


def test_stale_source_or_secret_file_is_rejected(client):
    browser, _ = client
    assert check(browser, "main.py", "not the current source", "print(1)").status_code == 409
    assert check(browser, ".env", "SENSITIVE=1", "bad").status_code == 400


def test_ui_triggers_syntax_check_after_preview(client):
    browser, _ = client
    html = browser.get("/").text
    javascript = browser.get("/static/workspaces.js").text
    assert 'id="preflight-proposal"' in html
    assert 'id="preflight-status"' in html
    assert '"/preflight"' in javascript
    assert "Syntax not checked:" in javascript
    assert "await runPreflight()" in javascript
