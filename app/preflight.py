"""Static syntax preflight for reviewed proposals; never executes source code."""
import ast
import json
import tomllib
from pathlib import Path
from typing import Annotated
from xml.etree import ElementTree

from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_workspace_admin
from app.workspaces import ProposalRequest, view_file, workspace_root

router = APIRouter(
    prefix="/api/v1/workspaces", tags=["workspaces"],
    dependencies=[Depends(require_workspace_admin)],
)


def inspect_syntax(path: str, source: str) -> dict:
    extension = Path(path).suffix.lower()
    checkers = {
        ".py": ("Python", ast.parse),
        ".json": ("JSON", json.loads),
        ".toml": ("TOML", tomllib.loads),
        ".xml": ("XML", ElementTree.fromstring),
    }
    if extension not in checkers:
        return {
            "status": "not_checked", "language": "unsupported",
            "message": "No syntax parser is configured for this file type. Run its project tests.",
            "line": None, "column": None,
        }
    language, checker = checkers[extension]
    try:
        if extension == ".xml" and ("<!DOCTYPE" in source.upper() or "<!ENTITY" in source.upper()):
            raise ValueError("DOCTYPE and ENTITY declarations are not allowed in preflight")
        checker(source)
    except (SyntaxError, json.JSONDecodeError, tomllib.TOMLDecodeError,
            ElementTree.ParseError, ValueError) as exc:
        line = getattr(exc, "lineno", None)
        column = getattr(exc, "offset", None)
        if isinstance(exc, ElementTree.ParseError) and exc.position:
            line, column = exc.position
        return {
            "status": "failed", "language": language,
            "message": str(exc)[:220],
            "line": line, "column": column,
        }
    return {
        "status": "passed", "language": language,
        "message": f"{language} syntax parses successfully. This does not run tests or validate behavior.",
        "line": None, "column": None,
    }


@router.post("/{workspace}/preflight")
def preflight(
    workspace: str,
    payload: ProposalRequest,
    root: Annotated[Path, Depends(workspace_root)],
) -> dict:
    original = view_file(workspace, root, payload.path)
    if original["sha256"] != payload.baseline_sha256:
        raise HTTPException(409, "File changed; reload before running preflight")
    return {
        "workspace": workspace,
        "path": payload.path,
        "baseline_verified": True,
        "executed_code": False,
        **inspect_syntax(payload.path, payload.proposed_content),
    }
