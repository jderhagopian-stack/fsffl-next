from types import SimpleNamespace as NS

import pytest

from fsffl.persistence.contracts import ArtifactKey, canonical_fingerprint
from fsffl.persistence.session import (
    PUBLISHED_GENERATION_ARTIFACT_KIND, PUBLISHED_GENERATION_MODEL_VERSION,
    PUBLISHED_GENERATION_SCOPE_KIND,
)
from fsffl.product import qualified_y23_coverage_later as mod, p0_live_candidate_runtime
from fsffl.value.career_forward_intrinsic import CareerForwardIntrinsicShadowContract
from fsffl.product.presentation_continuity import MARKET_VALUE_LENSES_ROSTERED_SURFACE, _surface_key


def test_archive_fills_only_missing_owned_later_evidence_and_checks_exact_publication(monkeypatch):
    records = {}
    lease = NS(league=NS(league_id="league"),state_id="state",
               team_states=(NS(roster=(NS(player_id="old"),NS(player_id="new"))),))
    context = NS(user_id="owner",league_state=lease,
                 working_annual_forecast=NS(contract=NS(player_ids=("old","new","unowned"))))
    scope = NS(get_reusable_artifact=records.get)
    generation = "a"*64
    runtime = dict(publication_generation_id=generation,league_id="league",league_state_id="state",
                   selected_team_id="team")
    runtime_hash = canonical_fingerprint(runtime)
    runtime_key = ArtifactKey(PUBLISHED_GENERATION_ARTIFACT_KIND,PUBLISHED_GENERATION_SCOPE_KIND,
                              "owner:league:state",runtime_hash,PUBLISHED_GENERATION_MODEL_VERSION)
    records[runtime_key] = NS(key=runtime_key,payload=runtime,reusable=True)
    dependency = "b"*64
    input_fp = "c"*64
    view = dict(career_intrinsic=dict(league_state_id="state",publication_generation_id=generation,
                                     input_fingerprint=input_fp,dependency_fingerprint=dependency))
    view_hash = canonical_fingerprint(view)
    surface_key = _surface_key(user_id="owner",league_id="league",promotion_id=generation,
                               surface=MARKET_VALUE_LENSES_ROSTERED_SURFACE)
    surface = {"payload":view,"league_state_id":"state","league_id":"league","promotion_id":generation,
               "surface":MARKET_VALUE_LENSES_ROSTERED_SURFACE,"selected_team_id":"team","payload_hash":view_hash}
    records[surface_key] = NS(key=surface_key,payload=surface,reusable=True)
    manifest = {"digest":"d"*64}
    monkeypatch.setattr(p0_live_candidate_runtime,"valid_live_source_manifest",lambda val:val==manifest)
    career_key = ArtifactKey("career","league","league","live","model")
    storage = "e"*64
    old_key = ArtifactKey("career","league","league",storage,"model")
    payload = dict(input_fingerprint=input_fp, _foundation4_dependency_fingerprint=dependency,
                   _career_expansion_complete=True, _career_source_manifest=manifest,
                   _career_complete_input_fingerprint=canonical_fingerprint(
                       "career-complete-live-inputs-v1",dependency,manifest["digest"]),
                   evaluation_season=2026,
                   player_input_assumptions={"old":"Prior input", "new":"Archived low confidence",
                                             "unowned":"Unrelated input"},
                   estimates=[{"player_id":s} for s in ("old","new","unowned")])
    records[old_key] = NS(key=old_key,payload=payload,reusable=True)
    archive = dict(legacy_generation=generation,surface_hash=view_hash,storage=storage,
                   dependency=dependency,input=input_fp,runtime_key=runtime_hash)

    def validate(recovery):
        assert len(recovery["estimates"]) == 1 and recovery["estimates"][0]["player_id"]=="new"
        assert recovery["player_input_assumptions"] == {"new":"Archived low confidence"}
        # Use the real parent validator while stubbing the unrelated nested row economics.
        candidate = CareerForwardIntrinsicShadowContract.model_construct(
            **{**recovery, "estimates": tuple(NS(**r) for r in recovery["estimates"])}
        )
        return candidate.validate_contract()

    monkeypatch.setattr(mod,"CareerForwardIntrinsicShadowContract",NS(model_validate=validate))
    live=NS(evaluation_season=2026,estimates=(NS(player_id="old"),),input_fingerprint="live",
            player_coverage_failures={"new":"missing later", "unowned":"untested"},
            player_input_assumptions={"old":"Current note"},
            model_copy=lambda **kw:NS(**kw["update"]))
    result=mod.attach_archived_later_components(persistence=scope,context=context,
        current_later=live,career_key=career_key,archive=archive)
    assert [x.player_id for x in result.estimates]==["old","new"]
    assert result.estimates[0] is live.estimates[0]
    assert result.player_coverage_failures == {"unowned":"untested"}
    assert result.player_input_assumptions == {
        "old":"Current note",
        "new":"Archived input before the current-year update: Archived low confidence",
    }
    original_validator = validate
    def validate_reference(recovery):
        assert [r["player_id"] for r in recovery["estimates"]] == ["new", "unowned"]
        candidate = CareerForwardIntrinsicShadowContract.model_construct(
            **{**recovery, "estimates": tuple(NS(**r) for r in recovery["estimates"])}
        )
        return candidate.validate_contract()

    monkeypatch.setattr(mod,"CareerForwardIntrinsicShadowContract",NS(model_validate=validate_reference))
    with_reference=mod.attach_archived_later_components(
        persistence=scope,context=context,current_later=live,career_key=career_key,archive=archive,
        reference_player_ids=frozenset({"unowned"}),
    )
    assert [x.player_id for x in with_reference.estimates]==["old","new","unowned"]
    assert with_reference.player_coverage_failures == {}
    monkeypatch.setattr(mod,"CareerForwardIntrinsicShadowContract",NS(model_validate=original_validator))
    with pytest.raises(ValueError,match="not published"):
        mod.attach_archived_later_components(persistence=scope,context=context,
            current_later=live,career_key=career_key,archive={**archive,"runtime_key":"f"*64})
    surface["payload"]["tampered"]=True
    with pytest.raises(ValueError,match="approved published career surface"):
        mod.attach_archived_later_components(persistence=scope,context=context,
            current_later=live,career_key=career_key,archive=archive)
