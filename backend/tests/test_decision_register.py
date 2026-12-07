"""The research decision register is a single JSON source with a generated Markdown view."""
from __future__ import annotations

import json
import re
import subprocess
import sys

from .conftest import BACKEND_ROOT, REPO_ROOT

REGISTER = REPO_ROOT / "fyp" / "docs" / "research_decision_register.json"
FROZEN_PREFIXES = ("DD-", "DEC-", "ED-", "MI-", "U-")


def load():
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def test_ids_are_sequential_and_do_not_reuse_frozen_namespaces():
    decisions = load()["decisions"]
    ids = [d["id"] for d in decisions]
    assert ids == [f"RD-{n:03d}" for n in range(1, len(ids) + 1)]
    assert not any(i.startswith(FROZEN_PREFIXES) for i in ids)
    assert [d["label"] for d in decisions[:14]] == [f"Decision {c}" for c in "ABCDEFGHIJKLMN"]


def test_every_decision_has_the_required_fields_and_vocabulary():
    reg = load()
    vocab = reg["status_vocabulary"]
    required = {"id", "date", "title", "previous_decision", "current_decision", "rationale", "impacted_components",
                "impacted_documents", "decision_status", "implementation_status", "evidence", "supersedes",
                "requires_further_review"}
    for d in reg["decisions"]:
        assert required <= set(d), d["id"]
        assert d["decision_status"] in vocab["decision_status"], d["id"]
        assert d["implementation_status"] in vocab["implementation_status"], d["id"]
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", d["date"])
        for ref in d["supersedes"]:
            assert ref in {x["id"] for x in reg["decisions"]}


def test_human_verified_needs_human_evidence():
    for d in load()["decisions"]:
        if d["implementation_status"] == "Human-verified":
            assert any("playtest" in e.lower() for e in d["evidence"]), d["id"]


def test_imp701_status_and_dec_u10_are_unchanged():
    rd010 = next(d for d in load()["decisions"] if d["id"] == "RD-010")
    assert "PARTIAL - Accepted for progression" in rd010["current_decision"]
    issues = json.loads((REPO_ROOT / "fyp" / "docs" / "development_issue_register.json").read_text(encoding="utf-8"))
    assert [(d["id"], d["status"]) for d in issues["open_decisions"]] == [("DEC-U10", "Open")]


def test_markdown_view_is_generated_from_json(tmp_path):
    r = subprocess.run([sys.executable, str(BACKEND_ROOT / "scripts" / "render_decision_register.py"), "--check"],
                       cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("OK:")
