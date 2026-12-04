"""IMP-602 credential redaction and secret-handling rules."""
from __future__ import annotations

import subprocess
from pathlib import Path

from app.llm.redaction import redact, redact_text

from .imp602_support import BACKEND_ROOT, REPO_ROOT


def test_known_secret_values_are_scrubbed(monkeypatch):
    monkeypatch.setenv("FYP_LLM_API_KEY", "abcd1234efgh5678")
    assert "abcd1234efgh5678" not in redact_text("error: key abcd1234efgh5678 rejected")


def test_patterns_are_scrubbed():
    text = "Authorization: Bearer abc.def.ghi api_key=xyz123456789 sk-proj-ABCDEFGHIJKLMNOP"
    out = redact_text(text)
    for leaked in ("abc.def.ghi", "xyz123456789", "sk-proj-ABCDEFGHIJKLMNOP"):
        assert leaked not in out


def test_sensitive_keys_in_structures():
    out = redact({"headers": {"Authorization": "Bearer t0ken-value-123"}, "api_key": "k", "nested": [{"token": "v"}], "ok": 1})
    assert out["headers"]["Authorization"] == "[REDACTED]" and out["api_key"] == "[REDACTED]"
    assert out["nested"][0]["token"] == "[REDACTED]" and out["ok"] == 1


def test_env_example_has_no_real_values():
    text = (BACKEND_ROOT / ".env.example").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.strip().startswith("FYP_LLM_API_KEY"):
            assert line.split("=", 1)[1].strip() == ""
    assert "sk-" not in text


def test_dotenv_is_git_ignored():
    for path in (".env", "backend/.env"):
        res = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, capture_output=True)
        assert res.returncode == 0, path


def test_no_key_literal_in_llm_sources():
    for path in (BACKEND_ROOT / "app" / "llm").rglob("*.py"):
        src = path.read_text(encoding="utf-8")
        assert "sk-proj-" not in src and "sk-live" not in src, path
