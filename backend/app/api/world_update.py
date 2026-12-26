"""Single-worker, in-memory checkpoint jobs. Each receipt is bound to one full input."""
import asyncio
import hashlib
import json
import math
import os
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.api.validate import MAX_REQUEST_BYTES
from app.core.version import SUPPORTED_CONTRACT_VERSIONS
from app.llm.client import CancellationToken
from app.llm.redaction import redact
from app.services.adventure_session import (
    PER_CALL_ENV, SESSION_MODES, AdventureSessions, SessionLimits, adventure_per_call_limits, adventure_profile_update,
    session_key, uncapped_adventure,
)
from app.services.godot_export_validation import validate_world_context
from app.services.raw_json import JsonBoundaryError, parse_json_text
from app.services.single_agent import (
    LIMITS, PRO_DIAGNOSTIC_PROFILE, REAL_PROFILE_LIMITS, SingleAgentBaseline, compact, development_client, replay_limits,
    select_prompt,
)

SOURCE_FOR_MODE = {"mock": "MOCK_PLAYTEST_OUTPUT"}

router = APIRouter(prefix="/v1/world/update")
FORBIDDEN = frozenset("""ground_truth evaluation_ground_truth expected_evaluation_score preset_story_answer
expected_validation_constraints correct_repair_scope reference_repair_patch allowed_repair_alternatives
confirmed_conflicts expected_conflict_labels valid_original_candidate_ops valid_existing_entities
expected_impact_set must_inspect_entities objectively_invalidated_entities must_modify_entities optionally_modifiable_entities
protected_existing_entities must_update_entities acceptable_alternative_updates oracle_result""".split())


def contains_evaluation_data(value):
    if isinstance(value, dict):
        return any(key.lower() in FORBIDDEN or contains_evaluation_data(child) for key, child in value.items())
    return isinstance(value, list) and any(contains_evaluation_data(child) for child in value)


def proposal_summary(audit):
    """What the model proposed (intent and operation targets), for the researcher status HUD only.
    Godot never uses it to accept or apply anything; acceptance stays with the envelope."""
    b0 = audit.get("b0")
    if not isinstance(b0, dict):
        if audit.get("coordination_error"):
            return {"model_error": audit["coordination_error"]["code"]}
        call = audit.get("model_call") or {}
        return {"model_error": call.get("error_class") or call.get("status")} if call else None
    operations = []
    for op in b0.get("operations") or []:
        patch = op.get("patch") if isinstance(op.get("patch"), dict) else {}
        operations.append({"op": op.get("op"), "domain": op.get("domain"), "target_id": op.get("target_id"),
                           "name": patch.get("name") or patch.get("title")})
    return {"generation_intent": b0.get("generation_intent"), "operations": operations,
            "runtime_adjustments": len(b0.get("runtime_adjustments") or [])}


def error(status, code, detail=None):
    return JSONResponse({"error_code": code, "detail": detail}, status_code=status)


@dataclass
class Job:
    request_id: str
    fingerprint: str
    receipt: str
    timeout: float
    token: CancellationToken = field(default_factory=CancellationToken)
    status: str = "running"
    reason: str | None = None
    envelope: dict | None = None
    audit: dict = field(default_factory=dict)
    task: asyncio.Task | None = None
    # Label of the output this response carries; a cancelled request carries none.
    source: dict | None = None

    def response(self):
        path = "/v1/world/update/" + self.request_id
        return {"request_id": self.request_id, "poll_url": path + "?receipt=" + self.receipt,
                "cancel_url": path + "/cancel?receipt=" + self.receipt, "status": self.status,
                "total_update_timeout_sec": self.timeout, "termination_status": self.reason,
                "error_code": self.reason if self.status in ("failed", "rejected", "cancelled") else None,
                "model_usage": (self.audit.get("budget") or {}) if self.status not in ("running", "cancelled") else {},
                "envelope": self.envelope, "validation_report": (self.audit.get("validation") or {}).get("validation_report"),
                "generation_source": self.source,
                "proposal_summary": None if self.status in ("running", "cancelled") else proposal_summary(self.audit)}


