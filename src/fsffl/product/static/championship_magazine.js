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

  function seasonChart(weekly) {
    return window.fsfflReportCharts.lineChart({
      title:'Weekly scoring · points',
      series:[{key:'champion',label:'Champion',tone:'dark'},{key:'opponent',label:'Opponent',tone:'light'}],
      rows:weekly.map(row=>({label:`Week ${row.week}`,shortLabel:`W${row.week}`,values:{champion:row.points,opponent:row.opposingPoints}})),
    });
  }

  function chapter(id, label, title, content) {
    return {id,label,title,content};
  }

  function timelineChart(rows) {
    const values = rows.map(row=>{
      const [wins,losses,ties=0] = row.record.split('–').map(Number);
      return {label:row.year,detail:row.record,
        note:row.title?'Champion':'',values:{wins,losses,ties},games:row.games??wins+losses+ties};
    });
    const series = [{key:'wins',label:'Wins',tone:'dark'},{key:'losses',label:'Losses',tone:'light'}];
    if (values.some(row=>row.values.ties>0)) series.push({key:'ties',label:'Ties',tone:'tie'});
    return window.fsfflReportCharts.stackedBars({title:'Regular-season record',rows:values,series,
      maximum:Math.max(1,...values.map(row=>row.games)),unit:'games'});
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
    return chapter('championship-capital','The bill','What the picks paid for',
      `${story(issue.stories.capital)}
        <div class="cm-split-stat"><div><b>${capital.trades}</b><p>completed trades before championship week</p></div>
        <div><b>${capital.firstYear}–${String(capital.lastYear).slice(-2)}</b><p>future classes tracked below</p></div></div>
        ${window.fsfflReportCharts.groupedBars({title:'Picks moved by round',
          series:[{key:'sent',label:'Sent',tone:'dark'},{key:'received',label:'Received',tone:'light'}],
          rows:capital.roundFlows.map(row=>({label:`Round ${row.round}`,
            values:{sent:row.sent,received:row.received}})),
        })}
        <p class="cm-note">Net movement counts every transfer. A first traded away and another first received can cancel on this page and still come from different teams.</p>`);
  }

  function resetChapter(lineage, featured) {
    const pick = `${lineage.origin}’s ${lineage.year} Round ${lineage.round}`;
    const differentLabel = lineage.originAtAcquisition && lineage.originAtAcquisition!==lineage.origin;
    return chapter('championship-reset','The reset','Two trades. One first.',
      `<div class="cm-signature">${window.fsfflReportCharts.sequence({title:'How the pick moved',nodes:[
        {kicker:date(lineage.date),title:'Acquired the pick'},
        {kicker:date(featured.date),title:'Spent it on the next deal'},
      ]})}<div class="cm-pick-ticket"><small>The asset that connects both trades</small><strong>${esc(pick)}</strong>
        ${differentLabel?`<span>Listed as ${esc(lineage.originAtAcquisition)} on the first receipt</span>`:''}</div></div>
      <div class="cm-trade-pair">
        <section><p class="cm-kicker">The first deal</p><h3>${esc(lineage.players.join(' and '))}</h3>
        ${receipt(lineage.originalTerms)}</section>
        <section><p class="cm-kicker">The second deal</p><h3>${playerLink(featured.player)}</h3>
        ${receipt(featured)}</section>
      </div>
      <p class="cm-spread-note">The earlier receipt brought in the pick. The later receipt sent the same original franchise, year and round back out.
      <a href="#championship-trade">See what the second deal delivered in the playoffs.</a></p>`);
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
    return `<div class="cm-build-timeline">${issue.chronology.map(row=>`<div>
       <span>${date(row.date)}</span><strong>${row.players.map(playerLink).join(' · ')}</strong>
       <small>${esc(route[row.route])}${row.receipt?` · <a href="#cm-${esc(row.receipt)}">See terms</a>`:''}</small></div>`).join('')}</div>`;
  }

  function finalistTable(rows) {
    if (!rows?.length) return '';
    return `<table class="cm-lineup"><caption>How the finalists got there</caption><thead><tr><th scope="col">Team</th>
        <th scope="col">Record</th><th scope="col">Season pts</th><th scope="col">All-play wins</th></tr></thead>
      <tbody>${rows.map(row=>`<tr><th scope="row">${esc(row.name)}</th><td>${esc(row.record)}</td>
        <td>${points(row.points)}</td><td>${points(row.allPlay)}</td></tr>`).join('')}</tbody></table>`;
  }

  function magazine(issue, archived) {
    const final = issue.playoffs.at(-1);
    const featured = issue.featured;
    const weeks = [...new Set(issue.playoffs.map(game=>game.week))];
    const chapters = [
      chapter('championship-lead','The lead',issue.continuity?'Two titles. A rebuilt roster.':'How the run took shape',
        `${story(issue.stories.lead || issue.stories.turnaround)}${timelineChart(issue.timeline)}${story(issue.stories.season)}`),
    ];
    if (issue.continuity) chapters.push(continuityChapter(issue.continuity,issue));
    if (featured?.lineage?.originalTerms) chapters.push(resetChapter(featured.lineage,featured));
    if (issue.chronology?.length) chapters.push(chapter('championship-build','The build','When the starters arrived',buildTimeline(issue)));
    chapters.push(chapter('championship-lineup','The starting lineup','The lineup that won it',
      `${story(issue.stories.build)}
      ${issue.starters.length ? `<table class="cm-lineup"><caption>Championship starters and their final scores</caption>
      <thead><tr><th scope="col">Player</th><th scope="col">How they arrived</th><th scope="col">Points</th></tr></thead>
      <tbody>${issue.starters.map(row=>`<tr><th scope="row">${playerLink(row)}</th><td>${row.receipt?
        `<a href="#cm-${esc(row.receipt)}">${route[row.route]}</a>`:esc(route[row.route]||'Unverified')}${row.joined?
        `<small>${date(row.joined)}</small>`:''}</td><td>${points(row.points)}</td></tr>`).join('')}</tbody></table>`:
        '<p>The final score is verified. The individual starter lines are incomplete.</p>'}
      ${story(issue.stories.finalScoring)}
      ${!issue.hasAcquisitionHistory?'<p>The archived moves are incomplete, so how players arrived is left open.</p>':''}
      <div class="cm-receipts">${issue.receipts.filter(row=>row.id!==featured?.id).map(row=>`
        <details id="cm-${esc(row.id)}"><summary>Trade receipt · ${date(row.date)}</summary>${receipt(row)}</details>`).join('')}</div>`));
    if (issue.capital?.roundFlows.length) chapters.push(capitalChapter(issue.capital,issue));
    chapters.push(chapter('championship-season','The season','The scores behind the streak',
      `<p><strong>${points(issue.allPlay)} all-play wins</strong> if every weekly score had been compared with the whole league.
      The actual head-to-head record was <strong>${esc(issue.record)}</strong>.</p>
      ${story(issue.stories.seasonRun)}
      ${seasonChart(issue.weekly)}
      <div class="cm-week-receipts">${issue.weekly.map(row=>`<details id="cm-week-${row.week}"><summary>Week ${row.week}</summary><p>
      ${esc(row.opponent)} · ${row.won?'Win':row.tied?'Tie':'Loss'} ${points(row.points)}–${points(row.opposingPoints)}</p></details>`).join('')}</div>
      ${finalistTable(issue.finalists)}`));
    if (featured) chapters.push(chapter('championship-trade','The playoff payoff',`What ${featured.player.name} cost`,
      `${issue.stories.featured?story(issue.stories.featured):`<p>${playerLink(featured.player)} led the trade acquisitions in final-game scoring.</p>`}
      <div class="cm-season-cards">${featured.postseason.map(row=>`<div><span>Week ${row.week}</span><b>${points(row.points)}</b><small>Starter points</small></div>`).join('')}</div>
      <div id="cm-${esc(featured.id)}" class="cm-full-receipt"><h3>The full package</h3>${receipt(featured)}</div>
      ${featured.lineage?.originalTerms?'<p><a href="#championship-reset">Follow the first-round pick back to the earlier trade</a></p>':''}`));
    chapters.push(chapter('championship-bracket','The playoffs','The road to the title',
      `${issue.byes.length?`<p class="cm-byes"><strong>First-round byes</strong> · ${issue.byes.map(esc).join(' and ')}</p>`:''}
      <div class="cm-rounds">${weeks.map((week,index)=>`<div class="cm-round"><h3>${week===final.week?'Championship':`Round ${index+1}`} <small>Week ${week}</small></h3>
      ${issue.playoffs.filter(row=>row.week===week).map(row=>`<div id="cm-game-${row.game}" class="cm-game${row.championPlayed?' cm-champion-game':''}">
      <div class="${row.winner===row.left?'winner':''}"><span>${row.leftFrom!=null?`<a href="#cm-game-${row.leftFrom}">${esc(row.left)}</a>`:esc(row.left)}</span><b>${points(row.leftPoints)}</b></div>
      <div class="${row.winner===row.right?'winner':''}"><span>${row.rightFrom!=null?`<a href="#cm-game-${row.rightFrom}">${esc(row.right)}</a>`:esc(row.right)}</span><b>${points(row.rightPoints)}</b></div></div>`).join('')}</div>`).join('')}</div>
      ${story(issue.stories.rematch)}
      ${issue.stories.final?`<div class="cm-callout">${story(issue.stories.final)}</div>`:''}`));
    const runway = runwayChapter(issue);
    if (runway) chapters.push(runway);
    return `<div class="cm-actions"><button type="button" data-cm-back>Season archive</button><button type="button" data-cm-print>Print / Save PDF</button></div>
      <article class="cm-edition" aria-label="Anatomy of a Champion">
        <header class="cm-cover cm-sheet">
          <div class="cm-mast"><span>FSFFL NEXT ORIGINALS</span><span>${issue.season} CHAMPIONSHIP EDITION</span></div>
          <div class="cm-cover-title"><p>${esc(issue.leagueName)}</p><h2>Anatomy of<br>a Champion</h2><h3>${esc(issue.champion)}</h3>
          <p class="cm-cover-thesis">${issue.continuity?'Two rings. One rebuilt roster.':'How the title roster came together.'}</p></div>
          <div class="cm-stats"><div><strong>${esc(issue.record)}</strong><small>Regular season</small></div>
          <div><strong>${issue.streak}</strong><small>Straight wins to close</small></div>
          <div><strong>+${points(issue.margin)}</strong><small>Final margin</small></div></div>
          <div class="cm-final-score"><p>THE CHAMPIONSHIP · WEEK ${final.week}</p>
          <div><a href="#championship-lineup">${esc(issue.champion)}</a><b>${points(issue.winningPoints)}</b></div>
          <div><a href="#championship-bracket">${esc(issue.runnerUp)}</a><b>${points(issue.losingPoints)}</b></div></div>
          ${archived?'':'<p class="cm-preview-flag">Preview · this edition has not been archived</p>'}
        </header>
        <nav class="cm-contents" aria-label="Magazine chapters">${chapters.map(item=>`<a href="#${item.id}">${esc(item.label)}</a>`).join('')}</nav>
        ${chapters.map((item,index)=>`<section id="${item.id}" class="cm-sheet cm-chapter">
          <div class="cm-running"><span>${issue.season} CHAMPIONSHIP EDITION</span><span>${String(index+1).padStart(2,'0')}</span></div>
          <p class="cm-kicker">${esc(item.label)}</p><h2>${esc(item.title)}</h2>
          ${item.content}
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
