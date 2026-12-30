from types import SimpleNamespace
from pathlib import Path
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from fsffl.product.runtime import PrivateBetaRuntimeStore
from fsffl.product.webapp import create_app
from fsffl.product.weekly_report import build_weekly_report
from fsffl.state.models import LeagueMatchup, PlayerWeekAvailability
from fsffl.team_utility.simulation import (
    TeamCompetitiveOutcome, WeeklyTeamScoringDistribution, regular_season_matchup_chances,
)
from tests.test_state_foundation import make_state


def _three_completed_weeks():
    state = make_state()
    matchups = tuple(
        LeagueMatchup(week=week, team_a_id="team:a", team_b_id="team:b",
                      team_a_points=points, team_b_points=opponent, provenance=state.provenance[0])
        for week, points, opponent in ((1, 100, 100), (2, 90, 70), (3, 60, 90), (4, None, None))
    )
    return state.model_copy(update={"completed_through_week": 3, "matchups": matchups})


def test_weekly_endpoint_keeps_ties_and_never_promotes_the_next_game():
    state = _three_completed_weeks()
    store = PrivateBetaRuntimeStore()
    store.set_league_state("weekly-test-user", state)
    client = TestClient(create_app(runtime_store=store))
    from fsffl.product.webapp import require_beta_user
    client.app.dependency_overrides[require_beta_user] = lambda: "weekly-test-user"
    response = client.get("/api/reports/weekly")
    assert response.status_code == 200
    edition = response.json()
    assert edition["week"] == 4 and edition["recap_week"] == 3
    assert edition["teams"][0]["record"] == [1, 1, 1]
    assert edition["teams"][0]["all_play"] == .5
    assert edition["teams"][0]["recent_credit"] == 1.5
    assert edition["teams"][0]["schedule_effect"] == 0
    assert edition["teams"][0]["rank"] is None
    assert edition["teams"][0]["title_odds"] is None
    assert edition["teams"][0]["bye_odds"] is None
    assert edition["has_playoff_byes"] is False
    assert edition["recap"][0]["a_points"] == 60
    assert edition["matchups"][0]["a_scoring"] is None


def test_weekly_uses_only_exact_publication_and_waits_for_complete_scores():
    state = _three_completed_weeks()
    outcome = lambda team, wins: TeamCompetitiveOutcome(
        team_id=team, expected_wins=wins, wins_stddev=1, playoff_probability=.5,
        first_place_probability=.5, simulation_count=100, simulation_model_version="fixture",
        bye_probability=.2, championship_probability=0.0 if team == "team:a" else .4,
        bye_unavailability_reason=None if team == "team:a" else "example unavailability",
        championship_unavailability_reason=None if team == "team:a" else "example unavailability",
    )
    scoring = WeeklyTeamScoringDistribution(week=4, team_id="team:a", mean_points=100,
                                            stddev_points=10, model_version="fixture")
    preparation = SimpleNamespace(source_state_id=state.state_id, forward_weekly_scoring=(scoring,), lineups=())
    context = SimpleNamespace(league_state_id=state.state_id)
    simulation = SimpleNamespace(
        league_view=SimpleNamespace(context=context), scenario_preparation=preparation,
        simulation_result=SimpleNamespace(outcomes=(outcome("team:a", 5), outcome("team:b", 4))),
    )
    edition = build_weekly_report(state, simulation)
    assert all(team["rank"] is None and team["power_rating"] is None for team in edition["teams"])
    assert edition["teams"][0]["playoff_odds"] == .5
    assert edition["teams"][0]["bye_odds"] == .2
    assert edition["teams"][0]["title_odds"] == 0.0
    assert edition["teams"][1]["bye_odds"] is None
    assert edition["teams"][1]["title_odds"] is None
    assert edition["has_playoff_byes"] is False
    scores = edition["matchups"][0]["a_scoring"]
    assert scores["low"] < scores["mean"] == 100 < scores["high"]
    assert edition["matchups"][0]["b_scoring"] is None
    assert edition["matchups"][0]["a_win_estimate"] is None

    opponent = scoring.model_copy(update={"team_id": "team:b", "mean_points": 110,
                                         "model_version": "fixture:explicit_unfilled_zero"})
    preparation.forward_weekly_scoring = (scoring, opponent)
    ranked = build_weekly_report(state, simulation)
    assert ranked["ranking_scoring_basis"] == ["fixture"]
    matchup = ranked["matchups"][0]
    assert 0.23 < matchup["a_win_estimate"] < 0.25
    b, a = ranked["teams"]
    assert (b["id"], b["rank"], b["expected_wins"]) == ("team:b", 1, 4)
    assert (a["id"], a["rank"], a["expected_wins"]) == ("team:a", 2, 5)
    assert a["power_rating"] == pytest.approx(27.5 + 45 * (matchup["a_win_estimate"] + .5 * matchup["tie_estimate"]))
    assert b["power_rating"] + a["power_rating"] == pytest.approx(100)

    preparation.forward_weekly_scoring = (scoring, opponent, scoring)
    assert all(team["rank"] is None for team in build_weekly_report(state, simulation)["teams"])
    preparation.forward_weekly_scoring = (scoring, opponent.model_copy(update={"stddev_points": 0}))
    assert build_weekly_report(state, simulation)["matchups"][0]["a_win_estimate"] is None

    changed = state.model_copy(update={"matchups": (*state.matchups[:2], state.matchups[3])})
    stale = build_weekly_report(changed, simulation)
    assert stale["teams"][0]["rank"] is None and stale["teams"][0]["playoff_odds"] is None
    assert stale["teams"][0]["bye_odds"] is None and stale["teams"][0]["title_odds"] is None
    assert stale["matchups"][0]["a_scoring"] is None
    assert stale["matchups"][0]["a_win_estimate"] is None
    assert stale["missing_weeks"] == [3] and not stale["recap"]
    assert stale["teams"][0]["recent_credit"] is None
    # Same-state projections still cannot rank a partially recorded season.
    context.league_state_id = preparation.source_state_id = changed.state_id
    preparation.forward_weekly_scoring = (scoring, opponent)
    incomplete = build_weekly_report(changed, simulation)
    assert incomplete["matchups"][0]["a_win_estimate"] is not None
    assert all(team["power_rating"] is None for team in incomplete["teams"])


def test_weekly_omits_bye_column_for_settings_derived_bracket_without_byes():
    state = _three_completed_weeks()
    rules = state.league.rules.model_copy(update={"playoff_team_count": 2, "playoff_start_week": 5})
    state = state.model_copy(update={"league": state.league.model_copy(update={"rules": rules})})
    outcome_rows = tuple(
        TeamCompetitiveOutcome(
            team_id=team.team_id, expected_wins=2, wins_stddev=1, playoff_probability=1,
            first_place_probability=.5, bye_probability=0, championship_probability=.5,
            simulation_count=100, simulation_model_version="fixture",
        )
        for team in state.teams
    )
    simulation = SimpleNamespace(
        league_view=SimpleNamespace(context=SimpleNamespace(league_state_id=state.state_id)),
        scenario_preparation=None,
        simulation_result=SimpleNamespace(outcomes=outcome_rows),
    )
    edition = build_weekly_report(state, simulation)
    assert all(team["bye_odds"] == 0 for team in edition["teams"])
    assert edition["has_playoff_byes"] is False


