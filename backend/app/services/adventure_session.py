"""Real Single-Agent adventure sessions (IMP-702, U-29): several checkpoints in one goal-world
game session under an explicit session budget.

Each attempt has the real profile's per-call limits. Session admission caps the
number and worst-case cost of budgeted calls. An explicitly uncapped opening is
tracked separately so its usage remains visible and the continuation budget is
available on the first playable commit.
"""
import json
import math
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

from app.llm.accounting import ceiling_cost

GOAL_WORLD_ID = "world_goal_orbs_001"
SESSION_MODES = ("one_shot", "adventure")
PER_CALL_ENV = {"max_input_tokens": "FYP_G1_SESSION_MAX_INPUT_TOKENS",
                "max_output_tokens": "FYP_G1_SESSION_MAX_OUTPUT_TOKENS",
                "max_wall_clock_s": "FYP_G1_SESSION_MAX_WALL_CLOCK_S"}
PER_CALL_MINIMUM = {"max_input_tokens": 1000, "max_output_tokens": 256, "max_wall_clock_s": 10}


def uncapped_adventure(env):
    return env.get("FYP_G1_SESSION_MODE") == "adventure" and env.get("FYP_G1_UNCAPPED_ADVENTURE") == "1"


def adventure_overrides(environ=None):
    """Researcher-set per-call ceilings for adventure sessions; empty when none is set."""
    env = os.environ if environ is None else environ
    out = {}
    for field_name, name in PER_CALL_ENV.items():
        if field_name == "max_input_tokens" and uncapped_adventure(env):
            continue
        if env.get(name):
            value = int(env[name])
            if value < PER_CALL_MINIMUM[field_name]:
                raise ValueError(f"{name} must be at least {PER_CALL_MINIMUM[field_name]}")
            out[field_name] = value
    if out and env.get("FYP_G1_SESSION_MODE") != "adventure":
        raise ValueError(f"{', '.join(PER_CALL_ENV[f] for f in out)}: apply to FYP_G1_SESSION_MODE=adventure only")
    return out


def adventure_per_call_limits(per_call_limits, pricing, environ=None):
    """Per-call limits of an adventure session.

    Unset overrides keep the profile limits. Otherwise the input, output and wall-clock ceilings are
    replaced and the per-call cost ceiling is recomputed at the profile pricing (input ceiling + output
    ceiling, rounded up to 1e-5 USD), so every call is still bounded before it is sent. Calls and
    retries stay at the profile values. The one-shot mode cannot use the overrides."""
    env = os.environ if environ is None else environ
    over = adventure_overrides(env)
    if uncapped_adventure(env):
        return per_call_limits.model_copy(update={
            "max_input_tokens": None, "max_output_tokens": None, "max_total_tokens": None,
            "max_cost": None, "max_wall_clock_s": over.get("max_wall_clock_s", per_call_limits.max_wall_clock_s),
        })
    if not over:
        return per_call_limits
    limits = per_call_limits.model_copy(update=over)
    ceiling = ceiling_cost(limits.max_input_tokens, limits.max_output_tokens, pricing)
    if ceiling is None:
        raise ValueError("per-call overrides need confirmed profile pricing to bound the per-call cost")
    return limits.model_copy(update={"max_cost": math.ceil(ceiling * 1e5) / 1e5})


def adventure_profile_update(environ=None):
    """Model-profile fields that must follow the overrides: the requested output ceiling and the HTTP timeout."""
    over = adventure_overrides(environ)
    update = {}
    if "max_output_tokens" in over:
        update["max_output_tokens"] = over["max_output_tokens"]
    if "max_wall_clock_s" in over:
        update["request_timeout_s"] = float(over["max_wall_clock_s"])
    return update


def session_key(request_id):
    """Godot request IDs are '<run_id>_g<generation>_req_<world>_v<version>_<observation>'."""
    return request_id.split("_req_", 1)[0]


@dataclass(frozen=True)
class SessionLimits:
    max_sessions: int | None
    max_calls_per_session: int | None
    max_cost_usd_per_session: float | None
    per_call_max_cost_usd: float | None

    def __post_init__(self):
        caps = (self.max_sessions, self.max_calls_per_session, self.max_cost_usd_per_session, self.per_call_max_cost_usd)
        if all(cap is None for cap in caps):
            return
        if any(cap is None for cap in caps):
            raise ValueError("configure all four caps for a bounded adventure")
        if self.max_sessions < 1 or self.max_calls_per_session < 1:
            raise ValueError("adventure session limits must allow at least one session and one call")
        if not self.per_call_max_cost_usd or self.per_call_max_cost_usd <= 0:
            raise ValueError("adventure sessions need a per-call cost ceiling")
        if self.max_cost_usd_per_session < self.per_call_max_cost_usd:
            raise ValueError("the session cost cap is below one per-call cost ceiling")

    def as_dict(self):
        return {"max_sessions": self.max_sessions, "max_calls_per_session": self.max_calls_per_session,
                "max_cost_usd_per_session": self.max_cost_usd_per_session, "per_call_max_cost_usd": self.per_call_max_cost_usd,
                "admission": ("accounting only" if self.max_calls_per_session is None else
                              "budgeted calls require calls+1 <= max_calls and settled+reserved+per_call_max_cost <= max_cost")}


