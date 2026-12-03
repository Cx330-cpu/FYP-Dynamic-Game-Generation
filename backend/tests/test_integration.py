"""Minimal Python data-chain integration (success + failure); runs the production script end to end."""
from __future__ import annotations

import subprocess
import sys

from .conftest import BACKEND_ROOT

SCRIPT = BACKEND_ROOT / "scripts" / "run_integration_check.py"


def test_integration_script_all_steps_pass(tmp_path):
    proc = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "[FAIL]" not in proc.stdout
    assert "15/15 integration steps passed" in proc.stdout
