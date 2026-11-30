const weeklyReportStyle = `
.weekly-edition{--paper:#f6f2e8;--green:#143430;--ink:#122b29;--dim:#52645e;--rule:#c9cfc3;--copper:#9d3719;background:var(--paper);color:var(--ink);font:15px/1.45 system-ui,sans-serif;border-radius:12px;overflow:hidden;text-align:left}
.weekly-edition *{box-sizing:border-box}
.weekly-edition :is(h2,h3,h4,p){color:inherit;margin:0}
.weekly-edition h3{font:700 clamp(27px,5vw,42px)/1.05 Georgia,serif;margin:5px 0 9px}
.weekly-edition h4{font-size:1rem}
.weekly-cover{background:var(--green);color:#fff;padding:clamp(20px,6vw,48px)}
.weekly-cover .weekly-kicker{color:#ffd17a}
.weekly-cover h2{font:900 clamp(38px,10vw,82px)/.87 system-ui,sans-serif;letter-spacing:-.05em;margin:15px 0}
.weekly-cover h3{border-top:2px solid #eabb60;padding-top:12px;margin-bottom:5px}
.weekly-kicker{color:var(--copper);font:750 .72rem/1.35 system-ui,sans-serif;letter-spacing:.09em;text-transform:uppercase}
.weekly-date{font-size:.85rem;color:#ffd17a!important}
.weekly-print{background:#143430;color:#fff;border:1px solid #b2bdb1;padding:7px 12px;margin-top:12px;border-radius:4px;min-height:42px;cursor:pointer}
.weekly-section{padding:18px clamp(14px,4vw,34px);border-bottom:1px solid var(--rule)}
.weekly-edition .weekly-note{color:var(--dim);font-size:.8em;margin:5px 0 9px}
.weekly-stories{display:grid;margin:12px 0 0}
.weekly-story{display:grid;grid-template-columns:minmax(72px,.28fr) minmax(0,1fr);gap:10px;border-top:1px solid var(--rule);padding:8px 0;break-inside:avoid}
.weekly-story p{font-size:.92em}
.weekly-order,.weekly-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px 15px;margin-top:12px}
.weekly-order{grid-auto-flow:column;grid-template-rows:repeat(var(--weekly-order-rows),auto)}
.weekly-order-row{display:grid;grid-template-columns:2ch minmax(0,1fr) auto;align-items:baseline;gap:8px;padding:5px 0;border-bottom:1px solid var(--rule);font-size:.87em}
.weekly-rank{color:var(--copper);font-weight:750}
.weekly-name{overflow-wrap:anywhere}
.weekly-card{padding:10px 11px;border:1px solid var(--rule);border-radius:5px;min-width:0;break-inside:avoid}
.weekly-card-head{display:flex;justify-content:space-between;align-items:start;gap:9px}
.weekly-stats{display:flex;flex-wrap:wrap;gap:4px 9px;color:var(--dim);font-size:.82em;margin-top:5px}
.weekly-trend{display:flex;gap:3px;align-items:end;height:33px;border-bottom:1px solid var(--rule);margin-top:7px}
.weekly-trend span{flex:1;background:#8eaa94;border-radius:2px 2px 0 0}
.weekly-trend span:last-child{background:var(--green)}
.weekly-pulse{margin-top:10px}
.weekly-pulse-row{display:grid;grid-template-columns:minmax(0,1fr) 6ch 5ch 6ch;align-items:baseline;gap:6px;border-bottom:1px solid var(--rule);padding:5px 0;font-size:.87em}
.weekly-pulse-row span:not(:first-child){text-align:right}
.weekly-pulse-row.weekly-kicker{letter-spacing:0}
.weekly-game{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:6px;align-items:center;margin:5px 0}
.weekly-game>div:last-child{text-align:right}
.weekly-game h4{overflow-wrap:anywhere}
.weekly-score{font-size:1.32em;font-weight:800;display:block;font-variant-numeric:tabular-nums}
.weekly-edition .weekly-game p{font-size:.78em;color:var(--dim)}
.weekly-range-track{display:grid;gap:4px;margin:8px 0 4px}
.weekly-range-track div{height:5px;position:relative;background:#e3e7db;border-radius:3px}
.weekly-range-track i{position:absolute;height:100%;background:#39806c;border-radius:3px}
.weekly-range-track div+div i{background:#a6593b}
@media screen and (max-width:680px){.weekly-grid,.weekly-order{grid-template-columns:1fr}.weekly-order{grid-auto-flow:row;grid-template-rows:none}.weekly-pulse-row{grid-template-columns:minmax(0,1fr) 5ch 4ch 6ch}}
@media print{
  @page{size:letter;margin:12mm}
  body.weekly-print-sheet{margin:0}
  .weekly-edition{font-size:10pt;overflow:visible;border-radius:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  .weekly-cover{padding:20px;break-inside:avoid}.weekly-cover h2{font-size:44pt}
  .weekly-section{padding:12px 14px}.weekly-section h3{break-after:avoid}
  .weekly-section:not(.weekly-lead){break-before:page}
  .weekly-print{display:none}.weekly-card,.weekly-story,.weekly-pulse-row{break-inside:avoid}
}
`;

