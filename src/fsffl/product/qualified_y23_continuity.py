"""Opt-in, saved-only sidecar for qualified Y2/Y3 Forecast output.

The background owner supplies verified input, identity and scoring receipts.
This module neither acquires data nor runs inference. No production route
uses it until the acquisition owner and release validation are wired.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from math import isfinite
import logging
import os

from fsffl.forecast.future_contract import (
    CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE as POINTS,
    FutureForecastContract,
)
from fsffl.forecast.nflverse_weekly_workload import HEX64, WorkloadCapture
from fsffl.persistence.contracts import (
    ArtifactKey, ReusableArtifactRecord, canonical_fingerprint, utc_now,
)


ARTIFACT = "fsffl_qualified_y23_forecast"
VERSION = "fsffl-y23-xiv-xviii-qualified-sidecar-v1"
FLAG = "FSFFL_HYBRID_Y23_BETA"
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class QualifiedY23Receipt:
    workload_asset_sha256: str
    completed_games_sha256: str
    identity_sha256: str
    annual_anchor_sha256: str
    scoring_sha256: str
    owned_package_sha256: str
    captured_at: datetime

    def __post_init__(self):
        if self.captured_at.tzinfo is None or self.captured_at.utcoffset() is None:
            raise ValueError("Y2/Y3 receipt needs an aware capture time")
        for key, value in asdict(self).items():
            if key != "captured_at" and not HEX64.fullmatch(value):
                raise ValueError("Y2/Y3 receipt digest is not a SHA-256 hex fingerprint")

    def matches(self, capture: WorkloadCapture) -> bool:
        return (
            self.workload_asset_sha256 == capture.asset_sha256
            and self.completed_games_sha256 == capture.final_games_receipt_sha256
        )

    def dump(self) -> dict[str, str]:
        return {**asdict(self), "captured_at": self.captured_at.isoformat()}

    @classmethod
    def from_payload(cls, payload):
        return cls(**{**payload, "captured_at": datetime.fromisoformat(payload["captured_at"])})


def enabled(user_id: str) -> bool:
    return (os.getenv(FLAG) == "1" and bool(user_id)
            and user_id == os.getenv("FSFFL_BETA_USERNAME"))


def _binding(runtime):
    state = runtime.league_state
    evidence = runtime.forecast_evidence
    if state is None or evidence is None:
        return None
    at = evidence.runtime_result.evaluation_as_of
    if not 1 <= (state.completed_through_week or 0) <= 18 or at > state.as_of:
        return None
    values = {
        "user_id": runtime.user_id,
        "league_id": state.league.league_id,
        "league_state_id": state.state_id,
        "season": state.league.season,
        "completed_week": state.completed_through_week,
        "rules_fingerprint": canonical_fingerprint(state.league.rules.model_dump(mode="json")),
        "evidence_model_version": evidence.model_version,
        "evaluation_as_of": at.isoformat(),
    }
    key = ArtifactKey(ARTIFACT, "user_league_state", state.state_id,
                      canonical_fingerprint(values), VERSION)
    return values, key


def qualified_y23_cache_key(runtime):
    """The exact artifact identity; flag-off or unbound requests have no key."""
    if not enabled(runtime.user_id):
        return None
    binding = _binding(runtime)
    return (binding[1], runtime.league_state.as_of) if binding is not None else None


def _validate(runtime, candidate: FutureForecastContract) -> None:
    state = runtime.league_state
    if (candidate.evaluation_season != state.league.season
            or candidate.forecast_model_version != VERSION
            or candidate.scoring_coordinate != POINTS):
        raise ValueError("invalid Y2/Y3 scoring, season, or model coordinate")
    position_by_player = {p.player_id: p.position for p in state.players}
    by_player: dict[str, set[int]] = {}
    for row in candidate.forecasts:
        if (row.year_index not in (2, 3)
                or position_by_player.get(row.player_id) != row.position
                or row.position.value not in ("QB", "RB", "WR", "TE")):
            raise ValueError("Y2/Y3 row has wrong player, position or horizon")
        if any(x is not None and (not isfinite(x) or x < 0)
               for x in (row.central_expectation, row.stddev, row.p10, row.p25,
                         row.p50, row.p75, row.p90)):
            raise ValueError("Y2/Y3 row has invalid numeric output")
        by_player.setdefault(row.player_id, set()).add(row.year_index)
    if any(years != {2, 3} for years in by_player.values()):
        raise ValueError("Y2/Y3 must have both horizons for every reported player")


def publish_owned_y23(
    persistence, runtime, *, capture: WorkloadCapture, receipt: QualifiedY23Receipt,
    candidate: FutureForecastContract, owns_state,
) -> bool:
    """Call only under the existing authenticated background publication owner."""
    if persistence is None or not enabled(runtime.user_id):
        return False
    binding = _binding(runtime)
    if binding is None or not owns_state(runtime):
        return False
    values, key = binding
    if (not receipt.matches(capture) or capture.season != values["season"]
            or capture.completed_week != values["completed_week"]
            or receipt.captured_at > runtime.league_state.as_of):
        raise ValueError("Y2/Y3 source receipt is outside this State")
    _validate(runtime, candidate)
    payload = {"binding": values, "receipt": receipt.dump(),
               "contract": candidate.model_dump(mode="json")}
    prior = persistence.get_reusable_artifact(key)
    if prior is not None:
        if prior.payload != payload:
            raise ValueError("a different qualified Y2/Y3 receipt already owns this State")
        return True
    if not owns_state(runtime):
        return False
    persistence.put_artifact(ReusableArtifactRecord(key=key, payload=payload,
                                                   computed_at=utc_now()))
    return True


def read_exact_owned_y23(persistence, runtime) -> FutureForecastContract | None:
    """No downloads or inference: restore exactly the admitted version or nothing."""
    if persistence is None or not enabled(runtime.user_id):
        return None
    binding = _binding(runtime)
    if binding is None:
        return None
    values, key = binding
    try:
        record = persistence.get_reusable_artifact(key)
    except Exception as exc:
        LOG.warning("Qualified Y2/Y3 storage unavailable type=%s", type(exc).__name__)
        return None
    if record is None or record.payload.get("binding") != values:
        return None
    try:
        receipt = QualifiedY23Receipt.from_payload(record.payload["receipt"])
        if receipt.captured_at > runtime.league_state.as_of:
            return None
        candidate = FutureForecastContract.model_validate(record.payload["contract"])
        _validate(runtime, candidate)
    except (TypeError, ValueError, KeyError, AttributeError):
        return None
    return candidate


def display_y23_source(runtime, future: FutureForecastContract | None, *, player_id=None):
    """The forecast vintage, not the State/roster date; only shown in private beta."""
    if not enabled(getattr(runtime, "user_id", "")):
        return None
    qualified = future is not None and future.forecast_model_version == VERSION
    if qualified and player_id is not None:
        rows = future.rows_for_player(player_id)
        qualified = all(row.model_version == VERSION for row in rows)
        missing = [future.evaluation_season+i-1 for i in (2, 3)
                   if not any(row.year_index == i for row in rows)]
        if qualified and missing:
            result = {"status": "unavailable", "label": "Years 2–3 forecast unavailable"}
            if (future.scoring_coordinate == POINTS and runtime.league_state is not None
                    and future.evaluation_season == runtime.league_state.league.season):
                result.update(missing_seasons=missing, completed_week=future.provenance.get("completed_week"))
                if len(missing) == 1:
                    result["label"] = f"{missing[0]} forecast unavailable"
            return result
    if qualified:
        week = future.provenance.get("completed_week")
        label = f"Forecast updated through NFL Week {week}" if type(week) is int else "Qualified forecast"
        return {"status": "qualified", "label": label, "completed_week": week,
                "observed_at": future.provenance.get("workload_observed_at")}
    if future is not None:
        return {"status": "previous_forecast",
                "label": "Previous Years 2–3 forecast · updated data not yet qualified"}
    return {"status": "unavailable", "label": "Years 2–3 forecast unavailable"}