@dataclass
class Session:
    key: str
    calls_admitted: int = 0
    calls_sent: int = 0
    cost_settled_usd: float = 0.0
    uncapped_opening_calls: int = 0
    uncapped_opening_cost_usd: float = 0.0
    reserved: dict = field(default_factory=dict)
    entries: list = field(default_factory=list)
    refusals: list = field(default_factory=list)


class AdventureSessions:
    def __init__(self, limits, directory=None, world_id=GOAL_WORLD_ID):
        self.limits = limits
        self.directory = Path(directory) if directory is not None else None
        self.world_id = world_id
        self.sessions = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls, per_call_limits, directory=None, environ=None):
        env = os.environ if environ is None else environ
        if uncapped_adventure(env):
            return cls(SessionLimits(None, None, None, None), directory)
        missing = [k for k in ("FYP_G1_SESSION_MAX_CALLS", "FYP_G1_SESSION_MAX_COST_USD") if not env.get(k)]
        if missing:
            raise ValueError(f"adventure mode needs explicit {', '.join(missing)}")
        return cls(SessionLimits(max_sessions=int(env.get("FYP_G1_SESSION_MAX_SESSIONS", "1")),
                                 max_calls_per_session=int(env["FYP_G1_SESSION_MAX_CALLS"]),
                                 max_cost_usd_per_session=float(env["FYP_G1_SESSION_MAX_COST_USD"]),
                                 per_call_max_cost_usd=per_call_limits.max_cost), directory)

    def admit(self, request_id, context, *, uncapped_opening=False):
        """None when the call may start (and is reserved); otherwise (http_status, error_code, detail)."""
        meta = (context.get("world_snapshot") or {}).get("meta") or {}
        if meta.get("world_id") != self.world_id:
            return 422, "ADVENTURE_WORLD_MISMATCH", f"adventure sessions run in {self.world_id} only"
        key = session_key(request_id)
        lim = self.limits
        with self._lock:
            session = self.sessions.get(key)
            if session is None:
                if lim.max_sessions is not None and len(self.sessions) >= lim.max_sessions:
                    return self._refuse(None, request_id, f"session limit reached ({lim.max_sessions})")
                session = self.sessions[key] = Session(key)
            if lim.max_calls_per_session is not None and not uncapped_opening:
                if session.calls_admitted - session.uncapped_opening_calls >= lim.max_calls_per_session:
                    return self._refuse(session, request_id, f"call limit reached ({lim.max_calls_per_session})")
                reserved = sum(cost for cost, uncapped in session.reserved.values() if not uncapped)
                committed = session.cost_settled_usd - session.uncapped_opening_cost_usd + reserved
                if committed + lim.per_call_max_cost_usd > lim.max_cost_usd_per_session + 1e-12:
                    return self._refuse(session, request_id, f"cost cap: {committed:.6f} settled or reserved + "
                                        f"{lim.per_call_max_cost_usd} per-call ceiling > {lim.max_cost_usd_per_session}")
            session.calls_admitted += 1
            session.uncapped_opening_calls += int(uncapped_opening)
            session.reserved[request_id] = (lim.per_call_max_cost_usd or 0.0, uncapped_opening)
        self._write(session)
        return None

    def _refuse(self, session, request_id, why):
        if session is not None:
            session.refusals.append({"request_id": request_id, "reason": why})
            self._write(session)
        return 429, "SESSION_BUDGET_EXHAUSTED", why

    def settle(self, request_id, status, reason, audit):
        budget = audit.get("budget") or {}
        key = session_key(request_id)
        with self._lock:
            session = self.sessions.get(key)
            if session is None or request_id not in session.reserved:
                return
            _, uncapped_opening = session.reserved.pop(request_id)
            cost = float(budget.get("cost_used") or 0.0)
            session.cost_settled_usd += cost
            if uncapped_opening:
                session.uncapped_opening_cost_usd += cost
            session.calls_sent += int(budget.get("calls_sent") or 0)
            session.entries.append({"request_id": request_id, "status": status, "termination_status": reason,
                                    "calls_sent": budget.get("calls_sent"), "input_tokens": budget.get("input_tokens_used"),
                                    "output_tokens": budget.get("output_tokens_used"), "cost_usd": cost,
                                    "uncapped_opening": uncapped_opening, "refusals": budget.get("refusals"), "overruns": budget.get("overruns")})
        self._write(session)

    def ledger(self, key):
        s = self.sessions[key]
        return {"session": key, "world_id": self.world_id, "limits": self.limits.as_dict(), "calls_admitted": s.calls_admitted,
                "calls_sent": s.calls_sent, "cost_settled_usd": round(s.cost_settled_usd, 10),
                "cost_reserved_usd": round(sum(cost for cost, _ in s.reserved.values()), 10),
                "uncapped_opening_calls": s.uncapped_opening_calls,
                "uncapped_opening_cost_usd": round(s.uncapped_opening_cost_usd, 10),
                "entries": s.entries, "refusals": s.refusals}

    def _write(self, session):
        if self.directory is None:
            return
        path = self.directory / "sessions" / (session.key + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.ledger(session.key), ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)
