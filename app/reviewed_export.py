"""Export a read-only repository with one reviewed change applied to a ZIP copy.

The source mount remains read-only; this endpoint never executes generated code.
"""
import io
import os
import zipfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.auth import require_workspace_admin
from app.workspaces import (
    ProposalRequest,
    allowed_name,
    preview_proposal,
    safe_path,
    view_file,
    workspace_root,
)

router = APIRouter(
    prefix="/api/v1/workspaces", tags=["workspaces"],
    dependencies=[Depends(require_workspace_admin)],
)

MAX_EXPORT_FILES = 1500
MAX_EXPORT_BYTES = 32 * 1024 * 1024
MAX_ONE_FILE = 8 * 1024 * 1024
DENIED_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3", ".db", ".kdbx")


def includable(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return False
    for part in relative.parts:
        if (not allowed_name(part) or part in {".", ".."} or
                ":" in part or "\\" in part or part.lower().endswith(DENIED_SUFFIXES)):
            return False
    return True


def build_reviewed_zip(root: Path, workspace: str, payload: ProposalRequest) -> bytes:
    baseline = view_file(workspace, root, payload.path)
    if baseline["sha256"] != payload.baseline_sha256:
        raise HTTPException(409, "File changed; reload before exporting")
    if baseline["content"] == payload.proposed_content:
        raise HTTPException(422, "The proposed file has no changes")
    # Invoke the same baseline/diff validation used by the preview UI.
    preview_proposal(workspace, payload, root)
    base = safe_path(root, workspace)
    candidate = safe_path(root, workspace, payload.path)
    if not includable(candidate, base):
        raise HTTPException(400, "Selected file cannot be included in a safe export")
    replacement = payload.proposed_content.encode("utf-8")
    count = 0
    total = 0
    found = False
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
        for current, directories, filenames in os.walk(base, topdown=True, followlinks=False):
            current_path = Path(current)
            directories[:] = [
                name for name in sorted(directories)
                if not (current_path / name).is_symlink()
                and includable(current_path / name, base)
            ]
            for filename in sorted(filenames):
                source = current_path / filename
                if source.is_symlink() or not source.is_file() or not includable(source, base):
                    continue
                try:
                    size = source.stat().st_size
                except OSError as exc:
                    raise HTTPException(422, "Unable to inspect workspace file") from exc
                if size > MAX_ONE_FILE:
                    raise HTTPException(413, "Workspace contains files too large to export")
                count += 1
                total += len(replacement) if source == candidate else size
                if count > MAX_EXPORT_FILES or total > MAX_EXPORT_BYTES:
                    raise HTTPException(413, "Workspace export exceeds file count or size limits")
                if source == candidate:
                    data = replacement
                    found = True
                else:
                    try:
                        data = source.read_bytes()
                    except OSError as exc:
                        raise HTTPException(422, "Workspace changed during export") from exc
                    if len(data) > MAX_ONE_FILE or len(data) != size:
                        raise HTTPException(409, "Workspace changed during export")
                if source == candidate and source.read_bytes() != baseline["content"].encode("utf-8"):
                    raise HTTPException(409, "Source file changed during export")
                package.writestr(f"{workspace}/{source.relative_to(base).as_posix()}", data)
    if not found:
        raise HTTPException(409, "Selected file disappeared during export")
    return output.getvalue()


@router.post("/{workspace}/export-reviewed")
def export_reviewed(
    workspace: str,
    payload: ProposalRequest,
    root: Annotated[Path, Depends(workspace_root)],
) -> Response:
    archive = build_reviewed_zip(root, workspace, payload)
    return Response(
        content=archive,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{workspace}-reviewed.zip"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
