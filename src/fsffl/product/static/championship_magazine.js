(() => {
  const esc = reportEsc;
  const points = value => reportNum(value, 2);
  const date = value => new Date(value+'T00:00:00Z').toLocaleDateString('en-US', {
    month:'short', day:'numeric', year:'numeric', timeZone:'UTC',
  });
  const route = {trade:'Trade', waiver:'Waivers', free_agent:'Free agent'};
  let stylesheet;

  function loadStyle() {
    stylesheet ??= fetch('/static/championship_magazine.css').then(response => {
      if (!response.ok) throw new Error('The magazine layout could not load.');
      return response.text();
    }).catch(error => { stylesheet = null; throw error; });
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

  function scoreBar(value, max, opponent=false) {
    return `<div class="cm-score-bar"><div class="cm-bar${opponent?' opposing':''}" style="--bar:${Math.max(0,value)/max*100}%"></div>
      <span>${points(value)}</span></div>`;
  }

  function seasonChart(weekly) {
    const max = Math.max(1, ...weekly.flatMap(row=>[row.points,row.opposingPoints]));
    return `<div class="cm-chart-legend"><span>Champion</span><span>Opponent</span></div>
      <div class="cm-week-chart">${weekly.map(row=>`<div>
        <a class="cm-week-label" href="#cm-week-${row.week}">${row.week}<span class="cm-sr"> Week ${row.week}, ${row.won?'won':row.tied?'tied':'lost'}</span></a>
        ${scoreBar(row.points,max)}${scoreBar(row.opposingPoints,max,true)}
      </div>`).join('')}</div>`;
  }

  function chapter(id, label, title, content) {
    return {id,label,title,content};
  }

  function timelineChart(rows) {
    const games = row => row.games ?? row.record.split('–').reduce((total, part) => total + Number(part), 0);
    const scale = Math.max(2, ...rows.map(row => Math.max(row.wins, games(row))));
    const ticks = [scale, Math.floor(scale/2), 0];
    const wholePoints = new Intl.NumberFormat('en-US', {maximumFractionDigits:0});
    return `<figure class="cm-feature"><figcaption>Regular-season wins</figcaption>
      <div class="cm-timeline-chart" style="--seasons:${rows.length}">
        <div class="cm-timeline-axis" aria-hidden="true">${ticks.map(value=>`
          <span style="--tick:${value/scale*100}%">${value}</span>`).join('')}</div>
        <div class="cm-timeline-plot" role="img" aria-label="${esc(rows.map(row=>`${row.year}: ${row.wins} wins`).join(', '))}">
          <div class="cm-timeline-grid" aria-hidden="true">${ticks.map(value=>`
            <i style="--tick:${value/scale*100}%"></i>`).join('')}</div>
          ${rows.map(row=>`<div class="cm-season-column"><span class="cm-win-bar${row.title?' cm-title-bar':''}"
            style="--wins:${row.wins/scale*100}%" data-wins="${row.wins}"></span></div>`).join('')}
        </div>
        <div class="cm-timeline-labels">${rows.map(row=>`<div>
          <b>${row.year}</b><span>${esc(row.record)}</span><small>${wholePoints.format(row.points)} pts</small>
          ${row.title?'<strong>Champion</strong>':''}</div>`).join('')}</div>
      </div></figure>`;
  }

  function continuityChapter(data, issue) {
    const common = data.returningStarters;
    return chapter('championship-core','The holdovers','The few who stayed',
      `${story(issue.stories.continuity)}
        <div class="cm-split-stat"><div><b>${data.retained.length} of ${data.previousSize}</b><p>players on both title-week rosters</p></div>
        <div><b>${common.length}</b><p>starters in both finals</p></div></div>
        <h3>Who was still there</h3><ul class="cm-name-list">${data.retained.map(name=>`<li>${esc(name)}</li>`).join('')}</ul>
        ${common.length?`<table class="cm-lineup"><caption>Points in the two finals</caption>
            <thead><tr><th scope="col">Returning starter</th><th scope="col">${data.year}</th><th scope="col">${issue.season}</th></tr></thead>
            <tbody>${common.map(row=>`<tr><th scope="row">${playerLink(row)}</th><td>${points(row.before)}</td><td>${points(row.after)}</td></tr>`).join('')}
            <tr class="cm-total"><th scope="row">Combined</th><td>${points(common.reduce((sum,row)=>sum+row.before,0))}</td>
            <td>${points(common.reduce((sum,row)=>sum+row.after,0))}</td></tr></tbody></table>`:''}`);
  }

  function capitalChapter(capital, issue) {
    return chapter('championship-capital','The bill','What the picks paid for',
      `${story(issue.stories.capital)}
        <div class="cm-split-stat"><div><b>${capital.trades}</b><p>completed trades before championship week</p></div>
        <div><b>${capital.firstYear}–${String(capital.lastYear).slice(-2)}</b><p>future classes tracked below</p></div></div>
        <table class="cm-lineup"><caption>Pick movement in those three classes</caption><thead><tr>
          <th scope="col">Round</th><th scope="col">Received</th><th scope="col">Sent</th><th scope="col">Net</th></tr></thead>
        <tbody>${capital.roundFlows.map(row=>`<tr><th scope="row">${row.round}</th><td>${row.received}</td><td>${row.sent}</td>
          <td>${row.received>row.sent?'+':''}${row.received-row.sent}</td></tr>`).join('')}</tbody></table>
        <p class="cm-note">Net movement counts every transfer. A first traded away and another first received can cancel on this page and still come from different teams.</p>`);
  }

  function resetChapter(lineage, featured) {
    return chapter('championship-reset','The reset','One deal paid into the next',
      `<p>The ${date(lineage.date)} deal for ${esc(lineage.players.join(' and '))} also brought in ${esc(lineage.origin)}’s
        ${lineage.year} Round ${lineage.round} pick. The same pick went back out in the ${esc(featured.player.name)} deal.
        ${lineage.originAtAcquisition!==lineage.origin?`The earlier receipt lists that franchise as ${esc(lineage.originAtAcquisition)}.`:''}</p>
      <div class="cm-flow">
        <div><small>${date(lineage.date)}</small><strong>${esc(lineage.players.join(' + '))}</strong><span>Players acquired in the first deal</span></div>
        <div><small>THE LINK</small><strong>${esc(lineage.origin)}’s ${lineage.year} Round ${lineage.round}</strong><span>Same original franchise, year and round on both receipts</span></div>
        <div><small>${date(featured.date)}</small><strong>${playerLink(featured.player)}</strong><span>The pick went out in his package</span></div>
      </div><h3>The first receipt</h3>${receipt(lineage.originalTerms)}
      <p><a href="#championship-trade">Read the later receipt and the playoff return</a></p>`);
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
      <figure class="cm-figure"><figcaption>Regular-season scores</figcaption>${seasonChart(issue.weekly)}</figure>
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
      ${issue.stories.final?`<div class="cm-callout">${story(issue.stories.final)}</div>`:''}
      ${issue.continuity&&featured?`<p class="cm-closer">The argument for the rebuild is in the lineup cards.
      ${issue.continuity.returningStarters.length} starters made both finals. The rest of the title lineup shows what the franchise had to build around them.</p>`:''}`));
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
