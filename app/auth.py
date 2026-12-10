"""Database-backed user identity and revocable login sessions."""
import hashlib
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from jinja2 import Template
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.db import make_session_factory
from app.models import AuthSession, User

router = APIRouter()
COOKIE = "mmc_session"
SESSION_SECONDS = 8 * 60 * 60
FAILED_ATTEMPTS = defaultdict(deque)
PASSWORDS = PasswordHash.recommended()
# Run a costly dummy verification for unknown users to reduce timing differences.
DUMMY_HASH = PASSWORDS.hash("a-nonexistent-password-for-timing")


@lru_cache(maxsize=1)
def auth_session_factory() -> sessionmaker:
    return make_session_factory()


def utc_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def authenticated(request: Request) -> bool:
    token = request.cookies.get(COOKIE)
    if not token or len(token) > 256:
        return False
    try:
        with auth_session_factory()() as db:
            session = db.scalar(
                select(AuthSession)
                .join(User)
                .where(
                    AuthSession.token_hash == token_digest(token),
                    AuthSession.expires_at > utc_naive(),
                    User.is_active.is_(True),
                )
            )
            return session is not None
    except SQLAlchemyError:
        return False



def current_user_id(request: Request) -> str:
    """Resolve the active session to its database user, not a client-supplied ID."""
    token = request.cookies.get(COOKIE)
    if not token or len(token) > 256:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        with auth_session_factory()() as db:
            row = db.execute(
                select(AuthSession.user_id)
                .join(User, AuthSession.user_id == User.id)
                .where(
                    AuthSession.token_hash == token_digest(token),
                    AuthSession.expires_at > utc_naive(),
                    User.is_active.is_(True),
                )
            ).first()
            if row is None:
                raise HTTPException(status_code=401, detail="Authentication required")
            return row[0]
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Authentication unavailable") from exc


def ensure_workspace_admin(user_id: str) -> None:
    """Fail closed: shared host workspaces are restricted to administrators."""
    try:
        with auth_session_factory()() as db:
            user = db.scalar(select(User).where(
                User.id == user_id, User.is_admin.is_(True), User.is_active.is_(True)
            ))
            if user is None:
                raise HTTPException(403, "Workspace access requires an administrator")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Workspace access unavailable") from exc


def require_workspace_admin(user_id: Annotated[str, Depends(current_user_id)]) -> str:
    ensure_workspace_admin(user_id)
    return user_id