def test_saved_lineup_names_exclude_players_known_out_for_the_preview_week():
    state = _three_completed_weeks()
    unavailable = PlayerWeekAvailability(player_id="player:1", week=4, status="unavailable",
                                         provenance=state.provenance[0])
    state = state.model_copy(update={"player_week_availability": (unavailable,)})
    assignments = tuple(SimpleNamespace(player_id=player.player_id, position=player.position, expected_points=20)
                        for player in state.players)
    exact_context = SimpleNamespace(league_state_id=state.state_id)
    preparation = SimpleNamespace(source_state_id=state.state_id, forward_weekly_scoring=(),
                                  lineups=(SimpleNamespace(team_id="team:a", assignments=assignments),))
    simulation = SimpleNamespace(league_view=SimpleNamespace(context=exact_context),
                                 scenario_preparation=preparation, simulation_result=SimpleNamespace(outcomes=()))
    team = build_weekly_report(state, simulation)["teams"][0]
    assert team["listed_players"] == [{"name": "Player Two", "position": "RB"}]
    exact_context.league_state_id = "older state"
    assert build_weekly_report(state, simulation)["teams"][0]["listed_players"] == []


def test_matchup_chances_apply_the_simulation_floor_and_separate_ties():
    a = WeeklyTeamScoringDistribution(week=4, team_id="team:a", mean_points=0,
                                      stddev_points=10, model_version="fixture")
    b = a.model_copy(update={"team_id": "team:b"})
    result = regular_season_matchup_chances(a, b)
    assert result.tie == .25
    assert abs(result.home_win - .375) < 1e-7
    assert abs(result.away_win - .375) < 1e-7

    b = b.model_copy(update={"mean_points": 2, "stddev_points": 4})
    forward = regular_season_matchup_chances(a, b)
    reversed_order = regular_season_matchup_chances(b, a)
    assert abs(forward.home_win - reversed_order.away_win) < 1e-7
    assert regular_season_matchup_chances(a, b.model_copy(update={"week": 5})) is None


def test_weekly_editorial_copy_uses_distinct_games_and_available_evidence():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node unavailable")
    source = Path("src/fsffl/product/static/weekly_report.js").resolve()
    script = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const context = vm.createContext({window:{},document:{createElement:()=>({}),head:{append(){}}},
  reportNum:(n,d=1)=>Number.isFinite(n)?n.toFixed(d):'—',
  reportPct:(n,d=1)=>Number.isFinite(n)?(n*100).toFixed(d)+'%':'—'});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), context);
