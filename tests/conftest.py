"""Existing behavior tests focus on application behavior, not auth middleware."""
import pytest

from app.auth import require_workspace_admin
from app.main import app


@pytest.fixture(autouse=True)
def isolate_access_control_in_legacy_tests(monkeypatch):
    # Auth enforcement is tested explicitly in test_auth.py.
    monkeypatch.setattr("app.main.authenticated", lambda request: True)
    # Existing app behavior tests use a simulated administrator by default.
    # Dedicated role-boundary tests remove this override to verify real RBAC.
    app.dependency_overrides[require_workspace_admin] = lambda: "test-admin"
    yield
    app.dependency_overrides.pop(require_workspace_admin, None)
