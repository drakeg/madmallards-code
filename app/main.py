from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.ai_proposals import router as ai_proposal_router
from app.api_models import router as models_router
from app.auth import authenticated
from app.auth import router as auth_router
from app.branding import DEFAULT_PRODUCT, brand_view, public_brand
from app.branding import router as branding_router
from app.conversations import router as conversations_router
from app.github_status import router as github_router
from app.preflight import router as preflight_router
from app.profile import router as profile_router
from app.reviewed_export import router as reviewed_export_router
from app.workspaces import router as workspaces_router

app = FastAPI(title="Mad Mallard Code", version="0.1.0")


@app.middleware("http")
async def require_login(request: Request, call_next):
    # Docker health probes are intentionally unauthenticated.
    public_get = {
        "/health", "/favicon.ico", "/static/brand/favicon.svg",
        "/static/brand/neutral-favicon.svg",
        "/static/brand/mad-mallard-code-logo.svg", "/static/brand.js",
        "/api/v1/branding", "/api/v1/branding/logo",
    }
    if ((request.url.path == "/auth/login" and request.method in {"GET", "POST"})
            or (request.method in {"GET", "HEAD"} and request.url.path in public_get)):
        return await call_next(request)
    if not authenticated(request):
        if request.url.path.startswith("/api/") or request.method != "GET":
            return JSONResponse({"detail": "Authentication required"}, status_code=401)
        return RedirectResponse("/auth/login", status_code=303)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin:
            from urllib.parse import urlsplit
            if urlsplit(origin).netloc != request.headers.get("host"):
                return JSONResponse({"detail": "Invalid request origin"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(auth_router)
app.include_router(branding_router)
app.include_router(profile_router)
app.include_router(models_router)
app.include_router(ai_proposal_router)
app.include_router(github_router)
app.include_router(conversations_router)
app.include_router(workspaces_router)
app.include_router(reviewed_export_router)
app.include_router(preflight_router)
app.mount('/static', StaticFiles(directory=str(Path(__file__).parent / 'static')), name='static')
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/info")
def info() -> dict[str, str]:
    try:
        name = public_brand()["product_name"]
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        name = DEFAULT_PRODUCT
    return {"name": name, "version": "0.1.0", "phase": "foundation"}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    try:
        brand = public_brand()
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        brand = brand_view(None)
    return templates.TemplateResponse(
        request, "index.html", {"project": brand["product_name"], "brand": brand}
    )


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request):
    try:
        brand = public_brand()
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        brand = brand_view(None)
    return templates.TemplateResponse(request, "profile.html", {"brand": brand})
