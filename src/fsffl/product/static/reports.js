const fsfflReportState={kind:'team',team:null,teamViews:null,values:null,leagueSpecs:null,status:null};
function reportEsc(value){return String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#039;')}
function reportNum(value,d=1){return typeof value==='number'&&Number.isFinite(value)?value.toFixed(d):'—'}
function reportPct(value,d=1){return typeof value==='number'&&Number.isFinite(value)?`${(value*100).toFixed(d)}%`:'—'}
function reportSnapshotTable(label){if(!window.fsfflStudioEnabled)return '<div class="table-wrap"><table>';return '<p class="report-table-nudge">Swipe the table to see all columns.</p><div class="table-wrap report-snapshot-table" role="region" aria-label="'+reportEsc(label)+'" tabindex="0"><table>'}
function reportPanel(){if(window.fsfflStudioEnabled&&state?.route&&state.route!=='reports')return null;return document.querySelector('#generic-screen .panel')}
function reportValueMap(){return new Map((fsfflReportState.values?.fsffl_cardinal_values||[]).map(item=>[item.asset_id,item]))}
function reportMarketMap(){return new Map((fsfflReportState.values?.estimates||[]).map(item=>[item.asset_id,item]))}
function reportValueNumber(id){const value=reportValueMap().get(id)?.score;return typeof value==='number'&&Number.isFinite(value)?value:null}
function reportValue(id){const value=reportValueNumber(id);return value==null?'—':value.toLocaleString(undefined,{maximumFractionDigits:0})}
function reportMarket(id){const item=reportMarketMap().get(id);const value=item?.distribution?.mean;return typeof value==='number'&&Number.isFinite(value)?`${(value*100).toFixed(1)} pct`:'—'}
function reportProjectionNumber(player){if(typeof player?.season_fantasy_points_projection==='number'&&Number.isFinite(player.season_fantasy_points_projection))return player.season_fantasy_points_projection;const obs=(player.forecasts||[]).find(item=>item.metric==='fantasy_points'&&item.horizon==='season');const value=obs?.distribution?.mean;return typeof value==='number'&&Number.isFinite(value)?value:null}
function reportProjection(player){return reportNum(reportProjectionNumber(player),1)}
function reportState(value){return value&&value!=='unknown'?String(value).replaceAll('_',' '):'—'}
function reportOutcome(view){return view?.utility?.competitive_outcome||null}
function reportLeagueViews(){return fsfflReportState.teamViews?.team_views||[]}
function reportRank(teamId,selector){const ranked=reportLeagueViews().map(view=>({team_id:view.team_id,value:selector(view)})).filter(row=>typeof row.value==='number'&&Number.isFinite(row.value)).sort((a,b)=>b.value-a.value);const index=ranked.findIndex(row=>row.team_id===teamId);return index>=0?index+1:null}
function reportRankText(rank){return rank?`#${rank} of ${reportLeagueViews().length}`:'Rank unavailable'}
const reportEditions=[['team','My Team'],['trades','Trade Annual'],['championship','Championship Magazine'],['weekly','The Weekly'],['league','League'],['power','Power Rankings'],['almanac','Preseason Preview'],['review','Year in Review'],['preseason','Current Scouting Guide'],['evidence','Evidence & Sources']];
function reportLibrary(){
  const m=window.fsfflMobile,ctx=state.context||{};
  const publications=[['almanac','Preseason Almanac','The opening forecast and original rosters.','Opening edition'],['championship','Championship Magazine','The finalists, their lineups and the title game.','Season archive'],['trades','Trade Annual','Trace completed exchanges and the assets acquired.','Transaction archive'],['review','Year in Review','Follow the season from opening day to the final.','Season archive']];
  return '<section class="edition-library press-library">'+reportsSectionHeading({quiet:true,section:'Publications · '+(ctx.season||'League editions'),title:'The intelligence library',context:ctx.league_name||'League publications'})+'<div class="press-spread">'+
    '<button type="button" class="edition-cover mf-weekly" data-report-kind="weekly"><small>Featured publication</small><strong>The Weekly</strong><span class="cover-form"></span><span>Read this edition →</span></button>'+
    '<section class="research-desk"><small>From the scorebook</small><h3>Behind the standings</h3><div data-weekly-discovery></div>'+m.link('report-kind','studio','Investigate in Analytics Studio')+'</section>'+
    '<section class="press-shelf"><header><h3>Season publications</h3></header>'+publications.map(([id,name,desc,vintage])=>'<button data-report-kind="'+id+'" class="book-spine '+id+'"><small>'+vintage+'</small><b>'+name+'</b><span>'+desc+'</span></button>').join('')+'</section></div>'+
    m.link('report-kind','history','Open a season in the record book','Champions, finalists and the regular-season field')+
    '<details class="mf-details"><summary>Team reports, rankings and sources</summary>'+reportEditions.filter(([key])=>['team','league','power','preseason','evidence'].includes(key)).map(([key,name])=>m.link('report-kind',key,name)).join('')+'</details></section>';
}
const reportsDestinations=[['library','Publications'],['studio','Analytics'],['history','History']];
function reportSwitcher(){
  const kind=fsfflReportState.kind;
  const buttons=reportEditions.map(([key,label])=>`<button type="button" data-report-kind="${key}" class="${kind===key?'active':''}"${kind===key?' aria-current="page"':''}>${label}</button>`).join('');
  const editions='<div class="report-switcher">'+buttons+'</div>';
  if(!window.fsfflStudioEnabled)return editions;
  return reportsDestinations.some(([key])=>key===kind)?'':'<details class="studio-editions"><summary>Choose publication</summary>'+editions+'</details>';
}
function reportsSectionHeading({section,title,context,quiet=false,returnFocus=false}){
  return '<header class="nx-report-section-heading'+(quiet?' nx-report-section-quiet':'')+'"><small>'+reportEsc(section)+'</small><h2'+(returnFocus?' tabindex="-1"':'')+'>'+reportEsc(title)+'</h2><p>'+reportEsc(context)+'</p></header>';
}
window.fsfflReportSectionHeader=reportsSectionHeading;
function chooseReportKind(kind){
  const leavingExhibit=kind==='history'&&reportPanel()?.querySelector('[data-report-exhibit]');
  if(!leavingExhibit&&kind===fsfflReportState.kind&&reportsDestinations.some(([key])=>key===kind))return;
  fsfflReportState.kind=kind;
  void loadReportKind();
  if(leavingExhibit)reportPanel()?.querySelector('.nx-report-section-heading h2')?.focus();
}
function placeReportNavigation(){
  if(!window.fsfflStudioEnabled||state.route!=='reports')return;
  const panel=reportPanel(),surface=panel?.closest('#generic-screen');
  if(!surface||!window.fsfflEdition)return;
  surface.setAttribute('data-nx-reports','');
  let chrome=surface.querySelector(':scope > .nx-reports-chrome');
  if(!chrome){
    chrome=document.createElement('section');
    chrome.className='nx-reports-chrome';
    chrome.setAttribute('aria-label','Reports workspace');
    chrome.innerHTML=window.fsfflEdition.masthead({section:'League publications',title:'Reports',context:state.context?.league_name||'League reports and analysis'})+
      '<nav class="studio-destinations" aria-label="Reports and Analytics">'+reportsDestinations.map(([key,label])=>
        '<button type="button" data-report-kind="'+key+'" aria-pressed="false">'+label+'</button>').join('')+'</nav>';
    chrome.addEventListener('click',event=>{
      const button=event.target.closest('button[data-report-kind]');
      if(button&&chrome.contains(button))chooseReportKind(button.dataset.reportKind);
    });
    panel.before(chrome);
  }
  const context=chrome.querySelector('.ed-mast-copy p'),text=state.context?.league_name||'League reports and analysis';
  if(context&&context.textContent!==text)context.textContent=text;
  const current=reportsDestinations.some(([key])=>key===fsfflReportState.kind)?fsfflReportState.kind:'library';
  chrome.querySelectorAll('[data-report-kind]').forEach(button=>{
    const pressed=String(button.dataset.reportKind===current);
    if(button.getAttribute('aria-pressed')!==pressed)button.setAttribute('aria-pressed',pressed);
  });
}
function wireReportSwitcher(){
  placeReportNavigation();
  const panel=reportPanel();
  panel?.querySelectorAll('[data-mf-exhibit]').forEach(button=>button.onclick=()=>openReportExhibit(button.dataset.mfExhibit));
  panel?.querySelectorAll('[data-report-kind]').forEach(button=>{button.onclick=()=>chooseReportKind(button.dataset.reportKind);});
}
const mobileArchive=[
  ['rise','Rise and Fall of Franchises','Compare regular-season finishes across linked seasons.'],
  ['fingerprint','Championship Fingerprint','Compare champions, finalists and the field.'],
  ['trading','Trading Ecosystem','Trace partners back to their completed exchanges.'],
  ['genealogy','Asset Genealogy','Follow a verified player or draft right.']
];
function mobileRecordBook(){
  const m=window.fsfflMobile;
  const year=Number(state.context?.season);
  const mast=reportsSectionHeading({section:'League archive',title:'Record Book',context:'Verified results, records and transaction history.',returnFocus:true});
  const shelf=([id,title,desc])=>m.link('mf-exhibit',id,title,desc);
  return '<section class="record-library nx-record-reference">'+mast+'<div class="ed-workspace ed-history-desk">'+
    '<section class="ed-paper nx-record-preview" data-nx-record-preview aria-live="polite" hidden></section>'+
    '<details class="ed-paper nx-record-season" data-nx-season-panel><summary><span><strong>Change season</strong><small>Browse other completed seasons</small></span><span aria-hidden="true">›</span></summary>'+
    '<form class="season-reader" data-season-reader>'+
    '<div class="nx-season-chooser"><label>Read<select name="chapter"><option value="championship">Championship &amp; standings</option><option value="transactions">Transactions &amp; draft</option></select></label><label>Season<input name="season" type="number" min="'+(year-11)+'" max="'+year+'" value="'+(year-1)+'" required></label><button type="submit" class="mf-action">Read season</button></div><div data-season-result aria-live="polite"></div></form></details>'+
    '<section class="ed-paper record-studies nx-record-chapter"><h3>Records &amp; exhibits</h3>'+
    m.link('nx-record-chapter','championship','Championship results and standings','Browse winners and verified season records')+
    mobileArchive.slice(0,2).map(shelf).join('')+'</section>'+
    '<section class="ed-paper record-studies nx-record-chapter"><h3>Trace the league</h3>'+mobileArchive.slice(2).map(shelf).join('')+
    m.link('nx-record-chapter','transactions','Transactions & draft','Browse completed exchanges and rookie selections')+
    m.link('report-kind','trades','Trade Annual','Read the publication built from completed trades')+'</section></div></section>';
}
function wireRecordBookChapters(panel,form){
  panel.querySelectorAll('[data-nx-record-chapter]').forEach(button=>button.onclick=()=>{
    const controls=form.closest('[data-nx-season-panel]');
    if(controls)controls.open=true;
    form.elements.chapter.value=button.dataset.nxRecordChapter;
    form.oninput?.();
    form.elements.season.focus();
  });
}
async function preloadRecordBook(host,form){
  const c=state.context,m=window.fsfflMobile;
  if(!c?.state_id||!host||!form)return;
  const coordinate=v=>JSON.stringify([v.user_id,v.league_id,v.team_id,v.state_id,v.publication_generation_id]);
  const context=coordinate(c);
  try{
    const saved=await api('/api/reports/record-book/championship?state_id='+encodeURIComponent(c.state_id));
    if(!host.isConnected||context!==coordinate(state.context)||saved.state_id!==c.state_id)return;
    const a=saved.championship;
    host.innerHTML=a?'<header><small>Latest saved championship</small><h3>'+m.esc(a.season)+' Championship</h3></header>'+
      '<div class="ed-final-score"><div><small>Champion</small><b>'+m.esc(a.champion)+'</b><strong>'+m.fmt(a.winning_points,2)+'</strong></div>'+
      '<div><small>Runner-up</small><b>'+m.esc(a.runner_up)+'</b><strong>'+m.fmt(a.losing_points,2)+'</strong></div></div>'+
      '<button type="button" class="nx-record-link" data-nx-record-open>View final score &amp; verified bracket <span aria-hidden="true">›</span></button>'+
      '<button type="button" class="nx-record-link" data-nx-record-magazine>Browse championship magazines <span aria-hidden="true">›</span></button>':
      '<header><small>Championship archive</small><h3>No saved championship yet</h3></header><p>Choose a completed season below to open its records.</p>';
    host.hidden=false;
    host.querySelector('[data-nx-record-open]')?.addEventListener('click',()=>{
      if(context!==coordinate(state.context)||!form.isConnected)return;
      const controls=form.closest('[data-nx-season-panel]');
      if(controls)controls.open=true;
      form.elements.season.value=String(a.season);
      form.elements.chapter.value='championship';
      form.requestSubmit();
    });
    host.querySelector('[data-nx-record-magazine]')?.addEventListener('click',()=>{
      if(context!==coordinate(state.context))return;
      fsfflReportState.kind='championship';
      void loadReportKind();
    });
  }catch(_error){/* The existing reader remains usable on a failed preview. */}
}
function wireSeasonReader(form){
  form.oninput=()=>{
    delete form.dataset.reading;
    form.querySelector('button').disabled=false;
    form.querySelector('[data-season-result]').replaceChildren();
  };
  form.onsubmit=e=>{e.preventDefault();void readLibrarySeason(form);};
}
function seasonTransactions(payload,year){
  const m=window.fsfflMobile;
  if(payload.season!==year||!Array.isArray(payload.trades))throw Error('The transaction archive did not match the selected season.');
  const receipts=payload.trades.filter(t=>t.completed&&Array.isArray(t.sides)).slice().sort((a,b)=>b.completed.localeCompare(a.completed));
  const selections=(payload.selections||[]).filter(p=>p.selection&&p.name).slice().sort((a,b)=>a.overall-b.overall);
  const receipt=t=>'<details class="ed-receipt"><summary>'+m.esc(t.completed.slice(0,10))+' · '+t.sides.map(s=>m.esc(s.franchise)).join(' / ')+'</summary>'+
    t.sides.map(side=>'<article><b>'+m.esc(side.franchise)+'</b><p>Received '+m.esc((side.incoming||[]).join(' + ')||'None recorded')+'</p><p>Sent '+m.esc((side.outgoing||[]).join(' + ')||'None recorded')+'</p></article>').join('')+'</details>';
  return '<div class="ed-season-transactions"><small>'+year+' transaction archive</small><h3>'+receipts.length+' completed exchanges</h3>'+
    '<div class="ed-season-actions"><button type="button" data-season-exhibit="trading">Explore trading partners →</button><button type="button" data-season-exhibit="genealogy">Trace an asset →</button></div>'+
    receipts.slice(0,4).map(receipt).join('')+(receipts.length>4?'<details><summary>'+String(receipts.length-4)+' earlier exchanges</summary>'+receipts.slice(4).map(receipt).join('')+'</details>':'')+
    '<h4>Draft outcomes</h4>'+(selections.length?'<ol class="ed-draft-class">'+selections.map(p=>'<li><b>'+m.esc(p.selection)+'</b> '+m.esc(p.name)+(Number.isInteger(p.originalStarts)&&Number.isFinite(p.originalStarterPoints)?
      '<small>'+m.esc(p.draftingFranchise)+' · '+p.originalStarts+' starts · '+m.esc(p.originalStarterPoints)+' starter pts in '+p.checkedWeeks+' checked weeks</small>':'')+'</li>').join('')+'</ol>':'<p>This archive has no verified exercised selections for the season.</p>')+'</div>';
}
async function readLibrarySeason(form){
  const m=window.fsfflMobile,year=Number(form.elements.season.value),button=form.querySelector('button'),result=form.querySelector('[data-season-result]');
  const c=state.context,scope=()=>JSON.stringify([state.context?.user_id,state.context?.league_id,state.context?.team_id,state.context?.state_id,state.context?.capability_readiness?.publication?.generation_id||state.context?.publication_generation_id]);
  const before=scope(),request=String((Number(form.dataset.request)||0)+1);
  form.dataset.request=form.dataset.reading=request;
  const current=()=>form.isConnected&&scope()===before&&form.dataset.reading===request&&Number(form.elements.season.value)===year;
  button.disabled=true;result.textContent='Reading the season archive…';
  try{
    if(form.elements.chapter.value==='transactions'){
      const route='/api/behavioral/trade-results/'+year+'?state_id='+encodeURIComponent(c.state_id);
      function display(payload,expanded=false){
        result.innerHTML=seasonTransactions(payload,year);
        result.querySelectorAll('[data-season-exhibit]').forEach(link=>link.onclick=()=>{if(current())void openReportExhibit(link.dataset.seasonExhibit,null,payload);});
        if(expanded||Array.isArray(payload.selections)&&payload.family)return;
        const more=document.createElement('button'),status=document.createElement('p');
        more.type='button';more.textContent='Read linked draft and transfer evidence';status.setAttribute('role','status');
        result.append(more,status);
        more.onclick=async()=>{
          more.disabled=true;status.textContent='Reading the season’s draft and transfer records…';
          try{
            const enriched=await api(route+'&include_family=true',{method:'POST'});
            if(current())display(enriched,true);
          }catch(error){if(current()){more.disabled=false;status.textContent=error.message||'Additional records are unavailable.';}}
        };
      }
      const payload=await api(route,{method:'POST'});
      if(current())display(payload);
      return;
    }
    const payload=await api('/api/reports/championship/'+year+'?state_id='+encodeURIComponent(c.state_id),{method:'POST'});
    if(!current())return;
    const issue=payload.edition;
    if(issue?.season!==year)throw Error('This edition does not match the requested season.');
    const champion=issue.leagueChampions?.find(r=>r.year===year);
    const ranks=issue.scoringRanks?.find(r=>r.year===year);
    const field=(ranks?.teams||[]).filter(t=>Number.isFinite(t.points)&&Number.isInteger(t.rank)).sort((a,b)=>a.rank-b.rank);
    const names=[issue.champion||champion?.name,issue.runnerUp],scores=[issue.winningPoints??champion?.finalScore,issue.losingPoints];
    const final=names.every(Boolean)&&scores.every(Number.isFinite)?'<div class="ed-final-score">'+names.map((name,i)=>
      '<div><small>'+(i?'Runner-up':'Champion')+'</small><b>'+m.esc(name)+'</b><strong>'+m.fmt(scores[i],2)+'</strong></div>').join('')+'</div>':'<h3>'+m.esc(names[0]||'Champion unavailable')+'</h3>';
    result.innerHTML='<article class="season-champion"><small>'+year+' championship</small>'+final+
      m.stats([['Final margin',m.fmt(issue.margin??champion?.margin,2)],['Season record',champion?.record||'—']])+
      '<button type="button" data-ed-season-study>Study the championship fingerprint →</button></article>'+
      (field.length?'<h4>Regular-season scoring</h4>'+field.map(t=>'<div class="record-row"><b>#'+m.esc(t.rank)+'</b><span>'+m.esc(t.name)+'</span><strong>'+m.fmt(t.points,1)+' pts</strong></div>').join(''):'<p>No season scoring rows in this edition.</p>');
    result.querySelector('[data-ed-season-study]').onclick=()=>{if(current())void openReportExhibit('fingerprint',null,payload);};
  }catch(error){if(current())result.textContent=error.message||'The season could not be opened.';}
  finally{if(current())button.disabled=false;}

}
async function openReportExhibit(id,right=null,seasonFile=null,archiveYear=null){
  if(!mobileArchive.some(entry=>entry[0]===id))return;
  fsfflReportState.kind='history';
  const panel=reportPanel();if(!panel)return;
  panel.innerHTML=reportSwitcher()+'<button type="button" class="secondary-button nx-exhibit-back" data-report-kind="history">← Back to Record Book</button>'+
    '<article class="studio" data-report-exhibit aria-label="League history">Reading league evidence…</article>';
  wireReportSwitcher();
  const exhibit=panel.querySelector('[data-report-exhibit]');
  await window.fsfflOpenStudio(exhibit,state.context,true,id,right,seasonFile,archiveYear);
  if(exhibit.isConnected)placeReportNavigation();
}
function managedTeamId(){return state?.context?.team_id||null}

const reportLibraries = new Map();
function loadReportLibrary(name) {
  if (!reportLibraries.has(name)) {
    const pending = fetch(`/static/${name}.json`).then(response => {
      if (!response.ok) throw new Error('Report library unavailable');
      return response.json();
    }).catch(() => {
      reportLibraries.delete(name);
      return {};
    });
    reportLibraries.set(name, pending);
  }
  return reportLibraries.get(name);
}

function loadReportVoice() { return loadReportLibrary('report_voice'); }

function reportLinePicker(bank, edition) {
  const used = new Set();
  return (cue, subject, eligible = () => true) => {
    const pool = bank?.[cue];
    if (!Array.isArray(pool)) return '';
    const lines = pool.filter(line => !used.has(line) && eligible(line));
    if (!lines.length) return '';
    let hash = 2166136261;
    for (const character of `${edition}:${cue}:${subject}`) {
      hash = Math.imul(hash ^ character.codePointAt(0), 16777619);
    }
    const line = lines[(hash >>> 0) % lines.length];
    used.add(line);
    return line;
  };
}

function reportVoiceForEdition(bank, edition) {
  const pickLine = reportLinePicker(bank, edition);
  return (cue, subject, fact) => {
    const line = pickLine(cue, subject);
    return `<p class="report-voice">${reportEsc(fact)}${line?` <strong>${reportEsc(line)}</strong>`:''}</p>`;
  };
}

function powerEditionVoice(ranked, leagueSize, pickLine) {
  if (ranked.length < 3 || ranked.length !== leagueSize) return '';
  const [leader, next, third] = ranked;
  const wins = view => reportOutcome(view).expected_wins;
  const title = view => reportOutcome(view).championship_probability;
  const gap = wins(leader) - wins(next);
  const identity = ranked.map(view => view.team_id).sort().join(':');
  if (gap > .01 && ranked.every(view => Number.isFinite(title(view)) &&
      !reportOutcome(view).championship_unavailability_reason)) {
    const titleRanked = [...ranked].sort((a,b) => title(b) - title(a));
    const favorite = titleRanked[0];
    if (favorite !== leader && title(favorite) - title(titleRanked[1]) >= .01) {
      return pickLine('splitFavorites', identity,
        `${leader.display_name} leads at ${reportNum(wins(leader),2)} projected wins. ${favorite.display_name} has the best title odds at ${reportPct(title(favorite),1)}.`);
    }
  }
  if (gap >= 1) return pickLine('clearLeader', identity,
    `${leader.display_name} is ${reportNum(gap,2)} projected wins ahead of ${next.display_name}.`);
  const spread = wins(leader) - wins(third);
  if (spread <= .25) return pickLine('crowdedTop', identity,
    `The top three teams are within ${reportNum(spread,2)} projected wins of one another.`);
  return '';
}

function guideEditionVoice(views, pickLine) {
  const notes = new Map();
  const lineups = views.map(view => {
    const starters = (view.players || []).filter(player => player.projected_starter);
    const age = starters.length && starters.every(player => Number.isFinite(player.age_years))
      ? preseasonStarterAge(view) : null;
    return {view, age, count: starters.length};
  });
  if (lineups.length >= 3 && lineups.every(row => row.age != null && row.count === lineups[0].count)) {
    lineups.sort((a,b) => a.age-b.age);
    const [young, secondYoung] = lineups;
    const old = lineups.at(-1);
    if (old.age - young.age >= 2 && secondYoung.age - young.age >= .5) {
      notes.set(young.view.team_id, pickLine('youngLineup', young.view.team_id,
        `The projected starters average ${reportNum(young.age,1)} years old, the youngest in the league.`));
    }
    if (old.age - young.age >= 2 && old.age - lineups.at(-2).age >= .5) {
      notes.set(old.view.team_id, pickLine('veteranLineup', old.view.team_id,
        `The projected starters average ${reportNum(old.age,1)} years old, the oldest in the league.`));
    }
  }
  for (const view of views) {
    if (notes.has(view.team_id)) continue;
    const firsts = reportFirstRoundCount(view);
    if (firsts >= 4) notes.set(view.team_id, pickLine('firstRoundStockpile', view.team_id,
      `${view.display_name} has ${firsts} first-round picks on the books.`));
  }
  return notes;
}

function reportFirstRoundCount(view) {
  return new Set((view.draft_picks || []).map(row=>row?.pick)
    .filter(pick=>pick?.round===1 && pick.pick_id).map(pick=>pick.pick_id)).size;
}

function reportNarrativeForEdition(bank, edition) {
  const select = reportLinePicker(bank, edition);
  return (angle, subject, facts) => {
    const template = select(angle, subject, candidate=>[...candidate.matchAll(/\{(\w+)\}/g)]
      .every(([, key])=>{
        const value = facts[key];
        return Object.hasOwn(facts,key) && (Number.isFinite(value) || typeof value==='string' && value.trim());
      }));
    if (!template) return null;
    const [headline, body] = template.replace(/\{(\w+)\}/g, (_, key)=>facts[key]).split('\n');
    return {angle, headline, body};
  };
}

const reportPositionNames = {QB:'quarterback', RB:'running back', WR:'wide receiver', TE:'tight end'};
function preseasonStarterExposure(view) {
  const lineup = view.optimized_lineup;
  const utility = view.utility;
  const resilience = utility?.roster_resilience;
  const drop = resilience?.largest_single_player_lineup_drop;
  const drivers = resilience?.largest_single_player_lineup_drop_player_ids;
  if (!lineup?.as_of || lineup.as_of!==utility?.as_of || lineup.team_id!==view.team_id ||
      resilience?.team_id!==view.team_id || !lineup.assignments?.length ||
      lineup.unfilled_slots?.length!==0 || lineup.missing_forecast_player_ids?.length!==0 ||
      resilience.missing_forecast_count!==0 || resilience.starter_count!==lineup.assignments.length ||
      drivers?.length!==1 || !Number.isFinite(drop) || !Number.isFinite(lineup.expected_points) ||
      lineup.expected_points<=0 || drop/lineup.expected_points<.14 || drop>lineup.expected_points) return null;
  const period = lineup.horizon==='rest_of_season' ? 'rest of the season'
    : lineup.horizon==='season' ? 'season' : null;
  if (!period || !lineup.assignments.some(row=>row.player_id===drivers[0])) return null;
  const player = view.players?.find(row=>row.player_id===drivers[0])?.full_name;
  return player ? {player, period, loss:Math.floor(drop)} : null;
}

function reportDraftFirsts(view) {
  const firsts = (view.draft_picks || []).map(row=>row?.pick).filter(pick=>
    pick?.round===1 && pick.league_id===view.context?.league_id &&
    pick.pick_id && Number.isInteger(pick.season));
  return [...new Map(firsts.map(pick=>[pick.pick_id,pick])).values()];
}

function reportNearestDraftClass(views) {
  const context = views[0]?.context;
  if (!context?.league_state_id || !context.league_id || !views.every(view=>
    view.context?.league_state_id===context.league_state_id &&
    view.context.league_id===context.league_id && Array.isArray(view.draft_picks))) return null;
  const years = views.flatMap(view=>reportDraftFirsts(view).map(pick=>pick.season));
  return years.length ? Math.min(...years) : null;
}

// Describe roster construction alongside the published football outlook.
// Ages and owned picks describe the options the team has today.
function reportTeamWindowNarrative(view, draftYear) {
  const utility = view.utility;
  const outlook = utility?.calculated_competitive_state;
  const outcome = utility?.competitive_outcome;
  if (!view.context?.league_state_id || !view.context.league_id || !utility || !outcome ||
      utility.team_id!==view.team_id || outcome.team_id!==view.team_id || outcome.playoff_unavailability_reason ||
      !Number.isFinite(outcome.playoff_probability)) return null;

  const lineup = view.optimized_lineup;
  const starters = (view.players || []).filter(player=>player.projected_starter);
  const evaluatedLineup = utility.as_of && lineup?.as_of===utility.as_of &&
    lineup.team_id===view.team_id && starters.length>=3 &&
    lineup.assignments?.length===starters.length && lineup.unfilled_slots?.length===0 &&
    lineup.missing_forecast_player_ids?.length===0 && starters.every(player=>
      Number.isFinite(player.age_years) && lineup.assignments.some(row=>row.player_id===player.player_id));
  const young = evaluatedLineup ? starters.filter(player=>player.age_years<=25).length : 0;
  const veterans = evaluatedLineup ? starters.filter(player=>player.age_years>=29).length : 0;
  const youngCore = young>starters.length/2;
  const veteranCore = veterans>=3 && veterans>=starters.length/3;
  const firsts = reportDraftFirsts(view);
  const nextFirst = firsts.length ? Math.min(...firsts.map(pick=>pick.season)) : null;
  const nearFirsts = firsts.filter(pick=>pick.season===draftYear).length;
  const laterFirst = Number.isInteger(draftYear) && nextFirst>draftYear;
  const facts = {young, veterans, starters:starters.length, nextFirst, draftYear, nearFirsts};

  if (outlook==='contender') {
    if (veteranCore && laterFirst) return ['windowVeteranDelayedPicks', facts];
    if (youngCore && nearFirsts>=2) return ['windowYoungContenderWithPicks', facts];
    if (youngCore && laterFirst) return ['windowYoungContenderLaterPicks', facts];
    if (veteranCore) return ['windowVeteranContender', facts];
    if (laterFirst) return ['windowContenderLaterPicks', facts];
    if (youngCore) return ['windowYoungContender', facts];
  }
  if (outlook==='competitive' || outlook==='developing') {
    const playoffs = reportPct(outcome.playoff_probability);
    if (nearFirsts>=2 && outlook==='competitive') return ['windowCompeteAndRetool', {...facts, playoffs}];
    if (outlook==='developing' && nearFirsts>=2) return ['windowDevelopingWithPicks', facts];
    if (youngCore && outlook==='competitive') return ['windowCompetitiveYoungCore', facts];
    if (youngCore) return ['windowDevelopingYoungCore', facts];
    if (outlook==='competitive' && laterFirst) return ['windowCompetitiveLaterPicks', facts];
  }
  if (outlook==='rebuilding') {
    if (nearFirsts>=2 && youngCore) return ['windowRebuildYoungCore', facts];
    if (nearFirsts>=2) return ['windowRebuildDraftCapital', facts];
    if (youngCore) return ['windowRebuildYoungStarters', facts];
    if (laterFirst) return ['windowRebuildLaterPicks', facts];
  }
  return null;
}

function preseasonNarratives(view, leagueSize, tellStory, draftYear=null) {
  const stories = [];
  const team = view.display_name;
  const add = (angle, facts) => {
    const story = tellStory(angle, view.team_id, {team, ...facts});
    if (story) stories.push(story);
    return Boolean(story);
  };
  const groups = (view.position_strengths || []).filter(row=>row.team_id===view.team_id &&
    row.team_count===leagueSize && Object.hasOwn(reportPositionNames,row.position) &&
    Number.isFinite(row.strength_index) && row.league_rank>=1 && row.league_rank<=leagueSize)
    .sort((a,b)=>b.strength_index-a.strength_index);
  const outcome = reportOutcome(view);
  const playoff = !outcome?.playoff_unavailability_reason ? outcome?.playoff_probability : null;
  const title = !outcome?.championship_unavailability_reason ? outcome?.championship_probability : null;
  const bye = !outcome?.bye_unavailability_reason ? outcome?.bye_probability : null;
  const [top, nextTop] = groups.filter(row=>row.strength_index>=110 && row.league_rank<=Math.ceil(leagueSize/3));
  const [low, nextLow] = [...groups].reverse().filter(row=>row.strength_index<=90 && row.league_rank>Math.floor(leagueSize*2/3));
  const position = row => ({position:reportPositionNames[row.position], rank:row.league_rank});
  const pair = (first, second) => ({
    firstPosition:reportPositionNames[first.position], firstRank:first.league_rank,
    secondPosition:reportPositionNames[second.position], secondRank:second.league_rank,
  });
  const exposure = preseasonStarterExposure(view);
  if (exposure) add('starterExposure', exposure);
  if (!stories.length && low && title>=.18 && !nextLow) add('contenderWeakSpot', {...position(low), title:reportPct(title)});
  if (!stories.length && top && low) add('positionContrast', {
    strong:reportPositionNames[top.position], strongRank:top.league_rank,
    weak:reportPositionNames[low.position], weakRank:low.league_rank,
  });
  if (!stories.length && nextTop) add('multipleStrengths', pair(top,nextTop));
  if (!stories.length && nextLow) add('multipleNeeds', pair(low,nextLow));
  if (!stories.length && top) add('positionStrength', position(top));
  if (!stories.length && low) add('positionNeed', position(low));

  const firsts = reportFirstRoundCount(view);
  const outlook = [
    firsts>=4 && (playoff>=.6 ? ['competeWithPicks', {firsts, playoffs:reportPct(playoff)}] : ['draftLeverage', {firsts}]),
    bye>=.5 && title>=.08 && ['byeAdvantage', {bye:reportPct(bye), title:reportPct(title)}],
    playoff>=.65 && Number.isFinite(title) && title<=.15 && ['playoffPath', {playoffs:reportPct(playoff), title:reportPct(title)}],
    title>=.18 && Number.isFinite(outcome.expected_wins) && stories[0]?.angle!=='contenderWeakSpot'
      && ['titleContender', {wins:reportNum(outcome.expected_wins), title:reportPct(title)}],
    playoff>0 && playoff<=.2 && ['playoffLongShot', {playoffs:reportPct(playoff)}],
  ];
  const starters = (view.players || []).filter(player=>player.projected_starter);
  if (starters.length>=3 && starters.every(player=>Number.isFinite(player.age_years)) &&
      starters.length===view.optimized_lineup?.assignments?.length && view.optimized_lineup.unfilled_slots?.length===0) {
    const age = preseasonStarterAge(view);
    if (age<=25) outlook.push(['youngStarterGroup', {starters:starters.length, age:reportNum(age)}]);
  }
  const windowStory = reportTeamWindowNarrative(view,draftYear);
  if (!windowStory || !add(...windowStory)) {
    outlook.some(candidate=>candidate && add(...candidate));
  }
  return stories;
}

async function loadTeamReport(){
  if(!managedTeamId()){renderReportMessage('My Team Report','Select a team first.');return}
  const[team,teamViews,values]=await Promise.all([api('/api/my-team'),api('/api/league/team-views'),state.context?.value_ready?api('/api/values').catch(()=>null):Promise.resolve(null)]);fsfflReportState.team=team;fsfflReportState.teamViews=teamViews;fsfflReportState.values=values;renderTeamReport();
}
function renderTeamReport(){if(fsfflReportState.kind!=='team')return;const panel=reportPanel(),view=fsfflReportState.team,outcome=reportOutcome(view);if(!panel||!view)return;const starters=(view.players||[]).filter(p=>p.projected_starter),reserves=(view.players||[]).filter(p=>!p.projected_starter);const winRank=reportRank(view.team_id,v=>reportOutcome(v)?.expected_wins),playoffRank=reportRank(view.team_id,v=>reportOutcome(v)?.playoff_probability),titleRank=reportRank(view.team_id,v=>reportOutcome(v)?.championship_probability),scoringRank=reportRank(view.team_id,v=>v.utility?.optimized_lineup?.expected_points);panel.innerHTML=`${reportSwitcher()}<div class="report-title"><p class="eyebrow">Team Snapshot</p><h2>${reportEsc(view.display_name)}</h2><p class="lead">A readable snapshot of the current authoritative team view. No report-only score or adjustment is added here.</p></div><div class="report-state-strip"><div><span>Calculated state</span><strong class="capitalize">${reportEsc(reportState(view.utility?.calculated_competitive_state))}</strong><small>Team Utility classification; separate from owner strategy.</small></div><div><span>Expected wins</span><strong>${reportNum(outcome?.expected_wins,2)}</strong><small>${reportRankText(winRank)}</small></div><div><span>Playoff odds</span><strong>${reportPct(outcome?.playoff_probability,1)}</strong><small>${reportRankText(playoffRank)}</small></div><div><span>Championship odds</span><strong>${reportPct(outcome?.championship_probability,1)}</strong><small>${reportRankText(titleRank)}</small></div></div><div class="report-callout"><strong>What this says about the team</strong><p>Current Simulation places this roster ${winRank?`#${winRank} in expected wins`: 'without a complete expected-wins rank'}, ${playoffRank?`#${playoffRank} in playoff odds`:'without a complete playoff rank'} and ${titleRank?`#${titleRank} in championship odds`:'without a complete title rank'}. Projected scoring ranks ${scoringRank?`#${scoringRank}`:'are unavailable'} using the authoritative optimized-lineup view.</p></div><section class="report-section"><h3>Projected lineup</h3>${reportSnapshotTable('Projected lineup')}<thead><tr><th>Slot</th><th>Player</th><th>Pos</th><th>Age</th><th>NFL season projection</th><th>FSFFL Cardinal Value</th><th>Broad Market percentile</th></tr></thead><tbody>${starters.map(p=>`<tr><td>${reportEsc(p.projected_lineup_slot||'Starter')}</td><td><strong>${reportEsc(p.full_name)}</strong></td><td>${reportEsc(p.position)}</td><td>${p.age_years==null?'—':reportNum(p.age_years,1)}</td><td>${reportProjection(p)}</td><td>${reportValue(p.player_id)}</td><td>${reportMarket(p.player_id)}</td></tr>`).join('')||'<tr><td colspan="7">No optimized lineup evidence.</td></tr>'}</tbody></table></div></section><section class="report-section"><h3>Bench / taxi / IR</h3>${reportSnapshotTable('Bench, taxi, and injured reserve')}<thead><tr><th>Slot</th><th>Player</th><th>Pos</th><th>Age</th><th>NFL season projection</th><th>FSFFL Cardinal Value</th><th>Broad Market percentile</th></tr></thead><tbody>${reserves.map(p=>`<tr><td>${reportEsc(p.roster_slot)}</td><td><strong>${reportEsc(p.full_name)}</strong></td><td>${reportEsc(p.position)}</td><td>${p.age_years==null?'—':reportNum(p.age_years,1)}</td><td>${reportProjection(p)}</td><td>${reportValue(p.player_id)}</td><td>${reportMarket(p.player_id)}</td></tr>`).join('')||'<tr><td colspan="7">No reserves.</td></tr>'}</tbody></table></div></section><section class="report-section"><h3>Pick inventory</h3><div class="report-pick-list">${(view.draft_picks||[]).map(row=>`<div><strong>${reportEsc(`${row.pick?.season||''} R${row.pick?.round||''}`)}</strong><span>${reportValue(row.pick?.pick_id)}</span></div>`).join('')||'<p>No picks exposed in the current view.</p>'}</div></section><details><summary>Model lineage</summary><p>State: ${reportEsc(view.context?.league_state_id||'—')}</p><p>Team view: ${reportEsc(view.view_model_version||'—')}</p><p>Utility: ${reportEsc(view.utility?.model_version||'—')}</p><p>Simulation: ${reportEsc(outcome?.simulation_model_version||'—')}</p><p>Value: ${reportEsc(fsfflReportState.values?.model_version||'—')}</p></details>`;wireReportSwitcher()}

async function loadLeagueReport(){const metrics=['expected_wins','playoff_probability','championship_probability','optimized_expected_points','asset_portfolio_mean','draft_pick_count'];const[specs,teamViews]=await Promise.all([Promise.all(metrics.map(metric=>api(`/api/league/chart?metric=${encodeURIComponent(metric)}`))),api('/api/league/team-views')]);fsfflReportState.leagueSpecs=Object.fromEntries(metrics.map((metric,index)=>[metric,specs[index]]));fsfflReportState.teamViews=teamViews;renderLeagueReport()}
function seriesRows(metric){return fsfflReportState.leagueSpecs?.[metric]?.series?.[0]?.points||[]}
function renderLeagueReport(){if(fsfflReportState.kind!=='league')return;const panel=reportPanel();if(!panel)return;const wins=[...seriesRows('expected_wins')].sort((a,b)=>(b.y??-Infinity)-(a.y??-Infinity));const playoff=new Map(seriesRows('playoff_probability').map(p=>[p.label,p.y])),title=new Map(seriesRows('championship_probability').map(p=>[p.label,p.y])),scoring=new Map(seriesRows('optimized_expected_points').map(p=>[p.label,p.y])),market=new Map(seriesRows('asset_portfolio_mean').map(p=>[p.label,p.y])),picks=new Map(seriesRows('draft_pick_count').map(p=>[p.label,p.y])),stateByName=new Map(reportLeagueViews().map(v=>[v.display_name,v.utility?.calculated_competitive_state||'unknown']));const managedName=state?.context?.teams?.find(t=>t.team_id===managedTeamId())?.display_name;panel.innerHTML=`${reportSwitcher()}<div class="report-title"><p class="eyebrow">League Snapshot</p><h2>Where every franchise stands</h2><p class="lead">A report view of the same read-only Analytics outputs used in League Comparison. It does not collapse competitive outcomes and franchise assets into a master score.</p></div>${reportSnapshotTable('League snapshot')}<thead><tr><th>Team</th><th>State</th><th>Expected wins</th><th>Playoff odds</th><th>Title odds</th><th>Projected scoring</th><th>Market portfolio</th><th>Pick inventory</th></tr></thead><tbody>${wins.map((row,index)=>`<tr class="${row.label===managedName?'managed-row':''}"><td><strong>${reportEsc(row.label)}</strong>${row.label===managedName?'<br><small>Your team</small>':''}</td><td class="capitalize">${reportEsc(reportState(stateByName.get(row.label)))}</td><td>${reportNum(row.y,2)}<br><small>#${index+1}</small></td><td>${reportPct(playoff.get(row.label),1)}</td><td>${reportPct(title.get(row.label),1)}</td><td>${reportNum(scoring.get(row.label),1)}</td><td>${market.has(row.label)?`${reportNum((market.get(row.label)||0)*100,1)} pct`:'—'}</td><td>${reportNum(picks.get(row.label),0)}</td></tr>`).join('')}</tbody></table></div><details><summary>What these metrics mean</summary><p>Expected wins, playoff odds and title odds are governed Simulation outputs when available. Projected scoring comes from optimized forecast lineups. Market portfolio is descriptive market-position evidence. Pick inventory remains a raw count here; this report does not invent a pick-value score.</p><p>Calculated state is Team Utility's league-relative classification and remains separate from owner strategic posture.</p></details>`;wireReportSwitcher()}

async function loadPowerRankings(){const[teamViews,values,voiceBank]=await Promise.all([api('/api/league/team-views'),state.context?.value_ready?api('/api/values').catch(()=>null):Promise.resolve(null),loadReportVoice()]);fsfflReportState.teamViews=teamViews;fsfflReportState.values=values;renderPowerRankings(voiceBank)}
function renderPowerRankings(voiceBank={}){if(fsfflReportState.kind!=='power')return;const panel=reportPanel();if(!panel)return;const ranked=reportLeagueViews().filter(view=>Number.isFinite(reportOutcome(view)?.expected_wins)).sort((a,b)=>reportOutcome(b).expected_wins-reportOutcome(a).expected_wins);const managed=managedTeamId();const voice=powerEditionVoice(ranked,reportLeagueViews().length,reportVoiceForEdition(voiceBank,'power'));panel.innerHTML=`${reportSwitcher()}<div class="report-title publication-title"><p class="eyebrow">FSFFL Power Rankings</p><h2>Who enters the season on top?</h2><p class="lead">Ranked by authoritative expected wins from NEXT-4 Simulation. Playoff odds, title odds and projected scoring explain the ranking; they are not blended into a hidden report score.</p></div>${voice}<div class="power-ranking-list">${ranked.map((view,index)=>{const outcome=reportOutcome(view),scoring=view.utility?.optimized_lineup?.expected_points;const topStarters=(view.players||[]).filter(p=>p.projected_starter).sort((a,b)=>(reportProjectionNumber(b)||0)-(reportProjectionNumber(a)||0)).slice(0,3);return `<article class="power-rank-card ${view.team_id===managed?'managed-rank':''}"><div class="power-rank-number">${index+1}</div><div class="power-rank-body"><div class="power-rank-heading"><div><h3>${reportEsc(view.display_name)}</h3><span class="capitalize">${reportEsc(reportState(view.utility?.calculated_competitive_state))}</span>${view.team_id===managed?'<small>Your team</small>':''}</div><strong>${reportNum(outcome.expected_wins,2)} wins</strong></div><div class="power-rank-metrics"><span>Playoffs <strong>${reportPct(outcome.playoff_probability,1)}</strong></span><span>Title <strong>${reportPct(outcome.championship_probability,1)}</strong></span><span>Projected scoring <strong>${reportNum(scoring,1)}</strong></span></div><p>${topStarters.length?`Projected lineup headliners: ${topStarters.map(p=>reportEsc(p.full_name)).join(', ')}.`:'Projected lineup details are incomplete.'}</p></div></article>`}).join('')||'<p>No Simulation-backed team rankings are available yet.</p>'}</div><details><summary>Definitions</summary><dl><dt>Expected wins</dt><dd>Projected final regular-season wins. This sets the ranking order.</dd><dt>Playoff and title odds</dt><dd>Chances of making the playoffs or winning the championship.</dd></dl></details>`;wireReportSwitcher()}

async function loadPreseasonGuide(){const[teamViews,values,voiceBank,narrativeBank]=await Promise.all([api('/api/league/team-views'),state.context?.value_ready?api('/api/values').catch(()=>null):Promise.resolve(null),loadReportVoice(),loadReportLibrary('report_narratives')]);fsfflReportState.teamViews=teamViews;fsfflReportState.values=values;renderPreseasonGuide(voiceBank,narrativeBank)}
function preseasonTopAssets(view){return (view.players||[]).map(player=>({player,value:reportValueNumber(player.player_id)})).filter(row=>row.value!=null).sort((a,b)=>b.value-a.value).slice(0,3)}
function preseasonStarterAge(view){const ages=(view.players||[]).filter(p=>p.projected_starter&&typeof p.age_years==='number').map(p=>p.age_years);return ages.length?ages.reduce((sum,value)=>sum+value,0)/ages.length:null}
function renderPreseasonGuide(voiceBank={},narrativeBank={}){if(fsfflReportState.kind!=='preseason')return;const panel=reportPanel();if(!panel)return;const views=[...reportLeagueViews()].sort((a,b)=>(reportOutcome(b)?.expected_wins??-Infinity)-(reportOutcome(a)?.expected_wins??-Infinity));const managed=managedTeamId();const draftYear=reportNearestDraftClass(views);const pickLine=reportVoiceForEdition(voiceBank,'preseason');const voice=guideEditionVoice(views,pickLine);const tellStory=reportNarrativeForEdition(narrativeBank,`preseason:${views[0]?.context?.as_of||''}`);const ranked=views.filter(view=>Number.isFinite(reportOutcome(view)?.expected_wins));const outlook=powerEditionVoice(ranked,views.length,pickLine);panel.innerHTML=`${reportSwitcher()}<div class="report-title publication-title"><p class="eyebrow">Current scouting guide</p><h2>The league, team by team</h2><p class="lead">Where each team can win games, what might hold it back, and which options it has for the next draft.</p></div>${outlook}<div class="preseason-grid">${views.map((view,index)=>{const outcome=reportOutcome(view),starters=(view.players||[]).filter(p=>p.projected_starter),topAssets=preseasonTopAssets(view),starterAge=preseasonStarterAge(view);const stories=preseasonNarratives(view,views.length,tellStory,draftYear);const topProjected=[...starters].sort((a,b)=>(reportProjectionNumber(b)||-Infinity)-(reportProjectionNumber(a)||-Infinity)).slice(0,4);return `<article class="preseason-team ${view.team_id===managed?'managed-guide':''}"><div class="preseason-team-head"><div><p class="eyebrow">${Number.isFinite(outcome?.expected_wins)?`Projected wins · #${index+1}`:'Projected wins unavailable'}</p><h3>${reportEsc(view.display_name)}</h3>${view.team_id===managed?'<small>Your team</small>':''}</div><span class="status-chip capitalize">${reportEsc(reportState(view.utility?.calculated_competitive_state))}</span></div><div class="preseason-kpis"><span>Wins <strong>${reportNum(outcome?.expected_wins,2)}</strong></span><span>Playoffs <strong>${reportPct(outcome?.playoff_probability,1)}</strong></span><span>Title <strong>${reportPct(outcome?.championship_probability,1)}</strong></span><span>Starter age <strong>${reportNum(starterAge,1)}</strong></span></div>${stories.map(story=>`<div class="preseason-copy" data-preseason-story="${story.angle}"><strong>${reportEsc(story.headline)}</strong><p>${reportEsc(story.body)}</p></div>`).join('')}${stories.some(story=>story.angle.startsWith('window')||['competeWithPicks','draftLeverage','youngStarterGroup'].includes(story.angle))?'':voice.get(view.team_id)||''}<div class="preseason-copy"><strong>Projected lineup leaders</strong><p>${topProjected.map(p=>`${reportEsc(p.full_name)} (${reportProjection(p)})`).join(' · ')||'Forecast evidence incomplete.'}</p></div><div class="preseason-copy"><strong>Most valuable current assets</strong><p>${topAssets.map(row=>`${reportEsc(row.player.full_name)} (${reportValue(row.player.player_id)})`).join(' · ')||'Cardinal Value evidence incomplete.'}</p></div><div class="preseason-copy"><strong>Draft capital</strong><p>${(view.draft_picks||[]).length} future pick(s) exposed in the current canonical team view.</p></div></article>`}).join('')}</div><details><summary>Definitions</summary><dl><dt>Projected wins</dt><dd>Expected regular-season wins from the saved preseason outlook.</dd><dt>Player projections</dt><dd>Expected production for the full NFL season.</dd><dt>Starter age</dt><dd>Average age of projected starters with a known age.</dd></dl></details>`;wireReportSwitcher()}

async function loadEvidenceReport(){const[status,values]=await Promise.all([api('/api/intelligence/status'),state.context?.value_ready?api('/api/values').catch(()=>null):Promise.resolve(null)]);fsfflReportState.status=status;fsfflReportState.values=values;renderEvidenceReport()}
function renderEvidenceReport(){if(fsfflReportState.kind!=='evidence')return;const panel=reportPanel(),status=fsfflReportState.status,values=fsfflReportState.values;if(!panel)return;const stages=status?.stages||[];panel.innerHTML=`${reportSwitcher()}<div class="report-title"><p class="eyebrow">Evidence & Sources</p><h2>What is powering this beta</h2><p class="lead">Inspect current pipeline readiness, source coverage and model lineage without digging through developer output.</p></div><div class="report-source-grid">${stages.map(stage=>`<div><strong>${reportEsc(stage.stage.replaceAll('_',' '))}</strong><span>${reportEsc(stage.readiness)}</span><small>${reportEsc(stage.message)}</small></div>`).join('')}</div><section class="report-section"><h3>Value evidence</h3><p><strong>Loaded sources:</strong> ${reportEsc((values?.successful_sources||[]).join(', ')||'—')}</p><p><strong>Unavailable / partial:</strong> ${reportEsc((values?.failed_sources||[]).join(', ')||'None')}</p><p><strong>Model:</strong> ${reportEsc(values?.model_version||'—')}</p><p><strong>Cardinal player coverage:</strong> ${values?.cardinal_player_coverage==null?'—':reportPct(values.cardinal_player_coverage,1)}</p></section>`;wireReportSwitcher()}

let seasonAnnualScript;
async function loadSeasonAnnual(kind){
  await lazyProductScript('fsfflSeasonAnnual','/static/season_annual.js','Unable to load the annual',
    ()=>seasonAnnualScript,value=>seasonAnnualScript=value).catch(error=>{seasonAnnualScript=null;throw error});
  if(fsfflReportState.kind===kind)window.fsfflSeasonAnnual.home(kind);
}

let championshipMagazineScript;
async function loadChampionshipMagazine(){
  if (!window.fsfflChampionshipMagazine || !window.fsfflReportCharts) {
    championshipMagazineScript ??= Promise.all(
      [['report_charts','fsfflReportCharts'],['championship_magazine','fsfflChampionshipMagazine']]
        .filter(([,name])=>!window[name])
        .map(([asset])=>new Promise((resolve,reject)=>{
          const script=document.createElement('script');
          script.src=`/static/${asset}.js`;
          script.onload=resolve;
          script.onerror=()=>reject(new Error('The championship magazine could not load.'));
          document.head.append(script);
        }))
    ).catch(error=>{championshipMagazineScript=null;throw error});
    await championshipMagazineScript;
  }
  if(fsfflReportState.kind==='championship')window.fsfflChampionshipMagazine.home();
}

function renderReportMessage(title,message){const panel=reportPanel();if(panel){panel.innerHTML=`${reportSwitcher()}<div class="report-title"><p class="eyebrow">Reports</p><h2>${reportEsc(title)}</h2><p class="lead">${reportEsc(message)}</p></div>`;wireReportSwitcher()}}
async function loadReportKind(){const requested=fsfflReportState.kind;
  if(window.fsfflStudioEnabled && requested==='library'){
    const panel=reportPanel();
    if(panel){panel.innerHTML=reportSwitcher()+reportLibrary();wireReportSwitcher();void window.fsfflWeeklyCover(panel.querySelector('.cover-form'),state.context);}
    return;
  }
  if(window.fsfflStudioEnabled&&requested==='history'){
    const panel=reportPanel();
    if(panel){
      panel.innerHTML=reportSwitcher()+mobileRecordBook();
      wireReportSwitcher();
      const reader=panel.querySelector('[data-season-reader]');
      wireSeasonReader(reader);
      wireRecordBookChapters(panel,reader);
      void preloadRecordBook(panel.querySelector('[data-nx-record-preview]'),reader);
    }
    return;
  }
  if (window.fsfflStudioEnabled && requested==='studio') {
    const panel=reportPanel();
    if(!panel)return;
    panel.innerHTML=reportSwitcher()+'<article class="studio" aria-label="Analytics Studio">Reading league evidence…</article>';
    wireReportSwitcher();
    await window.fsfflOpenStudio(panel.querySelector('.studio'),state.context,requested==='history');
    placeReportNavigation();
    return;
  }
  if(fsfflReportState.kind==='trades'){tradeEditionHome();return}renderReportMessage('Building report…','Loading current governed evidence.');try{if(fsfflReportState.kind==='team')await loadTeamReport();else if(fsfflReportState.kind==='league')await loadLeagueReport();else if(fsfflReportState.kind==='power')await loadPowerRankings();else if(fsfflReportState.kind==='weekly')await loadWeeklyEdition();else if(fsfflReportState.kind==='championship')await loadChampionshipMagazine();else if(['almanac','review'].includes(requested))await loadSeasonAnnual(requested);else if(fsfflReportState.kind==='preseason')await loadPreseasonGuide();else await loadEvidenceReport()}catch(error){if(requested===fsfflReportState.kind)renderReportMessage('Report unavailable',error.message)}}
let weeklyEditionScriptPromise = null;
let weeklyPdfScriptPromise = null;
const reportPdfAssetRevision = 'report-device-pdf-20261210';
async function loadWeeklyEdition() {
  const panel = reportPanel();
  const loading = panel?.querySelector('.lead');
  const leagueId = state.context?.league_id;
  const active = () => loading?.isConnected && fsfflReportState.kind === 'weekly' && state.context?.league_id === leagueId;
  try {
    const [issue, voiceBank] = await Promise.all([
      api('/api/reports/weekly', {method:'POST'}),
      loadReportVoice(),
      lazyProductScript('fsfflWeeklyReportMarkup', '/static/weekly_report.js', 'Unable to open The Weekly',
        () => weeklyEditionScriptPromise, value => weeklyEditionScriptPromise = value, 'weekly-fixed-pdf-20261209')
        .catch(error => {weeklyEditionScriptPromise = null; throw error}),
    ]);
    if (!active()) return;
    panel.innerHTML = reportSwitcher() + window.fsfflWeeklyReportMarkup(issue, voiceBank);
    wireReportSwitcher();
    const article = panel.querySelector('.weekly-edition');
    const pdfButton = article.querySelector('[data-print-weekly]');
    pdfButton.onclick = async () => {
      if (pdfButton.disabled) return;
      pdfButton.disabled = true;
      pdfButton.textContent = 'Preparing PDF…';
      try {
        await lazyProductScript('fsfflSaveWeeklyPdf', '/static/weekly_pdf.js',
          'Unable to load the Weekly PDF exporter',
          () => weeklyPdfScriptPromise, value => weeklyPdfScriptPromise = value, reportPdfAssetRevision);
        pdfButton.textContent = 'Save PDF';
        pdfButton.disabled = false;
        await window.fsfflSaveWeeklyPdf(article, pdfButton);
      } catch (error) {
        weeklyPdfScriptPromise = null;
        pdfButton.textContent = 'Retry PDF';
        pdfButton.disabled = false;
      }
    };
  } catch (error) {
    if (active()) throw error;
  }
}
function tradeEditionHome(){
  const panel=reportPanel();
  panel.innerHTML=reportSwitcher()+'<section class="report-title"><p class="eyebrow">The trade annual</p><h2>Trades Are Dead</h2><p class="lead">Every deal, both sides, and two grades to argue about.</p><button type="button" class="primary-button" id="create-trade-edition">Create this season’s report</button> <button class="secondary-button" id="archive-trade-edition">Use archived calls where available</button></section>';
  wireReportSwitcher();
  panel.querySelector('#create-trade-edition').addEventListener('click',()=>generateTradeEdition());
  panel.querySelector('#archive-trade-edition').onclick=()=>generateTradeEdition(true);
}
const annualMarks=['DISASTER','DUMPSTER','OOF','FAIR','NICE','ON FIRE','NUCLEAR'];
const annualSymbols=['☠','▾','↓','◆','↑','♨','✹'];
const annualStyle=`
.annual{--ink:#172332;--navy:#101924;--gold:#dda945;--line:#dce2e6;--muted:#495666;background:#fff;color:var(--ink);font:16px/1.5 system-ui,sans-serif;text-align:left;border:1px solid var(--line);border-radius:14px;overflow:hidden}
.annual *{box-sizing:border-box}
.annual h2,.annual h3,.annual h4,.annual p{color:inherit;margin:0 0 .55em}
.annual h3{font:700 clamp(25px,4vw,39px)/1.08 Georgia,serif;letter-spacing:-.025em}
.annual h4{font-size:1.03em}
.annual .annual-cover{background:linear-gradient(124deg,var(--navy) 70%,#1b2939);color:#fff;padding:clamp(24px,6vw,64px);border-bottom:5px solid var(--gold)}
.annual .mast{color:#fff;font:900 clamp(54px,10vw,110px)/.86 system-ui;letter-spacing:-.065em;margin:.6em 0 .22em}
.annual .annual-cover h3{font-size:clamp(18px,4vw,28px);color:#f2be5b}
.annual .cover-rule{width:42px;height:3px;background:var(--gold);margin-bottom:14px}
.annual .kicker{font:800 11px/1.4 system-ui;letter-spacing:.14em;text-transform:uppercase;color:#82570b}
.annual .annual-cover .kicker{color:#f2be5b}
.annual .cover-action{display:inline-block;margin-top:24px;padding:8px 14px;border:1px solid #a7b1bc;border-radius:6px;background:transparent;color:white;cursor:pointer;text-decoration:none;font:inherit}
.annual .annual-export-controls .weekly-pdf-status{color:#fff;font-size:.88em;margin-top:10px}
.annual .spread{padding:26px clamp(16px,4vw,42px);border-bottom:1px solid var(--line)}
.annual .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,238px),1fr));gap:14px}
.annual .metric-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,95px),1fr));gap:8px;margin:18px 0}
.annual .metric{padding:10px;background:#f1f4f6;border-radius:6px}
.annual .metric b{display:block;font-size:1.65em;line-height:1.05;font-variant-numeric:tabular-nums}
.annual .award,.annual .feature{padding:12px;background:#f1f4f6;border-top:3px solid var(--gold);border-radius:4px}
.annual .calendar{display:flex;gap:6px;align-items:end;min-height:98px;margin:10px 0 16px}
.annual .month{flex:1;min-width:0;text-align:center;font-size:10px}
.annual .month b{display:block;background:#243348;color:#fff;border-radius:3px 3px 0 0}
.annual .month.peak b{background:#e5b452;color:#101924}
.annual .ranking{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.84em;color:var(--ink)}
.annual .ranking th,.annual .ranking td{padding:5px 7px;text-align:left}
.annual .ranking thead{background:var(--navy);color:#fff}
.annual .ranking tbody tr:nth-child(odd){background:#f1f4f6}
.annual .ranking td:not(:first-child),.annual .ranking th:not(:first-child){text-align:right}
.annual .small{font-size:.82em;color:var(--muted)}
.annual .pill{display:inline-block;border-radius:4px;background:#e9edf1;color:#243348;padding:3px 6px;font:800 10px/1.4 system-ui;white-space:nowrap;vertical-align:middle}
.annual .up{background:#d9ede3;color:#184530}.annual .down{background:#f7e1d7;color:#782e15}
.annual .grade-key{display:flex;flex-wrap:wrap;gap:5px;margin:12px 0 16px}
.annual .deal{margin:9px 0;border:1px solid var(--line);border-radius:6px;background:#fff}
.annual summary{cursor:pointer;padding:10px 12px;font-weight:750}
.annual .deal time{display:block;margin:2px 0 0 16px;color:var(--muted);font-size:.8em;font-weight:500}
.annual .legs{padding:0 12px 10px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,208px),1fr));gap:8px}
.annual .leg{padding:10px;background:#f1f4f6;border-radius:5px;overflow-wrap:anywhere}
.annual .marks{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:.8em;margin-bottom:8px}
.annual .marks span{white-space:nowrap}
.annual .argument{margin:0 12px 12px;padding:8px 10px;border-left:3px solid var(--gold);background:#fcf5e7;font-family:Georgia,serif}
.annual .features .grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}
.annual .feature{padding:14px;color:var(--ink);overflow-wrap:anywhere}
.annual .feature h4{font:700 1.25em/1.12 Georgia,serif}
.annual .feature-terms{margin:0 0 10px;padding-left:18px;font-size:.85em}
.annual .feature a,.annual .latest a{color:#204f70;font-size:.85em;font-weight:750}
.annual .watch{border-top:1px solid #cdd4dc;padding-top:8px;font-size:.86em}
.annual .latest{margin-top:14px;border-left:3px solid var(--gold);padding:8px 11px;background:#f7f3eb}
.annual .ledger-filter{display:flex;flex-wrap:wrap;gap:7px 12px;align-items:center;margin:12px 0}
.annual select{min-height:42px;max-width:100%;padding:6px;border:1px solid #aab6c2;border-radius:5px;background:#fff;color:var(--ink)}
.annual .deal-heading{overflow-wrap:anywhere}
.annual .deal-dek{display:block;padding-left:16px;font-weight:500;font-size:.8em;color:var(--muted)}
.annual .scorecard-switch{display:none}
.annual .scorecard-panels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.annual .ranking-board{margin-bottom:12px;min-width:0}
.annual .ranking{table-layout:fixed}
#generic-screen .annual .ranking{min-width:0}
.annual .ranking th,.annual .ranking td{color:inherit;font-size:inherit}
.annual .ranking th{text-transform:none;letter-spacing:normal}
.annual .ranking th[scope="row"],.annual .ranking th.franchise-column{text-align:left;overflow-wrap:anywhere}
.annual .ranking th:first-child,.annual .ranking td:first-child{text-align:right;width:2rem}
.annual .ranking th:nth-child(3),.annual .ranking th:nth-child(4){width:3.2rem}
.annual .franchise-compare{padding:10px;background:#f1f4f6;border-radius:5px;margin:12px 0}
.annual .franchise-compare label{display:block;font-weight:750}
.annual .franchise-compare output{display:flex;flex-wrap:wrap;gap:6px 12px;margin-top:7px}
.annual .franchise-compare output span{overflow-wrap:anywhere}
.annual .chart-block{min-width:0}
@media screen and (max-width:700px){
  .annual .scorecard-switch{display:flex;margin:12px 0;border:1px solid #c6cfd6;border-radius:6px}
  .annual .scorecard-switch button{flex:1;margin:0;min-height:44px;background:#fff;color:var(--ink);border:0;border-radius:5px;font:700 .9rem system-ui;cursor:pointer}
  .annual .scorecard-switch [aria-pressed="true"]{background:var(--navy);color:#fff}
  .annual .scorecard-panels{display:block}
  .annual .scorecard[data-view="season"] [data-score-panel="dynasty"],
  .annual .scorecard[data-view="dynasty"] [data-score-panel="season"]{display:none}
  .annual .ranking th,.annual .ranking td{padding:7px 4px}
  .annual .month{font-size:9px}
  .annual .calendar{gap:2px}
}
@media print{
  @page{size:letter;margin:12mm}
  body.edition-print{margin:0}
  .annual{font:9pt/1.32 system-ui;overflow:visible;border:0;border-radius:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  .annual .annual-cover{min-height:90vh;display:flex;flex-direction:column;justify-content:center;break-after:page}
  .annual .mast{font-size:90pt}
  .annual .spread{padding:12px 0}
  .annual .spread h3{font-size:23pt}
  .annual .ledger .deal{margin:6px 0}
  .annual .deal summary{padding:6px 8px}
  .annual .deal time{display:inline;margin-left:8px}
  .annual .legs{padding:0 8px 6px;gap:6px}
  .annual .leg{padding:6px}
  .annual .argument{margin:0 8px 7px;padding:4px 7px}
  .annual .marks{margin-bottom:4px}
  .annual .pill{font-size:7pt}
  .annual .feature,.annual .award{padding:8px}
  .annual .small{font-size:.88em}
  .annual .kicker,.annual h3,.annual h4,.annual summary{break-after:avoid}
  .annual .leg,.annual .argument,.annual .award,.annual .feature,.annual tr{break-inside:avoid}
  .annual a[data-feature-link]{display:none}
  .annual .legs,.annual .grid{grid-template-columns:1fr 1fr}
  .annual .features{break-after:page}
  .annual .features .grid{display:block}
  .annual .features .feature{margin-bottom:9px;padding:8px 10px}
  .annual .feature-terms{display:flex;flex-wrap:wrap;gap:2px 18px;margin-bottom:4px}
  .annual .watch{padding-top:4px}
  .annual .scorecard{break-inside:avoid}
  .annual .scorecard-panels{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  .annual .scorecard [data-score-panel]{display:block}
  .annual .ranking-board,.annual .chart-block,.annual .metric-grid,.annual .grade-key{break-inside:avoid;page-break-inside:avoid}
  .annual .chart-block h4{break-after:avoid}
  .annual .franchise-compare,.annual .scorecard-switch{display:none}
  .annual .deal:not(.featured-deal) .argument{display:none}
  .annual .ledger .deal{break-inside:avoid}
  .annual .latest{break-inside:avoid}
  .annual .metric-grid{grid-template-columns:repeat(5,1fr)}
  .annual button{display:none}
}

`;
function annualMarkup(issue){
  const esc=reportEsc, deals=[...issue.ledger].reverse(), reviewed=deals.filter(d=>d.reviewed_on);
  const scores=new Map(), months=new Map(), teams=new Map();
  function pill(mark){
    const i=annualMarks.indexOf(mark),tone=mark==='LEAN NICE'?'up':mark==='LEAN OOF'?'down':i<0||i===3?'':i>3?'up':'down';
    return `<span class="pill ${tone}">${annualSymbols[i]||'·'} ${esc(mark)}</span>`;
  }
  for(const d of deals){
    const month=d.date.slice(0,7);months.set(month,(months.get(month)||0)+1);
    for(const s of d.sides){
      teams.set(s.team,(teams.get(s.team)||0)+1);
      if(!scores.has(s.team))scores.set(s.team,{lineup:[],nfl:[],editorial:[],dynasty:[]});
      for(const key of ['season','dynasty']){
        const rank=annualMarks.indexOf(s[key][0]);if(rank>=0)scores.get(s.team)[key==='season'?(s.season_basis||'lineup'):key].push(rank);
      }
    }
  }
  const mean=a=>a.reduce((n,x)=>n+x,0)/a.length;
  const ranks=key=>[...scores].filter(([,v])=>v[key].length).sort((a,b)=>mean(b[1][key])-mean(a[1][key])||a[0].localeCompare(b[0]));
  function board(key,title){
    const rows=ranks(key);
    let rank=0, previousGrade;
    const body=rows.map(([name,v],index)=>{
      const grade=mean(v[key]).toFixed(2);
      if(grade!==previousGrade)rank=index+1;
      previousGrade=grade;
      return `<tr data-franchise="${esc(name)}"><td>${rank}</td><th scope="row">${esc(name)}</th><td>${grade}</td><td>${v[key].length}</td></tr>`;
    }).join('');
    return `<div class="ranking-board" data-score-label="${esc(title)}"><h4>${esc(title)}</h4>
      ${rows.length?`<table class="ranking" aria-label="${esc(title)}"><thead><tr><th scope="col" aria-label="Rank">#</th><th scope="col" class="franchise-column">Franchise</th><th scope="col">Grade</th><th scope="col">Deals</th></tr></thead><tbody>${body}</tbody></table>`:'No graded deals yet.'}</div>`;
  }
  const shortDate=value=>new Date(value+'T12:00Z').toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
  const themes=['The injury bet','The price of buying now','The roster squeeze','The pick trail','The blockbuster'];
  const highlights=themes.map(theme=>deals.filter(deal=>deal.theme===theme)
    .sort((a,b)=>b.story_priority-a.story_priority)[0])
    .filter(Boolean).slice(0,3);
  const featureLink=(deal,text)=>`<a data-feature-link href="#annual-deal-${deals.indexOf(deal)}">${text}</a>`;
  const received=side=>esc(side.received.join(', ')||'no assets');
  const features=highlights.map(deal=>`<article class="feature">
    <p class="kicker">${esc(deal.theme)}</p><h4>${esc(deal.headline)}</h4>
    <ul class="feature-terms">${deal.sides.map(side=>`<li><strong>${esc(side.team)}</strong> gets ${received(side)}.</li>`).join('')}</ul>
    <p>${esc(deal.argument)}</p>
    ${deal.punchline?`<p class="trade-punchline"><strong>${esc(deal.punchline)}</strong></p>`:''}
    <p class="watch"><strong>What to watch</strong><br>${esc(deal.watch)}</p>
    ${featureLink(deal,'Open trade grades')}
  </article>`).join('');
  const latest=deals.at(-1);
  const dispatch=latest?`<div class="latest"><p class="kicker">Latest completed trade · ${shortDate(latest.date)}</p>
    <p>${latest.one_liner?esc(latest.one_liner):latest.sides.map(side=>`${esc(side.team)} gets ${received(side)}`).join(' · ')+'.'}</p>
    ${featureLink(latest,'Read the latest deal')}</div>`:'';
  const season=esc(issue.season), count=deals.length, pieces=(issue.counts.player||0)+(issue.counts.pick||0)+(issue.counts.faab||0);
  const peak=Math.max(1,...months.values());
  const calendar=[...months].map(([key,n])=>`<div class="month ${n===peak?'peak':''}"><b style="padding-top:${Math.round(57*n/peak)}px">${n}</b>${new Date(key+'-15T12:00Z').toLocaleString('en-US',{month:'short',timeZone:'UTC'})}</div>`).join('');
  const pickCounts=new Map(),firstCounts=new Map();
  for(const d of deals)for(const s of d.sides)for(const a of s.received){
    if(/^\d{4} round \d+ \(/.test(a))pickCounts.set(s.team,(pickCounts.get(s.team)||0)+1);
    if(/^\d{4} round 1 \(/.test(a))firstCounts.set(s.team,(firstCounts.get(s.team)||0)+1);
  }
  const winner=(map,unit)=>{const high=Math.max(0,...map.values());return high?[...map].filter(([,v])=>v===high).map(([n])=>esc(n)).join(' & ')+` · ${high} ${unit}`:'Nobody yet.';};
  const award=(title,copy)=>`<div class="award"><p class="kicker">${title}</p><b>${copy}</b></div>`;
  const seasonLabel=side=>side.season_basis==='nfl'&&annualMarks.includes(side.season[0])?`${season} NFL production`:season;
  const marks=side=>`<div class="marks"><span>${seasonLabel(side)} ${pill(side.season[0])}</span><span>Dynasty ${pill(side.dynasty[0])}</span></div>`;
  const ledger=deals.map((deal,i)=>`<details class="deal${highlights.includes(deal)?' featured-deal':''}" id="annual-deal-${i}" data-deal-index="${i}">
    <summary><span class="deal-heading">${i+1}. ${deal.sides.map(side=>esc(side.team)).join(' / ')}</span>
      <time datetime="${esc(deal.date)}">${shortDate(deal.date)}</time>${deal.one_liner?`<span class="deal-dek">${esc(deal.one_liner)}${deal.punchline&&!highlights.includes(deal)?` <strong class="trade-punchline">${esc(deal.punchline)}</strong>`:''}</span>`:''}</summary>
    <div class="legs">${deal.sides.map(side=>`<div class="leg"><h4>${esc(side.team)}</h4><p>Gets ${received(side)}.</p>${marks(side)}
      ${[side.season[1],side.dynasty[1],...side.onward].filter(Boolean).map(v=>`<p class="small">${esc(v)}</p>`).join('')}</div>`).join('')}</div>
    ${deal.argument?`<p class="argument"><b>Why people will argue about it</b><br>${esc(deal.argument)}</p>`:''}
    </details>`).join('');
  const franchiseOptions=[...teams.keys()].sort((a,b)=>a.localeCompare(b)).map(name=>`<option>${esc(name)}</option>`).join('');
  const dates=(issue.pricing_dates||[]).map(esc);
  const marketNote=dates.length?`Market prices from ${dates.join(', ')}.`:'Dynasty prices are unavailable for this edition.';
  return `<article class="annual"><header class="annual-cover"><div class="cover-rule"></div><p class="eyebrow kicker">${esc(issue.league)} • ${season} • The annual league argument</p><h2 class="mast">TRADES<br>ARE<br>DEAD</h2><h3>And Other Bullshit You Dopes Say</h3><p>${count} deals. ${pieces} moving parts. Everybody kept receipts.</p><div class="annual-export-controls"><button class="cover-action" type="button" data-save-trade-pdf>Save PDF</button> <button class="cover-action" type="button" data-print-edition>Print</button></div></header>
  <section class="spread features"><p class="kicker">The big stories</p><h3>Deals worth arguing about</h3><div class="grid">${features||'The first story starts with the first trade.'}</div>${dispatch}</section>
  <section class="spread"><p class="kicker">Executive summary</p><h3>This league picked up the phone.</h3><div class="metric-grid">${[[count,'Trades'],[pieces,'Assets moved'],[issue.counts.player||0,'Player moves'],[issue.counts.pick||0,'Pick moves'],['$'+issue.faab_dollars,'Waiver money']].map(([value,label])=>`<div class="metric"><b>${esc(value)}</b><span class="small">${label}</span></div>`).join('')}</div><p>${issue.participating} franchises made a deal.</p> ${issue.faab_rules?`<p class="small">${esc(issue.faab_rules)}</p>`:''}<div class="chart-block"><h4>Trading calendar</h4><div class="calendar" aria-label="Trades by month">${calendar}</div></div><small>Completed deals through ${esc(issue.cutoff.slice(0,10))} UTC.</small></section>
  <section class="spread scorecard" data-view="season"><p class="kicker">The scorecard</p><h3>Two horizons. Two arguments.</h3><p>${reviewed.length?`${reviewed.length} deals carry the original editorial calls from ${esc(reviewed[0].reviewed_on)}. `:''}Scores average graded deals on a 0–6 scale. NFL production counts stats from the player’s NFL games. The lineup table uses points scored in fantasy starts.</p><p class="small">${marketNote}</p><div class="grade-key">${annualMarks.map(pill).join(' ')}</div><div class="scorecard-switch" role="group" aria-label="Ranking period">
      <button type="button" data-score-view="season" aria-pressed="true">${season}</button>
      <button type="button" data-score-view="dynasty" aria-pressed="false">Dynasty</button>
    </div>
    ${count?`<div class="franchise-compare"><label for="annual-score-franchise">Compare a franchise’s grades</label>
      <select id="annual-score-franchise"><option value="">Choose a franchise</option>${franchiseOptions}</select>
      <output for="annual-score-franchise" aria-live="polite"></output></div>`:''}
    <div class="scorecard-panels">
      <div data-score-panel="season">${ranks('lineup').length?board('lineup',season+' fantasy lineup'):''}${ranks('nfl').length?board('nfl',season+' NFL production'):''}${ranks('editorial').length?board('editorial',season+' archived editorial grades'):''}${!ranks('lineup').length&&!ranks('nfl').length&&!ranks('editorial').length?'<p>No graded season deals yet.</p>':''}</div>
      <div data-score-panel="dynasty">${board('dynasty','Dynasty outlook')}</div>
    </div></section>
  <section class="spread"><p class="kicker">Awards season</p><h3>Handing out hardware.</h3><div class="grid">${award('Trading king',winner(teams,'deals'))}${award('Pick goblin',winner(pickCounts,'picks acquired'))}${award('First-round dragon',winner(firstCounts,'firsts acquired'))}${issue.biggest?award('Most paperwork',issue.biggest.sides.map(s=>esc(s.team)).join(' / ')+' · '+issue.biggest.sides.reduce((n,s)=>n+s.received.length,0)+' pieces'):''}</div></section>
  <section class="spread ledger"><p class="kicker">The full ledger</p><h3>Every deal. Both sides.</h3>
    ${count?`<div class="ledger-filter"><label for="annual-franchise">Find a franchise</label>
      <select id="annual-franchise"><option value="">All franchises</option>${franchiseOptions}</select>
      <span data-visible-deals role="status">${count} trades</span></div>`:''}${ledger||'No completed trades this season.'}</section>
  <section class="spread"><p class="kicker">Closing arguments</p><h3>Everybody thinks they cooked.</h3><p>${winner(teams,'deals')}. ${count?'That bought them plenty of airtime in the group chat. The next argument belongs to the owners still holding the picks.':'The first argument starts with the first trade.'}</p></section></article>`;
}

function printTradeEdition(article){
  const sheet=window.open('','_blank');
  if(!sheet)return;
  sheet.opener=null;
  const doc=sheet.document;
  doc.title='Trades Are Dead — '+article.querySelector('.eyebrow').textContent;
  const style=doc.createElement('style');
  style.textContent=annualStyle;
  doc.head.append(style);
  const copy=article.cloneNode(true);
  copy.querySelectorAll('details').forEach(row=>{row.hidden=false;row.open=true});
  copy.querySelectorAll('.annual-export-controls,.ledger-filter,.franchise-compare,.scorecard-switch,.studio-destinations,.studio-editions').forEach(el=>el.remove());
  copy.querySelectorAll('button').forEach(button=>button.remove());
  doc.body.className='edition-print';
  doc.body.append(copy);
  sheet.focus();
  sheet.print();
}
function wireAnnualScorecard(scorecard){
  const buttons=[...scorecard.querySelectorAll('[data-score-view]')];
  for(const button of buttons)button.addEventListener('click',()=>{
    scorecard.dataset.view=button.dataset.scoreView;
    for(const option of buttons)option.setAttribute('aria-pressed',String(option===button));
  });
  const select=scorecard.querySelector('#annual-score-franchise');
  select?.addEventListener('change',()=>{
    const output=scorecard.querySelector('output');
    output.replaceChildren();
    if(!select.value)return;
    for(const board of scorecard.querySelectorAll('[data-score-label]')){
      const row=[...board.querySelectorAll('[data-franchise]')].find(entry=>entry.dataset.franchise===select.value);
      const line=document.createElement('span');
      line.textContent=row
        ? `${board.dataset.scoreLabel} · ${row.cells[2].textContent} / 6 · ${row.cells[3].textContent} graded`
        : `${board.dataset.scoreLabel} · No graded deals`;
      output.append(line);
    }
    if(!scorecard.querySelector('[data-score-panel="season"] [data-score-label]')){
      const line=document.createElement('span');
      line.textContent='Season · No graded deals';
      output.prepend(line);
    }
  });
}
async function generateTradeEdition(archived=false){
  const panel=reportPanel(), league=state.context?.league_id;
  renderReportMessage('Pulling the trade receipts…','Checking the deals and completed lineups.');
  const marker=document.createElement('span');
  panel.appendChild(marker);
  const active=()=>marker.isConnected && state.context?.league_id===league && fsfflReportState.kind==='trades';
  try{
    const issue=await api('/api/reports/trade-season'+(archived?'?archived=true':''),{method:'POST'});
    if(!active())return;
    panel.innerHTML=reportSwitcher()+annualMarkup(issue);
    if(window.fsfflStudioEnabled&&Number.isInteger(Number(issue.season))){
      const studies=document.createElement('aside');
      studies.className='ed-publication-studies';
      studies.innerHTML='<h3>Investigate the '+Number(issue.season)+' trade season</h3><button type="button" data-study="trading">Map trading partners →</button><button type="button" data-study="genealogy">Follow an asset →</button>';
      panel.append(studies);
      studies.querySelectorAll('button').forEach(button=>button.onclick=()=>void openReportExhibit(button.dataset.study,null,null,Number(issue.season)));
    }
    wireReportSwitcher();
    wireAnnualScorecard(panel.querySelector('.scorecard'));
    panel.querySelectorAll('[data-feature-link]').forEach(link=>link.addEventListener('click',()=>{
      const deal=document.getElementById(link.hash.slice(1));
      if(deal?.hidden){
        const filter=panel.querySelector('#annual-franchise');
        filter.value='';
        filter.dispatchEvent(new Event('change'));
      }
      if(deal)deal.open=true;
    }));
    const filter=panel.querySelector('#annual-franchise');
    filter?.addEventListener('change',()=>{
      const deals=[...issue.ledger].reverse();
      const visible=[...panel.querySelectorAll('[data-deal-index]')].filter(row=>{
        row.hidden=Boolean(filter.value)&&!deals[Number(row.dataset.dealIndex)].sides.some(side=>side.team===filter.value);
        return !row.hidden;
      }).length;
      panel.querySelector('[data-visible-deals]').textContent=`${visible} ${visible===1?'trade':'trades'}`;
    });
    const article=panel.querySelector('article.annual');
    const pdfButton=article.querySelector('[data-save-trade-pdf]');
    pdfButton.onclick=async()=>{
      if(pdfButton.disabled)return;
      pdfButton.disabled=true;
      pdfButton.textContent='Preparing PDF…';
      try{
        await lazyProductScript('fsfflSaveTradePdf','/static/weekly_pdf.js','Unable to load the Trade Annual PDF exporter',
          ()=>weeklyPdfScriptPromise,value=>weeklyPdfScriptPromise=value,reportPdfAssetRevision);
        pdfButton.textContent='Save PDF';
        pdfButton.disabled=false;
        if(pdfButton.isConnected)await window.fsfflSaveTradePdf(article,pdfButton,annualStyle);
      }catch(error){
        weeklyPdfScriptPromise=null;
        pdfButton.textContent='Retry PDF';
        pdfButton.disabled=false;
      }
    };
    article.querySelector('[data-print-edition]').onclick=()=>printTradeEdition(article);
  }catch(error){
    if(!active())return;
    renderReportMessage('Trade report unavailable',error.message);
    const retry=document.createElement('button');
    retry.className='secondary-button';retry.textContent='Try again';retry.onclick=()=>generateTradeEdition(archived);panel.appendChild(retry);
  }
}

let reportLandingOpened=false;
window.renderFsfflReports=()=>{
  if(window.fsfflStudioEnabled && !reportLandingOpened && fsfflReportState.kind==='team')fsfflReportState.kind='library';
  reportLandingOpened=true;
  const intent=window.fsfflConsumeDeepLinkIntent?.('reports');
  if(window.fsfflStudioEnabled&&intent?.stateId===state.context?.state_id&&mobileArchive.some(r=>r[0]===intent.exhibit))return openReportExhibit(intent.exhibit,intent.publication===state.context.publication_generation_id&&intent.teamId===state.context.team_id?intent.right:null);
  if(window.fsfflStudioEnabled && window.fsfflStudioRequested){
    window.fsfflStudioRequested=false;
    fsfflReportState.kind='studio';
  }
  return loadReportKind();
};
(function installReportStyles(){const style=document.createElement('style');style.textContent=`.report-switcher{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}.report-switcher button{border:1px solid var(--line);background:transparent;color:var(--muted);border-radius:999px;padding:8px 12px;cursor:pointer}.report-switcher button.active{background:var(--accent);color:#07101c;border-color:var(--accent)}.report-title{margin-bottom:16px}.report-voice{border-left:2px solid var(--accent);padding:7px 0 7px 11px;line-height:1.45;overflow-wrap:anywhere}.publication-title{padding-bottom:12px;border-bottom:1px solid var(--line)}.report-kpis,.report-state-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:16px 0}.report-kpis>div,.report-state-strip>div,.report-source-grid>div{border:1px solid var(--line);border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:5px}.report-kpis span,.report-state-strip span,.report-state-strip small,.report-source-grid span,.report-source-grid small{color:var(--muted)}.report-kpis strong,.report-state-strip strong{font-size:1.35rem}.report-callout{border:1px solid var(--line);border-radius:12px;padding:14px;background:#0a1120;margin:12px 0}.report-callout p{color:var(--muted);line-height:1.5}.report-section{margin:22px 0}.report-pick-list,.report-source-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.report-pick-list>div{border:1px solid var(--line);border-radius:10px;padding:12px;display:flex;justify-content:space-between;gap:10px}.capitalize{text-transform:capitalize}.managed-row{outline:1px solid rgba(87,166,255,.3)}.power-ranking-list{display:grid;gap:12px;margin:16px 0}.power-rank-card{display:grid;grid-template-columns:64px 1fr;gap:14px;border:1px solid var(--line);border-radius:14px;padding:16px;background:#0a1120}.power-rank-number{font-size:2.2rem;font-weight:800;line-height:1;color:var(--accent)}.power-rank-heading{display:flex;justify-content:space-between;gap:12px}.power-rank-heading h3{margin:0}.power-rank-heading span,.power-rank-heading small{color:var(--muted);display:block;margin-top:4px}.power-rank-metrics{display:flex;gap:16px;flex-wrap:wrap;margin:10px 0}.power-rank-body p,.preseason-copy p{color:var(--muted);line-height:1.5;margin:6px 0 0}.managed-rank,.managed-guide{outline:1px solid rgba(87,166,255,.55)}.preseason-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:16px 0}.preseason-team{border:1px solid var(--line);border-radius:14px;padding:16px;background:#0a1120}.preseason-team-head{display:flex;justify-content:space-between;gap:12px}.preseason-team-head h3{margin:0}.preseason-team-head small{color:var(--accent)}.preseason-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:14px 0}.preseason-kpis span{color:var(--muted);font-size:12px}.preseason-kpis strong{display:block;color:var(--text);font-size:1rem;margin-top:3px}.preseason-copy{border-top:1px solid var(--line);padding-top:10px;margin-top:10px}@media(max-width:760px){.report-kpis,.report-state-strip{grid-template-columns:repeat(2,minmax(0,1fr))}.report-pick-list,.report-source-grid,.preseason-grid{grid-template-columns:1fr}.power-rank-card{grid-template-columns:44px 1fr}.power-rank-number{font-size:1.7rem}.preseason-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:460px){.report-kpis,.report-state-strip{grid-template-columns:1fr}.report-switcher button{flex:1 1 45%}.power-rank-heading{display:block}.power-rank-heading>strong{display:block;margin-top:8px}}`;style.textContent+=annualStyle;style.textContent+=`
/* Reports owns one stable shell, separate from re-rendered report bodies. */
.fsffl-experience #generic-screen:not([data-nx-reports])>.nx-reports-chrome{display:none}
.fsffl-experience #generic-screen[data-nx-reports]>.nx-reports-chrome{display:grid;gap:4px;margin:0 0 7px;min-width:0;overflow-anchor:none}
.fsffl-experience #generic-screen[data-nx-reports]>.nx-reports-chrome>.studio-destinations{margin:0}
.fsffl-experience .nx-exhibit-back{min-height:44px;margin-bottom:.5rem}
.fsffl-experience #generic-screen[data-nx-reports]>.nx-reports-chrome>.studio-destinations>button{min-height:44px;flex:1 1 0;min-width:0;white-space:normal}
.fsffl-experience #generic-screen[data-nx-reports]>.panel{min-width:0;padding:0;border:0;background:transparent;box-shadow:none;overflow-anchor:none}
.fsffl-experience #generic-screen[data-nx-reports] .nx-report-section-heading{margin:0 0 8px;min-width:0;padding:2px 0;text-align:left}
.fsffl-experience #generic-screen[data-nx-reports] .nx-report-section-heading small{color:#206451;font:750 .68rem/1.2 system-ui;letter-spacing:.075em;text-transform:uppercase}
.fsffl-experience #generic-screen[data-nx-reports] .nx-report-section-heading h2{color:#172e48;font:700 clamp(1.30rem,4.9vw,1.9rem)/1.06 var(--nx-editorial,Georgia,serif);margin:2px 0;overflow-wrap:anywhere}
.fsffl-experience #generic-screen[data-nx-reports] .nx-report-section-heading p{margin:3px 0 0;color:#405b6c;font:.78rem/1.31 system-ui}
 .fsffl-experience #generic-screen[data-nx-reports]>.nx-reports-chrome>.ed-mast{margin:0}
.fsffl-experience #generic-screen[data-nx-reports] .studio>.nx-report-section-heading{padding:2px 0;background:transparent;border:0;border-radius:0;box-shadow:none}
.fsffl-experience #generic-screen[data-nx-reports] .nx-report-section-quiet,
.fsffl-experience #generic-screen[data-nx-reports] .record-library>.nx-report-section-heading :is(small,p){
 position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0
}
.fsffl-experience #generic-screen[data-nx-reports] .record-library>.nx-report-section-heading{padding:0;margin:0 0 6px}
.fsffl-experience #generic-screen[data-nx-reports] .record-library>.nx-report-section-heading h2{margin:0}
.fsffl-experience #generic-screen[data-nx-reports] .studio>nav[aria-label="Studio views"]{margin:0 0 7px;min-width:0}
.fsffl-experience #generic-screen[data-nx-reports] .studio>nav[aria-label="Studio views"]>button{min-height:44px}
.fsffl-experience #generic-screen[data-nx-reports] .studio-editions{margin:0 0 7px;padding:0 9px}
.fsffl-experience #generic-screen[data-nx-reports] .studio-editions>summary{min-height:44px;box-sizing:border-box;padding-block:11px}
@media(max-width:600px){
  .fsffl-experience #generic-screen[data-nx-reports]>.nx-reports-chrome>.ed-mast{padding:7px 12px}
  .fsffl-experience #generic-screen[data-nx-reports] .press-spread{gap:8px}
  .fsffl-experience #generic-screen[data-nx-reports] .press-spread>.mf-weekly{min-height:0;padding:11px 12px}
  .fsffl-experience #generic-screen[data-nx-reports] .press-spread>.mf-weekly>strong{font-size:clamp(1.85rem,7vw,2.55rem)}
  .fsffl-experience #generic-screen[data-nx-reports] .press-library .mf-details{margin-top:8px}
  .fsffl-experience #generic-screen[data-nx-reports] .record-library .ed-history-desk{gap:7px}
  .fsffl-experience #generic-screen[data-nx-reports] .record-library .nx-record-season>summary{min-height:44px}
  .fsffl-experience #generic-screen[data-nx-reports] .report-title{margin:0 0 9px;padding:10px 11px}
  .fsffl-experience #generic-screen[data-nx-reports] .report-title h2{font-size:clamp(1.38rem,5.8vw,2rem);margin:2px 0 4px}
  .fsffl-experience #generic-screen[data-nx-reports] .report-title :is(.eyebrow,.lead){margin:0}
}
@media print{.nx-reports-chrome{display:none!important}}
`;document.head.appendChild(style)})();
