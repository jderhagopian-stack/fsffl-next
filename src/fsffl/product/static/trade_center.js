const tradeUiState={browser:null,counterpartyTeamId:'',focalSelected:new Set(),counterpartySelected:new Set(),loading:false,valueLenses:null,draftRevision:0,requests:{},loadSequence:0,loadPromise:null,loadContextKey:null,browserContextKey:null};

function tradeContextKey(){const c=state?.context||{};return JSON.stringify([c.league_id||null,c.team_id||null,c.state_id||null,c.capability_readiness?.publication?.generation_id||c.publication_generation_id||null])}
function tradeScopeKey(){const p=tradeDraftPayload();return JSON.stringify([tradeContextKey(),tradeUiState.draftRevision,p.counterparty_team_id,[...p.focal_asset_refs].sort(),[...p.counterparty_asset_refs].sort(),p.search_instructions||null])}
function tradeBeginRequest(kind){const id=(tradeUiState.requests[kind]||0)+1;tradeUiState.requests[kind]=id;return{kind,id,key:tradeScopeKey()}}
function tradeScopeIsCurrent(request){return Boolean(request&&request.key===tradeScopeKey())}
function tradeRequestIsCurrent(request){return tradeScopeIsCurrent(request)&&tradeUiState.requests[request.kind]===request.id}
function tradeResultMatchesContext(result,counterpartyTeamId=tradeUiState.counterpartyTeamId){return Boolean(result&&result.state_id_before===state?.context?.state_id&&result.focal_team_id===state?.context?.team_id&&result.counterparty_team_id===counterpartyTeamId)}
function tradeEvidenceMatchesCurrent(result){return tradeResultMatchesContext(result)&&tradeUiState.browser?.state_id===state?.context?.state_id&&tradeUiState.browser?.focal_team?.team_id===state?.context?.team_id&&(!tradeUiState.browserContextKey||tradeUiState.browserContextKey===tradeContextKey())}
function tradeRequireCurrentEvidence(result){if(!tradeEvidenceMatchesCurrent(result))throw new Error('League data changed. Reload Trade Center and run this package again')}

function tradeMarketEstimate(option){
  const assetId=option?.player_id||option?.pick_id;
  if(!assetId)return null;
  return(state.valueCatalog?.estimates||[]).find(item=>item.asset_id===assetId&&item.scale?.scale_id==='dynasty-market-percentile')||null;
}

function tradeMarketLabel(option){
  const item=tradeMarketEstimate(option);
  const value=item?.distribution?.mean;
  return typeof value==='number'&&Number.isFinite(value)?`${Math.round(value*100)}th pct`:'—';
}

function tradeValueMarkup(option){
  if(!option?.player_id){
    const value=option?.slot_intrinsic;
    const price=value?'<small>Preliminary Intrinsic · raw units<br>3-Year '+value.three_year.toFixed(1)+' · Career '+value.career.toFixed(1)+'</small>':
      (option?.settled_slot?'<small>Slot Intrinsic unavailable</small>':'');
    return '<span class="pick-prices"><span>Broad Market percentile '+tradeMarketLabel(option)+'</span>'+price+'</span>';
  }
  const payload=tradeUiState.valueLenses;
  const row=payload?.league_state_id===state.context?.state_id?(payload.players||[]).find(item=>item.player_id===option.player_id):null;
  const index=value=>typeof value==='number'&&Number.isFinite(value)?Math.round(value).toLocaleString():'Unavailable';
  return `<span class="asset-kind" title="Presentation indexes only; never package economics">Broad Market ${index(row?.broad_market_value_index)} · 3-Year Intrinsic ${index(row?.intrinsic_value_index)}${row?.intrinsic_index_overflow?'+':''} · Career Intrinsic ${index(row?.career_intrinsic_index)}${row?.career_index_overflow?'+':''} <small>0–10,000 indexes · raw Career ${escapeHtml(row?.raw_career_forward_reference??'unavailable')}</small></span>`;
}

function selectedRefs(side){return side==='focal'?tradeUiState.focalSelected:tradeUiState.counterpartySelected}
function currentCounterparty(){return(tradeUiState.browser?.counterparties||[]).find(team=>team.team_id===tradeUiState.counterpartyTeamId)||null}
function tradeSideTeam(side){return side==='focal'?tradeUiState.browser?.focal_team:currentCounterparty()}
function tradeFilterId(side,kind){return`${side}-${kind}-filter`}