const result = vm.runInContext(`
  const team = (id,playoff_odds) => ({id,name:id,playoff_odds,record:[1,1,0],history:[]});
  const teams = [team('A',null),team('B',.57),team('C',null),team('D',null),team('E',.01),team('F',null)];
  const matchup = (a,b,a_points,b_points) => ({a,b,a_points,b_points});
  const issue = {teams,missing_weeks:[],recap_week:2,matchups:[{a:'B',b:'E'}],
    recap:[matchup('A','B',140,130),matchup('C','D',60,50),matchup('E','F',110,70)]};
  const map = new Map(teams.map(t=>[t.id,t]));
  const select = issue => weeklyRecapTakes(issue,map,false,null).filter(take=>take.superlative).map(take=>take.title).sort();
  map.get('B').listed_players = [{name:'Lead QB',position:'QB'},{name:'Second QB',position:'QB'},{name:'Lead RB',position:'RB'}];
  map.get('E').listed_players = [{name:'Lead WR',position:'WR'},{name:'Lead TE',position:'TE'}];
  const preview = {a:'B',b:'E',a_scoring:{mean:120},b_scoring:{mean:116},a_win_estimate:.55,b_win_estimate:.45};
  const take = weeklyLineupWatch(map.get('B'),map.get('E'));
  map.get('E').listed_players = [];
  const withoutPlayers = weeklyLineupWatch(map.get('B'),map.get('E'));
  const bubble = weeklyGameAngle(preview,map,{...issue,regular_season_left:1},
    ()=>'The odds favor {team}. {other} still get a vote.');
  map.get('E').playoff_odds = .9999;
  const nearLock = weeklyGameAngle(preview,map,{...issue,regular_season_left:1},()=> 'Do not use this line');
  const otherFavored = weeklyGameAngle({...preview,a_win_estimate:.41,b_win_estimate:.59},map,{...issue,regular_season_left:1});
  const slateTeams = Array.from({length:12},(_,i)=>({
    id:String(i),name:i===8?'HUNGRY DAWGS':String(i),record:[3,3,0],
    history:Array.from({length:6},(_,w)=>({
      week:w+1,result:w===5?(i%2?'L':'W'):(i===8?'L':w%2?'W':'L'),points:i%2?125:100
    }))
  }));
  const slate = {...issue,teams:slateTeams,recap_week:6,regular_season_left:8,matchups:[],
    recap:Array.from({length:6},(_,i)=>matchup(String(i*2),String(i*2+1),[151,121,118,110,88.22,105][i],[95,98,96,93,70.02,100][i]))};
  const slateMap = new Map(slateTeams.map(t=>[t.id,t]));
  const recaps = input=>weeklyRecapTakes(input,slateMap,false,null).map(row=>row.recap??row);
  const sixGames = recaps(slate);
  const incomplete = recaps({...slate,missing_weeks:[3]});
  const withTie = recaps({...slate,missing_weeks:[3],
    recap:[[150,70],[144,99],[141,102],[134,108],[118,104],[130,130]]
      .map(([a,b],i)=>matchup(String(i*2),String(i*2+1),a,b))});
  const fourthWinnerCount = withTie.find(row=>row.game.a==='8');
  const withReceipts=recaps({...slate,recap:slate.recap.map(game=>game.a==='2' || game.a==='4'
    ? {...game,story_pitches:[{winner:game.a,loser:game.b,player:'The Starter',points:31.25,
        cue:game.a==='2'?'trade-reunion':'waiver-rescue'}]} : game)});
  const rootingInterest=weeklyLateRace({cue:'rooting-interest',team:'B',opponent:'C',
    rival:'D',help_winner:'E',moves_ahead:false},map,String);
  const clinch=weeklyLateRace({cue:'clinch',team:'B',game:['B','C'],help_winner:'E',help_loser:'F',proof:{floor:[9,5,0],spots:6,rivals:5}},map,String);
  const level = weeklyGameAngle({a:'C',b:'D',a_win_estimate:.5,b_win_estimate:.5},map,issue);
  const prose = weeklyLongestShot({team:'E',ahead_count:3,conditional_rules:true,games:[
    {winner:'A',loser:'E',winner_points:155,loser_points:100},
    {winner:'C',loser:'D',winner_points:334,loser_points:95},
    {winner:'B',loser:'F',winner_points:120,loser_points:95},
  ]},map,n=>reportPct(n,1),String);
  map.get('E').playoff_odds = .01;
  JSON.stringify({prose, full:select(issue), withoutSchedule:select({...issue,matchups:[]}),
    ties:select({...issue,recap:[matchup('A','B',100,100),matchup('C','D',100,100)]}),
    take, withoutPlayers,level,bubble,nearLock,otherFavored,sixGames,incomplete,fourthWinnerCount,withReceipts,rootingInterest,clinch});
`, context);
const actual = JSON.parse(result);
assert.deepEqual(actual.full, ['A win is a win', 'Spoiler special', 'Worst draw']);
assert(!actual.withoutSchedule.includes('Spoiler special'));
assert.deepEqual(actual.ties, ['No daylight']);
assert.equal(actual.take, 'Lineup watch · Lead QB and Lead RB vs. Lead WR and Lead TE');
assert.equal(actual.withoutPlayers, '');
assert.equal(actual.bubble.detail,'The odds favor B. E still get a vote.');
assert.equal(actual.level.title, 'Call it a coin flip');
assert.match(actual.nearLock.detail,/B have the edge on Sunday and more to lose/);
assert.match(actual.otherFavored.detail,/E are favored on Sunday/);
assert.equal(actual.sixGames.length,6);
assert.equal(new Set(actual.sixGames.map(row=>row.title)).size,6);
const cues = actual.sixGames.map(row=>row.cue).filter(Boolean);
assert.equal(new Set(cues).size,cues.length);
assert.equal(cues.filter(x=>x==='loser-below').length,1);
assert.match(actual.sixGames.find(x=>x.cue==='first-win').take,/took 6 weeks.*HUNGRY DAWGS/);
assert(!actual.incomplete.some(x=>x.cue==='first-win'));
assert.match(actual.fourthWinnerCount.take,/lower than 4 other game winners/);
assert.match(actual.withReceipts.find(row=>row.cue==='trade-reunion').take,/The Starter.*31.25/);
assert.match(actual.withReceipts.find(row=>row.cue==='waiver-rescue').take,/claimed The Starter/);
assert.match(actual.rootingInterest,/pull even with D on record/);
assert.match(actual.clinch,/Beat C and get E over F/);
assert.match(actual.clinch,/9–5/);
assert.match(actual.clinch,/Rivals who could match or beat it/);
assert.match(actual.prose, /Give A a 155–100 win/);
assert.match(actual.prose, /100.0% \(rounded\)/);
assert.match(actual.prose, /<strong>334<\/strong>/);
assert.match(actual.prose, /This path assumes overall record/);
"""
    result = subprocess.run([node, "-e", script, str(source)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_shared_run_and_lineup_stories_require_observed_changes():
    from fsffl.product.report_storylines import lineup_changes, trailing_wins

    names = {"a":"Starter A", "b":"Starter B", "c":"Starter C", "d":"Starter D"}
    assert not lineup_changes({"a":20,"b":9}, {"b":0,"a":2}, names)
    assert not lineup_changes({"a":20,"b":9}, {"c":0}, names)
    changes = lineup_changes({"a":20,"b":9}, {"d":10,"c":0}, names)
    assert {c["player"] for c in changes} == {"Starter C","Starter D"}
    assert all(c["changes"] == 2 and c["departed"] == "Starter A and Starter B" for c in changes)
    assert changes[0]["points"] == "0.00"
    wins = [{"week":w, "points":100,"opposingPoints":99} for w in (2,4,5,6)]
    assert len(trailing_wins(wins)) == 3
    wins[-1]["opposingPoints"] = 100
    assert not trailing_wins(wins)


def test_weekly_box_conflict_withholds_lineup_and_preserves_score_story(monkeypatch):
    from fsffl.product import weekly_report

    state = _three_completed_weeks()
    teams = sorted(t.team_id for t in state.teams)
    rosters = dict(enumerate(teams,1))
    slates = weekly_report._complete_slates(state, set(teams), 3)
    def conflicting(*_):
        raise ValueError("scores differ")
    monkeypatch.setattr(weekly_report, "_weekly_box", conflicting)
    assert weekly_report.weekly_lineup_pair(state,"123",rosters,slates,3) == {}
    issue = build_weekly_report(state, None)
    assert issue["features"]["change"]
    assert "90.00" in issue["features"]["change"]["body"]


def test_verified_weekly_changes_join_the_same_franchise_and_completed_weeks(monkeypatch):
    from fsffl.product import weekly_report

    state = _three_completed_weeks()
    rosters = {1:"team:a", 2:"team:b"}
    slates = weekly_report._complete_slates(state, set(rosters.values()), 3)
    second = {1:{"old":90},2:{"retained":70}}
    third = {1:{"new":60},2:{"retained":90}}
    def saved_box(state_id, league_id, week, roster_pairs, scores):
        assert state_id == state.state_id and league_id=="123"
        return {2:second, 3:third}[week]
    monkeypatch.setattr(weekly_report, "_weekly_box", saved_box)
    pair = weekly_report.weekly_lineup_pair(state,"123",rosters,slates,3)
    assert pair["team:a"] == (second[1],third[1])
    third[1]["new"] = 45
    pair = weekly_report.weekly_lineup_pair(state,"123",rosters,slates,3)
    assert set(pair) == {"team:b"}


def test_weekly_race_sections_name_help_weeks_without_counting_odds_as_clinches():
    if not shutil.which("node"):
        pytest.skip("Node unavailable")
    source = Path("src/fsffl/product/static/weekly_report.js").resolve()
    script = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const context = vm.createContext({window:{},document:{createElement:()=>({}),head:{append(){}}},
  reportEsc:String,reportNum:n=>n??'—',reportPct:n=>n==null?'—':(n*100).toFixed(0)+'%',
  reportLinePicker:()=>()=>''});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), context);
const {early,final,cover,late,post}=vm.runInContext(`
  const teams=[1,1,1,.99,.92,.54,.28,.18,0,0,0,0].map((playoff_odds,i)=>({
    id:String(i),name:'Team '+i,record:[8,5,0],history:[],playoff_odds
  }));
  const map=new Map(teams.map(t=>[t.id,t]));
  const field={week:13,spots:6,clinched:['0','1','2'],eliminated:['10','11'],paths:[
    {team:'3',status:'clinch_this_week',opponent:'5',help:[{week:13,winner:'6',loser:'7'}]},
    {team:'4',status:'win_out',help:[{week:13,winner:'5',loser:'3'},{week:14,winner:'8',loser:'9'}]},
    {team:'9',status:'in_play',opponent:'8',best_record:[9,5,0]},
  ]};
  const issue={season:2026,week:14,as_of:'2026-12-08T17:00:00Z',league:'Test league',
    preview_week:14,regular_season_left:1,playoff_spots:6,missing_weeks:[],recap:[],
    matchups:[],teams,playoff_race_field:{...field,week:14}};
  ({
    early:weeklyRaceField(field,map,String,2),final:weeklyRaceField(field,map,String,1),
    cover:weeklyReportMarkup(issue),post:weeklyReportMarkup({...issue,regular_season_left:0}),
    late:weeklyLateRace({cue:'clinch',team:'3',game:['3','5'],help_winner:'6',help_loser:'7'},map,String,13)
  });
`,context);
for (const header of ['Already In','Already Out','Can Clinch This Week','Path on Record','Still in the Mix']) {
  assert(early.includes('<section class="weekly-race-status"><h4>'+header+'</h4>'), header);
}
assert.match(early,/Beat Team 5 in Week 13 and get Team 6 over Team 7 in Week 13/);
assert.match(early,/Team 5 over Team 3 in Week 13 plus Team 8 over Team 9 in Week 14/);
assert.match(late,/Beat Team 5 in Week 13 and get Team 6 over Team 7 in Week 13/);
assert.doesNotMatch(final,/ in Week /);
assert.match(cover,/<h3>The last tickets<\/h3>/);
assert.match(cover,/Where the odds are closest/);
assert.doesNotMatch(cover,/One spot. Three teams.|All eyes are on the last ticket/);
assert.match(post,/<h3>The regular season, in the books<\/h3>/);
"""
    subprocess.run(["node", "-e", script, str(source)], check=True)


