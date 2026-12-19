"""Reviewed ZIP staging must never modify the original project."""
import zipfile

import pytest

from scripts import run_reviewed_tests as reviewed


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return path


def test_reviewed_snapshot_isolated_and_cleaned(tmp_path, monkeypatch):
    original = tmp_path / "original.py"
    original.write_text("old")
    archive = make_zip(tmp_path / "reviewed.zip", [
        ("demo/main.py", "new"), ("demo/tests/test_main.py", "import unittest"),
    ])
    roots = []

    def fake_run(root, name):
        roots.append(root)
        assert name == "demo"
        assert (root / name / "main.py").read_text() == "new"
        return 0, "Ran 1 test"

    monkeypatch.setattr(reviewed, "run_tests", fake_run)
    status, output = reviewed.run_reviewed(archive)
    assert status == 0
    assert "SHA-256:" in output
    assert original.read_text() == "old"
    assert not roots[0].exists()


@pytest.mark.parametrize("name", [
    "../escape.py", "demo/../escape.py", "demo/.env", "demo/id.key",
    "/absolute.py", "demo/bad\\path.py", "other.py",
])
def test_unsafe_path_never_runs(tmp_path, monkeypatch, name):
    archive = make_zip(tmp_path / "bad.zip", [(name, "bad")])
    monkeypatch.setattr(reviewed, "run_tests", lambda *a: pytest.fail("must not run"))
    with pytest.raises(ValueError):
        reviewed.run_reviewed(archive)


def test_multiple_projects_rejected(tmp_path):
    archive = make_zip(tmp_path / "bad.zip", [("demo/a.py", ""), ("other/b.py", "")])
    with pytest.raises(ValueError):
        reviewed.run_reviewed(archive)


def test_size_limit(tmp_path, monkeypatch):
    archive = make_zip(tmp_path / "bad.zip", [("demo/a.py", "12345")])
    monkeypatch.setattr(reviewed, "MAX_FILE", 4)
    with pytest.raises(ValueError):
        reviewed.run_reviewed(archive)


def test_approval_required(monkeypatch):
    monkeypatch.setattr("sys.argv", ["run_reviewed_tests", "anything.zip"])
    monkeypatch.setattr(reviewed, "run_reviewed", lambda *a: pytest.fail("must not run"))
    with pytest.raises(SystemExit) as error:
        reviewed.main()
    assert error.value.code == 2
