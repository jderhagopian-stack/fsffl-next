"""Forward-only publication locator for an additive Y2/Y3 release.

This module never publishes a presentation or changes an active pointer.
It returns a candidate to the existing, generation-owned atomic publisher.
"""
from dataclasses import replace
from types import MappingProxyType, SimpleNamespace

from fsffl.forecast.future_contract import FutureForecastContract
from fsffl.persistence.contracts import ReusableArtifactRecord, canonical_fingerprint, utc_now
from fsffl.state.models import Position
from .qualified_y23_authority import (
    annual_owner_scope, select_annual_forecast, _source_locator_key,
)
from .qualified_y23_coverage_seed import materialize_coverage_capsule, read_coverage_capsule
from .qualified_y23_provider import POINTS, VERSION, _read_intake, _score_qualified

LOCATOR_VERSION = "fsffl-shared-annual-coverage-locator-v1"


def _cover_candidate(persistence, runtime, locator):
    state = runtime.league_state
    body, binding = locator["coverage"], locator["binding"]
    scope = body["scope"]
    if (scope["owner_fingerprint"] != canonical_fingerprint(runtime.user_id)
            or scope["league_id"] != state.league.league_id
            or scope["season"] != state.league.season
            or scope["completed_week"] > (state.completed_through_week or 0)
            or binding["user_id"] != runtime.user_id
            or binding["league_id"] != state.league.league_id
            or binding["season"] != state.league.season
            or binding["completed_week"] != scope["completed_week"]
            or binding["rules_fingerprint"] != canonical_fingerprint(
                state.league.rules.model_dump(mode="json"),
            )):
        raise ValueError("Coverage locator is outside this owner's forecast and scoring scope")
    parent = _read_intake(persistence, binding)
    if parent is None or parent.receipt.scoring_sha256 != scope["scoring_sha256"]:
        raise ValueError("The original qualified forecast inputs cannot be authenticated")
    material = materialize_coverage_capsule(parent, body)
    # Roster State remains unchanged. This is a newer proof of *the same*
    # completed weeks and immutable original football inputs. Scope and receipt
    # dates prevent undisclosed future events; the scored vintage is explicit.
    football_state = SimpleNamespace(
        league=state.league,
        as_of=max(state.as_of, material.receipt.captured_at),
        completed_through_week=scope["completed_week"],
        players=tuple(SimpleNamespace(player_id=i.player_id, position=Position(i.position))
                      for i in material.identities),
    )
    if material.receipt.captured_at > utc_now():
        raise ValueError("Stored coverage observation is future-dated")
    _, rows, support, residual = _score_qualified(football_state, material, include_native=True)
    intended = {(i.player_id, h) for i in material.identities for h in (2, 3)}
    if intended != set(rows) or intended != set(support):
        raise ValueError("An approved expansion player lacks a valid pair")
    forecast = FutureForecastContract(
        evaluation_season=scope["season"], scoring_coordinate=POINTS,
        forecast_model_version=VERSION, forecast_source="qualified-additive-coverage",
        forecasts=tuple(rows[k] for k in sorted(rows)),
        provenance={
            "candidate_rows": len(rows), "completed_week": scope["completed_week"],
            "workload_observed_at": material.receipt.captured_at.isoformat(),
            "rare_scoring_residual_provisional": any(residual.values()),
        },
    )
    source_identity = canonical_fingerprint(LOCATOR_VERSION, locator)
    selected = select_annual_forecast(
        None, forecast, native_support=support, exact_source_identity=source_identity,
    )
    archive = body["later_archive"] if scope["state_id"] == state.state_id else None
    return replace(selected, owner_scope=annual_owner_scope(runtime), coverage_revision=True,
                   coverage_later_archive=MappingProxyType(dict(archive)) if archive else None)


def prepare_coverage_revision(persistence, runtime, prior_published_fingerprint, *, previous, owns_state):
    """Replay an expanded publication before considering current-State old inputs.

    An active coverage release remains valid with all rollout flags off. A
    capsule is only admissible if it exactly targets the still-served parent.
    """
    if persistence is None or not prior_published_fingerprint or not owns_state(runtime):
        return None
    previous_key = _source_locator_key(runtime, prior_published_fingerprint)
    if previous is not None and previous.payload.get("coverage_locator") is not None:
        if (previous.key != previous_key or not previous.reusable
                or previous.payload["coverage_locator"] != LOCATOR_VERSION):
            raise ValueError("Invalid published coverage locator")
        selected = _cover_candidate(persistence, runtime, previous.payload)
        if selected.fingerprint != prior_published_fingerprint:
            raise ValueError("Stored coverage release changed after publication")
        return selected if owns_state(runtime) else None

    body = read_coverage_capsule(runtime, prior_published_fingerprint)
    if body is None:
        return None
    if (previous is None or previous.key != previous_key or not previous.reusable
            or not isinstance(previous.payload.get("binding"), dict)):
        raise ValueError("No exact prior forecast source exists for this coverage expansion")
    if previous.payload["binding"].get("league_state_id") != runtime.league_state.state_id:
        # An existing canonical source may follow later roster States. The
        # operator must stage coverage for the source being audited, not a
        # newly changed league State with different core evidence.
        raise ValueError("Coverage admission requires the exact audited source State")
    # Record the State's exact player identity/positions once as an admission
    # check. Replays are tied to these validated identities, not fantasy ownership.
    positions = {p.player_id:p.position.value for p in runtime.league_state.players}
    if any(positions.get(i["player_id"]) != i["position"] for i in body["identities"]):
        raise ValueError("Coverage delta contains identities outside the audited player registry")
    locator = {"coverage_locator": LOCATOR_VERSION, "binding": previous.payload["binding"], "coverage": body}
    selected = _cover_candidate(persistence, runtime, locator)
    if not owns_state(runtime):
        return None
    next_key = _source_locator_key(runtime, selected.fingerprint)
    existing = persistence.get_reusable_artifact(next_key)
    if existing is None:
        persistence.put_artifact(ReusableArtifactRecord(key=next_key, payload=locator, computed_at=utc_now()))
    elif existing.key != next_key or not existing.reusable or existing.payload != locator:
        raise ValueError("Coverage source locator is not immutable")
    return selected if owns_state(runtime) else None


def published_coverage_has_exact_archive(persistence, runtime, published_fingerprint):
    """Cheap startup check; the admitted prepare path verifies/replays the source."""
    state = runtime.league_state
    if persistence is None or state is None:
        return False
    key = _source_locator_key(runtime, published_fingerprint)
    if key is None:
        return False
    record = persistence.get_reusable_artifact(key)
    if record is None or record.key != key or not record.reusable:
        return False
    if record.payload.get("coverage_locator") != LOCATOR_VERSION:
        return False
    coverage = record.payload.get("coverage") or {}
    scope = coverage.get("scope") or {}
    return (scope.get("state_id") == state.state_id
            and scope.get("owner_fingerprint") == canonical_fingerprint(runtime.user_id)
            and scope.get("league_id") == state.league.league_id
            and bool(coverage.get("later_archive")))
