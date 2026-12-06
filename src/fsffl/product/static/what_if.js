const fsfflWhatIfState={team:null,result:null,loading:false,error:null,playerId:null,scope:null,read:0};
function wiEscape(value){return String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#039;')}
function wiNum(value,digits=2){if(typeof value!=='number'||!Number.isFinite(value))return'—';const text=value.toFixed(digits);return value>0?`+${text}`:text}
function wiPct(value,digits=1){return typeof value==='number'&&Number.isFinite(value)?`${wiNum(value*100,digits)} pp`:'—'}
function wiWords(value){return String(value||'').replaceAll('_',' ')}
function wiPanel(){return document.querySelector('#generic-screen .panel')}
function wiPlayers(){return(fsfflWhatIfState.team?.players||[]).filter(player=>!['IR','TAXI'].includes(String(player.roster_slot||'').toUpperCase())).sort((a,b)=>{const as=a.projected_starter?0:1,bs=b.projected_starter?0:1;return as-bs||String(a.full_name).localeCompare(String(b.full_name))})}
function wiResultMarkup(){const result=fsfflWhatIfState.result;if(!result)return'';if(result.error)return`<div class="wi-result"><p class="eyebrow">Scenario unavailable</p><h3>${wiEscape(result.error)}</h3></div>`;const delta=result.team_delta||{},competitive=delta.competitive||{},resilience=delta.resilience||{};return`<section class="wi-result"><div class="wi-head"><div><p class="eyebrow">50,000-run stress test</p><h3>Without ${wiEscape(result.player_name)}</h3><p>This is a hypothetical availability scenario. Ownership and governed Value coordinates are unchanged; only the changed roster availability is rerun through authoritative Simulation.</p></div><span class="status-chip">${Number(result.scenario_simulation_count||0).toLocaleString()} simulations</span></div><div class="wi-metrics"><div><span>Expected wins</span><strong>${wiNum(competitive.expected_wins,2)}</strong></div><div><span>Playoff odds</span><strong>${wiPct(competitive.playoff_probability,1)}</strong></div><div><span>Title odds</span><strong>${wiPct(competitive.championship_probability,2)}</strong></div><div><span>Lineup-loss exposure</span><strong>${wiNum(resilience.largest_single_player_lineup_drop,2)}</strong></div></div><div class="wi-state"><span>Calculated team state</span><strong>${wiEscape(wiWords(result.calculated_state_before))} → ${wiEscape(wiWords(result.calculated_state_after))}</strong></div>${window.fsfflStudioEnabled?window.fsfflEdition.resultComparison(result)+window.fsfflEdition.comparisonBasis(result):''}<p class="wi-authority">State transition: hypothetical only · Forecast unchanged · Value unchanged · Competitive outcomes: NEXT-4 Simulation · Browser calculation: none.</p></section>`}
function renderWhatIf(){const panel=wiPanel();if(!panel)return;const players=wiPlayers();panel.innerHTML=`<div class="panel-header"><div><p class="eyebrow">What-If</p><h2>How exposed are you to losing one player?</h2></div><span class="status-chip">Scenario tool</span></div><p class="lead">Choose a player to see how your lineup and season odds change across 50,000 simulations.</p><section class="wi-controls"><label><span>Player unavailable</span><select id="wi-player"><option value="">Choose a player</option>${players.map(player=>`<option value="${wiEscape(player.player_id)}">${wiEscape(player.full_name)} · ${wiEscape(player.position)}${player.projected_starter?' · projected starter':''}</option>`).join('')}</select></label><button type="button" id="wi-run" class="primary-button" ${fsfflWhatIfState.loading?'disabled':''}>${fsfflWhatIfState.loading?'Running 50,000 simulations…':'Run What-If'}</button></section>${window.fsfflStudioEnabled?'<fsffl-franchise-assessment></fsffl-franchise-assessment>':''}${wiResultMarkup()}<details class="technical-evidence"><summary>Evidence & authority</summary><ul><li>The scenario preserves player ownership and does not change governed Value coordinates.</li><li>The selected roster entry is made unavailable only in the hypothetical State.</li><li>NEXT-2 forecast evidence is reused unchanged.</li><li>NEXT-4 Simulation owns the changed competitive outcomes and Team Utility delta.</li><li>The browser only selects the scenario and presents returned evidence.</li></ul></details>`;const select=panel.querySelector('#wi-player');select.value=fsfflWhatIfState.playerId||'';select.disabled=fsfflWhatIfState.loading;
select.onchange=()=>{fsfflWhatIfState.playerId=select.value;fsfflWhatIfState.result=null;renderWhatIf();wiPanel()?.querySelector('#wi-player')?.focus();};panel.querySelector('#wi-run')?.addEventListener('click',runWhatIf);installWhatIfStyles()}
function wiScope(){const c=state.context||{};return JSON.stringify([c.user_id,c.league_id,c.team_id,c.state_id,c.publication_generation_id]);}
async function runWhatIf(){
  const playerId=document.querySelector('#wi-player')?.value;
  if(!playerId||fsfflWhatIfState.loading)return;
  const scope=wiScope(),read=fsfflWhatIfState.read;
  Object.assign(fsfflWhatIfState,{playerId,loading:true,result:null});renderWhatIf();
  let result;
  try{result=await api('/api/what-if/player-unavailable',{method:'POST',body:JSON.stringify({player_id:playerId})});}
  catch(error){result={error:error.message};}
  if(read!==fsfflWhatIfState.read||scope!==wiScope())return;
  Object.assign(fsfflWhatIfState,{result,loading:false});
  if(state.route==='what_if'){renderWhatIf();document.querySelector('.wi-result')?.scrollIntoView({block:'nearest'});}
}
async function loadWhatIf(){
  const scope=wiScope(),read=++fsfflWhatIfState.read;
  if(scope!==fsfflWhatIfState.scope)Object.assign(fsfflWhatIfState,{playerId:null,result:null,team:null,scope});
  fsfflWhatIfState.loading=false;
  const intent=window.fsfflConsumeDeepLinkIntent?.('what_if'),panel=wiPanel();
  if(panel)panel.innerHTML='<h2>What-If</h2><p role="status">Loading your roster…</p>';
  const active=()=>scope===wiScope()&&state.route==='what_if'&&read===fsfflWhatIfState.read;
  try{const team=await api('/api/my-team');if(!active())return;
    fsfflWhatIfState.team=team;
    if(intent?.teamId===team.team_id&&intent.stateId===state.context.state_id&&wiPlayers().some(p=>p.player_id===intent.playerId)){
      fsfflWhatIfState.playerId=intent.playerId;fsfflWhatIfState.result=null;
    }
    renderWhatIf();
  }catch(error){if(active()&&panel)panel.innerHTML='<h2>Scenario unavailable</h2><p>'+wiEscape(error.message)+'</p>';}
}
function installWhatIfStyles(){if(document.querySelector('#wi-style'))return;const style=document.createElement('style');style.id='wi-style';style.textContent=`.wi-controls{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:end;margin:18px 0}.wi-controls label{display:grid;gap:6px}.wi-controls label span,.wi-authority{color:var(--muted);font-size:12px}.wi-result{border:1px solid var(--line);border-radius:12px;padding:14px;background:var(--experience-paper, #0a1120);margin:16px 0}.wi-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}.wi-head h3{margin:2px 0}.wi-head p{color:var(--muted);font-size:12px;line-height:1.45}.wi-metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px}.wi-metrics>div,.wi-state{border:1px solid var(--line);border-radius:9px;padding:10px}.wi-metrics span,.wi-state span{display:block;color:var(--muted);font-size:11px}.wi-metrics strong,.wi-state strong{display:block;margin-top:4px}.wi-state{margin-top:8px}@media(max-width:720px){.wi-controls{grid-template-columns:1fr}.wi-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.wi-head{display:block}}`;document.head.appendChild(style)}
window.renderFsfflWhatIf=loadWhatIf;
