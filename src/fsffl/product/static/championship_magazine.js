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

  function magazine(issue, archived) {
    const final = issue.playoffs.at(-1);
    const featured = issue.featured;
    const weeks = [...new Set(issue.playoffs.map(game=>game.week))];
    return `<div class="cm-actions"><button type="button" data-cm-back>Season archive</button><button type="button" data-cm-print>Print / Save PDF</button></div>
      <article class="cm-edition" aria-label="Anatomy of a Champion">
        <header class="cm-cover cm-sheet">
          <div class="cm-mast"><span>FSFFL NEXT ORIGINALS</span><span>${issue.season} CHAMPIONSHIP EDITION</span></div>
          <div class="cm-cover-title"><p>${esc(issue.leagueName)}</p><h2>Anatomy of<br>a Champion</h2><h3>${esc(issue.champion)}</h3></div>
          <div class="cm-stats"><div><strong>${esc(issue.record)}</strong><small>Regular season</small></div>
          <div><strong>${issue.streak}</strong><small>Straight wins to close</small></div>
          <div><strong>+${points(issue.margin)}</strong><small>Final margin</small></div></div>
          <div class="cm-final-score"><p>THE CHAMPIONSHIP · WEEK ${final.week}</p>
          <div><a href="#championship-lineup">${esc(issue.champion)}</a><b>${points(issue.winningPoints)}</b></div>
          <div><a href="#championship-bracket">${esc(issue.runnerUp)}</a><b>${points(issue.losingPoints)}</b></div></div>
          ${archived?'':'<p class="cm-preview-flag">Preview · this edition has not been archived</p>'}
        </header>
        <nav class="cm-contents" aria-label="Magazine chapters">
          <a href="#championship-season">The season</a><a href="#championship-lineup">The build</a>
          ${featured?'<a href="#championship-trade">The deal</a>':''}<a href="#championship-bracket">The playoffs</a>
        </nav>
        <section id="championship-season" class="cm-sheet">
          <p class="cm-kicker">01 · The season</p><h2>How the run took shape</h2>
          ${story(issue.stories.turnaround)}${story(issue.stories.season)}
          <div class="cm-season-cards">${issue.timeline.map(row=>`<div><span>${row.year}</span><b>${esc(row.record)}</b><small>${points(row.points)} points</small></div>`).join('')}</div>
          <p><strong>${points(issue.allPlay)} all-play wins</strong> if every weekly score had been compared with the whole league.</p>
          <figure class="cm-figure"><figcaption>Regular-season scores · select a week to see the result</figcaption>
          ${seasonChart(issue.weekly)}</figure>
          <div class="cm-week-receipts">${issue.weekly.map(row=>`<details id="cm-week-${row.week}"><summary>Week ${row.week}</summary><p>
          ${esc(row.opponent)} · ${row.won?'Win':row.tied?'Tie':'Loss'} ${points(row.points)}–${points(row.opposingPoints)}</p></details>`).join('')}</div>
        </section>
        <section id="championship-lineup" class="cm-sheet">
          <p class="cm-kicker">02 · The build</p><h2>The lineup that won it</h2>
          ${story(issue.stories.build)}
          ${issue.starters.length ? `<table class="cm-lineup"><caption>Championship starters and their final scores</caption>
          <thead><tr><th scope="col">Player</th><th scope="col">How they arrived</th><th scope="col">Points</th></tr></thead>
          <tbody>${issue.starters.map(row=>`<tr><th scope="row">${playerLink(row)}</th><td>${row.receipt?
            `<a href="#cm-${esc(row.receipt)}">${route[row.route]}</a>`:esc(route[row.route]||'Unverified')}${row.joined?
            `<small>${date(row.joined)}</small>`:''}</td><td>${points(row.points)}</td></tr>`).join('')}</tbody></table>`:
          '<p>The final score is verified. The individual starter lines are incomplete.</p>'}
          ${!issue.hasAcquisitionHistory?'<p>The archived moves are incomplete, so how players arrived is left open.</p>':''}
          <div class="cm-receipts">${issue.receipts.filter(row=>row.id!==featured?.id).map(row=>`
             <details id="cm-${esc(row.id)}"><summary>Trade receipt · ${date(row.date)}</summary>${receipt(row)}</details>`).join('')}</div>
        </section>
        ${featured?`<section id="championship-trade" class="cm-sheet">
          <p class="cm-kicker">03 · The deal</p><h2>What ${esc(featured.player.name)} cost</h2>
          ${issue.stories.featured?story(issue.stories.featured):`<p>${playerLink(featured.player)} arrived on ${date(featured.date)} and led the trade acquisitions in final-game scoring.</p>`}
          <div class="cm-season-cards">${featured.postseason.map(row=>`<div><span>Week ${row.week}</span><b>${points(row.points)}</b><small>Starter points</small></div>`).join('')}</div>
          <div id="cm-${esc(featured.id)}" class="cm-full-receipt">${receipt(featured)}</div>
          ${featured.lineage?`<div class="cm-callout"><h3>The pick that came back around</h3><p>On ${date(featured.lineage.date)},
            the deal that brought in ${esc(featured.lineage.players.join(' and '))} also brought in a ${featured.lineage.year} Round ${featured.lineage.round} pick.
            That same pick went out in the ${esc(featured.player.name)} trade. Both receipts follow the pick by its original franchise.</p></div>`:''}
        </section>`:''}
        <section id="championship-bracket" class="cm-sheet">
          <p class="cm-kicker">${featured?'04':'03'} · The playoffs</p><h2>Every game on the road to the title</h2>
          ${issue.byes.length?`<p class="cm-byes"><strong>First-round byes</strong> · ${issue.byes.map(esc).join(' and ')}</p>`:''}
          <div class="cm-rounds">${weeks.map((week,index)=>`<div class="cm-round"><h3>${week===final.week?'Championship':`Round ${index+1}`} <small>Week ${week}</small></h3>
          ${issue.playoffs.filter(row=>row.week===week).map(row=>`<div class="cm-game">
          <div class="${row.winner===row.left?'winner':''}"><span>${esc(row.left)}</span><b>${points(row.leftPoints)}</b></div>
          <div class="${row.winner===row.right?'winner':''}"><span>${esc(row.right)}</span><b>${points(row.rightPoints)}</b></div></div>`).join('')}</div>`).join('')}</div>
          ${story(issue.stories.rematch)}
          ${issue.stories.final?`<div class="cm-callout">${story(issue.stories.final)}</div>`:''}
          <p class="cm-source">Finalized league scores, completed transactions and the official winners bracket through Week ${issue.evidenceThroughWeek}.</p>
        </section>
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
