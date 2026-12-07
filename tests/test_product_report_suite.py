from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "src/fsffl/product/static/reports.js"


def test_power_rankings_use_authoritative_expected_wins_without_master_score() -> None:
    source = REPORTS.read_text(encoding="utf-8")
    assert "FSFFL Power Rankings" in source
    assert "reportOutcome(b).expected_wins-reportOutcome(a).expected_wins" in source
    assert "Ranked by authoritative expected wins from NEXT-4 Simulation" in source
    assert "Projected final regular-season wins. This sets the ranking order." in source
    assert "<summary>Ranking methodology</summary>" not in source
    assert "master_score" not in source
    assert "composite_score" not in source


def test_preseason_guide_keeps_forecast_value_and_simulation_separate() -> None:
    source = REPORTS.read_text(encoding="utf-8")
    assert "Current scouting guide" in source
    assert "The league, team by team" in source
    assert "Projected lineup leaders" in source
    assert "Most valuable current assets" in source
    assert "Championship odds" in source
    assert "Expected production for the full NFL season." in source
    assert "topAssets=preseasonTopAssets(view)" in source
    assert "reportValue(row.player.player_id)" in source
    assert "FSFFL Cardinal Value remains the authoritative NEXT-3 market-cardinal score" not in source
    assert "Average age of projected starters with a known age." in source


def test_report_switcher_exposes_publication_suite() -> None:
    source = REPORTS.read_text(encoding="utf-8")
    assert "['power','Power Rankings']" in source
    assert "['almanac','Preseason Preview']" in source
    assert "loadPowerRankings" in source
    assert "loadPreseasonGuide" in source
    assert "kind==='power'" in source
    assert "kind==='preseason'" in source


