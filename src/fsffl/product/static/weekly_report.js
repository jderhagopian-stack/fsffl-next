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
.weekly-monogram{display:inline-grid;place-items:center;vertical-align:middle;min-width:1.7em;min-height:1.7em;padding:1px 4px;background:#2f6558;color:#fff;border-radius:3px;font:750 .75em system-ui}
.weekly-trend-side{text-align:right;min-width:0}.weekly-trend-side>strong{font-size:1.2em}.weekly-trend-side>small{display:block;color:var(--dim);font-size:.63em;text-transform:uppercase;letter-spacing:.08em}
.weekly-trend{margin:0;min-width:0}
.weekly-trend img,.weekly-distribution img{width:100%;height:auto;display:block}
.weekly-axis{display:flex;justify-content:space-between;gap:2px;font-size:.69em;color:var(--dim);font-variant-numeric:tabular-nums}
.weekly-pulse{margin-top:10px;width:100%;min-width:0;table-layout:fixed;border-collapse:collapse;text-align:left;font-size:.85em}
#generic-screen .weekly-pulse{min-width:0}
.weekly-pulse :is(th,td){padding:4px;border:0;border-bottom:1px solid var(--rule);vertical-align:middle;color:inherit;font-size:inherit;text-transform:none;letter-spacing:normal}
.weekly-pulse thead{color:var(--dim)}
.weekly-pulse :is(th,td):first-child{text-align:left}
.weekly-pulse tbody tr:nth-child(even){background:#e9eee5}
.weekly-pulse-number{width:7.5ch;text-align:right;font-variant-numeric:tabular-nums}
.weekly-pulse-playoff{width:25%}
.weekly-pulse thead .weekly-pulse-playoff{text-align:left}
.weekly-pulse-odds{display:grid;grid-template-columns:5.5ch minmax(0,1fr);align-items:center;gap:6px}
.weekly-pulse-compact-record{display:none}
.weekly-schedule-row{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(38px,1fr) 6.5ch;align-items:center;gap:6px;border-bottom:1px solid var(--rule);padding:4px 0;font-size:.85em}
.weekly-schedule-row>span:last-child{text-align:right;font-variant-numeric:tabular-nums}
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
.weekly-win-bar{display:flex;height:5px;overflow:hidden;border-radius:4px;background:#8a9693}
.weekly-win-bar i:first-child{background:#166c5b}.weekly-win-bar i:last-child{margin-left:auto;background:#a45231}
.weekly-win-labels{display:flex;justify-content:space-between;gap:5px;font-size:.74em;font-weight:750;color:var(--dim);margin-top:3px}
.weekly-game-list .weekly-game>div:first-child .weekly-score,.weekly-win-labels span:first-child{color:#166c5b}
.weekly-game-list .weekly-game>div:last-child .weekly-score,.weekly-win-labels span:last-child{color:#9d3719}
.weekly-game-list .weekly-card{padding:12px 14px}
.weekly-recap-list{display:grid;gap:7px;margin-top:11px}
.weekly-recap-list .weekly-card,.weekly-game-list .weekly-card{background:#fffefa}
.weekly-final{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:1px 8px;align-items:baseline;margin:5px 0}
.weekly-final strong{overflow-wrap:anywhere}.weekly-final b{text-align:right;font-variant-numeric:tabular-nums}
.weekly-final-tag{font-size:.69em;font-weight:700;color:var(--dim)}
.weekly-recap-take,.weekly-matchup-note,.weekly-matchup-detail{font-size:.84em}
.weekly-edition .weekly-matchup-note{font-weight:720;margin-top:6px}
.weekly-edition .weekly-matchup-detail{margin-top:4px}
.weekly-edition .weekly-chart-source{margin-top:9px;color:var(--dim);font-size:.74em}
.weekly-running-head,.weekly-running-foot{display:none}
@media screen and (max-width:680px){
  .weekly-grid,.weekly-order{grid-template-columns:1fr}.weekly-order{grid-auto-flow:row;grid-template-rows:none}.weekly-profile{grid-template-columns:minmax(0,1fr)}.weekly-trend{max-width:300px}
  .weekly-pulse{font-size:.76em}
  .weekly-pulse :is(th,td){padding-inline:2px}
  .weekly-pulse-number,.weekly-pulse-playoff{width:6.5ch}
  .weekly-pulse thead .weekly-pulse-playoff{text-align:right}
  .weekly-pulse-odds{grid-template-columns:minmax(0,1fr)}
  .weekly-pulse-odds .weekly-chart-bar{display:none}
}
@media screen and (max-width:360px){
  .weekly-pulse-compact-record{display:block;color:var(--dim);font-weight:400}
  .weekly-pulse-record{display:none}
}
@media screen and (max-width:680px){.weekly-trend-side{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:baseline;column-gap:7px}.weekly-trend-side>strong{grid-column:2}.weekly-trend-side>small{grid-column:2}.weekly-trend-side>.weekly-trend{grid-column:1;grid-row:1/span 2}}
@media print{
  @page{size:480pt 720pt;margin:0}
  body.weekly-print-sheet{margin:0}
  .weekly-edition{font:9.7pt/1.3 system-ui,sans-serif;overflow:visible;border-radius:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  /* Browser margins can reduce the page's usable area even at the requested trim size. */
  .weekly-page{display:flow-root;background:var(--paper);zoom:.92}
  .weekly-page:not(:last-child){page-break-after:always;break-after:page}
  .weekly-cover{padding:22pt 26pt 11pt;break-inside:avoid}.weekly-cover h2{font-size:52pt;margin:12pt 0 13pt}.weekly-cover h3{font-size:31pt;margin-bottom:2pt;text-wrap:balance;max-width:300pt}
  .weekly-cover .weekly-date{text-align:right;font-size:8pt}
  .weekly-section{padding:12pt 26pt 8pt;border-bottom:0}.weekly-section h3{font-size:28pt;break-after:avoid;margin:4pt 0 6pt}
  .weekly-lead>h3{display:none}.weekly-lead{padding-top:15pt}.weekly-lead>.weekly-intro{font-size:12pt}
  .weekly-stories{margin:10pt 0}.weekly-story{padding:6pt 0}.weekly-story p{font-size:9.7pt}
  .weekly-order{gap:0 15pt;margin-top:5pt}.weekly-order-row{padding:3.5pt 0}
  .weekly-running-head,.weekly-running-foot{display:flex;justify-content:space-between;gap:8pt;margin:0 26pt;padding:7pt 0;font:750 7pt system-ui,sans-serif;letter-spacing:.045em;text-transform:uppercase;color:var(--dim)}
  .weekly-running-head{margin-top:10pt;color:var(--green);border-bottom:1px solid #67917e}
  .weekly-running-foot{margin-top:8pt;border-top:1px solid var(--rule);margin-bottom:6pt;padding:5pt 0}
  .weekly-print{display:none}.weekly-card,.weekly-story,.weekly-pulse-row,.weekly-schedule-row{break-inside:avoid}
  .weekly-profile-list{gap:1pt}.weekly-profile{padding:6pt 0;min-height:76pt;grid-template-columns:minmax(0,2.35fr) minmax(80pt,1fr)}
  .weekly-profile-detail{font-size:9pt}.weekly-stats{margin-top:4pt;gap:1pt 6pt}
  .weekly-pulse{font-size:.89em}
  .weekly-pulse :is(th,td){padding:2.75pt 4pt}
  .weekly-pulse thead{color:var(--green)}
  .weekly-pulse thead th{border-bottom-color:#67917e}
  .weekly-pulse thead th:first-child{width:29%}
  .weekly-pulse-number{width:12%}
  .weekly-pulse .weekly-pulse-playoff{width:auto;padding-inline-start:9pt;border-inline-start:1px solid var(--rule)}
  .weekly-schedule-row{padding:2pt 0}
  .weekly-recap-list,.weekly-game-list{margin-top:8pt;gap:6pt}
  .weekly-recap-list .weekly-card{padding:6pt 8pt}.weekly-final{margin:3pt 0;gap:0 8pt}
  .weekly-game-list .weekly-card{padding:7pt 9pt}.weekly-game{margin:3pt 0}
  .weekly-distribution{margin-top:5pt}.weekly-distribution img{max-height:79pt}
  .weekly-curve-key{margin:2pt 0}.weekly-edition .weekly-matchup-note,.weekly-edition .weekly-matchup-detail{margin-top:3pt}
}
@media print and (max-width:440pt), print and (max-height:650pt){
  .weekly-page{zoom:.76}
  .weekly-running-foot{margin-top:6pt;padding:4pt 0;margin-bottom:3pt}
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

const weeklyLines = {
  drop: ['Even the scoreboard needed a minute.', 'No one puts that one on the fridge.', 'The good news is the season average still exists.'],
  wins: ['The standings are taking their side of the argument.', 'Style points can wait. Those wins already count.', 'The league can argue about form. The record has a head start.'],
  spoiler: ['There’s still time to make somebody else’s season awkward.', 'Nobody on the bubble wants to draw this lineup.', 'Playing spoiler is a perfectly respectable November hobby.'],
  cold: ['The film session may need snacks.', 'The scoreboard has had its say for now.', 'There’s a lot of season in the rearview mirror.'],
  bounce: ['At least the box score is worth reopening.', 'That’s one receipt worth keeping.', 'The scoreboard finally had something nice to say.'],
  grind: ['File the win. Nobody has to frame the box score.', 'The win column takes those, too.', 'They can save their good stuff for a week that needs it.'],
  close: ['Save the victory lap for after the late games.', 'One touchdown could make the preview look silly.', 'Nobody needs to start writing the victory post.'],
  favorite: ['The underdog still gets a lineup.', 'The favorite still has to sit through Sunday like everybody else.', 'A big edge makes a nice graphic. It still has to survive a football game.'],
};

function weeklyEditorialLine(issue) {
  const used = new Set();
  return (cue, identity) => {
    const options = weeklyLines[cue].filter(line => !used.has(line));
    if (!options.length) return '';
    let seed = issue.week || 0;
    for (const character of identity) seed = (Math.imul(seed,31) + character.codePointAt(0)) >>> 0;
    const line = options[seed % options.length];
    used.add(line);
    return line;
  };
}

function weeklyTeamTake(team, issue, form, scoringLeader, strongestProjection, leaguePPG) {
  const last = team.history.at(-1), previous = team.history.at(-2);
  if (!last || last.week !== issue.recap_week || issue.missing_weeks.length) return null;
  const pts = value => reportNum(value,2);
  const odds = reportPct(team.playoff_odds,1);
  const record = team.record.join('-');
  const recent = `${team.recent_credit} of ${team.recent_opportunities} recent all-play wins`;
  const peak = team.history.reduce((a,b) => a.points >= b.points ? a : b);
  if (team === scoringLeader && previous && team.history.slice(0,-1).every(game => game.points > last.points)) {
    return [`From ${pts(peak.points)} in Week ${peak.week} to ${pts(last.points)} last week. They still lead the league at ${reportNum(team.points_per_game)} PPG.`, 'drop'];
  }
  if (form.slice(0,2).includes(team) && team.recent_credit / team.recent_opportunities >= .65) {
    if (team.rank === 1 && previous) {
      return [`${team.name} lead the rankings after back-to-back scores of ${reportNum(previous.points)} and ${reportNum(last.points)}. They took ${team.recent_credit} of ${team.recent_opportunities} available all-play wins over the last three weeks.`, null];
    }
    const recentHigh = team.history.slice(-3).reduce((best,game)=>game.points>best.points?game:best);
    return [`Week ${recentHigh.week}’s ${pts(recentHigh.points)} was the loud one. The better argument is ${recent}, even with a ${record} record.`, null];
  }
  if (team === strongestProjection) {
    const result = last.result === 'W' ? 'They banked a win with' : 'They scored';
    const cue = last.result==='W' ? last.points+10<team.points_per_game?'grind':'wins' : null;
    return [`${result} ${pts(last.points)} last week. Now they bring the highest Week ${issue.preview_week} projection at ${reportNum(team.preview_mean)}.`, cue];
  }
  if (team.rank === 1) {
    return [`They lead the power rankings at ${reportNum(team.power_rating)} after scoring ${pts(last.points)} last week.`, null];
  }
  if (team.playoff_odds >= .2 && team.playoff_odds <= .8 && previous) {
    const swing = last.points - previous.points;
    if (swing <= -20 && last.points < leaguePPG * .75) {
      return [`Last week’s ${pts(last.points)} wouldn’t travel far in a playoff game. There’s still a ${odds} chance to get there.`, null];
    }
    if (swing <= -20 && team.schedule_effect < -.75) {
      return [`The schedule has been rough enough. After scoring ${pts(last.points)} last week, they’re at ${odds} to make the playoffs.`, null];
    }
    const lead = swing <= -20 ? `From ${pts(previous.points)} to ${pts(last.points)} in a week. Which lineup shows up next?`
      : swing >= 20 ? `${pts(last.points)} last week gave them something to build on.`
      : `At ${record}, there’s little room left for an off week.`;
    return [`${lead} They’re at ${odds} to make the playoffs.`, null];
  }
  if (team.playoff_odds != null && team.playoff_odds < .05 && previous &&
      Math.min(previous.points,last.points) >= team.points_per_game + 10) {
    return [`Back-to-back scores of ${pts(previous.points)} and ${pts(last.points)}. Their playoff odds are ${odds}, but this form travels.`, 'spoiler'];
  }
  if (team.recent_opportunities && team.recent_credit / team.recent_opportunities <= .15) {
    return [`Just ${recent}. At ${record}, a good Sunday would be a story of its own.`, null];
  }
  if (last.result === 'W' && previous && last.points - previous.points >= 20) {
    const slump = team.history.slice(-3,-1);
    if (slump.length === 2 && slump.every(game=>game.points < leaguePPG * .8)) {
      return [`Two games under ${Math.ceil(Math.max(...slump.map(game=>game.points))/5)*5}, then ${pts(last.points)} and a win. That’s a rough fortnight with a decent ending.`, null];
    }
    return [`After ${pts(previous.points)} the week before, they won with ${pts(last.points)}. The season record is ${record}.`, 'bounce'];
  }
  if (previous && Math.max(previous.points,last.points) < leaguePPG*.76) {
    return [`Two straight weeks under ${Math.ceil(Math.max(previous.points,last.points)/5)*5} points. That’s a tough way to improve on ${record}.`, 'cold'];
  }
  if (team.recent_opportunities && team.recent_credit / team.recent_opportunities <= .32) {
    const [wins,losses] = team.record;
    if (wins > losses) {
      return [`The ${record} record looks respectable. The last three weeks tell a different story with just ${team.recent_credit} of ${team.recent_opportunities} all-play wins.${team.playoff_odds==null?'':` Playoff odds sit at ${odds}.`}`, null];
    }
    return [`Only ${recent}. A ${pts(last.points)}-point week gives them something to ${last.points>=team.points_per_game?'build on':'bounce back from'}.`, null];
  }
  if (team.schedule_effect >= 1 && team.all_play != null) {
    const wins = team.record[0] + .5 * team.record[2];
    const neutral = reportNum(wins-team.schedule_effect);
    return [team.expected_wins != null && team.expected_wins === Math.max(...issue.teams.map(t=>t.expected_wins ?? -1))
      ? `${wins} wins are on the books and they lead the league in projected wins. Their weekly scoring would have earned about ${neutral} wins against a random schedule. Both can be true.`
      : `${wins} wins on the standings page, about ${neutral} against a random schedule. They’ve banked those wins. The power ranking still asks how well they’re scoring.`, null];
  }
  const finish = team.playoff_odds == null ? '' : ` Playoff odds sit at ${odds}.`;
  return [`A ${pts(last.points)}-point ${last.result==='W'?'win':last.result==='L'?'loss':'tie'} left them at ${record}.${finish}`, last.result==='W'?'wins':null];
}

function weeklyMatchupTake(game, teams, index, leagueHigh, smallestGap, topRecord) {
  const a = teams.get(game.a), b = teams.get(game.b);
  const aMean = game.a_scoring?.mean, bMean = game.b_scoring?.mean;
  const both = Number.isFinite(aMean) && Number.isFinite(bMean);
  const [favorite, other] = aMean >= bMean ? [a,b] : [b,a];
  const edge = both ? Math.abs(aMean-bMean) : null;
  const inRace = team => team.playoff_odds >= .05 && team.playoff_odds <= .8;
  const [bubble, spoiler] = inRace(a) && b.playoff_odds != null && b.playoff_odds < .05 ? [a,b]
    : inRace(b) && a.playoff_odds != null && a.playoff_odds < .05 ? [b,a] : [null,null];
  const bothStrong = a.playoff_odds >= .9 && b.playoff_odds >= .9;
  const otherWin = other===a ? game.a_win_estimate : game.b_win_estimate;
  const underdog = Number.isFinite(otherWin) ? reportPct(otherWin,0) : null;
  let title = 'Pregame', detail = '', cue = null;
  if (index===0 && both && Math.max(aMean,bMean) === leagueHigh) {
    title = 'Game of the week';
    const wins = other.record ? other.record[0]+.5*other.record[2] : null;
    detail = wins!=null && wins===topRecord
      ? `${other.name} has the best record. ${favorite.name} has the best lineup projection this week${underdog?`, and the league leader still has a ${underdog} shot`:''}. This is the game to keep open.`
      : `${favorite.name} brings the week’s highest projection. ${underdog?`${other.name} still has a ${underdog} shot at taking it.`:`Only ${reportNum(edge)} projected points separate them.`}`;
  } else if (bothStrong) {
    title = 'Heavyweights';
    detail = 'Both teams are in good shape to make the playoffs. This is the kind of game that can matter when the seeds come out.';
  } else if (bubble && both) {
    title = edge === smallestGap ? 'On a knife edge' : edge < 10 ? 'Upset alert' : 'The mismatch with teeth';
    const odds = reportPct(bubble.playoff_odds,1);
    const spoilerWin = spoiler===a ? game.a_win_estimate : game.b_win_estimate;
    if (edge === smallestGap && a.recent_opportunities && a.recent_opportunities===b.recent_opportunities &&
        a.recent_credit===b.recent_credit) {
      detail = `Same recent form, different stakes. Each team has ${a.recent_credit} of ${a.recent_opportunities} all-play wins over the last three weeks. ${bubble.name} have far more riding on it with a ${odds} playoff shot.`;
    } else if (spoiler===other && underdog) {
      detail = bubble.playoff_odds>=.5
        ? `The playoff door is open for ${bubble.name} at ${odds}. ${spoiler.name} have a ${underdog} shot at making it harder.`
        : `${bubble.name} are at ${odds} to make the playoffs. They need this one, and ${spoiler.name} have a ${underdog} shot at spoiling it.`;
    } else {
      detail = `${bubble.name} ${Number.isFinite(spoilerWin)?`have to get past a ${reportPct(spoilerWin,0)} favorite`:`face ${spoiler.name}`} while trying to keep a ${odds} playoff chance alive.`;
    }
  } else if (both && edge >= 25 && underdog) {
    title = 'Trap game';
    detail = `${favorite.name} has a ${reportNum(edge)}-point edge. ${other.name} still has a ${underdog} shot at the upset.`;
    cue = 'favorite';
  } else if (both && edge < .05) {
    title = 'Too close to call';
    detail = 'The teams are projected to score essentially the same. A couple of extra points could decide it.';
  } else if (both) {
    detail = `${favorite.name} projects ${reportNum(edge)} points higher.`;
    if (edge < 10) cue = 'close';
  }
  if (!bubble && a.recent_opportunities && a.recent_opportunities===b.recent_opportunities &&
      Math.abs(a.recent_credit-b.recent_credit) >= 10) {
    const hotter = a.recent_credit > b.recent_credit ? a : b;
    const colder = hotter===a?b:a;
    detail = `${hotter.name} has ${hotter.recent_credit} of ${hotter.recent_opportunities} recent all-play wins. ${colder.name} has ${colder.recent_credit}. ${detail}`;
  }
  const players = [a,b].map(team => {
    const lead = team.listed_players?.[0];
    if (!lead) return '';
    const runningMate = team.listed_players.find(player=>player.position!==lead.position);
    return runningMate ? `${lead.name} and ${runningMate.name}` : lead.name;
  });
  return {title, detail, cue, names: players.every(Boolean) ? `Lineup watch · ${players[0]} vs. ${players[1]}` : ''};
}

function weeklyRecapSuperlatives(issue, recaps, teams, faceplant, scoringLeader) {
  const scores = recaps.flatMap(({game})=>[game.a_points,game.b_points]);
  const average = scores.reduce((sum,score)=>sum+score,0)/scores.length;
  const highest = Math.max(...scores);
  const wins = recaps.filter(row=>row.margin>0);
  const lowestWin = Math.min(...wins.map(row=>row.winningScore));
  const highestLoss = Math.max(...wins.map(({game})=>Math.min(game.a_points,game.b_points)));
  const closest = Math.min(...wins.map(row=>row.margin));
  const widest = Math.max(...wins.map(row=>row.margin));
  const complete = issue.missing_weeks.length===0;
  const pts = value => reportNum(value,2);
  const pct = value => reportPct(value,1);
  const nextOpponents = new Map(issue.matchups.flatMap(game=>[[game.a,teams.get(game.b)],[game.b,teams.get(game.a)]]));
  const nearCut = team => team.playoff_odds>=.2 && team.playoff_odds<=.8;
  const streak = (team, result, offset, length) => {
    const end = team.history.length-offset;
    return end>=length && team.history.slice(end-length,end).every(
      (game,i)=>game.week===issue.recap_week-offset-length+1+i && game.result===result);
  };
  const candidates = recaps.flatMap(row => {
    const homeWon = row.game.a_points>row.game.b_points;
    const w = teams.get(homeWon?row.game.a:row.game.b), l = teams.get(homeWon?row.game.b:row.game.a);
    const hi = row.winningScore, lo = Math.min(row.game.a_points,row.game.b_points), gap = row.margin;
    const wBefore = w.history.at(-2), lBefore = l.history.at(-2);
    const wLast = wBefore?.week===issue.recap_week-1 ? wBefore.points : null;
    const lLast = lBefore?.week===issue.recap_week-1 ? lBefore.points : null;
    const next = nextOpponents.get(w.id);
    const passed = scores.filter(score=>score<lo).length;
    const repeatedCover = faceplant && l===scoringLeader;
    const priorHigh = team => Math.max(...team.history.slice(0,-1).map(game=>game.points));
    const wPPG = w.points_per_game??hi, lPPG = l.points_per_game??lo;
    const winCount = w.record?.[0]??0;
    const win = gap>0;
    const rules = [
      [100,'draw','Worst draw',win && lo===highestLoss && passed>scores.length/2,
        `${l.name} outscored ${passed} teams and still drew ${hi===highest?'the one that outscored everybody':w.name}.`],
      [96,'stakes','Spoiler special',win && gap===widest && w.playoff_odds!=null && w.playoff_odds<.05 && next && nearCut(next),
        `The week’s biggest win came from ${w.name}. ${next?.name}, you’re up next.`],
      [93,'score','A win is a win',win && hi===lowestWin && hi<average,
        `${w.name} won with ${pts(hi)}, the lowest winning score of the week. The standings award no style points.`],
      [92,'margin','Photo finish',win && gap===closest && gap<1,
        `${pts(gap)} points separated these two. That’ll be a fun box score to reopen.`],
      [91,'margin','No daylight',!win,
        `Both teams finished on ${pts(hi)}. Even the scoreboard had to call it even.`],
      [89,'form','Streak stopper',win && streak(l,'W',1,4),
        `${w.name} ended a winning streak of at least four games for ${l.name}.`],
      [88,'form','Off the schneid',win && complete && winCount===1 && issue.recap_week>=4,
        `${w.name} got win No. 1 in Week ${issue.recap_week}. The zero finally comes off the board.`],
      [87,'score','The bar is up there',win && hi===highest && hi>=average*1.35,
        `${w.name} led the slate with ${pts(hi)}. The rest of the league had quite a number to chase.`],
      [86,'stakes','Two teams, one nerve',win && nearCut(w) && nearCut(l) && gap<10,
        `${pts(gap)} points settled a game between two teams still doing playoff math.`],
      [85,'form','Back from the dead',win && streak(w,'L',1,4),
        `${w.name} broke a run of at least four losses. This one was worth reopening the app for.`],
      [84,'draw','Season best, tough luck',win && complete && l.history.length>=4 && lo>priorHigh(l),
        `${l.name} put up a season best at ${pts(lo)} and still went home with the loss.`],
      [83,'form','New high-water mark',win && complete && w.history.length>=4 && hi>priorHigh(w),
        `${w.name} saved its best score of the season for this one at ${pts(hi)}.`],
      [82,'margin','Clear the benches',win && gap===widest && gap>=average*.35,
        `${w.name} won by ${pts(gap)}, the widest gap on the slate. The suspense had the week off.`],
      [81,'stakes','Room to breathe',win && w.playoff_odds>=.9 && l.playoff_odds>=.05 && l.playoff_odds<.25,
        `${pct(w.playoff_odds)} playoff odds for ${w.name}. At ${pct(l.playoff_odds)}, there’s more scoreboard-watching ahead for ${l.name}.`],
      [80,'score','Trading punches',win && lo>=average*1.15 && gap<10,
        `Both teams cleared ${Math.floor(lo)}. It took another ${pts(gap)} points to separate them.`],
      [79,'form','The bounce-back',win && wLast!=null && hi-wLast>=35,
        `${w.name} went from ${pts(wLast)} to ${pts(hi)} in a week. Quite a different Sunday.`],
      [78,'form','Four in a row',win && streak(w,'W',0,4),
        `${w.name} has won at least four straight. The rest of the league is still waiting it out.`],
      [77,'draw','The good kind of loss',win && complete && lo>=lPPG+20,
        `${l.name} beat its season average by ${reportNum(lo-lPPG)} and still came away empty.`],
      [76,'stakes','The pace-setter',win && complete && w.rank===1 && winCount>=7 && nearCut(l),
        `${w.name} collected win No. ${winCount}. The playoff watch continues for ${l.name} at ${pct(l.playoff_odds)}.`],
      [75,'score','A Sunday grind',win && hi<=average*.85 && gap<12,
        `${pts(hi)} was enough to win. This one belongs in the standings column.`],
      [74,'margin','A game for the late window',win && gap===closest && gap<6,
        `The closest game of the week ended ${pts(gap)} points apart. Nobody needed help staying awake for it.`],
      [73,'form','Wrong kind of swing',win && !repeatedCover && lLast!=null && lLast-lo>=45,
        `${l.name} fell from ${pts(lLast)} to ${pts(lo)}. That’s quite a come-down in one week.`],
      [72,'score','The comfortable Sunday',win && hi>=average*1.25 && gap>25,
        `${w.name} put up ${pts(hi)} and gave the group chat very little suspense.`],
      [71,'form','Still knows how to win',win && complete && winCount>=2 && streak(w,'L',1,3),
        `${w.name} had dropped at least three straight. File the win and move on.`],
      [70,'stakes','One more to sweat',win && nearCut(w) && issue.regular_season_left>0 && issue.regular_season_left<=3,
        `A win in the books for ${w.name}, with playoff odds at ${pct(w.playoff_odds)} and ${issue.regular_season_left} weeks left.`],
      [69,'draw','Somebody had to draw them',win && lo>=average*1.1 && passed>=scores.length/2,
        `${l.name} outscored ${passed} teams. The schedule sent ${w.name} anyway.`],
      [68,'form','A better box score',win && lLast!=null && lo-lLast>=30,
        `${l.name} found ${reportNum(lo-lLast)} more points than last week. There’s still a loss on the receipt.`],
      [67,'score','Just enough',win && complete && hi<=wPPG-12 && gap<8,
        `${w.name} finished ${reportNum(wPPG-hi)} points below its season average and got the win anyway.`],
      [66,'form','Back on the board',win && wLast!=null && hi-wLast>=20,
        `${w.name} followed ${pts(wLast)} with ${pts(hi)} and finally got something for the effort.`],
      [65,'form','Rough stretch',win && complete && streak(l,'L',0,4),
        `${l.name} has dropped at least four straight. The next win will feel overdue.`],
      [64,'stakes','A little uncomfortable',win && nearCut(l) && issue.regular_season_left===1,
        `${l.name} heads into the final week at ${pct(l.playoff_odds)} to get in. Check the other scores, too.`],
      [63,'score','Both sides brought points',win && hi>=average*1.16 && lo>=average*1.12,
        `The combined tab came to ${pts(hi+lo)} points. Somebody still had to take the loss.`],
    ];
    return rules.filter(([, , , eligible])=>eligible).map(([priority,family,title,,take])=>({row,priority,family,title,take}));
  }).sort((a,b)=>b.priority-a.priority);

  const picks = new Map(), families = new Set();
  for (const award of candidates) {
    if (picks.size===3) break;
    if (picks.has(award.row) || families.has(award.family)) continue;
    picks.set(award.row,award);
    families.add(award.family);
  }
  return picks;
}

function weeklyRecapTakes(issue, teams, faceplant, scoringLeader) {
  const scores = issue.recap.flatMap(game=>[game.a_points,game.b_points]);
  const highest = Math.max(...scores);
  const widest = Math.max(...issue.recap.map(game=>Math.abs(game.a_points-game.b_points)));
  const nextOpponents = new Map(issue.matchups.flatMap(game=>[[game.a,teams.get(game.b)],[game.b,teams.get(game.a)]]));
  const complete = issue.missing_weeks.length === 0;
  const mostWins = Math.max(...issue.teams.map(team=>team.record?.[0]??0));
  const points = value => reportNum(value,2);
  const odds = team => reportPct(team.playoff_odds,1);

  const recaps = issue.recap.map(game => {
    const homeWon = game.a_points > game.b_points;
    const winner = teams.get(homeWon?game.a:game.b), loser = teams.get(homeWon?game.b:game.a);
    const winningScore = Math.max(game.a_points,game.b_points), losingScore = Math.min(game.a_points,game.b_points);
    const margin = winningScore - losingScore;
    let title = 'The final word', take = `${winner.name} took this one by ${points(margin)} points.`, order = 7;

    if (margin === 0) {
      title = 'No daylight';
      take = `Both teams landed on ${points(winningScore)}, so this one goes in the standings as a tie.`;
    } else if (winningScore===highest && scores.filter(score=>score===highest).length===1) {
      title = 'Statement of the week';
      const outscored = scores.filter(score=>score<losingScore).length;
      take = outscored > scores.length/2
        ? `${loser.name} outscored ${outscored} teams and still drew the one that outscored everybody.`
        : `${winner.name} put up the week’s best score and made ${points(winningScore)} the number everyone else had to chase.`;
      order = 1;
    } else if (faceplant && loser===scoringLeader) {
      title = 'Made it stand up';
      take = `${winner.name} made ${points(winningScore)} stand up${winner.playoff_odds!=null?` and sits at ${odds(winner)} to make the playoffs`:''}.`;
      order = 2;
    } else if (margin===widest) {
      const next = nextOpponents.get(winner.id);
      const spoiler = winner.playoff_odds!=null && winner.playoff_odds<.05 &&
        next?.playoff_odds>=.1 && next.playoff_odds<=.8;
      title = spoiler ? 'Spoiler special' : 'The biggest margin';
      take = spoiler
        ? `The week’s biggest win came from ${winner.name}, and ${next.name} has to deal with them next.`
        : `${winner.name} had the week’s biggest winning margin. There wasn’t much suspense left in this one.`;
      order = 5;
    } else if (complete && mostWins>0 && winner.record[0]===mostWins && loser.playoff_odds>=.2 && loser.playoff_odds<=.8) {
      title = 'The pace-setter';
      take = `${winner.name} banked win No. ${mostWins}. At ${odds(loser)} to make the playoffs, ${loser.name} still has a reason to refresh the standings.`;
      order = 3;
    } else if (winner.playoff_odds>=.9 && loser.playoff_odds>=.05 && loser.playoff_odds<.25) {
      title = 'Room to breathe';
      take = `There’s breathing room for ${winner.name} at ${odds(winner)} to make the playoffs. At ${odds(loser)}, there’s more scoreboard-watching ahead for ${loser.name}.`;
      order = 4;
    } else {
      const before = winner.history.at(-2);
      if (before?.week===issue.recap_week-1 && winningScore-before.points>=20) {
        title = 'Back on the board';
        const earlier = winner.history.at(-3);
        const threshold = (Math.floor(Math.max(earlier?.points??before.points,before.points)/5)+1)*5;
        const stretch = earlier?.week===issue.recap_week-2 && winningScore-threshold>=10
          ? `After two weeks under ${threshold}` : `After ${points(before.points)} the week before`;
        take = `${stretch}, ${winner.name} put up ${points(winningScore)} and ${complete?'picked up win No. '+winner.record[0]:'took the win'}.`;
        order = 6;
      }
    }
    return {game,margin,title,take,order,winningScore};
  }).sort((a,b)=>a.order-b.order||b.winningScore-a.winningScore);
  const awards = weeklyRecapSuperlatives(issue,recaps,teams,faceplant,scoringLeader);
  return recaps.map(row=>{
    const award = awards.get(row);
    return award ? {...row,title:award.title,take:award.take,superlative:true} : row;
  });
}

function weeklyReportMarkup(issue) {
  const h = reportEsc;
  const teams = new Map(issue.teams.map(team => [team.id, team]));
  const record = team => team.record?.join('-') || '—';
  const number = (value, digits = 1) => reportNum(value, digits);
  const pct = value => reportPct(value, 1);
  const name = id => h(teams.get(id).name);
  const week = issue.week ? `Week ${issue.week}` : 'Weekly edition';
  const published = new Date(issue.as_of);
  const date = published.toLocaleDateString('en-US', {month:'long', day:'numeric', timeZone:'UTC'});
  const line = weeklyEditorialLine(issue);
  const withLine = (text,cue,identity) => cue ? `${text} ${line(cue,identity)}`.trim() : text;
  const stories = [];
  const form = issue.teams.filter(team => team.recent_credit != null)
    .sort((a,b) => b.recent_credit-a.recent_credit);
  if (form.length && (form.length === 1 || form[0].recent_credit > form[1].recent_credit)) {
    const team = form[0];
    stories.push(['The heat', `${team.name} had the hottest three weeks`,
      `${team.recent_credit} of ${team.recent_opportunities} all-play wins from a ${record(team)} team. The standings tell only half the story.`]);
  }
  const ranked = issue.teams.filter(team => team.rank != null);
  const cluster = ranked.slice(1,4);
  const clusterGap = cluster.length === 3 ? cluster[0].power_rating-cluster[2].power_rating : null;
  if (clusterGap!=null && clusterGap <= 1) {
    const headline = `Three teams within ${number(clusterGap,2)} power points`;
    stories.push(['The logjam', headline,
      `${cluster.map(team=>team.name).join(', ')}. There’s barely room to breathe in the chase.`]);
  } else if (ranked.length) {
    const first = ranked[0];
    stories.push(['The order', `${first.name} leads the power rankings`,
      `${number(first.power_rating)} out of 100. Their head-to-head record is ${record(first)}.`]);
  }
  const scorers = issue.teams.filter(team => team.points_per_game != null)
    .sort((a,b) => b.points_per_game-a.points_per_game);
  const scoringLeader = scorers[0];
  const projections = issue.teams.filter(team=>Number.isFinite(team.preview_mean)).sort((a,b)=>b.preview_mean-a.preview_mean);
  const strongestProjection = projections[0]?.preview_mean > projections[1]?.preview_mean ? projections[0] : null;
  const lastGame = scoringLeader?.history.at(-1);
  const faceplant = !issue.missing_weeks.length && issue.recap_week != null && lastGame?.week === issue.recap_week &&
    scoringLeader.history.length > 1 && scoringLeader.history.slice(0,-1).every(game => game.points > lastGame.points);
  if (faceplant) {
    stories.push(['The faceplant', `${scoringLeader.name} dropped to ${number(lastGame.points,2)}`,
      `The box score needs a minute. They’re still the league’s scoring leader at ${number(scoringLeader.points_per_game)} points a game.`]);
  } else if (issue.recap.length) {
    const game = [...issue.recap].sort((a,b)=>Math.abs(b.a_points-b.b_points)-Math.abs(a.a_points-a.b_points))[0];
    const winner = game.a_points >= game.b_points ? game.a : game.b;
    const margin = Math.abs(game.a_points-game.b_points);
    if (margin > 0) stories.push(['The result', `${teams.get(winner).name} had the biggest win`,
      `A ${number(margin,2)}-point margin in Week ${issue.recap_week}.`]);
  }
  const order = ranked.map(team => `<div class="weekly-order-row"><span class="weekly-rank">${team.rank}</span><strong class="weekly-name">${h(team.name)}</strong><span>${number(team.power_rating)}</span></div>`).join('');
  const history = issue.teams.flatMap(team => team.history);
  const through = Math.max(1,...issue.missing_weeks,...history.map(game => game.week));
  const floor = Math.min(50,Math.floor(Math.min(...history.map(game => game.points))/10)*10);
  const ceiling = Math.max(215,Math.ceil(Math.max(...history.map(game => game.points))/10)*10);
  const leaguePPG = scorers.length ? scorers.reduce((total,team)=>total+team.points_per_game,0)/scorers.length : 0;
  const cards = issue.teams.map(team => {
    const trend = weeklyScoreTrend(team.history,through,floor,ceiling);
    const recent = team.recent_credit == null ? '—' : `${team.recent_credit}/${team.recent_opportunities}`;
    const last = team.history.at(-1);
    const take = weeklyTeamTake(team,issue,form,scoringLeader,strongestProjection,leaguePPG);
    const initials = (team.name.replace(/^The\s+/i,'').match(/[\p{L}\p{N}]+/gu)||[]).slice(0,2).map(word=>[...word][0]).join('').toUpperCase();
    return `<article class="weekly-profile"><div><div class="weekly-card-head"><h4 class="weekly-name"><span class="weekly-rank">${team.rank??'—'}</span> <span aria-hidden="true" class="weekly-monogram">${h(initials)}</span> ${h(team.name)}</h4><strong>${record(team)}</strong></div>${take?`<p class="weekly-profile-detail">${h(withLine(...take,team.id))}</p>`:''}<div class="weekly-stats"><span>${number(team.points_per_game)} PPG</span><span>${pct(team.all_play)} all-play</span><span>${recent} last 3</span>${team.playoff_odds!=null?`<span>${pct(team.playoff_odds)} playoffs</span>`:''}${last?`<span>W${last.week} ${last.result} ${number(last.points,2)}</span>`:''}</div></div><div class="weekly-trend-side"><strong>${number(team.power_rating)}</strong><small>Power / 100</small>${trend}</div></article>`;
  });
  const profilePages = weeklyPageGroups(cards,6).map((group,index) =>
    `<section class="weekly-section"><p class="weekly-kicker">Power rankings</p><h3>${!ranked.length?'Team by team':index===0&&group.length===6?'The front six':index===0?'Team by team':'The chase'}</h3>
      <p class="weekly-note">Head-to-head records, scoring and three-week form.${issue.missing_weeks.length?` Verified weeks only. Missing weeks ${h(issue.missing_weeks.join(', '))}.`:''}${history.length?` Score trends share a ${floor}–${ceiling} point scale.`:''}</p><div class="weekly-profile-list">${group.join('')}</div></section>`).join('');
  const showByes = issue.has_playoff_byes;
  const race = [...issue.teams].sort((a,b)=>(b.playoff_odds??-1)-(a.playoff_odds??-1)).map(team => {
    const odds = team.playoff_odds;
    const bar = odds == null ? '' : `<i class="${odds>=.8?'strong-odds':''}" style="width:${odds*100}%"></i>`;
    return `<tr class="weekly-pulse-row"><th scope="row" class="weekly-name">${h(team.name)}<span class="weekly-pulse-compact-record">${record(team)}</span></th><td class="weekly-pulse-number weekly-pulse-record">${record(team)}</td><td class="weekly-pulse-number">${number(team.expected_wins)}</td><td class="weekly-pulse-number weekly-pulse-playoff"><div class="weekly-pulse-odds"><strong>${pct(odds)}</strong>${bar?`<span class="weekly-chart-bar" aria-hidden="true">${bar}</span>`:''}</div></td>${showByes?`<td class="weekly-pulse-number">${pct(team.bye_odds)}</td>`:''}<td class="weekly-pulse-number">${pct(team.title_odds)}</td></tr>`;
  }).join('');
  const effectTeams = issue.teams.filter(team => team.schedule_effect != null)
    .sort((a,b) => b.schedule_effect-a.schedule_effect);
  const extent = Math.max(1,...effectTeams.map(team => Math.abs(team.schedule_effect)));
  const schedule = effectTeams.map(team => {
    const effect = team.schedule_effect;
    const size = Math.abs(effect) / extent * 50;
    return `<div class="weekly-schedule-row"><strong class="weekly-name">${h(team.name)}</strong><span class="weekly-chart-bar centered" aria-hidden="true"><i class="${effect>=0?'positive-effect':''}" style="left:${effect<0?50-size:50}%;width:${size}%"></i></span><span>${effect>0?'+':''}${number(effect,2)}</span></div>`;
  }).join('');
  const recap = weeklyRecapTakes(issue,teams,faceplant,scoringLeader).map(({game,margin,title,take,superlative}) => {
    const first = game.a_points>=game.b_points ? [game.a,game.a_points] : [game.b,game.b_points];
    const second = game.a_points>=game.b_points ? [game.b,game.b_points] : [game.a,game.a_points];
    return `<article class="weekly-card"><div class="weekly-card-head"><p class="weekly-kicker"${superlative?' data-weekly-superlative':''}>${h(title)}</p><span class="weekly-final-tag">${margin?`FINAL · +${number(margin,2)}`:'FINAL · TIE'}</span></div><div class="weekly-final"><strong>${name(first[0])}</strong><b>${number(first[1],2)}</b><strong>${name(second[0])}</strong><b>${number(second[1],2)}</b></div><p class="weekly-recap-take">${h(take)}</p></article>`;
  }).join('');
  const allScoring = issue.matchups.flatMap(game => [game.a_scoring,game.b_scoring]).filter(Boolean);
  const scoringLimit = Math.max(250,...allScoring.map(side => Math.ceil((side.mean+3*side.stddev)/50)*50));
  const smallestGap = Math.min(...issue.matchups.filter(game=>game.a_scoring&&game.b_scoring)
    .map(game=>Math.abs(game.a_scoring.mean-game.b_scoring.mean)));
  const actualWins = team => team.record[0]+.5*team.record[2];
  const topRecord = issue.missing_weeks.length ? null : Math.max(...issue.teams.filter(team=>team.record).map(actualWins));
  const games = issue.matchups.map((game,index) => {
    const [a,b] = [game.a_scoring,game.b_scoring];
    const curves = weeklyScoringCurves(a,b,scoringLimit,teams.get(game.a).name,teams.get(game.b).name);
    const {a_win_estimate:aWin,b_win_estimate:bWin,tie_estimate:tie} = game;
    const winBar = Number.isFinite(aWin) && Number.isFinite(bWin)
      ? `<div class="weekly-win-bar" aria-hidden="true"><i style="width:${aWin*100}%"></i><i style="width:${bWin*100}%"></i></div><div class="weekly-win-labels"><span>${reportPct(aWin,0)} win</span><span>${tie>=.005?`Tie ${reportPct(tie,0)}`:'Pregame estimate'}</span><span>${reportPct(bWin,0)} win</span></div>`
      : '';
    const side = (id, scoring) => {
      const team = teams.get(id);
      return `<div><h4>${name(id)}</h4><p>${team.rank!=null?`#${team.rank} · `:''}${record(team)}</p><b class="weekly-score">${number(scoring?.mean)}</b>${scoring?`<p>${number(scoring.low,0)}–${number(scoring.high,0)} points</p>`:''}</div>`;
    };
    const take = weeklyMatchupTake(game,teams,index,strongestProjection?.preview_mean,smallestGap,topRecord);
    return `<article class="weekly-card"><p class="weekly-kicker">${take.title}</p><div class="weekly-game">${side(game.a,a)}<span>vs</span>${side(game.b,b)}</div>${winBar}${curves}${take.names?`<p class="weekly-matchup-note">${h(take.names)}</p>`:''}${take.detail?`<p class="weekly-matchup-detail">${h(withLine(take.detail,take.cue,game.a+game.b))}</p>`:''}</article>`;
  });
  const matchups = weeklyPageGroups(games,2).map((group,index) =>
    `<section class="weekly-section" data-weekly-section="Matchup intelligence"><p class="weekly-kicker">Matchup intelligence</p><h3>${['The games to watch','The middle of the slate','Favorites on notice'][index]||'More matchups'}</h3><p class="weekly-note">${['What the numbers say about the teams at the front.','A small edge can still matter in the playoff race.','A big projection comes with plenty of ways to lose.'][index]||''}</p><div class="weekly-game-list">${group.join('')}</div><p class="weekly-chart-source">Scoring estimates from the saved forecast. Listed players aren’t confirmed starters.</p></section>`).join('');
  const left = issue.regular_season_left;
  const thanksgiving = 22+(4-new Date(Date.UTC(published.getUTCFullYear(),10,22)).getUTCDay()+7)%7;
  const holidayPreview = issue.preview_week && published.getUTCMonth()===10 &&
      published.getUTCDate()>=thanksgiving-5 && published.getUTCDate()<=thanksgiving;
  const lead = holidayPreview ? 'The Thanksgiving Reckoning' : left === 0 ? 'The regular season, in the books' : left > 0 && left <= 3 ? 'The playoff race tightens' : 'The week ahead';
  const completeOdds = issue.teams.length && issue.teams.every(team=>team.playoff_odds!=null);
  const strong = completeOdds ? issue.teams.filter(team=>team.playoff_odds>=.9).length : null;
  const bubble = completeOdds ? issue.teams.filter(team=>team.playoff_odds>=.2&&team.playoff_odds<=.8)
    .sort((a,b)=>b.playoff_odds-a.playoff_odds) : [];
  const raceTake = completeOdds && strong>0 && issue.playoff_spots
    ? `${strong} teams sit at 90% or better for ${issue.playoff_spots} spots.${bubble.length>=2?` ${bubble[0].name} is at ${pct(bubble[0].playoff_odds)}. ${bubble[1].name} is right behind at ${pct(bubble[1].playoff_odds)}.`:''}` : '';
  const helped = effectTeams[0];
  const squeezed = bubble.filter(team=>team.schedule_effect<0).sort((a,b)=>a.schedule_effect-b.schedule_effect)[0];
  const missingOutlook = issue.teams.some(team=>team.expected_wins==null || team.playoff_odds==null ||
    team.title_odds==null || (showByes && team.bye_odds==null));
  const raceNote = [
    issue.teams.some(team=>team.playoff_odds!=null || team.bye_odds!=null || team.title_odds!=null)
      ? 'Odds can round to 0% or 100%. Official clinching and elimination follow league results.' : '',
    missingOutlook ? 'A dash means the estimate is unavailable.' : '',
  ].filter(Boolean).join(' ');
  const scheduleTake = helped?.schedule_effect>0 && squeezed
    ? `${helped.name} has ${actualWins(helped)} wins against ${number(actualWins(helped)-helped.schedule_effect,2)} by all-play. ${squeezed.name} has ${actualWins(squeezed)} against ${number(actualWins(squeezed)-squeezed.schedule_effect,2)}. Same standings page, very different weeks.` : '';
  return `<article class="weekly-edition" data-weekly-date="${h(date)}" data-weekly-issue="${issue.season} · ${week}"><header class="weekly-cover"><p class="weekly-kicker">${issue.season} / ${week} / ${issue.preview_week?'Preview':'Review'}</p><h2>THE FSFFL<br>WEEKLY</h2><h3>${lead}</h3><p class="weekly-date">${h(issue.league)} · ${date}</p><button class="weekly-print" type="button" data-print-weekly>Print or save PDF</button></header>
    <section class="weekly-section weekly-lead" data-weekly-section="The lead"><h3>The lead</h3>${left>0?`<p class="weekly-intro">${left} regular-season ${left===1?'week remains':'weeks remain'}.${left<=3&&completeOdds?' The front of the field is taking shape. The bubble is getting uncomfortable.':''}</p>`:''}<div class="weekly-stories">${stories.map(([tag,title,body])=>`<div class="weekly-story"><span class="weekly-kicker">${h(tag)}</span><p><strong>${h(title)}</strong><br>${h(body)}</p></div>`).join('')}</div><p class="weekly-kicker">The order · Power / 100</p><div class="weekly-order" style="--weekly-order-rows:${Math.max(1,Math.ceil(issue.teams.length/2))}">${order}</div>${ranked.length?'':'<p class="weekly-note">Power rankings need a full set of weekly projections and completed results.</p>'}<p class="weekly-chart-source">Inside · ${issue.teams.length} team profiles · playoff pulse${issue.recap_week?` · Week ${issue.recap_week} recap`:''}${issue.matchups.length?` · ${issue.matchups.length} matchup previews`:''}</p></section>
    ${profilePages}
    <section class="weekly-section" data-weekly-section="The race"><p class="weekly-kicker">The race</p><h3>Playoff pulse</h3>${raceTake?`<p>${h(raceTake)}</p>`:''}<table class="weekly-pulse" aria-label="Playoff pulse"><thead><tr><th scope="col">Team<span class="weekly-pulse-compact-record">Record</span></th><th scope="col" class="weekly-pulse-number weekly-pulse-record">Record</th><th scope="col" class="weekly-pulse-number" aria-label="Projected final regular-season wins">Proj. wins</th><th scope="col" class="weekly-pulse-number weekly-pulse-playoff">Playoff</th>${showByes?'<th scope="col" class="weekly-pulse-number">Bye</th>':''}<th scope="col" class="weekly-pulse-number">Title</th></tr></thead><tbody>${race}</tbody></table>${raceNote?`<p class="weekly-note">${raceNote}</p>`:''}<h4 class="weekly-subhead">The schedule effect</h4><p class="weekly-note">Actual head-to-head wins versus how often the scoring would have beaten a random opponent. Ties count as half a win.</p>${schedule||'<p class="weekly-note">No complete scored weeks.</p>'}${scheduleTake?`<p class="weekly-chart-source">${h(scheduleTake)}</p>`:''}</section>
    <section class="weekly-section" data-weekly-section="The recap"><p class="weekly-kicker">${issue.recap_week?`Week ${issue.recap_week} recap`:'Recap'}</p><h3>The week that was</h3><div class="weekly-recap-list">${recap||'<p>A complete final-score slate is unavailable.</p>'}</div></section>
    ${matchups||'<section class="weekly-section"><h3>Upcoming matchups</h3><p>No unplayed regular-season slate is available.</p></section>'}</article>`;
}

function printWeeklyReport(article) {
  const sheet = window.open('', '_blank');
  if (!sheet) return;
  sheet.opener = null;
  const doc = sheet.document;
  doc.title = `The FSFFL Weekly · ${article.dataset.weeklyIssue}`;
  doc.body.className = 'weekly-print-sheet';
  const style = doc.createElement('style');
  style.textContent = weeklyReportStyle;
  doc.head.append(style);
  const copy = article.cloneNode(true);
  copy.querySelector('[data-print-weekly]')?.remove();
  const cover = copy.querySelector('.weekly-cover');
  const sections = [...copy.querySelectorAll(':scope > section')];
  const rail = (className, left, right) => {
    const row = doc.createElement('div');
    row.className = className;
    for (const text of [left,right]) {
      const span = doc.createElement('span');
      span.textContent = text;
      row.append(span);
    }
    return row;
  };
  copy.replaceChildren(...sections.map((section,index)=>{
    const page = doc.createElement('div');
    page.className = 'weekly-page';
    const label = section.dataset.weeklySection || section.querySelector('.weekly-kicker')?.textContent || 'The Weekly';
    if (index===0) page.append(cover);
    else page.append(rail('weekly-running-head','The FSFFL Weekly',copy.dataset.weeklyDate));
    page.append(section,rail('weekly-running-foot',`The FSFFL Weekly / ${copy.dataset.weeklyIssue}`,
      `${label} / ${String(index+1).padStart(2,'0')}`));
    return page;
  }));
  doc.body.append(copy);
  sheet.focus();
  void Promise.allSettled([...copy.querySelectorAll('img')].map(image=>image.decode()))
    .then(()=>{if(!sheet.closed)sheet.print()});
}

window.fsfflWeeklyReportMarkup = weeklyReportMarkup;
const weeklyReportStyles = document.createElement('style');
weeklyReportStyles.textContent = weeklyReportStyle;
document.head.append(weeklyReportStyles);