function filterOptions(side,kind){
  const team=tradeSideTeam(side);if(!team)return[];
  if(kind==='position')return[...new Set((team.assets||[]).filter(item=>item.asset_kind==='player'&&item.detail).map(item=>item.detail))].sort();
  if(kind==='slot')return[...new Set((team.assets||[]).filter(item=>item.asset_kind==='player'&&item.roster_slot).map(item=>item.roster_slot))].sort();
  return[];
}

function ensureTradeFilters(side){
  const search=qs(side==='focal'?'#focal-asset-filter':'#counterparty-asset-filter');if(!search)return;
  search.placeholder='Search player by name or pick by slot';search.setAttribute('aria-label',`${side==='focal'?'Your':'Their'} player or draft pick search`);
  let row=search.closest('.asset-search')?.querySelector('.trade-filter-row');
  if(!row){
    row=document.createElement('div');row.className='trade-filter-row';row.style.cssText='display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin-top:8px';
    row.innerHTML=`<select id="${tradeFilterId(side,'type')}" aria-label="Asset type"><option value="">All assets</option><option value="player">Players</option><option value="pick">Picks</option></select><select id="${tradeFilterId(side,'position')}" aria-label="Player position"><option value="" title="All positions">Position</option></select><select id="${tradeFilterId(side,'slot')}" aria-label="Roster slot"><option value="" title="All roster slots">Slot</option></select>`;
    search.closest('.asset-search').appendChild(row);
    row.querySelectorAll('select').forEach(select=>select.addEventListener('change',()=>{
      if(select.id===tradeFilterId(side,'type')&&select.value==='pick'){
        row.querySelectorAll('select').forEach(other=>{if(other!==select)other.value='';});
      }
      renderTradeAssetList(side);
    }));
  }
  const position=qs(`#${tradeFilterId(side,'position')}`),slot=qs(`#${tradeFilterId(side,'slot')}`);
  const picksOnly=qs('#'+tradeFilterId(side,'type'))?.value==='pick';
  if(position)position.disabled=picksOnly;
  if(slot)slot.disabled=picksOnly;
  const currentPosition=position?.value||'',currentSlot=slot?.value||'';
  if(position){position.innerHTML='<option value="" title="All positions">Position</option>'+filterOptions(side,'position').map(value=>`<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join('');if(filterOptions(side,'position').includes(currentPosition))position.value=currentPosition}
  if(slot){slot.innerHTML='<option value="" title="All roster slots">Slot</option>'+filterOptions(side,'slot').map(value=>`<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join('');if(filterOptions(side,'slot').includes(currentSlot))slot.value=currentSlot}
}

function mobileTradePackage(editable=false){
  const m=window.fsfflMobile;
  const current=tradeUiState.browser?.state_id===state.context?.state_id&&tradeUiState.browser?.focal_team?.team_id===state.context?.team_id&&tradeUiState.browserContextKey===tradeContextKey();
  if(!current)return '';
  const sides=['counterparty','focal'].map(side=>{
    const team=tradeSideTeam(side),assets=new Map((team?.assets||[]).filter(a=>a.available!==false).map(a=>[a.asset_ref,a]));
    const terms=[...selectedRefs(side)].map(ref=>assets.get(ref));
    if(terms.some(asset=>!asset?.label))return null;
    return {side,team:team?.display_name,terms};
  });
  if(sides.some(s=>!s)||!editable&&!sides.some(s=>s.terms.length))return '';
  const focalName=m.esc(tradeSideTeam('focal')?.display_name);
  const partnerName=tradeSideTeam('counterparty')?.display_name;
  const matchup=partnerName?focalName+' ⇄ '+m.esc(partnerName):focalName;
  return '<section class="deal-ticket"><header><small>Active package</small><b>'+matchup+'</b></header><div class="mf-package">'+
    sides.map(s=>'<article><small>'+(s.side==='focal'?'You send':'You receive')+'</small><ul>'+s.terms.map(a=>'<li><b>'+m.esc(a.label)+'</b><small>'+m.esc(a.detail||(a.asset_kind==='pick'?'Draft right':'Player'))+'</small>'+(editable?'<button type="button" data-deal-remove="'+m.esc(a.asset_ref)+'" data-side="'+s.side+'" aria-label="Remove '+m.esc(a.label)+'">×</button>':'')+'</li>').join('')+'</ul>'+
    (editable?'<button type="button" data-deal-edit="'+s.side+'">+ Add or edit</button>':'')+'</article>').join('')+'</div></section>';
}
function refreshMobilePackage(){
  if(!window.fsfflStudioEnabled)return;
  const slot=document.querySelector('#mf-active-package');if(slot)slot.innerHTML=mobileTradePackage(true);
}
function renderTradeDraftSide(side){
  refreshMobilePackage();
  const container=qs(side==='focal'?'#focal-draft':'#counterparty-draft');
  const count=qs(side==='focal'?'#focal-count':'#counterparty-count');
  if(!container||!count)return;
  const team=tradeSideTeam(side),selected=selectedRefs(side);
  count.textContent=`${selected.size} selected`;
  container.innerHTML='';
  if(!team||!selected.size){container.innerHTML=`<p class="trade-empty">${side==='focal'?'Tap assets below to add them.':'Choose a team, then tap assets.'}</p>`;return}
  [...selected].forEach(ref=>{const option=team.assets.find(item=>item.available!==false&&item.asset_ref===ref);if(!option)return;const chip=document.createElement('button');chip.type='button';chip.className='draft-chip';chip.title='Remove from draft';chip.innerHTML=`${escapeHtml(option.label)}${tradeMarketEstimate(option)?` · ${tradeMarketLabel(option)}`:''}`;chip.addEventListener('click',()=>toggleTradeAsset(side,ref));container.appendChild(chip)})
}

function renderTradeAssetList(side){
  const container=qs(side==='focal'?'#focal-assets':'#counterparty-assets');
  const query=qs(side==='focal'?'#focal-asset-filter':'#counterparty-asset-filter')?.value?.trim().toLowerCase()||'';
  if(!container)return;
  const team=tradeSideTeam(side),selected=selectedRefs(side);container.innerHTML='';
  if(!team){container.innerHTML=`<p class="trade-empty">${side==='focal'?'Select a managed team first.':'No counterparty selected.'}</p>`;return}
  ensureTradeFilters(side);
  const type=qs(`#${tradeFilterId(side,'type')}`)?.value||'',position=qs(`#${tradeFilterId(side,'position')}`)?.value||'',slot=qs(`#${tradeFilterId(side,'slot')}`)?.value||'';
  const assets=(team.assets||[]).filter(option=>{
    if(query){
      if(option.asset_kind==='pick'){
        if(![option.label,option.original_team_name].some(text=>text?.toLowerCase().includes(query)))return false;
      }else if(option.asset_kind!=='player'||!option.label.toLowerCase().includes(query))return false;
    }
    if(type&&option.asset_kind!==type)return false;
    if(position&&(option.asset_kind!=='player'||option.detail!==position))return false;
    if(slot&&(option.asset_kind!=='player'||option.roster_slot!==slot))return false;
    return true;
  });
  if(tradeUiState.browser?.pick_window_notice&&(!type||type==='pick')){const notice=document.createElement('p');notice.textContent=tradeUiState.browser.pick_window_notice;container.appendChild(notice)}
  if(!assets.length){container.insertAdjacentHTML('beforeend','<p class="trade-empty">No matching assets.</p>');return}
  assets.forEach(option=>{const button=document.createElement('button');button.type='button';button.disabled=option.available===false;button.className=`asset-option${selected.has(option.asset_ref)?' selected':''}`;if(option.asset_kind==='pick')button.classList.add('pick-option');button.innerHTML=`<span><strong ${option.player_id?`data-player-intelligence-id="${escapeHtml(option.player_id)}"`:''}>${escapeHtml(option.label)}</strong><small>${escapeHtml(option.detail||option.asset_kind)}</small></span>${tradeValueMarkup(option)}`;button.addEventListener('click',()=>toggleTradeAsset(side,option.asset_ref));container.appendChild(button)})
}

function updateAnalyzeTradeState(){const button=qs('#analyze-trade');if(!button)return;button.textContent='Analyze Trade';button.disabled=!(tradeUiState.browser?.state_id===state?.context?.state_id&&tradeUiState.browser?.focal_team?.team_id===state?.context?.team_id&&(!tradeUiState.browserContextKey||tradeUiState.browserContextKey===tradeContextKey())&&tradeUiState.counterpartyTeamId&&tradeUiState.focalSelected.size&&tradeUiState.counterpartySelected.size)}
function invalidateTradeScenario(){tradeUiState.draftRevision+=1;if(window.fsfflStudioEnabled)window.dispatchEvent(new Event('fsffl:trade-draft-invalidated'));window.fsfflLastQuickFrontier=null;['#simulate-trade','#explore-price'].forEach(selector=>{const button=qs(selector);if(button){button.disabled=true;button.textContent=selector==='#simulate-trade'?'Simulate impact':'Explore price frontier'}});['#trade-simulation-result','#trade-frontier-result'].forEach(selector=>{const target=qs(selector);if(target)target.innerHTML=''})}
function toggleTradeAsset(side,assetRef){const selected=selectedRefs(side);selected.has(assetRef)?selected.delete(assetRef):selected.add(assetRef);invalidateTradeScenario();renderTradeDraftSide(side);renderTradeAssetList(side);updateAnalyzeTradeState();renderTradeAnalysisNotice()}

function tradePartnerPrompt(select){
  return select.closest('.deal-partner')?'Select a partner':'Choose a team';
}
function renderTradeCounterparties(){
  const select=qs('#counterparty-select');if(!select||!tradeUiState.browser)return;const placeholder=document.createElement('option');
  placeholder.value='';placeholder.textContent=tradePartnerPrompt(select);
  select.replaceChildren(placeholder);
  tradeUiState.browser.counterparties.forEach(team=>{const option=document.createElement('option');option.value=team.team_id;option.textContent=team.display_name;if(team.team_id===tradeUiState.counterpartyTeamId)option.selected=true;select.appendChild(option)});
  qs('#focal-trade-team').textContent=tradeUiState.browser.focal_team.display_name;qs('#counterparty-trade-team').textContent=currentCounterparty()?.display_name||'Counterparty';
}

function renderTradeAnalysisNotice(message){
  const panel=qs('#trade-analysis-empty');if(!panel)return;if(message){panel.textContent=message;return}
  const ready=tradeUiState.counterpartyTeamId&&tradeUiState.focalSelected.size&&tradeUiState.counterpartySelected.size;
  if(window.fsfflStudioEnabled){panel.textContent=ready?'Ready to evaluate both teams.':'Choose at least one asset on each side to evaluate the deal.';return;}
  panel.textContent=ready?'Draft ready. Analyze Trade submits these canonically owned assets to the authoritative Trade Decision endpoint. Broad Market percentiles shown above are market context only; Decision owns bilateral package economics and consequences.':'Select at least one asset from each side. Broad Market is market context only; it is not a trade grade, recommendation, acceptance probability, or package economics.';
}

function tradeTeamName(teamId){
  if(tradeUiState.browser?.focal_team?.team_id===teamId)return tradeUiState.browser.focal_team.display_name;
  return(tradeUiState.browser?.counterparties||[]).find(team=>team.team_id===teamId)?.display_name||teamId;
}
function signedTradeNumber(value,digits=2){if(typeof value!=='number')return'—';const n=value.toFixed(digits);return value>0?`+${n}`:n}
function signedTradePercentPoints(value,digits=1){return window.fsfflMobile?.formatProbabilityDelta?.(value,digits)??(Number.isFinite(value)?`${signedTradeNumber(value*100,digits)} pp`:'—')}
function tradeDirectionText(value){return value?value.replaceAll('_',' '):'unavailable'}
function analysisSide(result,teamId){
  const evaluation=[result.evaluation?.side_a,result.evaluation?.side_b].find(side=>side?.team_id===teamId)||null;
  const decision=[result.decision?.side_a,result.decision?.side_b].find(side=>side?.team_id===teamId)||null;
  const economics=[result.economics?.side_a,result.economics?.side_b].find(side=>side?.team_id===teamId)||null;
  return{evaluation,decision,economics};
}
function marketPackageMarkup(summary,label){
  if(!summary)return`<div><span class="metric-label">${escapeHtml(label)}</span><strong style="display:block;margin-top:4px">—</strong><small style="color:var(--muted)">Evidence unavailable</small></div>`;
  const scale=summary.scale?.scale_id||'governed market scale';
  return`<div><span class="metric-label">${escapeHtml(label)}</span><strong style="display:block;margin-top:4px">${fmtNumber(summary.mean_value,2)}</strong><small style="color:var(--muted)">${escapeHtml(scale)} · ${summary.included_asset_ids?.length||0} evidenced asset(s)</small></div>`;
}
function rosterMetricMarkup(label,value,direction,digits=2){
  return`<div><span class="metric-label">${escapeHtml(label)}</span><strong style="display:block;margin-top:4px">${signedTradeNumber(value,digits)}</strong><small style="color:var(--muted);text-transform:capitalize">${escapeHtml(tradeDirectionText(direction))}</small></div>`;
}
function sideAnalysisMarkup(result,teamId){
  const side=analysisSide(result,teamId),delta=side.evaluation?.delta,resilience=delta?.resilience;
  const rosterReady=Boolean(resilience);
  return`<article style="border:1px solid var(--line);border-radius:12px;padding:14px;background:#0a1120">
    <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;margin-bottom:12px"><div><p class="eyebrow" style="margin-bottom:5px">Franchise impact</p><h3 style="margin:0">${escapeHtml(tradeTeamName(teamId))}</h3></div><span class="trade-count" style="text-transform:capitalize">${escapeHtml(tradeDirectionText(side.decision?.shape||'incomplete'))}</span></div>
    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-bottom:14px">
      ${rosterMetricMarkup('Largest lineup-loss exposure',resilience?.largest_single_player_lineup_drop,side.decision?.largest_single_player_lineup_drop)}
      ${rosterMetricMarkup('Forecasted bench depth',resilience?.bench_forecasted_count,side.decision?.bench_forecasted_count,0)}
      ${rosterMetricMarkup('Unavailable players',resilience?.unavailable_count,side.decision?.unavailable_count,0)}
      ${rosterMetricMarkup('Missing forecasts',resilience?.missing_forecast_count,side.decision?.missing_forecast_count,0)}
    </div>
    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;padding-top:12px;border-top:1px solid var(--line)">
      ${marketPackageMarkup(side.economics?.sent_market,'Market evidence sent')}
      ${marketPackageMarkup(side.economics?.received_market,'Market evidence received')}
    </div>
    ${rosterReady?'':'<p style="color:var(--muted);font-size:12px;margin:12px 0 0">Roster consequence evidence is not available for this side.</p>'}
  </article>`;
}
function renderTradeAnalysis(result){
  const panel=qs('#trade-analysis-empty');if(!panel)return;
  const focalId=result.focal_team_id,counterpartyId=result.counterparty_team_id;
  const competitiveReady=Boolean(result.availability?.competitive_outcomes);
  const decisionShape=result.decision?.shape?tradeDirectionText(result.decision.shape):'incomplete';
  const warnings=(result.warnings||[]).map(item=>`<li>${escapeHtml(item)}</li>`).join('');
  panel.innerHTML=`<div style="width:100%;text-align:left">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:14px"><div><p class="eyebrow">Current analysis</p><h3 style="margin:0">Bilateral consequence view</h3><p style="color:var(--muted);font-size:12px;margin:7px 0 0">Decision shape: <strong style="color:var(--text);text-transform:capitalize">${escapeHtml(decisionShape)}</strong>. This is descriptive evidence, not a trade grade or recommendation.</p></div><span class="status-chip">${result.availability?.roster_consequences?'Roster impact ready':'Partial evidence'}</span></div>
    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px">${sideAnalysisMarkup(result,focalId)}${sideAnalysisMarkup(result,counterpartyId)}</div>
    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px">
      <div style="border:1px solid var(--line);border-radius:10px;padding:12px"><span class="metric-label">Competitive impact</span><strong style="display:block;margin:5px 0">${competitiveReady?'Ready':'Run simulation on demand'}</strong><small style="color:var(--muted)">Win, playoff and first-place deltas come only from the changed roster running through NEXT-4 Simulation authority.</small></div>
      <div style="border:1px solid var(--line);border-radius:10px;padding:12px"><span class="metric-label">Behavioral plausibility</span><strong style="display:block;margin:5px 0">Descriptive evidence only</strong><small style="color:var(--muted)">Owner Behavioral Intelligence can inform negotiation context without inventing an acceptance percentage.</small></div>
    </div>
    <div id="trade-simulation-result" style="margin-top:12px"></div>
    <div id="trade-frontier-result" style="margin-top:12px"></div>
    ${warnings?`<details style="margin-top:12px"><summary style="cursor:pointer;color:var(--accent)">Evidence & limitations</summary><ul style="color:var(--muted);font-size:12px;line-height:1.5;padding-left:18px">${warnings}</ul></details>`:''}
    <p style="color:var(--muted);font-size:11px;margin:12px 0 0">Broad Market and 3-Year Intrinsic are evidence lenses; Trade Decision remains the authority for bilateral package economics and consequences.</p>
  </div>`;
}

async function readTradeFrontier(priceSide){
  const payload=tradeDraftPayload();
  if(priceSide)payload.price_side=priceSide;
  const result=await api('/api/trade-center/frontier',{method:'POST',body:JSON.stringify(payload)});
  tradeRequireCurrentEvidence(result);
  return result;
}
function tradeDraftPayload(){const payload={counterparty_team_id:tradeUiState.counterpartyTeamId,focal_asset_refs:[...tradeUiState.focalSelected],counterparty_asset_refs:[...tradeUiState.counterpartySelected]};if(tradeUiState.searchInstructions&&tradeUiState.searchInstructionsContextKey===tradeContextKey())payload.search_instructions=tradeUiState.searchInstructions;return payload}
function renderTradeSimulationResult(result){
  const target=qs('#trade-simulation-result');if(!target)return;
  const rows=result.team_deltas||[];
  target.innerHTML=`<div style="border:1px solid var(--line);border-radius:12px;padding:14px"><div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap"><div><p class="eyebrow">NEXT-4 scenario simulation</p><h3 style="margin:0">Competitive impact after the trade</h3></div><span class="status-chip">${Number(result.scenario_simulation_count||0).toLocaleString()} simulations</span></div><div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px">${rows.map(row=>{const c=row.competitive||{};return`<article style="border:1px solid var(--line);border-radius:10px;padding:12px"><strong>${escapeHtml(tradeTeamName(row.team_id))}</strong><div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:10px"><div><small>Expected wins</small><strong style="display:block">${signedTradeNumber(c.expected_wins,2)}</strong></div><div><small>Playoff odds</small><strong style="display:block">${signedTradePercentPoints(c.playoff_probability,1)}</strong></div><div><small>First-place odds</small><strong style="display:block">${signedTradePercentPoints(c.first_place_probability,1)}</strong></div></div></article>`}).join('')}</div><p style="color:var(--muted);font-size:11px;margin:10px 0 0">These deltas are returned by NEXT-4 Team Utility after authoritative baseline and changed-state simulations; the browser only formats them.</p></div>`;
}
function frontierPackageMarkup(items){return(items||[]).map(item=>escapeHtml(item.label)).join(' + ')||'—'}
function renderTradeFrontierResult(result){
  const target=qs('#trade-frontier-result');if(!target)return;
  const points=(result.points||[]).filter(point=>!point.is_seed);
  const ordered=[...points].sort((a,b)=>{const rank=value=>value==='mutual_gain_candidate'?0:value==='mixed'?1:value==='neutral'?2:value==='counterparty_dominated'?4:3;return rank(a.feasibility_shape)-rank(b.feasibility_shape)||a.depth-b.depth});
  const visible=ordered.slice(0,18);
  target.innerHTML=`<div style="border:1px solid var(--line);border-radius:12px;padding:14px"><div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap"><div><p class="eyebrow">NEXT-6 price discovery</p><h3 style="margin:0">Adjacent negotiation frontier</h3><p style="color:var(--muted);font-size:12px;margin:6px 0 0">These are canonically owned package variations evaluated through NEXT-5. Search does not rewrite Value to balance a trade.</p></div><span class="status-chip">${Number(result.evaluated_count||0).toLocaleString()} packages tested</span></div><div class="table-wrap" style="margin-top:12px"><table><thead><tr><th>Your package</th><th>Their package</th><th>Bilateral shape</th><th>Feasibility</th><th>Authority</th></tr></thead><tbody>${visible.length?visible.map(point=>`<tr><td>${frontierPackageMarkup(point.focal_assets)}</td><td>${frontierPackageMarkup(point.counterparty_assets)}</td><td style="text-transform:capitalize">${escapeHtml(tradeDirectionText(point.decision_shape))}</td><td style="text-transform:capitalize">${escapeHtml(tradeDirectionText(point.feasibility_shape))}</td><td style="text-transform:capitalize">${escapeHtml(tradeDirectionText(point.action_authority))}</td></tr>`).join(''):'<tr><td colspan="5">No adjacent packages were produced inside the current search bounds.</td></tr>'}</tbody></table></div><p style="color:var(--muted);font-size:11px;margin:10px 0 0">Showing up to 18 nearby package points. Unknown materiality or acceptance remains a blocker to action authority rather than being guessed.</p></div>`;
}

function clearTradeDraft(){tradeUiState.searchInstructions=null;tradeUiState.searchInstructionsContextKey=null;tradeUiState.focalSelected.clear();tradeUiState.counterpartySelected.clear();invalidateTradeScenario();renderTradeDraftSide('focal');renderTradeDraftSide('counterparty');renderTradeAssetList('focal');renderTradeAssetList('counterparty');updateAnalyzeTradeState();renderTradeAnalysisNotice()}
function chooseTradeCounterparty(teamId){tradeUiState.counterpartyTeamId=teamId;tradeUiState.counterpartySelected.clear();invalidateTradeScenario();const search=qs('#counterparty-asset-filter');if(search)search.value='';['type','position','slot'].forEach(kind=>{const control=qs(`#${tradeFilterId('counterparty',kind)}`);if(control)control.value=''});renderTradeCounterparties();renderTradeDraftSide('counterparty');renderTradeAssetList('counterparty');updateAnalyzeTradeState();renderTradeAnalysisNotice()}

async function analyzeTradeDraft(){
  const button=qs('#analyze-trade');if(button){button.disabled=true;button.textContent='Analyzing…'}invalidateTradeScenario();renderTradeAnalysisNotice('Building governed bilateral consequences…');
  const request=tradeBeginRequest('analysis');
  try{const result=await api('/api/trade-center/analyze',{method:'POST',body:JSON.stringify(tradeDraftPayload())});if(!tradeRequestIsCurrent(request))return;tradeRequireCurrentEvidence(result);renderTradeAnalysis(result);['#simulate-trade','#explore-price'].forEach(selector=>{const action=qs(selector);if(action)action.disabled=false})}
  catch(error){if(tradeRequestIsCurrent(request))renderTradeAnalysisNotice(`Trade analysis is unavailable for this draft: ${error.message}. Your visual draft is preserved.`)}finally{if(button&&tradeRequestIsCurrent(request)){button.textContent='Analyze Trade';updateAnalyzeTradeState()}}
}

async function simulateTradeDraft(){
  const request=tradeBeginRequest('simulation');
  const button=qs('#simulate-trade');if(button){button.disabled=true;button.textContent='Simulating…'}const target=qs('#trade-simulation-result');if(target)target.innerHTML='<div class="chart-empty"><p>Running the changed roster through governed NEXT-4 simulation…</p></div>';
  try{const result=await api('/api/trade-center/simulate',{method:'POST',body:JSON.stringify(tradeDraftPayload())});if(!tradeRequestIsCurrent(request))return;tradeRequireCurrentEvidence(result);renderTradeSimulationResult(result)}
  catch(error){
    if(!tradeRequestIsCurrent(request))return;
    const node=qs('#trade-simulation-result');
    if(node)node.innerHTML=`<div class="chart-empty"><p>Post-trade simulation is unavailable: ${escapeHtml(error.message)}</p></div>`;
    return {unavailableReason:error.message||'The season simulation could not finish.'};
  }
  finally{if(button&&tradeRequestIsCurrent(request)){button.disabled=false;button.textContent='Simulate impact'}}
}

async function exploreTradeFrontier(){
  const request=tradeBeginRequest('frontier');
  const button=qs('#explore-price');if(button){button.disabled=true;button.textContent='Exploring…'}const target=qs('#trade-frontier-result');if(target)target.innerHTML='<div class="chart-empty"><p>Walking the governed NEXT-6 negotiation frontier…</p></div>';
  try{const result=await readTradeFrontier();if(!tradeRequestIsCurrent(request))return;renderTradeFrontierResult(result)}
  catch(error){const node=qs('#trade-frontier-result');if(node&&tradeRequestIsCurrent(request))node.innerHTML=`<div class="chart-empty"><p>Price frontier is unavailable: ${escapeHtml(error.message)}</p></div>`}
  finally{if(button&&tradeRequestIsCurrent(request)){button.disabled=false;button.textContent='Explore price frontier'}}
}

function loadTradeCenter(){
  if(!state.context?.team_id)return Promise.resolve();
  const contextKey=tradeContextKey(),teamId=state.context.team_id,stateId=state.context.state_id;
  if(tradeUiState.loadPromise&&tradeUiState.loadContextKey===contextKey)return tradeUiState.loadPromise;
  const sequence=++tradeUiState.loadSequence;
  const current=()=>sequence===tradeUiState.loadSequence&&contextKey===tradeContextKey();
  tradeUiState.loadContextKey=contextKey;tradeUiState.loading=true;
  const focalAssets=qs('#focal-assets');if(focalAssets)focalAssets.innerHTML='<p class="trade-empty">Loading canonical assets…</p>';
  const pending=Promise.resolve().then(async()=>{
  try{const browserPromise=api('/api/trade-center/browser');const valuesPromise=state.valueCatalog?Promise.resolve(state.valueCatalog):(state.context?.value_ready?api('/api/values').catch(()=>null):Promise.resolve(null));const[browser,values]=await Promise.all([browserPromise,valuesPromise]);if(!current())return;if(browser.state_id!==stateId||browser.focal_team?.team_id!==teamId)throw new Error('League data changed. Reopen Trade Center for the current roster');tradeUiState.browser=browser;tradeUiState.browserContextKey=contextKey;
    tradeUiState.valueLenses=null;
    void api('/api/league/value-lenses').then(payload=>{
      if(!current()||tradeUiState.browser!==browser||state?.route!=='trade_center'||state.context?.state_id!==browser.state_id||payload?.league_state_id!==browser.state_id)return;
      tradeUiState.valueLenses=payload;renderTradeAssetList('focal');renderTradeAssetList('counterparty');
    }).catch(()=>{});
    if(values)state.valueCatalog=values;if(tradeUiState.counterpartyTeamId&&!browser.counterparties.some(team=>team.team_id===tradeUiState.counterpartyTeamId))tradeUiState.counterpartyTeamId='';tradeUiState.focalSelected=new Set([...tradeUiState.focalSelected].filter(ref=>browser.focal_team.assets.some(item=>item.available!==false&&item.asset_ref===ref)));const counterparty=currentCounterparty();tradeUiState.counterpartySelected=new Set([...tradeUiState.counterpartySelected].filter(ref=>counterparty?.assets.some(item=>item.available!==false&&item.asset_ref===ref)));ensureTradeFilters('focal');ensureTradeFilters('counterparty');renderTradeCounterparties();renderTradeDraftSide('focal');renderTradeDraftSide('counterparty');renderTradeAssetList('focal');renderTradeAssetList('counterparty');updateAnalyzeTradeState();invalidateTradeScenario();renderTradeAnalysisNotice();const label=qs('#trade-state-label span:last-child');if(label)label.textContent=`Canonical ownership · ${String(browser.state_id).slice(0,12)}…`}
  catch(error){if(current()&&focalAssets)focalAssets.innerHTML=`<p class="trade-empty">Unable to load Trade Center: ${escapeHtml(error.message)}</p>`}finally{if(sequence===tradeUiState.loadSequence){tradeUiState.loading=false;tradeUiState.loadPromise=null}}
  });tradeUiState.loadPromise=pending;return pending;
}

function wireTradeCenter(){
  qs('#counterparty-select')?.addEventListener('change',event=>chooseTradeCounterparty(event.target.value));
  qs('#focal-asset-filter')?.addEventListener('input',()=>renderTradeAssetList('focal'));
  qs('#counterparty-asset-filter')?.addEventListener('input',()=>renderTradeAssetList('counterparty'));
  qs('#clear-trade')?.addEventListener('click',clearTradeDraft);qs('#analyze-trade')?.addEventListener('click',analyzeTradeDraft);qs('#simulate-trade')?.addEventListener('click',simulateTradeDraft);qs('#explore-price')?.addEventListener('click',exploreTradeFrontier);
  qsa('[data-route="trade_center"],[data-route-link="trade_center"]').forEach(button=>button.addEventListener('click',()=>setTimeout(loadTradeCenter,0)));
}

wireTradeCenter();
