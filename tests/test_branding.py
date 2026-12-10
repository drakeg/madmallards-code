"""DB-backed white-label identity, permissions, and public login assets."""
import base64

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import auth, branding, main
from app.models import Base, BrandSettings, User


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'brand.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        db.add(User(id="administrator", username="admin", password_hash="dummy", is_admin=True, is_active=True))
        db.add(User(id="member", username="member", password_hash="dummy", is_admin=False, is_active=True))
        db.commit()
    state = {"user_id": "administrator"}
    monkeypatch.setattr(branding, "factory", lambda: factory)
    monkeypatch.setattr(auth, "auth_session_factory", lambda: factory)
    monkeypatch.setattr(main, "authenticated", lambda request: True)
    main.app.dependency_overrides[auth.current_user_id] = lambda: state["user_id"]
    try:
        with TestClient(main.app, follow_redirects=False) as browser:
            yield browser, factory, state
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()


def config(**overrides):
    return {
        "product_name": "Customer Studio",
        "company_name": "Acme Repairs",
        "tagline": "Automate repair workflows",
        "primary_color": "#154d45",
        "accent_color": "#e36a50",
        **overrides,
    }


def test_default_identity_and_public_logo(client):
    browser, _, _ = client
    response = browser.get("/api/v1/branding")
    assert response.status_code == 200
    brand = response.json()
    assert brand["product_name"] == "Mad Mallard Code"
    assert brand["company_name"] == "Mad Mallard Solutions"
    assert brand["logo_url"].endswith("mad-mallard-code-logo.svg")
    assert brand["favicon_url"] == "/static/brand/favicon.svg"
    assert browser.get("/api/v1/branding/logo").status_code == 404
    assert browser.get("/static/brand.js").status_code == 200


def test_admin_updates_persist_and_custom_name_never_shows_vendor_logo(client):
    browser, factory, _ = client
    response = browser.put("/api/v1/branding", json=config())
    assert response.status_code == 200, response.text
    assert response.json()["logo_url"] is None
    assert response.json()["favicon_url"] == "/static/brand/neutral-favicon.svg"
    assert "neutral-favicon.svg" in browser.get("/static/brand.js").text
    assert browser.get("/api/v1/branding").json()["product_name"] == "Customer Studio"
    for page in ("/", "/auth/login"):
        html = browser.get(page).text
        assert "Customer Studio" in html
        assert "Acme Repairs" in html
        assert "Mad Mallard Solutions" not in html
        assert "brand-fallback" in html
        assert 'src=""' in html
    assert "Customer Studio" in browser.get("/api/v1/info").json()["name"]
    assert browser.get("/api/v1/info").json()["name"] == "Customer Studio"
    with factory() as db:
        row = db.get(BrandSettings, 1)
        assert row.company_name == "Acme Repairs"
    assert browser.put("/api/v1/branding", json=config(tagline="New tagline")).status_code == 200
    with factory() as db:
        assert db.query(BrandSettings).count() == 1
        assert db.get(BrandSettings, 1).tagline == "New tagline"


def test_non_admin_cannot_change_brand_or_upload_logo(client):
    browser, _, identity = client
    identity["user_id"] = "member"
    assert browser.get("/api/v1/branding/access").json() == {"is_admin": False}
    assert browser.put("/api/v1/branding", json=config()).status_code == 403
    assert browser.put("/api/v1/branding/logo", json={"content_base64": base64.b64encode(b"test image").decode()}).status_code == 403
    assert browser.delete("/api/v1/branding/logo").status_code == 403
    assert browser.get("/api/v1/branding").status_code == 200
    identity["user_id"] = "administrator"
    assert browser.get("/api/v1/branding/access").json() == {"is_admin": True}


def test_rejects_injection_invalid_colors_and_invalid_logo(client):
    browser, _, _ = client
    for payload in [
        config(primary_color="red; color:red"),
        config(product_name="  "),
        config(company_name="Bad\nBrand"),
    ]:
        assert browser.put("/api/v1/branding", json=payload).status_code == 422
    for data in [b"<svg><script>alert(1)</script></svg>", b"not a graphic", b"x" * (512 * 1024 + 1)]:
        encoded = base64.b64encode(data).decode()
        assert browser.put("/api/v1/branding/logo", json={"content_base64": encoded}).status_code == 422


def test_logo_upload_serves_bytes_and_is_clearable(client):
    browser, factory, _ = client
    assert browser.put("/api/v1/branding", json=config()).status_code == 200
    # PNG signature, IHDR and tiny color payload; response is binary, not HTML.
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aS8AAAAASUVORK5CYII="
    )
    response = browser.put("/api/v1/branding/logo", json={"content_base64": base64.b64encode(png).decode()})
    assert response.status_code == 200, response.text
    served = browser.get("/api/v1/branding/logo")
    assert served.status_code == 200
    assert served.content == png
    assert served.headers["content-type"].startswith("image/png")
    assert served.headers["x-content-type-options"] == "nosniff"
    assert browser.get("/api/v1/branding").json()["custom_logo"] is True
    with factory() as db:
        assert db.get(BrandSettings, 1).logo_bytes == png
    assert browser.delete("/api/v1/branding/logo").status_code == 200
    assert browser.get("/api/v1/branding/logo").status_code == 404
    assert browser.get("/api/v1/branding").json()["logo_url"] is None


