/* Behavioral Intelligence product surface.
 * Presentation only. Observed history comes from /api/behavioral/profiles.
 * Product contract vocabulary retained explicitly:
 * - Observed history / Observed evidence live
 * - Context-controlled inference / Inference quality
 * - Decision use / Team/Owner-Adjusted Value / Proposal fit / Acceptance probability
 * - Evidence & provenance / Market Value remains universal
 * Context-controlled inference requires strictly pre-action canonical State history.
 * Current-state or post-action data will not be substituted.
 * Context-controlled position preference remains evidence gated.
 * Package-shape Behavioral evidence belongs in the Trade Decision lane.
 * Universal FSFFL Market Value remains unchanged.
 * FSFFL does not turn raw transaction counts into fake acceptance odds.
 * No calibrated acceptance model has been promoted; acceptance is Not estimable and no unsupported value is Not estimated.
 * The browser never derives Behavioral model truth from descriptive UI counts.
 * Unavailable inference is labeled Awaiting PIT history rather than rendered as a score.
 */

const fsfflBehaviorUiVersion='20261206-franchise-outlook';
let fsfflBehaviorSelectedOwnerId=null;
let fsfflBehaviorRouteGuardInstalled=false;
let fsfflBehaviorProfiles=[];
let fsfflBehaviorSeasonRefreshPending=false;

function fsfflBehaviorInstallStyles(){if(document.querySelector('link[data-fsffl-behavior-css]'))return;const link=document.createElement('link');link.rel='stylesheet';link.dataset.fsfflBehaviorCss='true';link.href=`/static/behavioral_intelligence.css?v=${fsfflBehaviorUiVersion}&c=git-0770358e7648`;document.head.appendChild(link)}
function fsfflBehaviorNum(value){const parsed=Number(value);return Number.isFinite(parsed)?parsed:0}
function fsfflBehaviorPct(value,total){return total>0?`${Math.round((value/total)*100)}%`:'—'}
function fsfflBehaviorDate(value){if(!value)return'—';const d=new Date(value);return Number.isNaN(d.getTime())?'—':d.toLocaleDateString()}
function fsfflBehaviorSpan(profile){const seasons=profile?.seasons_observed||[];if(seasons.length===1)return String(seasons[0]);if(seasons.length>1)return`${seasons[0]}–${seasons[seasons.length-1]}`;return'—'}
function fsfflBehaviorName(profile){return profile?.current_team_name||profile?.historical_trade_cases?.[0]?.owner_display_name||'Past owner'}
function fsfflBehaviorManaged(profile){return Boolean(profile?.current_team_id&&profile.current_team_id===state?.context?.team_id)}
function fsfflBehaviorEntries(values){return Object.entries(values||{}).sort((a,b)=>fsfflBehaviorNum(b[1])-fsfflBehaviorNum(a[1])||String(a[0]).localeCompare(String(b[0])))}
function fsfflBehaviorTopEntry(values){const row=fsfflBehaviorEntries(values).find(([,count])=>fsfflBehaviorNum(count)>0);return row||null}
function fsfflBehaviorCounterpartyName(ownerId){const profile=fsfflBehaviorProfiles.find(item=>String(item.owner_id)===String(ownerId));return profile?fsfflBehaviorName(profile):'Past trading partner'}
function fsfflBehaviorCompletedShape(profile){const rows=[['Consolidation',fsfflBehaviorNum(profile?.consolidation_trade_count)],['Diversification',fsfflBehaviorNum(profile?.diversification_trade_count)],['Balanced',fsfflBehaviorNum(profile?.balanced_trade_count)]].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]));return rows[0]?.[1]>0?rows[0]:null}

function fsfflBehaviorRestoreGenericScaffold(){const shell=document.querySelector('#generic-screen');if(!shell||document.querySelector('#generic-eyebrow'))return;shell.innerHTML='<article class="panel"><p class="eyebrow" id="generic-eyebrow">FSFFL NEXT</p><h2 id="generic-title">Loading…</h2><p class="lead" id="generic-copy">Preparing this product surface.</p></article>'}
function fsfflBehaviorInstallRouteGuard(){if(fsfflBehaviorRouteGuardInstalled||typeof window.setRoute!=='function')return;const previous=window.setRoute;window.setRoute=function(route){if(route!=='behavioral_intelligence')fsfflBehaviorRestoreGenericScaffold();return previous(route)};try{setRoute=window.setRoute}catch(_){ }fsfflBehaviorRouteGuardInstalled=true}

