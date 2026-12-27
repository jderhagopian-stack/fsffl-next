"""Exercise legacy restore, cross-surface consistency and the publication boundary."""
from dataclasses import replace
from datetime import timedelta

import pytest

from fsffl.persistence.session import DurableRuntimeSnapshot
from fsffl.product.league_atlas import _pick_map
from fsffl.product.native_pick_prior_runtime import published_pick_values
from fsffl.product.persistent_runtime import PersistentPrivateBetaRuntimeStore
from fsffl.product.pick_inventory import with_current_capital, with_current_rights
from fsffl.product.trade_center_view import build_trade_center_browser_view, resolve_owned_asset_ref
from fsffl.product.weekly_report import build_weekly_report
from fsffl.state.closing_draft_order import corroborate_saved_close
from fsffl.state.history import InMemorySnapshotStore
from fsffl.state.serialization import load_state_json
from fsffl.state.settled_draft_order import pick_positions
from tests.test_native_pick_prior_production import fixture
from tests.test_persistent_runtime_restore import MemoryPersistence
from tests.test_weekly_report import _weekly_draft_state


def _edition(week):
    state, _, _ = _weekly_draft_state(week, playoff_order="elimination", tiebreak="record_h2h_points_for")
    return load_state_json(state.canonical_json())


def _moved(before, delta):
    """A separate retrieval of the very same provider publication."""
    stamp = before.as_of + timedelta(minutes=delta)

    def repost(p):
        return p.model_copy(update=dict(effective_at=stamp, retrieved_at=stamp))

    return before.model_copy(update={
        "as_of": stamp,
        "provenance": tuple(map(repost, before.provenance)),
        "team_states": tuple(t.model_copy(update={
            "max_points_for_provenance": repost(t.max_points_for_provenance)
        }) for t in before.team_states),
    })


def test_previous_edition_restores_without_repricing_the_snapshot_or_reading_history_on_get(monkeypatch):
    old, later = _edition(14), _edition(15)
    team = later.teams[0].team_id
    snapshot = DurableRuntimeSnapshot(later, team, publication_generation_id="same")
    monkeypatch.setattr("fsffl.product.persistent_runtime.restore_runtime_snapshot", lambda *a, **kw: snapshot)

    class Counted(InMemorySnapshotStore):
        reads = 0

        def iter_recent_at_or_before(self, league_id, as_of, *, limit):
            self.reads += 1
            assert limit <= 4
            yield from super().iter_recent_at_or_before(league_id, as_of, limit=limit)

    history = Counted([old, later])
    runtime = PersistentPrivateBetaRuntimeStore(MemoryPersistence(), state_snapshot_store=history)
    restored = runtime.restore_user("owner")
    current = restored.league_state
    assert restored.publication_generation_id == "same"
    assert current.canonical_json() == later.canonical_json()
    assert current.state_id == later.state_id
    assert sum(r.status == "settled" for r in pick_positions(later).values()) == 6
    rows = build_weekly_report(current, None)["draft_board"]["rows"]
    assert [row["slot"] for row in rows] == [*range(1, 9), None, None, None, None]
    for _ in range(2):
        read = runtime.get("owner")
        catalog = build_trade_center_browser_view(read.league_state, focal_team_id=team)
        picks = [a for t in (catalog.focal_team, *catalog.counterparties) for a in t.assets if a.pick_id]
        assert len(picks) == 36
        assert sum(a.position_status == "settled" for a in picks) == 24
        assert sum(a.position_status == "unavailable" for a in picks) == 12
    assert history.reads == 1


def test_repeated_leg_and_corrections_cannot_confirm_a_legacy_board():
    old, week = _edition(14), _edition(15)
    again = _moved(week, 10)
    repeated = corroborate_saved_close(again, InMemorySnapshotStore([week]))
    assert sum(p.status == "provisional" for p in pick_positions(repeated).values()) == 18
    confirmed = corroborate_saved_close(again, InMemorySnapshotStore([old, week]))
    assert sum(p.status == "settled" for p in pick_positions(confirmed).values()) == 24
    adjusted = confirmed.model_copy(update={"team_states": tuple(
        t.model_copy(update={"max_points_for": 1200}) if t.team_id.endswith(":3") else t
        for t in confirmed.team_states
    )})
    assert sum(p.status == "provisional" for p in pick_positions(adjusted).values()) == 18
    # A same-leg correction followed by a reversal cannot skip past the correction.
    corrected = load_state_json(adjusted.canonical_json())
    latest = _moved(week, 20)
    reopened = corroborate_saved_close(latest, InMemorySnapshotStore([old, week, corrected]))
    assert sum(p.status == "provisional" for p in pick_positions(reopened).values()) == 18
    for bad in [old.model_copy(update={"winners_bracket": ()}), old.model_copy(update={"provenance": ()}),
                old.model_copy(update={"matchups": ()}), old.model_copy(update={"league": old.league.model_copy(
                    update={"league_id": "foreign"})})]:
        assert corroborate_saved_close(week, InMemorySnapshotStore([bad])) is week


