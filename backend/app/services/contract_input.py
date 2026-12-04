"""
Raw-JSON contract boundary shared by PatchProcessor, the SharedValidator and the ModelClient.

`validate_raw_contract` keeps a deep copy of the raw JSON before the first Pydantic parse,
validates it, and compares the raw value with the model dump using the type-aware diff,
so a value accepted only after lax coercion or whitespace stripping is reported instead of
silently normalised. Optionally the Godot exchange boundary and the contract_version label
are checked as well.

A caller that passes an already constructed model gets RAW_INPUT_UNAVAILABLE: its original
JSON cannot be recovered, so the normalisation check cannot run.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Type, Union

from pydantic import BaseModel, ValidationError

from app.core.exchange import godot_exchange_violations
from app.core.json_compare import json_type_aware_diff
from app.core.version import SUPPORTED_CONTRACT_VERSIONS

RAW_INPUT_UNAVAILABLE = "RAW_INPUT_UNAVAILABLE"
INPUT_NORMALIZATION_CHANGED = "INPUT_NORMALIZATION_CHANGED"
UNSUPPORTED_EXCHANGE_VALUE = "UNSUPPORTED_EXCHANGE_VALUE"
CONTRACT_VERSION_UNSUPPORTED = "CONTRACT_VERSION_UNSUPPORTED"
NOT_AN_OBJECT = "NOT_AN_OBJECT"


@dataclass(frozen=True)
class ContractIssue:
    code: str
    message: str
    path: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "message": self.message, "path": self.path, "details": self.details}


@dataclass
class ContractCheck:
    label: str
    model: Optional[BaseModel]
    raw: Optional[Dict[str, Any]]
    errors: List[ContractIssue] = field(default_factory=list)
    warnings: List[ContractIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.model is not None and not self.errors


def jsonable(value: Any) -> Any:
    try:
        json.dumps(value, allow_nan=False)
        return value
    except (TypeError, ValueError):
        return repr(value)


def issues_from_validation_error(code: str, exc: ValidationError, prefix: str = "") -> List[ContractIssue]:
    issues = []
    for err in exc.errors(include_url=False):
        loc = ".".join(str(p) for p in err.get("loc", ()))
        issues.append(
            ContractIssue(
                code=code,
                message=f"{prefix}{loc}: {err.get('msg')}",
                path=loc or None,
                details={"type": err.get("type"), "input": jsonable(err.get("input"))},
            )
        )
    return issues


def normalization_issue(code: str, label: str, raw: Any, model: BaseModel) -> Optional[ContractIssue]:
    diffs = json_type_aware_diff(raw, model.model_dump(mode="json", by_alias=True, exclude_unset=True), path=label)
    if not diffs:
        return None
    return ContractIssue(
        code=code,
        message=f"Pydantic normalisation (lax coercion or whitespace stripping) changed {len(diffs)} value(s) of {label}; "
        "inputs must carry canonical JSON values",
        path=diffs[0].path,
        details={"differences": [d.as_dict() for d in diffs[:50]]},
    )


def validate_raw_contract(
    raw: Union[BaseModel, Mapping[str, Any]],
    model_cls: Type[BaseModel],
    label: str,
    *,
    invalid_code: str,
    check_exchange: bool = False,
    version_fields: Sequence[str] = (),
) -> ContractCheck:
    if isinstance(raw, model_cls):
        warning = ContractIssue(
            code=RAW_INPUT_UNAVAILABLE,
            message=f"{label} was passed as a pre-built {model_cls.__name__}; its original JSON cannot be recovered, "
            "so the input normalisation check was skipped (the API/LLM boundary must pass raw JSON)",
            path=label,
        )
        return ContractCheck(label, raw, None, [], [warning])
    if not isinstance(raw, Mapping):
        return ContractCheck(label, None, None, [ContractIssue(NOT_AN_OBJECT, f"{label} must be a JSON object, got {type(raw).__name__}", label)])
    snapshot = copy.deepcopy(dict(raw))
    errors: List[ContractIssue] = []
    if check_exchange:
        for v in godot_exchange_violations(snapshot, path=label):
            errors.append(ContractIssue(UNSUPPORTED_EXCHANGE_VALUE, f"{v.code}: {v.detail}", v.path, {"reason": v.code}))
    try:
        model = model_cls.model_validate(copy.deepcopy(snapshot))
    except ValidationError as exc:
        return ContractCheck(label, None, snapshot, errors + issues_from_validation_error(invalid_code, exc, f"{label}."))
    issue = normalization_issue(INPUT_NORMALIZATION_CHANGED, label, snapshot, model)
    if issue:
        errors.append(issue)
    for attr in version_fields:
        value = snapshot.get(attr)
        if value is not None and value not in SUPPORTED_CONTRACT_VERSIONS:
            errors.append(
                ContractIssue(
                    CONTRACT_VERSION_UNSUPPORTED,
                    f"{label}.{attr}={value!r}, expected one of {list(SUPPORTED_CONTRACT_VERSIONS)}",
                    f"{label}.{attr}",
                )
            )
    return ContractCheck(label, model, snapshot, errors)
