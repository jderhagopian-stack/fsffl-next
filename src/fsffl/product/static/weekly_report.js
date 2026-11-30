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
.weekly-profile-list,.weekly-game-list{display:grid;gap:10px;margin-top:12px}
.weekly-profile{display:grid;grid-template-columns:minmax(0,2fr) minmax(85px,1fr);align-items:center;gap:10px;padding:9px 0;border-top:1px solid var(--rule);break-inside:avoid}
.weekly-profile-detail{margin-top:4px!important;font-size:.84em}
.weekly-trend{margin:0;min-width:0}
.weekly-trend img,.weekly-distribution img{width:100%;height:auto;display:block}
.weekly-axis{display:flex;justify-content:space-between;gap:2px;font-size:.69em;color:var(--dim);font-variant-numeric:tabular-nums}
.weekly-pulse{margin-top:10px}
.weekly-pulse-row,.weekly-schedule-row{display:grid;grid-template-columns:minmax(0,1.2fr) 5.5ch minmax(28px,1fr) 6.5ch;align-items:center;gap:6px;border-bottom:1px solid var(--rule);padding:4px 0;font-size:.85em}
.weekly-schedule-row{grid-template-columns:minmax(0,1.2fr) minmax(38px,1fr) 6.5ch}
.weekly-pulse-row>span:last-child,.weekly-schedule-row>span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.weekly-pulse-row.weekly-kicker{letter-spacing:0}
.weekly-subhead{margin-top:15px!important;padding-top:8px;border-top:1px solid var(--rule)}
.weekly-chart-bar{display:block;position:relative;height:6px;background:#e1e6d9;border-radius:4px;overflow:hidden}
.weekly-chart-bar i{display:block;height:100%;background:#a45231}
.weekly-chart-bar .strong-odds,.weekly-chart-bar .positive-effect{background:#166c5b}
.weekly-chart-bar.centered{background:linear-gradient(90deg,transparent calc(50% - .5px),#7b8b85 calc(50% - .5px),#7b8b85 calc(50% + .5px),transparent calc(50% + .5px))}
.weekly-chart-bar.centered i{position:absolute}
.weekly-game{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:6px;align-items:center;margin:5px 0}
.weekly-game>div:last-child{text-align:right}
.weekly-game h4{overflow-wrap:anywhere}
.weekly-score{font-size:1.32em;font-weight:800;display:block;font-variant-numeric:tabular-nums}
.weekly-edition .weekly-game p{font-size:.78em;color:var(--dim)}
.weekly-distribution{margin:9px 0 4px}
.weekly-curve-key{display:flex;flex-wrap:wrap;gap:3px 12px;margin:5px 0;font-size:.68em;color:var(--dim)}
.weekly-curve-key span::before{content:"";display:inline-block;width:8px;height:8px;background:#8a9693;margin-right:5px;border-radius:2px}
.weekly-curve-key span:last-child::before{height:0;border-bottom:1px dashed var(--ink);background:none;vertical-align:middle}
.weekly-win-bar{display:flex;height:5px;overflow:hidden;border-radius:4px;background:#a45231}
.weekly-win-bar i{background:#166c5b}
.weekly-win-labels{display:flex;justify-content:space-between;gap:5px;font-size:.74em;font-weight:750;color:var(--dim);margin-top:3px}
.weekly-game-list .weekly-game>div:first-child .weekly-score,.weekly-win-labels span:first-child{color:#166c5b}
.weekly-game-list .weekly-game>div:last-child .weekly-score,.weekly-win-labels span:last-child{color:#9d3719}
.weekly-game-list .weekly-card{padding:12px 14px}
.weekly-recap-list{display:grid;gap:7px;margin-top:11px}
@media screen and (max-width:680px){.weekly-grid,.weekly-order{grid-template-columns:1fr}.weekly-order{grid-auto-flow:row;grid-template-rows:none}.weekly-profile{grid-template-columns:minmax(0,1fr)}.weekly-trend{max-width:300px}.weekly-pulse-row{grid-template-columns:minmax(0,1fr) 5ch minmax(25px,.6fr) 6.5ch}}
@media print{
  @page{size:letter;margin:12mm}
  body.weekly-print-sheet{margin:0}
  .weekly-edition{font-size:10pt;overflow:visible;border-radius:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  .weekly-cover{padding:20px;break-inside:avoid}.weekly-cover h2{font-size:44pt}
  .weekly-section{padding:12px 14px}.weekly-section h3{break-after:avoid}
  .weekly-section:not(.weekly-lead){break-before:page}
  .weekly-print{display:none}.weekly-card,.weekly-story,.weekly-pulse-row,.weekly-schedule-row{break-inside:avoid}
  .weekly-profile{padding:8px 0;min-height:66px}
  .weekly-pulse-row,.weekly-schedule-row{padding:3px 0}
}
`;

function weeklyChartImage(width, height, label, draw) {
  const canvas = document.createElement('canvas');
  const resolution = 3;
  canvas.width = width * resolution;
  canvas.height = height * resolution;
  const context = canvas.getContext('2d');
  if (!context) return '';
  context.scale(resolution, resolution);
  draw(context);
  return `<img src="${canvas.toDataURL()}" width="${width}" height="${height}" alt="${reportEsc(label)}">`;
}

function weeklyScoreTrend(history, through, floor, ceiling) {
  if (!history.length) return '';
  const width = 232, height = 44;
  const x = week => 4 + (week - 1) / Math.max(1, through - 1) * (width - 8);
  const y = points => height - 4 - (points - floor) / (ceiling - floor) * (height - 8);
  const alt = history.map(game => `Week ${game.week}, ${game.points.toFixed(2)} points`).join('. ');
  const image = weeklyChartImage(width, height, alt, context => {
    context.strokeStyle = '#c9cfc3';
    context.beginPath();
    context.moveTo(4, height - 4);
    context.lineTo(width - 4, height - 4);
    context.stroke();
    context.strokeStyle = '#166c5b';
    context.lineWidth = 1.7;
    context.beginPath();
    let previous = 0;
    for (const game of history) {
      if (previous && game.week === previous + 1) context.lineTo(x(game.week), y(game.points));
      else context.moveTo(x(game.week), y(game.points));
      previous = game.week;
    }
    context.stroke();
    context.fillStyle = '#166c5b';
    for (const game of history) {
      context.beginPath();
      context.arc(x(game.week), y(game.points), 1.9, 0, Math.PI * 2);
      context.fill();
    }
  });
  return `<figure class="weekly-trend">${image}<figcaption class="weekly-axis"><span>W1</span><span>W${through}</span></figcaption></figure>`;
}

function weeklyScoringCurves(a, b, limit, nameA, nameB) {
  if (!a?.stddev || !b?.stddev) return '';
  const width = 460, height = 112, baseline = height - 2;
  const x = points => width * points / limit;
  const density = (side, points) => Math.exp(-.5 * ((points - side.mean) / side.stddev) ** 2) / side.stddev;
  const y = value => baseline - value * Math.min(a.stddev,b.stddev) * (baseline - 8);
  const samples = Array.from({length: 181}, (_,i) => i * limit / 180);
  const ticks = Array.from({length: 6}, (_,i) => i * limit / 5);
  const alt = `Projected scoring distributions. ${nameA} averages ${a.mean.toFixed(1)} points, with 80% from ${a.low.toFixed(0)} to ${a.high.toFixed(0)}. ${nameB} averages ${b.mean.toFixed(1)}, with 80% from ${b.low.toFixed(0)} to ${b.high.toFixed(0)}.`;
  const image = weeklyChartImage(width, height, alt, context => {
    context.strokeStyle = '#dce0d7';
    context.lineWidth = 1;
    for (const tick of ticks) {
      context.beginPath();
      context.moveTo(x(tick), 0);
      context.lineTo(x(tick), baseline);
      context.stroke();
    }
    for (const fraction of [0, .25, .5, .75, 1]) {
      context.beginPath();
      context.moveTo(0, baseline * fraction);
      context.lineTo(width, baseline * fraction);
      context.stroke();
    }
    context.beginPath();
    context.moveTo(0, baseline);
    for (const points of samples) context.lineTo(x(points),y(Math.min(density(a,points),density(b,points))));
    context.lineTo(width, baseline);
    context.closePath();
    context.fillStyle = '#abb4ae';
    context.fill();
    for (const [side,color] of [[a,'#166c5b'],[b,'#a45231']]) {
      context.strokeStyle = color;
      context.lineWidth = 2.3;
      context.beginPath();
      context.moveTo(0,y(density(side,0)));
      for (const points of samples.slice(1)) context.lineTo(x(points),y(density(side,points)));
      context.stroke();
      context.lineWidth = 1.2;
      context.setLineDash([4,4]);
      context.beginPath();
      context.moveTo(x(side.mean),0);
      context.lineTo(x(side.mean),baseline);
      context.stroke();
      context.setLineDash([]);
    }
  });
  return `<figure class="weekly-distribution">${image}<figcaption class="weekly-axis">${ticks.map(tick=>`<span>${tick}</span>`).join('')}</figcaption>
    <div class="weekly-curve-key"><span>Scoring overlap</span><span>Projected mean</span></div></figure>`;
}

function weeklyPageGroups(items, perPage) {
  return Array.from({length:Math.ceil(items.length/perPage)}, (_,index)=>items.slice(index*perPage,(index+1)*perPage));
}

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
  const history = issue.teams.flatMap(team => team.history);
  const through = Math.max(1,...issue.missing_weeks,...history.map(game => game.week));
  const floor = Math.min(50,Math.floor(Math.min(...history.map(game => game.points))/10)*10);
  const ceiling = Math.max(215,Math.ceil(Math.max(...history.map(game => game.points))/10)*10);
  const cards = issue.teams.map(team => {
    const trend = weeklyScoreTrend(team.history,through,floor,ceiling);
    const recent = team.recent_credit == null ? '—' : `${team.recent_credit}/${team.recent_opportunities}`;
    const last = team.history.at(-1);
    const stretch = team.history.slice(0,-1);
    const note = last?.week !== issue.recap_week || stretch.length < 2 ? ''
      : stretch.every(game => game.points < last.points) ? 'Their best score of the season came last week.'
      : stretch.every(game => game.points > last.points) ? 'Last week was their low point on the scoreboard.'
      : last.points >= team.points_per_game + 15 && last.result === 'L' ? 'They beat their season scoring average by at least 15. It still wasn’t enough.'
      : '';
    return `<article class="weekly-profile"><div><div class="weekly-card-head"><h4 class="weekly-name"><span class="weekly-rank">${team.rank??'—'}</span> ${h(team.name)}</h4><strong>${record(team)}</strong></div>${note&&!issue.missing_weeks.length?`<p class="weekly-profile-detail">${note}</p>`:''}<div class="weekly-stats"><span>${number(team.points_per_game)} PPG</span><span>${pct(team.all_play)} all-play</span><span>${recent} last 3</span>${last?`<span>W${last.week} ${last.result} ${number(last.points,2)}</span>`:''}</div></div>${trend}</article>`;
  });
  const profilePages = weeklyPageGroups(cards,6).map((group,index) =>
    `<section class="weekly-section"><p class="weekly-kicker">Power rankings</p><h3>${index===0&&group.length===6?'The front six':index===0?'Team by team':'The chase'}</h3>
      <p class="weekly-note">Head-to-head records, scoring and three-week form.${issue.missing_weeks.length?` Verified weeks only. Missing weeks ${h(issue.missing_weeks.join(', '))}.`:''}${history.length?` Score trends share a ${floor}–${ceiling} point scale.`:''}</p><div class="weekly-profile-list">${group.join('')}</div></section>`).join('');
  const race = [...issue.teams].sort((a,b)=>(b.playoff_odds??-1)-(a.playoff_odds??-1)).map(team => {
    const odds = team.playoff_odds;
    const bar = odds == null ? '' : `<i class="${odds>=.8?'strong-odds':''}" style="width:${odds*100}%"></i>`;
    return `<div class="weekly-pulse-row"><strong class="weekly-name">${h(team.name)}</strong><span>${record(team)}</span><span class="weekly-chart-bar" aria-hidden="true">${bar}</span><span>${pct(odds)}</span></div>`;
  }).join('');
  const effectTeams = issue.teams.filter(team => team.schedule_effect != null)
    .sort((a,b) => b.schedule_effect-a.schedule_effect);
  const extent = Math.max(1,...effectTeams.map(team => Math.abs(team.schedule_effect)));
  const schedule = effectTeams.map(team => {
    const effect = team.schedule_effect;
    const size = Math.abs(effect) / extent * 50;
    return `<div class="weekly-schedule-row"><strong class="weekly-name">${h(team.name)}</strong><span class="weekly-chart-bar centered" aria-hidden="true"><i class="${effect>=0?'positive-effect':''}" style="left:${effect<0?50-size:50}%;width:${size}%"></i></span><span>${effect>0?'+':''}${number(effect,2)}</span></div>`;
  }).join('');
  const recap = [...issue.recap].sort((a,b)=>Math.max(b.a_points,b.b_points)-Math.max(a.a_points,a.b_points)).map((game,index) => {
    const margin = Math.abs(game.a_points-game.b_points);
    return `<article class="weekly-card"><p class="weekly-kicker">${index===0?'Highest score':'Final'}${margin===0?' · tie':''}</p><div class="weekly-game"><div><h4>${name(game.a)}</h4><b class="weekly-score">${number(game.a_points,2)}</b></div><span>vs</span><div><h4>${name(game.b)}</h4><b class="weekly-score">${number(game.b_points,2)}</b></div></div><p class="weekly-note">${margin ? `${name(game.a_points>game.b_points?game.a:game.b)} won by ${number(margin,2)}.` : 'They finished level.'}</p></article>`;
  }).join('');
  const allScoring = issue.matchups.flatMap(game => [game.a_scoring,game.b_scoring]).filter(Boolean);
  const scoringLimit = Math.max(250,...allScoring.map(side => Math.ceil((side.mean+3*side.stddev)/50)*50));
  const games = issue.matchups.map((game,index) => {
    const [a,b] = [game.a_scoring,game.b_scoring];
    const curves = weeklyScoringCurves(a,b,scoringLimit,teams.get(game.a).name,teams.get(game.b).name);
    const chance = game.a_win_estimate;
    const winBar = Number.isFinite(chance)
      ? `<div class="weekly-win-bar" aria-hidden="true"><i style="width:${chance*100}%"></i></div><div class="weekly-win-labels"><span>${reportPct(chance,0)} win</span><span>Pregame estimate</span><span>${reportPct(1-chance,0)} win</span></div>`
      : '';
    const side = (id, scoring) => {
      const team = teams.get(id);
      return `<div><h4>${name(id)}</h4><p>${team.rank!=null?`#${team.rank} · `:''}${record(team)}</p><b class="weekly-score">${number(scoring?.mean)}</b>${scoring?`<p>${number(scoring.low,0)}–${number(scoring.high,0)} points</p>`:''}</div>`;
    };
    const edge = a && b ? Math.abs(a.mean-b.mean) : null;
    const overlap = a && b && Math.min(a.high,b.high) > Math.max(a.low,b.low);
    const detail = edge == null ? '' : edge < .05 ? 'The scoring projections are level.'
      : `${name(a.mean>b.mean?game.a:game.b)} projects ${number(edge)} points higher.${overlap?' The scoring ranges overlap.':''}`;
    return `<article class="weekly-card"><p class="weekly-kicker">${index===0&&ranked.length?'Game to watch':'Pregame'}</p><div class="weekly-game">${side(game.a,a)}<span>vs</span>${side(game.b,b)}</div>${winBar}${curves}<p class="weekly-note">${detail}</p></article>`;
  });
  const matchups = weeklyPageGroups(games,2).map((group,index) =>
    `<section class="weekly-section"><p class="weekly-kicker">Week ${issue.preview_week} · Matchup intelligence</p><h3>${['The games to watch','The next two','Favorites on notice'][index]||'More matchups'}</h3><p class="weekly-note">Projected points and the middle 80% of scores. Win estimates assume independent scoring. The gray overlap shows how similar the scoring ranges are.</p><div class="weekly-game-list">${group.join('')}</div></section>`).join('');
  const left = issue.regular_season_left;
  const lead = left == null ? 'The week ahead' : left === 0 ? 'The regular season, in the books' : left <= 3 ? 'The playoff race tightens' : 'The week ahead';
  return `<article class="weekly-edition"><header class="weekly-cover"><p class="weekly-kicker">${issue.season} / ${week}</p><h2>THE FSFFL<br>WEEKLY</h2><h3>${lead}</h3><p class="weekly-date">${h(issue.league)} · ${date}</p><button class="weekly-print" type="button" data-print-weekly>Print or save PDF</button></header>
    <section class="weekly-section weekly-lead"><h3>The lead</h3>${left>0?`<p>${left} regular-season ${left===1?'week remains':'weeks remain'}.</p>`:''}<div class="weekly-stories">${stories.map(([tag,title,body])=>`<div class="weekly-story"><span class="weekly-kicker">${h(tag)}</span><p><strong>${h(title)}</strong><br>${h(body)}</p></div>`).join('')}</div><p class="weekly-kicker">The order · projected wins</p><div class="weekly-order" style="--weekly-order-rows:${Math.max(1,Math.ceil(issue.teams.length/2))}">${order}</div>${ranked.length?'':'<p class="weekly-note">Rankings are unavailable for this league snapshot.</p>'}</section>
    ${profilePages}
    <section class="weekly-section"><p class="weekly-kicker">The race</p><h3>Playoff pulse</h3><p class="weekly-note">${issue.playoff_spots?`${issue.playoff_spots} playoff spots. `:''}Odds are model estimates and may round to 0% or 100%.</p><div class="weekly-pulse"><div class="weekly-pulse-row weekly-kicker"><span>Team</span><span>W-L-T</span><span></span><span>Odds</span></div>${race}</div><h4 class="weekly-subhead">The schedule effect</h4><p class="weekly-note">Actual head-to-head wins versus how often the scoring would have beaten a random opponent. Ties count as half a win.</p>${schedule||'<p class="weekly-note">No complete scored weeks.</p>'}</section>
    <section class="weekly-section"><p class="weekly-kicker">Recap</p><h3>${issue.recap_week?`Week ${issue.recap_week} finals`:'Final scores'}</h3><div class="weekly-recap-list">${recap||'<p>A complete final-score slate is unavailable.</p>'}</div></section>
    ${matchups||'<section class="weekly-section"><h3>Upcoming matchups</h3><p>No unplayed regular-season slate is available.</p></section>'}</article>`;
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
