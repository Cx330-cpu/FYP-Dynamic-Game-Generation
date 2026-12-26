"""
PatchProcessor (MOD-L2-04): pure projection S1 + ContentUpdateBundle -> isolated candidate.

Responsibility boundary
-----------------------
This module owns structural patch application only:
  input contract checks (including raw-input normalisation), base revision/hash CAS,
  `$tmp_*` resolution, write-set conflicts, runtime-adjustment path guards, built-in
  plus caller-declared protected paths, and full WorldSnapshot validation of the
  projected candidate (U-01 boundary, including candidate normalisation).
It does NOT judge cross-domain semantics, dead-NPC revival, immutable history,
reachability or narrative consistency; those belong to the IMP-602 SharedValidator.
Godot performs the final CAS + staging + atomic commit (IMP-501).

The processor never mutates its inputs and never returns a partially-applied world:
every status other than CANDIDATE_STRUCTURALLY_VALID carries candidate_world=None.
A candidate is CANDIDATE_UNCOMMITTED; it is never S2 and never "ready to commit".
"""
from __future__ import annotations

import copy
import json
from enum import Enum
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.contracts import (
    CONTRACT_VERSION,
    ContentOperation,
    ContentUpdateBundle,
    PatchOp,
    RuntimeAdjustment,
    RuntimeState,
    StateStage,
    WorldSnapshot,
)
from app.core.exchange import godot_exchange_violations
from app.core.hashing import CanonicalizationError, compute_world_state_hash
from app.core.json_compare import json_type_aware_diff
from app.core.version import SUPPORTED_CONTRACT_VERSIONS
from app.services.contract_input import ContractIssue, validate_raw_contract
from app.services.patch_semantics import (
    DELETE_SENTINEL,
    REMOVED_ENTITY,
    WriteRecord,
    compute_state_diff,
    find_write_conflicts,
    first_protected_overlap,
    flatten_dot_paths,
    recursive_merge,
)
from app.services.temp_ids import TempIdIssue, resolve_temp_ids

RUNTIME_PREFIX = "runtime_state."
RUNTIME_ROOTS = tuple(RuntimeState.model_fields.keys())

# Built-in protection that callers can extend but never disable: the player outcome
# entries of the frozen EngineCapabilities.immutable_paths.
SYSTEM_PROTECTED_PATHS: Tuple[str, ...] = (
    "runtime_state.player_state.hp",
    "runtime_state.player_state.gold",
    "runtime_state.player_state.inventory",
)
# Roots that no write can reach by construction: content operations only write
# content_definitions.<DomainName>.<target_id>, runtime adjustments only RuntimeState roots.
# This covers contract metadata, revision, stage, hash, meta and the whole world_history.
WRITABLE_ROOTS = ("content_definitions", "runtime_state")
STRUCTURALLY_UNWRITABLE_ROOTS = tuple(k for k in WorldSnapshot.model_fields if k not in WRITABLE_ROOTS)


class PatchStatus(str, Enum):
    CANDIDATE_STRUCTURALLY_VALID = "CANDIDATE_STRUCTURALLY_VALID"
    NO_UPDATE_DECLARED = "NO_UPDATE_DECLARED"
    NO_EFFECTIVE_CHANGE = "NO_EFFECTIVE_CHANGE"
    REJECTED_INVALID_INPUT = "REJECTED_INVALID_INPUT"
    REJECTED_STALE_WORLD = "REJECTED_STALE_WORLD"
    REJECTED_PATCH_ERROR = "REJECTED_PATCH_ERROR"
    REJECTED_WRITE_CONFLICT = "REJECTED_WRITE_CONFLICT"
    REJECTED_CANDIDATE_INVALID = "REJECTED_CANDIDATE_INVALID"


class PatchIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    message: str
    severity: str = "error"
    op_id: Optional[str] = None
    adjustment_id: Optional[str] = None
    path: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)


class TempIdTrace(BaseModel):
    model_config = ConfigDict(frozen=True)

    temp_id: str
    stable_id: str
    domain: str
    op_id: str
    source: str


