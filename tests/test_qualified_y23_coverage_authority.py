from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace as NS
from unittest.mock import patch
import os

from fsffl.forecast.nflverse_weekly_workload import Workload
from fsffl.persistence.contracts import canonical_fingerprint, utc_now
from fsffl.product.qualified_y23_authority import prepare_admitted_annual_forecast
from fsffl.product.qualified_y23_continuity import FLAG
from fsffl.product.qualified_y23_coverage_seed import (
    DELTA_ENV, DELTA_SHA_ENV, build_coverage_capsule,
)
from fsffl.product.qualified_y23_provider import AnnualAnchor, QualifiedIdentity, load_prequalified_y23_input
from fsffl.state.models import Position
from tests.test_qualified_y23_native_support import TestQualifiedNativeY23Support as NativeFixture


def test_published_expansion_beats_the_still_present_exact_old_source_and_restores(monkeypatch):
    fixture = NativeFixture()
    fixture.setUp()
    try:
        store, runtime, records, _, known, _ = fixture.build()
        store.put_artifact = lambda record: records.__setitem__(record.key, record)
        parent = prepare_admitted_annual_forecast(store, runtime, None, owns_state=lambda _:True)
        intake = load_prequalified_y23_input(store, runtime)
        new = QualifiedIdentity("00-0000003", "sleeper:player:999", "RB")
        runtime.league_state.players = (*runtime.league_state.players,
            NS(player_id=new.player_id,position=Position.RB))
        # New RB is unrostered. Scoring and storage cannot require assignment.
        assert all(new.player_id not in [row.player_id for row in team.roster]
                   for team in runtime.league_state.team_states)
        additions = tuple(AnnualAnchor(new.gsis_id,new.position,h,2025,True,22.4,81.0)
                          for h in (2,3))
        widened = replace(intake.workload, asset_sha256="c"*64, final_games_receipt_sha256="d"*64,
            players=(*intake.workload.players, Workload(new.gsis_id,new.position,11000,126,9)))
        now=utc_now()
        scope = dict(owner_fingerprint=canonical_fingerprint(runtime.user_id),
            league_id=runtime.league_state.league.league_id,state_id=runtime.league_state.state_id,
            season=2026,completed_week=13,scoring_sha256=intake.receipt.scoring_sha256,
            prior_forecast_fingerprint=parent.fingerprint,expires_at=(now+timedelta(hours=1)).isoformat())
        b64,sh = build_coverage_capsule(intake,widened,(new,),additions,
            verified_observed_at=now,authorized_scope=scope,source_decision_sha256="f"*64)
        with patch.dict(os.environ,{DELTA_ENV:b64,DELTA_SHA_ENV:sh}):
            assert prepare_admitted_annual_forecast(store,runtime,None,owns_state=lambda _:False,
                prior_published_fingerprint=parent.fingerprint) is None
            expanded = prepare_admitted_annual_forecast(store,runtime,None,owns_state=lambda _:True,
                prior_published_fingerprint=parent.fingerprint)
        assert expanded.fingerprint != parent.fingerprint
        assert len(expanded.contract.forecasts)==4
        assert expanded.contract.rows_for_player(known)==parent.contract.rows_for_player(known)
        assert expanded.source_for(new.player_id,2)=="qualified"
        assert expanded.source_for("unsupported",2)=="unavailable"
        parent_records = len(records)
        store.put_artifact=lambda _:fixture.fail("Published coverage replay is read-only")
        with patch.dict(os.environ,{FLAG:"0",DELTA_ENV:"",DELTA_SHA_ENV:""}):
            same_state = prepare_admitted_annual_forecast(store,runtime,None,owns_state=lambda _:True,
                prior_published_fingerprint=expanded.fingerprint)
            assert same_state.contract==expanded.contract
            assert same_state.fingerprint==expanded.fingerprint
            later = NS(**{**vars(runtime.league_state),"state_id":"later","as_of":now+timedelta(days=6),
                          "completed_through_week":14,"players":(),"team_states":()})
            new_state = NS(**{**vars(runtime),"league_state":later})
            restored=prepare_admitted_annual_forecast(store,new_state,None,owns_state=lambda _:True,
                prior_published_fingerprint=expanded.fingerprint)
            assert restored.contract==expanded.contract
            assert restored.fingerprint==expanded.fingerprint
            assert restored.owner_scope!=expanded.owner_scope
        assert len(records)==parent_records
    finally:
        fixture.doCleanups()