def login_page() -> HTMLResponse:
    # Render the brand on the server to avoid showing the vendor logo before JS.
    from app.branding import brand_view, public_brand

    try:
        brand = public_brand()
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        brand = brand_view(None)
    markup = """<!doctype html><html lang="en" style="--brand-primary:{{ brand.primary_color }};--brand-accent:{{ brand.accent_color }}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign in — {{ brand.product_name }} by {{ brand.company_name }}</title>
<link rel="icon"{% if not brand.custom_logo %} type="image/svg+xml"{% endif %} href="{{ brand.favicon_url }}">
<script src="/static/brand.js" defer></script>
<style>
:root{color-scheme:light;--night:#0e1724;--mint:#b8f5d5;--line:#dce5e9;--ink:#152332}
*{box-sizing:border-box}body{font:16px system-ui,-apple-system,"Segoe UI",sans-serif;
background:radial-gradient(circle at 10% 14%,color-mix(in srgb,var(--brand-primary),#1f5551 35%) 0,transparent 31%),var(--night);
color:var(--ink);min-height:100dvh;display:grid;grid-template-columns:minmax(0,1fr);place-items:center;margin:0;padding:20px}
main{width:min(100%,430px);max-width:430px;min-width:0;justify-self:center;padding:36px;background:#fff;border-radius:19px;
box-shadow:0 25px 90px #0005}h1{font-size:1.75rem;letter-spacing:-.045em;margin:20px 0 8px}
.login-logo{display:block;width:100%;height:auto;max-height:144px;object-fit:contain;padding:10px 12px;background:linear-gradient(130deg,#042824,color-mix(in srgb,var(--brand-primary),#072c36 40%));border-radius:13px;border-bottom:4px solid var(--brand-accent)}
.eyebrow{display:block;color:var(--brand-primary);font-size:.68rem;font-weight:800;letter-spacing:.16em;margin-top:15px}
p{color:#506575;line-height:1.55}label{display:block;color:#263f4c;font-size:.85rem;font-weight:700;margin-top:17px}
input,button{width:100%;font:inherit;border-radius:10px;padding:12px 14px;margin-top:7px}
input{border:1px solid #b7cbd1;background:#fbfdfd;color:#172c39}
input:focus{outline:3px solid #63b99b88;outline-offset:2px;border-color:var(--brand-primary)}
button{background:var(--brand-primary);color:white;border:1px solid var(--brand-primary);cursor:pointer;font-weight:750;margin-top:23px}
button:hover{background:color-mix(in srgb,var(--brand-primary),black 15%)}button:disabled{opacity:.7;cursor:wait}
button:focus-visible{outline:3px solid #56b994;outline-offset:3px}
small{color:#556b78;display:block;font-size:.75rem;line-height:1.65;overflow-wrap:anywhere;border-top:1px solid var(--line);padding-top:18px}
#status{color:#9f2424;min-height:1.4em;font-size:.88rem}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
.login-brand-fallback{display:block;color:#e8fff2;background:#06392f;border-radius:12px;padding:20px;text-align:center;font-weight:800;font-size:1.55rem}
.login-logo[hidden],.login-brand-fallback[hidden]{display:none!important}
</style></head>
<body><main><img class="login-logo" src="{{ brand.logo_url or '' }}" alt="{{ brand.product_name }} by {{ brand.company_name }}" width="355" height="129"{% if not brand.logo_url %} hidden{% endif %}><span class="login-brand-fallback"{% if brand.logo_url %} hidden{% endif %}>{{ brand.product_name }}<small>{{ brand.company_name }}</small></span><span class="eyebrow" id="brand-login-company">{{ brand.company_name }}</span><h1>Welcome back.</h1><p id="brand-login-tagline">{{ brand.tagline }}</p>
<form id="login">
<label for="username">Username</label>
<input id="username" name="username" autocomplete="username" maxlength="64" required autofocus>
<label for="password">Password</label>
<input id="password" type="password" autocomplete="current-password" required>
<button type="submit">Sign in</button></form>
<p id="status" role="alert"></p><small>Trusted local networks only. HTTP does not encrypt login traffic.
Do not expose this service to the internet.</small></main>
<script>
document.getElementById('login').addEventListener('submit',async event=>{
event.preventDefault();const button=document.querySelector('button');button.disabled=true;
try{const response=await fetch('/auth/login',{method:'POST',
headers:{'Content-Type':'application/json'},
body:JSON.stringify({username:document.getElementById('username').value,
password:document.getElementById('password').value})});
document.getElementById('password').value='';
if(!response.ok){document.getElementById('status').textContent=
response.status===429?'Too many attempts. Try again later.':'Invalid username or password';return;}
window.location.replace('/');
}catch(_){document.getElementById('status').textContent='Unable to connect';}
finally{button.disabled=false;}
});
</script></body></html>"""
    return HTMLResponse(
        Template(markup, autoescape=True).render(brand=brand),
        status_code=200,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/auth/login", response_class=HTMLResponse)
def login_form(request: Request):
    if authenticated(request):
        return RedirectResponse("/", status_code=303)
    return login_page()


@router.post("/auth/login")
async def login(request: Request):
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    failures = FAILED_ATTEMPTS[ip]
    while failures and now - failures[0] > 60:
        failures.popleft()
    if len(failures) >= 5:
        return JSONResponse({"detail": "Too many attempts"}, status_code=429)
    try:
        data = await request.json()
        username = data.get("username", "")
        password = data.get("password", "")
    except (ValueError, AttributeError, TypeError):
        username, password = "", ""
    if (not isinstance(username, str) or not isinstance(password, str)
            or len(username) > 64 or len(password) > 1024):
        failures.append(now)
        return JSONResponse({"detail": "Invalid credentials"}, status_code=401)
    try:
        with auth_session_factory()() as db:
            user = db.scalar(select(User).where(User.username == username))
            verified = PASSWORDS.verify(password, user.password_hash if user else DUMMY_HASH)
            if not user or not user.is_active or not verified:
                failures.append(now)
                return JSONResponse({"detail": "Invalid credentials"}, status_code=401)
            token = secrets.token_urlsafe(48)
            session = AuthSession(
                user_id=user.id,
                token_hash=token_digest(token),
                expires_at=utc_naive() + timedelta(seconds=SESSION_SECONDS),
            )
            db.add(session)
            db.commit()
    except SQLAlchemyError:
        return JSONResponse({"detail": "Database authentication unavailable"}, status_code=503)
    failures.clear()
    response = JSONResponse({"authenticated": True, "username": username})
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="strict",
        secure=os.environ.get("APP_COOKIE_SECURE") == "1",
        max_age=SESSION_SECONDS, path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post("/auth/logout")
def logout(request: Request):
    token = request.cookies.get(COOKIE)
    if token:
        try:
            with auth_session_factory()() as db:
                record = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_digest(token)))
                if record is not None:
                    db.delete(record)
                    db.commit()
        except SQLAlchemyError:
            return JSONResponse({"detail": "Logout unavailable"}, status_code=503)
    response = JSONResponse({"authenticated": False})
    response.delete_cookie(COOKIE, path="/", samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return response