class ChangedPath(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str
    before: Any
    after: Any


class PatchResult(BaseModel):
    """Service-level result of one projection. Not a v1.2.0 contract and not exported as a schema."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    status: PatchStatus
    contract_version: str = CONTRACT_VERSION
    base_world_version: Optional[int] = None
    base_state_hash: Optional[str] = None
    candidate_world: Optional[WorldSnapshot] = None
    candidate_state_hash: Optional[str] = None
    resolved_bundle: Optional[ContentUpdateBundle] = None
    temp_id_map: Dict[str, str] = Field(default_factory=dict)
    temp_id_registrations: List[TempIdTrace] = Field(default_factory=list)
    applied_operation_ids: List[str] = Field(default_factory=list)
    applied_adjustment_ids: List[str] = Field(default_factory=list)
    changed_paths: List[ChangedPath] = Field(default_factory=list)
    errors: List[PatchIssue] = Field(default_factory=list)
    warnings: List[PatchIssue] = Field(default_factory=list)
    # Only for REJECTED_CANDIDATE_INVALID: the projected but invalid candidate, kept as
    # diagnostic evidence. It is never a WorldSnapshot and must never be committed.
    diagnostic_candidate: Optional[Dict[str, Any]] = None

    @property
    def ok(self) -> bool:
        return self.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID

    def error_codes(self) -> List[str]:
        return [e.code for e in self.errors]


class _Rejected(Exception):
    def __init__(self, status: PatchStatus, errors: List[PatchIssue], diagnostic: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(status.value)
        self.status = status
        self.errors = errors
        self.diagnostic = diagnostic


def _issues_from_validation_error(code: str, exc: ValidationError, prefix: str = "") -> List[PatchIssue]:
    issues = []
    for err in exc.errors(include_url=False):
        loc = ".".join(str(p) for p in err.get("loc", ()))
        issues.append(
            PatchIssue(
                code=code,
                message=f"{prefix}{loc}: {err.get('msg')}",
                path=loc or None,
                details={"type": err.get("type"), "input": _jsonable(err.get("input"))},
            )
        )
    return issues


def _jsonable(value: Any) -> Any:
    try:
        json.dumps(value, allow_nan=False)
        return value
    except (TypeError, ValueError):
        return repr(value)


def _from_temp_issue(issue: TempIdIssue, severity: str = "error") -> PatchIssue:
    return PatchIssue(
        code=issue.code,
        message=issue.message,
        severity=severity,
        op_id=issue.op_id,
        adjustment_id=issue.adjustment_id,
        path=issue.path,
    )


def _normalization_issue(code: str, label: str, raw: Any, model: BaseModel) -> Optional[PatchIssue]:
    diffs = json_type_aware_diff(raw, model.model_dump(mode="json", exclude_unset=True), path=label)
    if not diffs:
        return None
    return PatchIssue(
        code=code,
        message=f"Pydantic normalisation (lax coercion or whitespace stripping) changed {len(diffs)} value(s) of {label}; "
        "inputs must carry canonical JSON values",
        path=diffs[0].path,
        details={"differences": [d.as_dict() for d in diffs[:50]]},
    )


def _patch_issue(issue: ContractIssue, severity: str = "error") -> PatchIssue:
    return PatchIssue(code=issue.code, message=issue.message, severity=severity, path=issue.path, details=issue.details)


def _validate_raw_input(
    raw: Union[BaseModel, Mapping[str, Any]], model_cls: type, label: str, invalid_code: str
) -> Tuple[Optional[BaseModel], List[PatchIssue], List[PatchIssue]]:
    """Validate one input. Raw mappings get a normalisation check; pre-built models cannot."""
    check = validate_raw_contract(raw, model_cls, label, invalid_code=invalid_code)
    return (
        check.model,
        [_patch_issue(e) for e in check.errors],
        [_patch_issue(w, "warning") for w in check.warnings],
    )


def _parse_inputs(
    world: Union[WorldSnapshot, Mapping[str, Any]],
    bundle: Union[ContentUpdateBundle, Mapping[str, Any]],
) -> Tuple[WorldSnapshot, Dict[str, Any], ContentUpdateBundle, List[PatchIssue]]:
    world_model, errors, warnings = _validate_raw_input(world, WorldSnapshot, "world_snapshot", "INVALID_WORLD_SNAPSHOT")
    bundle_model, b_errors, b_warnings = _validate_raw_input(bundle, ContentUpdateBundle, "bundle", "INVALID_CONTENT_UPDATE_BUNDLE")
    errors += b_errors
    warnings += b_warnings
    if errors:
        raise _Rejected(PatchStatus.REJECTED_INVALID_INPUT, errors)

    for label, model in (("world_snapshot", world_model), ("bundle", bundle_model)):
        for attr in ("contract_version", "schema_version"):
            if getattr(model, attr) not in SUPPORTED_CONTRACT_VERSIONS:
                errors.append(
                    PatchIssue(
                        code="CONTRACT_VERSION_UNSUPPORTED",
                        message=f"{label}.{attr}={getattr(model, attr)!r}, expected one of {list(SUPPORTED_CONTRACT_VERSIONS)}",
                        path=f"{label}.{attr}",
                    )
                )
    if world_model.state_stage != StateStage.S1_POST_PLAYER_ACTION:
        errors.append(
            PatchIssue(
                code="BASE_STAGE_INVALID",
                message=f"base snapshot must be {StateStage.S1_POST_PLAYER_ACTION.value}, got {world_model.state_stage.value}",
                path="world_snapshot.state_stage",
            )
        )
    world_dict = world_model.model_dump(mode="json", exclude_unset=True)
    try:
        recomputed = compute_world_state_hash(world_dict)
    except CanonicalizationError as exc:
        raise _Rejected(PatchStatus.REJECTED_INVALID_INPUT, [PatchIssue(code="S1_NOT_CANONICALIZABLE", message=str(exc))])
    if recomputed != world_model.state_hash:
        errors.append(
            PatchIssue(
                code="S1_HASH_INVALID",
                message="world_snapshot.state_hash does not match its canonical hash",
                path="world_snapshot.state_hash",
                details={"claimed": world_model.state_hash, "recomputed": recomputed},
            )
        )
    if errors:
        raise _Rejected(PatchStatus.REJECTED_INVALID_INPUT, errors)
    return world_model, world_dict, bundle_model, warnings


def _check_base(world_model: WorldSnapshot, bundle: ContentUpdateBundle) -> None:
    errors: List[PatchIssue] = []
    if bundle.base_world_version != world_model.world_version:
        errors.append(
            PatchIssue(
                code="STALE_WORLD_VERSION",
                message=f"bundle base_world_version={bundle.base_world_version} != S1 world_version={world_model.world_version}",
                path="bundle.base_world_version",
            )
        )
    if bundle.base_state_hash != world_model.state_hash:
        errors.append(
            PatchIssue(
                code="BASE_HASH_MISMATCH",
                message=f"bundle base_state_hash={bundle.base_state_hash} != S1 state_hash={world_model.state_hash}",
                path="bundle.base_state_hash",
            )
        )
    if errors:
        raise _Rejected(PatchStatus.REJECTED_STALE_WORLD, errors)


def _check_bundle_structure(bundle: ContentUpdateBundle) -> List[PatchIssue]:
    errors: List[PatchIssue] = []
    warnings: List[PatchIssue] = []
    writer_ids: Dict[str, str] = {}
    for op in bundle.operations:
        if op.op_id in writer_ids:
            errors.append(PatchIssue(code="DUPLICATE_OPERATION_ID", message=f"op_id '{op.op_id}' is used more than once", op_id=op.op_id))
        writer_ids[op.op_id] = "operation"
    for adj in bundle.runtime_adjustments:
        if adj.adjustment_id in writer_ids:
            errors.append(
                PatchIssue(
                    code="DUPLICATE_OPERATION_ID",
                    message=f"adjustment_id '{adj.adjustment_id}' collides with another op_id/adjustment_id",
                    adjustment_id=adj.adjustment_id,
                )
            )
        writer_ids[adj.adjustment_id] = "runtime_adjustment"

    creates: Dict[Tuple[str, str], str] = {}
    for op in bundle.operations:
        if op.op in (PatchOp.CREATE, PatchOp.UPDATE, PatchOp.DEACTIVATE) and "id" in op.patch and op.patch["id"] != op.target_id:
            errors.append(
                PatchIssue(
                    code="PATCH_ID_MISMATCH",
                    message=f"patch.id={op.patch['id']!r} differs from target_id={op.target_id!r}",
                    op_id=op.op_id,
                    path="patch.id",
                )
            )
        if op.op == PatchOp.CREATE:
            key = (op.domain.value, op.target_id)
            if key in creates:
                errors.append(
                    PatchIssue(
                        code="DUPLICATE_CREATE",
                        message=f"{key[0]}.{key[1]} is created by both {creates[key]} and {op.op_id}",
                        op_id=op.op_id,
                    )
                )
            else:
                creates[key] = op.op_id
        if op.op in (PatchOp.REMOVE, PatchOp.NOOP) and op.patch:
            warnings.append(
                PatchIssue(
                    code="IGNORED_PATCH_PAYLOAD",
                    message=f"{op.op.value} operation ignores its patch payload",
                    severity="warning",
                    op_id=op.op_id,
                )
            )
    if errors:
        raise _Rejected(PatchStatus.REJECTED_PATCH_ERROR, errors)
    return warnings


def _runtime_segments(path: str) -> List[str]:
    rel = path[len(RUNTIME_PREFIX):] if path.startswith(RUNTIME_PREFIX) else path
    return rel.split(".")


def _check_runtime_paths(adjustments: Iterable[RuntimeAdjustment]) -> List[PatchIssue]:
    errors = []
    for adj in adjustments:
        segments = _runtime_segments(adj.path)
        if any(not s for s in segments):
            errors.append(PatchIssue(code="INVALID_RUNTIME_PATH", message=f"path '{adj.path}' has an empty segment", adjustment_id=adj.adjustment_id, path=adj.path))
        elif segments[0] not in RUNTIME_ROOTS:
            errors.append(
                PatchIssue(
                    code="INVALID_RUNTIME_PATH",
                    message=f"path root '{segments[0]}' is not a RuntimeState field {list(RUNTIME_ROOTS)}",
                    adjustment_id=adj.adjustment_id,
                    path=adj.path,
                )
            )
        elif adj.value == DELETE_SENTINEL and len(segments) == 1:
            errors.append(PatchIssue(code="INVALID_RUNTIME_PATH", message="cannot delete a RuntimeState root field", adjustment_id=adj.adjustment_id, path=adj.path))
    return errors


def collect_bundle_writes(bundle: ContentUpdateBundle) -> List[WriteRecord]:
    writes: List[WriteRecord] = []
    for op in bundle.operations:
        scope = f"content_definitions.{op.domain.value}.{op.target_id}"
        if op.op == PatchOp.NOOP:
            continue
        if op.op == PatchOp.REMOVE:
            writes.append(WriteRecord(scope, REMOVED_ENTITY, op.op_id, "operation", op.task_id))
            continue
        patch = dict(op.patch)
        if op.op == PatchOp.DEACTIVATE:
            patch["status"] = "inactive"
        for sub, value in flatten_dot_paths(patch).items():
            writes.append(WriteRecord(f"{scope}.{sub}", value, op.op_id, "operation", op.task_id))
    for adj in bundle.runtime_adjustments:
        path = RUNTIME_PREFIX + ".".join(_runtime_segments(adj.path))
        writes.append(WriteRecord(path, adj.value, adj.adjustment_id, "runtime_adjustment", adj.task_id))
    return writes


def effective_protected_paths(extra: Iterable[str] = ()) -> List[str]:
    """SYSTEM_PROTECTED_PATHS followed by validated caller paths (duplicates removed)."""
    errors: List[PatchIssue] = []
    out = list(SYSTEM_PROTECTED_PATHS)
    for p in extra:
        segments = p.split(".") if isinstance(p, str) else [""]
        if any(not s or s != s.strip() for s in segments) or segments[0] not in WorldSnapshot.model_fields:
            errors.append(
                PatchIssue(
                    code="INVALID_PROTECTED_PATH",
                    message=f"protected path {p!r} must be a full dot-path rooted at a WorldSnapshot field {list(WorldSnapshot.model_fields)}",
                    path=str(p),
                )
            )
        elif p not in out:
            out.append(p)
    if errors:
        raise _Rejected(PatchStatus.REJECTED_INVALID_INPUT, errors)
    return out


def _check_writes(bundle: ContentUpdateBundle, protected: Sequence[str]) -> None:
    writes = collect_bundle_writes(bundle)
    errors: List[PatchIssue] = []
    for w in writes:
        hit = first_protected_overlap(w.path, list(protected))
        if hit is not None:
            errors.append(
                PatchIssue(
                    code="PROTECTED_PATH_WRITE",
                    message=f"{w.writer_kind} {w.writer_id} writes '{w.path}', which overlaps protected path '{hit}'",
                    op_id=w.writer_id if w.writer_kind == "operation" else None,
                    adjustment_id=w.writer_id if w.writer_kind == "runtime_adjustment" else None,
                    path=w.path,
                    details={"protected_path": hit, "system": hit in SYSTEM_PROTECTED_PATHS},
                )
            )
    if errors:
        raise _Rejected(PatchStatus.REJECTED_PATCH_ERROR, errors)

    for a, b in find_write_conflicts(writes):
        errors.append(
            PatchIssue(
                code="WRITE_CONFLICT",
                message=f"{a.writer_id} writes '{a.path}'={a.value!r} but {b.writer_id} writes '{b.path}'={b.value!r}",
                path=a.path if len(a.path) <= len(b.path) else b.path,
                details={
                    "writers": [a.writer_id, b.writer_id],
                    "paths": [a.path, b.path],
                    "values": [_jsonable(a.value), _jsonable(b.value)],
                    "tasks": sorted({a.task_id, b.task_id}),
                },
            )
        )
    if errors:
        raise _Rejected(PatchStatus.REJECTED_WRITE_CONFLICT, errors)


def _apply_operation(defs: Dict[str, Any], op: ContentOperation) -> Optional[PatchIssue]:
    dom = op.domain.value
    domain_map = defs.setdefault(dom, {})
    tid = op.target_id
    if op.op == PatchOp.NOOP:
        return None
    if op.op == PatchOp.CREATE:
        if tid in domain_map:
            return PatchIssue(code="CREATE_ALREADY_EXISTS", message=f"{dom}.{tid} already exists", op_id=op.op_id)
        entity = copy.deepcopy(op.patch)
        entity.setdefault("id", tid)
        domain_map[tid] = entity
        return None
    if tid not in domain_map:
        return PatchIssue(code=f"{op.op.value.upper()}_TARGET_MISSING", message=f"{dom}.{tid} does not exist", op_id=op.op_id)
    if op.op == PatchOp.UPDATE:
        domain_map[tid] = recursive_merge(domain_map[tid], op.patch)
    elif op.op == PatchOp.DEACTIVATE:
        patch = copy.deepcopy(op.patch)
        patch["status"] = "inactive"
        domain_map[tid] = recursive_merge(domain_map[tid], patch)
    elif op.op == PatchOp.REMOVE:
        del domain_map[tid]
    return None


def _apply_adjustment(runtime: Dict[str, Any], adj: RuntimeAdjustment) -> Optional[PatchIssue]:
    segments = _runtime_segments(adj.path)
    cur: Any = runtime
    for i, seg in enumerate(segments[:-1]):
        if not isinstance(cur, dict):
            return PatchIssue(
                code="RUNTIME_PATH_NOT_TRAVERSABLE",
                message=f"'{'.'.join(segments[:i])}' is a {type(cur).__name__}; array/scalar traversal is not supported",
                adjustment_id=adj.adjustment_id,
                path=adj.path,
            )
        if seg not in cur:
            return PatchIssue(
                code="RUNTIME_PATH_PARENT_MISSING",
                message=f"parent '{'.'.join(segments[:i + 1])}' does not exist in runtime_state",
                adjustment_id=adj.adjustment_id,
                path=adj.path,
            )
        cur = cur[seg]
    if not isinstance(cur, dict):
        return PatchIssue(
            code="RUNTIME_PATH_NOT_TRAVERSABLE",
            message=f"'{'.'.join(segments[:-1])}' is a {type(cur).__name__}; array/scalar traversal is not supported",
            adjustment_id=adj.adjustment_id,
            path=adj.path,
        )
    if adj.value == DELETE_SENTINEL:
        cur.pop(segments[-1], None)
    else:
        cur[segments[-1]] = copy.deepcopy(adj.value)
    return None


def _diagnostic(raw: Dict[str, Any]) -> Dict[str, Any]:
    diag = copy.deepcopy(raw)
    diag.pop("state_hash", None)
    return diag


def _validate_candidate(raw: Dict[str, Any]) -> WorldSnapshot:
    try:
        raw["state_hash"] = compute_world_state_hash(raw)
    except CanonicalizationError as exc:
        raise _Rejected(PatchStatus.REJECTED_CANDIDATE_INVALID, [PatchIssue(code="CANDIDATE_NOT_CANONICALIZABLE", message=str(exc))], _diagnostic(raw))
    violations = godot_exchange_violations(raw)
    if violations:
        raise _Rejected(
            PatchStatus.REJECTED_CANDIDATE_INVALID,
            [
                PatchIssue(code="CANDIDATE_NOT_GODOT_EXCHANGEABLE", message=f"{v.code}: {v.detail}", path=v.path, details={"reason": v.code})
                for v in violations
            ],
            _diagnostic(raw),
        )
    try:
        model = WorldSnapshot.model_validate(raw)
    except ValidationError as exc:
        raise _Rejected(
            PatchStatus.REJECTED_CANDIDATE_INVALID,
            _issues_from_validation_error("CANDIDATE_SCHEMA_INVALID", exc, "candidate."),
            _diagnostic(raw),
        )
    issue = _normalization_issue("CANDIDATE_NORMALIZATION_CHANGED", "candidate", raw, model)
    if issue:
        raise _Rejected(PatchStatus.REJECTED_CANDIDATE_INVALID, [issue], _diagnostic(raw))
    return model


def process_bundle(
    world: Union[WorldSnapshot, Mapping[str, Any]],
    bundle: Union[ContentUpdateBundle, Mapping[str, Any]],
    *,
    protected_paths: Sequence[str] = (),
) -> PatchResult:
    """
    Project `bundle` onto the S1 `world` in isolation.

    SYSTEM_PROTECTED_PATHS always apply. `protected_paths` adds further full dot-paths
    from the WorldSnapshot root (for example EngineCapabilities.immutable_paths); it can
    only widen protection. Any declared write equal to, inside or above a protected
    path (parent-object replacement, entity removal) is rejected.

    Pass `world` and `bundle` as raw JSON mappings: only then can the input
    normalisation check run. Pre-built models are accepted with a RAW_INPUT_UNAVAILABLE warning.
    """
    base_version = base_hash = None
    try:
        protected = effective_protected_paths(protected_paths)
        world_model, s1_dict, bundle_model, input_warnings = _parse_inputs(world, bundle)
        base_version, base_hash = world_model.world_version, world_model.state_hash
        _check_base(world_model, bundle_model)

        if bundle_model.is_effective_noop():
            return PatchResult(
                status=PatchStatus.NO_UPDATE_DECLARED,
                base_world_version=base_version,
                base_state_hash=base_hash,
                warnings=input_warnings,
            )

        warnings = input_warnings + _check_bundle_structure(bundle_model)

        existing = {dom: set(ids) for dom, ids in s1_dict.get("content_definitions", {}).items()}
        resolution = resolve_temp_ids(bundle_model, existing)
        warnings += [_from_temp_issue(w, "warning") for w in resolution.warnings]
        if resolution.errors:
            raise _Rejected(PatchStatus.REJECTED_PATCH_ERROR, [_from_temp_issue(e) for e in resolution.errors])
        resolved = resolution.resolved_bundle

        path_errors = _check_runtime_paths(resolved.runtime_adjustments)
        if path_errors:
            raise _Rejected(PatchStatus.REJECTED_PATCH_ERROR, path_errors)
        _check_writes(resolved, protected)

        cand = copy.deepcopy(s1_dict)
        defs = cand.setdefault("content_definitions", {})
        apply_errors: List[PatchIssue] = []
        applied_ops: List[str] = []
        for op in resolved.operations:
            err = _apply_operation(defs, op)
            if err:
                apply_errors.append(err)
            else:
                applied_ops.append(op.op_id)
        applied_adjs: List[str] = []
        for adj in resolved.runtime_adjustments:
            err = _apply_adjustment(cand["runtime_state"], adj)
            if err:
                apply_errors.append(err)
            else:
                applied_adjs.append(adj.adjustment_id)
        if apply_errors:
            raise _Rejected(PatchStatus.REJECTED_PATCH_ERROR, apply_errors)

        cand["state_stage"] = StateStage.CANDIDATE_UNCOMMITTED.value
        candidate = _validate_candidate(cand)
        candidate_dict = candidate.model_dump(mode="json", exclude_unset=True)
        diff = compute_state_diff(s1_dict, candidate_dict)
        trace = dict(
            base_world_version=base_version,
            base_state_hash=base_hash,
            resolved_bundle=resolved,
            temp_id_map=resolution.temp_id_map,
            temp_id_registrations=[TempIdTrace(**r.__dict__) for r in resolution.registrations],
            applied_operation_ids=applied_ops,
            applied_adjustment_ids=applied_adjs,
            warnings=warnings,
        )
        if not diff:
            return PatchResult(status=PatchStatus.NO_EFFECTIVE_CHANGE, **trace)
        return PatchResult(
            status=PatchStatus.CANDIDATE_STRUCTURALLY_VALID,
            candidate_world=candidate,
            candidate_state_hash=candidate.state_hash,
            changed_paths=[ChangedPath(path=p, before=_jsonable(b), after=_jsonable(a)) for p, (b, a) in diff.items()],
            **trace,
        )
    except _Rejected as rej:
        return PatchResult(
            status=rej.status,
            base_world_version=base_version,
            base_state_hash=base_hash,
            errors=rej.errors,
            diagnostic_candidate=rej.diagnostic,
        )