function fsfflBehaviorStat(label,value,note){return`<article class="metric-card"><span class="metric-label">${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong><small>${escapeHtml(note)}</small></article>`}
function fsfflBehaviorPositionTable(title,values){const rows=fsfflBehaviorEntries(values);const max=Math.max(...rows.map(row=>fsfflBehaviorNum(row[1])),1);return`<article class="panel behavior-subpanel"><div class="panel-header"><div><p class="eyebrow">${escapeHtml(title)}</p><h3>Position activity</h3></div></div>${rows.length?`<div class="behavior-position-list">${rows.map(([position,count])=>`<div class="behavior-position-row"><span>${escapeHtml(position)}</span><div class="behavior-position-track"><i style="width:${Math.max(8,Math.min(100,(fsfflBehaviorNum(count)/max)*100))}%"></i></div><strong>${fsfflBehaviorNum(count)}</strong></div>`).join('')}</div>`:'<p class="lead behavior-muted">No position observations are available.</p>'}</article>`}
function fsfflBehaviorTradeStyle(profile){const total=fsfflBehaviorNum(profile.trade_count);const rows=[['Packaged assets',fsfflBehaviorNum(profile.consolidation_trade_count)],['Added assets',fsfflBehaviorNum(profile.diversification_trade_count)],['Equal-size deals',fsfflBehaviorNum(profile.balanced_trade_count)]];return`<article class="panel behavior-subpanel"><div class="panel-header"><div><p class="eyebrow">Observed trade shape</p><h3>How completed deals were structured</h3></div></div><div class="behavior-style-grid">${rows.map(([label,count])=>`<div><span>${escapeHtml(label)}</span><strong>${count}</strong><small>${fsfflBehaviorPct(count,total)} of completed trades</small></div>`).join('')}</div></article>`}
function fsfflBehaviorCounterparties(profile){const rows=fsfflBehaviorEntries(profile.counterparty_trade_counts).slice(0,8);return`<article class="panel behavior-subpanel"><div class="panel-header"><div><p class="eyebrow">Trading relationships</p><h3>Repeat counterparties</h3></div></div>${rows.length?`<div class="behavior-simple-list">${rows.map(([owner,count])=>`<div><span>${escapeHtml(fsfflBehaviorCounterpartyName(owner))}</span><strong>${fsfflBehaviorNum(count)} trade${fsfflBehaviorNum(count)===1?'':'s'}</strong></div>`).join('')}</div>`:'<p class="lead behavior-muted">No repeat counterparty history is available.</p>'}</article>`}
function fsfflBehaviorObservedSummary(profile){const acquired=fsfflBehaviorTopEntry(profile?.acquired_positions),disposed=fsfflBehaviorTopEntry(profile?.disposed_positions),shape=fsfflBehaviorCompletedShape(profile),counterparty=fsfflBehaviorTopEntry(profile?.counterparty_trade_counts),acquiredPicks=fsfflBehaviorNum(profile?.acquired_pick_count),disposedPicks=fsfflBehaviorNum(profile?.disposed_pick_count);const cards=[['Most acquired position',acquired?`${acquired[0]} · ${fsfflBehaviorNum(acquired[1])}`:'No observations','Completed player acquisitions in the observed record.'],['Most disposed position',disposed?`${disposed[0]} · ${fsfflBehaviorNum(disposed[1])}`:'No observations','Completed player dispositions in the observed record.'],['Most common completed trade shape',shape?`${shape[0]} · ${shape[1]}`:'No completed trades','Historical completed-deal structure only.'],['Draft-pick flow',`${acquiredPicks} acquired · ${disposedPicks} disposed`,'Observed completed transactions involving draft picks.'],['Most frequent completed counterparty',counterparty?`${fsfflBehaviorCounterpartyName(counterparty[0])} · ${fsfflBehaviorNum(counterparty[1])}`:'No repeat history','Number of completed trades together in the observed record.']];return`<article class="panel behavior-subpanel behavior-observed-summary"><div class="panel-header"><div><p class="eyebrow">Observed-pattern summary</p><h3>What the completed record actually shows</h3></div><span class="status-chip">Descriptive only</span></div><div class="behavior-style-grid">${cards.map(([label,value,note])=>`<div><span>${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong><small>${escapeHtml(note)}</small></div>`).join('')}</div><p class="behavior-footnote">This summarizes completed actions only. It is not a stable preference, acceptance probability, proposal fit, owner-adjusted Value, or strategy classification.</p></article>`}
function fsfflBehaviorOwnerTabs(profiles){return`<div class="behavior-owner-tabs behavior-owner-list" role="tablist" aria-label="League owners">${profiles.map(profile=>`<button type="button" class="secondary-button behavior-owner-tab${profile.owner_id===fsfflBehaviorSelectedOwnerId?' active':''}" data-behavior-owner="${escapeHtml(profile.owner_id)}"><span>${escapeHtml(fsfflBehaviorName(profile))}</span>${fsfflBehaviorManaged(profile)?'<small>Your team</small>':`<small>${fsfflBehaviorNum(profile.trade_count)} trades</small>`}</button>`).join('')}</div>`}
function fsfflBehaviorSignal(label,value,note){return`<div class="behavior-scan-signal"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong><small>${escapeHtml(note)}</small></div>`}
function fsfflBehaviorScan(profile){const acquired=fsfflBehaviorTopEntry(profile?.acquired_positions),disposed=fsfflBehaviorTopEntry(profile?.disposed_positions),shape=fsfflBehaviorCompletedShape(profile),counterparty=fsfflBehaviorTopEntry(profile?.counterparty_trade_counts),trades=fsfflBehaviorNum(profile?.trade_count),moves=fsfflBehaviorNum(profile?.event_count),seasons=(profile?.seasons_observed||[]).length;const shapeValue=shape?`${shape[0]} · ${shape[1]}`:'No completed trades',acquiredValue=acquired?`${acquired[0]} · ${fsfflBehaviorNum(acquired[1])}`:'No observations',disposedValue=disposed?`${disposed[0]} · ${fsfflBehaviorNum(disposed[1])}`:'No observations',relationshipValue=counterparty?`${fsfflBehaviorCounterpartyName(counterparty[0])} · ${fsfflBehaviorNum(counterparty[1])} trade${fsfflBehaviorNum(counterparty[1])===1?'':'s'}`:'No repeat history';let headline=trades?`${trades} completed trades across ${seasons} season${seasons===1?'':'s'}.`:'No completed trades yet.';return`<section class="behavior-scan"><div class="behavior-scan-hero"><div><p class="eyebrow">Observed owner read</p><h3>${escapeHtml(headline)}</h3><p>Completed trades across ${escapeHtml(fsfflBehaviorSpan(profile))}.</p></div><div class="behavior-scan-coverage"><span>Evidence coverage</span><strong>${moves} recorded move${moves===1?'':'s'}</strong><small>${trades} completed trade${trades===1?'':'s'} · ${seasons} season${seasons===1?'':'s'} observed</small></div></div><div class="behavior-scan-signals">${fsfflBehaviorSignal('Completed deal shape',shapeValue,'Most common observed structure')}${fsfflBehaviorSignal('Most acquired',acquiredValue,'Completed player acquisitions')}${fsfflBehaviorSignal('Most disposed',disposedValue,'Completed player dispositions')}${fsfflBehaviorSignal('Repeat relationship',relationshipValue,'Completed trades together')}</div></section>`}
function fsfflBehaviorActivityEvidence(profile){const moves=fsfflBehaviorNum(profile.event_count),waivers=fsfflBehaviorNum(profile.waiver_count),freeAgents=fsfflBehaviorNum(profile.free_agent_count),trades=fsfflBehaviorNum(profile.trade_count),acquiredPlayers=fsfflBehaviorNum(profile.acquired_player_count),disposedPlayers=fsfflBehaviorNum(profile.disposed_player_count),acquiredPicks=fsfflBehaviorNum(profile.acquired_pick_count),disposedPicks=fsfflBehaviorNum(profile.disposed_pick_count);return`<details class="panel behavior-activity-evidence"><summary>Activity counts & supporting evidence</summary><div class="metric-grid behavior-metrics">${fsfflBehaviorStat('Recorded moves',moves,`${waivers} waiver · ${freeAgents} free-agent`)}${fsfflBehaviorStat('Completed trades',trades,'Completed actions only')}${fsfflBehaviorStat('Players acquired',acquiredPlayers,`${disposedPlayers} disposed`)}${fsfflBehaviorStat('Draft picks acquired',acquiredPicks,`${disposedPicks} disposed`)}</div></details>`}

function fsfflBehaviorHistoryCases(profile){
  const rows=profile?.historical_trade_cases||[];
  if(!rows.length)return '';
  function labels(items){const xs=items||[];return xs.slice(0,2).map(item=>escapeHtml(String(item))).join(' + ')+(xs.length>2?` + ${xs.length-2} more`:'')||'No assets'}
  function packageList(label,items){return `<div><span class="behavior-case-label">${label}</span><ul>${(items||[]).map(item=>`<li>${escapeHtml(String(item))}</li>`).join('')||'<li>No assets</li>'}</ul></div>`}
  function context(row){
    if(row.record_context)return row.situation||'';
    // Backward-compatible source text: a dated prior-season result is background.
    const old=String(row.situation||'').match(/^(\d{4}): (.+)$/);
    return old?`${Number(old[1])<row.season?'Previous season':'Recorded season'} (${old[1]}): ${old[2]}`:row.situation?`${row.season} record: ${row.situation}`:'';
  }
  function card(row){return `<details class="behavior-history-case"><summary><span class="behavior-case-date">${escapeHtml(fsfflBehaviorDate(row.completed_at))} · ${escapeHtml({offseason:'Offseason trade',regular_season:'In-season trade',postseason:'Playoff-period trade'}[row.trade_phase]||'Completed trade')}</span><span class="behavior-case-exchange"><span>${labels(row.sent)}</span><b aria-label="in exchange for">→</b><span>${labels(row.received)}</span></span>${context(row)?`<span class="behavior-case-context">${escapeHtml(context(row))}</span>`:''}</summary><div class="behavior-case-details"><div class="behavior-case-package">${packageList('They sent',row.sent)}${packageList('They received',row.received)}</div><span class="behavior-case-label">Before the deal</span>${(row.context_sentences||[]).length?(row.context_sentences||[]).map(text=>`<p>${escapeHtml(text)}</p>`).join(''):'<p>The exchange is recorded; earlier roster context is incomplete.</p>'}</div></details>`}
  return `<section class="panel behavior-history-cases"><p class="eyebrow">Past decisions, in context</p><h3>${escapeHtml(fsfflBehaviorName(profile))}</h3><p class="behavior-case-context">History through ${escapeHtml(fsfflBehaviorDate(profile.as_of))}.</p>${rows.slice(0,3).map(card).join('')}${rows.length>3?`<details class="behavior-history-more"><summary>More past trades (${rows.length-3})</summary>${rows.slice(3).map(card).join('')}</details>`:''}</section>`;
}

function fsfflBehaviorResume(profile){
  const resume=profile?.franchise_resume;if(!resume)return '';
  const seasons=resume.seasons||[],complete=seasons.filter(s=>s.season_complete),latest=complete.at(-1)||seasons.at(-1);
  const titles=complete.filter(s=>s.champion===true).map(s=>s.season);
  const wins=complete.reduce((n,s)=>n+s.wins,0),losses=complete.reduce((n,s)=>n+s.losses,0),ties=complete.reduce((n,s)=>n+s.ties,0);
  const record=s=>`${s.wins}–${s.losses}${s.ties?`–${s.ties}`:''}`;
  const number=n=>n===null||n===undefined?'—':Number(n).toLocaleString(undefined,{maximumFractionDigits:1});
  const drafts=new Map();for(const p of resume.draft_selections||[]){const key=String(p.season)+':'+p.draft_id;if(!drafts.has(key))drafts.set(key,[]);drafts.get(key).push(p)}
  const recent=[...drafts.values()].sort((a,b)=>b[0].season-a[0].season);
  let takeaway='';if(complete.length>1){const a=complete.at(-2),b=complete.at(-1);if(a.wins+a.losses+a.ties===b.wins+b.losses+b.ties&&a.wins!==b.wins)takeaway=`Won ${Math.abs(b.wins-a.wins)} ${b.wins>a.wins?'more':'fewer'} games in ${b.season} than in ${a.season}.`}
  return `<section class="panel behavior-resume"><p class="eyebrow">Franchise résumé</p><h2>${escapeHtml(fsfflBehaviorName(profile))}</h2><div class="behavior-resume-stats"><div><strong>${wins}–${losses}${ties?`–${ties}`:''}</strong><span>${complete.length} completed seasons</span></div>${latest?`<div><strong>${escapeHtml(record(latest))}</strong><span>${latest.season}${latest.season_complete?' record':' · season in progress'}</span></div>`:''}<div><strong>${fsfflBehaviorNum(profile.trade_count)}</strong><span>completed trades</span></div></div>${titles.length?`<p class="behavior-title-history"><strong>${titles.length} championship${titles.length===1?'':'s'}</strong> · ${titles.join(', ')}</p>`:''}${takeaway?`<p>${escapeHtml(takeaway)}</p>`:''}
  ${seasons.length?`<details class="behavior-resume-detail"><summary>Season by season</summary><div class="behavior-season-list">${[...seasons].reverse().map(s=>`<div class="behavior-season-row"><strong>${s.season}${s.champion===true?' · Champion':s.season_complete?'':' · archived'}</strong><span>${s.wins+s.losses+s.ties?escapeHtml(record(s)):'No games recorded'}</span><span>${s.wins+s.losses+s.ties?number(s.points_for)+' scored':''}</span></div>`).join('')}</div></details>`:''}
  ${recent.length?`<details class="behavior-resume-detail"><summary>Draft history · ${recent.length} classes</summary>${recent.map(rows=>`<details class="behavior-draft-class"><summary>${rows[0].season} ${rows[0].draft_kind==='rookie'?'rookie draft':rows[0].draft_kind==='startup'?'startup draft':'league draft'} · ${rows.length} selections</summary><ol>${rows.map(d=>`<li><span>Round ${d.round} · #${d.pick_no}</span><strong>${escapeHtml(d.player_name)}</strong>${d.position?`<small>${escapeHtml(d.position)}</small>`:''}</li>`).join('')}</ol></details>`).join('')}</details>`:''}</section>`;
}

function fsfflBehaviorCurrentSeason(profile){
  const c=profile?.current_season;if(!c)return '';
  const r=c.record,counts=c.counts,groups=new Map();
  for(const p of c.picks||[]){const k=`${p.season} · ${p.verified_slot?p.round+'.'+String(p.verified_slot).padStart(2,'0'):'Round '+p.round} · Originally ${p.original_team}${p.available===false?' · Awaiting draft update':''}`;groups.set(k,(groups.get(k)||0)+1)}
  const record=r?`${r.wins}–${r.losses}${r.ties?`–${r.ties}`:''}`:'—';
  const list=items=>(items||[]).map(escapeHtml).join(' + ')||'—';
  function move(m){return `<div class="behavior-live-move"><small>${escapeHtml(fsfflBehaviorDate(m.completed_at))} · ${escapeHtml({trade:'Trade',waiver:'Waiver',free_agent:'Free agent'}[m.kind]||'Move')}</small><p><strong>${list(m.received)}</strong>${m.sent?.length?`<br><span>${m.kind==='trade'?'Sent':'Dropped'} ${list(m.sent)}</span>`:''}</p></div>`}
  const moves=c.recent_moves||[],drafts=c.draft_selections||[];
  return `<section class="panel behavior-current-season"><p class="eyebrow">${c.season} · This season</p><h2>Where things stand</h2><button type="button" class="secondary-button" data-behavior-refresh-season>Update season activity</button><div class="behavior-resume-stats"><div><strong>${escapeHtml(record)}</strong><span>${r?`Head-to-head · through Week ${r.through_week}`:'Record unavailable'}</span></div><div><strong>${counts?counts.trades:'—'}</strong><span>completed trades</span></div><div><strong>${c.pick_window_notice&&!(c.picks||[]).length?'—':(c.picks||[]).length}</strong><span>draft picks held</span></div></div>
  ${c.pick_window_notice?`<p>${escapeHtml(c.pick_window_notice)}</p>`:''}
  ${(c.insights||[]).map(t=>`<p>${escapeHtml(t)}</p>`).join('')}
  <details class="behavior-resume-detail"><summary>Draft capital · ${(c.picks||[]).length} picks</summary>${[...groups].map(([k,n])=>`<p><strong>${escapeHtml(k)}</strong> · ${n}</p>`).join('')||'<p>No current picks recorded.</p>'}</details>
  ${drafts.length?`<details class="behavior-resume-detail" open><summary>${c.season} draft · ${drafts.length} selection${drafts.length===1?'':'s'}</summary>${drafts.map(d=>`<p><strong>${escapeHtml(d.player_name)}</strong> · Round ${d.round}, #${d.pick_no}</p>`).join('')}</details>`:''}
  ${counts?`<div class="behavior-live-activity"><h3>Recent moves</h3><small>${counts.waivers} waiver moves · ${counts.free_agents} free-agent moves</small>${c.missing_completion_count?`<p>${c.missing_completion_count} other moves have incomplete dates.</p>`:''}${moves.slice(0,3).map(move).join('')}${moves.length>3?`<details><summary>More recent moves</summary>${moves.slice(3).map(move).join('')}</details>`:''}${!moves.length?'<p>No completed moves recorded this season.</p>':''}</div>`:'<p>Current-season activity is updating.</p>'}
  </section>`;
}

function fsfflTradeHistoryPanel(profile) {
  const year = profile.current_season?.season || Math.max(...(profile.historical_trade_cases || []).map(c => c.season), ...(profile.seasons_observed || []));
  if (!Number.isInteger(year)) return '';
  const reported = [profile, ...fsfflBehaviorProfiles].flatMap(p => [
    ...(p.seasons_observed || []), ...(p.franchise_resume?.seasons || []).map(s => s.season),
    ...(p.historical_trade_cases || []).map(t => t.season)
  ]);
  const years = [...new Set([year, ...reported])].filter(y => Number.isInteger(y) && y <= year && y > year-12).sort((a,b)=>b-a);
  return `<section class="panel owner-trade-results" data-trade-owner="${escapeHtml(profile.owner_id)}">
    <h2>What to know about this GM</h2>
    <label>Season <select>${years.map(y => `<option value="${y}">${y}</option>`).join('')}<option value="other">Look up another season…</option></select></label>
    <label data-year-lookup hidden>Season year <input type="number" min="${year-11}" max="${year}" step="1"></label>
    <button type="button" class="secondary-button" data-trade-results>Review season</button>
    <div class="owner-decision-findings" aria-live="polite"></div>
    <button type="button" class="secondary-button" data-show-all-trades hidden>Browse all trades</button>
    <div data-owner-exhibits></div><div class="trade-result-list" aria-live="polite"></div></section>`;
}

function fsfflTradeResultCard(trade, primaryOwner, priorReason) {
  const fmt = n => Number(n).toLocaleString(undefined, {maximumFractionDigits: 2});
  const sides = [...trade.sides].sort((a,b) => Number(b.owner === primaryOwner)-Number(a.owner === primaryOwner));
  const terms = values => values.map(escapeHtml).join(' + ') || 'No verified return';
  const first = sides[0];
  const completed = new Date(trade.completed);
  const date = completed.toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
  const time = completed.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit',timeZone:'UTC'});
  const count = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');
  const cards = sides.map(s => {
    const checked = s.players.some(p => p.checked);
    const pts = s.players.reduce((n,p) => n + p.points, 0);
    return `<article class="trade-result-side"><header><strong>${escapeHtml(s.franchise)}</strong>
      ${checked ? `<b>${fmt(pts)} <small>pts</small></b>` : ''}</header>
      <p class="trade-result-incoming"><b>Received</b> ${terms(s.incoming)}</p>
      ${s.players.map(p => {
        const name = escapeHtml(p.name);
        if (!p.checked && !p.missing && p.exitDate) return `<p>${name} left this roster on ${escapeHtml(p.exitDate)} before a full scoring week could be credited.</p>`;
        if (!p.checked) return `<p>${name} has no verified full weeks.</p>`;
        if (!p.starts) return `<p>${name} ${p.bench ? `scored ${fmt(p.bench)} points on the bench` : 'recorded no starts in the weeks checked'}.</p>`;
        return `<p>${name} scored ${fmt(p.points)} points in ${count(p.starts,'start')}.</p>`;
      }).join('')}
      ${s.players.filter(p=>p.playoffStarts).map(p=>`<p>${escapeHtml(p.name)} made ${count(p.playoffStarts,'championship-bracket start')}.</p>`).join('')}
      ${s.players.some(p=>p.missing)?'<small>Partial return. Some weekly scores or roster assignments are missing.</small>':''}
      ${s.pickTrail.map(t => `<p>${escapeHtml(t)}</p>`).join('')}</article>`;
  }).join('');
  const range = trade.weeks.length ? `Weeks ${trade.weeks[0]}–${trade.weeks[trade.weeks.length-1]}` : 'No full regular-season weeks after this trade';
  const returns = sides.map(s => ({
    team: escapeHtml(s.franchise),
    points: s.players.reduce((n,p) => n+p.points, 0),
    starts: s.players.reduce((n,p) => n+p.starts, 0),
    bench: s.players.reduce((n,p) => n+p.bench, 0),
    checked: s.players.some(p => p.checked),
    incomplete: s.players.some(p => p.missing || (!p.checked && !p.exitDate)),
  }));
  const [own, partner] = returns;
  let headline = '';
  let setup = '';
  if (returns.length === 2 && returns.every(r => r.checked)) {
    const difference = Math.abs(own.points-partner.points);
    const leader = own.points >= partner.points ? own : partner;
    headline = difference
      ? `${leader.team} got ${fmt(difference)} more starting-lineup points from the players in this deal${returns.some(r=>r.incomplete) ? ' in the verified weeks' : ''}.`
      : 'The acquired players delivered the same total in verified starts.';
    setup = returns.map(r => `${r.team} got ${fmt(r.points)} points from ${count(r.starts,'start')}${r.bench ? `, with another ${fmt(r.bench)} on the bench` : ''}.`).join(' ');
  } else {
    const contributor = returns.findIndex(r => r.starts > 0);
    if (contributor >= 0) {
      const r = returns[contributor];
      headline = `${r.team} put the return in the starting lineup.`;
      setup = `The incoming players supplied ${count(r.starts,'verified start')} and ${fmt(r.points)} lineup points.`;
      const opposite = sides.length === 2 && sides[1-contributor];
      if (opposite && !opposite.players.length && opposite.pickTrail.length)
        setup += ` ${escapeHtml(opposite.franchise)} took draft capital. Its return depends on where those picks went.`;
    } else if (returns.some(r => r.checked && r.bench)) {
      const r = returns.find(r => r.checked && r.bench);
      headline = `${r.team} got depth without a verified start.`;
      setup = `${fmt(r.bench)} points stayed on the bench during the weeks checked.`;
    } else if (sides.every(s => !s.players.length) && sides.some(s => s.pickTrail.length)) {
      headline = 'This deal moved draft capital.';
      setup = sides.map(s => `${escapeHtml(s.franchise)} received ${terms(s.incoming)}.`).join(' ');
    }
  }
  const roleChange = sides.flatMap(s => s.players.map(p => ({p, team:s.franchise})))
    .find(({p}) => p.priorChecked > 0 && p.priorStarts === 0 && p.starts > 0);
  if (roleChange) {
    const {p, team} = roleChange;
    setup += ` ${escapeHtml(p.name)} went from the bench in all ${count(p.priorChecked,'verified week')} with the sending team to ${count(p.starts,'start')} for ${escapeHtml(team)}.`;
  }
  const context = sides.map(s=>{
    const current = s.priorWeeks === 0 ? 'No regular-season week had finished when they made this trade.'
      : s.priorRecord && s.recordWeeks === s.priorWeeks ? `Entered the trade ${escapeHtml(s.priorRecord)} head-to-head.`
      : s.priorRecord ? `Through Week ${s.recordWeeks}: ${escapeHtml(s.priorRecord)}. A later scorecard is incomplete.`
      : 'The earlier weekly scores do not establish a head-to-head record.';
    const previous = s.priorSeasonStillPlaying ? 'The previous season’s final record was still unsettled at the trade cutoff.' : s.priorStanding ? `Finished ${s.priorStanding.season} at ${escapeHtml(s.priorStanding.record)}.`
      : !s.priorWeeks ? escapeHtml(priorReason || 'The previous finish could not be verified.') : '';
    return `<article class="trade-result-side"><strong>${escapeHtml(s.franchise)}</strong>
      <p>${current} ${previous}</p>
      ${s.priorWeeks ? s.players.map(p=>`<p>${escapeHtml(p.name)} · ${p.priorStarts == null ? 'no verified earlier lineup appearances for the sending team' : count(p.priorStarts,'start')+' in '+count(p.priorChecked,'verified week')+' with the sending team'}.</p>`).join('') : ''}</article>`;
  }).join('');
  return `<details class="trade-result-card"><summary><small>${date}</small><strong>${headline || terms(first.incoming)}</strong>${headline ? `<span>Received ${terms(first.incoming)}</span>` : ''}<span>Sent ${terms(first.outgoing)}</span></summary>
    <div class="trade-result-detail">${setup?`<p class="trade-result-setup">${setup}</p>`:''}
    <div class="trade-result-switch" role="group" aria-label="Trade perspective"><button type="button" data-result-view="results" aria-pressed="true">Results</button><button type="button" data-result-view="context" aria-pressed="false">At the time</button></div>
    <div data-result-pane="results"><p class="trade-result-window"><strong>${range}</strong>Starting lineup points</p>${cards}</div>
    <div data-result-pane="context" hidden>${context}</div>
    <details><summary>View trade receipt</summary><p>Completed ${date} at ${time} UTC.</p>${sides.map(s=>`<p><strong>${escapeHtml(s.franchise)}</strong><br>Sent ${terms(s.outgoing)}<br>Received ${terms(s.incoming)}</p>`).join('')}</details></div></details>`;
}

function fsfflWireTradeResults() {
  const panel = document.querySelector('.owner-trade-results');
  if (!panel) return;
  const button = panel.querySelector('[data-trade-results]'), select = panel.querySelector('select');
  const output = panel.querySelector('.trade-result-list');
  const findings = panel.querySelector('.owner-decision-findings');
  const all = panel.querySelector('[data-show-all-trades]');
  const owner = panel.dataset.tradeOwner;
  let edition;
  function showTrades(ids) {
    if (!edition) return;
    const trades = edition.trades.filter(t => t.sides.some(s => s.owner === owner) && (!ids || ids.includes(t.id)));
    output.innerHTML = edition.assumptions.map(a=>`<p>${escapeHtml(a)}</p>`).join('') +
      (trades.length ? trades.map(t => fsfflTradeResultCard(t,owner,edition.priorStandingReason)).join('') :
        '<p>No completed trades matched this owner in that season.</p>');
    output.setAttribute('tabindex', '-1');
    output.focus();
  }
  all.onclick = () => showTrades();
  findings.onclick = event => {
    const button = event.target.closest('[data-owner-finding]');
    if (button && edition) showTrades(edition.findings[owner][Number(button.dataset.ownerFinding)].tradeIds);
  };
  output.onclick = event => {
    const tab = event.target.closest('[data-result-view]');
    if (!tab) return;
    const card = tab.closest('.trade-result-card');
    card.querySelectorAll('[data-result-view]').forEach(b=>b.setAttribute('aria-pressed',String(b===tab)));
    card.querySelectorAll('[data-result-pane]').forEach(p=>{p.hidden=p.dataset.resultPane!==tab.dataset.resultView;});
  };
  const lookup = panel.querySelector('[data-year-lookup]'), input = lookup.querySelector('input');
  function clearSeason() {
    edition = undefined;
    panel.querySelector("[data-owner-exhibits]")?.replaceChildren();
    findings.textContent = output.textContent = '';
    all.hidden = true;
  }
  select.onchange = () => {clearSeason();lookup.hidden=select.value!=='other';};
  input.oninput = clearSeason;

  button.onclick = async () => {
    const year = select.value === 'other' ? input.value : select.value;
    const archiveScope=()=>JSON.stringify([state.context?.user_id,state.context?.league_id,state.context?.team_id,state.context?.state_id,state.context?.publication_generation_id]);
    const scope=archiveScope(),cutoff=state.context.state_id;
    if (!/^\d{4}$/.test(year) || (select.value === 'other' && !input.reportValidity())) {
      output.textContent = 'Enter a season within the available history window.'; return;
    }
    button.disabled = select.disabled = input.disabled = true;
    clearSeason();
    findings.textContent = 'Reading the season archive…';
    try {
      const data = await api('/api/behavioral/trade-results/'+year+'?state_id='+encodeURIComponent(cutoff), {method:'POST'});
      if (!panel.isConnected || archiveScope()!==scope || data.season!==Number(year)) return;
      edition = data;
      window.fsfflAttachArchiveExhibits?.(panel.querySelector('[data-owner-exhibits]'),data,['trading','genealogy']);
      const reads = data.findings?.[owner] || [];
      findings.innerHTML = reads.length ? reads.map((read,index)=>`<article class="trade-result-side">
        <h3>${escapeHtml(read.title)}</h3><p>${escapeHtml(read.text)}</p>
        <button class="secondary-button" type="button" data-owner-finding="${index}">Show the deals</button>
      </article>`).join('') : '<p>This season has no verified finding about playoff starts or first-round picks. The trade receipts are available below.</p>';
      if(window.fsfflStudioEnabled){
        const periods=new Map();
        for(const trade of data.trades){
          if(!trade.sides.some(s=>s.owner===owner)||!trade.completed)continue;
          const month=trade.completed.slice(0,7);
          if(!periods.has(month))periods.set(month,new Set());
          periods.get(month).add(trade.id);
        }
        if(periods.size){
          const peak=Math.max(...[...periods.values()].map(ids=>ids.size));
          const activity=document.createElement('section');activity.className='ed-owner-season';
          activity.innerHTML='<h3>When this owner traded</h3><div class="ed-trade-calendar">'+[...periods].sort(([a],[b])=>a.localeCompare(b)).map(([m,ids])=>
            '<button type="button" data-period="'+escapeHtml(m)+'" aria-label="'+escapeHtml(m)+' · '+ids.size+' exchanges"><b>'+ids.size+'</b><i style="height:'+Math.round(42*ids.size/peak)+'px"></i><span>'+escapeHtml(m.slice(5))+'</span></button>').join('')+'</div>';
          activity.querySelectorAll('button').forEach(button=>button.onclick=()=>showTrades([...periods.get(button.dataset.period)]));
          const pattern=window.fsfflStudioLibrary.partnerConcentration(data.trades,owner);
          if(pattern){
            const link=document.createElement('button');link.type='button';link.textContent=pattern.text+' View receipts';
            link.onclick=()=>showTrades(pattern.ids);activity.append(link);
          }
          findings.prepend(activity);
        }
      }
      all.hidden = false;
    } catch(error) { findings.textContent = String(error.message || error); }
    finally {button.disabled = select.disabled = input.disabled = false;}
  };
}

function fsfflOwnerPositionComparison(profile) {
  if (!window.fsfflStudioEnabled) return '';
  const activity = profile.completed_trade_activity;
  if (!activity?.acquired_positions || !activity.disposed_positions) return '';
  const positions = [...new Set([...Object.keys(activity.acquired_positions), ...Object.keys(activity.disposed_positions)])];
  const rows = positions.map(position => ({
    position, acquired: activity.acquired_positions[position], sent: activity.disposed_positions[position]
  }));
  const known = value => Number.isSafeInteger(value) && value >= 0;
  const maximum = Math.max(0, ...rows.flatMap(row => [row.acquired,row.sent]).filter(known));
  if (!maximum) return '';
  function bar(value, side) {
    if (!known(value)) return '<span class="owner-position-missing">—</span>';
    return `<span class="owner-position-bar ${side}"><i style="width:${100*value/maximum}%"></i><b>${value}</b></span>`;
  }
  return `<figure class="owner-position-chart"><figcaption><small>Completed trades</small>
    <h3>Where this franchise deals</h3></figcaption>
    <table><thead><tr><th scope="col">Position</th><th scope="col">Players acquired</th><th scope="col">Players sent</th></tr></thead>
    <tbody>${rows.map(row => `<tr><th scope="row">${escapeHtml(row.position)}</th><td>${bar(row.acquired,'acquired')}</td><td>${bar(row.sent,'sent')}</td></tr>`).join('')}</tbody></table></figure>`;
}

function fsfflOwnerMoveChart(profile) {
  if (!window.fsfflStudioEnabled) return '';
  const counts=[['Trades',profile.trade_count],['Waiver claims',profile.waiver_count],['Free-agent moves',profile.free_agent_count]]
    .filter(([,count])=>Number.isSafeInteger(count) && count>=0);
  const largest=Math.max(0,...counts.map(([,count])=>count));
  if (!largest) return '';
  const activity=profile.completed_trade_activity;
  const imbalance=(activity?.trades_acquiring_picks??NaN)-(activity?.trades_sending_picks??NaN);
  const pickFinding=profile.trade_count>=8 && Math.abs(imbalance)>=3 && Math.abs(imbalance)/profile.trade_count>=.2?
    '<p class="comparison-discovery">Across '+profile.trade_count+' recorded trades, this owner '+(imbalance>0?'acquired':'sent')+' picks in '+Math.abs(imbalance)+' more deals than they '+(imbalance>0?'sent':'acquired')+' them.</p>':'';
  return `<article class="scout-card"><p class="eyebrow">Scouting dossier · ${escapeHtml(fsfflBehaviorSpan(profile))}</p>
    <h2>${escapeHtml(fsfflBehaviorName(profile))}</h2><h3>How this owner builds</h3>${pickFinding}
    ${Number.isInteger(profile.completed_trade_activity?.trades_acquiring_picks)&&Number.isInteger(profile.completed_trade_activity?.trades_sending_picks)?`<div class="pick-scout"><span>Deals acquiring picks<b>${profile.completed_trade_activity.trades_acquiring_picks}</b></span><span>Deals sending picks<b>${profile.completed_trade_activity.trades_sending_picks}</b></span></div>`:''}
    ${counts.map(([label,count])=>`<div class="scout-row"><span>${label}</span><i><b style="width:${100*count/largest}%"></b></i><strong>${count}</strong></div>`).join('')}
    <small>Recorded moves through ${escapeHtml(fsfflBehaviorDate(profile.as_of))}</small></article>`;
}

function fsfflOwnerPartners(profile){
  if(!window.fsfflStudioEnabled)return '';
  const pairs=Object.entries(profile.counterparty_trade_counts||{}).filter(([id,n])=>id!==profile.owner_id&&Number.isInteger(n)&&n>0)
    .sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]));
  if(!pairs.length)return '';
  const largest=pairs[0][1];
  const rows=pairs.slice(0,6).map(([id,count])=>{
    const partner=fsfflBehaviorProfiles.find(p=>p.owner_id===id);
    const name=partner?fsfflBehaviorName(partner):'Historical owner';
    return '<li><span>'+escapeHtml(name)+'</span><i aria-hidden="true"><em style="width:'+100*count/largest+'%"></em></i><b>'+count+'</b>'+
      (partner?'<button type="button" data-ed-partner-owner="'+escapeHtml(id)+'" aria-label="Scout '+escapeHtml(name)+'">Scout</button>':'')+'</li>';
  });
  return '<section class="ed-partner-scout"><header><small>Completed exchanges</small><h3>Trading partners</h3></header>'+
    '<ol>'+rows.join('')+'</ol><p>'+pairs.length+' observed partners · through '+escapeHtml(String(profile.as_of||'').slice(0,10))+'</p></section>';
}