def test_weekly_print_stages_one_content_height_block_per_section():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node unavailable")
    source = Path("src/fsffl/product/static/weekly_report.js").read_text(encoding="utf-8")
    script = r"""
const vm = require('node:vm'), assert = require('node:assert/strict');
const source = require('node:fs').readFileSync(0, 'utf8');
class Element {
  constructor() { this.children = []; this.dataset = {}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
}
const context = vm.createContext({window:{},document:{createElement:()=>new Element(),head:{append(){}}}});
vm.runInContext(source, context);
const {style} = vm.runInContext('({stage:stageWeeklyPrint, style:weeklyDisplayStyle})', context);
const stage = vm.runInContext('stageWeeklyPrint', context);
const cover = new Element(), sections = Array.from({length:11}, (_,i)=>{
  const section = new Element();
  section.dataset.weeklySection = 'Section '+(i+1);
  return section;
});
const article = new Element(), clone = new Element();
clone.dataset = {weeklyDate:'Dec 8', weeklyIssue:'2026 · Week 14'};
clone.querySelector = selector => selector === '.weekly-cover' ? cover : {remove(){}};
const controls = Array.from({length:3}, () => ({removed:false,remove(){this.removed = true;}}));
clone.querySelectorAll = selector => selector === ':scope > section' ? sections : controls;
article.cloneNode = () => clone;
const staged = stage(article);
assert.ok(controls.every(control => control.removed));
assert.equal(staged.children[0].children.length, 11);
for (const [i, page] of staged.children[0].children.entries()) {
  assert.equal(page.children[1], sections[i]);
  assert.equal(page.children[2].className, 'weekly-running-foot');
  assert.equal(page.children[2].children[1].textContent, 'Section '+(i+1)+' / '+String(i+1).padStart(2,'0'));
}
assert.doesNotMatch(style, /min-height:719pt|\.weekly-running-foot\{margin-top:auto/);
assert.match(style, /weekly-print-sheet \.weekly-page\{display:flow-root/);
assert.match(style, /weekly-page:not\(:last-child\)\{page-break-after:always;break-after:page/);
"""
    subprocess.run([node, "-e", script], input=source, text=True, check=True)


@pytest.mark.parametrize(("completed", "preview", "recap", "games", "byes"), [
    (14, 15, 14, 2, 2), (15, 16, 15, 2, 0), (16, 17, 16, 1, 0), (17, None, 17, 0, 0),
])
def test_playoff_weekly_separates_the_bracket_from_regular_season_history(completed, preview, recap, games, byes):
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(completed, rounds())
    issue = build_weekly_report(state, None)
    assert issue["playoff"] is not None
    assert issue["preview_week"] == preview and issue["recap_week"] == recap
    assert len(issue["matchups"]) == games and len(issue["playoff"]["byes"]) == byes
    assert len(issue["recap"]) == (6 if completed == 14 else 1 if completed == 17 else 2)
    assert all(team["history"][-1]["week"] == 14 for team in issue["teams"])
    assert issue["ranking_phase"] == ("final" if completed == 14 else "playoffs")
    assert [team["rank"] for team in issue["teams"]] == (
        list(range(1, 13)) if completed == 14 else [None] * 12
    )
    assert issue["ranking_mode"] == ("results" if completed == 14 else None)
    assert not issue["ranking_scoring_basis"]
    assert all(game["a_win_estimate"] is None for game in issue["matchups"])


def test_playoff_weekly_uses_the_exact_full_panel_but_not_stale_or_missing_rows():
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(14, rounds())
    scores = tuple(WeeklyTeamScoringDistribution(week=15, team_id=t.team_id, mean_points=100+i,
        stddev_points=10, model_version="known") for i,t in enumerate(state.teams))
    prep = SimpleNamespace(source_state_id=state.state_id, forward_weekly_scoring=scores, lineups=())
    sim = SimpleNamespace(league_view=SimpleNamespace(context=SimpleNamespace(league_state_id=state.state_id)),
                          scenario_preparation=prep, simulation_result=SimpleNamespace(outcomes=()))
    issue = build_weekly_report(state, sim)
    assert issue["ranking_mode"] == "power" and issue["ranking_scoring_basis"] == ["known"]
    assert all(game["a_win_estimate"] is not None for game in issue["matchups"])
    prep.forward_weekly_scoring = scores[:-1]
    assert build_weekly_report(state, sim)["ranking_mode"] == "results"
    prep.forward_weekly_scoring = scores
    prep.source_state_id = "unrelated"
    assert build_weekly_report(state, sim)["ranking_mode"] == "results"
    no_path = state.model_copy(update={"winners_bracket": ()})
    assert build_weekly_report(no_path, sim)["playoff"] is None


def test_semifinal_projections_preview_games_but_never_restart_the_ranking():
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(15, rounds())
    panel = tuple(WeeklyTeamScoringDistribution(week=16, team_id=t.team_id,
        mean_points=100 + i * 5, stddev_points=12, model_version="known")
        for i, t in enumerate(state.teams))
    prep = SimpleNamespace(source_state_id=state.state_id, forward_weekly_scoring=panel, lineups=())
    sim = SimpleNamespace(league_view=SimpleNamespace(context=SimpleNamespace(league_state_id=state.state_id)),
                          scenario_preparation=prep, simulation_result=SimpleNamespace(outcomes=()))
    issue = build_weekly_report(state, sim)
    assert issue["ranking_phase"] == "playoffs"
    assert issue["preview_week"] == 16 and issue["recap_week"] == 15
    assert not issue["ranking_scoring_basis"]
    assert all(team["rank"] is None and "power_components" not in team for team in issue["teams"])
    assert all(game["a_win_estimate"] is not None for game in issue["matchups"])


