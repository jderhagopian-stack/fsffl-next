"""Restore only later-year evidence for previously valued coverage additions."""
from fsffl.persistence.contracts import ArtifactKey, canonical_fingerprint
from fsffl.persistence.session import (
    PUBLISHED_GENERATION_ARTIFACT_KIND, PUBLISHED_GENERATION_MODEL_VERSION,
    PUBLISHED_GENERATION_SCOPE_KIND, _published_generation_scope_id,
)
from fsffl.value.career_forward_intrinsic import CareerForwardIntrinsicShadowContract
from .presentation_continuity import MARKET_VALUE_LENSES_ROSTERED_SURFACE, _surface_key


def attach_archived_later_components(*, persistence, context, current_later, career_key, archive,
                                     reference_player_ids=frozenset()):
    """The capsule binds an earlier published exact State and saved Career input.

    Keep already-live later values where available. The rebase always replaces
    the archived Year 1–3 slice with the new canonical Current and does not
    surface the earlier forecasts. Restrict archival recovery to owned players
    that are now eligible for valuation and independently owned reference rows.
    """
    state = context.league_state
    league_id = state.league.league_id
    # Verify this was a durable, previously published owner generation, not a
    # private attempt that happened to leave behind a readable value artifact.
    runtime_key = ArtifactKey(
        PUBLISHED_GENERATION_ARTIFACT_KIND, PUBLISHED_GENERATION_SCOPE_KIND,
        _published_generation_scope_id(context.user_id, state),
        archive["runtime_key"], PUBLISHED_GENERATION_MODEL_VERSION,
    )
    prior = persistence.get_reusable_artifact(runtime_key)
    if (prior is None or prior.key != runtime_key or not prior.reusable
            or canonical_fingerprint(prior.payload) != archive["runtime_key"]
            or prior.payload.get("publication_generation_id") != archive["legacy_generation"]
            or prior.payload.get("league_id") != league_id
            or prior.payload.get("league_state_id") != state.state_id):
        raise ValueError("Coverage later-year archive was not published for this exact owner and State")
    surface_key = _surface_key(
        user_id=context.user_id, league_id=league_id, promotion_id=archive["legacy_generation"],
        surface=MARKET_VALUE_LENSES_ROSTERED_SURFACE,
    )
    surface = persistence.get_reusable_artifact(surface_key)
    wrapper = surface.payload if surface is not None and surface.key == surface_key and surface.reusable else {}
    view = wrapper.get("payload") or {}
    lens = view.get("career_intrinsic") or {}
    if (wrapper.get("league_state_id") != state.state_id or wrapper.get("league_id") != league_id
            or wrapper.get("promotion_id") != archive["legacy_generation"]
            or wrapper.get("surface") != MARKET_VALUE_LENSES_ROSTERED_SURFACE
            or wrapper.get("selected_team_id") != prior.payload.get("selected_team_id")
            or wrapper.get("payload_hash") != archive["surface_hash"]
            or canonical_fingerprint(view) != archive["surface_hash"]
            or lens.get("publication_generation_id") != archive["legacy_generation"]
            or lens.get("league_state_id") != state.state_id
            or lens.get("input_fingerprint") != archive["input"]
            or lens.get("dependency_fingerprint") != archive["dependency"]):
        raise ValueError("Coverage later-year archive does not match the approved published career surface")
    key = ArtifactKey(
        career_key.artifact_kind, career_key.scope_kind, career_key.scope_id,
        archive["storage"], career_key.model_version,
    )
    saved = persistence.get_reusable_artifact(key)
    raw = dict(saved.payload) if saved is not None and saved.key == key and saved.reusable else {}
    if (raw.get("input_fingerprint") != archive["input"]
            or raw.get("_foundation4_dependency_fingerprint") != archive["dependency"]
            or raw.get("_career_expansion_complete") is not True
            or raw.get("_career_retryable_batch_incomplete") is True):
        raise ValueError("Missing exact accepted later-year Career archive")
    from .p0_live_candidate_runtime import valid_live_source_manifest
    provenance = raw["_career_source_manifest"]
    if (not valid_live_source_manifest(provenance)
            or raw["_career_complete_input_fingerprint"] != canonical_fingerprint(
                "career-complete-live-inputs-v1", archive["dependency"], provenance["digest"],
            )):
        raise ValueError("Coverage later-year archive does not prove its exact input evidence")
    roster = {player.player_id for team in state.team_states for player in team.roster}
    already = {row.player_id for row in current_later.estimates}
    required = roster | reference_player_ids
    wanted = (set(context.working_annual_forecast.contract.player_ids) & required) - already
    if not wanted:
        return current_later
    recovery = {**raw, "estimates": [r for r in raw["estimates"] if r["player_id"] in wanted]}
    recovered_ids = {row["player_id"] for row in recovery["estimates"]}
    recovery["player_count"] = len(recovered_ids)
    recovery["player_input_assumptions"] = {
        player_id: note for player_id, note in raw.get("player_input_assumptions", {}).items()
        if player_id in recovered_ids
    }
    for private_key in [k for k in recovery if k.startswith("_")]:
        del recovery[private_key]
    if not recovery["estimates"]:
        return current_later
    approved = CareerForwardIntrinsicShadowContract.model_validate(recovery)
    if approved.evaluation_season != current_later.evaluation_season:
        raise ValueError("Coverage later-year archive has a mismatched evaluation season")
    merged = (*current_later.estimates, *approved.estimates)
    # Retain archive provenance without implying its superseded Year 1 still applies.
    return current_later.model_copy(update={
        "estimates": merged, "player_count": len(merged),
        "player_coverage_failures": {
            pid: reason for pid, reason in current_later.player_coverage_failures.items()
            if pid not in recovered_ids
        },
        "player_input_assumptions": {
            **{
                pid: f"Archived input before the current-year update: {note}"
                for pid, note in approved.player_input_assumptions.items()
            },
            **current_later.player_input_assumptions,
        },
        "input_fingerprint": canonical_fingerprint(
            current_later.input_fingerprint, archive["input"],
            tuple(sorted(row.player_id for row in approved.estimates)),
        ),
    })