def test_ui_has_brand_manager_and_login_brand_loader(client):
    browser, _, _ = client
    page = browser.get("/").text
    login = browser.get("/auth/login").text
    script = browser.get("/static/brand.js").text
    assert 'id="brand-dialog"' in page
    assert 'id="brand-settings"' in page
    assert 'id="brand-logo-file"' in page
    assert '/static/brand.js' in login and '/static/brand.js' in page
    assert '/api/v1/branding/access' in script
    assert 'window.location.reload()' in script
    assert 'img.hidden = true' in script
    assert 'document.title = brand.product_name' in script


def test_login_brand_endpoints_public_but_edits_require_auth(client, monkeypatch):
    browser, _, _ = client
    monkeypatch.setattr(main, "authenticated", lambda request: False)
    assert browser.get("/api/v1/branding").status_code == 200
    assert browser.get("/static/brand.js").status_code == 200
    assert browser.get("/static/chat.css").status_code == 303
    assert browser.put("/api/v1/branding", json=config()).status_code == 401
    assert browser.get("/api/v1/branding/access").status_code == 401


def test_admin_can_export_credential_free_versioned_package(client):
    browser, _, _ = client
    response = browser.get("/api/v1/branding/export")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "brand-package.json" in response.headers["content-disposition"]
    pack = response.json()
    assert pack["format"] == "mad-mallard-brand-package"
    assert pack["schema_version"] == 1
    assert pack["settings"]["product_name"] == "Mad Mallard Code"
    assert pack["logo_base64"] is None
    assert "password" not in response.text.lower()
    assert "database_url" not in response.text.lower()
    assert "token" not in response.text.lower()


def test_portable_brand_roundtrip_preserves_image_and_replaces_atomically(client):
    browser, factory, _ = client
    assert browser.put("/api/v1/branding", json=config()).status_code == 200
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aS8AAAAASUVORK5CYII="
    )
    assert browser.put("/api/v1/branding/logo", json={"content_base64": base64.b64encode(png).decode()}).status_code == 200
    package = browser.get("/api/v1/branding/export").json()
    assert base64.b64decode(package["logo_base64"]) == png
    assert browser.put("/api/v1/branding", json=config(product_name="Temporary Workspace")).status_code == 200
    assert browser.delete("/api/v1/branding/logo").status_code == 200
    restored = browser.put("/api/v1/branding/import", json=package)
    assert restored.status_code == 200, restored.text
    assert restored.json()["product_name"] == "Customer Studio"
    assert restored.json()["custom_logo"] is True
    assert browser.get("/api/v1/branding/logo").content == png
    with factory() as db:
        assert db.query(BrandSettings).count() == 1


def test_import_rejects_invalid_schema_and_image_without_mutating_brand(client):
    browser, _, _ = client
    assert browser.put("/api/v1/branding", json=config()).status_code == 200
    package = browser.get("/api/v1/branding/export").json()
    broken = [
        {**package, "format": "unrelated-platform"},
        {**package, "schema_version": 2},
        {**package, "settings": config(primary_color="not-a-color")},
        {**package, "logo_base64": base64.b64encode(b"<svg><script>bad</script></svg>").decode()},
    ]
    for payload in broken:
        response = browser.put("/api/v1/branding/import", json=payload)
        assert response.status_code == 422, response.text
        assert browser.get("/api/v1/branding").json()["product_name"] == "Customer Studio"


def test_nonadmin_and_anonymous_cannot_export_or_import_brand(client, monkeypatch):
    browser, _, identity = client
    package = browser.get("/api/v1/branding/export").json()
    identity["user_id"] = "member"
    assert browser.get("/api/v1/branding/export").status_code == 403
    assert browser.put("/api/v1/branding/import", json=package).status_code == 403
    monkeypatch.setattr(main, "authenticated", lambda request: False)
    assert browser.get("/api/v1/branding/export").status_code == 401
    assert browser.put("/api/v1/branding/import", json=package).status_code == 401


def test_admin_ui_exposes_brand_package_controls(client):
    browser, _, _ = client
    html = browser.get("/").text
    script = browser.get("/static/brand.js").text
    for item in ('id="brand-export"', 'id="brand-import"', 'id="brand-import-file"'):
        assert item in html
    assert '"/api/v1/branding/export"' in script
    assert '"/api/v1/branding/import"' in script
