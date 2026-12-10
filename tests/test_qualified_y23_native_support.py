from datetime import UTC, datetime, timedelta
from math import fsum
from types import SimpleNamespace as NS
import os
from unittest import TestCase
from unittest.mock import patch

from fsffl.forecast.future_contract import FutureForecastContract
from fsffl.forecast.nflverse_weekly_workload import Workload, WorkloadCapture
from fsffl.product import qualified_y23_provider as mod
from fsffl.product.qualified_y23_continuity import (
    ARTIFACT, FLAG, QualifiedY23Receipt, publish_owned_y23,
)
from fsffl.state.models import Position


class TestQualifiedNativeY23Support(TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"FSFFL_BETA_USERNAME": "native-fixture", FLAG: "1"})
        env.start()
        self.addCleanup(env.stop)

    def build(self, with_residual=True):
        at = datetime(2026, 12, 9, tzinfo=UTC)
        settings = {**mod._CORE, **(mod._RARE_WEIGHTS if with_residual else {})}
        rules = NS(scoring=[NS(stat=k, points=v) for k, v in settings.items()],
                   lineup=(), model_dump=lambda **_: {"scoring": settings})
        p, f, g = "sleeper:player:123", "sleeper:player:456", "00-0000001"
        league = NS(season=2026, rules=rules, league_id="native-league")
        state = NS(state_id="native-state", as_of=at, league=league, completed_through_week=13,
                   players=tuple(NS(player_id=i, position=Position.QB) for i in (p, f)),
                   team_states=(NS(roster=(NS(player_id=p), NS(player_id=f))),))
        rt = NS(user_id="native-fixture", league_state=state, forecast_evidence=NS(
            model_version="fixture", runtime_result=NS(evaluation_as_of=at)))
        ids = (mod.QualifiedIdentity(g, p, "QB"),)
        anchors = tuple(mod.AnnualAnchor(g, "QB", year, 2025, True, 23.0, pick=77.0)
                        for year in (2, 3))
        capture = WorkloadCapture(2026, 13, "a"*64, "b"*64, 193, 4327,
                                  (Workload(g, "QB", 18700, 220, 8),))
        receipt = QualifiedY23Receipt(
            "a"*64, "b"*64, mod._rows_fingerprint(ids, lambda row: row.player_id),
            mod._rows_fingerprint(anchors, lambda row: (row.gsis_id, row.position, row.year_index)),
            mod.offense_scoring_policy(rules)[0], mod.PACKAGE_FINGERPRINT, at,
        )
        material = mod.QualifiedProviderInputs(capture, receipt, ids, anchors)
        records = {}
        store = NS(get_reusable_artifact=records.get,
                   put_artifact=lambda record: records.__setitem__(record.key, record))
        self.assertTrue(mod.publish_prequalified_y23_input(store, rt, material, owns_state=lambda _: True))
        ordinary = mod.QualifiedY23Provider(lambda _: material, lambda _: None)
        with patch.object(mod, "build_native_y23_distribution", side_effect=AssertionError("default")):
            _, _, default_contract = ordinary(rt)
        fallback = FutureForecastContract(
            evaluation_season=2026, scoring_coordinate=default_contract.scoring_coordinate,
            forecast_model_version="incumbent", forecast_source="incumbent",
            forecasts=tuple(r.model_copy(update={"player_id": f, "model_version": "incumbent"})
                            for r in default_contract.forecasts),
        )
        _, _, scored = mod.QualifiedY23Provider(lambda _: material, lambda _: fallback)(rt)
        self.assertEqual(tuple(r for r in scored.forecasts if r.player_id == p), default_contract.forecasts)
        self.assertTrue(publish_owned_y23(store, rt, capture=capture, receipt=receipt,
                                        candidate=scored, owns_state=lambda _: True))
        store.put_artifact = lambda _: self.fail("native replay must not write")
        return store, rt, records, scored, p, f

    def test_native_replay_matches_persisted_mean_and_keeps_fallback_separate(self):
        store, rt, _, saved, player, fallback = self.build()
        replay = mod.rehydrate_owned_y23_native_support(store, rt)
        self.assertEqual(replay.contract, saved)
        self.assertRegex(replay.exact_source_identity, r"^[a-f0-9]{64}$")
        self.assertEqual(replay.exact_source_identity,
                         mod.rehydrate_owned_y23_native_support(store, rt).exact_source_identity)
        self.assertEqual(set(replay.by_player_year), {(player, 2), (player, 3)})
        self.assertEqual([r.player_id for r in replay.retained_incumbent], [fallback, fallback])
        self.assertTrue(all(r.evidence_path.startswith("y23:retained-incumbent:")
                            for r in replay.retained_incumbent))
        for row in saved.rows_for_player(player):
            dist = replay.by_player_year[player, row.year_index]
            self.assertEqual(len(dist.points), 244)
            self.assertEqual(dist.points[0], 0.0)
            self.assertEqual(dist.expected_points, row.central_expectation)
            self.assertAlmostEqual(fsum(x*p for x, p in zip(dist.points, dist.probabilities)),
                                   row.central_expectation, places=9)
        no_residual_store, canonical_rt, *_ = self.build(with_residual=False)
        unshifted = mod.rehydrate_owned_y23_native_support(no_residual_store, canonical_rt)
        self.assertNotEqual(replay.exact_source_identity, unshifted.exact_source_identity)
        for key, native in replay.by_player_year.items():
            raw = unshifted.by_player_year[key]
            self.assertEqual(native.probabilities, raw.probabilities)
            self.assertEqual(native.points[0], 0.0)
            for full, base in zip(native.points[1:], raw.points[1:]):
                self.assertAlmostEqual(full - base, 0.078, places=9)
            self.assertAlmostEqual(native.expected_points - raw.expected_points,
                                   .078*(1-native.probabilities[0]), places=9)

    def test_exact_scope_missing_and_malformed_authority_fail_closed(self):
        store, rt, records, _, _, _ = self.build()
        with patch.dict(os.environ, {FLAG: "0"}):
            self.assertIsNone(mod.rehydrate_owned_y23_native_support(store, rt))
        other = NS(**{**vars(rt), "user_id": "other"})
        self.assertIsNone(mod.rehydrate_owned_y23_native_support(store, other))
        state_id = rt.league_state.state_id
        rt.league_state.state_id = "different-state"
        self.assertIsNone(mod.rehydrate_owned_y23_native_support(store, rt))
        rt.league_state.state_id = state_id
        compact = next(key for key in records if key.artifact_kind == mod._INPUT_KIND)
        saved_input = records.pop(compact)
        self.assertIsNone(mod.rehydrate_owned_y23_native_support(store, rt))
        records[compact] = saved_input
        scored = next(record for key, record in records.items() if key.artifact_kind == ARTIFACT)
        receipt = scored.payload["receipt"]
        digest = receipt["identity_sha256"]
        receipt["identity_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "receipts differ"):
            mod.rehydrate_owned_y23_native_support(store, rt)
        receipt["identity_sha256"] = digest
        row = scored.payload["contract"]["forecasts"][0]
        row["central_expectation"] += 1.0
        with self.assertRaisesRegex(ValueError, "differs from its persisted"):
            mod.rehydrate_owned_y23_native_support(store, rt)

    def test_only_owned_generation_may_prepare_the_common_snapshot(self):
        from fsffl.product.qualified_y23_authority import prepare_admitted_annual_forecast
        store, rt, records, saved, player, fallback = self.build()
        incumbent = FutureForecastContract(
            evaluation_season=saved.evaluation_season, scoring_coordinate=saved.scoring_coordinate,
            forecast_model_version="incumbent", forecast_source="incumbent",
            forecasts=saved.rows_for_player(fallback),
        )
        self.assertIsNone(prepare_admitted_annual_forecast(
            store, rt, incumbent, owns_state=lambda _: False,
        ))
        checks = iter((True, False))
        self.assertIsNone(prepare_admitted_annual_forecast(
            store, rt, incumbent, owns_state=lambda _: next(checks),
        ))
        store.put_artifact = lambda record: records.__setitem__(record.key, record)
        selected = prepare_admitted_annual_forecast(store, rt, incumbent, owns_state=lambda _: True)
        cohort = selected.for_valuation(frozenset({player}))
        self.assertEqual(cohort.contract.forecasts, saved.rows_for_player(player))
        self.assertEqual(cohort.fingerprint, selected.fingerprint)
        self.assertEqual(set(cohort.native_support), {(player, 2), (player, 3)})
        self.assertEqual(selected.source_for(fallback, 2), "unavailable")
        with self.assertRaisesRegex(ValueError, "does not cover"):
            selected.for_valuation(frozenset({fallback}))
        both = selected.for_valuation(frozenset({player, fallback}))
        self.assertEqual(both.contract.forecasts, cohort.contract.forecasts)
        with self.assertRaisesRegex(ValueError, "does not cover"):
            selected.for_valuation(frozenset({"missing"}))

        compact = next(key for key in records if key.artifact_kind == mod._INPUT_KIND)
        records.pop(compact)
        with self.assertRaisesRegex(ValueError, "cannot establish exact valuation support"):
            prepare_admitted_annual_forecast(store, rt, incumbent, owns_state=lambda _: True)
        scored = next(key for key in records if key.artifact_kind == ARTIFACT)
        records.pop(scored)
        with self.assertRaisesRegex(ValueError, "No canonical"):
            prepare_admitted_annual_forecast(store, rt, incumbent, owns_state=lambda _: True)

    def test_two_refreshes_share_one_canonical_forecast_without_relabeling(self):
        from fsffl.product.qualified_y23_authority import prepare_admitted_annual_forecast
        store, rt, records, _, player, fallback = self.build()
        store.put_artifact = lambda record: records.__setitem__(record.key, record)
        original = prepare_admitted_annual_forecast(store, rt, None, owns_state=lambda _: True)
        self.assertEqual(len(records), 3)
        flags_off = patch.dict(os.environ, {FLAG: "0", "FSFFL_SHARED_Y23_CUTOVER": "0"})
        flags_off.start()
        self.addCleanup(flags_off.stop)
        self.assertIsNone(mod.rehydrate_owned_y23_native_support(store, rt))
        other_owner = NS(**{**vars(rt), "user_id": "other"})
        binding = next(record.payload["binding"] for key, record in records.items()
                       if key.artifact_kind == ARTIFACT)
        with self.assertRaisesRegex(ValueError, "outside this league scoring scope"):
            mod.rehydrate_owned_y23_native_support(store, other_owner, source_binding=binding)
        for week in (14, 15):
            at = rt.league_state.as_of + timedelta(days=7)
            state = NS(**{**vars(rt.league_state), "state_id": f"state-{week}", "as_of": at,
                          "completed_through_week": week})
            # The original universe is frozen, independent of the refreshed roster.
            state.players = (NS(player_id="new-player", position=Position.WR),)
            rt = NS(user_id=rt.user_id, league_state=state, forecast_evidence=NS(
                model_version="updated-current", runtime_result=NS(evaluation_as_of=at)))
            store = NS(get_reusable_artifact=records.get,
                       put_artifact=lambda _: self.fail("carrying the same vintage must not write"))
            carried = prepare_admitted_annual_forecast(
                store, rt, None, owns_state=lambda _: True,
                prior_published_fingerprint=original.fingerprint,
            )
            self.assertEqual(carried.fingerprint, original.fingerprint)
            self.assertEqual(carried.contract, original.contract)
            self.assertEqual(carried.native_support, original.native_support)
            self.assertNotEqual(carried.owner_scope, original.owner_scope)
            self.assertEqual(carried.source_for(player, 2), "qualified")
            self.assertEqual(carried.source_for(fallback, 2), "unavailable")
            self.assertEqual(carried.source_for("new-player", 3), "unavailable")
        league = rt.league_state.league
        changed_rules = NS(**{**vars(league.rules), "model_dump": lambda **_: {"scoring": "changed"}})
        rt.league_state.league = NS(**{**vars(league), "rules": changed_rules})
        with self.assertRaisesRegex(ValueError, "outside this league scoring scope"):
            prepare_admitted_annual_forecast(
                store, rt, None, owns_state=lambda _: True,
                prior_published_fingerprint=original.fingerprint,
            )
        rt.league_state.league = NS(**{**vars(league), "league_id": "other-league"})
        with self.assertRaisesRegex(ValueError, "No canonical"):
            prepare_admitted_annual_forecast(
                store, rt, None, owns_state=lambda _: True,
                prior_published_fingerprint=original.fingerprint,
            )