function fsfflBehaviorDossier(profile){if(!profile)return'<article class="panel"><h2>No owner selected</h2></article>';const activity=profile.completed_trade_activity;const moves=fsfflOwnerMoveChart(profile);return`<div class="behavior-dossier">
${moves}
${window.fsfflStudioEnabled && profile.current_team_id && state.context?.teams?.some(t=>t.team_id===profile.current_team_id)?'<fsffl-franchise-assessment data-team="'+escapeHtml(profile.current_team_id)+'"></fsffl-franchise-assessment>':''}
${fsfflOwnerPartners(profile)}
${moves || (profile.historical_trade_cases||[]).length?'':`<article class="panel behavior-owner-header"><div><p class="eyebrow">Owner history</p><h2>${escapeHtml(fsfflBehaviorName(profile))}</h2><p class="lead">History through ${escapeHtml(fsfflBehaviorDate(profile.as_of))}.</p></div></article>`}
${fsfflTradeHistoryPanel(profile)}
${fsfflOwnerPositionComparison(profile)}
${fsfflBehaviorResume(profile)}
${fsfflBehaviorCurrentSeason(profile)}
${fsfflBehaviorHistoryCases(profile)}
<details class="panel behavior-activity-evidence" ${(profile.historical_trade_cases||[]).length?'':'open'}><summary>Trading history at a glance</summary>${fsfflBehaviorScan(profile)}<div class="dashboard-grid behavior-grid">${fsfflBehaviorTradeStyle(profile)}${fsfflBehaviorCounterparties(profile)}</div>${activity?`<div class="dashboard-grid behavior-grid">${fsfflBehaviorPositionTable('Players acquired in trades',activity.acquired_positions)}${fsfflBehaviorPositionTable('Players sent in trades',activity.disposed_positions)}</div>`:''}${fsfflBehaviorActivityEvidence(profile)}</details>
<button type="button" class="secondary-button" data-behavior-open-trade>Open Trade Center</button>
</div>`}
// Inference remains not shown as blank scores. Completed actions only support
// source-grounded observations; unavailable inference is not a substitute score.

