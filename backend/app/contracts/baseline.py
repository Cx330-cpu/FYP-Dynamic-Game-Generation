"""Model-authored part of a G1 proposal. Transport and CAS fields belong to the engine."""
from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.contracts.common import StrictModel
from app.contracts.coordination import ContentOperation, RuntimeAdjustment
from app.contracts.world import NpcEntity, NpcRuntimeState, RegionEntity, RegionExit


class BaselineOperation(ContentOperation):
    agent_id: Literal["single_agent_baseline"]
    task_id: Literal["g1"]
    repaired_from_op_id: None = None


class BaselineAdjustment(RuntimeAdjustment):
    agent_id: Literal["single_agent_baseline"]
    task_id: Literal["g1"]


class BaselineProposal(StrictModel):
    decision: Literal["update", "no_update"]
    generation_intent: str = Field(min_length=1)
    operations: list[BaselineOperation]
    runtime_adjustments: list[BaselineAdjustment]

    @model_validator(mode="after")
    def consistent_decision(self):
        if self.decision == "no_update" and (self.operations or self.runtime_adjustments):
            raise ValueError("a declared no_update must have empty change lists")
        return self


class TypedOperation(StrictModel):
    op_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class StandardOperation(BaselineOperation):
    kind: Literal["standard"]


class CreateRegion(TypedOperation):
    kind: Literal["create_region"]
    region: RegionEntity


class ConnectRegions(TypedOperation):
    kind: Literal["connect_regions"]
    source_region_id: str = Field(min_length=1)
    exit_id: str = Field(min_length=1)
    exit: RegionExit


class CreateNpc(TypedOperation):
    kind: Literal["create_npc"]
    npc: NpcEntity
    runtime: NpcRuntimeState


class G1ProposalV1_3(BaselineProposal):
    operations: list[Annotated[StandardOperation | CreateRegion | ConnectRegions | CreateNpc,
                               Field(discriminator="kind")]]


def compile_g1_proposal(proposal: G1ProposalV1_3, definitions: dict) -> tuple[dict, dict]:
    """Lower authored operations to B0 and describe every source-to-output binding."""
    provenance = {"agent_id": "single_agent_baseline", "task_id": "g1"}
    regions = set(definitions.get("regions", {}))
    region_creates = {}
    for op in proposal.operations:
        if isinstance(op, CreateRegion):
            rid = op.region.id
            if rid in regions:
                raise ValueError(f"duplicate region create: {rid}")
            regions.add(rid)
            region_creates[rid] = (op.op_id, op.region.model_dump(mode="json", exclude_unset=True))

    def check_exit(source, exit_id, exit_def):
        target = exit_def["target_region_id"]
        if source not in regions or target not in regions:
            raise ValueError(f"exit {source}.{exit_id} references missing region: {source} -> {target}")

    links = set()
    operations = []
    adjustments = [adj.model_dump(mode="json") for adj in proposal.runtime_adjustments]
    mapping = {"operations": [], "runtime_adjustments": [
        {"index": i, "adjustment_id": adj["adjustment_id"], "path": adj["path"]}
        for i, adj in enumerate(adjustments)]}
    ids = set()
    for i, op in enumerate(proposal.operations):
        if op.op_id in ids:
            raise ValueError(f"duplicate operation ID: {op.op_id}")
        ids.add(op.op_id)
        outputs = [{"operation_id": op.op_id}]
        common = {"op_id": op.op_id, "reason": op.reason, **provenance}
        if isinstance(op, StandardOperation):
            if op.op == "create" and op.domain in {"regions", "npcs"}:
                raise ValueError(f"{op.op_id}: use the typed create for {op.domain}")
            operations.append(op.model_dump(mode="json", exclude={"kind"}))
        elif isinstance(op, CreateRegion):
            rid = op.region.id
            patch = region_creates[rid][1]
            for xid, ex in patch.get("exits", {}).items():
                check_exit(rid, xid, ex)
            operations.append({**common, "op": "create", "domain": "regions", "target_id": rid, "patch": patch})
        elif isinstance(op, ConnectRegions):
            rid, xid = op.source_region_id, op.exit_id
            ex = op.exit.model_dump(mode="json", exclude_unset=True)
            check_exit(rid, xid, ex)
            if (rid, xid) in links:
                raise ValueError(f"duplicate exit write: {rid}.{xid}")
            links.add((rid, xid))
            if rid in region_creates:
                create_id, patch = region_creates[rid]
                exits = patch.setdefault("exits", {})
                if xid in exits:
                    raise ValueError(f"duplicate exit write: {rid}.{xid}")
                exits[xid] = ex
                outputs = [{"operation_id": create_id, "path": f"exits.{xid}"}]
            else:
                operations.append({**common, "op": "update", "domain": "regions", "target_id": rid,
                                   "patch": {"exits": {xid: ex}}})
                outputs[0]["path"] = f"exits.{xid}"
        else:
            npc = op.npc
            if npc.home_region_id not in regions or op.runtime.region_id not in regions:
                raise ValueError(f"{npc.id}: NPC definition or runtime references a missing region")
            operations.append({**common, "op": "create", "domain": "npcs", "target_id": npc.id,
                               "patch": npc.model_dump(mode="json", exclude_unset=True)})
            path = f"npc_runtime.{npc.id}"
            adjustment_id = op.op_id + "__runtime"
            adjustments.append({"adjustment_id": adjustment_id, "path": path, "reason": op.reason,
                                "value": op.runtime.model_dump(mode="json"), **provenance})
            outputs.append({"adjustment_id": adjustment_id, "path": path})
        mapping["operations"].append({"index": i, "op_id": op.op_id, "outputs": outputs})
    adjustment_ids = [adj["adjustment_id"] for adj in adjustments]
    if len(set(adjustment_ids)) != len(adjustment_ids):
        raise ValueError("duplicate runtime adjustment ID")
    return {"generation_intent": proposal.generation_intent, "operations": operations,
            "runtime_adjustments": adjustments}, mapping