def test_report_voice_is_optional_stable_and_follows_available_evidence() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node unavailable")
    script = r"""
const vm = require('node:vm'), fs = require('node:fs'), assert = require('node:assert/strict');
const panel = {querySelectorAll: () => []};
const bank = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const context = vm.createContext({
  document: {createElement: () => ({}), head: {appendChild() {}},
             querySelector: () => panel, querySelectorAll: () => []},
  window: {}, state: {context: {}}, panel, bank
});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), context);
vm.runInContext(`
  const team = (id, expected_wins, championship_probability, age_years, firsts = 0) => ({
    team_id: id, display_name: id, utility: {competitive_outcome: {expected_wins, championship_probability}},
    players: [{projected_starter: true, age_years}],
    draft_picks: Array.from({length: firsts}, (_, i) => ({pick: {round: 1, pick_id: id + i}})),
  });
  const teams = [team('<North>', 10, .22, 24), team('South', 9.2, .32, 29),
                 team('West', 8, .18, 26, 4), team('East', 7, .12, 27, 4)];
  const lines = (cue, subject, fact) => ({cue, subject, fact});
  const split = powerEditionVoice(teams, 4, lines);
  const crowded = [team('A', 9, null, 25), team('B', 8.9, null, 25), team('C', 8.8, null, 25)];
  const clear = [team('A', 10, null, 25), team('B', 8.5, null, 25), team('C', 8, null, 25)];
  const guide = guideEditionVoice(teams, lines);
  const missing = guideEditionVoice([teams[0], teams[1], team('Unknown', 7, .15, null)], lines);
  const wrongTitle = teams.map(team => ({...team, utility: {competitive_outcome: {
    ...reportOutcome(team), championship_unavailability_reason: 'withheld'
  }}}));
  fsfflReportState.teamViews = {team_views: [teams[2], teams[0], teams[3], teams[1]]};
  fsfflReportState.kind = 'power';
  renderPowerRankings(bank);
  const power = panel.innerHTML;
  renderPowerRankings(bank);
  const powerRepeated = panel.innerHTML;
  fsfflReportState.kind = 'preseason';
  renderPreseasonGuide(bank);
  const renderedGuide = panel.innerHTML;
  const pick = reportLinePicker(bank, 'edition');
  const picks = Array.from({length: bank.crowdedTop.length}, () => pick('crowdedTop', 'same subject'));
  const exhausted = pick('crowdedTop', 'same subject');
  const missingBank = reportVoiceForEdition(null, 'edition')('crowdedTop', 'team', 'Close race.');
  result = {split, crowded: powerEditionVoice(crowded, 3, lines), clear: powerEditionVoice(clear, 3, lines),
    incomplete: powerEditionVoice(teams, 5, lines), wrongTitle: powerEditionVoice(wrongTitle, 4, lines),
    guide: [...guide.values()].map(note => note.cue), missing: missing.size,
    power, powerRepeated, renderedGuide, picks, exhausted, missingBank};
`, context);
const r = context.result;
assert.deepEqual(new Set(r.picks), new Set(bank.crowdedTop));
assert.equal(r.exhausted, '');
assert.equal(r.missingBank, '<p class="report-voice">Close race.</p>');
assert.equal(r.split.cue, 'splitFavorites');
assert.match(r.split.fact, /South has the best title odds at 32.0%/);
assert.equal(r.crowded.cue, 'crowdedTop');
assert.equal(r.clear.cue, 'clearLeader');
assert.equal(r.incomplete, '');
assert.equal(r.wrongTitle, '');
assert.deepEqual(Array.from(r.guide), ['youngLineup', 'veteranLineup', 'firstRoundStockpile', 'firstRoundStockpile']);
assert.equal(r.missing, 0);
assert.equal(r.power, r.powerRepeated);
assert.match(r.power, /&lt;North&gt; leads at 10.00 projected wins/);
assert.match(r.power, /power-rank-number">1[\s\S]*?<h3>&lt;North&gt;<\/h3>/);
assert.match(r.renderedGuide, /West has 4 first-round picks/);
assert.equal((r.renderedGuide.match(/class="report-voice"/g) || []).length, 5);
"""
    bank = REPORTS.with_name("report_voice.json")
    result = subprocess.run([node, "-e", script, str(REPORTS), str(bank)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_publication_narratives_require_facts_and_explain_roster_tradeoffs() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node unavailable")
    script = r"""
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const bank=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const context=vm.createContext({bank,window:{},document:{createElement:()=>({}),head:{appendChild(){}}}});
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
const r=vm.runInContext(`
  const position = (position,league_rank,strength_index,team_count=12) =>
    ({team_id:'hungry',position,league_rank,strength_index,team_count});
  const view = {team_id:'hungry',display_name:'Hungry Dawgs',
    position_strengths:[position('TE',2,168),position('RB',12,37),position('WR',8,102)],
    draft_picks:Array.from({length:4},(_,i)=>({pick:{round:1,pick_id:'first'+i}})),
    utility:{competitive_outcome:{playoff_probability:.72,championship_probability:.09}}};
  const compose = () => reportNarrativeForEdition(bank,'edition');
  const stories = preseasonNarratives(view,12,compose());
  const same = preseasonNarratives(view,12,compose());
  const missing = preseasonNarratives({...view,position_strengths:[position('TE',2,168,6)],draft_picks:[],
    utility:{competitive_outcome:{playoff_probability:.72,championship_probability:.09,
    championship_unavailability_reason:'withheld'}}},12,compose());
  const lineup = {team_id:'hungry',as_of:'2026-09-01',horizon:'rest_of_season',expected_points:600,
    assignments:[{player_id:'qb'}],unfilled_slots:[],missing_forecast_player_ids:[]};
  const exposed = {...view,optimized_lineup:lineup,players:[{player_id:'qb',full_name:'Example Starter'}],
    utility:{...view.utility,as_of:lineup.as_of,roster_resilience:{
      team_id:'hungry',starter_count:1,missing_forecast_count:0,
      largest_single_player_lineup_drop:103.7,largest_single_player_lineup_drop_player_ids:['qb']}}};
  const exposure = preseasonNarratives(exposed,12,compose());
  const wrongVintage = preseasonNarratives({...exposed,optimized_lineup:{...lineup,as_of:'2026-08-31'}},12,compose());
  const bye = preseasonNarratives({...view,draft_picks:[],utility:{competitive_outcome:{
    playoff_probability:.9,bye_probability:.62,championship_probability:.20,expected_wins:11}}},12,compose());
  const championship = {champion:'Blitzers',opponent:'King B',winnerScore:'188.50',loserScore:'122.00',margin:'66.50'};
  const final = compose()('championshipFinal','2025',championship);
  const unsupportedFinal = compose()('championshipFinal','2025',{...championship,margin:null});
  const movement = {champion:'Blitzers',season:2025,trades:15,pickYears:'2026–28',
    firstsReceived:3,firstsSent:3,laterNetOut:6};
  const verifiedMovement = compose()('pickCapitalFlow','2025',movement);
  const unsupportedMovement = compose()('pickCapitalFlow','2025',{...movement,pickYears:null});
  const turn = {champion:'Blitzers',retained:5,oldSize:21,firstYear:2023,titleYear:2025};
  const verifiedTurn = compose()('championRosterTurnover','2025',turn);
  const unsupportedTurn = compose()('championRosterTurnover','2025',{...turn,oldSize:null});
  const sameEdition = compose();
  const varied = Array.from({length:bank.positionContrast.length},()=>preseasonNarratives(view,12,sameEdition)[0].headline);
  ({stories,same,missing,final,unsupportedFinal,varied,exposure,wrongVintage,bye,
    verifiedMovement,unsupportedMovement,verifiedTurn,unsupportedTurn});
`,context);
assert.equal(JSON.stringify(r.stories),JSON.stringify(r.same));
assert.equal(r.stories[0].angle,'positionContrast');
assert.match(r.stories[0].body,/tight end/);
assert.match(r.stories[0].body,/running back/);
assert.equal(r.stories[1].angle,'competeWithPicks');
assert.match(r.stories[1].body,/72.0%/);
assert.equal(r.missing.length,0);
assert.match(r.final.body,/188.50/);
assert.equal(r.unsupportedFinal,null);
assert.equal(new Set(r.varied).size,bank.positionContrast.length);
assert(Object.keys(bank).length>=68);
const library=Object.values(bank).flat();
assert(library.length>=212 && new Set(library).size===library.length);
assert(library.every(template=>template.split('\n').length===2));
assert.equal(r.exposure[0].angle,'starterExposure');
assert.match(r.exposure[0].body,/Example Starter/);
assert.match(r.exposure[0].body,/at least 103/);
assert.match(r.exposure[0].body,/rest of the season/);
assert.equal(r.wrongVintage[0].angle,'positionContrast');
assert.equal(r.bye[0].angle,'contenderWeakSpot');
assert.equal(r.bye[1].angle,'byeAdvantage');
assert.match(r.verifiedMovement.body,/2026–28/);
assert.match(r.verifiedMovement.body,/15/);
assert.equal(r.unsupportedMovement,null);
assert.match(r.verifiedTurn.body,/21/);
assert.match(r.verifiedTurn.body,/2023/);
assert.equal(r.unsupportedTurn,null);
"""
    bank = REPORTS.with_name("report_narratives.json")
    result = subprocess.run([node, "-e", script, str(REPORTS), str(bank)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_preseason_guide_connects_competitive_outlook_to_roster_and_owned_picks():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for browser report contract tests")
    script = r"""
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const context = vm.createContext({
  bank: JSON.parse(fs.readFileSync(process.argv[2], 'utf8')),
  window: {}, document: {createElement:()=>({}),head:{appendChild(){}}}
});
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'),context);
vm.runInContext(`
  const context = {league_id:'league',league_state_id:'saved'};
  const player = (age_years, i) => ({player_id:'p'+i,age_years,projected_starter:true});
  const pick = (season, pick_id, round=1) => ({
    pick:{season,pick_id,round,league_id:'league',original_team_id:'original'},
  });
  const contender = {
    team_id:'holder', context, display_name:'Hounds', owner_posture:'rebuild',
    utility:{team_id:'holder',as_of:'today',calculated_competitive_state:'contender',
      competitive_outcome:{team_id:'holder',playoff_probability:.98}},
    players:[30,24,31,25,29,27].map(player),
    optimized_lineup:{team_id:'holder',as_of:'today',unfilled_slots:[],missing_forecast_player_ids:[],
      assignments:Array.from({length:6},(_,i)=>({player_id:'p'+i}))},
    draft_picks:[pick(2028,'late',1),pick(2027,'second',2)],
  };
  const other = {...contender,team_id:'original',draft_picks:[pick(2027,'early')]};
  const year = reportNearestDraftClass([contender,other]);
  const story = (facts, yearInput=year) => preseasonNarratives(
    facts,12,reportNarrativeForEdition(bank,'test'),yearInput).find(s=>s.angle.startsWith('window'));
  const revised = (view, outlook) => ({
    ...view,utility:{...view.utility,calculated_competitive_state:outlook,
      competitive_outcome:{...view.utility.competitive_outcome,playoff_probability:.57}},
  });
  const young = {...contender,players:[22,23,24,24,25,27].map(player),
    draft_picks:[pick(2027,'early'),pick(2027,'early'),pick(2027,'another')]};
  const alien = pick(2026,'foreign'); alien.pick.league_id='other league';
  const wrongContext = {...other,context:{...context,league_state_id:'different'}};
  const missingAge = {...contender,players:[30,24,null,25,29,27].map(player)};
  const wrongLineup = {...contender,optimized_lineup:{...contender.optimized_lineup,as_of:'last week'}};
  const missingOutcome = {...contender,utility:{...contender.utility,competitive_outcome:
    {...contender.utility.competitive_outcome,playoff_unavailability_reason:'missing'}}};
  const delayedRebuild = revised(contender, 'rebuilding');
  const data = {
    year, mixed:reportNearestDraftClass([contender,wrongContext]), veteran:story(contender),
    same:story(contender), young:story(young), retool:story(revised(young,'competitive')),
    rebuilding:story(revised(young,'rebuilding')), delayedRebuild:story(delayedRebuild),
    noInventory:story({...contender,draft_picks:[alien]}),
    missingAge:story(missingAge), wrongLineup:story(wrongLineup),
    missingOutcome:story(missingOutcome),
    noDraftComparison:story(contender,null),
    templateCount:Object.entries(bank).filter(([key])=>key.startsWith('window'))
      .reduce((sum,[,pool])=>sum+pool.length,0),
  };
  globalThis.testResult = data;
`,context);
const r = context.testResult;
assert.equal(r.year,2027);
assert.equal(r.mixed,null);
assert.equal(r.veteran.angle,'windowVeteranDelayedPicks');
assert.match(r.veteran.body,/2028/);
assert.equal(JSON.stringify(r.veteran),JSON.stringify(r.same));
assert.equal(r.young.angle,'windowYoungContenderWithPicks');
assert.match(r.young.body,/\b2 first/);
assert.equal(r.retool.angle,'windowCompeteAndRetool');
assert.match(r.retool.body,/57\.0%/);
assert.equal(r.rebuilding.angle,'windowRebuildYoungCore');
assert.equal(r.delayedRebuild.angle,'windowRebuildLaterPicks');
assert.equal(r.noInventory.angle,'windowVeteranContender');
assert.equal(r.missingAge.angle,'windowContenderLaterPicks');
assert.equal(r.wrongLineup.angle,'windowContenderLaterPicks');
assert.equal(r.missingOutcome,undefined);
assert.equal(r.noDraftComparison.angle,'windowVeteranContender');
assert(r.templateCount>=60);
"""
    bank = REPORTS.with_name("report_narratives.json")
    result = subprocess.run([node, "-e", script, str(REPORTS), str(bank)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_shared_charts_use_common_scales_and_preserve_missing_values():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for report chart tests")
    script = r"""
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const window = {};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),{window});
const charts = window.fsfflReportCharts;
const record = charts.stackedBars({title:'Record',maximum:14,unit:'games',
  rows:[
    {label:'2022',values:{wins:7,losses:7}},
    {label:'2023',values:{wins:7,losses:6,ties:1}},
    {label:'2024',values:{wins:4,losses:6}},
  ],
  series:[{key:'wins',label:'Wins',tone:'dark'},{key:'losses',label:'Losses',tone:'light'},
          {key:'ties',label:'Ties',tone:'tie'}],
});
assert.equal((record.match(/data-size="7" style="--size:50%"/g)||[]).length,3);
assert.match(record,/Ties: 1/);
assert.match(record,/data-size="4" style="--size:28\.571/);
const mirrored = charts.mirroredBars({title:'Picks',leftLabel:'Received',rightLabel:'Sent',
  rows:[{label:'First',left:3,right:3},{label:'Second',left:0,right:4},{label:'Third',left:2,right:4}]});
assert.equal((mirrored.match(/--size:75%/g)||[]).length,2);
assert.match(mirrored,/--size:0%/);
assert.match(mirrored,/Second\. Received: 0\. Sent: 4\./);
const line = charts.lineChart({title:'Points',series:[{key:'points',label:'Points',tone:'dark'}],
  rows:[{label:'W1',values:{points:-4}},{label:'W2',values:{points:null}},
        {label:'W3',values:{points:6}},{label:'W4',values:{points:0}}]});
assert.equal((line.match(/class="rc-dot /g)||[]).length,3);
assert.equal((line.match(/class="rc-segment /g)||[]).length,1);
assert.match(line,/W2: Points —/);
const heat = charts.heatmap({title:'Finals',rowHeading:'Player',columns:[2023,2025],
  rows:[{label:'& <Player>',values:[null,0]},{label:'Starter',values:[3,-3]}]});
assert.match(heat, /&amp; &lt;Player&gt;/);
assert.equal((heat.match(/data-missing/g)||[]).length,1);
assert.match(heat,/data-value="0">0/);
assert.match(heat,/rc-heat-negative" data-value="-3"/);
"""
    charts = REPORTS.with_name("report_charts.js")
    result = subprocess.run([node, "-e", script, str(charts)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
