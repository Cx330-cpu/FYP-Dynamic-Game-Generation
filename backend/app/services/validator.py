"""
SharedValidator (IMP-602): the single validation entry point shared by every architecture.

    Raw WorldContext + raw ContentUpdateBundle
      -> input contract validation (raw JSON kept, type-aware normalisation, exchange boundary)
      -> bundle-level engine capability check
      -> PatchProcessor (base CAS, $tmp_* resolution, protected paths, write sets,
         isolated projection, full candidate WorldSnapshot validation)
      -> referential integrity -> candidate engine compatibility -> world-state integrity
      -> bounded functional validation -> optional Layer B semantic validation
      -> SharedValidationResult (v1.2.1 ValidationReport + ConflictRecords + stage trace)

Guarantees: inputs are deep-copied and never mutated; nothing is committed; no content is
repaired or regenerated; Ground Truth is not an input; the rules do not depend on which
architecture calls them (there is no architecture parameter). A stage that did not run is
NOT_EXECUTED with a reason and is never reported as passed. Conflicts already present in S1
are reported as INFO baseline records and are not blamed on the candidate.

`validate_update` is synchronous; `avalidate_update` is the async variant for callers that
already run an event loop (the semantic stage awaits the ModelClient).
"""
from __future__ import annotations

import asyncio
import copy
import dataclasses
import hashlib
import json
import time
from enum import Enum
from typing import Any, Dict, Iterable, List, Literal, Mapping, Optional, Sequence, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field

from app.contracts import (
    ConflictCategory,
    ConflictRecord,
    ConflictSeverity,
    ContentUpdateBundle,
    EngineCapabilities,
    EvidenceStatus,
    PatchOp,
    ReadWriteOverlap,
    ValidationCheckSummary,
    ValidationMode,
    ValidationReport,
    WorldContext,
    WorldSnapshot,
)
from app.core.hashing import canonical_json_bytes
from app.services.contract_input import ContractIssue, validate_raw_contract
from app.services.functional_validation import FunctionalConfig, FunctionalResult, validate_functional
from app.services.patch_processor import PatchIssue, PatchResult, PatchStatus, process_bundle
from app.services.patch_semantics import flatten_dot_paths, paths_overlap
from app.services.raw_json import JsonBoundaryError, parse_json_text
from app.services.references import extract_references
from app.services.validation_rules import (
    BLOCKING,
    INFO,
    LAYER_DET,
    WARNING,
    Finding,
    check_bundle_capabilities,
    check_candidate_capabilities,
    check_engine_reserved,
    check_objective_items,
    check_references,
    check_spatial_layouts,
    check_state_integrity,
)

REAL_RUNTIME_CAPABILITIES = "REAL_RUNTIME_CAPABILITIES"
SYNTHETIC_TEST_CAPABILITIES = "SYNTHETIC_TEST_CAPABILITIES"

STAGES = (
    "input_contract",
    "base_snapshot",
    "bundle_engine_compatibility",
    "patch_processing",
    "referential_integrity",
    "engine_compatibility",
    "world_state_integrity",
    "functional_validation",
    "semantic_validation",
)
_STAGE_LAYER = {"functional_validation": "LAYER_A_FUNCTIONAL", "semantic_validation": "LAYER_B_SEMANTIC"}


class StageStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    NOT_EXECUTED = "NOT_EXECUTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class StageRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    status: StageStatus
    reason: str = ""
    duration_ms: float = 0.0
    finding_count: int = 0


@dataclasses.dataclass(frozen=True)
class ValidationConfig:
    """Deterministic validation configuration; identical for every architecture in an experiment."""

    functional: FunctionalConfig = FunctionalConfig()
    run_functional: bool = True
    unknown_policy: str = "reject"  # reject | accept_with_warning (applies to functional UNKNOWN and semantic UNCERTAIN)
    run_semantic_when_deterministic_fails: bool = False
    extra_protected_paths: Tuple[str, ...] = ()
    max_input_bytes: int = 2_000_000
    # Rule set IMP-702.1 (OBJECTIVE_ITEM_DEFINITION_IMMUTABLE); False reproduces the earlier rule set.
    objective_item_integrity: bool = True

    def fingerprint(self) -> str:
        fields = dataclasses.asdict(self)
        if not fields["objective_item_integrity"]:
            # the earlier rule set had no such field; its fingerprints must stay reproducible
            del fields["objective_item_integrity"]
        data = json.dumps(fields, sort_keys=True, default=str)
        return "sha256:" + hashlib.sha256(data.encode("utf-8")).hexdigest()