def test_missing_bracket_does_not_bring_back_rankings_or_repeat_regular_season_recap():
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(15, rounds()).model_copy(update={"winners_bracket": ()})
    issue = build_weekly_report(state, None)
    assert issue["ranking_phase"] == "playoffs" and issue["playoff"] is None
    assert issue["recap_week"] is None and not issue["recap"]
    assert all(team["rank"] is None for team in issue["teams"])


def test_weekly_draft_board_trusts_verified_slot_but_keeps_three_independent_holders():
    from fsffl.state.models import DraftPick, PickOwnership
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(14, rounds())
    names = {team.team_id: f"Club {i}" for i, team in enumerate(state.teams, 1)}
    origin, other, *holders = names
    picks = tuple(DraftPick(pick_id=f"{o}-{r}", league_id=state.league.league_id, season=2026, round=r,
                            original_team_id=o, verified_slot=8 if o == origin else None)
                  for o in (origin, other) for r in (1, 2, 3))
    ownership = tuple(PickOwnership(pick_id=p.pick_id, owner_team_id=holders[i] if i<3 else other)
                      for i,p in enumerate(picks))
    state = state.model_copy(update={"league": state.league.model_copy(update={
        "rules": state.league.rules.model_copy(update={"rookie_draft_rounds": 3})}),
        "draft_picks": picks, "pick_ownership": ownership})
    def first(s):
        issue = build_weekly_report(s, None, franchise_names=names)
        return next(row for row in issue["draft_board"]["rows"] if row["origin"] == names[origin])
    assert first(state) == {"origin": names[origin], "owners": [names[h] for h in holders[:3]],
                            "status": "official", "slot": 8}
    changed = state.model_copy(update={"draft_picks": (picks[0].model_copy(update={"verified_slot": 7}), *picks[1:])})
    assert first(changed)["status"] == "conflict" and first(changed)["slot"] is None
    partial = state.model_copy(update={"draft_picks": (picks[0].model_copy(update={"verified_slot": None}), *picks[1:])})
    assert first(partial)["slot"] is None


def test_playoff_title_odds_are_independent_of_weekly_lineup_scenarios():
    from tests.test_postseason_continuity import saved_state, rounds, run
    state = saved_state(15, rounds())
    result = run(state)
    context = SimpleNamespace(league_state_id=state.state_id,
                              warnings=[SimpleNamespace(code="postseason_bench_coverage")])
    sim = SimpleNamespace(league_view=SimpleNamespace(context=context), scenario_preparation=None,
                          simulation_result=result)
    issue = build_weekly_report(state, sim)
    assert issue["playoff"]["title_race"] == {"simulations": 128, "provisional": False}
    assert {t["id"]: t["title_odds"] for t in issue["teams"]} == {
        row.team_id: row.championship_probability for row in result.outcomes}
    assert all(g["a_win_estimate"] is None and g["a_scoring"] is None for g in issue["matchups"])
    assert all(t["rank"] is None for t in issue["teams"])
    context.warnings = [SimpleNamespace(code="provisional_bench_coverage")]
    assert build_weekly_report(state, sim)["playoff"]["title_race"]["provisional"]
    context.league_state_id = "stale"
    assert build_weekly_report(state, sim)["playoff"]["title_race"] is None
    context.league_state_id = state.state_id
    rows = result.outcomes
    bad_sets = [rows[:-1], rows + rows[:1]]
    for change in (
        {"championship_probability": None}, {"championship_probability": .876},
        {"championship_unavailability_reason": "missing"}, {"simulation_count": 127},
    ):
        bad_sets.append((rows[0].model_copy(update=change), *rows[1:]))
    for bad in bad_sets:
        sim.simulation_result = result.model_copy(update={"outcomes": bad})
        assert build_weekly_report(state, sim)["playoff"]["title_race"] is None
    # An eliminated team must never be included, even if the probabilities add up.
    eliminated = issue["playoff"]["eliminated"][0]
    bad = tuple(row.model_copy(update={"championship_probability": float(row.team_id == eliminated)})
                for row in rows)
    sim.simulation_result = result.model_copy(update={"outcomes": bad})
    assert build_weekly_report(state, sim)["playoff"]["title_race"] is None


def test_playoff_meetings_follow_team_ids_and_only_complete_regular_season_history():
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(15, rounds())
    ids = {int(t.team_id.split(":")[-1]): t.team_id for t in state.teams}
    # Swap opponents in one regular-season week so the 5 vs 8 meeting is
    # stored in the reverse order from its semifinal.
    changes = {ids[6]: ids[8], ids[8]: ids[6]}
    games = tuple(g.model_copy(update={"team_b_id": changes.get(g.team_b_id, g.team_b_id)})
                  if g.week == 6 else g for g in state.matchups)
    state = state.model_copy(update={"matchups": games})
    issue = build_weekly_report(state, None, franchise_names={k: "Same name" for k in ids.values()})
    first = next(g for g in issue["matchups"] if g["a"] == ids[8])
    assert first["last_meeting"] == {"week": 6, "a_points": 106, "b_points": 105}
    assert next(g for g in issue["matchups"] if g["a"] == ids[12])["last_meeting"] is None
    assert issue["playoff"]["rounds"][0]["games"][0]["left_points"] == 135
    assert issue["playoff"]["rounds"][1]["games"][0]["left_points"] is None
    missing = state.model_copy(update={"matchups": tuple(g for g in games if g.week != 14)})
    assert all("last_meeting" not in g for g in build_weekly_report(missing, None)["matchups"])


def test_playoff_editorial_prioritizes_new_eliminations_and_the_verified_final():
    from tests.test_postseason_continuity import saved_state, rounds
    state = saved_state(15, rounds())
    names = {t.team_id: f"Club {t.team_id.split(':')[-1]}" for t in state.teams}
    issue = build_weekly_report(state, None, franchise_names=names)
    assert [r["team"] for r in issue["offseason"][:2]] == ["Club 9", "Club 2"]
    assert all(r["newly_out"] for r in issue["offseason"][:2])
    assert "Club 5 by 2.00" in issue["offseason"][0]["note"]
    assert "upcoming" not in issue["offseason"][0]["note"]
    assert issue["playoff"]["editorial"]["headline"] == "Four teams. Two spots in the final."
    deck = issue["playoff"]["editorial"]["deck"]
    assert "2.00" in deck and "8.00" in deck and "Club" not in deck
    assert len(issue["playoff"]["eliminated"]) == 8
    assert len(issue["playoff"]["knocked_out"]) == 2
    final = build_weekly_report(saved_state(17, rounds()), None, franchise_names=names)
    assert final["playoff"]["editorial"]["headline"] == "Club 8 takes the title"
    assert "50.75" in final["playoff"]["editorial"]["deck"]


