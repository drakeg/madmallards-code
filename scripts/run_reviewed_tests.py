"""Explicit host-only testing of a reviewed workspace ZIP."""
import argparse
import hashlib
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from scripts.run_isolated_tests import VALID_NAME, run_tests

MAX_FILES = 1500
MAX_BYTES = 32 * 1024 * 1024
MAX_FILE = 8 * 1024 * 1024
DENIED = (".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3", ".db", ".kdbx")


def stage_archive(archive: Path, root: Path) -> str:
    """Extract only bounded regular files under a single safe project root."""
    total = 0
    names = set()
    project = None
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        if not entries or len(entries) > MAX_FILES:
            raise ValueError("Invalid archive file count")
        for entry in entries:
            parts = entry.filename.split("/")
            if (len(parts) < 2 or any(not part or part.startswith(".")
                    or ":" in part or "\\" in part or part.lower().endswith(DENIED)
                    for part in parts)):
                raise ValueError("Unsafe archive path")
            if not VALID_NAME.fullmatch(parts[0]) or parts[0].endswith("."):
                raise ValueError("Invalid project name")
            if project is None:
                project = parts[0]
            if parts[0] != project:
                raise ValueError("Archive must contain one project")
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if entry.is_dir() or mode not in (0, stat.S_IFREG):
                raise ValueError("Only regular files are allowed")
            key = str(PurePosixPath(*parts)).casefold()
            if key in names:
                raise ValueError("Duplicate archive path")
            names.add(key)
            total += entry.file_size
            if entry.file_size > MAX_FILE or total > MAX_BYTES:
                raise ValueError("Archive exceeds size limits")
            target = root.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with package.open(entry) as source:
                data = source.read(MAX_FILE + 1)
            if len(data) != entry.file_size:
                raise ValueError("Archive size mismatch")
            with target.open("xb") as destination:
                destination.write(data)
            target.chmod(0o644)
    return project


def run_reviewed(archive: Path) -> tuple[int, str]:
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > MAX_BYTES:
        raise ValueError("Expected a bounded regular ZIP file")
    # Copy once so the recorded digest identifies the exact tested archive.
    with tempfile.TemporaryDirectory(prefix="reviewed-tests-") as temporary:
        root = Path(temporary)
        data = archive.read_bytes()
        if len(data) > MAX_BYTES:
            raise ValueError("Archive exceeds size limits")
        snapshot = root / "reviewed.zip"
        snapshot.write_bytes(data)
        name = stage_archive(snapshot, root / "staged")
        status, output = run_tests(root / "staged", name)
        return status, f"Reviewed archive SHA-256: {hashlib.sha256(data).hexdigest()}\n{output}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--approve", action="store_true", help="Explicitly approve running reviewed code")
    args = parser.parse_args()
    if not args.approve:
        parser.error("Review the archive first, then explicitly pass --approve")
    try:
        status, output = run_reviewed(args.archive)
    except (ValueError, OSError, zipfile.BadZipFile, RuntimeError) as exc:
        parser.exit(1, f"Reviewed sandbox rejected: {exc}\n")
    print(output)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
