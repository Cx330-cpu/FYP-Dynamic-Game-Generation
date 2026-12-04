"""
Shared Layer B semantic validator (IMP-602).

One implementation and one policy for every architecture. It judges a candidate world by
calling the shared ModelClient once (plus any explicit, profile-configured format retries),
then checks the model's evidence deterministically before anything becomes a ConflictRecord.
It never repairs, rewrites, deletes or regenerates content and never proposes patches.

Status semantics (ValidationReport.semantic_status):
- PASSED            real model judged the candidate and reported no conflict;
- CONFLICTS_FOUND   at least one evidence-checked finding;
- UNCERTAIN         the model said UNCERTAIN, the call failed / timed out / was cancelled /
                    was blocked / exceeded budget, or a finding's evidence did not resolve.
                    A failed call is never turned into PASSED;
- MOCK_SIMULATED    a MockProvider produced the verdict: proves the call chain only;
- SKIPPED           nothing to judge (no effective content change).

Severity policy: a finding is BLOCKING only if it rests on an objective fact, its confidence
reaches `blocking_confidence`, it does not ask for further verification and every citation
resolves; otherwise it is a WARNING. All semantic findings carry CANDIDATE_SEMANTIC (or
SUSPECTED_UNCERTAIN) evidence status - never DETERMINISTICALLY_PROVEN.

Inputs are limited to the WorldContext, the bundle, the candidate world, the deterministic
findings and the bundle's generation_intent. Experiment ground truth, Oracle labels or
expected answers are not accepted by any parameter.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.contracts import ConflictCategory, ContentUpdateBundle, EvidenceStatus, ValidationMode, WorldContext
from app.llm.budget import BudgetLimits, ExecutionBudget
from app.llm.client import CancellationToken, ModelCallResult, ModelClient, ModelRequest
from app.llm.prompts import SEMANTIC_VALIDATION, PromptTemplate
from app.llm.structured_output import schema_text
from app.services.patch_semantics import flatten_dot_paths
from app.services.references import entity_index
from app.services.validation_rules import BLOCKING, WARNING, Finding

LAYER_SEM = "LAYER_B_SEMANTIC"

SemanticConflictType = Literal[
    "WORLD_FACT_CONTRADICTION",
    "CHARACTER_KNOWLEDGE_VIOLATION",
    "GAME_RULE_CONTRADICTION",
    "PLAYER_ACTION_CONTRADICTION",
    "CROSS_DOMAIN_CONTRADICTION",
    "INTENT_MISMATCH",
]


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SemanticFindingOutput(_Closed):
    conflict_type: SemanticConflictType
    involved_entities: List[str]
    involved_operations: List[str]
    cited_world_paths: List[str]  # dot-paths into world_snapshot (S1)
    cited_candidate_paths: List[str]  # dot-paths into the candidate world snapshot
    basis: Literal["OBJECTIVE_FACT", "SEMANTIC_JUDGEMENT"]
    confidence: float = Field(ge=0.0, le=1.0)
    needs_further_verification: bool
    explanation: str = Field(min_length=1)


class SemanticValidationOutput(_Closed):
    """Model output contract for semantic validation (a judgement, not game content)."""

    verdict: Literal["NO_CONFLICT", "CONFLICTS_FOUND", "UNCERTAIN"]
    findings: List[SemanticFindingOutput]
    summary: str

    @model_validator(mode="after")
    def _consistent(self) -> "SemanticValidationOutput":
        if self.verdict == "NO_CONFLICT" and self.findings:
            raise ValueError("verdict NO_CONFLICT must not list findings")
        if self.verdict == "CONFLICTS_FOUND" and not self.findings:
            raise ValueError("verdict CONFLICTS_FOUND requires at least one finding")
        return self


@dataclass(frozen=True)
class SemanticPolicy:
    enabled: bool = True
    prompt: PromptTemplate = SEMANTIC_VALIDATION
    timeout_s: float = 120.0
    max_calls: int = 1
    max_total_tokens: Optional[int] = None
    blocking_confidence: float = 0.8
    on_uncertain: str = "report_uncertain"  # the ValidationConfig.unknown_policy decides acceptance

    def public_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["prompt"] = {"prompt_id": self.prompt.prompt_id, "version": self.prompt.version}
        return d


@dataclass
class SemanticOutcome:
    status: str
    reason: str
    mode: ValidationMode
    findings: List[Finding] = field(default_factory=list)
    call: Optional[ModelCallResult] = None
    evidence_checks: List[Dict[str, Any]] = field(default_factory=list)
    policy: Dict[str, Any] = field(default_factory=dict)
    prompt_sha256: Optional[str] = None

    def trace(self) -> Dict[str, Any]:
        return {
            "policy": self.policy,
            "prompt_sha256": self.prompt_sha256,
            "evidence_checks": self.evidence_checks,
            "call": self.call.public_dict() if self.call is not None else None,
        }


_BRACKET_INDEX = re.compile(r"\[(\d+)\]")


def canonical_path(path: str) -> str:
    """Rewrite list-index brackets to dot form (a.b[1].c -> a.b.1.c); prefixes are never guessed or added."""
    return _BRACKET_INDEX.sub(r".\1", path).lstrip(".")


def _resolves(root: Any, path: str) -> bool:
    if not path:
        return False
    node = root
    for part in canonical_path(path).split("."):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            return False
    return True


def changed_paths(s1: Mapping[str, Any], cand: Optional[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    if cand is None:
        return []
    a = flatten_dot_paths({k: v for k, v in s1.items() if k != "state_hash"})
    b = flatten_dot_paths({k: v for k, v in cand.items() if k != "state_hash"})
    out = []
    for path in sorted(set(a) | set(b)):
        before, after = a.get(path, "<absent>"), b.get(path, "<absent>")
        if json.dumps(before, sort_keys=True, default=str) != json.dumps(after, sort_keys=True, default=str):
            out.append({"path": path, "before": before, "after": after})
    return out


def build_semantic_messages(context: WorldContext, bundle: ContentUpdateBundle, candidate: Optional[Mapping[str, Any]],
                            deterministic: Sequence[Finding], prompt: PromptTemplate = SEMANTIC_VALIDATION) -> Tuple[List[Dict[str, str]], str]:
    s1 = context.world_snapshot.model_dump(mode="json")
    det = [{"subtype": f.subtype, "severity": f.severity.value, "entities": list(f.entities), "field_path": f.field_path,
            "evidence": f.evidence} for f in deterministic]
    return prompt.render(
        world_context=json.dumps(context.model_dump(mode="json"), ensure_ascii=False, sort_keys=True),
        bundle=json.dumps(bundle.model_dump(mode="json"), ensure_ascii=False, sort_keys=True),
        changes=json.dumps(changed_paths(s1, candidate), ensure_ascii=False, sort_keys=True, default=str),
        deterministic=json.dumps(det, ensure_ascii=False, sort_keys=True),
        intent=bundle.generation_intent,
        schema=schema_text(SemanticValidationOutput),
    )


def check_evidence(out: SemanticFindingOutput, s1: Mapping[str, Any], cand: Optional[Mapping[str, Any]],
                   bundle: ContentUpdateBundle) -> Dict[str, Any]:
    known_entities = set(entity_index(s1)) | (set(entity_index(cand)) if cand else set()) | set(bundle.temp_id_map) | set(bundle.temp_id_map.values())
    known_entities |= {"player"}
    known_ops = {o.op_id for o in bundle.operations} | {a.adjustment_id for a in bundle.runtime_adjustments}
    problems: List[str] = []
    for e in out.involved_entities:
        if e not in known_entities:
            problems.append(f"unknown entity '{e}'")
    for o in out.involved_operations:
        if o not in known_ops:
            problems.append(f"unknown operation '{o}'")
    for p in out.cited_world_paths:
        if not _resolves(s1, p):
            problems.append(f"world path does not resolve in S1: '{p}'")
    for p in out.cited_candidate_paths:
        if cand is None or not _resolves(cand, p):
            problems.append(f"candidate path does not resolve: '{p}'")
    if not out.cited_world_paths and not out.cited_candidate_paths:
        problems.append("finding cites no world or candidate path")
    normalised = {p: canonical_path(p) for p in (*out.cited_world_paths, *out.cited_candidate_paths) if canonical_path(p) != p}
    return {"valid": not problems, "problems": problems, "normalised_paths": normalised}


class SemanticValidator:
    def __init__(self, client: ModelClient, policy: SemanticPolicy = SemanticPolicy()) -> None:
        self.client = client
        self.policy = policy

    async def validate(self, context: WorldContext, bundle: ContentUpdateBundle, candidate: Optional[Mapping[str, Any]],
                       deterministic: Sequence[Finding], *, budget: Optional[ExecutionBudget] = None,
                       cancel: Optional[CancellationToken] = None) -> SemanticOutcome:
        pol = self.policy
        is_mock = self.client.mode == "MOCK_MODEL_CALL"
        mode = ValidationMode.MOCK_SEMANTIC if is_mock else ValidationMode.REAL_LLM_SEMANTIC
        base = dict(mode=mode, policy=pol.public_dict())
        if not pol.enabled:
            return SemanticOutcome("SKIPPED", "semantic validation disabled by policy", **base)
        if candidate is None:
            return SemanticOutcome("SKIPPED", "no effective content change; nothing to judge", **base)
        messages, digest = build_semantic_messages(context, bundle, candidate, deterministic, pol.prompt)
        if budget is None:
            budget = ExecutionBudget(BudgetLimits(max_calls=pol.max_calls, max_total_tokens=pol.max_total_tokens), budget_id="semantic_validation")
        request = ModelRequest(prompt_id=pol.prompt.prompt_id, prompt_version=pol.prompt.version, prompt_sha256=digest,
                               messages=messages, stage="semantic_validation", caller="shared_validator")
        call = await self.client.invoke_structured(request, SemanticValidationOutput, budget=budget, cancel=cancel, deadline_s=pol.timeout_s)
        base.update(call=call, prompt_sha256=digest)
        if not call.ok:
            return SemanticOutcome("UNCERTAIN", f"semantic call {call.status}: {call.error_class} - {call.termination_reason}; "
                                                "no semantic judgement exists", **base)
        output: SemanticValidationOutput = call.parsed  # type: ignore[assignment]
        s1 = context.world_snapshot.model_dump(mode="json")
        findings: List[Finding] = []
        checks: List[Dict[str, Any]] = []
        unresolved = False
        for i, f in enumerate(output.findings):
            ev = check_evidence(f, s1, candidate, bundle)
            checks.append({"index": i, **ev})
            unresolved |= not ev["valid"]
            blocking = (ev["valid"] and f.basis == "OBJECTIVE_FACT" and f.confidence >= pol.blocking_confidence
                        and not f.needs_further_verification)
            status = EvidenceStatus.CANDIDATE_SEMANTIC if ev["valid"] and not f.needs_further_verification else EvidenceStatus.SUSPECTED_UNCERTAIN
            cites = f"world={f.cited_world_paths} candidate={f.cited_candidate_paths}"
            findings.append(Finding(
                category=ConflictCategory.SEMANTIC, subtype=f.conflict_type, severity=BLOCKING if blocking else WARNING, layer=LAYER_SEM,
                constraint=f"semantic:{f.conflict_type.lower()}", evidence=f"{f.explanation} [{cites}]"[:4000],
                entities=tuple(sorted(set(f.involved_entities))), operations=tuple(sorted(set(f.involved_operations))),
                evidence_status=status, stage="semantic_validation",
                epistemic_note=(f"model judgement ({'mock' if is_mock else 'real'}); basis={f.basis}; confidence={f.confidence}; "
                                f"needs_further_verification={f.needs_further_verification}"
                                + ("" if ev["valid"] else f"; evidence check failed: {'; '.join(ev['problems'])}")),
                details={"evidence_check": ev, "basis": f.basis, "confidence": f.confidence},
            ))
        base.update(findings=findings, evidence_checks=checks)
        if is_mock:
            status = "MOCK_SIMULATED" if output.verdict == "NO_CONFLICT" else ("UNCERTAIN" if output.verdict == "UNCERTAIN" or unresolved else "CONFLICTS_FOUND")
            return SemanticOutcome(status, f"mock provider verdict {output.verdict} (call-chain demonstration only)", **base)
        if output.verdict == "UNCERTAIN":
            return SemanticOutcome("UNCERTAIN", f"model verdict UNCERTAIN: {output.summary[:500]}", **base)
        if unresolved:
            return SemanticOutcome("UNCERTAIN", "model findings cite evidence that does not resolve in S1/candidate/bundle", **base)
        if output.verdict == "CONFLICTS_FOUND":
            return SemanticOutcome("CONFLICTS_FOUND", f"{len(findings)} semantic finding(s)", **base)
        return SemanticOutcome("PASSED", "model reported no semantic conflict", **base)