def test_playoff_draft_stories_follow_live_rights_across_the_bracket():
    from fsffl.state.models import DraftPick, PickOwnership
    from tests.test_postseason_continuity import saved_state, rounds

    state = saved_state(15, rounds())
    ids = {int(t.team_id.split(":")[-1]): t.team_id for t in state.teams}
    names = {v: f"Club {k}" for k, v in ids.items()}
    picks = tuple(DraftPick(pick_id=f"{i}-{rnd}", league_id=state.league.league_id,
                            season=state.league.season + 1, round=rnd, original_team_id=ids[i])
                  for i in ids for rnd in (1, 2, 3))
    state = state.model_copy(update={"draft_picks": picks, "league": state.league.model_copy(update={
        "rules": state.league.rules.model_copy(update={"rookie_draft_rounds": 3})})})

    def issue(owners):
        rights = tuple(PickOwnership(pick_id=p.pick_id, owner_team_id=ids[owners[p.pick_id]])
                       if p.pick_id in owners else PickOwnership(pick_id=p.pick_id, owner_team_id=p.original_team_id)
                       for p in picks if owners.get(p.pick_id) != -1)
        return build_weekly_report(state.model_copy(update={"pick_ownership": rights}), None, franchise_names=names)

    # Matchups are 8 vs 5 and 12 vs 1. The same holder can own a first in
    # both games or both in one game, with very different implications.
    trades = {"8-1": 4, "12-1": 4, "5-1": 2, "1-1": 9}
    across = issue(trades)
    assert "already out" in across["playoff"]["draft_story"]
    assert len(across["offseason"]) == 8
    assert [row["team"] for row in across["offseason"][:2]] == ["Club 9", "Club 2"]
    assert any("both finalists" in row["question"] for row in across["offseason"])
    same = issue({**trades, "5-1": 4, "12-1": 2})
    assert any("Whichever team advances" in row["question"] for row in same["offseason"])
    assert all(row["slot"] is None for row in same["draft_board"]["rows"])
    unknown = issue({**trades, "8-1": -1})
    assert "draft_story" not in unknown["playoff"]
    assert not any("both finalists" in row["question"] for row in unknown["offseason"])
    assert "draft_story" not in issue({**trades, "8-1": 8})["playoff"]


def test_playoff_columns_respond_to_the_draw_and_the_bye_teams_scores():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable")
    source = Path("src/fsffl/product/static/weekly_report.js")
    script = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const context = vm.createContext({window:{},document:{createElement:()=>({}),head:{append(){}}},
  reportEsc:String, reportNum:(n,d)=>n.toFixed(d),reportPct:(p,d)=>(p*100).toFixed(d)+'%'});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), context);
const {weeklyPlayoffRecaps,weeklyPlayoffPreview,weeklyTitleRace,weeklySemifinalStakes}=context;
function team(id, record, odds, scores) {
  const history = scores.map((points,i)=>({week:i+1,points}));
  return {id,name:id,record,history,title_odds:odds,points_per_game:scores.reduce((x,y)=>x+y,0)/scores.length};
}
const field = [team('A',[8,4,0],.21,[142,145,140]),team('B',[7,5,0],0,[95,110,88]),
  team('C',[6,6,0],.39,[118,131,150]),team('D',[10,2,0],0,[111,126,135]),
  team('E',[11,1,0],.25,[101,138,103]),team('F',[10,1,1],.15,[111,120,172])];
const teams = new Map(field.map(t=>[t.id,t]));
const recap = [{a:'B',b:'A',a_points:100,b_points:102},{a:'C',b:'D',a_points:148,b_points:124}];
const matchups = [{a:'A',b:'E'},{a:'F',b:'C'}];
const rounds = [
  {week:13,games:recap.map(g=>({left:g.a,right:g.b,winner:g.a_points>g.b_points?g.a:g.b,
    left_points:g.a_points,right_points:g.b_points}))},
  {week:14,games:matchups.map(g=>({left:g.a,right:g.b}))},{week:15,games:[]}];
const issue = {playoff:{last_week:13,last_round_label:'Opening round',round_label:'Semifinals',rounds,
  title_race:{simulations:1000}},recap,matchups,preview_week:14,teams:field,missing_weeks:[]};
