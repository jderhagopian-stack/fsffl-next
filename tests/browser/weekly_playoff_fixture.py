from fsffl.product.weekly_report import build_weekly_report
from fsffl.state.models import DraftOrderPolicyEvidence, DraftOrderPolicyParameter, DraftPick, PickOwnership
from tests.test_postseason_continuity import saved_state, rounds, run
import json
import sys
from math import sin
from types import SimpleNamespace
from fsffl.team_utility.simulation import WeeklyTeamScoringDistribution
completed = int(sys.argv[1]) if len(sys.argv) > 1 else 14
s=saved_state(completed,rounds())
names={t.team_id:n for t,n in zip(s.teams,("Upper Deckers","Sunday Special","North Stars","Longshot Club","Twin Pines","Fifth Street","Glory Days","The Rainmakers","Red Foxes","Out of Office","Harbor Lights","No Huddle"))}
ids=list(names)
nonplayoff=[team for team in ids if int(team.split(':')[-1]) in (3,4,6,7,10,11)]
picks=tuple(DraftPick(pick_id=f'fixture-{i}-{r}',league_id=s.league.league_id,season=2026,round=r,
           original_team_id=origin,verified_slot=nonplayoff.index(origin)+1 if origin in nonplayoff else None)
           for i,origin in enumerate(ids) for r in (1,2,3))
owners=tuple(PickOwnership(pick_id=p.pick_id,owner_team_id=ids[((i//3)+((i%3)+1 if i//3 in (1,7) else 0))%12]) for i,p in enumerate(picks))
s=s.model_copy(update={'league':s.league.model_copy(update={'name':'Playoff Weekly | Sample league',
    'rules':s.league.rules.model_copy(update={'rookie_draft_rounds':3})}),'draft_picks':picks,'pick_ownership':owners})
terms = dict(non_playoff_order="max_pf", playoff_order="elimination", tiebreak="record_h2h_points_for",
             origin_slot_carries_across_rounds=True)
policy = DraftOrderPolicyEvidence(
    league_id=s.league.league_id, draft_season=2026, effective_at=s.as_of, available_at=s.as_of,
    policy_id="fixture", version="1", mechanism="account_custom_draft_order_v1",
    description="Elimination by round", provenance=s.provenance[0],
    parameters=tuple(DraftOrderPolicyParameter(name=k,value=v) for k,v in terms.items()),
)
s=s.model_copy(update={"draft_order_policies":(policy,)})
s=s.model_copy(update={"matchups":tuple(g.model_copy(update={
    "team_a_points":round(119+18*sin(g.week*1.26+i)+i%9,2),
    "team_b_points":round(122+16*sin(g.week*3.15-i)+i%7,2),
}) for i,g in enumerate(s.matchups))})
scoring=tuple(WeeklyTeamScoringDistribution(week=min(17, completed + 1),team_id=t,mean_points=112+2*i,
    stddev_points=17+i%5,model_version="demo") for i,t in enumerate(ids))
sim=SimpleNamespace(league_view=SimpleNamespace(context=SimpleNamespace(league_state_id=s.state_id)),
    scenario_preparation=SimpleNamespace(source_state_id=s.state_id,forward_weekly_scoring=scoring,lineups=()),
    simulation_result=SimpleNamespace(outcomes=()))
evidence = None
if completed == 16:
    from tests.browser.weekly_final_fixture import championship_fixture
    s, evidence, sim.scenario_preparation = championship_fixture(s)
    from fsffl.team_utility.simulation import build_regular_season_simulation_input, simulate_regular_season
    sim.league_view.context = SimpleNamespace(league_state_id=s.state_id, as_of=s.as_of,
        forecast_evaluation_as_of=s.as_of, generated_at=s.as_of)
    # Synthetic publication only. Use the same weekly panel for both evidence streams.
    sim.simulation_result = simulate_regular_season(build_regular_season_simulation_input(
        s, playoff_weekly_scoring=sim.scenario_preparation.forward_weekly_scoring, simulation_count=128))
    names[ids[7]], names[ids[11]] = "Harbor Hawks", "West End Wolves"
elif completed == 15:
    sim.simulation_result = run(s)
    # Saved championship odds survive even when lineup scenarios are withheld.
    sim.scenario_preparation = None
issue = build_weekly_report(s,sim,franchise_names=names, forecast_evidence=evidence)
issue["controlled_fixture"] = True
from fsffl.product.weekly_edition_evidence import add_weekly_rank_movement
from tests.test_weekly_edition_evidence import MemoryArchive
if completed != 14:
    print(json.dumps(issue))
    sys.exit(0)
archive = MemoryArchive()
prior_rows = [dict(row) for row in issue["teams"]]
prior_rows[0]["rank"], prior_rows[1]["rank"] = 2, 1
prior_rows[0]["preview_mean"], prior_rows[1]["preview_mean"] = 125, 133
gap = prior_rows[0]["power_rating"] - prior_rows[1]["power_rating"]
prior_rows[0]["power_components"] = dict(prior_rows[0]["power_components"],
    projection=prior_rows[0]["power_components"]["projection"] - gap)
prior_rows[1]["power_components"] = dict(prior_rows[1]["power_components"],
    projection=prior_rows[1]["power_components"]["projection"] + gap)
add_weekly_rank_movement(dict(issue, preview_week=14, teams=prior_rows), s, archive, "fixture")
add_weekly_rank_movement(issue, s, archive, "fixture")
print(json.dumps(issue))
