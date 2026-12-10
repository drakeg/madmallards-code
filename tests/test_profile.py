"""Self-service profile and password security regression tests."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import auth, main, profile
from app.models import AuthSession, Base, User

ORIGINAL = "the-original-password-12345"
REPLACEMENT = "new-distinct-secure-password-84521"


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'profile.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        db.add(User(
            username="admin", password_hash=auth.PASSWORDS.hash(ORIGINAL),
            is_active=True, is_admin=True,
        ))
        db.add(User(
            username="member", password_hash=auth.PASSWORDS.hash(ORIGINAL),
            is_active=True, is_admin=False,
        ))
        db.commit()
    monkeypatch.setattr(auth, "auth_session_factory", lambda: factory)
    monkeypatch.setattr(profile, "auth_session_factory", lambda: factory)
    monkeypatch.setattr(main, "authenticated", auth.authenticated)
    auth.FAILED_ATTEMPTS.clear()
    profile.ATTEMPTS.clear()
    try:
        with TestClient(main.app, follow_redirects=False) as browser:
            yield browser, factory
    finally:
        engine.dispose()


def sign_in(client, username="admin", password=ORIGINAL):
    response = client.post("/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return client.cookies.get(auth.COOKIE)


def payload(current=ORIGINAL, new=REPLACEMENT, confirmed=REPLACEMENT):
    return {
        "current_password": current,
        "new_password": new,
        "confirm_password": confirmed,
    }


def test_profile_requires_login_and_displays_link(client):
    browser, _ = client
    assert browser.get("/profile").status_code == 303
    assert browser.get("/api/v1/profile").status_code == 401
    assert browser.post("/api/v1/profile/password", json=payload()).status_code == 401
    sign_in(browser)
    html = browser.get("/").text
    assert 'id="profile-link"' in html
    assert 'href="/profile"' in html
    profile_page = browser.get("/profile")
    assert profile_page.status_code == 200
    assert 'id="password-form"' in profile_page.text
    assert 'autocomplete="current-password"' in profile_page.text
    assert 'autocomplete="new-password"' in profile_page.text
    assert browser.get("/static/profile.js").status_code == 200
    data = browser.get("/api/v1/profile").json()
    assert data == {"username": "admin", "is_admin": True}
    assert ORIGINAL not in str(data)


def test_change_password_requires_correct_current_and_revokes_all_sessions(client):
    browser, factory = client
    token_one = sign_in(browser)
    other = TestClient(main.app, follow_redirects=False)
    token_two = sign_in(other)
    assert token_one != token_two
    response = browser.post("/api/v1/profile/password", json=payload(current="wrong-password"))
    assert response.status_code == 400
    assert browser.get("/api/v1/profile").status_code == 200
    assert other.get("/api/v1/profile").status_code == 200
    response = browser.post("/api/v1/profile/password", json=payload())
    assert response.status_code == 200
    assert response.json()["reauthenticate"] is True
    assert browser.get("/api/v1/profile").status_code == 401
    assert other.get("/api/v1/profile").status_code == 401
    with factory() as db:
        assert db.scalars(select(AuthSession)).all() == []
        user = db.scalar(select(User).where(User.username == "admin"))
        assert auth.PASSWORDS.verify(REPLACEMENT, user.password_hash)
        assert not auth.PASSWORDS.verify(ORIGINAL, user.password_hash)
    assert browser.post("/auth/login", json={"username": "admin", "password": ORIGINAL}).status_code == 401
    assert browser.post("/auth/login", json={"username": "admin", "password": REPLACEMENT}).status_code == 200
    other.close()


@pytest.mark.parametrize(("new", "confirmed"), [
    ("short", "short"),
    (REPLACEMENT, "mismatched-password-456"),
    (ORIGINAL, ORIGINAL),
    (" padded-password-12345 ", " padded-password-12345 "),
])
def test_weak_mismatched_reused_or_padded_password_is_rejected(client, new, confirmed):
    browser, _ = client
    sign_in(browser)
    response = browser.post("/api/v1/profile/password", json=payload(new=new, confirmed=confirmed))
    assert response.status_code == 422, response.text
    assert browser.get("/api/v1/profile").status_code == 200


def test_failed_password_attempts_are_throttled(client):
    browser, _ = client
    sign_in(browser)
    for _ in range(5):
        assert browser.post("/api/v1/profile/password", json=payload(current="wrong")).status_code == 400
    assert browser.post("/api/v1/profile/password", json=payload()).status_code == 429
    assert browser.get("/api/v1/profile").status_code == 200


def test_regular_member_can_change_own_password_without_admin_rights(client):
    browser, factory = client
    sign_in(browser, username="member")
    assert browser.get("/api/v1/profile").json() == {"username": "member", "is_admin": False}
    assert browser.post("/api/v1/profile/password", json=payload()).status_code == 200
    with factory() as db:
        member = db.scalar(select(User).where(User.username == "member"))
        admin = db.scalar(select(User).where(User.username == "admin"))
        assert auth.PASSWORDS.verify(REPLACEMENT, member.password_hash)
        assert auth.PASSWORDS.verify(ORIGINAL, admin.password_hash)


def test_password_change_does_not_skip_origin_protection(client):
    browser, _ = client
    sign_in(browser)
    response = browser.post(
        "/api/v1/profile/password",
        json=payload(),
        headers={"Origin": "http://unexpected-host:8096"},
    )
    assert response.status_code == 403
    assert browser.get("/api/v1/profile").status_code == 200


def test_expired_session_not_authorized_for_password_change(client):
    browser, factory = client
    sign_in(browser)
    with factory() as db:
        session = db.scalar(select(AuthSession))
        session.expires_at = auth.utc_naive() - timedelta(seconds=1)
        db.commit()
    assert browser.post("/api/v1/profile/password", json=payload()).status_code == 401