const [other,close] = weeklyPlayoffRecaps(issue,teams);
assert.equal(other.game,recap[1]);
assert.match(close.take,/held on by 2.00/);
assert.match(other.take,/second-highest score/);
assert.doesNotMatch(other.take,/\b[AB]\b/);
assert.doesNotMatch(close.take,/\b[CD]\b/);
assert.match(other.take,/39.0% to win it all/);
assert.match(other.award.take,/13.00 points short/);
assert.match(weeklyTitleRace(issue,teams),/60.0% of 1,000 simulations/);
assert.match(weeklySemifinalStakes(issue,teams),/Both teams coming off byes/);
assert.equal(weeklyPlayoffPreview(issue,teams,matchups[0]).title,'Best record vs. scoring leader');
assert.match(weeklyPlayoffPreview(issue,teams,matchups[0]).detail,/2 of 3/);
assert.match(weeklyPlayoffPreview(issue,teams,matchups[1]).detail,/172.00 in Week 3/);
issue.playoff.title_race.provisional=true;
assert.doesNotMatch(weeklyPlayoffRecaps(issue,teams)[0].title,/favorite/);
assert.match(weeklyTitleRace(issue,teams),/Provisional/);
issue.playoff.title_race=null;
assert.equal(weeklyTitleRace(issue,teams),'');
recap[1].b_points=102;
assert.doesNotMatch(weeklyPlayoffRecaps(issue,teams)[0].take,/second-highest/);
issue.missing_weeks=[4];
assert.doesNotMatch(weeklySemifinalStakes(issue,teams),/Both teams/);
assert.doesNotMatch(weeklyPlayoffPreview(issue,teams,matchups[0]).detail,/2 of 3/);
assert.doesNotMatch(weeklyPlayoffPreview(issue,teams,matchups[1]).detail,/172.00/);
"""
    subprocess.run([node, "-e", script, str(source)], check=True)


def _weekly_draft_state(boundary, **extra_terms):
    from fsffl.state.models import DraftOrderPolicyEvidence, DraftOrderPolicyParameter, DraftPick, PickOwnership, Provenance
    from tests.test_postseason_continuity import saved_state, rounds

    state = saved_state(boundary, rounds())
    stamp = dict(effective_at=state.as_of, retrieved_at=state.as_of)
    roster_read = Provenance(source="sleeper:roster_settings:ppts", source_version="ppts+ppts_decimal", **stamp)
    provider = Provenance(source="sleeper", **stamp)
    bracket_read = Provenance(source="sleeper:winners_bracket_and_weekly_scores", **stamp)
    params = (
        DraftOrderPolicyParameter(name="non_playoff_order", value="max_pf"),
        DraftOrderPolicyParameter(name="origin_slot_carries_across_rounds", value=True),
        *(DraftOrderPolicyParameter(name=name, value=value) for name, value in extra_terms.items()),
    )
    policy = DraftOrderPolicyEvidence(
        league_id=state.league.league_id, draft_season=state.league.season + 1,
        effective_at=state.as_of, available_at=state.as_of, policy_id="test",
        version="1", mechanism="account_custom_draft_order_v1", description="Test", provenance=provider,
        parameters=params,
    )
    names = {row.team_id: f"Club {row.team_id.split(':')[-1]}" for row in state.teams}
    ids = {int(k.split(':')[-1]): k for k in names}
    teams = tuple(row.model_copy(update={
        "max_points_for": 1000 + int(row.team_id.split(':')[-1]) / 100,
        "max_points_for_provenance": roster_read,
    }) for row in state.team_states)
    trades = {(ids[3], 1): ids[1], (ids[3], 3): ids[12], (ids[9], 3): ids[4],
              (ids[2], 1): ids[3], (ids[2], 2): ids[9], (ids[2], 3): ids[9]}
    if boundary >= 15:
        trades[(ids[3], 2)] = ids[8]
    picks = tuple(DraftPick(pick_id=f"{origin}-{rnd}", league_id=state.league.league_id,
                            season=policy.draft_season, round=rnd, original_team_id=origin)
                  for origin in names for rnd in (1, 2, 3))
    owners = tuple(PickOwnership(pick_id=p.pick_id,
                   owner_team_id=trades.get((p.original_team_id, p.round), p.original_team_id)) for p in picks)
    league = state.league.model_copy(update={
        "rules": state.league.rules.model_copy(update={"rookie_draft_rounds": 3})})
    state = state.model_copy(update={"league": league, "draft_order_policies": (policy,), "team_states": teams,
                                    "provenance": (provider, bracket_read), "draft_picks": picks,
                                    "pick_ownership": owners})
    if boundary > 14:
        from fsffl.state.closing_draft_order import corroborate_saved_close
        from fsffl.state.history import InMemorySnapshotStore
        cutoff, _, _ = _weekly_draft_state(14, **extra_terms)
        state = corroborate_saved_close(state, InMemorySnapshotStore([cutoff]))
    return state, names, ids


def test_weekly_first_close_waits_for_independent_confirmation():
    state, names, _ = _weekly_draft_state(14, playoff_order="elimination", tiebreak="record_h2h_points_for")
    rows = build_weekly_report(state, None, franchise_names=names)["draft_board"]["rows"]
    assert sum(row["status"] == "provisional" for row in rows) == 6
    assert all(row["slot"] is None for row in rows)
    assert all(len(row["owners"]) == 3 and all(row["owners"]) for row in rows)


@pytest.mark.parametrize("boundary", (15, 16, 17))
def test_closing_weekly_board_locks_max_pf_band_and_preserves_each_trade(boundary):
    from fsffl.state.closing_draft_order import closing_max_pf_slots

    state, names, ids = _weekly_draft_state(boundary)
    policy, = state.draft_order_policies
    teams, owners = state.team_states, state.pick_ownership

    def board(s):
        return build_weekly_report(s, None, franchise_names=names)["draft_board"]["rows"]

    locked = [r for r in board(state) if r["status"] == "settled"]
    assert [(r["origin"], r["slot"]) for r in locked] == [
        (names[ids[i]], j) for j, i in enumerate((3, 4, 6, 7, 10, 11), 1)
    ]
    assert locked[0]["owners"] == [names[ids[i]] for i in (1, 3 if boundary == 14 else 8, 12)]
    assert len([r for r in board(state) if r["slot"] is None]) == 6
    if boundary > 14:
        stories = build_weekly_report(state, None, franchise_names=names)["offseason"]
        if boundary == 15:
            assert len(stories) == 8
        elif boundary == 16:
            assert len(stories) == len({r["team_id"] for r in stories}) == 10
        else:
            assert 1 <= len(stories) <= 4
        for story in stories:
            assert story["picks"] == [
                {"round": number, "slot": row["slot"]}
                for number in (1, 2, 3) for row in board(state) if row["owners"][number-1] == story["team"]
            ]
        partial = state.model_copy(update={"pick_ownership": owners[:-1]})
        assert all("picks" not in row for row in build_weekly_report(partial, None)["offseason"])
    not_closed = state.model_copy(update={"completed_through_week": 13})
    assert closing_max_pf_slots(not_closed, None) == {}
    tied = state.model_copy(update={"team_states": tuple(
        row.model_copy(update={"max_points_for": 1000.03}) if row.team_id == ids[4] else row
        for row in teams
    )})
    assert not any(r["slot"] is not None for r in board(tied))
    no_receipt = state.model_copy(update={"provenance": state.provenance[:1]})
    assert not any(r["slot"] is not None for r in board(no_receipt))
    no_carry = state.model_copy(update={"draft_order_policies": (policy.model_copy(update={
        "parameters": policy.parameters[:1]}),)})
    assert not any(r["slot"] is not None for r in board(no_carry))


@pytest.mark.parametrize(("boundary", "count"), [(15, 8), (16, 10), (17, 12)])
def test_weekly_elimination_locks_follow_verified_rounds_and_each_holder(boundary, count):
    state, names, ids = _weekly_draft_state(boundary, playoff_order="elimination", tiebreak="record_h2h_points_for")
    issue = build_weekly_report(state, None, franchise_names=names)
    board = issue["draft_board"]
    order = (3, 4, 6, 7, 10, 11, 9, 2, 1, 5, 12, 8)
    assert [(r["slot"], r["origin"]) for r in board["rows"] if r["slot"]] == [
        (slot, names[ids[i]]) for slot, i in enumerate(order[:count], 1)]
    assert all(r["slot"] is None for r in board["rows"][count:])
    if boundary >= 15:
        assert board["rows"][6]["owners"] == ["Club 9", "Club 9", "Club 4"]
        assert board["rows"][7]["owners"] == ["Club 3", "Club 9", "Club 9"]
    if boundary == 15:
        assert "Club 9 (0–14) landed at 1.07" in board["settlement_note"]
        assert "1.08 from Club 2 (14–0) belongs to Club 3" in board["settlement_note"]
        story = next(row for row in issue["offseason"] if row["team"] == "Club 9")
        assert story["picks"] == [{"round": r, "slot": s} for r, s in ((1, 7), (2, 7), (2, 8), (3, 8))]
    if boundary == 16:
        assert "League tiebreakers" in board["settlement_note"]


@pytest.mark.parametrize(("order", "tiebreak"), [
    ("placement_games", "record_h2h_points_for"), ("elimination", "custom"),
])
def test_weekly_board_never_substitutes_elimination_for_other_policies(order, tiebreak):
    state, names, _ = _weekly_draft_state(15, playoff_order=order, tiebreak=tiebreak)
    board = build_weekly_report(state, None, franchise_names=names)["draft_board"]
    assert sum(r["slot"] is not None for r in board["rows"]) == 6
    assert "settlement_note" not in board


def test_weekly_exact_eliminations_require_complete_results_and_agreement():
    state, names, ids = _weekly_draft_state(15, playoff_order="elimination", tiebreak="record_h2h_points_for")

    def board(**changes):
        return build_weekly_report(state.model_copy(update=changes), None, franchise_names=names)["draft_board"]

    first = next(g for g in state.matchups if g.week == 1)
    for slate in (tuple(g for g in state.matchups if g != first), (*state.matchups, first)):
        partial = board(matchups=slate)
        assert sum(bool(r["slot"]) for r in partial["rows"]) == 6
        assert "settlement_note" not in partial
    assert not any(r["slot"] for r in board(provenance=state.provenance[:1])["rows"])
    # Same record, no head-to-head meeting and identical PF leaves both positions unresolved.
    games = tuple(g.model_copy(update={f"team_{side}_points": 90 for side in ("a","b")
                  if getattr(g, f"team_{side}_id") in (ids[2], ids[9])}) for g in state.matchups)
    tied = board(matchups=games)
    assert sum(bool(r["slot"]) for r in tied["rows"]) == 6
    assert "settlement_note" not in tied
    # A conflicting provider position suppresses the corresponding lock and story.
    picks = tuple(p.model_copy(update={"verified_slot": 8}) if p.original_team_id == ids[9] else p
                  for p in state.draft_picks)
    conflict = board(draft_picks=picks)
    disputed = next(r for r in conflict["rows"] if r["origin"] == "Club 9")
    assert disputed["slot"] is None and disputed["status"] == "conflict"
    assert "settlement_note" not in conflict


def test_weekly_same_round_uses_head_to_head_before_points_for():
    state, names, ids = _weekly_draft_state(15, playoff_order="elimination", tiebreak="record_h2h_points_for")
    # Club 9 beat Club 2 once but scored fewer total points. Both went 1–13.
    def result(game):
        pair = {game.team_a_id, game.team_b_id}
        if ids[9] in pair:
            pair = (9, 2 if game.week == 1 else 10)
            scores = (80, 79 if game.week == 1 else 100)
        elif ids[2] in pair:
            pair = (1, 10 if game.week == 1 else 2)
            scores = (120, 125 if game.week == 2 else 110)
        else:
            return game
        return game.model_copy(update=dict(team_a_id=ids[pair[0]], team_b_id=ids[pair[1]],
                                           team_a_points=scores[0], team_b_points=scores[1]))

    state = state.model_copy(update={"matchups": tuple(map(result, state.matchups))})
    board = build_weekly_report(state, None, franchise_names=names)["draft_board"]
    assert [(row["origin"], row["slot"]) for row in board["rows"][6:8]] == [("Club 2", 7), ("Club 9", 8)]
    assert "League tiebreakers" in board["settlement_note"]


def test_opening_offseason_keeps_all_non_playoff_clubs_when_angles_repeat():
    from tests.test_postseason_continuity import saved_state, rounds

    state = saved_state(14, rounds())
    names = {t.team_id: f"Club {t.team_id.split(':')[-1]}" for t in state.teams}
    issue = build_weekly_report(state, None, franchise_names=names)
    expected = {"Club 3", "Club 4", "Club 6", "Club 7", "Club 10", "Club 11"}
    rows = issue["offseason"]
    assert len(rows) == len(expected)
    assert {row["team"] for row in rows} == expected
    assert len({row["question"] for row in rows}) == len(expected)
    assert all("regular-season PPG" in row["note"] for row in rows)


def test_semifinal_offseason_keeps_each_eliminated_team_once_and_matches_newly_locked_rights():
    state, names, ids = _weekly_draft_state(15, playoff_order="elimination", tiebreak="record_h2h_points_for")
    issue = build_weekly_report(state, None, franchise_names=names)
    rows = issue["offseason"]
    assert sorted(r["team_id"] for r in rows) == sorted(issue["playoff"]["eliminated"])
    assert [r["team_id"] for r in rows if r["newly_out"]] == [ids[9], ids[2]]
    assert all(r["analysis"] and r["question"] for r in rows[:2])
    assert all("analysis" not in r and r["question"] for r in rows[2:])
    assert "1.08" in next(r["question"] for r in rows if r["team_id"] == ids[3])
    assert "3.07" in next(r["question"] for r in rows if r["team_id"] == ids[4])
    assert all(t["rank"] is None for t in issue["teams"])


def test_semifinal_splits_use_regular_season_only_and_survive_duplicate_display_names():
    state, names, ids = _weekly_draft_state(15)
    names[ids[10]] = names[ids[8]]
    # Replace two pairings in Week 1. Club 9 now ties a semifinalist once.
    def revised(game):
        if game.week != 1:
            return game
        pair = {game.team_a_id, game.team_b_id}
        if ids[9] in pair:
            return game.model_copy(update=dict(team_a_id=ids[9], team_b_id=ids[8],
                                               team_a_points=100, team_b_points=100))
        if ids[8] in pair:
            return game.model_copy(update=dict(team_a_id=ids[7], team_b_id=ids[10]))
        return game

    state = state.model_copy(update={"matchups": tuple(map(revised, state.matchups))})
    issue = build_weekly_report(state, None, franchise_names=names)
    assert issue["offseason"][0]["records"] == ["0–13–1", "0–0–1", "0–13"]
    partial = state.model_copy(update={"matchups": tuple(g for g in state.matchups if g.week != 2),
                                       "pick_ownership": ()})
    rows = build_weekly_report(partial, None, franchise_names=names)["offseason"]
    assert len(rows) == 8
    assert all("records" not in r and "PPG" not in r["note"] and "picks" not in r for r in rows)
    assert all("unavailable" in r["question"] for r in rows)


def test_exit_story_counts_closer_losses_and_uses_the_same_opponent_in_a_rematch():
    from fsffl.product.weekly_offseason import _exit_story

    names = {"a": "Home", "b": "Away", "c": "Away"}
    loss = SimpleNamespace(winner="b", loser="a", left="b", left_points=121, right_points=119)
    games = [
        dict(week=3, opponent="Away", opponent_id="b", result="L", points=98, opposingPoints=134),
        dict(week=5, opponent="Away", opponent_id="c", result="W", points=92, opposingPoints=91),
    ]
    story = _exit_story(loss, games, {"b", "c"}, names)
    assert "21.00-point improvement over Week 3" in story and "134.00 then and 121.00" in story
    narrow = dict(week=7, opponent="Other", opponent_id="d", result="L", points=106.92, opposingPoints=107)
    assert "0.08 points" in _exit_story(loss, [*games, narrow], {"b", "c"}, names)
    assert "Only one loss" not in _exit_story(loss, [*games, narrow, dict(narrow, week=10)], {"b", "c"}, names)
