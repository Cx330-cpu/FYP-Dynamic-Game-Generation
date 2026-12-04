"""
CONNECTION-TEST CONTRACTS for the real-provider smoke tests (IMP-602 Smoke A/B/C).

These are not game-content contracts and must never be presented as v1.2.1 production data.
They are closed (extra fields forbidden) and every field is required, so they fit strict
JSON-schema structured output without adaptation. Answers to the world probe can be checked
deterministically against the IMP-401 export.
"""
from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_KIND = "CONNECTION_TEST_CONTRACT"


class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConnectionProbe(_Closed):
    status: Literal["ok"]
    echo_token: str = Field(min_length=1)


class StructuredProbe(_Closed):
    integer_value: int
    boolean_value: bool
    string_value: str
    list_value: List[int]


class WorldUnderstandingProbe(_Closed):
    player_current_region_id: str
    region_ids: List[str]
    inventory_item_ids: List[str]
    encounter_count: int
    proposes_world_update: bool
