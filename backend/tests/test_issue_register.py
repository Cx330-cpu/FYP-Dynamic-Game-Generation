"""The global development issue register is the single source and its Markdown view is generated."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys

from app.core.hashing import compute_world_state_hash

from .conftest import BACKEND_ROOT, REPO_ROOT, TASK310_DIR

REGISTER = REPO_ROOT / "fyp" / "docs" / "development_issue_register.json"
FIXTURE_17 = TASK310_DIR / "examples" / "end_to_end_success" / "17_expected_s2_world_snapshot.json"


def load_register():
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def u_issue(issue_id):
    return next(i for i in load_register()["u_issues"] if i["id"] == issue_id)


def test_register_is_the_single_authoritative_list():
    reg = load_register()
    assert reg["authoritative"] is True
    assert [i["id"] for i in reg["u_issues"]] == [f"U-{n:02d}" for n in range(1, 12)]
    assert not any((REPO_ROOT / "fyp" / "docs" / "phase6").glob("issue_tracker*"))
    assert all(i["status"] != "Closed" for i in reg["u_issues"])


def test_markdown_view_is_generated_from_json(tmp_path):
    r = subprocess.run(
        [sys.executable, str(BACKEND_ROOT / "scripts" / "render_issue_register.py"), "--check"],
        cwd=tmp_path, capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("OK:")


def test_u11_entry_fields():
    u11 = u_issue("U-11")
    assert (u11["priority"], u11["problem"], u11["status"], u11["main_task"]) == (
        "P1", "Expected S2 Fixture Hash Mismatch", "Open", "IMP-401",
    )


def test_u11_fixture17_hash_evidence_is_current():
    evidence = u_issue("U-11")["evidence"]
    raw = FIXTURE_17.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == evidence["fixture_file_sha256"], "historical fixture 17 was modified"
    world = json.loads(raw)
    assert world["state_hash"] == evidence["recorded_state_hash"]
    assert compute_world_state_hash(world) == evidence["recomputed_state_hash"]
    assert evidence["recorded_state_hash"] != evidence["recomputed_state_hash"]