function fsfflBehaviorShell(profiles,status){const selected=profiles.find(item=>item.owner_id===fsfflBehaviorSelectedOwnerId)||profiles[0];if(window.fsfflStudioEnabled)return `<div class="behavior-shell behavior-workspace"><nav class="mf-tabs" aria-label="League views"><button data-mf-race>League Atlas</button><button aria-pressed="true" data-mf-directory>Owners</button></nav>
  ${window.fsfflMobile.cover('League scouting','Owner dossiers',state.context?.league_name||'League history')}
  <details class="mf-details mf-owner-directory"><summary>Choose a franchise · ${escapeHtml(fsfflBehaviorName(selected))}</summary>${fsfflBehaviorOwnerTabs(profiles)}</details>
  <div id="behavior-owner-dossier">${fsfflBehaviorDossier(selected)}</div></div>`;
  return`<div class="behavior-shell behavior-workspace"><article class="panel"><div class="panel-header"><div><p class="eyebrow">${window.fsfflStudioEnabled?'Owner Intelligence':'Behavioral Intelligence'}</p><h1>${window.fsfflStudioEnabled?'Franchise dossiers':'Know your league.'}</h1>${window.fsfflStudioEnabled?'':'<p class="lead">Their track record. How they build. The moves that shaped their team.</p>'}</div><span class="status-chip">${escapeHtml(status==='ready'?'Ready':'Updating')}</span></div>${fsfflBehaviorOwnerTabs(profiles)}</article><div id="behavior-owner-dossier">${fsfflBehaviorDossier(selected)}</div></div>`}
