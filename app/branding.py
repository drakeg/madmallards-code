"""Single-installation, database-backed branding with administrator-only edits."""
import base64
import binascii
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import auth_session_factory, current_user_id, ensure_workspace_admin
from app.models import BrandSettings, User

router = APIRouter(prefix="/api/v1/branding", tags=["branding"])
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DEFAULT_PRODUCT = "Mad Mallard Code"
DEFAULT_COMPANY = "Mad Mallard Solutions"
DEFAULT_TAGLINE = "Your local development copilot"
DEFAULT_PRIMARY = "#036a59"
DEFAULT_ACCENT = "#ff7660"
DEFAULT_LOGO = "/static/brand/mad-mallard-code-logo.svg"
MAX_LOGO = 512 * 1024


class BrandingUpdate(BaseModel):
    product_name: str = Field(min_length=1, max_length=100)
    company_name: str = Field(min_length=1, max_length=100)
    tagline: str = Field(min_length=1, max_length=200)
    primary_color: str = Field(pattern=HEX.pattern)
    accent_color: str = Field(pattern=HEX.pattern)


def factory():
    return auth_session_factory()


def settings_record(db: Session) -> BrandSettings | None:
    return db.get(BrandSettings, 1)


def brand_view(record: BrandSettings | None) -> dict:
    if record is None:
        return {
            "product_name": DEFAULT_PRODUCT,
            "company_name": DEFAULT_COMPANY,
            "tagline": DEFAULT_TAGLINE,
            "primary_color": DEFAULT_PRIMARY,
            "accent_color": DEFAULT_ACCENT,
            "logo_url": DEFAULT_LOGO,
            "favicon_url": "/static/brand/favicon.svg",
            "custom_logo": False,
        }
    is_default = (record.product_name == DEFAULT_PRODUCT and record.company_name == DEFAULT_COMPANY)
    return {
        "product_name": record.product_name,
        "company_name": record.company_name,
        "tagline": record.tagline,
        "primary_color": record.primary_color,
        "accent_color": record.accent_color,
        "logo_url": "/api/v1/branding/logo" if record.logo_bytes else (DEFAULT_LOGO if is_default else None),
        "favicon_url": (
            "/api/v1/branding/logo" if record.logo_bytes else
            ("/static/brand/favicon.svg" if is_default else "/static/brand/neutral-favicon.svg")
        ),
        "custom_logo": bool(record.logo_bytes),
    }


def admin_user(user_id: Annotated[str, Depends(current_user_id)]) -> str:
    ensure_workspace_admin(user_id)
    return user_id


@router.get("")
def public_brand() -> dict:
    try:
        with factory()() as db:
            return brand_view(settings_record(db))
    except (SQLAlchemyError, RuntimeError):
        # Do not expose DB connection details on the unauthenticated login page.
        raise HTTPException(503, "Branding unavailable") from None


@router.get("/logo")
def uploaded_logo() -> Response:
    try:
        with factory()() as db:
            record = settings_record(db)
            if not record or not record.logo_bytes or not record.logo_mime:
                raise HTTPException(404, "No custom logo")
            return Response(
                content=record.logo_bytes,
                media_type=record.logo_mime,
                headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
            )
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Branding unavailable") from None


@router.get("/access")
def admin_access(user_id: Annotated[str, Depends(current_user_id)]) -> dict:
    try:
        with factory()() as db:
            user = db.get(User, user_id)
            return {"is_admin": bool(user and user.is_active and user.is_admin)}
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Branding unavailable") from None


@router.put("")
def update_brand(payload: BrandingUpdate, _: Annotated[str, Depends(admin_user)]) -> dict:
    values = payload.model_dump()
    for key in ("product_name", "company_name", "tagline"):
        values[key] = values[key].strip()
        if not values[key] or any(ord(c) < 32 for c in values[key]):
            raise HTTPException(422, "Brand text cannot be blank or contain control characters")
    try:
        with factory()() as db:
            record = settings_record(db)
            if record is None:
                record = BrandSettings(id=1, **values)
                db.add(record)
            else:
                for key, value in values.items():
                    setattr(record, key, value)
            db.commit()
            db.refresh(record)
            return brand_view(record)
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Could not save branding") from None


