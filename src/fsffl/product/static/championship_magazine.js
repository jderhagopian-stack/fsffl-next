(() => {
  const esc = reportEsc;
  const points = value => reportNum(value, 2);
  const date = value => new Date(value+'T00:00:00Z').toLocaleDateString('en-US', {
    month:'short', day:'numeric', year:'numeric', timeZone:'UTC',
  });
  const route = {trade:'Trade', waiver:'Waivers', free_agent:'Free agent'};
  let stylesheet;

  function loadStyle() {
    stylesheet ??= Promise.all(['report_charts','championship_magazine'].map(asset=>
      fetch(`/static/${asset}.css`).then(response=>{
        if (!response.ok) throw new Error('The magazine layout could not load.');
        return response.text();
      })
    )).then(styles=>styles.join('\n')).catch(error=>{stylesheet=null;throw error});
    return stylesheet;
  }

  function playerLink(row) {
    if (row.name.startsWith('Archived player ')) return esc(row.name);
    return `<a href="#championship-lineup" data-champ-player="${esc(row.id)}">${esc(row.name)}</a>`;
  }

  function story(row) {
    return row ? `<div class="cm-story"><h3>${esc(row.headline)}</h3><p>${esc(row.body)}</p></div>` : '';
  }

  function receipt(row) {
    return `<div class="cm-terms"><div><strong>Received</strong><ul>${row.incoming.map(name=>`<li>${esc(name)}</li>`).join('')||'<li>No recorded assets</li>'}</ul></div>
      <div><strong>Sent</strong><ul>${row.outgoing.map(name=>`<li>${esc(name)}</li>`).join('')||'<li>No recorded assets</li>'}</ul></div></div>`;
  }

  function seasonChart(weekly, playoffs) {
    const championGames = playoffs.filter(game=>game.championPlayed);
    const rows = weekly.map(row=>({label:`Week ${row.week}`,shortLabel:`W${row.week}`,
      values:{champion:row.points,opponent:row.opposingPoints}}));
    if (championGames.length) {
      const finished = new Map(championGames.map(game=>[game.week,game]));
      for (let week=weekly.at(-1).week+1; week<=championGames.at(-1).week; week++) {
        const game = finished.get(week);
        rows.push({label:game?`Week ${week}`:`Week ${week} · no game`,shortLabel:`W${week}`,values:game?{
          postseason:game.winner===game.left?game.leftPoints:game.rightPoints,
          opponent:game.winner===game.left?game.rightPoints:game.leftPoints,
        }:{}});
      }
    }
    return window.fsfflReportCharts.lineChart({
      title:'Weekly scoring · points',
      series:[{key:'champion',label:'Champion',tone:'dark'},{key:'opponent',label:'Opponent',tone:'light'},
        {key:'postseason',label:'Champion in playoffs',tone:'tie'}],
      rows,
    });
  }

  function chapter(id, label, title, content) {
    return {id,label,title,content};
  }

  function timelineChart(rows) {
    const values = rows.map(row=>{
      const [wins,losses,ties=0] = row.record.split('–').map(Number);
      return {label:row.year,detail:row.record,
        note:row.finish??(row.title?'Champion':'Finish unverified'),values:{wins,losses,ties},games:row.games??wins+losses+ties};
    });
    const series = [{key:'wins',label:'Wins',tone:'dark'},{key:'losses',label:'Losses',tone:'light'}];
    if (values.some(row=>row.values.ties>0)) series.push({key:'ties',label:'Ties',tone:'tie'});
    const chart = window.fsfflReportCharts.stackedBars({title:'Regular-season record',rows:values,series,
      maximum:Math.max(1,...values.map(row=>row.games)),unit:'games'});
    const reconstructed = rows.filter(row=>row.finishBasis==='standings_and_opening_scores');
    return chart + (reconstructed.length?`<p class="cm-note">The ${reconstructed.map(row=>row.year).join(' and ')} finishes come from final standings and matching opening-round scores.</p>`:'');
  }

  function continuityChapter(data, issue) {
    const common = data.returningStarters;
    return chapter('championship-core','The holdovers','The few who stayed',
      `${story(issue.stories.continuity)}
        <div class="cm-split-stat"><div><b>${data.retained.length} of ${data.previousSize}</b><p>players on both title-week rosters</p></div>
        <div><b>${common.length}</b><p>starters in both finals</p></div></div>
        <h3>Who was still there</h3><ul class="cm-name-list">${data.retained.map(name=>`<li>${esc(name)}</li>`).join('')}</ul>
        ${common.length?window.fsfflReportCharts.heatmap({
          title:'What the returning starters scored',rowHeading:'Player',columns:[data.year,issue.season],
          rows:common.map(row=>({link:playerLink(row),values:[row.before,row.after]})),
          totals:['before','after'].map(field=>common.reduce((sum,row)=>sum+row[field],0)),
          key:'Darker green marks more points. Both finals use the same scale.',
        }):''}`);

  }

  function capitalChapter(capital, issue) {
    const first = capital.roundFlows.find(row=>row.round===1);
    const later = capital.roundFlows.filter(row=>[2,3].includes(row.round));
    const laterNet = later.reduce((sum,row)=>sum+row.received-row.sent,0);
    const dateRange = `${capital.firstYear}–${String(capital.lastYear).slice(-2)}`;
    const signed = value => value===0?'0':value>0?`+${value}`:`−${Math.abs(value)}`;
    const headline = first && first.received===first.sent && laterNet<0
      ? 'Even on firsts. The middle rounds paid.' : 'The bill for the ring';
    return chapter('championship-capital','Capital allocation',headline,
      `<div class="cm-capital-verdict">
        ${first?`<div><b>${signed(first.received-first.sent)}</b><span>Net firsts</span></div>`:''}
        ${later.length?`<div><b>${signed(laterNet)}</b><span>Net seconds and thirds</span></div>`:''}
        <p>${capital.trades} trades before championship week · ${dateRange} draft classes</p></div>
        ${window.fsfflReportCharts.mirroredBars({title:'Pick movement by round',leftLabel:'Received',rightLabel:'Sent',
          rows:capital.roundFlows.map(row=>({label:`Round ${row.round}`,left:row.received,right:row.sent})),
        })}
        ${issue.investments?.length?`<div class="cm-investment"><h3>What the biggest packages cost</h3>
        ${issue.investments.map(row=>`<div class="cm-investment-card"><div class="cm-investment-summary"><div>
          <small>${row.year}</small><b>${esc(row.name)}</b></div><span>
          ${Object.entries(row.rounds).map(([round,count])=>`${count} × Round ${round}`).join(' · ')}
          ${row.playersSent?` · ${row.playersSent} player${row.playersSent!==1?'s':''}`:''}</span></div>
          <details><summary>Full trade terms</summary>${receipt({incoming:row.received,outgoing:row.sent})}</details></div>`).join('')}</div>`:''}
        <p class="cm-note">These are transfers across the listed classes. Different picks can cancel in the net count.</p>`);
  }

  function resetChapter(lineage, featured) {
    const pick = `${lineage.origin}’s ${lineage.year} Round ${lineage.round}`;
    const differentLabel = lineage.originAtAcquisition && lineage.originAtAcquisition!==lineage.origin;
    const playoff = featured.postseason || [];
    const payoff = featured.finalPayoff;
    const contributors = payoff?.players ?? [];
    const names = contributors.length>2 ? `${contributors.slice(0,-1).join(', ')} and ${contributors.at(-1)}` : contributors.join(' and ');
    return chapter('championship-reset','The reset',lineage.round===1?'Two trades. One first.':'Two trades. One pick.',
      `<figure class="cm-deal-diagram" aria-label="The same pick connects both trades">
        <div class="cm-deal-start"><small>${date(lineage.date)} · First trade</small><h3>Sent ${esc(lineage.originalTerms.outgoing.join(' + '))}</h3></div>
        <div class="cm-deal-branch">
          <div class="cm-deal-kept"><small>Players acquired</small><strong>${esc(lineage.players.join(' + '))}</strong></div>
          <div class="cm-deal-pick"><small>Pick acquired</small><strong>${esc(pick)}</strong>
          ${differentLabel?`<span>${esc(lineage.originAtAcquisition)} on the earlier receipt</span>`:''}</div></div>
        <div class="cm-deal-out"><small>${date(featured.date)} · That pick went out</small>
          <h3>The package brought back ${playerLink(featured.player)}</h3></div>
        ${payoff?`<div class="cm-deal-payoff"><b>${points(payoff.points)}</b>
          <span>${esc(names)} combined in the final${payoff.share!=null?` · ${percent(payoff.share)} of the championship score`:''}</span></div>`
        :playoff.length?`<div class="cm-deal-payoff"><b>${points(playoff.reduce((sum,row)=>sum+row.points,0))}</b>
          <span>${esc(featured.player.name)}’s points across ${playoff.length} playoff start${playoff.length===1?'':'s'}</span></div>`:''}
      </figure>
      <div class="cm-trade-pair">
        <section><p class="cm-kicker">First receipt</p>${receipt(lineage.originalTerms)}</section>
        <section><p class="cm-kicker">Second receipt</p>${receipt(featured)}</section>
      </div>
      <p class="cm-spread-note"><a href="#championship-trade">See how the new lineup scored.</a></p>`);
  }

  function runwayChapter(issue) {
    const runway = issue.runway;
    if (!runway) return issue.stories.closing ? chapter('championship-runway','The next run',
      'What the roster can carry forward',story(issue.stories.closing)) : null;
    const starters = (label, rows) => `<section><h3>${esc(label)}</h3><ul class="cm-depth-list">${rows.map(row=>
      `<li><div>${playerLink(row)}<small>${esc(row.position)} · age ${row.age}</small></div><b>${points(row.points)}</b></li>`
    ).join('')}</ul></section>`;
    const bench = runway.benchBacks ?? [];
    const otherBacks = runway.otherStartingBacks ?? [];
    const remainingBack = otherBacks.length===1 ? otherBacks[0] : null;
    return chapter('championship-runway','The next run','What the roster can carry forward',
      `${story(issue.stories.runway || issue.stories.closing)}
      <div class="cm-runway-pair">
        ${starters('Young starters',runway.young)}
        ${starters('Veteran running backs',runway.veteranBacks)}
      </div>
      ${bench.length?`<section class="cm-bench-backs"><h3>Who else was in the backfield?</h3>
      ${remainingBack?`<p>${playerLink(remainingBack)} was already in the starting lineup and scored ${points(remainingBack.points)}. Here’s who was behind that lineup in Week ${issue.evidenceThroughWeek}.</p>`:''}
      <h4>Title-week bench</h4>
      <ul class="cm-depth-list">${bench.map(row=>`<li><div>${playerLink(row)}<small>${esc(row.status||'NFL status unavailable')}</small></div><b>${points(row.points)}</b></li>`).join('')}</ul>
      </section>`:''}
      <p class="cm-note">Points are from the final week. Ages are as of ${date(runway.asOf)}.
      ${runway.coverage < runway.starters?` Verified ages for ${runway.coverage} of ${runway.starters} starters.`:''}</p>`);
  }

  function buildTimeline(issue) {
    const receipts = new Map(issue.receipts.map(item=>[item.id,item]));
    const shortAsset = asset => {
      const pick = asset.match(/ · (\d{4}) Round (\d+)$/);
      if (pick) return `${pick[1]} round ${pick[2]} pick`;
      return /^Archived player \d+$/.test(asset) ? 'one unidentified player' : asset;
    };
    return `<div class="cm-build-timeline">${issue.chronology.map(row=>{
      const terms = receipts.get(row.receipt);
      const extra = terms?.incoming.filter(asset=>!row.players.some(p=>p.name===asset)) || [];
      const lines = [];
      if (terms?.outgoing.length) lines.push('Sent ' + terms.outgoing.map(shortAsset).join(', ') + '.');
      if (extra.length) lines.push('Also received ' + extra.map(shortAsset).join(', ') + '.');
      return `<div><span>${date(row.date)}</span><strong>${row.players.map(playerLink).join(' · ')}</strong>
        <small>${esc(route[row.route])}${row.receipt?`<a class="cm-terms-link" href="#cm-${esc(row.receipt)}"> · See terms</a>`:''}
        ${lines.length?`<b class="cm-print-context">${esc(lines.join(' '))}</b>`:''}</small></div>`;
    }).join('')}</div>`;
  }

  function finalistTable(rows) {
    if (!rows?.length) return '';
    return `<table class="cm-lineup"><caption>How the finalists got there</caption><thead><tr><th scope="col">Team</th>
        <th scope="col">Record</th><th scope="col">Season pts</th><th scope="col">All-play wins</th></tr></thead>
      <tbody>${rows.map(row=>`<tr><th scope="row">${esc(row.name)}</th><td>${esc(row.record)}</td>
        <td>${points(row.points)}</td><td>${points(row.allPlay)}</td></tr>`).join('')}</tbody></table>`;
  }

  const percent = value => `${(100*value).toFixed(1)}%`;
  const shortPoints = value => Number(value).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});

  function metrics(items) {
    return `<dl class="cm-metrics">${items.map(([value,label])=>`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>`;
  }

  function firstTitle(issue) {
    const prior = issue.earlierTitle;
    if (!prior || !issue.continuity) return issue.continuity ? continuityChapter(issue.continuity,issue) : null;
    const detail = continuityChapter(issue.continuity,issue);
    const stats = metrics([[prior.record,'Record'],[shortPoints(prior.points),'Season points'],[percent(prior.allPlay),'All-play']]);
    return chapter(detail.id,`${prior.year} / The first ring`,prior.edge>0?'A champion in disguise':'The first title',
      `${stats}
      <p>${prior.edge>0?`The record hid the league’s top scoring team. The champs outscored ${esc(prior.nextTeam)} by ${points(prior.edge)}.`:
        'The regular-season record tells only part of the story.'}</p>
      ${prior.games.length?`<div class="cm-first-scores"><h3>Recorded postseason scores</h3>${prior.games.map(game=>
         `<div><small>Week ${game.week} · ${esc(game.opponent)}</small><b>${points(game.points)}–${points(game.opponentPoints)}</b></div>`).join('')}</div>`:''}
      ${detail.content}`);
  }

  function reloadChapter(issue) {
    const lineage = issue.featured?.lineage;
    if (!lineage?.originalTerms) return null;
    const year = Number(lineage.date.slice(0,4));
    const season = issue.timeline.find(row=>row.year===year);
    const prior = issue.timeline.find(row=>row.year===year-1);
    if (!prior || !season || season.points>=prior.points) return null;
    const laterStarters = lineage.players.filter(name=>issue.starters.some(row=>row.name===name)).map(esc);
    return chapter('championship-reload',`${season.year} / The reload`,'The year between rings',
      `${metrics([[season.record,'Record'],[`−${points(prior.points-season.points)}`,'Points vs. the year before']])}
       <p>After the prior season, scoring for ${esc(issue.champion)} fell from ${shortPoints(prior.points)} to ${shortPoints(season.points)}. The roster was already changing.</p>
       <div class="cm-reload-receipt"><h3>The pivot · ${date(lineage.date)}</h3>${receipt(lineage.originalTerms)}</div>
       <p>${laterStarters.length?`${laterStarters.join(' and ')} made the next title lineup. `:''}The deal also gave the owner a first to put toward a deadline upgrade.
       <a href="#championship-reset">Follow the pick to the next deal.</a></p>`);
  }

  function engineChapter(issue) {
    const featured = issue.featured;
    if (!issue.contributions?.length) return null;
    const rows = issue.contributions.filter(row=>row.regular>=0&&row.playoffs>=0).slice(0,11);
    if (!rows.length) return null;
    const maximum = Math.max(...rows.map(row=>row.regular+row.playoffs),1);
    return chapter('championship-trade','The engine room','Stars and supporting cast',
      `<p>Points counted only when each player started for the champion. The second color shows what they delivered in the playoffs.</p>
        ${window.fsfflReportCharts.stackedBars({title:'Points in the fantasy starting lineup',maximum,unit:'points',
          series:[{key:'regular',label:'Regular season',tone:'dark'},{key:'playoffs',label:'Playoffs',tone:'tie'}],
          rows:rows.map(row=>({label:row.name,note:points(row.regular+row.playoffs),values:row})),
        })}
        ${story(issue.stories.featured)}
        ${featured?`<div class="cm-receipts"><details id="cm-${esc(featured.id)}"><summary>Featured trade receipt</summary>${receipt(featured)}</details></div>
        <p><a href="#championship-reset">See how the two trades connect.</a></p>`:''}`);
  }

  function finalChapter(issue) {
    const entries = issue.finalComparison ?? [];
    if (!entries.length) return null;
    return chapter('championship-final',`Week ${issue.evidenceThroughWeek} / The final`,
      issue.margin>=30?'A championship rout':'Championship Sunday',
      `${metrics([[points(issue.winningPoints),issue.champion],[points(issue.losingPoints),issue.runnerUp]])}
       <div class="cm-box-score"><div class="cm-box-head"><b>Champion</b><b>Runner-up</b></div>
        ${entries.map(row=>`<div class="cm-box-row"><span>${row.left?playerLink(row.left):'—'}</span>
         <b>${points(row.left?.points)}</b><small>${esc(row.slot?.replace('SUPER_FLEX','SF')||'')}</small>
         <b>${points(row.right?.points)}</b><span>${row.right?playerLink(row.right):'—'}</span></div>`).join('')}</div>
       ${story(issue.stories.finalScoring)}`);
  }

  function perspectiveChapter(issue) {
    const editions = issue.leagueChampions ?? [];
    if (editions.length<2) return null;
    const current = editions.at(-1);
    const scoring = [...editions].sort((a,b)=>b.points-a.points)[0];
    const allPlay = [...editions].sort((a,b)=>b.allPlay-a.allPlay)[0];
    return chapter('championship-history','The champions in context','Where greatness ranks',
      `<p>Regular-season record, scoring and all-play compare different parts of a title run.</p>
       <div class="cm-title-cards">${editions.map(row=>`<article>
         <h3><small>${row.year}</small> ${esc(row.name)}</h3>${metrics([[row.record,'Record'],[shortPoints(row.points),'Points'],
         [percent(row.allPlay),'All-play'],[row.margin==null?'—':`+${points(row.margin)}`,'Title-week margin']])}</article>`).join('')}</div>
       ${scoring.year!==current.year && allPlay.year===current.year?
         `<p>${esc(scoring.name)} scored ${points(scoring.points-current.points)} more in ${scoring.year}. The ${current.year} champion had the best all-play rate of the editions shown.</p>`:''}
       <p class="cm-note">Title-week margins use the declared champion’s recorded opponent that week. Only verified bracket links show advancement.</p>`);
  }

  function bracketSpread(issue) {
    const games = issue.playoffs;
    const weeks = [...new Set(games.map(game=>game.week))];
    const final = games.at(-1);
    const byId = new Map(games.map(game=>[game.game, game]));
    const nodes = [], edges = [];
    const seen = new Set();
    const byes = new Set(issue.byes);
    let lanes = 0;
    function walk(game) {
      if (!game || seen.has(game.game)) throw new Error('Invalid playoff edge');
      seen.add(game.game);
      const col = weeks.indexOf(game.week);
      const inputs = [['leftFrom','left'],['rightFrom','right']].flatMap(([field,team])=>{
        const parent = game[field];
        if (parent!=null) {
          const previous = byId.get(parent);
          if (!previous || weeks.indexOf(previous.week)!==col-1 || previous.winner!==game[team])
            throw new Error('Playoff edge disagrees with recorded winner');
          return [walk(previous)];
        }
        if (col===1 && byes.has(game[team])) {
          const bye = {game:`bye-${game.game}-${team}`,col:0,lane:lanes++,winner:game[team],bye:true};
          nodes.push(bye);
          return [bye];
        }
        return [];
      });
      const lane = inputs.length ? (inputs[0].lane+inputs.at(-1).lane)/2 : lanes++;
      const node = {...game,col,lane};
      nodes.push(node);
      inputs.forEach(source=>edges.push({source,destination:node}));
      return node;
    }
    try {
      if (byId.size!==games.length || games.some(game=>game.game==null)) return '';
      walk(final);
      if (seen.size!==games.length) return '';
    } catch {
      return '';
    }
    const heightAt = node => 100*(node.lane+.5)/lanes;
    const active = node => node.winner===issue.champion;
    const teamLine = (game,side) => {
      const label = esc(game[side]);
      const parent = game[`${side}From`];
      return `<div class="${game.winner===game[side]?'winner':''}"><span>${parent!=null?
        `<a href="#cm-game-${parent}" aria-label="${label} · previous game">${label}</a>`:label}</span>
        <b>${points(game[`${side}Points`])}</b></div>`;
    };
    const round = (week,index) => week===final.week?'Championship':`Round ${index+1}`;
    const labels = weeks.map((week,index)=>`<div><b>${round(week,index)}</b><small>Week ${week}</small></div>`).join('');
    const championNodes = nodes.filter(active).sort((a,b)=>a.col-b.col);
    return `<div class="cm-champion-path" aria-label="Champion’s path">${championNodes.map(node=>
       `<div><small>Week ${node.bye?weeks[0]:node.week}</small><strong>${node.bye?'Bye':points(node.winner===node.left?node.leftPoints:node.rightPoints)}</strong>
        <span>${node.bye?'Advanced to next round':`Beat ${esc(node.winner===node.left?node.right:node.left)}`}</span></div>`).join('')}</div>
      <div class="cm-bracket" style="--rounds:${weeks.length};--lanes:${lanes}">
        <div class="cm-bracket-labels">${labels}</div>
        <div class="cm-bracket-plot">
        ${edges.map(({source,destination})=>`<div aria-hidden="true" data-from="${esc(source.game)}" data-to="${esc(destination.game)}"
          class="cm-bracket-edge${active(source)?' cm-path-edge':''}"
          style="--next:${100*(source.col+1)/weeks.length}%;--start:${heightAt(source)}%;--end:${heightAt(destination)}%;
          --upper:${Math.min(heightAt(source),heightAt(destination))}%;--span:${Math.abs(heightAt(source)-heightAt(destination))}%"><i></i></div>`).join('')}
        ${weeks.map((week,col)=>`<section class="cm-bracket-column"><h3>${round(week,col)} <small>Week ${week}</small></h3>
          ${nodes.filter(node=>node.col===col).sort((a,b)=>a.lane-b.lane).map(node=>`
            <div ${node.bye?'':`id="cm-game-${node.game}"`} class="cm-game cm-bracket-node${active(node)?' cm-champion-game':''}"
              style="--x:${100*col/weeks.length}%;--y:${heightAt(node)}%">
              ${node.bye?`<div><span>${esc(node.winner)}</span><b>BYE</b></div>`:`${teamLine(node,'left')}${teamLine(node,'right')}`}
            </div>`).join('')}</section>`).join('')}
        </div></div>`;
  }

  function magazine(issue, archived) {
    const final = issue.playoffs.at(-1);
    const featured = issue.featured;
    const weeks = [...new Set(issue.playoffs.map(game=>game.week))];
    const chapters = [
      chapter('championship-lead','The lead',issue.continuity?'Two titles. A rebuilt roster.':'How the run took shape',
        `${story(issue.stories.lead || issue.stories.turnaround)}${timelineChart(issue.timeline)}${story(issue.stories.season)}`),
    ];
    const first = firstTitle(issue), reload = reloadChapter(issue);
    if (first) chapters.push(first);
    if (reload) chapters.push(reload);
    if (issue.chronology?.length) chapters.push(chapter('championship-build','The build','When the starters arrived',buildTimeline(issue)));
    if (featured?.lineage?.originalTerms) chapters.push(resetChapter(featured.lineage,featured));
    chapters.push(chapter('championship-lineup','The starting lineup','The lineup that won it',
      `${story(issue.stories.lineupChange || issue.stories.build)}
      ${issue.starters.length?`<div class="cm-starter-cards">${issue.starters.map(row=>{
        const slot = issue.finalComparison?.find(item=>item.left?.id===row.id)?.slot;
        return `<div><small>${esc(slot?.replace('SUPER_FLEX','SF')||'Starter')}</small>
          <h3>${playerLink(row)}</h3><b>${points(row.points)}</b>
          <p>${row.receipt?`<a href="#cm-${esc(row.receipt)}">${route[row.route]}</a>`:esc(route[row.route]||'Acquisition unverified')}
          ${row.joined?` · ${date(row.joined)}`:''}</p></div>`;
      }).join('')}</div>`:'<p>The final score is verified. The individual starter lines are incomplete.</p>'}
      ${!issue.finalComparison?.length?story(issue.stories.finalScoring):''}
      ${!issue.hasAcquisitionHistory?'<p>The archived moves are incomplete, so how players arrived is left open.</p>':''}
      <div class="cm-receipts">${issue.receipts.filter(row=>row.id!==featured?.id).map(row=>`
        <details id="cm-${esc(row.id)}"><summary>Trade receipt · ${date(row.date)}</summary>${receipt(row)}</details>`).join('')}</div>`));
    if (issue.capital?.roundFlows.length) chapters.push(capitalChapter(issue.capital,issue));
    chapters.push(chapter('championship-season','The season','The scores behind the streak',
      `${metrics([[issue.record,'Record'],[reportNum(issue.points/issue.weekly.length),'Points per game'],
      [percent(issue.allPlay/issue.weekly.length),'All-play']])}
      <p>Against the entire league each week, those scores were worth ${points(issue.allPlay)} wins. In the actual schedule, the champion won ${issue.weekly.filter(row=>row.won).length}.</p>
      ${story(issue.stories.seasonRun)}
      ${seasonChart(issue.weekly,issue.playoffs)}
      <div class="cm-week-receipts">${issue.weekly.map(row=>`<details id="cm-week-${row.week}"><summary>Week ${row.week}</summary><p>
      ${esc(row.opponent)} · ${row.won?'Win':row.tied?'Tie':'Loss'} ${points(row.points)}–${points(row.opposingPoints)}</p></details>`).join('')}</div>
      ${finalistTable(issue.finalists)}`));
    const engine = engineChapter(issue);
    if (engine) chapters.push(engine);
    else if (featured) chapters.push(chapter('championship-trade','The playoff payoff',`What ${featured.player.name} cost`,
      `${issue.stories.featured?story(issue.stories.featured):`<p>${playerLink(featured.player)} led the trade acquisitions in final-game scoring.</p>`}
      <div class="cm-season-cards">${featured.postseason.map(row=>`<div><span>Week ${row.week}</span><b>${points(row.points)}</b><small>Starter points</small></div>`).join('')}</div>
      <div id="cm-${esc(featured.id)}" class="cm-full-receipt"><h3>The full package</h3>${receipt(featured)}</div>
      ${featured.lineage?.originalTerms?'<p><a href="#championship-reset">Follow the first-round pick back to the earlier trade</a></p>':''}`));
    const bracket = bracketSpread(issue);
    const won = issue.playoffs.filter(game=>game.championPlayed);
    const playoffPoints = won.reduce((sum,game)=>sum+(game.winner===game.left?game.leftPoints:game.rightPoints),0);
    const margin = won.reduce((sum,game)=>sum+Math.abs(game.leftPoints-game.rightPoints),0);
    const headline = won.length===2 && won.every(game=>Math.abs(game.leftPoints-game.rightPoints)>=30)
      ? 'Two games. Two routs.' : 'The road to the title';
    chapters.push(chapter('championship-bracket','The playoffs',headline,
      `${metrics([[points(playoffPoints),'Playoff points'],[`+${points(margin)}`,'Combined margin']])}
      ${bracket||`<div class="cm-rounds">${weeks.map((week,index)=>`<div class="cm-round"><h3>${week===final.week?'Championship':`Round ${index+1}`}</h3>
        ${issue.playoffs.filter(game=>game.week===week).map(game=>`<div class="cm-game">
         <div><span>${esc(game.left)}</span><b>${points(game.leftPoints)}</b></div>
         <div><span>${esc(game.right)}</span><b>${points(game.rightPoints)}</b></div></div>`).join('')}</div>`).join('')}</div>`}
      ${story(issue.stories.rematch)}`));
    const box = finalChapter(issue), history = perspectiveChapter(issue);
    if (box) chapters.push(box);
    if (history) chapters.push(history);
    const runway = runwayChapter(issue);
    if (runway) chapters.push(runway);
    return `<div class="cm-actions"><button type="button" data-cm-back>Season archive</button><button type="button" data-cm-print>Print / Save PDF</button></div>
      <article class="cm-edition" aria-label="Anatomy of a Champion">
        <header class="cm-cover cm-sheet">
          <div class="cm-mast"><span>FSFFL NEXT ORIGINALS</span><span>${issue.season} CHAMPIONSHIP EDITION</span></div>
          <div class="cm-cover-title"><span class="cm-cover-trophy" aria-hidden="true"><i></i></span><p>${esc(issue.leagueName)}</p><h2>Anatomy of<br>a Champion</h2><h3>${esc(issue.champion)}</h3>
          <p class="cm-cover-thesis">${issue.continuity?'Two rings. One rebuilt roster.':'How the title roster came together.'}</p></div>
          ${featured?.finalPayoff?`<aside class="cm-cover-feature"><b>${points(featured.finalPayoff.points)}</b>
            <p>Finals points from ${esc(new Intl.ListFormat('en',{style:'long',type:'conjunction'}).format(featured.finalPayoff.players))}. Follow the trades that brought them together.</p></aside>`:''}
          <div class="cm-stats"><div><strong>${esc(issue.record)}</strong><small>Regular season</small></div>
          <div><strong>${issue.streak}</strong><small>Straight wins to close</small></div>
          <div><strong>+${points(issue.margin)}</strong><small>Final margin</small></div></div>
          <div class="cm-final-score"><p>THE CHAMPIONSHIP · WEEK ${final.week}</p>
          <div><a href="#championship-lineup">${esc(issue.champion)}</a><b>${points(issue.winningPoints)}</b></div>
          <div><a href="#championship-bracket">${esc(issue.runnerUp)}</a><b>${points(issue.losingPoints)}</b></div></div>
          ${archived?'':'<p class="cm-preview-flag">Preview · this edition has not been archived</p>'}
        </header>
        <nav class="cm-contents" aria-label="Magazine chapters">${chapters.map(item=>`<a href="#${item.id}">${esc(item.label)}</a>`).join('')}</nav>
        ${chapters.map((item,index)=>`<section id="${item.id}" class="cm-sheet cm-chapter${['championship-core','championship-reset','championship-season','championship-final','championship-runway'].includes(item.id)?' cm-night':''}">
          <div class="cm-running"><span>${issue.season} CHAMPIONSHIP EDITION</span><span>${String(index+2).padStart(2,'0')}</span></div>
          <p class="cm-kicker">${esc(item.label)}</p><h2>${esc(item.title)}</h2>
          ${item.content}
          <footer class="cm-folio"><span>Anatomy of a Champion</span><span>${esc(item.label)} / ${String(index+2).padStart(2,'0')}</span></footer>
        </section>`).join('')}
      </article>`;
  }

  function printMagazine(article, year) {
    document.querySelector('.cm-print-root')?.remove();
    const previousTitle = document.title;
    const sheet = document.createElement('div');
    sheet.className = 'cm-print-root';
    sheet.append(article.cloneNode(true));
    document.body.append(sheet);
    document.body.classList.add('cm-printing');
    document.title = `Anatomy of a Champion · ${year}`;
    window.addEventListener('afterprint', () => {
      sheet.remove();
      document.body.classList.remove('cm-printing');
      document.title = previousTitle;
    }, {once:true});
    window.print();
  }

  function scrollToChapter(link, article) {
    const target = article.querySelector(`[id="${CSS.escape(link.hash.slice(1))}"]`);
    if (!target) return;
    if (target.tagName === 'DETAILS') target.open = true;
    target.scrollIntoView({block:'start'});
    const focus = target.querySelector('summary, h2') ?? target;
    focus.setAttribute('tabindex','-1');
    focus.focus({preventScroll:true});
  }

  function home() {
    const panel = reportPanel();
    const current = Number(state.context?.season);
    const year = Number.isInteger(current) && current>=1920 ? current-1 : new Date().getFullYear()-1;
    panel.innerHTML = `${reportSwitcher()}<div class="report-title publication-title">
      <p class="eyebrow">Championship magazine</p><h2>Anatomy of a Champion</h2>
      <p class="lead">The season, the moves and the playoff performances behind the ring.</p>
      <form data-cm-form><label>Season <input name="year" type="number" min="${year-10}" max="${year+1}" value="${year}" required></label>
      <button type="submit">Open edition</button></form></div>`;
    wireReportSwitcher();
    panel.querySelector('[data-cm-form]').addEventListener('submit', event => {
      event.preventDefault();
      openEdition(Number(event.currentTarget.elements.year.value));
    });
  }

  async function openEdition(year) {
    const panel = reportPanel(), league = state.context?.league_id;
    renderReportMessage('Opening the championship edition…','Checking the season archive and playoff results.');
    const pending = document.createElement('span');
    panel.append(pending);
    const active = () => pending.isConnected && fsfflReportState.kind==='championship' && state.context?.league_id===league;
    try {
      const [result, css] = await Promise.all([api(`/api/reports/championship/${year}`,{method:'POST'}),loadStyle()]);
      if (!active()) return;
      panel.innerHTML = reportSwitcher() + magazine(result.edition,result.archived);
      const style = document.createElement('style');
      style.textContent = css;
      panel.prepend(style);
      wireReportSwitcher();
      const article = panel.querySelector('.cm-edition');
      window.fsfflAttachArchiveExhibits?.(panel,result,['fingerprint','rise']);
      panel.querySelector('[data-cm-back]').onclick = home;
      panel.querySelector('[data-cm-print]').onclick = () => printMagazine(article, year);
      article.addEventListener('click', event => {
        const player = event.target.closest('[data-champ-player]');
        if (player && window.fsfflPlayerIntelligence?.open) {
          event.preventDefault();
          window.fsfflPlayerIntelligence.open(player.dataset.champPlayer);
          return;
        }
        const chapter = event.target.closest('a[href^="#"]');
        if (chapter) {
          event.preventDefault();
          scrollToChapter(chapter, article);
        }
      });
    } catch (error) {
      if (!active()) return;
      renderReportMessage('Championship edition unavailable',error.message);
      const back = document.createElement('button');
      back.type = 'button';
      back.textContent = 'Choose a season';
      back.onclick = home;
      panel.append(back);
    }
  }

  window.fsfflChampionshipMagazine = {home};
})();
