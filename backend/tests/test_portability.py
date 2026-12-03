"""U-08 portability checks for the production backend (not the historical docs scripts)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from .conftest import BACKEND_ROOT

SCANNED_SUFFIXES = {".py", ".toml", ".json", ".md", ".example", ".cfg", ".ini"}
SKIP_DIRS = {".venv", ".venv314", "__pycache__", ".pytest_cache", "build"}
FORBIDDEN = re.compile(r"/Users/|\\Users\\|Desktop[/\\]|tongbingwen|文献综述")


def _backend_files():
    for path in BACKEND_ROOT.rglob("*"):
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in path.relative_to(BACKEND_ROOT).parts):
            continue
        if path.is_file() and (path.suffix in SCANNED_SUFFIXES or path.name.startswith(".env")):
            yield path


def test_no_machine_specific_absolute_paths():
    offenders = []
    this_file = Path(__file__).resolve()
    for path in _backend_files():
        if path.resolve() == this_file:
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN.search(line):
                offenders.append(f"{path.relative_to(BACKEND_ROOT)}:{lineno}")
    assert offenders == []


def test_no_docs_imports_or_sys_path_hacks_in_app():
    for path in (BACKEND_ROOT / "app").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "sys.path" not in text, path
        assert not re.search(r"^\s*(from|import)\s+contracts\b", text, re.M), path
        assert "Task_3.10" not in text or path.name == "__init__.py", path


def _run_script(args, cwd, env=None):
    return subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True, timeout=120, env=env)


def test_scripts_run_from_unrelated_working_directory(tmp_path):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}
    r = _run_script([str(BACKEND_ROOT / "scripts" / "export_schemas.py"), "--check"], tmp_path, env)
    assert r.returncode == 0, r.stdout + r.stderr
    out_dir = tmp_path / "schemas_out"
    r = _run_script([str(BACKEND_ROOT / "scripts" / "export_schemas.py"), "--out", str(out_dir)], tmp_path, env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(list(out_dir.glob("*.schema.json"))) == 22
    r = _run_script([str(BACKEND_ROOT / "scripts" / "generate_hash_vectors.py"), "--check"], tmp_path, env)
    assert r.returncode == 0, r.stdout + r.stderr


def test_app_imports_without_docs_tree_on_path(tmp_path):
    code = (
        "import sys; sys.path=[p for p in sys.path if 'docs' not in p];"
        "import app.contracts, app.services.patch_processor, app.main;"
        "assert not any(m == 'contracts' or m.startswith('contracts.') for m in sys.modules);"
        "print('ok')"
    )
    env = dict(os.environ, PYTHONPATH=str(BACKEND_ROOT))
    r = _run_script(["-c", code], tmp_path, env)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stdout + r.stderr


def test_app_runs_with_fixtures_copied_elsewhere(tmp_path):
    """Integration script accepts an explicit fixtures directory, so it does not depend on repository layout."""
    import shutil

    fx = tmp_path / "fx"
    shutil.copytree(BACKEND_ROOT / "tests" / "fixtures", fx)
    r = _run_script([str(BACKEND_ROOT / "scripts" / "run_integration_check.py"), "--fixtures", str(fx)], tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