class LogoUpload(BaseModel):
    content_base64: str = Field(min_length=16, max_length=720000)


def detect_logo(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 33:
        return "image/png"
    if data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 20:
        return "image/webp"
    return None


@router.put("/logo")
def update_logo(payload: LogoUpload, _: Annotated[str, Depends(admin_user)]) -> dict:
    try:
        raw = base64.b64decode(payload.content_base64, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(422, "Invalid image encoding") from None
    if len(raw) > MAX_LOGO or not (mime := detect_logo(raw)):
        raise HTTPException(422, "Upload a PNG, JPEG or WebP image under 512 KB")
    try:
        with factory()() as db:
            record = settings_record(db)
            if record is None:
                record = BrandSettings(
                    id=1, product_name=DEFAULT_PRODUCT, company_name=DEFAULT_COMPANY,
                    tagline=DEFAULT_TAGLINE, primary_color=DEFAULT_PRIMARY,
                    accent_color=DEFAULT_ACCENT,
                )
                db.add(record)
            record.logo_bytes = raw
            record.logo_mime = mime
            db.commit()
            return {"logo_url": "/api/v1/branding/logo", "custom_logo": True}
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Could not save logo") from None


@router.delete("/logo")
def clear_logo(_: Annotated[str, Depends(admin_user)]) -> dict:
    try:
        with factory()() as db:
            record = settings_record(db)
            if record is not None:
                record.logo_bytes = None
                record.logo_mime = None
                db.commit()
            return brand_view(record)
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Could not clear logo") from None


class BrandPackage(BaseModel):
    """Versioned, credential-free and self-contained customer brand transfer."""

    format: Literal["mad-mallard-brand-package"]
    schema_version: Literal[1]
    settings: BrandingUpdate
    logo_base64: str | None = Field(default=None, min_length=16, max_length=720000)


def parse_logo(encoded: str | None) -> tuple[bytes | None, str | None]:
    if encoded is None:
        return None, None
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(422, "Invalid logo encoding") from None
    if len(raw) > MAX_LOGO or not (mime := detect_logo(raw)):
        raise HTTPException(422, "Brand package logo must be PNG, JPEG or WebP under 512 KB")
    return raw, mime


@router.get("/export")
def export_brand(_: Annotated[str, Depends(admin_user)]) -> JSONResponse:
    try:
        with factory()() as db:
            record = settings_record(db)
            view = brand_view(record)
            settings = {key: view[key] for key in BrandingUpdate.model_fields}
            result = {
                "format": "mad-mallard-brand-package",
                "schema_version": 1,
                "settings": settings,
                "logo_base64": (
                    base64.b64encode(record.logo_bytes).decode("ascii")
                    if record and record.logo_bytes else None
                ),
            }
            return JSONResponse(
                content=result,
                headers={"Cache-Control": "no-store",
                         "Content-Disposition": 'attachment; filename="brand-package.json"'},
            )
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Could not export branding") from None


@router.put("/import")
def import_brand(
    payload: BrandPackage, _: Annotated[str, Depends(admin_user)]
) -> dict:
    """Validate entire package before committing any changes atomically."""
    values = payload.settings.model_dump()
    for key in ("product_name", "company_name", "tagline"):
        values[key] = values[key].strip()
        if not values[key] or any(ord(c) < 32 for c in values[key]):
            raise HTTPException(422, "Brand text cannot contain control characters or be blank")
    raw, mime = parse_logo(payload.logo_base64)
    try:
        with factory()() as db:
            record = settings_record(db)
            if record is None:
                record = BrandSettings(id=1, **values)
                db.add(record)
            else:
                for key, value in values.items():
                    setattr(record, key, value)
            record.logo_bytes = raw
            record.logo_mime = mime
            db.commit()
            db.refresh(record)
            return brand_view(record)
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "Could not import branding") from None