class Jobs:
    def __init__(self, baseline, directory, *, one_shot=False, mode="mock", sessions=None, opening_limit=None):
        if one_shot and sessions is not None:
            raise ValueError("one-shot and adventure sessions are exclusive")
        self.baseline = baseline
        self.directory = directory
        self.entries = {}
        self.one_shot = one_shot
        self.mode = mode
        self.sessions = sessions
        # None disables the opening gate. Zero keeps the gate with no attempt cap.
        self.opening_limit = opening_limit
        self.openings = {}

    def generation_source(self, request_id, audit=None):
        if (audit or {}).get("architecture_id") == "G4":
            calls = audit["model_calls"]
            if self.mode == "mock":
                label = "MOCK_MULTI_AGENT_OUTPUT"
            elif any(call["mode"] == "REAL_MODEL_CALL" and call.get("raw_text") is not None for call in calls):
                label = "REAL_MODEL_OUTPUT"
            elif any(call["mode"] == "REAL_MODEL_CALL_BLOCKED" for call in calls):
                label = "REAL_CALL_BLOCKED"
            else:
                label = "REAL_CALL_NO_OUTPUT"
            return {"label": label, "architecture_id": "G4"}
        if self.mode == "real":
            call = (audit or {}).get("model_call") or {}
            if call.get("mode") == "REAL_MODEL_CALL" and call.get("raw_text") is not None:
                return {"label": "REAL_MODEL_OUTPUT"}
            label = "REAL_CALL_BLOCKED" if call.get("mode") == "REAL_MODEL_CALL_BLOCKED" else "REAL_CALL_NO_OUTPUT"
            return {"label": label}
        source = getattr(self.baseline.client, "generation_source", None)
        if callable(source):
            return source(request_id)
        return {"label": SOURCE_FOR_MODE.get(self.mode, "UNKNOWN")}

    async def run(self, job, context):
        try:
            if self.opening_limit is not None and context["player_observation"]["action_type"] == "opening_completed":
                status, reason, envelope = await self.baseline.generate(context, job.token, job.audit, require_opening=True)
            else:
                status, reason, envelope = await self.baseline.generate(context, job.token, job.audit)
            if envelope is not None and self.mode == "real" and envelope["provenance"]["label"] != "REAL_MODEL_CALL":
                status, reason, envelope = "failed", "GENERATION_SOURCE_MISMATCH", None
        except Exception as exc:
            status, reason, envelope = "failed", "GENERATION_SERVICE_ERROR", None
            job.audit["service_error"] = type(exc).__name__ + ": " + str(exc)
        if job.token.cancelled:
            status, reason, envelope = "cancelled", "REQUEST_CANCELLED", None
        job.audit.update(status=status, termination_status=reason, request_id=job.request_id,
                         generation_source=self.generation_source(job.request_id, job.audit))
        try:
            self.directory.mkdir(exist_ok=True, parents=True)
            path = self.directory / (job.fingerprint + ".json")
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(redact(job.audit), ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(path)
        except OSError:
            status, reason, envelope = "failed", "EVIDENCE_WRITE_FAILED", None
        job.status, job.reason, job.envelope = status, reason, envelope
        job.source = None if status == "cancelled" else job.audit.get("generation_source")
        if self.sessions is not None:
            self.sessions.settle(job.request_id, status, reason, job.audit)


@asynccontextmanager
async def lifespan(app):
    try:
        yield
    finally:
        jobs = getattr(app.state, "g1_jobs", None)
        if jobs is not None:
            for job in jobs.entries.values():
                if job.status == "running":
                    job.token.cancel()
            await asyncio.gather(*(job.task for job in jobs.entries.values() if job.task is not None))
            await jobs.baseline.client.aclose()


def jobs_for(request):
    if not hasattr(request.app.state, "g1_jobs"):
        architecture = os.environ.get("FYP_GENERATION_ARCHITECTURE", "G1")
        if architecture == "G4":
            request.app.state.g1_jobs = g4_jobs()
            return request.app.state.g1_jobs
        if architecture != "G1":
            raise ValueError("FYP_GENERATION_ARCHITECTURE must be G1 or G4")
        mode = os.environ.get("FYP_G1_MODE", "mock")
        directory = Path(os.environ.get("FYP_G1_EVIDENCE_DIR", "g1-runs")) / mode
        profile_id = os.environ.get("FYP_G1_PROFILE", "deepseek_flash_dev")
        prompt_version = os.environ.get("FYP_G1_PROMPT_VERSION") or None
        prompt = select_prompt(prompt_version)
        if mode != "real" and any(os.environ.get(name) for name in PER_CALL_ENV.values()):
            raise ValueError(f"{', '.join(PER_CALL_ENV.values())} apply to real adventure sessions only")
        client = development_client(mode, profile_id, prompt_version, adventure_profile_update() if mode == "real" else None)
        limits = (REAL_PROFILE_LIMITS[profile_id] if mode == "real"
                  else replay_limits(os.environ.get("FYP_G1_REPLAY_LIMITS")) if mode == "replay" else LIMITS)
        if mode == "real":
            limits = adventure_per_call_limits(limits, client.profile.pricing)
        sessions = adventure_sessions(mode, profile_id, prompt_version, limits, directory)
        baseline = SingleAgentBaseline(client, limits, prompt)
        opening_limit = None
        if sessions is not None or (mode == "replay" and os.environ.get("FYP_G1_OPENING_GATE") == "1"):
            configured = os.environ.get("FYP_G1_OPENING_MAX_ATTEMPTS")
            session_limit = sessions.limits.max_calls_per_session if sessions is not None else None
            if sessions is not None and uncapped_adventure(os.environ):
                opening_limit = 0
            elif configured:
                opening_limit = int(configured)
                if opening_limit < 1:
                    raise ValueError("FYP_G1_OPENING_MAX_ATTEMPTS must be a positive integer")
                if session_limit is not None:
                    opening_limit = min(opening_limit, session_limit)
            elif os.environ.get("FYP_G1_UNCAPPED_OPENING") == "1":
                opening_limit = 0
            else:
                opening_limit = session_limit or 2
        request.app.state.g1_jobs = Jobs(baseline, directory, one_shot=mode == "real" and sessions is None, mode=mode,
                                         sessions=sessions, opening_limit=opening_limit)
    return request.app.state.g1_jobs


def g4_jobs():
    from app.services.multi_agent import MultiAgentGenerator
    from app.services.task_coordination import MAX_PARALLEL_TASKS, MAX_TASKS

    mode = os.environ.get("FYP_G4_MODE", "mock")
    directory = Path(os.environ.get("FYP_G4_EVIDENCE_DIR", "g4-runs")) / mode
    sessions, opening_limit = None, 0
    if mode == "mock":
        from app.services.g4_mock import scripted_g4_client

        client = scripted_g4_client(os.environ["FYP_G4_MOCK_SCRIPT"])
        max_cost = None
    elif mode == "real":
        max_cost = float(os.environ["FYP_G4_MAX_CHECKPOINT_COST_USD"])
        if not math.isfinite(max_cost) or max_cost <= 0:
            raise ValueError("FYP_G4_MAX_CHECKPOINT_COST_USD must be positive and finite")
        if "FYP_G4_SESSION_MAX_CHECKPOINTS" in os.environ:
            session_cost = float(os.environ["FYP_G4_SESSION_MAX_COST_USD"])
            if not math.isfinite(session_cost):
                raise ValueError("FYP_G4_SESSION_MAX_COST_USD must be finite")
            sessions = AdventureSessions(SessionLimits(
                max_sessions=1, max_calls_per_session=int(os.environ["FYP_G4_SESSION_MAX_CHECKPOINTS"]),
                max_cost_usd_per_session=session_cost, per_call_max_cost_usd=max_cost,
            ), directory)
        client = development_client("real", profile_update={
            "concurrency_limit": MAX_PARALLEL_TASKS,
            "max_output_tokens": int(os.environ.get("FYP_G4_MAX_MODEL_OUTPUT_TOKENS", "2048")),
        })
        opening_limit = 1
    else:
        raise ValueError("FYP_G4_MODE must be mock or real")
    max_calls = 1 + 2 * (1 + MAX_TASKS)
    limits = LIMITS.model_copy(update={
        "max_calls": max_calls, "max_concurrent_calls": MAX_PARALLEL_TASKS,
        "max_input_tokens": 1_000_000, "max_output_tokens": max_calls * client.profile.max_output_tokens,
        "max_rq1_replans": 1, "max_cost": max_cost, "cost_currency": "USD" if max_cost is not None else None,
    })
    return Jobs(MultiAgentGenerator(client, limits), directory, one_shot=mode == "real" and sessions is None,
                mode=mode, sessions=sessions, opening_limit=opening_limit)


def adventure_sessions(mode, profile_id, prompt_version, limits, directory, environ=None):
    env = os.environ if environ is None else environ
    session_mode = env.get("FYP_G1_SESSION_MODE", "one_shot")
    if session_mode not in SESSION_MODES:
        raise ValueError(f"FYP_G1_SESSION_MODE must be one of {SESSION_MODES}")
    if session_mode == "one_shot":
        return None
    if mode != "real":
        raise ValueError("adventure sessions apply to FYP_G1_MODE=real only")
    if profile_id == PRO_DIAGNOSTIC_PROFILE:
        raise ValueError("the Pro diagnostic profile is restricted to the IMP-701 herb-quest checkpoint")
    if not prompt_version:
        raise ValueError("adventure sessions need an explicit FYP_G1_PROMPT_VERSION")
    if env.get("FYP_G1_REPLAY_SCRIPT"):
        raise ValueError("a replay script must not be configured for a real adventure session")
    return AdventureSessions.from_env(limits, directory, env)


@router.post("")
async def submit(request: Request):
    body = await request.body()
    if len(body) > MAX_REQUEST_BYTES:
        return error(413, "REQUEST_TOO_LARGE")
    try:
        context = parse_json_text(body, expected_top_level=dict, allow_code_fence=False, max_bytes=MAX_REQUEST_BYTES).value
    except JsonBoundaryError as exc:
        return error(422, "VALIDATION_SCHEMA_ERROR", exc.code)
    rid = context.get("request_id")
    if not isinstance(rid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,200}", rid):
        return error(422, "VALIDATION_SCHEMA_ERROR", "request_id must be a URL-safe identifier")
    if contains_evaluation_data(context):
        return error(422, "VALIDATION_SCHEMA_ERROR", "evaluation data in generation input")
    snap = context.get("world_snapshot")
    if not isinstance(snap, dict):
        return error(422, "VALIDATION_SCHEMA_ERROR", "world_snapshot required")
    if any(v not in SUPPORTED_CONTRACT_VERSIONS for v in (context.get("contract_version"), snap.get("contract_version"), snap.get("schema_version"))):
        return error(422, "CONTRACT_VERSION_UNSUPPORTED")
    check = validate_world_context(context)
    if check["status"] != "PASS":
        return error(422, "VALIDATION_SCHEMA_ERROR", check)
    obs = context["player_observation"]
    if (snap["state_stage"] != "S1_POST_PLAYER_ACTION" or obs["world_version_after"] != snap["world_version"]
            or obs["world_version_before"] + 1 != obs["world_version_after"] or not obs["committed_state_deltas"]):
        return error(422, "STALE_WORLD_VERSION", "checkpoint needs the committed action matching S1")
    jobs = jobs_for(request)
    # No await between lookup and publication on the single uvicorn event loop.
    fingerprint = hashlib.sha256(compact(context).encode()).hexdigest()
    job = jobs.entries.get(rid)
    if job is not None and job.fingerprint != fingerprint:
        return error(409, "REQUEST_ID_CONFLICT")
    if job is None:
        if jobs.one_shot and jobs.entries:
            return error(429, "BUDGET_EXHAUSTED", "single-checkpoint real development session")
        opening_key = None
        if jobs.opening_limit is not None and obs["action_type"] == "opening_completed":
            opening_key = session_key(rid)
            identity = hashlib.sha256(compact({k: v for k, v in context.items() if k != "request_id"}).encode()).hexdigest()
            previous, count = jobs.openings.get(opening_key, (identity, 0))
            if previous != identity:
                return error(409, "OPENING_BASE_MISMATCH")
            if jobs.opening_limit > 0 and count >= jobs.opening_limit:
                return error(429, "OPENING_ATTEMPT_BUDGET_EXHAUSTED")
        uncapped_opening = opening_key is not None and jobs.opening_limit == 0
        if jobs.sessions is not None:
            refusal = jobs.sessions.admit(rid, context, uncapped_opening=uncapped_opening)
            if refusal is not None:
                return error(*refusal)
        if jobs.baseline.client.profile.profile_id == PRO_DIAGNOSTIC_PROFILE and not (
            context.get("checkpoint_type") == "quest_milestone" and obs["action_type"] == "quest_completed"
            and "quest_gen_herb_quest" in obs.get("target_ids", [])
        ):
            return error(422, "DIAGNOSTIC_CHECKPOINT_MISMATCH", "requires completion of the herb quest")
        job = Job(rid, fingerprint, hashlib.sha256(body).hexdigest(), jobs.baseline.limits.max_wall_clock_s)
        jobs.entries[rid] = job
        if opening_key is not None:
            jobs.openings[opening_key] = (identity, count + 1)
            job.audit["opening_attempt"] = count + 1
            job.audit["uncapped_opening"] = uncapped_opening
        job.task = asyncio.create_task(jobs.run(job, context))
    return JSONResponse(job.response(), status_code=202 if job.status == "running" else 200)


def lookup(request, rid, receipt):
    job = jobs_for(request).entries.get(rid)
    if job is None or job.receipt != receipt:
        return None
    return job


@router.get("/{request_id}")
async def poll(request: Request, request_id: str, receipt: str = ""):
    job = lookup(request, request_id, receipt)
    return job.response() if job else error(404, "REQUEST_NOT_FOUND")


@router.post("/{request_id}/cancel")
async def cancel(request: Request, request_id: str, receipt: str = ""):
    job = lookup(request, request_id, receipt)
    if job is None:
        return error(404, "REQUEST_NOT_FOUND")
    if job.status == "running":
        job.token.cancel()
        job.status, job.reason = "cancelled", "REQUEST_CANCELLED"
    return job.response()