async function fsfflBehaviorRefreshSeason(button){
  if(fsfflBehaviorSeasonRefreshPending)return;
  const leagueId=state?.context?.league_id;
  fsfflBehaviorSeasonRefreshPending=true;button.disabled=true;button.textContent='Updating activity…';
  try{
    await api('/api/behavioral/refresh',{method:'POST'});
    for(let n=0;n<30;n++){
      await new Promise(resolve=>setTimeout(resolve,2000));
      if(state?.context?.league_id!==leagueId||!document.querySelector('#generic-screen .behavior-shell'))return;
      const status=await api('/api/behavioral/status');
      if(status.status==='failed')throw new Error('Season activity could not be updated. Try again.');
      if(status.status==='ready'){await renderFsfflBehavioralIntelligence();return}
    }
    button.textContent='Still updating — check again';button.disabled=false;
  }catch(error){button.textContent=String(error.message||error);button.disabled=false}
  finally{fsfflBehaviorSeasonRefreshPending=false}
}
function fsfflBehaviorWireTradeLink(){
  document.querySelectorAll('[data-ed-partner-owner]').forEach(button=>button.onclick=()=>{
    const tab=[...document.querySelectorAll('[data-behavior-owner]')].find(row=>row.dataset.behaviorOwner===button.dataset.edPartnerOwner);
    if(tab){tab.click();document.querySelector('#behavior-owner-dossier h2')?.scrollIntoView({block:'start'});}
  });
fsfflWireTradeResults();document.querySelectorAll('[data-behavior-refresh-season]').forEach(button=>button.addEventListener('click',()=>fsfflBehaviorRefreshSeason(button)));document.querySelectorAll('[data-behavior-open-trade]').forEach(button=>button.addEventListener('click',()=>{if(typeof setRoute==='function')setRoute('trade_center')}))}
function fsfflBehaviorWire(profiles){
  const directory=document.querySelector('.mf-owner-directory');
  if(directory){
    document.querySelector('[data-mf-race]').onclick=()=>setRoute('league_comparison');
    document.querySelector('[data-mf-directory]').onclick=()=>{directory.open=true;directory.querySelector('.active')?.focus();};
    directory.addEventListener('click',e=>{const row=e.target.closest('[data-behavior-owner]');if(row){
      const selected=profiles.find(p=>p.owner_id===row.dataset.behaviorOwner);
      if(selected){directory.open=false;const summary=directory.querySelector('summary');summary.textContent='Choose a franchise · '+fsfflBehaviorName(selected);summary.focus();}
    }});
  }
document.querySelectorAll('[data-behavior-owner]').forEach(button=>button.addEventListener('click',()=>{fsfflBehaviorSelectedOwnerId=button.dataset.behaviorOwner;document.querySelectorAll('[data-behavior-owner]').forEach(item=>item.classList.toggle('active',item.dataset.behaviorOwner===fsfflBehaviorSelectedOwnerId));const profile=profiles.find(item=>item.owner_id===fsfflBehaviorSelectedOwnerId);const host=document.querySelector('#behavior-owner-dossier');if(host)host.innerHTML=fsfflBehaviorDossier(profile);fsfflBehaviorWireTradeLink()}));fsfflBehaviorWireTradeLink()}