def test_exact_inventory_updates_the_matching_cached_surface_only():
    runtime, _, _, release = fixture()
    old = runtime.league_state
    a, b = old.draft_picks
    state = old.model_copy(update={
        "draft_picks": (a.model_copy(update={"verified_slot": 1}), b.model_copy(update={"verified_slot": 2})),
        "pick_ownership": tuple(o.model_copy(update={
            "owner_team_id": "alpha" if o.owner_team_id == "beta" else "beta"
        }) for o in old.pick_ownership),
    })
    runtime = replace(runtime, league_state=state, simulation_analytics=None)

    def binding(ctx):
        assert ctx is runtime
        return release, None, None

    identity = dict(league_state_id=state.state_id, league_id=state.league.league_id)
    generation = runtime.publication_generation_id
    capital = _pick_map(state)
    row = next(t["owned"][0] for t in capital["teams"] if t["team_id"] == "alpha")
    row.update(projected_slot={"expected_slot": 1.25}, position_label="Old label")
    payload = dict(**identity, publication_generation_id=generation, pick_map=capital)
    result = with_current_capital(runtime, payload, binding)
    updated = next(t["owned"][0] for t in result["pick_map"]["teams"] if t["team_id"] == "alpha")
    assert updated["position_label"] == "2027 1.02"
    assert updated["projected_slot"] is None and row["position_label"] == "Old label"
    assert updated["slot_intrinsic"]["three_year"] == 14.28
    assert updated["slot_intrinsic"]["career"] == 24.0
    assert updated["slot_intrinsic"]["status"] == release.status
    assert resolve_owned_asset_ref(state, team_id="alpha", asset_ref="pick:pick:beta").pick_id == b.pick_id
    with pytest.raises(ValueError, match="currently owned"):
        resolve_owned_asset_ref(state, team_id="beta", asset_ref="pick:pick:beta")
    view = dict(team_id="alpha", context=identity, publication_generation_id=generation,
                draft_picks=[{"pick": state.draft_picks[1].model_dump(mode="json")}])
    match, = with_current_rights(runtime, [view], binding)
    assert match["draft_picks"][0]["slot_intrinsic"] == updated["slot_intrinsic"]
    child = {k: v for k, v in view.items() if k != "publication_generation_id"}
    nested, = with_current_rights(runtime, [child], binding, surface=payload)
    assert nested["draft_picks"] == match["draft_picks"]
    assert "publication_generation_id" not in nested
    contradictory = dict(child, publication_generation_id="other")
    assert with_current_rights(runtime, [contradictory], binding, surface=payload) == [contradictory]
    assert "slot_intrinsic" not in view["draft_picks"][0]
    for changed in (dict(publication_generation_id="other"), dict(league_id="other"), dict(league_state_id="other")):
        stale = {**payload, **changed}
        assert with_current_capital(runtime, stale, binding) is stale
        assert with_current_rights(runtime, [child], binding, surface=stale) == [child]
    for stale in ({**view, "team_id": "beta"}, {**view, "publication_generation_id": "other"}):
        assert with_current_rights(runtime, [stale], binding) == [stale]
    missing, = with_current_rights(runtime, [view], None)
    assert missing["draft_picks"][0]["slot_intrinsic"] is None
    assert missing["draft_picks"][0]["position_status"] == "official"

    duplicate = state.model_copy(update={"draft_picks": tuple(
        p.model_copy(update={"verified_slot": 1}) for p in state.draft_picks)})
    assert all(p.status == "conflict" for p in pick_positions(duplicate).values())
    assert not published_pick_values(replace(runtime, league_state=duplicate), release, None)[1]


def test_explicit_non_linear_order_never_compiles_as_standard_linear_rules():
    from fsffl.state.account_rules import DraftOrderSettings

    for finish in ("elimination", "placement_games"):
        terms = dict(non_playoff_order="record", playoff_order=finish, tiebreak="record_h2h_points_for")
        assert DraftOrderSettings(**terms).supported
        assert DraftOrderSettings(**terms, origin_slot_carries_across_rounds=True).supported
        assert not DraftOrderSettings(**terms, origin_slot_carries_across_rounds=False).supported
