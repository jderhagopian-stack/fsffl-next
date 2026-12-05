"""Private chart and exhibit configurations in the existing pooled artifact store."""
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint


class FrozenChart(BaseModel):
    """Private copy of a bounded consumer chart, retained at the owner's request."""

    model_config = ConfigDict(extra="forbid")
    as_of: datetime
    # Optional for earlier chart snapshots, whose display names cannot identify a franchise.
    entity_ids: Annotated[list[Annotated[str, Field(min_length=1, max_length=240)]], Field(max_length=32)] | None = None
    comparison_basis: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")] | None = None
    labels: Annotated[list[Annotated[str, Field(max_length=140)]], Field(min_length=2, max_length=3)]
    rows: Annotated[list[tuple[Annotated[str, Field(max_length=160)], FiniteFloat | None]
                         | tuple[Annotated[str, Field(max_length=160)], FiniteFloat | None, FiniteFloat | None]],
                    Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def validate_axes(self):
        if any(len(row) != len(self.labels) for row in self.rows) or self.as_of.tzinfo is None:
            raise ValueError("Each observation must match its dated chart axes")
        if self.entity_ids is not None and (len(self.rows) != len(self.entity_ids) or len(set(self.entity_ids)) != len(self.rows)):
            raise ValueError("Each frozen observation needs one distinct entity ID")
        if self.comparison_basis is not None and self.entity_ids is None:
            raise ValueError("Comparing dated observations requires stable IDs")
        return self


class StudioBookmark(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: Literal["franchise", "player", "owner", "trade", "draft", "season"] = "franchise"
    key: Annotated[str, Field(max_length=48)]
    x: Annotated[str, Field(max_length=48)] = ""
    type: Literal["Bars", "Trend", "Scatter", "Table", "Distribution", "Exhibit"]
    draftSource: Literal["rights","resume"] = "rights"
    firstYear: Annotated[str | None, Field(pattern=r"^[0-9]{4}$")] = None
    overlay: Literal["none", "median"] = "none"
    exhibit: Annotated[str, Field(max_length=40)] = ""
    week: Annotated[str, Field(pattern=r"^([0-9]|1[0-8])$")]
    archiveYear: Annotated[str, Field(pattern=r"^[0-9]{4}$")]
    order: Literal["low", "high", "name"] = "high"
    subset: Annotated[str, Field(max_length=240)] = "all"
    group: Annotated[str, Field(max_length=100)] = "all"
    name: Annotated[str, Field(max_length=80)] = ""
    frozen: FrozenChart | None = None
    pinned: bool = False
    stateId: Annotated[str, Field(min_length=1, max_length=240)]
    generation: Annotated[str | None, Field(max_length=240)] = None

    @model_validator(mode="after")
    def validate_frozen_view(self):
        if self.frozen is not None:
            if self.frozen.comparison_basis is not None and self.subject != "franchise":
                raise ValueError("Cross-date comparisons require an observed franchise study")
            axes = {"Bars": 2, "Scatter": 3}
            if self.subject not in {"franchise", "player"} or axes.get(self.type) != len(self.frozen.labels):
                raise ValueError("Frozen charts require compatible player or franchise axes")
        return self


class CollectionEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: Annotated[str | None, Field(max_length=64)] = None
    items: Annotated[list[StudioBookmark], Field(max_length=40)]


def install_studio_collection(application, store, persistence, require_user):
    def identity(user_id, state_id):
        state = store.get(user_id).league_state
        if state is None or state.state_id != state_id:
            raise HTTPException(409, "League context changed. Reopen your collection.")
        scope = canonical_fingerprint(user_id, state.league.league_id)
        return ArtifactKey("studio_collection", "account_league", scope, "current", "v1")

    @application.get("/api/analytics/studio/collection")
    def get_collection(state_id: str, user_id: str = Depends(require_user)):
        key = identity(user_id, state_id)
        row = persistence.get_reusable_artifact(key) if persistence else None
        return {"durable": bool(persistence), **(row.payload if row else {"items": [], "revision": None})}

    @application.put("/api/analytics/studio/collection")
    def save_collection(state_id: str, edit: CollectionEdit, user_id: str = Depends(require_user)):
        key = identity(user_id, state_id)
        if persistence is None:
            raise HTTPException(503, "Account storage is unavailable.")
        items = [item.model_dump(mode="json") for item in edit.items]
        payload = {"revision": canonical_fingerprint(items), "items": items}
        record = ReusableArtifactRecord(key, payload, datetime.now(UTC))
        if not persistence.replace_versioned_artifact(record, expected_revision=edit.revision):
            current = persistence.get_reusable_artifact(key)
            if not current or current.payload != payload:
                raise HTTPException(409, "Your collection changed in another window. Reopen Collect and retry.")
        return {"revision": payload["revision"]}