async function renderFsfflBehavioralIntelligence(){fsfflBehaviorInstallStyles();fsfflBehaviorInstallRouteGuard();const shell=document.querySelector('#generic-screen');if(!shell)return;if(!state?.context?.league_id){shell.innerHTML='<article class="panel"><p class="eyebrow">Behavioral Intelligence</p><h2>Connect a league to build owner history.</h2><p class="lead">Historical owner evidence will load in the background after the league is connected.</p></article>';return}shell.innerHTML='<article class="panel"><p class="eyebrow">Behavioral Intelligence</p><h2>Loading owner history…</h2><p class="lead">The rest of FSFFL NEXT remains usable while Behavioral evidence loads.</p></article>';try{const payload=await api('/api/behavioral/profiles');const profiles=payload?.profiles||[];fsfflBehaviorProfiles=profiles;if(!profiles.length){shell.innerHTML=`<article class="panel"><p class="eyebrow">Behavioral Intelligence</p><h2>${payload?.status==='failed'?'Owner history unavailable':'Owner history is still updating.'}</h2><p class="lead">FSFFL has your league available. Behavioral history is rebuilding from durable evidence in the background rather than blocking the rest of the product.</p></article>`;return}const pending=window.fsfflConsumeDeepLinkIntent?.('behavioral_intelligence');const linked=pending?.ownerTeamId?profiles.find(item=>String(item.current_team_id||'')===String(pending.ownerTeamId)):null;if(pending?.ownerTeamId&&!linked){
  shell.innerHTML='<article class="mf-section"><h2>Owner history unavailable for this franchise</h2><p>No current franchise link was recorded in the owner directory.</p><button class="mf-action" data-owner-directory>Browse league owners</button></article>';
  shell.querySelector('[data-owner-directory]').onclick=()=>renderFsfflBehavioralIntelligence();
  return;
}const managed=profiles.find(fsfflBehaviorManaged);if(linked)fsfflBehaviorSelectedOwnerId=linked.owner_id;else if(!fsfflBehaviorSelectedOwnerId||!profiles.some(item=>item.owner_id===fsfflBehaviorSelectedOwnerId))fsfflBehaviorSelectedOwnerId=(managed||profiles[0]).owner_id;shell.innerHTML=fsfflBehaviorShell(profiles,payload?.status);fsfflBehaviorWire(profiles);const selected=profiles.find(p=>p.owner_id===fsfflBehaviorSelectedOwnerId)||profiles[0];if(selected?.current_season&&!selected.current_season.counts&&!fsfflBehaviorSeasonRefreshPending){const button=shell.querySelector('[data-behavior-refresh-season]');if(button)void fsfflBehaviorRefreshSeason(button)}}catch(error){shell.innerHTML=`<article class="panel"><p class="eyebrow">Behavioral Intelligence</p><h2>Unable to load owner history.</h2><p class="lead">${escapeHtml(String(error.message||error))}</p><p>Other FSFFL sections remain available.</p></article>`}}
window.renderFsfflBehavioralIntelligence=renderFsfflBehavioralIntelligence;