function weeklyReportMarkup(issue) {
  const h = reportEsc;
  const teams = new Map(issue.teams.map(team => [team.id, team]));
  const record = team => team.record?.join('-') || '—';
  const number = (value, digits = 1) => reportNum(value, digits);
  const pct = value => reportPct(value, 1);
  const name = id => h(teams.get(id).name);
  const week = issue.week ? `Week ${issue.week}` : 'Weekly edition';
  const date = new Date(issue.as_of).toLocaleDateString('en-US', {month:'long', day:'numeric', timeZone:'UTC'});
  const stories = [];
  const form = issue.teams.filter(team => team.recent_credit != null)
    .sort((a,b) => b.recent_credit-a.recent_credit);
  if (form.length && (form.length === 1 || form[0].recent_credit > form[1].recent_credit)) {
    const team = form[0];
    stories.push(['The heat', `${team.name} had the hottest three weeks`,
      `${team.recent_credit} of ${team.recent_opportunities} possible all-play wins.`]);
  }
  const ranked = issue.teams.filter(team => team.rank != null);
  if (ranked.length) {
    const first = ranked[0];
    stories.push(['The order', `${first.name} leads the projections`,
      `${number(first.expected_wins,2)} projected regular-season wins. Their head-to-head record is ${record(first)}.`]);
  }
  const scorers = issue.teams.filter(team => team.points_per_game != null)
    .sort((a,b) => b.points_per_game-a.points_per_game);
  const scoringLeader = scorers[0];
  const lastGame = scoringLeader?.history.at(-1);
  const faceplant = !issue.missing_weeks.length && issue.recap_week != null && lastGame?.week === issue.recap_week &&
    scoringLeader.history.length > 1 && scoringLeader.history.slice(0,-1).every(game => game.points > lastGame.points);
  if (faceplant) {
    stories.push(['The faceplant', `${scoringLeader.name} dropped to ${number(lastGame.points,2)}`,
      `They're still the scoring leader at ${number(scoringLeader.points_per_game)} points per game.`]);
  } else if (issue.recap.length) {
    const game = [...issue.recap].sort((a,b)=>Math.abs(b.a_points-b.b_points)-Math.abs(a.a_points-a.b_points))[0];
    const winner = game.a_points >= game.b_points ? game.a : game.b;
    const margin = Math.abs(game.a_points-game.b_points);
    if (margin > 0) stories.push(['The result', `${teams.get(winner).name} had the biggest win`,
      `A ${number(margin,2)}-point margin in Week ${issue.recap_week}.`]);
  }
  const order = issue.teams.map(team => `<div class="weekly-order-row"><span class="weekly-rank">${team.rank??'—'}</span><strong class="weekly-name">${h(team.name)}</strong><span>${number(team.expected_wins,2)}</span></div>`).join('');
  const cards = issue.teams.map(team => {
    const peak = Math.max(1, ...team.history.map(game => game.points));
    const trend = team.history.length ? `<div class="weekly-trend" role="img" aria-label="${h(team.history.map(game => `Week ${game.week} ${number(game.points,2)} points`).join(', '))}">${team.history.map(game => `<span style="height:${Math.max(4,100*game.points/peak)}%"></span>`).join('')}</div>` : '';
    const recent = team.recent_credit == null ? '—' : `${team.recent_credit}/${team.recent_opportunities}`;
    const last = team.history.at(-1);
    return `<article class="weekly-card"><div class="weekly-card-head"><h4 class="weekly-name"><span class="weekly-rank">${team.rank??'—'}</span> ${h(team.name)}</h4><strong>${record(team)}</strong></div><div class="weekly-stats"><span>${number(team.points_per_game)} PPG</span><span>${pct(team.all_play)} all-play</span><span>${recent} last 3</span>${last?`<span>W${last.week} ${last.result} ${number(last.points,2)}</span>`:''}</div>${trend}</article>`;
  }).join('');
  const race = [...issue.teams].sort((a,b)=>(b.playoff_odds??-1)-(a.playoff_odds??-1)).map(team => {
    const effect = team.schedule_effect == null ? '—' : `${team.schedule_effect>=0?'+':''}${number(team.schedule_effect,2)}`;
    return `<div class="weekly-pulse-row"><strong class="weekly-name">${h(team.name)}</strong><span>${record(team)}</span><span>${pct(team.playoff_odds)}</span><span>${effect}</span></div>`;
  }).join('');
  const recap = [...issue.recap].sort((a,b)=>Math.max(b.a_points,b.b_points)-Math.max(a.a_points,a.b_points)).map((game,index) => {
    const margin = Math.abs(game.a_points-game.b_points);
    return `<article class="weekly-card"><p class="weekly-kicker">${index===0?'Highest score':'Final'}${margin===0?' · tie':''}</p><div class="weekly-game"><div><h4>${name(game.a)}</h4><b class="weekly-score">${number(game.a_points,2)}</b></div><span>vs</span><div><h4>${name(game.b)}</h4><b class="weekly-score">${number(game.b_points,2)}</b></div></div><p class="weekly-note">${margin ? `${name(game.a_points>game.b_points?game.a:game.b)} won by ${number(margin,2)}.` : 'They finished level.'}</p></article>`;
  }).join('');
  const games = issue.matchups.map((game,index) => {
    const [a,b] = [game.a_scoring,game.b_scoring];
    const tracks = a && b ? (() => {
      const scale = Math.max(1,a.high,b.high);
      return `<div class="weekly-range-track" aria-hidden="true">${[a,b].map(side=>`<div><i style="left:${side.low/scale*100}%;width:${(side.high-side.low)/scale*100}%"></i></div>`).join('')}</div>`;
    })() : '';
    const side = (id, scoring) => `<div><h4>${name(id)}</h4><p>${record(teams.get(id))}</p><b class="weekly-score">${number(scoring?.mean)}</b>${scoring?`<p>${number(scoring.low,0)}–${number(scoring.high,0)} points</p>`:''}</div>`;
    const edge = a && b ? Math.abs(a.mean-b.mean) : null;
    const overlap = a && b && Math.min(a.high,b.high) > Math.max(a.low,b.low);
    const detail = edge == null ? '' : edge < .05 ? 'The scoring projections are level.'
      : `${name(a.mean>b.mean?game.a:game.b)} projects ${number(edge)} points higher.${overlap?' The scoring ranges overlap.':''}`;
    return `<article class="weekly-card"><p class="weekly-kicker">${index===0&&ranked.length?'Game to watch':'Pregame'}</p><div class="weekly-game">${side(game.a,a)}<span>vs</span>${side(game.b,b)}</div>${tracks}<p class="weekly-note">${detail}</p></article>`;
  }).join('');
  const left = issue.regular_season_left;
  const lead = left == null ? 'The week ahead' : left === 0 ? 'The regular season, in the books' : left <= 3 ? 'The playoff race tightens' : 'The week ahead';
  return `<article class="weekly-edition"><header class="weekly-cover"><p class="weekly-kicker">${issue.season} / ${week}</p><h2>THE FSFFL<br>WEEKLY</h2><h3>${lead}</h3><p class="weekly-date">${h(issue.league)} · ${date}</p><button class="weekly-print" type="button" data-print-weekly>Print or save PDF</button></header>
    <section class="weekly-section weekly-lead"><h3>The lead</h3>${left>0?`<p>${left} regular-season ${left===1?'week remains':'weeks remain'}.</p>`:''}<div class="weekly-stories">${stories.map(([tag,title,body])=>`<div class="weekly-story"><span class="weekly-kicker">${h(tag)}</span><p><strong>${h(title)}</strong><br>${h(body)}</p></div>`).join('')}</div><p class="weekly-kicker">The order · projected wins</p><div class="weekly-order" style="--weekly-order-rows:${Math.max(1,Math.ceil(issue.teams.length/2))}">${order}</div>${ranked.length?'':'<p class="weekly-note">Rankings are unavailable for this league snapshot.</p>'}</section>
    <section class="weekly-section"><p class="weekly-kicker">Power rankings</p><h3>Team by team</h3><p class="weekly-note">Head-to-head records, points per game and how each team scored against the rest of the league.${issue.missing_weeks.length?` Verified weeks only. Missing weeks ${h(issue.missing_weeks.join(', '))}.`:''}</p><div class="weekly-grid">${cards}</div></section>
    <section class="weekly-section"><p class="weekly-kicker">The race</p><h3>Playoff pulse</h3><p class="weekly-note">${issue.playoff_spots?`${issue.playoff_spots} playoff spots. `:''}Odds are model estimates. Schedule effect compares head-to-head wins with how often the scoring would have beaten a random opponent.</p><div class="weekly-pulse"><div class="weekly-pulse-row weekly-kicker"><span>Team</span><span>W-L-T</span><span>Odds</span><span>Sched.</span></div>${race}</div></section>
    <section class="weekly-section"><p class="weekly-kicker">Recap</p><h3>${issue.recap_week?`Week ${issue.recap_week} finals`:'Final scores'}</h3><div class="weekly-grid">${recap||'<p>A complete final-score slate is unavailable.</p>'}</div></section>
    <section class="weekly-section"><p class="weekly-kicker">Matchup intelligence</p><h3>${issue.preview_week?`Week ${issue.preview_week} matchups`:'Upcoming matchups'}</h3><p class="weekly-note">Projected points and the middle 80% of the saved scoring range. Matchup win odds are unavailable in this preview.</p><div class="weekly-grid">${games||'<p>No unplayed regular-season slate is available.</p>'}</div></section></article>`;
}

function printWeeklyReport(article) {
  const sheet = window.open('', '_blank');
  if (!sheet) return;
  sheet.opener = null;
  const doc = sheet.document;
  doc.title = 'The FSFFL Weekly';
  doc.body.className = 'weekly-print-sheet';
  const style = doc.createElement('style');
  style.textContent = weeklyReportStyle;
  doc.head.append(style);
  const copy = article.cloneNode(true);
  copy.querySelector('[data-print-weekly]')?.remove();
  doc.body.append(copy);
  sheet.focus();
  sheet.print();
}

window.fsfflWeeklyReportMarkup = weeklyReportMarkup;
const weeklyReportStyles = document.createElement('style');
weeklyReportStyles.textContent = weeklyReportStyle;
document.head.append(weeklyReportStyles);
