"""Offline preflight for the round-5 Pro + PROMPT v1.2 session: real routing and SDK serialization, in-memory transport."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
LAUNCHER = ROOT / "fyp/tests/imp701/start_pro_v1_2_round5.zsh"
LIVE = ROOT / "fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live"
R4 = ROOT / ("fyp/results/phase7/imp701/pro-integration-20261204/live/requests/real/"
             "f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def outbound(checkpoint, evidence):
    import httpx2
    import openai
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.world_update import lifespan, router

    sent = []

    def handle(request):
        body = json.loads(request.content)
        sent.append({"url": str(request.url), "body": body})
        content = json.dumps({"decision": "no_update", "summary": "offline preflight", "operations": [], "runtime_adjustments": []})
        return httpx2.Response(200, json={"id": "offline", "created": 1, "object": "chat.completion", "model": body["model"],
                                          "choices": [{"index": 0, "finish_reason": "stop",
                                                       "message": {"role": "assistant", "content": content}}]})

    sdk = openai.AsyncOpenAI
    openai.AsyncOpenAI = lambda **kw: sdk(**kw, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle)))
    os.environ.update(FYP_G1_MODE="real", FYP_G1_PROFILE="deepseek_pro_integration_diagnostic", FYP_G1_PROMPT_VERSION="1.2",
                      FYP_G1_EVIDENCE_DIR=str(evidence), FYP_LLM_REAL_CALLS="1", FYP_LLM_API_KEY="offline-placeholder")
    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    url = "/v1/world/update"
    with TestClient(app) as http:
        receipt = http.post(url, json=checkpoint).json()
        while receipt["status"] == "running":
            time.sleep(0.02)
            receipt = http.get(receipt["poll_url"]).json()
        second = http.post(url, json=checkpoint | {"request_id": "second_checkpoint"})
        profile = app.state.g1_jobs.baseline.client.profile
        limits = app.state.g1_jobs.baseline.limits
    audit = json.loads(next((evidence / "real").glob("*.json")).read_text(encoding="utf-8"))
    return sent, receipt, second, profile, limits, audit


def launcher_guards():
    results = {}
    for name, args in {"no_argument": [], "wrong_argument": ["--yes"]}.items():
        proc = subprocess.run(["zsh", str(LAUNCHER), *args], capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
        results[name] = {"exit_code": proc.returncode, "stderr": proc.stderr.strip()}
    results["syntax_check_exit_code"] = subprocess.run(["zsh", "-n", str(LAUNCHER)]).returncode
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    from app.contracts.baseline import BaselineProposal
    from app.contracts.world import ContentDefinitions
    from app.llm.accounting import ceiling_cost
    from app.llm.prompts import SHARED_PATCH_DELETE_SEMANTICS
    from app.services.single_agent import PROMPT, PROMPT_V1_1, PROMPT_V1_2, compact
    from app.services.validation_rules import HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_CONTENT_FIELDS

    r4_bytes = R4.read_bytes()
    checkpoint = json.loads(r4_bytes)["world_context"]
    fields = dict(context=compact(checkpoint), schema=compact(BaselineProposal.model_json_schema()),
                  entities=compact(ContentDefinitions.model_json_schema()),
                  mutable=compact(HISTORY_MUTABLE_CONTENT_FIELDS), append_only=compact(HISTORY_APPEND_ONLY_FIELDS))
    expected_messages, expected_sha = PROMPT_V1_2.render(**fields)
    _, v1_1_sha = PROMPT_V1_1.render(**fields)
    with tempfile.TemporaryDirectory() as tmp:
        sent, receipt, second, profile, limits, audit = outbound(checkpoint, Path(tmp))
    body = sent[0]["body"]
    system = body["messages"][0]["content"]
    rule = SHARED_PATCH_DELETE_SEMANTICS.replace("{{", "{").replace("}}", "}")
    estimated = audit["model_call"]["input_size"]["estimated_tokens"]
    ceiling = ceiling_cost(limits.max_input_tokens, profile.max_output_tokens, profile.pricing)
    guards = launcher_guards()
    checks = {
        "default_prompt_still_v1_1": PROMPT is PROMPT_V1_1,
        "v1_1_hash_on_r4_context_unchanged": v1_1_sha == json.loads(r4_bytes)["model_call"]["prompt"]["sha256"],
        "exactly_one_upstream_request": len(sent) == 1,
        "second_checkpoint_refused_429": second.status_code == 429,
        "outbound_messages_equal_v1_2_render": body["messages"] == expected_messages,
        "outbound_contains_delete_rule": rule in system and '{"existing_key": "__DELETE__"}' in system,
        "audit_prompt_v1_2_hash": audit["model_call"]["prompt"] == {"prompt_id": "single_agent_baseline", "version": "1.2", "sha256": expected_sha},
        "requested_config_prompt_version_1_2": audit["model_call"]["requested_config"]["prompt_version"] == "1.2",
        "model_deepseek_v4_pro": body["model"] == "deepseek-v4-pro",
        "thinking_disabled": body.get("thinking") == {"type": "disabled"},
        "max_tokens_2048": body["max_tokens"] == 2048 and profile.max_output_tokens == 2048,
        "zero_retries": profile.retry.max_network_retries == 0 and profile.retry.max_format_retries == 0
                        and audit["budget"]["retries"] == 0,
        "layer_b_and_rq2_off": not audit["layer_b"]["enabled"] and not audit["rq2_repair_enabled"],
        "estimate_within_40000": estimated <= limits.max_input_tokens == 40000,
        "cost_cap_0_06091008": limits.max_cost == 0.06091008 and ceiling <= limits.max_cost,
        "placeholder_key_not_in_audit": "offline-placeholder" not in json.dumps(audit),
        "launcher_requires_authorization": all(guards[k]["exit_code"] == 2 for k in ("no_argument", "wrong_argument")),
        "launcher_syntax_ok": guards["syntax_check_exit_code"] == 0,
        "live_directory_absent_before_session": not LIVE.exists(),
    }
    report = {
        "label": "ROUND5_OFFLINE_PREFLIGHT (no real API request; in-memory transport with placeholder key)",
        "context_source": {"path": str(R4.relative_to(ROOT)), "sha256": sha(r4_bytes),
                           "note": "R4 S1 checkpoint as proxy; the live estimate depends on the actual session context"},
        "prompt": {"version": "1.2", "sha256_on_r4_context": expected_sha, "v1_1_sha256_on_r4_context": v1_1_sha,
                   "system_message_sha256": sha(system.encode()), "system_message_chars": len(system),
                   "delete_rule_rendered": rule},
        "outbound_request": {"url": sent[0]["url"], "keys": sorted(body), "model": body["model"],
                             "max_tokens": body["max_tokens"], "thinking": body.get("thinking"),
                             "response_format": body.get("response_format"), "stream": body.get("stream")},
        "budget": {"estimated_input_tokens": estimated, "max_input_tokens": limits.max_input_tokens,
                   "margin": limits.max_input_tokens - estimated, "max_calls": limits.max_calls,
                   "ceiling_cost_usd": ceiling, "max_cost_usd": limits.max_cost},
        "termination_status_with_offline_response": receipt["termination_status"],
        "launcher": {"path": str(LAUNCHER.relative_to(ROOT)), "sha256": sha(LAUNCHER.read_bytes()), "guards": guards,
                     "port": 8785, "live_directory": str(LIVE.relative_to(ROOT))},
        "checks": checks,
        "status": "PASS" if all(checks.values()) else "FAIL",
    }
    (out / "preflight.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "rendered_system_message_v1_2.txt").write_text(system, encoding="utf-8")
    print(json.dumps({"status": report["status"], "failed": [k for k, v in checks.items() if not v], "budget": report["budget"],
                      "prompt_sha256": expected_sha}, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
