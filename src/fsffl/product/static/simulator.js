const fsfflSimulatorState={scope:null,selected:new Set(),team:null,result:null,history:[],loading:false};

function simulatorScope() {
  const c=state.context;
  return JSON.stringify([c?.user_id,c?.league_id,c?.state_id,c?.team_id,c?.publication_generation_id]);
}
function prepareSimulatorScope() {
  const scope=simulatorScope();
  if(fsfflSimulatorState.scope!==scope) {
    Object.assign(fsfflSimulatorState,{scope,selected:new Set(),team:null,result:null,history:[],loading:false});
  }
  return scope;
}
function simulatorFmtNumber(value,digits=2){
  if(typeof value!=='number'||!Number.isFinite(value))return'—';
  const text=value.toFixed(digits);
  return value>0?`+${text}`:text;
}
function simulatorFmtPctPoint(value){return typeof value==='number'&&Number.isFinite(value)?`${simulatorFmtNumber(value*100,1)} pp`:'—'}
function simulatorPlayerName(row){return row?.full_name||row?.display_name||row?.player_name||row?.player_id||'Unknown player'}
function simulatorPlayerProjection(row){
  const direct=row?.season_fantasy_points_projection;
  if(typeof direct==='number'&&Number.isFinite(direct))return direct;
  if(typeof window.fsfflDisplayedProjectionValue==='function')return window.fsfflDisplayedProjectionValue(row);
  return null;
}
function simulatorPlayerContext(row){
  const parts=[];
  if(row?.position)parts.push(String(row.position));
  if(typeof row?.age_years==='number'&&Number.isFinite(row.age_years))parts.push(`Age ${Number.isInteger(row.age_years)?row.age_years:row.age_years.toFixed(1)}`);
  if(row?.projected_starter)parts.push(`Projected ${row.projected_lineup_slot||'starter'}`);
  else if(row?.roster_slot)parts.push(String(row.roster_slot));
  const projection=simulatorPlayerProjection(row);
  if(typeof projection==='number'&&Number.isFinite(projection))parts.push(`${projection.toFixed(1)} NFL-season pts`);
  return parts.join(' · ');
}
function simulatorPlayers(){
  const team=fsfflSimulatorState.team;
  if(!team)return[];
  return (team.players||[]).filter(row=>!['ir','taxi'].includes(String(row.roster_slot||'').toLowerCase()));
}
function simulatorToggle(playerId){
  fsfflSimulatorState.selected.has(playerId)?fsfflSimulatorState.selected.delete(playerId):fsfflSimulatorState.selected.add(playerId);
  fsfflSimulatorState.result=null;
  renderFsfflSimulatorView();
}
function simulatorMetricCard(label,value,note=''){
  return `<div class="metric-card"><span class="metric-label">${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong>${note?`<small>${escapeHtml(note)}</small>`:''}</div>`;
}
function simulatorScenarioLabel(result){return (result?.player_names||result?.players?.map(item=>item.player_name)||[]).join(' + ')||'Availability stress test'}
function retainSimulatorScenario(result){
  if(!result||result.error||!result.state_id_after)return;
  const history=fsfflSimulatorState.history.filter(item=>item.state_id_after!==result.state_id_after);
  history.unshift(result);
  fsfflSimulatorState.history=history.slice(0,4);
}
function simulatorScenarioResult(result){
  if(!result)return'';
  const competitive=result.team_delta?.competitive||{};
  const resilience=result.team_delta?.resilience||{};
  const names=simulatorScenarioLabel(result);
  const cacheLabel=result.scenario_cache_hit?'Exact scenario reused':'Fresh scenario run';
  return `<article class="panel" style="margin-top:16px">
    <div class="panel-header"><div><p class="eyebrow">Scenario result</p><h2>${escapeHtml(names)}</h2><p class="lead">Compared with your current roster.</p></div><div style="display:flex;gap:8px;flex-wrap:wrap"><span class="status-chip">${escapeHtml(cacheLabel)}</span><span class="status-chip">${Number(result.scenario_simulation_count||0).toLocaleString()} simulations</span></div></div>
    <div class="metric-grid">
      ${simulatorMetricCard('Expected wins',simulatorFmtNumber(competitive.expected_wins,2),'Scenario minus baseline')}
      ${simulatorMetricCard('Playoff odds',simulatorFmtPctPoint(competitive.playoff_probability),'Scenario minus baseline')}
      ${simulatorMetricCard('Championship odds',simulatorFmtPctPoint(competitive.championship_probability),'Scenario minus baseline')}
      ${simulatorMetricCard('Largest lineup-loss exposure',simulatorFmtNumber(resilience.largest_single_player_lineup_drop,2),'Scenario minus baseline')}
    </div>
    <div class="panel" style="margin-top:14px;background:var(--surface-2)"><strong>Calculated state</strong><p style="margin:6px 0 0">${escapeHtml(result.calculated_state_before||'—')} → <strong>${escapeHtml(result.calculated_state_after||'—')}</strong></p></div>
    <p style="color:var(--muted);font-size:12px;margin:12px 0 0">${window.fsfflStudioEnabled?'Only player availability changes. The roster and player values stay the same.':'Ownership and governed Value coordinates remain unchanged. State owns the hypothetical availability change; NEXT-4 Simulation owns competitive outcomes. Cache reuse is exact-result performance reuse only.'}</p>
  </article>`;
}
function simulatorComparisonTable(){
  const history=fsfflSimulatorState.history;
  if(!history.length)return'';
  const measures = [
    ['Expected wins', 'expected_wins', value => simulatorFmtNumber(value, 2)],
    ['Playoff odds', 'playoff_probability', simulatorFmtPctPoint],
    ['Championship odds', 'championship_probability', simulatorFmtPctPoint]
  ];
  const comparison = window.fsfflStudioEnabled && history.length > 1
    ? window.fsfflVisuals.bilateral('Change from your current roster', measures.map(([label, key, format]) => ({
        label, format, values: history.map(result => result.team_delta?.competitive?.[key])
      })), history.map(simulatorScenarioLabel))
    : '';
  return `<article class="panel" style="margin-top:16px"><div class="panel-header"><div><p class="eyebrow">Scenario comparison</p><h2>Compare recent stress tests</h2><p class="lead">${window.fsfflStudioEnabled?'See how your season changes when different players miss time.':'These are the server-returned deltas for up to four exact scenarios. The browser does not create a winner score.'}</p></div><button type="button" id="clear-simulator-history" class="text-button">Clear</button></div>${comparison}${comparison?'<details><summary>All scenario results</summary>':''}<div class="table-wrap" style="margin-top:12px"><table><thead><tr><th>Scenario</th><th>Expected wins</th><th>Playoff odds</th><th>Championship odds</th><th>State after</th><th>Run</th></tr></thead><tbody>${history.map(result=>{const competitive=result.team_delta?.competitive||{};return `<tr><td>${escapeHtml(simulatorScenarioLabel(result))}</td><td>${escapeHtml(simulatorFmtNumber(competitive.expected_wins,2))}</td><td>${escapeHtml(simulatorFmtPctPoint(competitive.playoff_probability))}</td><td>${escapeHtml(simulatorFmtPctPoint(competitive.championship_probability))}</td><td>${escapeHtml(result.calculated_state_after||'—')}</td><td>${escapeHtml(result.scenario_cache_hit?'Reused exact result':'Fresh 50k')}</td></tr>`}).join('')}</tbody></table></div>${comparison?'</details>':''}<p style="color:var(--muted);font-size:11px;margin:10px 0 0">${window.fsfflStudioEnabled?'Odds changes are percentage points. Each result uses the same starting roster.':'Presentation only: no cross-scenario composite, recommendation, Value change, or probability is calculated in the browser.'}</p></article>`;
}
async function runFsfflSimulator(){
  const scope=prepareSimulatorScope();
  const playerIds=[...fsfflSimulatorState.selected];
  if(!playerIds.length||fsfflSimulatorState.loading)return;
  fsfflSimulatorState.loading=true;renderFsfflSimulatorView();
  try{
    const envelope=`simulator:${playerIds.join(',')}`;
    const result=await api('/api/what-if/player-unavailable',{method:'POST',body:JSON.stringify({player_id:envelope})});
    if(scope!==simulatorScope())return;
    fsfflSimulatorState.result=result;
    retainSimulatorScenario(fsfflSimulatorState.result);
  }catch(error){if(scope===simulatorScope())fsfflSimulatorState.result={error:error.message}}
  finally{if(scope===simulatorScope()){fsfflSimulatorState.loading=false;renderFsfflSimulatorView()}}
}
async function loadFsfflSimulator(){
  if(!state?.context?.team_id){fsfflSimulatorState.team=null;fsfflSimulatorState.history=[];renderFsfflSimulatorView();return}
  const scope=prepareSimulatorScope();
  try{const team=await api('/api/my-team');if(scope!==simulatorScope())return;fsfflSimulatorState.team=team}catch(_error){if(scope!==simulatorScope())return;fsfflSimulatorState.team=null}
  renderFsfflSimulatorView();
}
function renderFsfflSimulatorView(){
  if(state.route!=='simulator')return;
  prepareSimulatorScope();
  const panel=document.querySelector('#generic-screen .panel');
  if(!panel)return;
  if(!state?.context?.team_id){panel.innerHTML='<p class="eyebrow">Simulator</p><h2>Select your team first.</h2><p class="lead">The Simulator runs governed hypothetical States for the franchise you manage.</p>';return}
  const players=simulatorPlayers();
  const selected=fsfflSimulatorState.selected;
  const result=fsfflSimulatorState.result;
  panel.innerHTML=`<p class="eyebrow">Simulator</p><h2>How would your season change?</h2><p class="lead">Choose the players who would miss time. The 50,000-run Simulation shows how your expected wins and playoff odds change.</p>
    <div class="panel" style="margin-top:16px"><div class="panel-header"><div><strong>Players unavailable in scenario</strong><p style="color:var(--muted);font-size:12px;margin:5px 0 0">${selected.size} selected</p></div><button id="run-simulator" class="primary-button" ${!selected.size||fsfflSimulatorState.loading?'disabled':''}>${fsfflSimulatorState.loading?'Simulating…':'Run scenario'}</button></div>
    <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,10rem),1fr));gap:8px;margin-top:14px">${players.map(row=>`<button type="button" class="asset-option${selected.has(row.player_id)?' selected':''}" data-sim-player="${escapeHtml(row.player_id)}"><span><strong>${escapeHtml(simulatorPlayerName(row))}</strong><small>${escapeHtml(simulatorPlayerContext(row))}</small></span></button>`).join('')}</div></div>
    ${result?.error?`<div class="chart-empty" style="margin-top:14px"><p>Simulator is unavailable: ${escapeHtml(result.error)}</p></div>`:simulatorScenarioResult(result)}${simulatorComparisonTable()}`;
  panel.querySelectorAll('[data-sim-player]').forEach(button=>button.addEventListener('click',()=>simulatorToggle(button.dataset.simPlayer)));
  panel.querySelector('#run-simulator')?.addEventListener('click',runFsfflSimulator);
  panel.querySelector('#clear-simulator-history')?.addEventListener('click',()=>{fsfflSimulatorState.history=[];renderFsfflSimulatorView()});
}
window.renderFsfflSimulator=function(){renderFsfflSimulatorView();if(state?.context?.team_id&&!fsfflSimulatorState.team)loadFsfflSimulator()};
