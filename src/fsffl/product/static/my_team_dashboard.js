const fsfflMyTeamState={view:null,valueLenses:null,careerIntrinsic:null,careerIntrinsicPromise:null,careerIntrinsicStateId:null,careerIntrinsicPublicationId:null,leagueViews:[],leagueSource:'',currentPositionDepth:null,valueLensLoading:false,valueLensGeneration:0,careerIntrinsicGeneration:0};

function myTeamEsc(value){return String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#039;')}
function myTeamNum(value,digits=1){return typeof value==='number'&&Number.isFinite(value)?value.toFixed(digits):'—'}
function myTeamPct(value,digits=0){return window.fsfflMobile?.formatOdds?.(value)??(Number.isFinite(value)?`${(value*100).toFixed(digits)}%`:'—')}
function myTeamAge(value){return typeof value==='number'&&Number.isFinite(value)?(Number.isInteger(value)?String(value):value.toFixed(1)):'—'}
function myTeamPanel(){return document.querySelector('#generic-screen .panel')}
function myTeamLensMap(){const payload=fsfflMyTeamState.valueLenses;return new Map((myTeamCareerMatchesView(payload)?payload.players||[]:[]).map(item=>[item.player_id,item]))}
function myTeamIntrinsicNumber(id){const row=myTeamLensMap().get(id);return typeof row?.intrinsic_percentile==='number'&&Number.isFinite(row.intrinsic_percentile)?row.intrinsic_percentile:null}
function myTeamIntrinsicIndex(id){const row=myTeamLensMap().get(id);return typeof row?.intrinsic_value_index==='number'&&Number.isFinite(row.intrinsic_value_index)?row.intrinsic_value_index:null}
function myTeamCareerMatchesView(payload){
  const view=fsfflMyTeamState.view;
  const served=view?.presentation_continuity?.served_league_state_id||view?.context?.league_state_id;
  return Boolean(served)&&Boolean(view?.publication_generation_id)&&payload?.league_state_id===served
    &&payload?.publication_generation_id===view.publication_generation_id;
}
function myTeamCareerEstimate(id){
  const published=myTeamLensMap().get(id);
  if(published?.career_status==='ready'&&typeof published.career_intrinsic_index==='number'&&Number.isFinite(published.career_intrinsic_index))return published;
  return myTeamCareerMatchesView(fsfflMyTeamState.careerIntrinsic)?(fsfflMyTeamState.careerIntrinsic.estimates||[]).find(row=>row.player_id===id)||null:null;
}
function myTeamCareerDisplay(id){
  const estimate=myTeamCareerEstimate(id),index=estimate?.career_intrinsic_index,raw=estimate?.raw_career_forward_reference;
  if(typeof index==='number'&&Number.isFinite(index))return `${Math.round(index).toLocaleString()}${estimate?.career_index_overflow?'+':''}<small>raw Career ${myTeamNum(raw,1)}</small>`;
  const reason=fsfflMyTeamState.careerIntrinsic?.player_coverage_failures?.[id]||fsfflMyTeamState.careerIntrinsic?.reason||'Career evidence is unavailable for this player and State.';
  return `<span title="${myTeamEsc(reason)}">${fsfflMyTeamState.careerIntrinsic?.status==='building'?'Preparing…':'Unavailable'}</span><small>${typeof raw==='number'?`raw Career ${myTeamNum(raw,1)}`:'Career index · 0–10,000'}</small>`;
}
function myTeamCareerScopeActive(expectedStateId,expectedGenerationId){
  const view=fsfflMyTeamState.view;
  const served=view?.presentation_continuity?.served_league_state_id||view?.context?.league_state_id;
  return state?.route==='my_team'&&state?.context?.state_id===expectedStateId
    &&served===expectedStateId&&Boolean(expectedGenerationId)&&view?.publication_generation_id===expectedGenerationId;
}
function resetCareerRequestForState(expectedStateId){
  if(fsfflMyTeamState.careerIntrinsicStateId===expectedStateId)return;
  fsfflMyTeamState.careerIntrinsicGeneration+=1;
  fsfflMyTeamState.careerIntrinsicStateId=null;fsfflMyTeamState.careerIntrinsicPromise=null;
  // Retain completed evidence only when it still matches the visible last-good
  // publication. The new target must not erase or relabel that information.
  if(fsfflMyTeamState.careerIntrinsic?.status!=='ready'||!myTeamCareerMatchesView(fsfflMyTeamState.careerIntrinsic))fsfflMyTeamState.careerIntrinsic=null;
}
async function loadCareerIntrinsicForState(expectedStateId){
  if(!expectedStateId)return null;
  const expectedGenerationId=fsfflMyTeamState.view?.publication_generation_id||null;
  if(!myTeamCareerScopeActive(expectedStateId,expectedGenerationId))return null;
  if(fsfflMyTeamState.careerIntrinsicPromise&&fsfflMyTeamState.careerIntrinsicStateId===expectedStateId&&fsfflMyTeamState.careerIntrinsicPublicationId===expectedGenerationId)return fsfflMyTeamState.careerIntrinsicPromise;
  if(fsfflMyTeamState.careerIntrinsic?.status==='ready'&&myTeamCareerMatchesView(fsfflMyTeamState.careerIntrinsic))return fsfflMyTeamState.careerIntrinsic;
  const generation=++fsfflMyTeamState.careerIntrinsicGeneration;
  fsfflMyTeamState.careerIntrinsicStateId=expectedStateId;
  fsfflMyTeamState.careerIntrinsicPublicationId=expectedGenerationId;
  fsfflMyTeamState.careerIntrinsic={status:'loading',league_state_id:expectedStateId,estimates:[]};
  const task=(async()=>{
    try{
      for(let attempt=0;attempt<16;attempt+=1){
        if(generation!==fsfflMyTeamState.careerIntrinsicGeneration||!myTeamCareerScopeActive(expectedStateId,expectedGenerationId))return null;
        const query=new URLSearchParams({state_id:expectedStateId});
        if(expectedGenerationId)query.set('publication_generation_id',expectedGenerationId);
        const payload=await api('/api/value/career-intrinsic-v1?'+query);
        if(generation!==fsfflMyTeamState.careerIntrinsicGeneration||!myTeamCareerScopeActive(expectedStateId,expectedGenerationId))return null;
        if(payload?.league_state_id&&payload.league_state_id!==expectedStateId)throw new Error('Career evidence belongs to a different served State.');
        if(payload?.status==='ready'){
          if(!myTeamCareerMatchesView(payload))throw new Error('Career publication changed while loading.');
          fsfflMyTeamState.careerIntrinsic=payload;return payload;
        }
        if(payload?.status==='unavailable'||payload?.status==='refresh_required'){fsfflMyTeamState.careerIntrinsic=payload;return payload}
        if(payload?.status==='building')fsfflMyTeamState.careerIntrinsic=payload;
        if(attempt<15)await new Promise(resolve=>setTimeout(resolve,Math.min(10000,Math.max(1500,Number(payload?.retry_after_ms)||1500)*(attempt+1))));
      }
      fsfflMyTeamState.careerIntrinsic={status:'unavailable',league_state_id:expectedStateId,estimates:[],reason:'Career Intrinsic is still preparing; reopen this view to retry.'};
      return fsfflMyTeamState.careerIntrinsic;
    }catch(error){
      if(generation===fsfflMyTeamState.careerIntrinsicGeneration)fsfflMyTeamState.careerIntrinsic={status:'unavailable',league_state_id:expectedStateId,estimates:[],reason:error?.message||String(error)};
      return fsfflMyTeamState.careerIntrinsic;
    }finally{
      if(generation===fsfflMyTeamState.careerIntrinsicGeneration)fsfflMyTeamState.careerIntrinsicPromise=null;
    }
  })();
  fsfflMyTeamState.careerIntrinsicPromise=task;
  return task;
}
function myTeamIntrinsic(id){const index=myTeamIntrinsicIndex(id),pct=myTeamIntrinsicNumber(id);if(index!=null)return `${Math.round(index).toLocaleString()}<small>${pct==null?'':`${Math.round(pct*100)}th pct`}</small>`;if(fsfflMyTeamState.valueLensLoading)return'Loading…';const reason=fsfflMyTeamState.valueLenses?.fsffl_intrinsic?.reason||fsfflMyTeamState.valueLenses?.message||'Governed 3-Year Intrinsic is unavailable for the current league state.';return `<span class="franchise-intrinsic-unavailable">Unavailable<small>${myTeamEsc(reason)}</small></span>`}
function myTeamMarketNumber(player){const estimate=player?.value_profile?.market_price;return estimate?.scale?.scale_id==='dynasty-market-percentile'&&typeof estimate?.distribution?.mean==='number'&&Number.isFinite(estimate.distribution.mean)?estimate.distribution.mean:null}
function myTeamMarketIndex(player){const row=myTeamLensMap().get(player?.player_id);return typeof row?.broad_market_value_index==='number'&&Number.isFinite(row.broad_market_value_index)?row.broad_market_value_index:null}
function myTeamProjectionObservation(player){if(typeof window.fsfflDisplayedProjectionObservation==='function')return window.fsfflDisplayedProjectionObservation(player);const observations=player?.forecasts||[];return observations.find(item=>item.metric==='fantasy_points'&&item.horizon==='season')||null}
function myTeamProjectionNumber(player){return Number.isFinite(player?.season_fantasy_points_projection)?player.season_fantasy_points_projection:null}
function myTeamProjection(player){const value=myTeamProjectionNumber(player);return value==null?'—':value.toFixed(1)}
function myTeamMarket(player){const estimate=player?.value_profile?.market_price,index=myTeamMarketIndex(player),pct=myTeamMarketNumber(player);if(estimate?.scale?.scale_id==='fsffl-market-cardinal'&&typeof estimate?.distribution?.mean==='number'&&Number.isFinite(estimate.distribution.mean))return `${Math.round(estimate.distribution.mean).toLocaleString()}<small>Broad Market Cardinal</small>`;return index==null?(pct==null?'—':`${Math.round(pct*100)}th pct`):`${Math.round(index).toLocaleString()}<small>${pct==null?'':`${Math.round(pct*100)}th pct`}</small>`}
function myTeamAllLeaguePlayers(){return fsfflMyTeamState.leagueViews.flatMap(team=>team.players||[])}
function myTeamPositionRank(player,kind){const candidates=myTeamAllLeaguePlayers().filter(row=>row.position===player.position).map(row=>({id:row.player_id,value:kind==='projection'?myTeamProjectionNumber(row):kind==='intrinsic'?myTeamIntrinsicNumber(row.player_id):myTeamMarketNumber(row)})).filter(row=>typeof row.value==='number').sort((a,b)=>b.value-a.value);const index=candidates.findIndex(row=>row.id===player.player_id);return index<0?null:{rank:index+1,count:candidates.length}}
function myTeamRankText(rank){return rank?`#${rank.rank} of ${rank.count}`:'—'}
function myTeamLeagueOutcomeRank(metric){const rows=fsfflMyTeamState.leagueViews.map(view=>({team_id:view.team_id,value:view.utility?.competitive_outcome?.[metric]})).filter(row=>typeof row.value==='number').sort((a,b)=>b.value-a.value);const index=rows.findIndex(row=>row.team_id===state?.context?.team_id);return index<0?null:{rank:index+1,count:rows.length}}
function myTeamTeamName(teamId){if(!teamId)return'';if(teamId===state?.context?.team_id)return'own';return(state?.context?.teams||[]).find(team=>team.team_id===teamId)?.display_name||'original team'}
function myTeamOrdinalRound(round){const n=Number(round);if(n===1)return'1st';if(n===2)return'2nd';if(n===3)return'3rd';return`${n}th`}
function myTeamArchiveRight(pick){
  const id=pick.pick_id;
  const match=/^(sleeper:[0-9]+):pick:([0-9]{4}):([1-9][0-9]*):([1-9][0-9]*)$/.exec(id);
  if(!match)return id;
  const [,league,season,round,origin]=match;
  if(league!==pick.league_id||Number(season)!==pick.season||Number(round)!==pick.round||
      pick.original_team_id!==league+':team:'+origin)return id;
  return 'sleeper:pick:'+season+':'+round+':'+origin;
}
function myTeamPickLabel(row){const pick=row.pick||{};const season=pick.season??'Future';const round=pick.round!=null?myTeamOrdinalRound(pick.round):'pick';const owner=myTeamTeamName(pick.original_team_id);const label=row.position_label||`${season} ${round}`;return `${label}${owner?` (${owner})`:''}`}
function myTeamStateLabel(value){return value&&value!=='unknown'?String(value).replaceAll('_',' '):'Not classified'}
function myTeamStrengths(view){return(view?.position_strengths||[]).filter(row=>typeof row?.strength_index==='number'&&Number.isFinite(row.strength_index)).sort((a,b)=>b.strength_index-a.strength_index)}
function myTeamAverageAge(players){const ages=(players||[]).map(row=>row.age_years).filter(value=>typeof value==='number'&&Number.isFinite(value));return ages.length?ages.reduce((sum,value)=>sum+value,0)/ages.length:null}
function myTeamRankedAssets(players){const useIntrinsic=(fsfflMyTeamState.valueLenses?.fsffl_intrinsic?.status||'')!=='unavailable';return(players||[]).map(player=>({player,value:useIntrinsic?myTeamIntrinsicNumber(player.player_id):myTeamMarketNumber(player),lens:useIntrinsic?'3-Year Intrinsic':'Broad Market'})).filter(row=>row.value!=null).sort((a,b)=>b.value-a.value)}
function myTeamPickSeasons(view){const map=new Map();for(const row of view?.draft_picks||[]){const season=row?.pick?.season;if(season==null)continue;const bucket=map.get(season)||[];bucket.push(row);map.set(season,bucket)}return[...map.entries()].sort((a,b)=>a[0]-b[0])}
function myTeamStrengthDirection(value){if(typeof value!=='number')return'No current evidence';const delta=value-100;if(Math.abs(delta)<1)return'At league average';return`${Math.abs(delta).toFixed(0)}% ${delta>0?'above':'below'} league average`}
function myTeamStrengthBar(row){const value=Math.max(0,Math.min(160,row.strength_index));const pct=Math.min(100,value/1.6);return `<article class="franchise-position-row"><div class="franchise-position-label"><strong>${myTeamEsc(row.position)}</strong><span>${row.league_rank&&row.team_count?`#${row.league_rank} of ${row.team_count}`:'League rank unavailable'}</span></div><div class="franchise-position-track" aria-label="${myTeamEsc(row.position)} strength ${Math.round(row.strength_index)}, league average 100"><span style="width:${pct.toFixed(1)}%"></span><i style="left:62.5%" aria-hidden="true"></i></div><div class="franchise-position-value"><strong>${Math.round(row.strength_index)}</strong><span>${myTeamEsc(myTeamStrengthDirection(row.strength_index))}</span></div></article>`}
function myTeamAssetChip(row,index){return `<button type="button" class="franchise-asset" data-player-intelligence-id="${myTeamEsc(row.player.player_id)}"><span class="franchise-asset-rank">${index+1}</span><span><strong>${myTeamEsc(row.player.full_name)}</strong><small>${myTeamEsc(row.player.position)} · age ${myTeamAge(row.player.age_years)} · ${myTeamEsc(row.lens)}</small></span><b>${row.lens==='3-Year Intrinsic'?(myTeamIntrinsicIndex(row.player.player_id)==null?`${Math.round(row.value*100)}th pct`:Math.round(myTeamIntrinsicIndex(row.player.player_id)).toLocaleString()):(myTeamMarketIndex(row.player)==null?`${Math.round(row.value*100)}th pct`:Math.round(myTeamMarketIndex(row.player)).toLocaleString())}</b></button>`}
function myTeamPickTrajectory(view){const seasons=myTeamPickSeasons(view);if(!seasons.length)return'<p class="franchise-empty">No owned draft picks are exposed in the current team view.</p>';return seasons.map(([season,rows])=>{const rounds=new Map();rows.forEach(row=>{const round=row.pick?.round;if(round!=null)rounds.set(round,(rounds.get(round)||0)+1)});const labels=[...rounds.entries()].sort((a,b)=>a[0]-b[0]).map(([round,count])=>`${count}× ${myTeamOrdinalRound(round)}`).join(' · ');return `<div class="franchise-pick-year"><strong>${season}</strong><span>${rows.length} pick${rows.length===1?'':'s'}</span><small>${myTeamEsc(labels||'Round detail unavailable')}</small></div>`}).join('')}
function myTeamStarterOrder(player){const order={QB:0,RB:10,WR:20,TE:30,FLEX:40,SUPERFLEX:50,K:60,DST:70};return order[player.projected_lineup_slot]??90}
function myTeamRosterRows(players){return[...(players||[])].sort((a,b)=>{if(Boolean(a.projected_starter)!==Boolean(b.projected_starter))return a.projected_starter?-1:1;if(a.projected_starter&&b.projected_starter){const d=myTeamStarterOrder(a)-myTeamStarterOrder(b);if(d)return d;return(myTeamProjectionNumber(b)??-Infinity)-(myTeamProjectionNumber(a)??-Infinity)}const slots={BENCH:0,TAXI:10,IR:20};const d=(slots[a.roster_slot]??30)-(slots[b.roster_slot]??30);if(d)return d;return(myTeamMarketNumber(b)??-Infinity)-(myTeamMarketNumber(a)??-Infinity)})}
function myTeamPlayerTable(rows,emptyText){const body=rows.map(player=>`<tr><td>${myTeamEsc(player.projected_starter?(player.projected_lineup_slot||'Starter'):player.roster_slot)}</td><td><button type="button" class="pi-player-link" data-player-intelligence-id="${myTeamEsc(player.player_id)}"><strong>${myTeamEsc(player.full_name)}</strong></button><small>${myTeamEsc(player.position)} · age ${myTeamAge(player.age_years)}</small></td><td>${myTeamProjection(player)}<small>${myTeamRankText(myTeamPositionRank(player,'projection'))} at ${myTeamEsc(player.position)}</small></td><td><strong>${myTeamMarket(player)}</strong><small>${myTeamRankText(myTeamPositionRank(player,'market'))} at ${myTeamEsc(player.position)}</small></td><td><strong>${myTeamIntrinsic(player.player_id)}</strong><small>${myTeamRankText(myTeamPositionRank(player,'intrinsic'))} at ${myTeamEsc(player.position)}</small></td><td><strong>${myTeamCareerDisplay(player.player_id)}</strong></td></tr>`).join('');return `<div class="table-wrap franchise-table-wrap"><table><thead><tr><th>Role</th><th>Player</th><th>Season projection</th><th>Broad Market Value Index</th><th>3-Year Intrinsic Index (0–10,000)</th><th>Career Intrinsic Index (0–10,000)</th></tr></thead><tbody>${body||`<tr><td colspan="6">${myTeamEsc(emptyText)}</td></tr>`}</tbody></table></div>`}
function myTeamTabButton(id,label,active){return `<button type="button" role="tab" data-franchise-tab="${id}" aria-selected="${active?'true':'false'}">${label}</button>`}
function myTeamDiagnosisSentence(view,strongest,weakest){if(!view?.forecast_authority?.evidence_basis)return`Canonical roster State is current for ${view.display_name}. Forecast, Simulation-derived classification and position strength are not currently authoritative.`;const stateLabel=myTeamStateLabel(view.utility?.calculated_competitive_state);if(strongest&&weakest&&strongest.position!==weakest.position)return`${view.display_name} profiles as ${stateLabel}. ${strongest.position} is the clearest current lineup advantage; ${weakest.position} is the first position to investigate.`;if(strongest)return`${view.display_name} profiles as ${stateLabel}, with ${strongest.position} providing the clearest current lineup edge.`;return`${view.display_name} profiles as ${stateLabel}. Position-strength evidence is not currently available.`}

function myTeamCapabilityNote(){
  const readiness=state?.context?.capability_readiness||{},overall=readiness?.overall_status;
  if(!overall||overall==='full')return'';
  const forecast='Forecast '+fsfflCapabilityDisplay(readiness?.forecast?.status).toLowerCase();
  const simulation=readiness?.simulation?.status==='full'?'Simulation full':'Simulation unavailable';
  const value=readiness?.current_value?.status==='full'?'Current Value full':'Current Value unavailable';
  return `<aside class="franchise-forecast-authority partial"><strong>Current intelligence is partially available</strong><span>${myTeamEsc(forecast)} · ${myTeamEsc(simulation)} · ${myTeamEsc(value)}. Unavailable fields below remain blank rather than using substitutes.</span></aside>`;
}
function renderMyTeamCommandCenter(){
  if(state?.route!=='my_team')return;
  const panel=myTeamPanel();if(!panel)return;const view=fsfflMyTeamState.view;
  if(!view){panel.innerHTML='<p class="eyebrow">Franchise</p><h2>Unable to load your franchise.</h2>';return}
  const roster=myTeamRosterRows(view.players||[]),starters=roster.filter(player=>player.projected_starter),bench=roster.filter(player=>!player.projected_starter),outcome=view.utility?.competitive_outcome,resilience=view.utility?.roster_resilience;
  const strengths=myTeamStrengths(view),strongest=strengths[0]||null,weakest=strengths[strengths.length-1]||null;
  const assets=myTeamRankedAssets(roster),core=assets.slice(0,3),benchAsset=assets.find(row=>!row.player.projected_starter)||null;
  const starterAge=myTeamAverageAge(starters),rosterAge=myTeamAverageAge(roster),stateLabel=myTeamStateLabel(view.utility?.calculated_competitive_state);
  const winRank=myTeamLeagueOutcomeRank('expected_wins'),playoffRank=myTeamLeagueOutcomeRank('playoff_probability');
  const fragility=typeof resilience?.largest_single_player_lineup_drop==='number'?resilience.largest_single_player_lineup_drop:null;
  const benchForecasted=resilience?.bench_forecasted_count,missingForecast=resilience?.missing_forecast_count;
  const picks=[...(view.draft_picks||[])].sort((a,b)=>(a.pick?.season??9999)-(b.pick?.season??9999)||(a.pick?.round??99)-(b.pick?.round??99));
  const pickRows=picks.length?picks.map(row=>`<tr><td><strong>${myTeamEsc(myTeamPickLabel(row))}</strong></td><td>${myTeamMarket({value_profile:row.value_profile})}</td></tr>`).join(''):'<tr><td colspan="2">No owned picks exposed.</td></tr>';

  panel.innerHTML=`<div class="franchise-shell">
    ${myTeamCapabilityNote()}
    <header class="franchise-header"><div><p class="eyebrow">Franchise</p><h2>${myTeamEsc(view.display_name)}</h2><p>${myTeamEsc(myTeamDiagnosisSentence(view,strongest,weakest))}</p></div><span class="franchise-state">${myTeamEsc(stateLabel)}</span></header>
    <nav class="franchise-tabs" role="tablist" aria-label="Franchise views">${myTeamTabButton('diagnosis','Diagnosis',true)}${myTeamTabButton('roster','Roster',false)}${myTeamTabButton('assets','Assets & picks',false)}</nav>
    ${view.forecast_authority?.fallback_active?`<aside class="franchise-forecast-authority fallback"><strong>Preseason Forecast fallback active</strong><span>Season projections use the immutable preserved baseline from ${myTeamEsc(view.forecast_authority.evaluation_as_of||'the preseason snapshot')}. Live provider refresh did not satisfy the current source-health gate. Sources: ${myTeamEsc((view.forecast_authority.successful_source_ids||[]).join(', ')||'preserved baseline')}.</span></aside>`:`<aside class="franchise-forecast-authority"><strong>Current governed Forecast</strong><span>Evidence basis: ${myTeamEsc(view.forecast_authority?.evidence_basis||'unavailable')} · Sources: ${myTeamEsc((view.forecast_authority?.successful_source_ids||[]).join(', ')||'unavailable')} · As of ${myTeamEsc(view.forecast_authority?.evaluation_as_of||'—')}.</span></aside>`}

    <section class="franchise-view" data-franchise-view="diagnosis">
      <section class="franchise-hero">
        <div class="franchise-hero-main"><span class="franchise-kicker">What is driving this team?</span><h3>${strongest?`${myTeamEsc(strongest.position)} carries the clearest edge.`:'Your competitive profile is the starting point.'}</h3><p>${strongest?`${myTeamEsc(strongest.position)} ranks ${strongest.league_rank?`#${strongest.league_rank} of ${strongest.team_count}`:'above the league baseline'} at ${Math.round(strongest.strength_index)} on the governed position-strength index. ${weakest&&weakest.position!==strongest.position?`${myTeamEsc(weakest.position)} is the pressure point at ${Math.round(weakest.strength_index)}.`:''}`:'Current position-strength evidence is unavailable; no substitute score is being invented.'}</p><div class="franchise-hero-actions"><button type="button" class="primary-button" data-franchise-route="opportunities">Find an upgrade</button><button type="button" class="secondary-button" data-franchise-route="trade_center">Build a trade</button></div></div>
        <div class="franchise-outlook"><span>Competitive outlook</span><strong>${myTeamNum(outcome?.expected_wins,2)} wins</strong><small>${winRank?`#${winRank.rank} of ${winRank.count} in expected wins`:'League rank unavailable'}</small><div><b>${myTeamEsc(myTeamPct(outcome?.playoff_unavailability_reason?null:outcome?.playoff_probability,0))}</b><span>playoffs${playoffRank?` · #${playoffRank.rank}`:''}</span></div><div><b>${myTeamEsc(myTeamPct(outcome?.championship_unavailability_reason?null:outcome?.championship_probability,0))}</b><span>title</span></div></div>
      </section>

      <section class="franchise-section"><div class="franchise-section-head"><div><p class="eyebrow">Position profile</p><h3>Where the lineup wins — and where it bends</h3></div><span>100 = league average</span></div><div class="franchise-position-map">${strengths.length?strengths.map(myTeamStrengthBar).join(''):'<p class="franchise-empty">Position-strength evidence is unavailable.</p>'}</div></section>

      <section class="franchise-diagnosis-grid">
        <article class="franchise-focus"><span class="franchise-kicker">Vulnerability</span><h3>${fragility==null?'Resilience evidence unavailable':`${myTeamNum(fragility,1)} projected points at risk`}</h3><p>${fragility==null?'The current team view does not expose roster-resilience evidence.':`Largest projected lineup drop if one starter becomes unavailable. ${benchForecasted??'—'} bench players have forecast evidence${missingForecast!=null?`; ${missingForecast} roster forecasts are missing.`:'.'}`}</p><button type="button" data-franchise-route="what_if">Stress-test the roster →</button></article>
        <article class="franchise-focus"><span class="franchise-kicker">Core assets</span><h3>${core[0]?myTeamEsc(core[0].player.full_name):'Value evidence unavailable'}</h3><p>${core.length?`Your three highest current ${core[0]?.lens||'governed value'} percentiles are ${core.map(row=>row.player.full_name).join(', ')}.`:'No player Value evidence is attached.'}</p><button type="button" data-franchise-tab-open="assets">See asset base →</button></article>
        <article class="franchise-focus"><span class="franchise-kicker">Optionality</span><h3>${benchAsset?myTeamEsc(benchAsset.player.full_name):'No valued nonstarter exposed'}</h3><p>${benchAsset?`${myTeamEsc(benchAsset.player.position)} · ${myTeamEsc(benchAsset.lens)} ${Math.round(benchAsset.value*100)}th percentile. Highest-ranked nonstarter on that explicit lens.`:'No nonstarter with governed Market / Intrinsic evidence is available.'}</p><button type="button" data-franchise-tab-open="roster">See lineup & depth →</button></article>
      </section>

      <section class="franchise-section franchise-balance"><div><p class="eyebrow">Short term ↔ long term</p><h3>Roster age and draft-capital trajectory</h3><p>Descriptive evidence only: no presentation-layer dynasty score or age multiplier.</p></div><div class="franchise-age"><span>Projected starters</span><strong>${starterAge==null?'—':starterAge.toFixed(1)}</strong><small>average age</small></div><div class="franchise-age"><span>Full roster</span><strong>${rosterAge==null?'—':rosterAge.toFixed(1)}</strong><small>average age</small></div><div class="franchise-pick-strip">${myTeamPickTrajectory(view)}</div></section>
    </section>

    <section class="franchise-view" data-franchise-view="roster" hidden><div class="franchise-section-head"><div><p class="eyebrow">Optimized lineup</p><h3>Who is actually carrying the weekly roster?</h3><p>Forecast, Broad Market and 3-Year Intrinsic stay separate; no blended value score is created.</p></div></div>${myTeamPlayerTable(starters,'No projected starters available.')}<div class="franchise-section-head franchise-depth-head"><div><p class="eyebrow">Depth</p><h3>What sits behind the lineup?</h3></div></div>${myTeamPlayerTable(bench,'No nonstarters available.')}</section>

    <section class="franchise-view" data-franchise-view="assets" hidden><div class="franchise-assets-layout"><section><div class="franchise-section-head"><div><p class="eyebrow">Franchise core</p><h3>Highest-value roster assets</h3><p>Player assets use an explicit governed 3-Year Intrinsic percentile when ready, otherwise Broad Market. The two lenses are never blended.</p></div></div><div class="franchise-asset-list">${assets.slice(0,8).map(myTeamAssetChip).join('')||'<p class="franchise-empty">Player Value evidence is unavailable.</p>'}</div></section><section><div class="franchise-section-head"><div><p class="eyebrow">Draft capital</p><h3>Owned picks by season</h3></div></div><div class="franchise-pick-strip franchise-pick-strip-full">${myTeamPickTrajectory(view)}</div><div class="table-wrap franchise-pick-table"><table><thead><tr><th>Pick</th><th>Broad Market</th></tr></thead><tbody>${pickRows}</tbody></table></div></section></div></section>

    <details class="technical-evidence franchise-evidence"><summary>Evidence & model details</summary><div class="my-team-evidence"><p><strong>Team view:</strong> ${myTeamEsc(view.view_model_version||'—')}</p><p><strong>League comparison source:</strong> ${myTeamEsc(fsfflMyTeamState.leagueSource||'—')}</p><p><strong>Position strength:</strong> ${myTeamEsc(strengths[0]?.model_version||'—')}</p><p><strong>Utility:</strong> ${myTeamEsc(view.utility?.model_version||'—')}</p><p><strong>Simulation:</strong> ${myTeamEsc(outcome?.simulation_model_version||'—')}</p><p><strong>Value lenses:</strong> ${myTeamEsc(fsfflMyTeamState.valueLenses?.contract_version||'loading / unavailable')}</p><p><strong>State:</strong> ${myTeamEsc(view.context?.league_state_id||'—')}</p></div></details>
  </div>`;

  function activateTab(tab){panel.querySelectorAll('[data-franchise-tab]').forEach(button=>button.setAttribute('aria-selected',String(button.dataset.franchiseTab===tab)));panel.querySelectorAll('[data-franchise-view]').forEach(section=>section.hidden=section.dataset.franchiseView!==tab)}
  panel.querySelectorAll('[data-franchise-tab]').forEach(button=>button.addEventListener('click',()=>activateTab(button.dataset.franchiseTab)));
  panel.querySelectorAll('[data-franchise-tab-open]').forEach(button=>button.addEventListener('click',()=>activateTab(button.dataset.franchiseTabOpen)));
  panel.querySelectorAll('[data-franchise-route]').forEach(button=>button.addEventListener('click',()=>setRoute(button.dataset.franchiseRoute)));
}

async function loadMyTeamValueLenses(expectedStateId){
  const generation=++fsfflMyTeamState.valueLensGeneration;
  fsfflMyTeamState.valueLensLoading=true;
  renderMyTeamCommandCenter();
  try{
    void loadCareerIntrinsicForState(expectedStateId).then(()=>{if(state?.route==='my_team')renderFranchiseNorthStar()});
    let payload=null;
    for(let attempt=0;attempt<80;attempt+=1){
      payload=await api('/api/league/value-lenses');
      if(generation!==fsfflMyTeamState.valueLensGeneration||state?.context?.state_id!==expectedStateId)return;
      if(payload?.status!=='loading')break;
      await new Promise(resolve=>setTimeout(resolve,Number(payload?.retry_after_ms)||1500));
    }
    if(payload?.status==='loading')payload={status:'unavailable',players:[],message:'3-Year Intrinsic is still preparing; retry the Franchise view shortly.'};
    fsfflMyTeamState.valueLenses=payload;
  }catch(error){
    if(generation!==fsfflMyTeamState.valueLensGeneration)return;
    fsfflMyTeamState.valueLenses={status:'unavailable',players:[],message:error?.message||String(error)};
  }finally{
    if(generation===fsfflMyTeamState.valueLensGeneration){fsfflMyTeamState.valueLensLoading=false;renderMyTeamCommandCenter()}
  }
}

async function loadMyTeamCommandCenter(){
  const panel=myTeamPanel();
  if(!state?.context?.team_id){if(panel)panel.innerHTML='<p class="eyebrow">Franchise</p><h2>Select the franchise you manage.</h2><p class="lead">Choose a team from the product context to unlock the diagnosis.</p>';return}
  const expectedStateId=state.context?.state_id||null;
  resetCareerRequestForState(expectedStateId);
  if(panel)panel.innerHTML='<p class="eyebrow">Franchise</p><h2>Reading the franchise…</h2><p class="lead">Loading optimized lineup, league-relative position strength, resilience, Value and draft capital.</p>';
  try{const[view,league]=await Promise.all([api('/api/my-team'),api('/api/league/team-views').catch(()=>({team_views:[],source_level:'unavailable'}))]);fsfflMyTeamState.view=view;fsfflMyTeamState.valueLenses=null;fsfflMyTeamState.leagueViews=league.team_views||[];fsfflMyTeamState.leagueSource=league.source_level||'';renderMyTeamCommandCenter();void loadMyTeamValueLenses(state.context?.state_id||null)}catch(error){if(panel)panel.innerHTML=`<p class="eyebrow">Franchise</p><h2>Unable to load your franchise.</h2><p class="lead">${myTeamEsc(error.message)}</p>`}
}
window.renderFsfflMyTeam=loadMyTeamCommandCenter;

(function installMyTeamStyles(){if(document.querySelector('#fsffl-franchise-diagnosis-style'))return;const style=document.createElement('style');style.id='fsffl-franchise-diagnosis-style';style.textContent=`
.franchise-shell{max-width:1180px;margin:0 auto}.franchise-forecast-authority{display:flex;gap:10px;justify-content:space-between;align-items:center;border:1px solid var(--line);border-radius:11px;padding:9px 12px;margin:-2px 0 12px;background:#09111e}.franchise-forecast-authority strong{font-size:11px}.franchise-forecast-authority span{font-size:10px;color:var(--muted);text-align:right}.franchise-forecast-authority.fallback{border-color:#a56b2e;background:rgba(165,107,46,.08)}.franchise-forecast-authority.state-only{border-color:#31536a;background:rgba(49,83,106,.12)}.franchise-header{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;margin-bottom:15px}.franchise-header h2{font-size:clamp(1.8rem,4vw,2.7rem);letter-spacing:-.04em;margin:2px 0 7px}.franchise-header>div>p:last-child{color:#cbd5e1;max-width:760px;line-height:1.5;margin:0}.franchise-state{border:1px solid var(--line);border-radius:999px;padding:8px 11px;color:var(--muted);font-size:11px;text-transform:capitalize;white-space:nowrap}.franchise-tabs{display:flex;gap:5px;border:1px solid var(--line);background:#080e1a;border-radius:13px;padding:4px;margin-bottom:13px;width:max-content;max-width:100%}.franchise-tabs button{border:0;background:transparent;color:var(--muted);font:inherit;font-size:12px;font-weight:750;padding:8px 13px;border-radius:9px}.franchise-tabs button[aria-selected=true]{color:var(--text);background:#17233a;box-shadow:inset 0 0 0 1px #304562}.franchise-hero{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(250px,.65fr);gap:12px}.franchise-hero-main,.franchise-outlook,.franchise-section,.franchise-focus{border:1px solid var(--line);border-radius:17px;background:#0a1120}.franchise-hero-main{padding:22px;background:linear-gradient(135deg,rgba(16,43,62,.84),rgba(10,17,32,.97) 68%);border-color:#31536a}.franchise-kicker{font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);font-weight:850}.franchise-hero-main h3{font-size:clamp(1.5rem,3.5vw,2.35rem);letter-spacing:-.04em;line-height:1.08;margin:7px 0 10px}.franchise-hero-main p{color:#cbd5e1;line-height:1.5;max-width:720px}.franchise-hero-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}.franchise-outlook{padding:19px;display:grid;align-content:start;gap:8px}.franchise-outlook>span{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.08em}.franchise-outlook>strong{font-size:1.9rem}.franchise-outlook>small{color:var(--muted)}.franchise-outlook>div{display:flex;justify-content:space-between;gap:10px;border-top:1px solid var(--line);padding-top:10px;margin-top:2px}.franchise-outlook>div b{font-size:1.1rem}.franchise-outlook>div span{color:var(--muted);font-size:11px}.franchise-section{padding:17px;margin-top:12px}.franchise-section-head{display:flex;justify-content:space-between;gap:16px;align-items:flex-end;margin-bottom:12px}.franchise-section-head h3{margin:2px 0;font-size:1.1rem}.franchise-section-head p:not(.eyebrow){margin:5px 0 0;color:var(--muted);font-size:11px}.franchise-section-head>span{font-size:10px;color:var(--muted);white-space:nowrap}.franchise-position-map{display:grid;gap:5px}.franchise-position-row{display:grid;grid-template-columns:120px minmax(160px,1fr) 180px;gap:13px;align-items:center;padding:9px 0;border-top:1px solid rgba(51,65,85,.48)}.franchise-position-row:first-child{border-top:0}.franchise-position-label,.franchise-position-value{display:grid;gap:2px}.franchise-position-label strong{font-size:13px}.franchise-position-label span,.franchise-position-value span{font-size:10px;color:var(--muted)}.franchise-position-track{height:9px;border-radius:99px;background:#151f31;position:relative;overflow:hidden}.franchise-position-track>span{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#3b82f6,#22c55e)}.franchise-position-track>i{position:absolute;top:-2px;bottom:-2px;width:1px;background:#f8fafc;opacity:.75}.franchise-position-value{justify-items:end}.franchise-position-value strong{font-size:15px}.franchise-diagnosis-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin-top:12px}.franchise-focus{padding:15px}.franchise-focus h3{margin:6px 0 7px;font-size:1.08rem}.franchise-focus p{color:var(--muted);font-size:11px;line-height:1.45;min-height:48px}.franchise-focus button{border:0;background:transparent;color:var(--accent);font:inherit;font-size:11px;padding:4px 0}.franchise-balance{display:grid;grid-template-columns:minmax(220px,1.2fr) 120px 120px minmax(280px,1.4fr);gap:16px;align-items:center}.franchise-balance h3{margin:3px 0}.franchise-balance>div:first-child>p:last-child{color:var(--muted);font-size:10px}.franchise-age{display:grid;gap:2px}.franchise-age span,.franchise-age small{color:var(--muted);font-size:10px}.franchise-age strong{font-size:1.45rem}.franchise-pick-strip{display:flex;gap:7px;overflow:auto;padding-bottom:2px}.franchise-pick-year{min-width:92px;border-left:2px solid #31536a;padding:4px 8px;display:grid;gap:2px}.franchise-pick-year strong{font-size:13px}.franchise-pick-year span,.franchise-pick-year small{font-size:9px;color:var(--muted)}.franchise-depth-head{margin-top:22px}.franchise-table-wrap table td:nth-child(2){min-width:170px}.franchise-table-wrap td small{display:block;color:var(--muted);font-size:9px;margin-top:2px}.franchise-assets-layout{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(300px,.85fr);gap:14px}.franchise-assets-layout>section{border:1px solid var(--line);border-radius:17px;background:#0a1120;padding:17px}.franchise-asset-list{display:grid;gap:6px}.franchise-asset{border:1px solid var(--line);border-radius:12px;background:#0d1627;color:var(--text);padding:10px;display:grid;grid-template-columns:26px minmax(0,1fr) auto;gap:9px;align-items:center;text-align:left;font:inherit}.franchise-asset-rank{width:24px;height:24px;border-radius:50%;display:grid;place-items:center;background:#17233a;color:var(--muted);font-size:10px}.franchise-asset>span:nth-child(2){display:grid;gap:2px}.franchise-asset small{color:var(--muted);font-size:10px}.franchise-asset>b{font-size:12px;color:#dbeafe}.franchise-pick-strip-full{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));overflow:visible}.franchise-pick-table{margin-top:14px}.franchise-evidence{margin-top:16px}.franchise-empty{color:var(--muted);font-size:11px}.my-team-evidence{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.my-team-evidence p{margin:0;font-size:10px;color:var(--muted)}
@media(max-width:820px){.franchise-hero{grid-template-columns:1fr}.franchise-diagnosis-grid{grid-template-columns:1fr}.franchise-balance{grid-template-columns:repeat(2,minmax(0,1fr))}.franchise-balance>div:first-child,.franchise-pick-strip{grid-column:1/-1}.franchise-assets-layout{grid-template-columns:1fr}.franchise-position-row{grid-template-columns:80px minmax(110px,1fr) 96px}.franchise-position-value span{display:none}}
@media(max-width:560px){.franchise-header{align-items:flex-start}.franchise-header .franchise-state{margin-top:4px}.franchise-tabs{width:100%}.franchise-tabs button{flex:1;padding:8px 6px}.franchise-hero-main,.franchise-outlook,.franchise-section{padding:14px}.franchise-hero-actions{display:grid}.franchise-position-row{grid-template-columns:58px minmax(80px,1fr) 58px;gap:8px}.franchise-position-label span{display:none}.franchise-position-value strong{font-size:13px}.franchise-balance{grid-template-columns:1fr 1fr}.franchise-pick-strip-full{grid-template-columns:1fr}.franchise-table-wrap{margin-left:-14px;margin-right:-14px;border-radius:0}.my-team-evidence{grid-template-columns:1fr}}
`;document.head.appendChild(style)})();


/* Franchise North Star 2026-09-24.
 * Presentation-only recomposition of existing governed Franchise evidence.
 * Uses /api/my-team, /api/league/team-views and the existing
 * /api/league/value-lenses read path. Current slot evidence comes from the
 * published current_position_depth contract on league team views; Simulation
 * outcomes come from the canonical Franchise/team-view utility contract.
 * It does not launch Forecast, Simulation, Value reconstruction, Decision,
 * Search, or Optimization work.
 */
Object.assign(fsfflMyTeamState,{
  franchiseTab:'overview',
  franchisePositionLens:'rank',
  franchiseExpandedPosition:null,
  franchiseRosterFilter:'starters',
  franchiseAssetLens:'market',
  franchisePickLens:'count',
  franchiseExpandedPickSeason:null,
  franchisePublicationGenerationId:null,
});
const FSFFL_FRANCHISE_GAME_BASIS=17;
const FSFFL_FRANCHISE_POSITIONS=['QB','RB','WR','TE'];

function franchiseNSStateId(){
  return fsfflMyTeamState.view?.context?.league_state_id||null;
}
function franchiseNSResponseStateId(view,league){
  const viewStateId=view?.context?.league_state_id||null,leagueStateId=league?.league_state_id||null;
  const viewContinuity=view?.presentation_continuity||{},leagueContinuity=league?.presentation_continuity||{};
  return{
    viewStateId,
    leagueStateId,
    viewTargetStateId:viewContinuity.target_league_state_id||viewStateId,
    leagueTargetStateId:leagueContinuity.target_league_state_id||leagueStateId,
    viewServedStateId:viewContinuity.served_league_state_id||viewStateId,
    leagueServedStateId:leagueContinuity.served_league_state_id||leagueStateId,
    viewGenerationId:view?.publication_generation_id??null,
    leagueGenerationId:league?.publication_generation_id??null,
  };
}
function franchiseNSManagedViewTargetsState(view,expectedStateId){
  const identity=franchiseNSResponseStateId(view,null);
  return identity.viewTargetStateId===expectedStateId
    && Boolean(identity.viewServedStateId)
    && Boolean(identity.viewGenerationId);
}
function franchiseNSResponsesAligned(view,league,expectedStateId){
  const identity=franchiseNSResponseStateId(view,league);
  return identity.viewTargetStateId===expectedStateId
    && identity.leagueTargetStateId===expectedStateId
    && Boolean(identity.viewServedStateId)
    && identity.viewServedStateId===identity.leagueServedStateId
    && Boolean(identity.viewGenerationId)
    && identity.viewGenerationId===identity.leagueGenerationId;
}
async function franchiseNSLoadAlignedPair(expectedStateId){
  for(let attempt=0;attempt<4;attempt+=1){
    const settled=await Promise.allSettled([
      api('/api/my-team'),
      api('/api/league/team-views'),
    ]);
    if(state?.context?.state_id!==expectedStateId)return null;
    if(settled[0].status!=='fulfilled')throw settled[0].reason;
    const view=settled[0].value;
    if(settled[1].status!=='fulfilled'){
      if(franchiseNSManagedViewTargetsState(view,expectedStateId))return[view,null];
      if(attempt<3){await new Promise(resolve=>setTimeout(resolve,75));continue}
      throw settled[1].reason;
    }
    const league=settled[1].value;
    if(franchiseNSResponsesAligned(view,league,expectedStateId))return[view,league];
    if(attempt<3)await new Promise(resolve=>setTimeout(resolve,75));
  }
  throw new Error('Franchise publication changed while loading; keeping last-good view.');
}
function franchiseNSOutcome(){
  return fsfflMyTeamState.view?.utility?.competitive_outcome||null;
}
function franchiseNSSimulationPresentation(){
  const view=fsfflMyTeamState.view,outcome=franchiseNSOutcome();
  if(!outcome||typeof outcome.expected_wins!=='number'||!Number.isFinite(outcome.expected_wins))return {ready:false,status:'unavailable',label:'Simulation unavailable'};
  const served=view?.presentation_continuity?.served_league_state_id||view?.context?.league_state_id;
  const expectedGeneration=state?.context?.target_publication_generation_id||state?.context?.publication_generation_id||null;
  const current=served===state?.context?.state_id&&!view?.intelligence_freshness?.stale
    &&Boolean(expectedGeneration)&&view?.publication_generation_id===expectedGeneration
    &&state?.context?.capability_readiness?.simulation?.status==='full';
  return {ready:true,status:current?'current':'retained',label:current?'current Simulation':'retained Simulation'};
}
function franchiseNSCurrentContract(){
  const current=fsfflMyTeamState.currentPositionDepth;
  const viewGeneration=fsfflMyTeamState.view?.publication_generation_id??null;
  return current
    && Boolean(viewGeneration) && Boolean(current.league_id) && current.league_id===fsfflMyTeamState.view?.context?.league_id
    && current.league_state_id===franchiseNSStateId()
    && viewGeneration===fsfflMyTeamState.franchisePublicationGenerationId
    ?current:null;
}
function franchiseNSPositionRows(){
  const current=franchiseNSCurrentContract(),teamId=state?.context?.team_id;
  if(!current||!teamId)return[];
  const strengths=current.strengths||[];
  return (current.slot_order||[])
    .map(slot=>strengths.find(row=>row.team_id===teamId&&row.slot===slot)||null)
    .filter(Boolean)
    .map(row=>({...row,position:row.slot}));
}
function franchiseNSPositionBand(row){
  if(!row)return'unknown';
  const count=Number(row.team_count||fsfflMyTeamState.leagueViews.length||12);
  const rank=Number(row.league_rank);
  if(!Number.isFinite(rank)||!Number.isFinite(count)||count<=1)return'unknown';
  const share=(rank-1)/(count-1);
  if(share<=.2)return'strong';
  if(share<=.7)return'middle';
  return'weak';
}
function franchiseNSPositionPlayers(position){
  const rows=myTeamRosterRows(fsfflMyTeamState.view?.players||[]).filter(player=>player.position===position);
  return rows;
}
function franchiseNSFragility(){
  const view=fsfflMyTeamState.view,resilience=view?.utility?.roster_resilience;
  if(!resilience||typeof resilience.largest_single_player_lineup_drop!=='number')return null;
  const ids=resilience.largest_single_player_lineup_drop_player_ids||[];
  const player=ids.length?(view.players||[]).find(row=>row.player_id===ids[0]):null;
  return{
    drop:resilience.largest_single_player_lineup_drop,
    playerId:player?.player_id||ids[0]||null,
    playerName:player?.full_name||null,
    position:player?.position||null,
    benchForecasted:resilience.bench_forecasted_count,
    missingForecast:resilience.missing_forecast_count,
  };
}
function franchiseNSSeasonProjectionRow(player,view=fsfflMyTeamState.view){
  const current=franchiseNSCurrentContract();
  if(!current||!view?.team_id||!player?.player_id||view!==fsfflMyTeamState.view)return null;
  const row=(current.players||[]).find(item=>item.team_id===view.team_id&&item.player_id===player.player_id);
  if(!row||!Number.isFinite(row.season_outlook_points))return null;
  return row;
}
function franchiseNSSeasonProjection(player){
  return franchiseNSSeasonProjectionRow(player)?.season_outlook_points??null;
}
function franchiseNSSeasonProjectionNote(row){
  return row?.participation_assumption||/no-nfl-team/.test(row?.ros_basis||'')?'ROS assumed 0':/prior/i.test(row?.ros_basis||'')?'Prior-based remaining estimate':row?.low_confidence?'Limited ROS coverage':'';
}
function franchiseNSSeasonProjectionCaption(){
  const c=franchiseNSCurrentContract();
  if(!c)return 'Current season outlook unavailable.';
  if(c.evidence_basis==='preseason_remaining_prior')return 'Actuals + prior-based estimate of remaining production.';
  const week=c.completed_through_week;
  if(week===18)return 'Final season actuals.';
  return Number.isInteger(week)&&week>0?'Actuals through Week '+week+' + rest-of-season forecast.':'Actuals + rest-of-season forecast.';
}
function franchiseNSPpg(player){
  const season=franchiseNSSeasonProjection(player);
  return season==null?null:season/FSFFL_FRANCHISE_GAME_BASIS;
}
function franchiseNSMarketPercentile(player){return myTeamMarketNumber(player)}
function franchiseNSIntrinsicPercentile(player){return myTeamIntrinsicNumber(player?.player_id)}
function franchiseNSLensPercentile(player,lens){
  return lens==='intrinsic'?franchiseNSIntrinsicPercentile(player):franchiseNSMarketPercentile(player);
}
function franchiseNSMarketDisplay(player){
  const index=myTeamMarketIndex(player),pct=franchiseNSMarketPercentile(player);
  if(index!=null)return '<strong>'+Math.round(index).toLocaleString()+'</strong><small>'+(pct==null?'Broad Market':Math.round(pct*100)+'th pct')+'</small>';
  return '<strong>Unavailable</strong><small>'+(pct==null?'Broad Market index':Math.round(pct*100)+'th pct · index unavailable')+'</small>';
}
function franchiseNSIntrinsicReason(){
  return fsfflMyTeamState.valueLenses?.fsffl_intrinsic?.reason||
    fsfflMyTeamState.valueLenses?.message||
    'Governed 3-Year Intrinsic is unavailable for the current league state.';
}
function franchiseNSIntrinsicDisplay(player){
  const index=myTeamIntrinsicIndex(player?.player_id),pct=franchiseNSIntrinsicPercentile(player);
  if(index!=null)return '<strong>'+Math.round(index).toLocaleString()+(myTeamLensMap().get(player?.player_id)?.intrinsic_index_overflow?'+':'')+'</strong><small>'+(pct==null?'0–10,000 index':Math.round(pct*100)+'th pct')+'</small>';
  if(fsfflMyTeamState.valueLensLoading)return '<strong>…</strong><small>Intrinsic preparing</small>';
  return '<strong>Unavailable</strong><small title="'+myTeamEsc(franchiseNSIntrinsicReason())+'">'+(pct==null?'3-Year index unavailable':Math.round(pct*100)+'th pct · index unavailable')+'</small>';
}
function franchiseNSCareerDisplay(player){
  const estimate=myTeamCareerEstimate(player?.player_id),index=estimate?.career_intrinsic_index,raw=estimate?.raw_career_forward_reference;
  const ready=typeof index==='number'&&Number.isFinite(index);
  const reason=fsfflMyTeamState.careerIntrinsic?.player_coverage_failures?.[player?.player_id]||fsfflMyTeamState.careerIntrinsic?.reason||'Career evidence is unavailable for this player and State.';
  const label=ready?Math.round(index).toLocaleString()+(estimate?.career_index_overflow?'+':''):fsfflMyTeamState.careerIntrinsic?.status==='building'?'Preparing…':fsfflMyTeamState.careerIntrinsic?.status==='loading'?'Loading…':'Unavailable';
  return '<strong'+(ready?(estimate?.career_input_assumption?' title="'+myTeamEsc(estimate.career_input_assumption)+'"':''):' title="'+myTeamEsc(reason)+'"')+'>'+label+'</strong><small>'+(typeof raw==='number'&&Number.isFinite(raw)?'Raw Career '+myTeamNum(raw,1):'0–10,000 index')+'</small>'+(estimate?.career_input_assumption?'<small class="career-input-assumption">Low confidence · YTD-only Year 1</small>':'');
}
function franchiseNSProjectedStarter(player){
  return player?.projected_starter===true;
}
function franchiseNSPlayerRole(player){
  if(franchiseNSProjectedStarter(player))return player.projected_lineup_slot||'Starter';
  if(player?.roster_slot==='TAXI')return'Taxi';
  if(player?.roster_slot==='IR')return'IR';
  return'Bench';
}
function franchiseNSPlayerRow(player){
  const ppg=franchiseNSPpg(player),season=franchiseNSSeasonProjection(player),note=franchiseNSSeasonProjectionNote(franchiseNSSeasonProjectionRow(player));
  return '<button type="button" class="franchise-ns-player-row" data-player-intelligence-id="'+myTeamEsc(player.player_id)+'">'+
    '<span class="franchise-ns-player-id"><i>'+myTeamEsc(player.position||'—')+'</i><span><strong>'+myTeamEsc(player.full_name)+'</strong><small>'+myTeamEsc(franchiseNSPlayerRole(player))+' · Age '+myTeamAge(player.age_years)+(note?' · '+myTeamEsc(note):'')+'</small></span></span>'+
    '<span class="franchise-ns-player-stat"><small>PPG</small><strong>'+(ppg==null?'—':ppg.toFixed(1))+'</strong></span>'+
    '<span class="franchise-ns-player-stat"><small>Proj · 17g</small><strong>'+(season==null?'—':season.toFixed(1))+'</strong></span>'+
    '<span class="franchise-ns-player-values" aria-label="Player value indexes, each 0–10,000">'+
    '<span class="franchise-ns-player-value market" title="Broad Market · 0–10,000 index"><small>Broad Market</small>'+franchiseNSMarketDisplay(player)+'</span>'+
    '<span class="franchise-ns-player-value intrinsic" title="3-Year Intrinsic · 0–10,000 index"><small>3-Year Intrinsic</small>'+franchiseNSIntrinsicDisplay(player)+'</span>'+
    '<span class="franchise-ns-player-value career" title="Career Intrinsic · 0–10,000 index"><small>Career Intrinsic</small>'+franchiseNSCareerDisplay(player)+'</span></span>'+
    '<b class="franchise-ns-chevron" aria-hidden="true">›</b>'+
  '</button>';
}
function franchiseNSRankedAssets(lens,onlyNonstarters){
  const roster=fsfflMyTeamState.view?.players||[];
  return roster
    .filter(player=>!onlyNonstarters||!franchiseNSProjectedStarter(player))
    .map(player=>({player,value:franchiseNSLensPercentile(player,lens)}))
    .filter(row=>typeof row.value==='number'&&Number.isFinite(row.value))
    .sort((a,b)=>b.value-a.value||a.player.full_name.localeCompare(b.player.full_name));
}
function franchiseNSAssetValue(player,lens){
  return lens==='intrinsic'?franchiseNSIntrinsicDisplay(player):franchiseNSMarketDisplay(player);
}
function franchiseNSAssetCard(row,index,lens){
  return '<button type="button" class="franchise-ns-asset-card" data-player-intelligence-id="'+myTeamEsc(row.player.player_id)+'">'+
    '<span class="franchise-ns-asset-rank">'+(index+1)+'</span>'+
    '<span class="franchise-ns-asset-main"><i>'+myTeamEsc(row.player.position||'—')+'</i><strong>'+myTeamEsc(row.player.full_name)+'</strong><small>Age '+myTeamAge(row.player.age_years)+'</small></span>'+
    '<span class="franchise-ns-asset-value">'+franchiseNSAssetValue(row.player,lens)+'</span>'+
    '<b aria-hidden="true">›</b>'+
  '</button>';
}
function franchiseNSPickMarketEstimate(row){
  const estimate=row?.value_profile?.market_price;
  return estimate&&typeof estimate?.distribution?.mean==='number'&&Number.isFinite(estimate.distribution.mean)?estimate:null;
}
function franchiseNSPickPercentile(row){
  const estimate=franchiseNSPickMarketEstimate(row);
  return estimate?.scale?.scale_id==='dynasty-market-percentile'?estimate.distribution.mean:null;
}
function franchiseNSPickCardinal(row){
  const estimate=franchiseNSPickMarketEstimate(row);
  return estimate?.scale?.scale_id==='fsffl-market-cardinal'?estimate.distribution.mean:null;
}
function franchiseNSPickValueLabel(row){
  const cardinal=franchiseNSPickCardinal(row);
  if(cardinal!=null)return Math.round(cardinal).toLocaleString()+' Market';
  const pct=franchiseNSPickPercentile(row);
  return pct==null?'Value unavailable':Math.round(pct*100)+'th pct';
}
function franchiseNSPickSeasons(){
  return myTeamPickSeasons(fsfflMyTeamState.view).map(([year,rows])=>[year,rows.sort((a,b)=>
    a.pick.round-b.pick.round||(a.settled_slot??Infinity)-(b.settled_slot??Infinity))]);
}
function franchiseNSPickSeasonMarkup(compact){
  const seasons=franchiseNSPickSeasons();
  if(!seasons.length)return '<p class="franchise-ns-empty">No owned draft picks are exposed in the current State.</p>';
  const mode=fsfflMyTeamState.franchisePickLens;
  const expanded=fsfflMyTeamState.franchiseExpandedPickSeason;
  return seasons.map(([season,rows])=>{
    const valueText=rows.map(row=>{
      const round=row.pick?.round!=null?myTeamOrdinalRound(row.pick.round):'Pick';
      return round+' '+franchiseNSPickValueLabel(row);
    }).join(' · ');
    const summary=mode==='value'?(valueText||'No pick Value evidence'):rows.length+' pick'+(rows.length===1?'':'s');
    const detail=rows.map(row=>'<span><strong>'+myTeamEsc(myTeamPickLabel(row))+'</strong><small>Broad Market · '+myTeamEsc(franchiseNSPickValueLabel(row))+'</small></span>').join('');
    return '<article class="franchise-ns-pick-year'+(String(expanded)===String(season)?' expanded':'')+'">'+
      '<button type="button" data-franchise-pick-season="'+myTeamEsc(season)+'"><span><strong>'+myTeamEsc(season)+'</strong><small>'+myTeamEsc(summary)+'</small></span><b aria-hidden="true">'+(String(expanded)===String(season)?'−':'+')+'</b></button>'+
      (String(expanded)===String(season)?'<div class="franchise-ns-pick-detail">'+detail+'</div>':'')+
    '</article>';
  }).join('');
}
function franchiseNSPickValueAvailable(){
  return (fsfflMyTeamState.view?.draft_picks||[]).some(
    row=>franchiseNSPickPercentile(row)!=null||franchiseNSPickCardinal(row)!=null
  );
}
function franchiseNSExpectedWinsRank(){
  return myTeamLeagueOutcomeRank('expected_wins');
}
function franchiseNSStrongWeak(){
  const rows=franchiseNSPositionRows().filter(Boolean).filter(row=>typeof row.strength_index==='number');
  if(!rows.length)return{strongest:null,weakest:null};
  const sorted=[...rows].sort((a,b)=>b.strength_index-a.strength_index);
  return{strongest:sorted[0]||null,weakest:sorted[sorted.length-1]||null};
}
function franchiseNSFoundationPlayers(position){
  if(!position)return[];
  return franchiseNSPositionPlayers(position).slice(0,3);
}
function franchiseNSPositionRing(row){
  if(!row)return '<div class="franchise-ns-position-ring unavailable"><span>—</span><small>No evidence</small></div>';
  const mode=fsfflMyTeamState.franchisePositionLens;
  const count=row.team_count||fsfflMyTeamState.leagueViews.length||12;
  const ready=row.status==='ready'&&typeof row.league_rank==='number'&&typeof row.strength_index==='number';
  const value=!ready?'—':mode==='index'?Math.round(row.strength_index):'#'+row.league_rank;
  const sub=!ready?'Unavailable':mode==='index'?'Index · 100 avg':'of '+count;
  if(window.fsfflStudioEnabled && mode==='rank' && Number.isInteger(row.team_count) && row.team_count>0 &&
      ready && Number.isInteger(row.league_rank) && row.league_rank>=1 && row.league_rank<=row.team_count){
    const height=100*(row.team_count+1-row.league_rank)/row.team_count;
    const position=myTeamEsc(row.position);
    return '<button type="button" class="franchise-rank-column" data-franchise-current-slot="'+position+'" aria-label="'+position+' rank '+row.league_rank+' of '+row.team_count+'. Open position depth">'+
      '<strong>#'+row.league_rank+'</strong><span aria-hidden="true"><i style="height:'+height+'%"></i></span><b>'+myTeamEsc(row.position==='SUPERFLEX'?'SF':row.position)+'</b><small>of '+row.team_count+'</small></button>';
  }
  return '<button type="button" class="franchise-ns-position-ring '+(ready?franchiseNSPositionBand(row):'unknown')+'" data-franchise-current-slot="'+myTeamEsc(row.position)+'" aria-label="Open Current Position and Depth for '+myTeamEsc(row.position)+'">'+
    '<span>'+myTeamEsc(row.position==='SUPERFLEX'?'SF':row.position)+'</span><i><strong>'+myTeamEsc(value)+'</strong></i><small>'+myTeamEsc(sub)+'</small>'+
  '</button>';
}
function franchiseNSPositionDetail(){
  const position=fsfflMyTeamState.franchiseExpandedPosition;
  if(!position)return'';
  const row=franchiseNSPositionRows().find(item=>item?.position===position),players=franchiseNSPositionPlayers(position),fragility=franchiseNSFragility();
  if(!row)return'';
  return '<div class="franchise-ns-position-detail">'+
    '<div class="franchise-ns-position-detail-head"><span><strong>'+myTeamEsc(position)+' room</strong><small>#'+myTeamEsc(row.league_rank||'—')+' of '+myTeamEsc(row.team_count||fsfflMyTeamState.leagueViews.length||'—')+' · Strength Index '+myTeamNum(row.strength_index,0)+'</small></span><button type="button" data-franchise-position-close aria-label="Close '+myTeamEsc(position)+' detail">×</button></div>'+
    '<div class="franchise-ns-position-players">'+players.map(player=>{
      const exposed=fragility?.playerId===player.player_id;
      return '<button type="button" data-player-intelligence-id="'+myTeamEsc(player.player_id)+'"><span><strong>'+myTeamEsc(player.full_name)+'</strong><small>'+myTeamEsc(franchiseNSPlayerRole(player))+' · Age '+myTeamAge(player.age_years)+'</small></span>'+(exposed?'<em>Largest exposure</em>':'')+'<b>›</b></button>';
    }).join('')+'</div>'+
    (fragility&&fragility.position===position?'<p>Largest one-player lineup drop: <strong>'+myTeamNum(fragility.drop,1)+' projected points</strong>'+(fragility.playerName?' · '+myTeamEsc(fragility.playerName):'')+'.</p>':'')+
  '</div>';
}
function mobileFranchiseOverview(){
  const m=window.fsfflMobile,view=fsfflMyTeamState.view;
  const rows=franchiseNSPositionRows().filter(r=>r.status==='ready'&&Number.isInteger(r.league_rank));
  const signal=rows.filter(r=>Number.isFinite(r.strength_index)&&Number.isInteger(r.team_count)&&r.league_rank>0&&r.league_rank<=r.team_count).sort((a,b)=>a.strength_index-b.strength_index)[0];
  const fragility=franchiseNSFragility();
  const starter=(view.players||[]).find(p=>p.player_id===fragility?.playerId&&franchiseNSProjectedStarter(p));
  const headline=starter?'How much does the lineup depend on '+starter.full_name+'?':signal?'Where can the '+signal.position+' room improve?':'How deep is your starting lineup?';
  const evidence=[starter?'The largest single-player exposure is '+myTeamNum(fragility.drop,1)+' projected lineup points.':'',
    signal?'The '+signal.position+' slot ranks '+signal.league_rank+' of '+signal.team_count+' by current strength.':''].filter(Boolean).join(' ');
  const reserve=signal?(view.players||[]).filter(p=>p.position===signal.position&&p.projected_starter===false&&
    !['IR','TAXI'].includes(p.roster_slot)&&Number.isFinite(franchiseNSSeasonProjection(p))).sort((a,b)=>franchiseNSSeasonProjection(b)-franchiseNSSeasonProjection(a))[0]:null;
  const reserveRead=reserve?'<button type="button" class="ed-reserve" data-player-intelligence-id="'+m.esc(reserve.player_id)+'" data-pi-owner-team-id="'+m.esc(view.team_id)+'"><span>In-house '+m.esc(signal.position)+' depth</span><strong>'+m.esc(reserve.full_name)+'</strong><small>'+m.fmt(franchiseNSSeasonProjection(reserve),1)+' projected season pts · leading available reserve</small></button>':'';
  const lead='<section class="ed-decision"><small>Franchise decision desk</small><h2>'+m.esc(headline)+'</h2>'+
    (evidence?'<p>'+m.esc(evidence)+'</p>':'')+'<div class="ed-decision-links">'+
    (signal?((view.players||[]).some(p=>p.position===signal.position)?m.link('ed-depth-room',signal.position,'Inspect the '+signal.position+' depth','Compare starters and reserves'):m.link('franchise-current-slot',signal.position,'Inspect the '+signal.position+' slot','Open the league comparison')):m.link('franchise-tab','roster','Inspect roster depth'))+
    (signal&&['QB','RB','WR','TE'].includes(signal.position)?m.link('ed-find-depth',signal.position,'Scout available '+signal.position+'s','Inspect free agents and evaluate an add/drop'):'')+'</div>'+reserveRead+
    '<details class="ed-goal-search"><summary>Explore trade opportunities for this franchise</summary><div>'+
    [['current_competitiveness','Current season'],['three_year_contribution','3-Year contribution'],['career_contribution','Career contribution']].map(([goal,label])=>
      '<button type="button" data-hq-objective="'+goal+'">'+label+'</button>').join('')+
    (reserve?'<button type="button" data-hq-reserve="'+m.esc(reserve.player_id)+'">Explore returns for '+m.esc(reserve.full_name)+'</button>':'')+'</div></details></section>';
  const slots=window.fsfflEdition.positionRooms(rows);
  const years=franchiseNSPickSeasons();
  const confirmed=years.find(([,rights])=>rights.some(r=>r.settled_slot));
  const draftLead=confirmed?reference('Your '+confirmed[0]+' draft',m.link('mf-pick-year',confirmed[0],
    confirmed[1].filter(r=>r.settled_slot).map(r=>r.pick.round+'.'+String(r.settled_slot).padStart(2,'0')).join(' · '),
    'Known selections · inspect all '+confirmed[1].length+' picks and their origins')):'';
  const capital=years.map(([year,rights])=>'<button type="button" class="rights-team" data-mf-pick-year="'+myTeamEsc(year)+'" aria-label="'+myTeamEsc(year)+' draft, '+rights.length+' owned picks"><b>'+myTeamEsc(year)+'</b><span>'+rights.map(r=>'<i class="round-'+myTeamEsc(r.pick?.round)+'">'+myTeamEsc(r.pick?.round??'—')+'</i>').join('')+'</span><strong>'+rights.length+'</strong></button>').join('');
  const starters=(view.players||[]).filter(franchiseNSProjectedStarter);
  const rosterAge=view.known_age_count===(view.players||[]).length?view.roster_average_age:null;
  const starterAge=view.known_starter_age_count===starters.length?view.starter_average_age:null;
  const production=window.fsfflLineupBrief(view);
  const contribution='<section class="nx-hq-contribution"><header><small>Franchise Anatomy</small><h2>Projected starter production</h2></header>'+
    (production||'<p>A complete starting forecast is needed to show each position’s share.</p>')+
    '<button type="button" class="nx-rail-link" data-franchise-tab="anatomy">Explore Franchise Anatomy <span aria-hidden="true">›</span></button></section>';
  const reference=(title,content,caption)=>'<section class="nx-hq-reference"><header><h2>'+m.esc(title)+'</h2>'+(caption?'<small>'+m.esc(caption)+'</small>':'')+'</header>'+content+'</section>';
  const age=reference('Age of Your Points',m.stats([['Roster',m.fmt(rosterAge,1)],['Starters',m.fmt(starterAge,1)],['Points-weighted',m.fmt(view.projected_points_age,1)]]),'Years · projected lineup');
  const tools=reference('From the front office','<div class="nx-hq-tool-row">'+(starter?m.link('ed-exposure',starter.player_id,'Stress-test the lineup','Open the player-unavailable scenario'):m.link('franchise-tab','roster','Test a starter’s availability','Choose a player for What If'))+m.link('franchise-route','trade_center','Build a trade package')+'</div>');
  const picks=years.reduce((n,[,rights])=>n+rights.length,0);
  const draft=years.length?'<details class="nx-hq-reference nx-hq-draft"><summary><span><strong>Draft flexibility</strong><small>Owned rights by round</small></span><b>'+picks+' picks</b></summary>'+capital+'</details>':
    reference('Draft flexibility',m.link('franchise-tab','assets','Inspect draft inventory'),'Owned rights by round');
  return '<div class="nx-franchise-overview" data-franchise-view="overview"><fsffl-franchise-profile data-layout="hq" hidden></fsffl-franchise-profile>'+
    '<div class="nx-hq-layout">'+draftLead+contribution+lead+
    reference('Strength by Position',slots,'Current lineup · rank 1 is best')+age+
    draft+
    tools+'</div>'+
    (state.context?.franchise_name_source?'<small class="ed-source">Franchise names · '+m.esc(state.context.franchise_name_source)+'</small>':'')+'</div>';
}
function franchiseNSOverview(){
  const view=fsfflMyTeamState.view,outcome=franchiseNSOutcome(),expectedWinsRank=franchiseNSExpectedWinsRank();
  const {strongest,weakest}=franchiseNSStrongWeak(),fragility=franchiseNSFragility();
  const positionRows=franchiseNSPositionRows();
  const simulation=franchiseNSSimulationPresentation(),simulationReady=simulation.ready;
  const weakestReady=weakest&&weakest.status==='ready'&&typeof weakest.league_rank==='number';
  const strongestReady=strongest&&strongest.status==='ready'&&typeof strongest.league_rank==='number';
  const mattersTitle=weakestReady?weakest.position+(window.fsfflStudioEnabled?' has your lowest strength index':' is the clearest Current pressure point'):'Current position pressure is unavailable';
  const mattersMeta=weakestReady?'#'+weakest.league_rank+' of '+weakest.team_count+' · Strength Index '+myTeamNum(weakest.strength_index,0):'Current Position & Depth has not attached complete slot evidence.';
  const mattersContext=strongestReady?'Strongest Current slot: '+strongest.position+' #'+strongest.league_rank+' of '+strongest.team_count+'.':(window.fsfflStudioEnabled?'':'No substitute position ranking is invented.');
  const outlookMetric=(label,value,kind)=>{
    const shown=kind==='percent'?myTeamPct(value,0):myTeamNum(value,1);
    const ring=kind==='percent'&&typeof value==='number'&&Number.isFinite(value)?Math.max(0,Math.min(100,value*100)).toFixed(1)+'%':'100%';
    return '<div class="franchise-home-outlook-metric '+kind+'" style="--franchise-home-ring:'+ring+'"><span><b>'+myTeamEsc(shown)+'</b></span><small>'+myTeamEsc(label)+'</small></div>';
  };
  return '<section class="franchise-ns-view franchise-home-overview" data-franchise-view="overview">'+
    (window.fsfflStudioEnabled?window.fsfflLineupBrief(view):'')+
    '<section class="franchise-home-outlook-card">'+
      '<div class="franchise-home-card-head"><span class="franchise-home-kicker">Season Outlook · '+myTeamEsc(simulation.label)+'</span><small>'+(simulationReady?(expectedWinsRank?'Expected wins #'+expectedWinsRank.rank+' of '+expectedWinsRank.count:'Governed Simulation'):'Unavailable')+'</small></div>'+
      '<div class="franchise-home-outlook-grid">'+
        outlookMetric('Expected wins',outcome?.expected_wins,'number')+
        outlookMetric('Playoffs',outcome?.playoff_unavailability_reason?null:outcome?.playoff_probability,'percent')+
        outlookMetric('Championship',outcome?.championship_unavailability_reason?null:outcome?.championship_probability,'percent')+
      '</div>'+
    '</section>'+
    '<button type="button" class="franchise-home-matters" data-franchise-current-slot="'+myTeamEsc(weakestReady?weakest.position:'')+'" '+(weakestReady?'':'disabled')+'>'+
      '<span class="franchise-home-kicker">What Matters Right Now</span>'+
      '<span class="franchise-home-matters-main"><i>'+myTeamEsc(weakestReady?(weakest.position==='SUPERFLEX'?'SF':weakest.position):'—')+'</i><span><strong>'+myTeamEsc(mattersTitle)+'</strong><small>'+myTeamEsc(mattersMeta)+'</small><em>'+myTeamEsc(mattersContext)+'</em></span><b aria-hidden="true">›</b></span>'+
      '<span class="franchise-home-cta">'+(weakestReady?'Open Current Position & Depth →':'Current evidence unavailable')+'</span>'+
    '</button>'+
    '<section class="franchise-ns-section franchise-ns-position-section">'+
      '<div class="franchise-ns-section-head"><div><p class="eyebrow">Current Position & Depth</p><h3>'+(window.fsfflStudioEnabled?'Where your lineup ranks':'Where the optimized lineup is strongest')+'</h3><p>'+(window.fsfflStudioEnabled?'Starting slots across the league. Flex and superflex are ranked separately.':'Canonical Current slot ranks only. FLEX/SF stay separate from fixed positions.')+'</p></div><div class="franchise-ns-segment" role="group" aria-label="Current position strength lens"><button type="button" data-franchise-position-lens="rank" aria-pressed="'+(fsfflMyTeamState.franchisePositionLens==='rank')+'">Rank</button><button type="button" data-franchise-position-lens="index" aria-pressed="'+(fsfflMyTeamState.franchisePositionLens==='index')+'">Index</button></div></div>'+
      '<div class="franchise-ns-position-grid franchise-current-slot-grid">'+(positionRows.length?positionRows.map(franchiseNSPositionRing).join(''):'<p class="franchise-ns-empty">Current Position & Depth evidence is unavailable.</p>')+'</div>'+
    '</section>'+
    '<section class="franchise-home-secondary">'+
      '<div class="franchise-home-card-head"><span class="franchise-home-kicker">Also worth knowing</span></div>'+
      '<button type="button" class="franchise-home-secondary-row" data-franchise-route="what_if" '+(fragility?'':'disabled')+'><span class="franchise-home-secondary-icon">!</span><span><small>Largest single-player exposure</small><strong>'+myTeamEsc(fragility?.playerName||'Unavailable')+'</strong><em>'+(fragility?myTeamNum(fragility.drop,1)+' projected-point lineup drop':'Roster-resilience evidence unavailable')+'</em></span><b aria-hidden="true">›</b></button>'+
      '<button type="button" class="franchise-home-secondary-row" data-franchise-tab-open="roster"><span class="franchise-home-secondary-icon outlook">R</span><span><small>Roster</small><strong>Lineup and depth</strong><em>Open the canonical roster view.</em></span><b aria-hidden="true">›</b></button>'+
      '<button type="button" class="franchise-home-secondary-row" data-franchise-tab-open="assets"><span class="franchise-home-secondary-icon assets">A</span><span><small>Assets & Picks</small><strong>Value and future capital</strong><em>Open the existing asset view.</em></span><b aria-hidden="true">›</b></button>'+
    '</section>'+
  '</section>';
}
// The compact roster and asset boards share one published lookup per render.
function franchiseTalentBoard(view,assets){
  const m=window.fsfflMobile,lenses=myTeamLensMap();
  const options=assets?[['market','Market'],['intrinsic','3-Year'],['career','Career']]:[['production','Production'],['market','Market'],['intrinsic','3-Year'],['career','Career']];
  const key=assets?(fsfflMyTeamState.franchiseAssetLens||'market'):(fsfflMyTeamState.rosterLens||'production');
  const metric={production:'Projected season pts',market:'Broad Market index',intrinsic:'3-Year Intrinsic index',career:'Career Intrinsic index'}[key];
  const group=fsfflMyTeamState.franchiseRosterFilter||'starters';
  const members=view.players||[],hasStarters=members.some(franchiseNSProjectedStarter);
  const careers=new Map((myTeamCareerMatchesView(fsfflMyTeamState.careerIntrinsic)?fsfflMyTeamState.careerIntrinsic.estimates||[]:[]).map(v=>[v.player_id,v]));
  const position=assets?'':fsfflMyTeamState.rosterPosition||'';
  const rooms=[...new Set(members.map(p=>p.position).filter(Boolean))].sort();
  const roomFilter=assets?'':'<label class="field-role">Position<select data-ed-room><option value="">All rooms</option>'+
    rooms.map(room=>'<option '+(position===room?'selected':'')+'>'+m.esc(room)+'</option>').join('')+'</select></label>';
  const rosterRows=myTeamRosterRows(members).map(p=>{
    const v=lenses.get(p.player_id),c=v?.career_status==='ready'&&Number.isFinite(v.career_intrinsic_index)?v:careers.get(p.player_id);
    const projection=key==='production'?franchiseNSSeasonProjectionRow(p,view):null;
    const value=key==='production'?projection?.season_outlook_points:key==='market'?v?.broad_market_value_index:key==='intrinsic'?v?.intrinsic_value_index:c?.career_intrinsic_index;
    return {p,value,projectionNote:franchiseNSSeasonProjectionNote(projection),overflow:key==='career'?c?.career_index_overflow:key==='intrinsic'&&v?.intrinsic_index_overflow};
  });
  const rows=assets?rosterRows:rosterRows.filter(({p})=>(!position||p.position===position)&&
    (group==='all'||!hasStarters||franchiseNSProjectedStarter(p)===(group==='starters')));
  rows.sort((a,b)=>(Number.isFinite(b.value)?b.value:-Infinity)-(Number.isFinite(a.value)?a.value:-Infinity));
  const high=rosterRows.reduce((max,r)=>Number.isFinite(r.value)?Math.max(max,r.value):max,0);
  const lensNav='<div class="field-lenses" role="group" aria-label="Player measure">'+options.map(([id,label])=>'<button data-'+(assets?'franchise-asset-lens':'roster-lens')+'="'+id+'" aria-pressed="'+(id===key)+'">'+label+'</button>').join('')+'</div>';
  const role=assets?'':'<label class="field-role">Lineup<select data-roster-group>'+[['starters','Starters'],['bench','Bench'],['all','All players']].map(([k,l])=>'<option value="'+k+'" '+(k===group?'selected':'')+'>'+l+'</option>').join('')+'</select></label>';
  if(!assets){
    return '<section class="ed-depth-chart field-board"><header><div><small>'+m.esc(view.display_name)+'</small><h3>Depth chart</h3></div></header>'+
      '<div class="ed-board-tools">'+role+roomFilter+'</div>'+lensNav+
      (key==='production'?'<p class="lead">'+m.esc(franchiseNSSeasonProjectionCaption())+'</p>':'')+
      window.fsfflEdition.lineupField(view,rows,key,metric,hasStarters,group,high)+'</section>';
  }
  const leaders=rows.filter(row=>Number.isFinite(row.value)).slice(0,3);
  const flex=rows.filter(({p,value})=>p.projected_starter===false&&!['IR','TAXI'].includes(p.roster_slot)&&Number.isFinite(value)).slice(0,3);
  const flexible=flex.length?'<section class="nx-flex-assets"><h4>Flexible assets</h4><p>Highest-valued eligible nonstarters in this lens.</p>'+
    flex.map(({p,value,overflow})=>'<button type="button" data-player-intelligence-id="'+m.esc(p.player_id)+'" data-pi-owner-team-id="'+m.esc(view.team_id)+'"><span>'+m.esc(p.full_name)+'</span><strong>'+
      m.fmt(value,key==='production'?1:0)+(overflow?'+':'')+'</strong><i aria-hidden="true" style="--fill:'+(high>0?Math.max(0,value)/high*100:0)+'%"></i></button>').join('')+'</section>':'';
  const podium=leaders.length?'<section class="ed-asset-core"><h4>Franchise core</h4><div>'+leaders.map(({p,value,overflow},i)=>
    '<button type="button" data-player-intelligence-id="'+m.esc(p.player_id)+'" data-pi-owner-team-id="'+m.esc(view.team_id)+'"><small>#'+(i+1)+' · '+m.esc(p.position)+'</small><b>'+m.esc(p.full_name)+'</b><strong>'+m.fmt(value,key==='production'?1:0)+(overflow?'+':'')+'</strong><small>'+m.esc(metric)+'</small></button>').join('')+'</div></section>':'';
  return '<section class="field-board'+(assets?' nx-assets-board':'')+'"><header><div><small>'+m.esc(view.display_name)+'</small><h3>'+(assets?'Talent inventory':'Lineup and depth')+'</h3></div></header><div class="ed-board-tools">'+role+roomFilter+'</div>' +lensNav+podium +flexible+(assets?franchiseCapitalBoard()+'<details class="nx-inventory-heading"'+(document.querySelector('.nx-assets-board .nx-inventory-heading')?.open?' open':'')+'><summary><span>Full player inventory</span><small>'+rows.length+' players</small></summary>':'')+
    '<div class="field-caption"><span>Player</span><span>'+metric+'</span></div>'+
    rows.map(({p,value,overflow})=>'<button type="button" class="field-player" data-player-intelligence-id="'+m.esc(p.player_id)+'" data-pi-owner-team-id="'+m.esc(view.team_id)+'">'+window.fsfflEdition.positionTile(p.position)+'<span><b>'+m.esc(p.full_name)+'</b><small>'+m.esc(p.projected_lineup_slot||(p.projected_starter?'Starter':p.roster_slot||'Roster'))+' · Age '+myTeamAge(p.age_years)+'</small></span><strong>'+m.fmt(value,key==='production'?1:0)+(overflow?'+':'')+(high>0&&Number.isFinite(value)&&value>=0?'<em class="value-stripe" aria-hidden="true"><i style="width:'+100*value/high+'%"></i></em>':'')+'</strong></button>').join('')+
    (!rows.length?'<p>No players in this group.</p>':'')+(!hasStarters&&!assets?'<small>Starter assignments unavailable; showing the roster.</small>':'')+(assets?'</details>':'')+'</section>';
}
function franchiseCapitalBoard(){
  const m=window.fsfflMobile;
  const rows=franchiseNSPickSeasons();
  return '<section class="field-board franchise-ns-draft nx-capital-first"><header><div><small>Owned rights by round</small><h3>Draft capital</h3></div></header>'+
    (rows.length?'<div class="nx-pick-labels" aria-hidden="true"><span>Draft</span><span>Confirmed rights</span><span>Picks</span></div>':'')+
    (rows.map(([year,picks])=>'<section class="right-season nx-right-season nx-pick-row" data-right-year="'+m.esc(year)+'" tabindex="-1" aria-label="'+m.esc(year)+' draft rights">'+
      '<h4>'+m.esc(year)+'</h4><div class="right-grid">'+picks.map(row=>{
        const name=m.esc(myTeamTeamName(row.pick.original_team_id));
        const token=row.settled_slot?row.pick.round+'.'+String(row.settled_slot).padStart(2,'0'):'R'+row.pick.round;
        const slotValue=row.slot_intrinsic;
        return '<details><summary aria-label="'+m.esc(row.position_label||token)+' · '+name+'"><b data-round="'+m.esc(row.pick.round)+'">'+m.esc(token)+'</b></summary>'+
          '<div class="nx-right-note"><p>'+m.esc(myTeamPickLabel(row))+'</p><p>Originally '+name+' · Held by '+m.esc(fsfflMyTeamState.view.display_name)+
          (row.position_reason?' · '+m.esc(row.position_reason):'')+'</p><small>Broad Market · '+m.esc(franchiseNSPickValueLabel(row))+'</small>'+
          (slotValue?'<p>Preliminary Intrinsic · raw units<br>3-Year '+m.fmt(slotValue.three_year,1)+' · Career '+m.fmt(slotValue.career,1)+'</p>':row.settled_slot?'<p>Slot Intrinsic unavailable</p>':'')+
          (row.pick.pick_id?'<button type="button" class="ed-trace" data-ed-right="'+m.esc(row.pick.pick_id)+'">Trace this right ↗</button>':'')+'</div></details>';
      }).join('')+'</div><strong class="nx-pick-count" aria-label="'+picks.length+' confirmed picks">'+picks.length+'</strong></section>').join('')||
      '<p>No owned rights were returned in this team view.</p>')+'</section>';
}
function franchiseNSRoster(){
  const roster=myTeamRosterRows(fsfflMyTeamState.view?.players||[]);
  const filter=fsfflMyTeamState.franchiseRosterFilter;
  const hasStarterAssignments=roster.some(franchiseNSProjectedStarter);
  const lineupRebuilding=filter==='starters'&&!hasStarterAssignments&&roster.length>0;
  const rows=filter==='starters'?(hasStarterAssignments?roster.filter(franchiseNSProjectedStarter):roster):filter==='bench'?(hasStarterAssignments?roster.filter(player=>!franchiseNSProjectedStarter(player)):roster):roster;
  return '<section class="franchise-ns-view" data-franchise-view="roster">'+
    '<div class="franchise-ns-roster-head"><div><p class="eyebrow">Roster</p><h3>Lineup and depth</h3><p>'+myTeamEsc(franchiseNSSeasonProjectionCaption())+' PPG uses a 17-game display basis.</p></div>'+
    '<div class="franchise-ns-segment franchise-ns-roster-filter" role="group" aria-label="Roster filter"><button type="button" data-franchise-roster-filter="starters" aria-pressed="'+(filter==='starters')+'">Starters</button><button type="button" data-franchise-roster-filter="bench" aria-pressed="'+(filter==='bench')+'">Bench</button><button type="button" data-franchise-roster-filter="all" aria-pressed="'+(filter==='all')+'">All Players</button></div></div>'+
    (lineupRebuilding?'<p class="franchise-ns-warning">Starter assignments are rebuilding. Showing canonical roster membership so the roster remains usable.</p>':'')+
    '<div class="franchise-ns-player-list">'+(rows.length?rows.map(franchiseNSPlayerRow).join(''):'<p class="franchise-ns-empty">No players are present in canonical roster State for this view.</p>')+'</div>'+
  '</section>';
}
function franchiseNSAssets(){
  const lens=fsfflMyTeamState.franchiseAssetLens,all=franchiseNSRankedAssets(lens,false),flex=franchiseNSRankedAssets(lens,true);
  const intrinsicReady=!fsfflMyTeamState.valueLensLoading&&(fsfflMyTeamState.valueLenses?.fsffl_intrinsic?.status||'')!=='unavailable';
  const taxi=(fsfflMyTeamState.view?.players||[]).filter(player=>player.roster_slot==='TAXI');
  const ir=(fsfflMyTeamState.view?.players||[]).filter(player=>player.roster_slot==='IR');
  const extra=[];
  if(taxi.length)extra.push('<span><strong>'+taxi.length+' taxi</strong><small>'+myTeamEsc(taxi.map(player=>player.full_name).join(' · '))+'</small></span>');
  if(ir.length)extra.push('<span><strong>'+ir.length+' reserve / IR</strong><small>'+myTeamEsc(ir.map(player=>player.full_name).join(' · '))+'</small></span>');
  return '<section class="franchise-ns-view" data-franchise-view="assets">'+
    '<div class="franchise-ns-assets-top"><div><p class="eyebrow">Value lens</p><h3>What is this franchise built around?</h3></div><div class="franchise-ns-segment" role="group" aria-label="Franchise asset value lens"><button type="button" data-franchise-asset-lens="market" aria-pressed="'+(lens==='market')+'">Broad Market</button><button type="button" data-franchise-asset-lens="intrinsic" aria-pressed="'+(lens==='intrinsic')+'" '+(intrinsicReady?'':'disabled')+'>3-Year Intrinsic</button></div></div>'+
    (lens==='intrinsic'&&!intrinsicReady?'<p class="franchise-ns-warning">3-Year Intrinsic is '+(fsfflMyTeamState.valueLensLoading?'preparing.':myTeamEsc(franchiseNSIntrinsicReason()))+'</p>':'')+
    '<section class="franchise-ns-section"><div class="franchise-ns-section-head"><div><p class="eyebrow">Franchise core</p><h3>Highest-value roster assets</h3><p>Descriptive ranking under the explicitly selected lens.</p></div></div><div class="franchise-ns-asset-grid">'+(all.length?all.slice(0,4).map((row,index)=>franchiseNSAssetCard(row,index,lens)).join(''):'<p class="franchise-ns-empty">Selected-lens player Value evidence is unavailable.</p>')+'</div></section>'+
    '<section class="franchise-ns-section"><div class="franchise-ns-section-head"><div><p class="eyebrow">Flexible assets</p><h3>Valuable nonstarters and depth</h3><p>Highest-value players not currently projected to start. This describes optionality; it is not a trade recommendation.</p></div></div><div class="franchise-ns-asset-grid">'+(flex.length?flex.slice(0,4).map((row,index)=>franchiseNSAssetCard(row,index,lens)).join(''):'<p class="franchise-ns-empty">No valued nonstarters are available under the selected lens.</p>')+'</div></section>'+
    '<section class="franchise-ns-section franchise-ns-draft"><div class="franchise-ns-section-head"><div><p class="eyebrow">Draft capital</p><h3>Owned picks by season</h3><p>Player lens selection never changes universal pick evidence.</p></div><div class="franchise-ns-segment" role="group" aria-label="Draft pick display"><button type="button" data-franchise-pick-lens="count" aria-pressed="'+(fsfflMyTeamState.franchisePickLens==='count')+'">Picks</button><button type="button" data-franchise-pick-lens="value" aria-pressed="'+(fsfflMyTeamState.franchisePickLens==='value')+'" '+(franchiseNSPickValueAvailable()?'':'disabled')+'>Value</button></div></div><div class="franchise-ns-pick-years">'+franchiseNSPickSeasonMarkup(false)+'</div></section>'+
    '<section class="franchise-ns-additional"><p class="eyebrow">Additional assets</p><div>'+(extra.length?extra.join(''):'<span><strong>No separate future-asset buckets exposed</strong><small>Current State does not expose additional taxi / reserve groupings beyond the roster above.</small></span>')+'</div></section>'+
  '</section>';
}
function mobileFranchiseHeader(view,stateLabel){
  const m=window.fsfflMobile,tab=fsfflMyTeamState.franchiseTab;
  const nav='<nav class="mf-tabs franchise-ns-tabs" role="tablist" aria-label="Franchise views">'+
    [['overview','Overview'],['roster','Roster'],['assets','Assets'],['anatomy','Anatomy']].map(([id,label])=>myTeamTabButton(id,label,id===tab)).join('')+'</nav>';
  const outlook=franchiseNSSimulationPresentation(),outcome=franchiseNSOutcome();
  const metrics=outlook.ready&&tab==='overview'?m.stats([
    ['Playoff odds',outcome.playoff_unavailability_reason?'Unavailable':myTeamPct(outcome.playoff_probability,1)],
    ['Title odds',outcome.championship_unavailability_reason?'Unavailable':myTeamPct(outcome.championship_probability,1)],
    ['Bye odds',outcome.bye_unavailability_reason?'Unavailable':myTeamPct(outcome.bye_probability,1)]])+
    '<small class="nx-hq-wins">'+m.esc(myTeamNum(outcome.expected_wins,1))+' expected wins</small>':'';
  const titles={roster:'Roster & depth',assets:'Assets & picks',anatomy:'Franchise Anatomy'};
  const title=tab==='overview'?view.display_name:titles[tab];
  const context=tab==='overview'?['This season: '+stateLabel,outlook.label].filter(Boolean).join(' · '):view.display_name;
  return window.fsfflEdition.masthead({section:'Franchise HQ · '+(state.context?.season||'Current season'),
    title,context,metrics,team:tab==='overview'})+nav+
    (tab==='overview' && outlook.status==='current' ? m.oddsCoverage?.(state.context)||'' : '');
}
function renderFranchiseNorthStar(){
  if(state?.route!=='my_team')return;
  const panel=myTeamPanel(),view=fsfflMyTeamState.view;
  if(!panel)return;
  if(!view){panel.innerHTML='<div class="franchise-ns-shell"><p class="eyebrow">Franchise</p><h2>Unable to load your franchise.</h2></div>';return}
  const stateLabel=myTeamStateLabel(view.utility?.calculated_competitive_state),expectedWinsRank=franchiseNSExpectedWinsRank();
  const stateOnly=!franchiseNSCurrentContract()?.players?.length;
  const fallback=franchiseNSCurrentContract()?.evidence_basis==='preseason_remaining_prior';
  panel.innerHTML='<div class="franchise-ns-shell">'+
    (window.fsfflStudioEnabled?mobileFranchiseHeader(view,stateLabel):('<header class="franchise-ns-header franchise-home-identity"><div class="franchise-ns-mark" aria-hidden="true">'+myTeamEsc((view.display_name||'?').slice(0,1).toUpperCase())+'</div><div><p class="eyebrow">Franchise</p><h2>'+myTeamEsc(view.display_name)+'</h2><p><strong>'+myTeamEsc(stateLabel)+'</strong>'+(expectedWinsRank?' · Expected wins #'+expectedWinsRank.rank+' of '+expectedWinsRank.count:(window.fsfflStudioEnabled?'':' · Simulation rank unavailable'))+'</p></div></header>'+
    '<nav class="franchise-ns-tabs" role="tablist" aria-label="Franchise views">'+
      myTeamTabButton('overview','Overview',fsfflMyTeamState.franchiseTab==='overview')+
      myTeamTabButton('roster','Roster',fsfflMyTeamState.franchiseTab==='roster')+
      myTeamTabButton('assets','Assets & Picks',fsfflMyTeamState.franchiseTab==='assets')+
    '</nav>'))+
    (view.intelligence_freshness?.stale?'<aside class="franchise-ns-forecast-strip fallback" role="status"><strong>State current · last-good intelligence shown</strong><span>Derived fields as of '+myTeamEsc(view.intelligence_freshness.served_as_of||"the last-good snapshot")+'.</span></aside>':stateOnly && window.fsfflStudioEnabled?'<aside class="franchise-ns-forecast-strip state-only" role="status"><strong>Roster current</strong><span>Team forecast classification unavailable.'+(franchiseNSSimulationPresentation().ready?' Season odds use the latest available simulation.':'')+'</span></aside>':stateOnly?'<aside class="franchise-ns-forecast-strip state-only" role="status"><strong>Roster State current · '+myTeamRosterRows(view.players||[]).length+' players</strong><span>Forecast classification is unavailable. '+(franchiseNSSimulationPresentation().ready?'The season outlook shows '+myTeamEsc(franchiseNSSimulationPresentation().label)+'.':myTeamEsc(state?.context?.capability_readiness?.simulation?.reason||'Simulation is unavailable.'))+' The canonical roster remains usable.</span></aside>':(fallback?'<aside class="franchise-ns-forecast-strip" role="status"><strong>Prior-based remaining estimate</strong><span>Completed actuals are combined with the approved remaining prior.</span></aside>':''))+
    (window.fsfflStudioEnabled&&fsfflMyTeamState.franchiseTab==='anatomy'?'<div class="nx-anatomy-layout">'+window.fsfflFranchiseAnatomy(view,{inFranchise:true})+window.fsfflStudioFranchise(view,{inFranchise:true})+'</div>':fsfflMyTeamState.franchiseTab==='overview'?(window.fsfflStudioEnabled?mobileFranchiseOverview():franchiseNSOverview()):fsfflMyTeamState.franchiseTab==='roster'?(window.fsfflStudioEnabled?'<section class="field-workspace" data-franchise-view="roster">'+franchiseTalentBoard(view,false)+'</section>':franchiseNSRoster()):(window.fsfflStudioEnabled?'<section class="field-workspace" data-franchise-view="assets">'+franchiseTalentBoard(view,true)+'</section>':franchiseNSAssets()))+
  '</div>';
  panel.querySelectorAll('[data-ed-anatomy]').forEach(button=>button.onclick=()=>{
    fsfflMyTeamState.franchiseTab='anatomy';renderFranchiseNorthStar();
    const select=panel.querySelector('[data-anatomy-focus]');
    if(select&&[...select.options].some(option=>option.value===button.dataset.edAnatomy)){
      select.value=button.dataset.edAnatomy;select.dispatchEvent(new Event('change',{bubbles:true}));window.fsfflMobile?.restorePickerFocus?.(panel.querySelector('[data-anatomy-focus]'));
    }
  });
  panel.querySelectorAll('[data-ed-right]').forEach(button=>button.onclick=()=>{
    const row=view.draft_picks.find(item=>item.pick?.pick_id===button.dataset.edRight);
    if(!row)return;
    window.fsfflNavigateTo({route:'reports',exhibit:'genealogy',stateId:state.context.state_id,teamId:view.team_id,
      publication:view.publication_generation_id,right:{id:myTeamArchiveRight(row.pick),label:myTeamPickLabel(row)}});
  });
  panel.querySelector('[data-ed-exposure]')?.addEventListener('click',event=>window.fsfflNavigateTo({route:'what_if',stateId:state.context.state_id,teamId:view.team_id,playerId:event.currentTarget.dataset.edExposure}));
  panel.querySelector('[data-ed-depth-room]')?.addEventListener('click',event=>{
    const room=event.currentTarget.dataset.edDepthRoom;
    fsfflMyTeamState.rosterPosition=(view.players||[]).some(p=>p.position===room)?room:'';
    fsfflMyTeamState.franchiseRosterFilter='all';fsfflMyTeamState.franchiseTab='roster';renderFranchiseNorthStar();
  });
  panel.querySelectorAll('[data-hq-objective],[data-hq-reserve]').forEach(button=>button.onclick=()=>{
    const reserve=button.dataset.hqReserve;
    window.fsfflNavigateTo({route:'opportunities',marketTab:'trade_finder',marketIntent:reserve?'shop':'goal',
      marketValue:reserve?'player:'+reserve:button.dataset.hqObjective,stateId:state.context.state_id,teamId:state.context.team_id});
  });
  panel.querySelector('[data-ed-find-depth]')?.addEventListener('click',event=>window.fsfflNavigateTo({route:'opportunities',marketTab:'free_agents',position:event.currentTarget.dataset.edFindDepth,stateId:state.context.state_id,teamId:view.team_id}));
  panel.querySelectorAll('[data-roster-lens]').forEach(b=>b.onclick=()=>{fsfflMyTeamState.rosterLens=b.dataset.rosterLens;renderFranchiseNorthStar();});
  const room=panel.querySelector('[data-ed-room]');
  if(room)room.onchange=()=>{fsfflMyTeamState.rosterPosition=room.value;renderFranchiseNorthStar();window.fsfflMobile?.restorePickerFocus?.(panel.querySelector('[data-ed-room]'));};
  const group=panel.querySelector('[data-roster-group]');if(group)group.onchange=()=>{fsfflMyTeamState.franchiseRosterFilter=group.value;renderFranchiseNorthStar();window.fsfflMobile?.restorePickerFocus?.(panel.querySelector('[data-roster-group]'));};
  if(window.fsfflStudioEnabled&&fsfflMyTeamState.franchiseTab==='roster'){
    const players=(view.players||[]).filter(p=>p.projected_starter&&(!fsfflMyTeamState.rosterPosition||p.position===fsfflMyTeamState.rosterPosition)&&!['IR','TAXI'].includes(String(p.roster_slot||'').toUpperCase()));
    if(players.length){
      const scenario=document.createElement('section');scenario.className='mf-section';
      scenario.innerHTML='<h3>What if a starter misses time?</h3><label class="mf-field">Starting player<select>'+players.map(p=>'<option value="'+myTeamEsc(p.player_id)+'">'+myTeamEsc(p.full_name)+'</option>').join('')+'</select></label><button type="button" class="mf-action">Open scenario</button>';
      panel.querySelector('[data-franchise-view="roster"]')?.append(scenario);
      scenario.querySelector('button').onclick=()=>window.fsfflNavigateTo({route:'what_if',stateId:state.context.state_id,teamId:view.team_id,playerId:scenario.querySelector('select').value});
    }
  }
  if(window.fsfflStudioEnabled&&fsfflMyTeamState.franchiseTab==='assets'){
    const draft=panel.querySelector('.franchise-ns-draft');
    if(draft){const link=document.createElement('button');link.type='button';link.className='mf-action';link.textContent='Explore Asset Genealogy';
      link.onclick=()=>window.fsfflNavigateTo({route:'reports',stateId:state.context.state_id,exhibit:'genealogy'});draft.append(link);}
  }
  panel.querySelectorAll('[data-mf-pick-year]').forEach(button=>button.onclick=()=>{fsfflMyTeamState.franchiseTab='assets';fsfflMyTeamState.franchiseExpandedPickSeason=button.dataset.mfPickYear;renderFranchiseNorthStar();panel.querySelector('[data-right-year="'+button.dataset.mfPickYear+'"]')?.focus();});
  const studioButton=window.fsfflStudioEnabled ? panel.querySelector('[data-open-studio]') : null;
  if(studioButton)studioButton.onclick=()=>{window.fsfflStudioRequested=true;setRoute('reports');};
  panel.querySelectorAll('[data-franchise-tab]').forEach(button=>button.addEventListener('click',()=>{fsfflMyTeamState.franchiseTab=button.dataset.franchiseTab;renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-position-lens]').forEach(button=>button.addEventListener('click',()=>{fsfflMyTeamState.franchisePositionLens=button.dataset.franchisePositionLens==='index'?'index':'rank';renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-current-slot]').forEach(button=>button.addEventListener('click',()=>{if(button.disabled)return;const slot=button.dataset.franchiseCurrentSlot||null;const intent={route:'league_comparison',section:'positions',teamId:state?.context?.team_id||null,position:slot,source:'franchise-overview-current'};if(typeof window.fsfflNavigateTo==='function')window.fsfflNavigateTo(intent);else if(typeof setRoute==='function')setRoute('league_comparison')}));
  panel.querySelectorAll('[data-franchise-tab-open]').forEach(button=>button.addEventListener('click',()=>{const tab=button.dataset.franchiseTabOpen;if(!['roster','assets'].includes(tab))return;fsfflMyTeamState.franchiseTab=tab;renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-route]').forEach(button=>button.addEventListener('click',()=>{if(button.disabled)return;const route=button.dataset.franchiseRoute;if(!route)return;const intent={route,teamId:state?.context?.team_id||null,source:'franchise-overview'};if(typeof window.fsfflNavigateTo==='function')window.fsfflNavigateTo(intent);else if(typeof setRoute==='function')setRoute(route)}));
  panel.querySelectorAll('[data-franchise-roster-filter]').forEach(button=>button.addEventListener('click',()=>{fsfflMyTeamState.franchiseRosterFilter=button.dataset.franchiseRosterFilter;renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-asset-lens]').forEach(button=>button.addEventListener('click',()=>{if(button.disabled)return;fsfflMyTeamState.franchiseAssetLens=button.dataset.franchiseAssetLens;renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-pick-lens]').forEach(button=>button.addEventListener('click',()=>{if(button.disabled)return;fsfflMyTeamState.franchisePickLens=button.dataset.franchisePickLens;renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-pick-season]').forEach(button=>button.addEventListener('click',()=>{const season=button.dataset.franchisePickSeason;fsfflMyTeamState.franchiseExpandedPickSeason=String(fsfflMyTeamState.franchiseExpandedPickSeason)===String(season)?null:season;renderFranchiseNorthStar()}));
  panel.querySelectorAll('[data-franchise-market-position]').forEach(button=>button.addEventListener('click',()=>{
    const intent={route:'opportunities',teamId:state?.context?.team_id||null,position:button.dataset.franchiseMarketPosition||null,source:'franchise-pressure'};
    if(typeof window.fsfflNavigateTo==='function')window.fsfflNavigateTo(intent);else if(typeof setRoute==='function')setRoute('opportunities');
  }));
}
async function loadFranchiseNorthStarValueLenses(expectedStateId){
  const generation=++fsfflMyTeamState.valueLensGeneration;
  fsfflMyTeamState.valueLensLoading=true;renderFranchiseNorthStar();
  try{
    void loadCareerIntrinsicForState(expectedStateId).then(()=>{if(state?.route==='my_team')renderFranchiseNorthStar()});
    let payload=null;
    for(let attempt=0;attempt<80;attempt+=1){
      payload=await api('/api/league/value-lenses');
      if(generation!==fsfflMyTeamState.valueLensGeneration||state?.context?.state_id!==expectedStateId)return;
      if(payload?.status!=='loading')break;
      await new Promise(resolve=>setTimeout(resolve,Number(payload?.retry_after_ms)||1500));
    }
    if(payload?.status==='loading')payload={status:'unavailable',players:[],message:'3-Year Intrinsic is still preparing; retry the Franchise view shortly.'};
    fsfflMyTeamState.valueLenses=payload;
  }catch(error){
    if(generation!==fsfflMyTeamState.valueLensGeneration)return;
    fsfflMyTeamState.valueLenses={status:'unavailable',players:[],message:error?.message||String(error)};
  }finally{
    if(generation===fsfflMyTeamState.valueLensGeneration){fsfflMyTeamState.valueLensLoading=false;renderFranchiseNorthStar();window.fsfflRenderSharedReadiness?.()}
  }
}
async function loadFranchiseNorthStar(){
  const panel=myTeamPanel();
  if(!state?.context?.team_id){
    if(panel)panel.innerHTML='<div class="franchise-ns-shell"><p class="eyebrow">Franchise</p><h2>Select the franchise you manage.</h2><p class="lead">Choose a team from the product context to open Franchise.</p></div>';
    return;
  }
  const expectedStateId=state.context?.state_id||null;
  fsfflMyTeamState.valueLensGeneration+=1;
  resetCareerRequestForState(expectedStateId);
  fsfflMyTeamState.valueLensLoading=false;
  // Keep the accepted last-good Franchise visible while fresh reads are in flight.
  // This prevents a prior Market body from occupying Franchise during refresh and
  // avoids replacing usable governed evidence with a generic loading takeover.
  const hasLastGood=Boolean(fsfflMyTeamState.view);
  if(hasLastGood){
    renderFranchiseNorthStar();
  }else if(panel){
    panel.innerHTML='<div class="franchise-ns-shell"><aside class="franchise-ns-forecast-strip" role="status"><strong>Loading Franchise</strong><span>Checking current or last-good published intelligence…</span></aside></div>';
  }
  try{
    const results=await franchiseNSLoadAlignedPair(expectedStateId);
    if(!results||state?.route!=='my_team'||state?.context?.state_id!==expectedStateId)return;
    if(fsfflMyTeamState.view?.team_id!==results[0]?.team_id||fsfflMyTeamState.view?.context?.league_state_id!==results[0]?.context?.league_state_id)fsfflMyTeamState.rosterPosition='';
    const managed=results[0],team=results[1]?.team_views?.find(row=>row.team_id===managed.team_id);
    const players=team?.players??(managed.players||[]).map(p=>({...p,projected_starter:false,projected_lineup_slot:null,season_fantasy_points_projection:null}));
    fsfflMyTeamState.view={...managed,players,current_lineup_complete:team?.current_lineup_complete===true,
      current_lineup_note:team?.current_lineup_note??null,projected_points_age:team?.projected_points_age??null,starter_average_age:team?.starter_average_age??null,
      known_starter_age_count:team?.known_starter_age_count??0};
    fsfflMyTeamState.franchisePublicationGenerationId=results[0]?.publication_generation_id??null;
    if(!results[1]?.current_position_depth?.players?.length){
      // Without Forecast authority there is no governed starter classification.
      // Show the complete canonical roster instead of an empty "Starters" filter.
      fsfflMyTeamState.franchiseTab='roster';
      fsfflMyTeamState.franchiseRosterFilter='all';
    }
    fsfflMyTeamState.leagueViews=results[1]?.team_views||[];
    fsfflMyTeamState.leagueSource=results[1]?.source_level||'unavailable';
    fsfflMyTeamState.currentPositionDepth=results[1]?.current_position_depth||null;
    renderFranchiseNorthStar();
    const servedStateId=franchiseNSResponseStateId(results[0],results[1]).viewServedStateId;
    if(servedStateId===expectedStateId)void loadFranchiseNorthStarValueLenses(servedStateId);
    else{
      if(!myTeamCareerMatchesView(fsfflMyTeamState.valueLenses))fsfflMyTeamState.valueLenses=null;
      if(!myTeamCareerMatchesView(fsfflMyTeamState.careerIntrinsic))fsfflMyTeamState.careerIntrinsic=null;
      renderFranchiseNorthStar();
    }
  }catch(error){
    if(state?.route!=='my_team'||state?.context?.state_id!==expectedStateId)return;
    if(fsfflMyTeamState.view){
      renderFranchiseNorthStar();
    }else if(panel){
      panel.innerHTML='<div class="franchise-ns-shell"><aside class="franchise-ns-forecast-strip state-only" role="status"><strong>Franchise temporarily unavailable</strong><span>'+myTeamEsc(error?.message||String(error))+'</span></aside></div>';
    }
  }
}
window.renderFsfflMyTeam=loadFranchiseNorthStar;

(function installFranchiseNorthStarStyles(){
  if(document.querySelector('#fsffl-franchise-north-star-style'))return;
  const style=document.createElement('style');
  style.id='fsffl-franchise-north-star-style';
  style.textContent=[
    '.franchise-ns-shell{max-width:1080px;margin:0 auto;color:var(--text);min-width:0}',
    '.franchise-ns-header{display:flex;align-items:center;gap:12px;margin:0 0 12px}.franchise-ns-header h2{margin:1px 0 3px;font-size:clamp(1.65rem,5vw,2.35rem);letter-spacing:-.035em}.franchise-ns-header p{margin:0;color:var(--muted);font-size:11px;text-transform:capitalize}.franchise-ns-header p strong{color:#5ee6a8}.franchise-ns-mark{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;border:1px solid #2b7898;background:#10243a;color:#7dd3fc;font-weight:850}',
    '.franchise-ns-tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;padding:4px;border:1px solid var(--line);border-radius:12px;background:#08101c;margin-bottom:12px}.franchise-ns-tabs button{min-height:44px;border:0;border-radius:9px;background:transparent;color:var(--muted);font:inherit;font-size:11px;font-weight:800}.franchise-ns-tabs button[aria-selected=true]{background:#0b4d82;color:#f8fafc;box-shadow:inset 0 0 0 1px #1874ad}',
    '.franchise-home-identity{padding:10px 12px;border:1px solid var(--line);border-radius:15px;background:#091522;box-shadow:0 10px 28px rgba(0,0,0,.14)}.franchise-home-identity .franchise-ns-mark{width:50px;height:50px;border:2px solid #2a789d;background:linear-gradient(145deg,#12304a,#07111d);color:#7dd3fc;font-size:18px}',
    '.franchise-home-overview{gap:9px}.franchise-home-outlook-card,.franchise-home-matters,.franchise-home-secondary{width:100%;border:1px solid var(--line);border-radius:15px;background:#091522;color:var(--text);box-shadow:0 10px 28px rgba(0,0,0,.14)}.franchise-home-outlook-card,.franchise-home-secondary{padding:11px}.franchise-home-card-head{display:flex;align-items:center;justify-content:space-between;gap:10px}.franchise-home-card-head>small{font-size:9px;color:var(--muted)}.franchise-home-kicker{font-size:9px;letter-spacing:.14em;text-transform:uppercase;font-weight:900;color:#9bcbe7}',
    '.franchise-home-outlook-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:8px}.franchise-home-outlook-metric{display:grid;justify-items:center;gap:5px;min-height:92px;align-content:center}.franchise-home-outlook-metric>span{width:62px;height:62px;border-radius:50%;display:grid;place-items:center;background:conic-gradient(#35d399 var(--franchise-home-ring),#173247 0);position:relative}.franchise-home-outlook-metric>span:after{content:"";position:absolute;inset:5px;border-radius:50%;background:#091522}.franchise-home-outlook-metric.number>span{background:#173247;border:5px solid #36b4d7}.franchise-home-outlook-metric.number>span:after{inset:0}.franchise-home-outlook-metric b{position:relative;z-index:1;font-size:16px}.franchise-home-outlook-metric small{text-align:center;color:#a9bdd0;font-size:9px}',
    '.franchise-home-matters{display:grid;gap:8px;padding:11px;text-align:left;font:inherit}.franchise-home-matters-main{display:grid;grid-template-columns:38px minmax(0,1fr) 20px;gap:9px;align-items:center}.franchise-home-matters-main>i{width:36px;height:36px;border-radius:50%;display:grid;place-items:center;background:#2a1638;color:#d8b4fe;font-style:normal;font-size:10px;font-weight:900}.franchise-home-matters-main>span{display:grid;gap:2px}.franchise-home-matters-main strong{font-size:13px}.franchise-home-matters-main small,.franchise-home-matters-main em{font-size:9px;color:var(--muted);font-style:normal}.franchise-home-matters-main>b,.franchise-home-secondary-row>b{font-size:25px;font-weight:300;color:#6d94ad}.franchise-home-cta{font-size:9px;color:#9bcbe7;font-weight:800}.franchise-home-matters:disabled{opacity:.6}',
    '.franchise-home-secondary{padding:8px 11px 5px}.franchise-home-secondary-row{width:100%;display:grid;grid-template-columns:38px minmax(0,1fr) 20px;gap:9px;align-items:center;border:0;border-top:1px solid var(--line);background:transparent;color:var(--text);padding:9px 0;text-align:left;font:inherit}.franchise-home-secondary-row:first-of-type{margin-top:7px}.franchise-home-secondary-row>span:nth-child(2){display:grid;gap:2px}.franchise-home-secondary-row small,.franchise-home-secondary-row em{font-size:9px;color:var(--muted);font-style:normal}.franchise-home-secondary-row strong{font-size:13px}.franchise-home-secondary-icon{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:#2a1638;color:#d8b4fe;font-weight:900}.franchise-home-secondary-icon.outlook{background:#123452;color:#7dd3fc}.franchise-home-secondary-icon.assets{background:#17352a;color:#86efac}',
    '.franchise-ns-forecast-strip{display:flex;align-items:center;gap:6px;min-height:30px;border:1px solid #765526;border-radius:8px;background:rgba(155,106,42,.07);padding:5px 8px;margin:-4px 0 10px;color:#d7bc8c;line-height:1.25}.franchise-ns-forecast-strip strong{font-size:9px;white-space:nowrap}.franchise-ns-forecast-strip span{font-size:9px;color:#bda77f}.franchise-ns-warning{border:1px solid #9b6a2a;border-radius:10px;background:rgba(155,106,42,.10);padding:8px 10px;color:#d6b57d;font-size:10px}',
    '.franchise-ns-view{display:grid;gap:11px}.franchise-ns-outlook{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1px;border:1px solid var(--line);border-radius:15px;background:#091321;overflow:hidden}.franchise-ns-outlook>div{padding:11px 8px;display:grid;gap:2px;text-align:center;border-left:1px solid var(--line)}.franchise-ns-outlook>div:first-child{border-left:0}.franchise-ns-outlook small{font-size:8px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}.franchise-ns-outlook strong{font-size:1.18rem}.franchise-ns-outlook span{font-size:8px;color:var(--muted)}',
    '.franchise-ns-section{border:1px solid var(--line);border-radius:16px;background:#0a1120;padding:14px;min-width:0}.franchise-ns-section-head{display:flex;justify-content:space-between;align-items:end;gap:12px;margin-bottom:10px}.franchise-ns-section-head h3,.franchise-ns-roster-head h3,.franchise-ns-assets-top h3{margin:2px 0;font-size:1.08rem}.franchise-ns-section-head p:not(.eyebrow),.franchise-ns-roster-head p:not(.eyebrow),.franchise-ns-assets-top p:not(.eyebrow){margin:4px 0 0;font-size:10px;line-height:1.4;color:var(--muted)}',
    '.franchise-ns-segment{display:flex;gap:3px;border:1px solid #223149;border-radius:999px;padding:3px;background:#07101d;flex:0 0 auto}.franchise-ns-segment button{min-height:36px;border:0;border-radius:999px;padding:6px 12px;background:transparent;color:#8091aa;font:inherit;font-size:10px;font-weight:800}.franchise-ns-segment button[aria-pressed=true]{color:#f8fafc;background:#153a54;box-shadow:inset 0 0 0 1px #2b7796}.franchise-ns-segment button:disabled{opacity:.38}',
    '.franchise-ns-position-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(72px,1fr));gap:7px}.franchise-current-slot-grid{grid-template-columns:repeat(auto-fit,minmax(68px,1fr))}.franchise-ns-position-ring{min-height:100px;border:0;background:transparent;color:var(--text);display:grid;justify-items:center;align-content:center;gap:5px;font:inherit;border-radius:12px;touch-action:manipulation}.franchise-ns-position-ring>span{font-size:10px;font-weight:850}.franchise-ns-position-ring>i{--ring:#718096;width:52px;height:52px;border:4px solid var(--ring);border-radius:50%;display:grid;place-items:center;font-style:normal;background:#0a1625}.franchise-ns-position-ring>i strong{font-size:13px}.franchise-ns-position-ring>small{font-size:8px;color:var(--muted)}.franchise-ns-position-ring.strong>i{--ring:#35d399}.franchise-ns-position-ring.middle>i{--ring:#efc65d}.franchise-ns-position-ring.weak>i{--ring:#ef6478}.franchise-ns-position-ring.selected{background:#0c1c2d;box-shadow:inset 0 0 0 1px #2d5f7c}',
    '.franchise-ns-position-detail{border-top:1px solid var(--line);margin-top:10px;padding-top:10px}.franchise-ns-position-detail-head{display:flex;justify-content:space-between;gap:10px;align-items:center}.franchise-ns-position-detail-head span{display:grid;gap:2px}.franchise-ns-position-detail-head small{font-size:9px;color:var(--muted)}.franchise-ns-position-detail-head button{width:36px;height:36px;border:0;border-radius:50%;background:#101b2c;color:var(--muted);font-size:18px}.franchise-ns-position-players{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:8px}.franchise-ns-position-players button{min-height:48px;border:1px solid var(--line);border-radius:10px;background:#0c1728;color:var(--text);display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:8px;align-items:center;text-align:left;padding:8px 10px;font:inherit}.franchise-ns-position-players button span{display:grid}.franchise-ns-position-players button small{font-size:9px;color:var(--muted)}.franchise-ns-position-players button em{font-style:normal;font-size:8px;color:#f5b8c0}.franchise-ns-position-detail>p{font-size:10px;color:var(--muted);margin:8px 0 0}',
    '.franchise-ns-diagnosis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.franchise-ns-diagnosis article{border:1px solid var(--line);border-radius:12px;padding:11px;background:#0b1626;min-width:0}.franchise-ns-diagnosis article>span{font-size:8px;text-transform:uppercase;letter-spacing:.09em;color:var(--muted);font-weight:800}.franchise-ns-diagnosis h4{margin:5px 0 5px;font-size:12px}.franchise-ns-diagnosis p{margin:0;color:var(--muted);font-size:9px;line-height:1.4}.franchise-ns-diagnosis .foundation{border-top-color:#35d399}.franchise-ns-diagnosis .pressure{border-top-color:#ef6478}.franchise-ns-diagnosis .exposure{border-top-color:#efc65d}',
    '.franchise-ns-age-row{display:grid;grid-template-columns:1fr 1fr minmax(110px,1.2fr);gap:1px;border:1px solid var(--line);border-radius:13px;background:#091321;overflow:hidden}.franchise-ns-age-row>div{padding:10px 12px;display:grid;gap:1px}.franchise-ns-age-row>div+div{border-left:1px solid var(--line)}.franchise-ns-age-row small{font-size:8px;text-transform:uppercase;color:var(--muted)}.franchise-ns-age-row strong{font-size:1.2rem}.franchise-ns-age-row p{margin:0;padding:10px 12px;color:var(--muted);font-size:9px;display:grid;place-items:center;text-align:center;border-left:1px solid var(--line)}',
    '.franchise-ns-pick-years{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.franchise-ns-pick-year{border:1px solid var(--line);border-radius:11px;background:#0b1626;min-width:0;overflow:hidden}.franchise-ns-pick-year>button{width:100%;min-height:52px;border:0;background:transparent;color:var(--text);display:flex;justify-content:space-between;gap:8px;align-items:center;text-align:left;padding:9px 10px;font:inherit}.franchise-ns-pick-year>button span{display:grid;gap:2px}.franchise-ns-pick-year>button small{font-size:9px;color:var(--muted);overflow:hidden;text-overflow:ellipsis}.franchise-ns-pick-detail{display:grid;gap:5px;border-top:1px solid var(--line);padding:8px}.franchise-ns-pick-detail span{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px}.franchise-ns-pick-detail strong{font-size:10px}.franchise-ns-pick-detail small{font-size:9px;color:var(--muted)}.franchise-ns-note{margin:8px 0 0;font-size:9px;color:var(--muted)}',
    '.franchise-ns-context-action{min-height:46px;border:1px solid #245c78;border-radius:12px;background:#0d2940;color:#8fe1ff;font:inherit;font-size:12px;font-weight:800;display:flex;justify-content:space-between;align-items:center;padding:10px 13px}.franchise-ns-context-action b{font-size:16px}',
    '.franchise-ns-roster-head,.franchise-ns-assets-top{display:flex;justify-content:space-between;align-items:end;gap:12px}.franchise-ns-player-list{display:grid;gap:5px}.franchise-ns-player-row{width:100%;min-height:58px;border:1px solid var(--line);border-radius:12px;background:#091321;color:var(--text);display:grid;grid-template-columns:minmax(160px,1.5fr) 54px 68px minmax(270px,2fr) 14px;gap:8px;align-items:center;text-align:left;padding:7px 9px;font:inherit;touch-action:manipulation}.franchise-ns-player-id{display:grid;grid-template-columns:34px minmax(0,1fr);gap:8px;align-items:center;min-width:0}.franchise-ns-player-id>i{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;background:#10233a;border:1px solid #2b5b7b;color:#8ddfff;font-style:normal;font-size:9px;font-weight:850}.franchise-ns-player-id>span{display:grid;min-width:0}.franchise-ns-player-id strong{white-space:normal;overflow:visible;text-overflow:clip;overflow-wrap:anywhere;line-height:1.15}.franchise-ns-player-id small{font-size:9px;color:var(--muted)}.franchise-ns-player-values{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;min-width:0}.franchise-ns-player-stat,.franchise-ns-player-value{display:grid;gap:3px;min-width:0}.franchise-ns-player-value>small{font-size:9px;color:var(--muted);line-height:1.35;overflow-wrap:anywhere}.franchise-ns-player-value>strong{font-size:14px;line-height:1.3;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.franchise-ns-player-stat small{font-size:8px;color:var(--muted)}.franchise-ns-player-stat strong{font-size:11px}.franchise-ns-player-value>strong+small{display:block}.franchise-ns-chevron{color:#61738c;font-size:16px}',
    '.franchise-ns-asset-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.franchise-ns-asset-card{min-height:68px;border:1px solid var(--line);border-radius:12px;background:#0b1626;color:var(--text);display:grid;grid-template-columns:24px minmax(0,1fr) auto 10px;gap:8px;align-items:center;text-align:left;padding:9px;font:inherit}.franchise-ns-asset-rank{width:24px;height:24px;border-radius:50%;display:grid;place-items:center;background:#142139;color:#94a3b8;font-size:9px}.franchise-ns-asset-main{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:6px;align-items:center}.franchise-ns-asset-main i{grid-row:1/3;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;background:#10233a;color:#8ddfff;font-style:normal;font-size:8px;font-weight:850}.franchise-ns-asset-main strong{font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.franchise-ns-asset-main small{font-size:9px;color:var(--muted)}.franchise-ns-asset-value{display:grid;text-align:right}.franchise-ns-asset-value>span,.franchise-ns-asset-value>small{font-size:8px;color:var(--muted)}.franchise-ns-asset-value strong{font-size:11px}',
    '.franchise-ns-additional{border-top:1px solid var(--line);padding:11px 2px 0}.franchise-ns-additional>div{display:flex;gap:8px;flex-wrap:wrap}.franchise-ns-additional>div>span{border:1px solid var(--line);border-radius:10px;padding:8px 10px;display:grid;gap:2px;background:#091321}.franchise-ns-additional small{font-size:9px;color:var(--muted)}',
    '.franchise-ns-empty{color:var(--muted);font-size:10px}.franchise-ns-loading p{color:var(--muted)}',
    '@media(min-width:761px) and (max-width:1100px){.franchise-ns-player-row{grid-template-columns:minmax(0,1fr) 54px 68px 14px;grid-template-areas:"id ppg proj chevron" "values values values values"}.franchise-ns-player-id{grid-area:id}.franchise-ns-player-stat:nth-of-type(2){grid-area:ppg}.franchise-ns-player-stat:nth-of-type(3){grid-area:proj}.franchise-ns-chevron{grid-area:chevron}.franchise-ns-player-values{grid-area:values;border-top:1px solid rgba(51,65,85,.45);padding-top:8px}}',
    '@media(max-width:760px){.franchise-home-outlook-grid{gap:3px}.franchise-home-outlook-metric{min-height:88px}.franchise-home-outlook-card,.franchise-home-matters,.franchise-home-secondary{border-radius:13px}.franchise-home-card-head{align-items:flex-start}.franchise-home-identity{border-radius:13px}.franchise-current-slot-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.franchise-ns-shell{padding:0 0 calc(74px + env(safe-area-inset-bottom,0px));width:100%;max-width:none}.franchise-ns-header{padding:0 2px}.franchise-ns-outlook>div{padding:9px 4px}.franchise-ns-outlook strong{font-size:1.02rem}.franchise-ns-section{padding:12px}.franchise-ns-section-head,.franchise-ns-roster-head,.franchise-ns-assets-top{align-items:flex-start}.franchise-ns-position-ring{min-height:94px}.franchise-ns-position-ring>i{width:48px;height:48px}.franchise-ns-position-players{grid-template-columns:1fr}.franchise-ns-diagnosis{grid-template-columns:1fr}.franchise-ns-pick-years{grid-template-columns:1fr}.franchise-ns-player-row{grid-template-columns:minmax(0,1fr) 52px 64px;grid-template-areas:"id ppg proj" "values values values"}.franchise-ns-player-id{grid-area:id}.franchise-ns-player-stat:nth-of-type(2){grid-area:ppg}.franchise-ns-player-stat:nth-of-type(3){grid-area:proj}.franchise-ns-player-values{grid-area:values;border-top:1px solid rgba(51,65,85,.45);padding-top:8px;gap:8px}.franchise-ns-player-value>small:first-child{font-size:10px}.franchise-ns-player-value>strong{font-size:15px}.franchise-ns-chevron{display:none}.franchise-ns-asset-grid{grid-template-columns:1fr}}',
    '@media(max-width:420px){.franchise-ns-tabs button{font-size:10px;padding:6px 4px}.franchise-ns-section-head,.franchise-ns-roster-head,.franchise-ns-assets-top{display:grid}.franchise-ns-segment{width:max-content;max-width:100%}.franchise-ns-position-grid{gap:2px}.franchise-ns-position-ring{min-height:88px;padding:4px 1px}.franchise-ns-position-ring>i{width:45px;height:45px}.franchise-ns-position-ring>small{font-size:7px}.franchise-ns-age-row{grid-template-columns:1fr 1fr}.franchise-ns-age-row p{grid-column:1/-1;border-left:0;border-top:1px solid var(--line)}.franchise-ns-player-row{padding:7px}.franchise-ns-player-id{grid-template-columns:30px minmax(0,1fr)}.franchise-ns-player-id>i{width:30px;height:30px}}'
  ].join('');
  document.head.appendChild(style);
})();