class ConflictTrace(BaseModel):
    """Service-level locator for one ConflictRecord (v1.2.1 has no field_path/fingerprint fields)."""

    conflict_id: str
    location_key: str
    fingerprint: str
    stage: str
    field_path: Optional[str] = None
    baseline: bool = False
    details: Dict[str, Any] = Field(default_factory=dict)


class SharedValidationResult(BaseModel):
    """Service-level result; not a v1.2.1 contract and not exported as a schema."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    validation_report: Optional[ValidationReport]
    stages: List[StageRecord]
    failure_class: Optional[Literal["INPUT_ERROR", "CONTENT_ERROR"]] = None
    input_errors: List[Dict[str, Any]] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    raw_bundle: Optional[Any] = None
    patch_status: Optional[str] = None
    patch_result: Optional[PatchResult] = None
    candidate_world: Optional[WorldSnapshot] = None
    diagnostic_candidate: Optional[Dict[str, Any]] = None
    conflict_traces: List[ConflictTrace] = Field(default_factory=list)
    functional: Optional[Dict[str, Any]] = None
    semantic: Optional[Dict[str, Any]] = None
    capability_profile: str
    config_fingerprint: str
    timings_ms: Dict[str, float] = Field(default_factory=dict)

    @property
    def overall_valid(self) -> bool:
        return bool(self.validation_report and self.validation_report.overall_valid)

    def stage(self, name: str) -> StageRecord:
        return next(s for s in self.stages if s.name == name)

    def trace_for(self, conflict_id: str) -> ConflictTrace:
        return next(t for t in self.conflict_traces if t.conflict_id == conflict_id)


# --------------------------------------------------------------------------- helpers


def _load_raw(raw: Any, label: str, max_bytes: int) -> Tuple[Any, List[Dict[str, Any]]]:
    if isinstance(raw, (str, bytes, bytearray)):
        try:
            return parse_json_text(raw, expected_top_level=dict, allow_code_fence=False, max_bytes=max_bytes).value, []
        except JsonBoundaryError as exc:
            return None, [{"code": exc.code, "message": f"{label}: {exc.message}", "path": label, "details": {"position": exc.position}}]
    return copy.deepcopy(raw) if not isinstance(raw, BaseModel) else raw, []


def _issue_dict(issue: Union[ContractIssue, PatchIssue]) -> Dict[str, Any]:
    if isinstance(issue, PatchIssue):
        return issue.model_dump()
    return issue.as_dict()


_PATCH_CODE_MAP = {
    "STALE_WORLD_VERSION": (ConflictCategory.WORLD_STATE, "bundle_matches_s1_version_and_hash"),
    "BASE_HASH_MISMATCH": (ConflictCategory.WORLD_STATE, "bundle_matches_s1_version_and_hash"),
    "PROTECTED_PATH_WRITE": (ConflictCategory.WORLD_STATE, "protected_paths_not_written"),
    "WRITE_CONFLICT": (ConflictCategory.WRITE_CONFLICT, "no_conflicting_writes_on_overlapping_paths"),
    "CANDIDATE_SCHEMA_INVALID": (ConflictCategory.STRUCTURAL, "candidate_world_matches_domain_model"),
    "CANDIDATE_NORMALIZATION_CHANGED": (ConflictCategory.STRUCTURAL, "candidate_values_canonical_json"),
    "CANDIDATE_NOT_GODOT_EXCHANGEABLE": (ConflictCategory.STRUCTURAL, "candidate_godot_exchangeable"),
    "CANDIDATE_NOT_CANONICALIZABLE": (ConflictCategory.STRUCTURAL, "candidate_canonicalizable"),
}


def _entities_from_path(path: Optional[str]) -> Tuple[str, ...]:
    if not path:
        return ()
    parts = path.replace("candidate.", "", 1).split(".")
    if len(parts) >= 3 and parts[0] == "content_definitions":
        return (parts[2],)
    if len(parts) >= 3 and parts[0] == "runtime_state" and parts[1] in ("npc_runtime", "quest_runtime", "encounter_runtime", "world_flags"):
        return (parts[2],)
    if len(parts) >= 2 and parts[0] == "runtime_state" and parts[1] == "player_state":
        return ("player",)
    return ()


def _patch_findings(result: PatchResult, op_ids: set, adj_ids: set) -> List[Finding]:
    out = []
    for e in result.errors:
        category, constraint = _PATCH_CODE_MAP.get(e.code, (ConflictCategory.STRUCTURAL, "patch_applicable_to_s1"))
        ops, adjs = set(), set()
        if e.op_id:
            ops.add(e.op_id)
        if e.adjustment_id:
            adjs.add(e.adjustment_id)
        for w in e.details.get("writers", []):
            (ops if w in op_ids else adjs if w in adj_ids else set()).add(w)
        path = e.path.replace("candidate.", "", 1) if e.path else None
        entities = _entities_from_path(path)
        out.append(
            Finding(category, e.code, BLOCKING, LAYER_DET, constraint, e.message, entities, path,
                    tuple(sorted(ops)), tuple(sorted(adjs)), tuple(e.details.get("tasks", [])),
                    stage="patch_processing", details={k: v for k, v in e.details.items() if k != "input"} | (
                        {"input": e.details["input"]} if "input" in e.details else {}))
        )
    return out


def _attribute(f: Finding, bundle: Optional[ContentUpdateBundle]) -> Finding:
    if bundle is None:
        return f
    ops, adjs, tasks = set(f.operations), set(f.adjustments), set(f.tasks)
    for op in bundle.operations:
        if op.op != PatchOp.NOOP and (op.target_id in f.entities or (f.field_path or "").startswith(f"content_definitions.{op.domain.value}.{op.target_id}")):
            ops.add(op.op_id)
            tasks.add(op.task_id)
    if f.field_path and f.field_path.startswith("runtime_state."):
        for adj in bundle.runtime_adjustments:
            full = adj.path if adj.path.startswith("runtime_state.") else f"runtime_state.{adj.path}"
            if paths_overlap(full, f.field_path):
                adjs.add(adj.adjustment_id)
                tasks.add(adj.task_id)
    return f.with_(operations=tuple(sorted(ops)), adjustments=tuple(sorted(adjs)), tasks=tuple(sorted(tasks)))


def _mark_baseline(findings: List[Finding], baseline: Iterable[Finding]) -> List[Finding]:
    keys = {b.location_key() for b in baseline}
    out = []
    for f in findings:
        if f.location_key() in keys:
            out.append(f.with_(severity=INFO, epistemic_note="PRE_EXISTING_IN_S1: the same violation exists in the authoritative S1; "
                                                             "it is not introduced by this candidate", details=f.details | {"baseline": True}))
        else:
            out.append(f)
    return out


def read_write_overlaps(bundle: ContentUpdateBundle, candidate: Mapping[str, Any]) -> List[ReadWriteOverlap]:
    """Deduplicated evidence of operations that reference entities written by other operations (P2-002)."""
    written: Dict[str, List[Tuple[str, str]]] = {}
    for op in bundle.operations:
        if op.op == PatchOp.NOOP:
            continue
        fields = set(flatten_dot_paths(op.patch).keys()) if op.op != PatchOp.REMOVE else {"<entity>"}
        if op.op == PatchOp.DEACTIVATE:
            fields.add("status")
        fields.discard("id")
        written.setdefault(op.target_id, []).extend((op.op_id, f) for f in fields)
    refs_by_source: Dict[str, set] = {}
    for ref in extract_references(candidate):
        refs_by_source.setdefault(ref.source_id, set()).add(ref.target_id)
    out, seen = [], set()
    for op in bundle.operations:
        if op.op in (PatchOp.NOOP, PatchOp.REMOVE):
            continue
        for target in sorted(refs_by_source.get(op.target_id, set())):
            for writer, fpath in sorted(written.get(target, [])):
                key = (target, op.op_id, writer, fpath)
                if writer == op.op_id or key in seen:
                    continue
                seen.add(key)
                out.append(ReadWriteOverlap(entity_id=target, reader_operation=op.op_id, writer_operation=writer, field_path=fpath,
                                            is_conflict=False, note="evidence only: the reader references an entity the writer changes"))
    return out


# --------------------------------------------------------------------------- main pipeline


class _Run:
    def __init__(self, config: ValidationConfig) -> None:
        self.config = config
        self.stages: Dict[str, StageRecord] = {}
        self.findings: List[Finding] = []
        self.timings: Dict[str, float] = {}
        self.warnings: List[str] = []

    def record(self, name: str, status: StageStatus, reason: str = "", started: Optional[float] = None, count: int = 0) -> None:
        dur = round((time.perf_counter() - started) * 1000, 3) if started is not None else 0.0
        self.stages[name] = StageRecord(name=name, status=status, reason=reason, duration_ms=dur, finding_count=count)
        if started is not None:
            self.timings[name] = dur

    def skip_rest(self, reason: str) -> None:
        for name in STAGES:
            if name not in self.stages:
                self.record(name, StageStatus.NOT_EXECUTED, reason)


def _deterministic(world_context: Any, bundle: Any, capabilities: Optional[EngineCapabilities], capability_profile: str,
                   config: ValidationConfig) -> Tuple[_Run, Dict[str, Any]]:
    run = _Run(config)
    ctx: Dict[str, Any] = {"raw_bundle": None}
    t0 = time.perf_counter()

    raw_ctx, errs = _load_raw(world_context, "world_context", config.max_input_bytes)
    raw_bundle, b_errs = _load_raw(bundle, "bundle", config.max_input_bytes)
    ctx["raw_bundle"] = copy.deepcopy(raw_bundle) if not isinstance(raw_bundle, BaseModel) else raw_bundle.model_dump(mode="json")
    input_errors = errs + b_errs
    ctx_check = validate_raw_contract(raw_ctx, WorldContext, "world_context", invalid_code="INVALID_WORLD_CONTEXT",
                                      check_exchange=True, version_fields=("contract_version",)) if raw_ctx is not None else None
    if ctx_check is not None:
        input_errors += [i.as_dict() for i in ctx_check.errors]
        run.warnings += [f"{w.code}: {w.message}" for w in ctx_check.warnings]
    ctx["input_errors"] = input_errors
    if ctx_check is None or not ctx_check.ok:
        run.record("input_contract", StageStatus.FAILED, "world context failed the contract boundary", t0, len(input_errors))
        run.skip_rest("prerequisite input_contract failed (world context unusable)")
        ctx["failure_class"] = "INPUT_ERROR"
        return run, ctx
    context: WorldContext = ctx_check.model  # type: ignore[assignment]
    ctx["context"] = context
    if capabilities is None:
        caps = context.engine_capabilities
    else:
        if capability_profile == REAL_RUNTIME_CAPABILITIES and capabilities != context.engine_capabilities:
            raise ValueError("capabilities differing from the WorldContext export must be labelled SYNTHETIC_TEST_CAPABILITIES")
        caps = capabilities
    ctx["caps"] = caps
    world_raw = ctx_check.raw["world_snapshot"] if ctx_check.raw is not None else context.world_snapshot

    bundle_model: Optional[ContentUpdateBundle] = None
    for e in b_errs:
        run.findings.append(Finding(ConflictCategory.STRUCTURAL, e["code"], BLOCKING, LAYER_DET, "bundle_is_strict_json",
                                    e["message"], (), "bundle", stage="input_contract", details=e["details"]))
    if raw_bundle is not None:
        b_check = validate_raw_contract(raw_bundle, ContentUpdateBundle, "bundle", invalid_code="INVALID_CONTENT_UPDATE_BUNDLE",
                                        check_exchange=True, version_fields=("contract_version", "schema_version"))
        run.warnings += [f"{w.code}: {w.message}" for w in b_check.warnings]
        if b_check.ok:
            bundle_model = b_check.model  # type: ignore[assignment]
        else:
            for issue in b_check.errors:
                run.findings.append(Finding(ConflictCategory.STRUCTURAL, issue.code, BLOCKING, LAYER_DET, "bundle_matches_content_update_contract",
                                            issue.message, (), issue.path, stage="input_contract", details=issue.details))
    ctx["bundle"] = bundle_model
    if bundle_model is None:
        run.record("input_contract", StageStatus.FAILED, "bundle failed the contract boundary", t0, len(input_errors) + len(run.findings))
        run.skip_rest("prerequisite input_contract failed (bundle unusable)")
        ctx["failure_class"] = "INPUT_ERROR"
        return run, ctx
    run.record("input_contract", StageStatus.PASSED, "", t0)

    t = time.perf_counter()
    caps_findings = check_bundle_capabilities(bundle_model, caps)
    run.findings += caps_findings
    run.record("bundle_engine_compatibility", StageStatus.FAILED if caps_findings else StageStatus.PASSED, "", t, len(caps_findings))

    t = time.perf_counter()
    protected = list(caps.immutable_paths) + list(config.extra_protected_paths)
    result = process_bundle(world_raw, raw_bundle if not isinstance(raw_bundle, BaseModel) else raw_bundle, protected_paths=protected)
    ctx["patch_result"] = result
    run.warnings += [f"{w.code}: {w.message}" for w in result.warnings]
    s1_dict = context.world_snapshot.model_dump(mode="json", exclude_unset=True)
    ctx["s1_dict"] = s1_dict
    op_ids = {o.op_id for o in bundle_model.operations}
    adj_ids = {a.adjustment_id for a in bundle_model.runtime_adjustments}
    status = result.status
    if status == PatchStatus.REJECTED_INVALID_INPUT:
        run.record("base_snapshot", StageStatus.FAILED, "S1 failed PatchProcessor input checks", t)
        ctx["input_errors"] += [_issue_dict(e) for e in result.errors]
        run.skip_rest("prerequisite base_snapshot failed")
        ctx["failure_class"] = "INPUT_ERROR"
        return run, ctx
    if status == PatchStatus.REJECTED_STALE_WORLD:
        run.findings += _patch_findings(result, op_ids, adj_ids)
        run.record("base_snapshot", StageStatus.FAILED, "bundle base version/hash does not match S1", t, len(result.errors))
        run.skip_rest("prerequisite base_snapshot failed (stale bundle)")
        ctx["failure_class"] = "INPUT_ERROR"
        return run, ctx
    run.record("base_snapshot", StageStatus.PASSED, "S1 hash, stage and bundle base CAS verified by PatchProcessor")

    if status in (PatchStatus.NO_UPDATE_DECLARED, PatchStatus.NO_EFFECTIVE_CHANGE):
        run.record("patch_processing", StageStatus.PASSED, status.value, t)
        reason = (f"{status.value}: the candidate equals S1, so candidate-level checks have nothing to examine; "
                  "a no-op does not prove that the update intent is satisfied")
        for name in ("referential_integrity", "engine_compatibility", "world_state_integrity", "functional_validation"):
            run.record(name, StageStatus.NOT_APPLICABLE, reason)
        run.warnings.append(reason)
        ctx["candidate_dict"] = None
        return run, ctx
    if status != PatchStatus.CANDIDATE_STRUCTURALLY_VALID:
        pf = _patch_findings(result, op_ids, adj_ids)
        run.findings += pf
        run.record("patch_processing", StageStatus.FAILED, status.value, t, len(pf))
        run.skip_rest(f"prerequisite patch_processing failed ({status.value}); no valid candidate world exists")
        ctx["failure_class"] = "CONTENT_ERROR"
        return run, ctx
    run.record("patch_processing", StageStatus.PASSED, status.value, t)
    cand = result.candidate_world.model_dump(mode="json", exclude_unset=True)
    ctx["candidate_dict"] = cand

    t = time.perf_counter()
    f = _mark_baseline(check_references(cand), check_references(s1_dict))
    run.findings += f
    run.record("referential_integrity", _status_of(f), "", t, len(f))

    t = time.perf_counter()
    f = _mark_baseline(check_candidate_capabilities(cand, caps) + check_engine_reserved(cand) + check_spatial_layouts(cand),
                       check_candidate_capabilities(s1_dict, caps) + check_engine_reserved(s1_dict) + check_spatial_layouts(s1_dict))
    run.findings += f
    run.record("engine_compatibility", _status_of(f), "", t, len(f))

    t = time.perf_counter()
    f = check_state_integrity(s1_dict, cand)
    if config.objective_item_integrity:
        f += check_objective_items(s1_dict, cand)
    run.findings += f
    run.record("world_state_integrity", _status_of(f), "", t, len(f))

    if config.run_functional:
        t = time.perf_counter()
        fres = validate_functional(cand, config.functional)
        ff = fres.findings
        if ff:
            # an exhausted search decides nothing, so it can never establish "already present in S1"
            comparable = [x for x in validate_functional(s1_dict, config.functional).findings if "BUDGET_EXHAUSTED" not in x.subtype]
            ff = _mark_baseline(ff, comparable)
        run.findings += ff
        ctx["functional"] = fres
        st = {"PASSED": StageStatus.PASSED, "FAILED": StageStatus.FAILED, "UNKNOWN_INCONCLUSIVE": StageStatus.UNKNOWN,
              "SKIPPED": StageStatus.NOT_APPLICABLE}[fres.status]
        detail = fres.detail
        if st in (StageStatus.FAILED, StageStatus.UNKNOWN) and ff and all(x.details.get("baseline") for x in ff):
            detail = (f"NO_REGRESSION: every functional {'infeasibility' if st == StageStatus.FAILED else 'uncertainty'} already exists "
                      f"in S1 and is reported as INFO; underlying result: {fres.status}: {fres.detail}")
            run.warnings.append(f"FUNCTIONAL_BASELINE_{fres.status}: {detail}")
            st = StageStatus.PASSED
        run.record("functional_validation", st, detail, t, len(ff))
    else:
        run.record("functional_validation", StageStatus.NOT_EXECUTED, "disabled by ValidationConfig.run_functional=False")
    if any(x.severity == BLOCKING for x in run.findings):
        ctx["failure_class"] = "CONTENT_ERROR"
    return run, ctx


def _merge_same_location(findings: List[Finding]) -> List[Finding]:
    """One ConflictRecord per fingerprint; every raw diagnostic stays in the trace details."""
    groups: Dict[str, List[Finding]] = {}
    for f in findings:
        groups.setdefault(f.fingerprint(), []).append(f)
    out = []
    for group in groups.values():
        first = group[0]
        if len(group) == 1:
            out.append(first)
            continue
        out.append(first.with_(
            evidence=f"{first.evidence} (+{len(group) - 1} further diagnostic(s) with the same location and operations; see trace)",
            details=first.details | {"merged_diagnostics": [g.evidence for g in group]},
        ))
    return out


def _status_of(findings: List[Finding]) -> StageStatus:
    return StageStatus.FAILED if any(f.severity == BLOCKING for f in findings) else StageStatus.PASSED


def _finalize(run: _Run, ctx: Dict[str, Any], capability_profile: str, semantic: Optional[Dict[str, Any]],
              semantic_findings: List[Finding], semantic_records: List[Tuple[Finding, ValidationMode]]) -> SharedValidationResult:
    config = run.config
    bundle: Optional[ContentUpdateBundle] = ctx.get("bundle")
    result: Optional[PatchResult] = ctx.get("patch_result")
    attr_bundle = result.resolved_bundle if result is not None and result.resolved_bundle is not None else bundle
    findings = _merge_same_location([_attribute(f, attr_bundle) for f in run.findings])
    order = {s: i for i, s in enumerate(STAGES)}
    det_sorted = sorted(findings, key=lambda f: (order.get(f.stage, 99), f.fingerprint()))
    sem_sorted = sorted(semantic_records, key=lambda fm: fm[0].fingerprint())
    records: List[ConflictRecord] = []
    traces: List[ConflictTrace] = []
    for i, (f, mode) in enumerate([(f, ValidationMode.REAL_DETERMINISTIC) for f in det_sorted] + sem_sorted, start=1):
        cid = f"CONF-{i:03d}"
        evidence = f.evidence + (f" [field_path={f.field_path}]" if f.field_path else "")
        records.append(
            ConflictRecord(
                conflict_id=cid, category=f.category, subtype=f.subtype, severity=f.severity, detection_layer=f.layer,  # type: ignore[arg-type]
                detection_mode=mode, evidence_status=f.evidence_status, involved_entities=list(f.entities),
                involved_operations=list(f.operations), involved_adjustments=list(f.adjustments), related_tasks=list(f.tasks),
                violated_constraint=f.constraint, evidence=evidence, epistemic_note=f.epistemic_note,
            )
        )
        traces.append(ConflictTrace(conflict_id=cid, location_key=f.location_key(), fingerprint=f.fingerprint(), stage=f.stage,
                                    field_path=f.field_path, baseline=bool(f.details.get("baseline")),
                                    details=json.loads(json.dumps(f.details, default=str))))

    stages = [run.stages[n] for n in STAGES if n in run.stages]
    context: Optional[WorldContext] = ctx.get("context")
    report = None
    fres: Optional[FunctionalResult] = ctx.get("functional")
    if context is not None:
        s1 = context.world_snapshot
        blocking = [r for r in records if r.severity == ConflictSeverity.BLOCKING]
        det_blocking = [r for r in blocking if r.detection_layer.startswith("LAYER_A")]
        det_stage_names = [n for n in STAGES if n != "semantic_validation"]
        det_complete = all(run.stages[n].status != StageStatus.NOT_EXECUTED for n in det_stage_names if n in run.stages)
        func_stage = run.stages.get("functional_validation")
        functional_status = {
            StageStatus.PASSED: "PASSED", StageStatus.FAILED: "FAILED", StageStatus.UNKNOWN: "UNKNOWN_INCONCLUSIVE",
        }.get(func_stage.status if func_stage else StageStatus.NOT_EXECUTED, "SKIPPED")
        semantic_status = (semantic or {}).get("status", "SKIPPED")
        unknown_block = config.unknown_policy == "reject" and (
            functional_status == "UNKNOWN_INCONCLUSIVE" or semantic_status == "UNCERTAIN"
        )
        sem_stage = run.stages.get("semantic_validation")
        sem_incomplete = semantic is not None and semantic.get("required", False) and sem_stage is not None and sem_stage.status == StageStatus.NOT_EXECUTED
        checks = []
        for s in stages:
            if s.status in (StageStatus.NOT_EXECUTED,):
                run.warnings.append(f"STAGE_NOT_EXECUTED:{s.name}: {s.reason}")
                continue
            mode = (ValidationMode(semantic["mode"]) if s.name == "semantic_validation" and semantic and semantic.get("mode")
                    else ValidationMode.REAL_DETERMINISTIC)
            checks.append(ValidationCheckSummary(
                layer=_STAGE_LAYER.get(s.name, "LAYER_A_DETERMINISTIC"), check_name=s.name,  # type: ignore[arg-type]
                passed=s.status in (StageStatus.PASSED, StageStatus.NOT_APPLICABLE), mode=mode,
                inconclusive=s.status == StageStatus.UNKNOWN, details=(f"{s.status.value}: {s.reason}" if s.reason else s.status.value)[:2000],
            ))
        report_basis = canonical_json_bytes([s1.state_hash, ctx.get("raw_bundle"), config.fingerprint()]) if _canon_ok(ctx.get("raw_bundle")) else b""
        bundle_id = bundle.bundle_id if bundle else str((ctx.get("raw_bundle") or {}).get("bundle_id") or "unparsed_bundle")
        report = ValidationReport(
            report_id=f"val_{bundle_id}_{hashlib.sha256(report_basis).hexdigest()[:12]}",
            bundle_id=bundle_id,
            world_version=s1.world_version,
            world_state_hash=s1.state_hash,
            overall_valid=not blocking and det_complete and not unknown_block and not sem_incomplete,
            deterministic_valid=not det_blocking and det_complete,
            functional_status=functional_status,  # type: ignore[arg-type]
            semantic_status=semantic_status,  # type: ignore[arg-type]
            checks_executed=checks,
            conflicts=records,
            read_write_overlaps=read_write_overlaps(attr_bundle, ctx["candidate_dict"]) if attr_bundle is not None and ctx.get("candidate_dict") else [],
            warnings=list(dict.fromkeys(run.warnings)),
        )
    failure_class = ctx.get("failure_class")
    if failure_class is None and any(r.severity == ConflictSeverity.BLOCKING for r in records):
        failure_class = "CONTENT_ERROR"
    return SharedValidationResult(
        validation_report=report,
        stages=stages,
        failure_class=failure_class,
        input_errors=ctx.get("input_errors", []),
        warnings=list(dict.fromkeys(run.warnings)),
        raw_bundle=ctx.get("raw_bundle"),
        patch_status=result.status.value if result is not None else None,
        patch_result=result,
        candidate_world=result.candidate_world if result is not None else None,
        diagnostic_candidate=result.diagnostic_candidate if result is not None else None,
        conflict_traces=traces,
        functional=({"status": fres.status, "detail": fres.detail, "goals": fres.goals, "stats": fres.stats, "levels": fres.levels}
                    if fres is not None else None),
        semantic=semantic,
        capability_profile=capability_profile,
        config_fingerprint=config.fingerprint(),
        timings_ms=run.timings,
    )


def _canon_ok(value: Any) -> bool:
    try:
        canonical_json_bytes(value)
        return True
    except Exception:  # noqa: BLE001 - unhashable raw input simply gets a constant report-id suffix
        return False


def _semantic_gate(run: _Run, ctx: Dict[str, Any], semantic_validator: Any) -> Optional[str]:
    if semantic_validator is None:
        return "no semantic validator configured"
    if ctx.get("context") is None or ctx.get("bundle") is None:
        return "prerequisite input_contract failed"
    if ctx.get("candidate_dict") is None and ctx.get("patch_result") is not None and not ctx["patch_result"].ok:
        if ctx["patch_result"].status in (PatchStatus.NO_UPDATE_DECLARED, PatchStatus.NO_EFFECTIVE_CHANGE):
            return None
        return "no valid candidate world exists"
    if any(f.severity == BLOCKING for f in run.findings) and not run.config.run_semantic_when_deterministic_fails:
        return "deterministic blocking conflicts exist and run_semantic_when_deterministic_fails=False"
    return None


def _apply_semantic(run: _Run, outcome: Any, started: float) -> Tuple[Dict[str, Any], List[Tuple[Finding, ValidationMode]]]:
    status_map = {"PASSED": StageStatus.PASSED, "CONFLICTS_FOUND": StageStatus.FAILED, "UNCERTAIN": StageStatus.UNKNOWN,
                  "MOCK_SIMULATED": StageStatus.PASSED, "SKIPPED": StageStatus.NOT_APPLICABLE}
    run.record("semantic_validation", status_map.get(outcome.status, StageStatus.UNKNOWN), outcome.reason, started, len(outcome.findings))
    mode = outcome.mode
    if mode == ValidationMode.MOCK_SEMANTIC:
        run.warnings.append("SEMANTIC_MOCK_SIMULATED: semantic verdict came from a mock provider and is not a real semantic judgement")
    return ({"status": outcome.status, "mode": mode.value, "reason": outcome.reason, "required": True, **outcome.trace()},
            [(f, mode) for f in outcome.findings])


async def avalidate_update(world_context: Any, bundle: Any, *, capabilities: Optional[EngineCapabilities] = None,
                           capability_profile: str = REAL_RUNTIME_CAPABILITIES, config: ValidationConfig = ValidationConfig(),
                           semantic_validator: Any = None, budget: Any = None) -> SharedValidationResult:
    run, ctx = _deterministic(world_context, bundle, capabilities, capability_profile, config)
    gate = _semantic_gate(run, ctx, semantic_validator)
    semantic, sem_records = None, []
    if gate is None:
        t = time.perf_counter()
        outcome = await semantic_validator.validate(ctx["context"], ctx["bundle"], ctx.get("candidate_dict"),
                                                    [f for f in run.findings], budget=budget)
        semantic, sem_records = _apply_semantic(run, outcome, t)
    else:
        run.record("semantic_validation", StageStatus.NOT_EXECUTED, gate)
        if semantic_validator is not None:
            semantic = {"status": "SKIPPED", "mode": None, "reason": gate, "required": True}
    return _finalize(run, ctx, capability_profile, semantic, [], sem_records)


def validate_update(world_context: Any, bundle: Any, *, capabilities: Optional[EngineCapabilities] = None,
                    capability_profile: str = REAL_RUNTIME_CAPABILITIES, config: ValidationConfig = ValidationConfig(),
                    semantic_validator: Any = None, budget: Any = None) -> SharedValidationResult:
    """Synchronous entry point; with a semantic validator it must not be called from a running event loop."""
    if semantic_validator is None:
        run, ctx = _deterministic(world_context, bundle, capabilities, capability_profile, config)
        run.record("semantic_validation", StageStatus.NOT_EXECUTED, "no semantic validator configured")
        return _finalize(run, ctx, capability_profile, None, [], [])
    return asyncio.run(avalidate_update(world_context, bundle, capabilities=capabilities, capability_profile=capability_profile,
                                        config=config, semantic_validator=semantic_validator, budget=budget))
