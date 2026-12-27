const fsfflLeagueStructureState={views:[],valueLenses:null,atlas:null,currentPositionDepth:null,managedTeamId:null,valueLensMode:'difference',selectedValueTeamId:null,activeTab:'overview',selectedRoom:null,selectedPickTeamId:null,pickYear:null,positionLens:'current',positionLensMode:'rank',dynastyRooms:null,dynastyRoomStatus:'idle',threeYearRooms:null,threeYearStatus:'idle',longTermEvidence:null,longTermStatus:'idle',raceSortKey:'rank',raceSortDirection:'asc',focusMetric:null,focusTeamId:null,focusPlayerId:null,loadMs:null,warmMs:null,valueStatus:'idle',valueError:null};

function leagueComparisonPanel(){return state?.route==='league_comparison'?document.querySelector('#generic-screen .panel'):null}
function laEsc(value){return String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#039;')}
function laNum(value,digits=1){return typeof value==='number'&&Number.isFinite(value)?value.toFixed(digits):'—'}
function laPct(value){return typeof value==='number'&&Number.isFinite(value)?Math.round(value*100):null}
function laValueIndex(value){return typeof value==='number'&&Number.isFinite(value)?Math.round(value).toLocaleString():'—'}
function laState(value){return value&&value!=='unknown'?String(value).replaceAll('_',' '):'Unclassified'}
function laAtlas(){return fsfflLeagueStructureState.atlas||{}}
function laSimulation(teamId){return (laAtlas()?.simulation?.teams||[]).find(row=>row.team_id===teamId)||null}
function laStanding(teamId){return (laAtlas()?.standings||[]).find(row=>row.team_id===teamId)||null}
function laOutcome(view){return view?.utility?.competitive_outcome||laSimulation(view?.team_id)||null}
function laResilience(view){return view?.utility?.roster_resilience||null}
function laFragilityDrivers(view){const resilience=laResilience(view),ids=resilience?.largest_single_player_lineup_drop_player_ids||[];return ids.map(id=>(view?.players||[]).find(player=>player.player_id===id)).filter(Boolean)}
function laFragilityDriverLabel(view){const drivers=laFragilityDrivers(view);return drivers.length?drivers.map(player=>player.full_name).join(' / '):'driver unavailable'}
function laFragilityDriverLinks(view){const drivers=laFragilityDrivers(view);return drivers.length?drivers.map(player=>'<button type="button" data-player-intelligence-id="'+laEsc(player.player_id)+'">'+laEsc(player.full_name)+'</button>').join('<small> / </small>'):'<small>driver unavailable</small>'}
function laStrength(view,position){return (view?.position_strengths||[]).find(row=>row.position===position)||null}
function laCurrentContract(){return fsfflLeagueStructureState.currentPositionDepth||null}
function laCurrentSlotOrder(){const slots=laCurrentContract()?.slot_order;return Array.isArray(slots)?slots:[]}
function laCurrentSlotDefinition(slot){return (laCurrentContract()?.slots||[]).find(row=>row.slot===slot)||null}
function laCurrentStrength(teamId,slot){return (laCurrentContract()?.strengths||[]).find(row=>row.team_id===teamId&&row.slot===slot)||null}
function laCurrentPlayerEvidence(teamId,playerId){return (laCurrentContract()?.players||[]).find(row=>row.team_id===teamId&&row.player_id===playerId)||null}
function laCurrentEligiblePositions(slot){const row=laCurrentSlotDefinition(slot),positions=row?.eligible_positions;return Array.isArray(positions)?positions:[]}
function laCurrentFixedStrengths(teamId){return ['QB','RB','WR','TE'].map(slot=>laCurrentStrength(teamId,slot)).filter(row=>row?.status==='ready'&&typeof row.league_rank==='number')}
function laDynastyRoom(teamId,position){return ((fsfflLeagueStructureState.positionLens==='three-year'?fsfflLeagueStructureState.threeYearRooms:fsfflLeagueStructureState.dynastyRooms)?.rooms||[]).find(row=>row.team_id===teamId&&row.position===position)||null}
function laDynastyCoverageSummary(){
  const coverage=fsfflLeagueStructureState.dynastyRooms?.dynasty_rank_readiness?.coverage;
  return ['QB','RB','WR','TE'].flatMap(position=>{
    const row=coverage?.[position];
    return Number.isInteger(row?.coverage_count)&&Number.isInteger(row?.team_count)&&row.team_count>0?[position+' '+row.coverage_count+'/'+row.team_count+' complete rooms']:[];
  }).join(' · ');
}
function laRosterBreadth(teamId,position){return (laAtlas()?.dynasty_position_breadth||[]).find(row=>row.team_id===teamId&&row.position===position)||null}
function laManaged(){return fsfflLeagueStructureState.views.find(view=>view.team_id===fsfflLeagueStructureState.managedTeamId)||null}
function laValuePlayers(teamId){return (fsfflLeagueStructureState.valueLenses?.players||[]).filter(row=>row.owner_team_id===teamId)}
function laValueModeValue(row){if(fsfflLeagueStructureState.valueLensMode==='intrinsic')return row?.intrinsic_percentile;if(fsfflLeagueStructureState.valueLensMode==='difference')return row?.percentile_gap;return row?.broad_market_percentile}
function laValueModeLabel(){if(fsfflLeagueStructureState.valueLensMode==='intrinsic')return'3-Year Intrinsic';if(fsfflLeagueStructureState.valueLensMode==='difference')return'Difference';return'Broad Market'}
function laValuePosition(value){if(typeof value!=='number'||!Number.isFinite(value))return null;const scaled=fsfflLeagueStructureState.valueLensMode==='difference'?(value+1)*50:value*100;return Math.max(0,Math.min(100,scaled))}
function laStateGroups(){const groups={contender:[],competitive:[],developing:[],rebuilding:[],unknown:[]};fsfflLeagueStructureState.views.forEach(view=>{const key=view?.utility?.calculated_competitive_state||'unknown';(groups[key]||groups.unknown).push(view)});return groups}
function laConsumeDeepLinkIntent(){
  const intent=typeof window.fsfflConsumeDeepLinkIntent==='function'?window.fsfflConsumeDeepLinkIntent('league_comparison'):null;
  if(!intent)return;
  const teamId=intent.teamId||fsfflLeagueStructureState.managedTeamId||null;
  fsfflLeagueStructureState.focusTeamId=teamId;
  fsfflLeagueStructureState.focusMetric=intent.metric||null;
  fsfflLeagueStructureState.focusPlayerId=intent.playerId||null;
  if(intent.section==='positions'||intent.position){
    fsfflLeagueStructureState.activeTab='positions';
    if(teamId&&intent.position)fsfflLeagueStructureState.selectedRoom={teamId,position:intent.position};
  }else{
    fsfflLeagueStructureState.activeTab='overview';
    fsfflLeagueStructureState.selectedRoom=null;
  }
}
function laApplyDeepLinkFocus(){
  const panel=leagueComparisonPanel();if(!panel)return;
  const teamId=fsfflLeagueStructureState.focusTeamId,metric=fsfflLeagueStructureState.focusMetric,playerId=fsfflLeagueStructureState.focusPlayerId;
  panel.querySelectorAll('.atlas-deep-link-focus').forEach(node=>node.classList.remove('atlas-deep-link-focus'));
  if(fsfflLeagueStructureState.activeTab==='overview'&&teamId){
    const row=panel.querySelector('[data-race-team="'+CSS.escape(teamId)+'"]');if(row)row.classList.add('atlas-deep-link-focus');
    if(metric){
      const header=panel.querySelector('[data-race-metric="'+CSS.escape(metric)+'"]');if(header)header.classList.add('atlas-deep-link-focus');
      const cell=panel.querySelector('[data-race-team="'+CSS.escape(teamId)+'"] [data-race-metric="'+CSS.escape(metric)+'"]');
      if(cell){
        cell.classList.add('atlas-deep-link-focus');
        const wrap=panel.querySelector('.atlas-race-table-wrap');
        if(wrap){const fixed=152;wrap.scrollLeft=Math.max(0,cell.offsetLeft-fixed-16);wrap.dispatchEvent(new Event('scroll'))}
      }
    }
    row?.scrollIntoView({block:'center',inline:'nearest'});
  }
  if(fsfflLeagueStructureState.activeTab==='positions'){
    const drawer=panel.querySelector('.atlas-drawer');if(drawer)drawer.scrollIntoView({block:'nearest'});
    if(playerId){const player=panel.querySelector('[data-player-intelligence-id="'+CSS.escape(playerId)+'"]');if(player){player.classList.add('atlas-deep-link-focus');player.scrollIntoView({block:'nearest'})}}
  }
}

function laPrimaryTakeaway(){
  const managed=laManaged(),groups=laStateGroups();
  if(managed){
    const strengths=laCurrentFixedStrengths(managed.team_id);
    const strongest=[...strengths].sort((a,b)=>a.league_rank-b.league_rank)[0],weakest=[...strengths].sort((a,b)=>b.league_rank-a.league_rank)[0];
    if(strongest&&weakest)return '<strong>'+laEsc(managed.display_name)+' is '+laEsc(laState(managed?.utility?.calculated_competitive_state).toLowerCase())+', strongest at '+laEsc(strongest.slot)+' (#'+strongest.league_rank+') and most exposed at '+laEsc(weakest.slot)+' (#'+weakest.league_rank+').</strong><span>'+groups.contender.length+' contender'+(groups.contender.length===1?'':'s')+' · '+groups.rebuilding.length+' rebuilding team'+(groups.rebuilding.length===1?'':'s')+'. Scan the maps below before opening exact evidence.</span>';
  }
  return '<strong>'+groups.contender.length+' contender'+(groups.contender.length===1?'':'s')+' and '+groups.rebuilding.length+' rebuilding team'+(groups.rebuilding.length===1?'':'s')+'.</strong><span>Position, value, age, picks and fragility stay in separate governed lanes instead of one power score.</span>';
}

function laPositionCell(view,position){
  const dynasty=fsfflLeagueStructureState.positionLens!=='current',row=dynasty?laDynastyRoom(view.team_id,position):laCurrentStrength(view.team_id,position);
  const threeYear=fsfflLeagueStructureState.positionLens==='three-year',evidenceLabel=threeYear?'3-Year Intrinsic':'Holistic career-forward',roomStatus=threeYear?fsfflLeagueStructureState.threeYearStatus:fsfflLeagueStructureState.dynastyRoomStatus;
  if(!row){
    if(dynasty)return '<button type="button" class="league-edge-cell missing" disabled title="'+evidenceLabel+' evidence is '+laEsc(roomStatus)+'">—</button>';
    const slot=laCurrentSlotDefinition(position);return '<button type="button" class="league-edge-cell missing" disabled title="'+laEsc(slot?.reason||'Governed Current slot evidence is unavailable')+'">—</button>'
  }
  if(dynasty){
    if(!row.evidence_complete||typeof row.league_rank!=='number')return '<button type="button" class="league-edge-cell missing" disabled title="'+evidenceLabel+' evidence is incomplete for this league position room">—</button>';
    const mode=fsfflLeagueStructureState.positionLensMode||'rank',value=mode==='strength'?row.strength_index:row.league_rank,display=mode==='strength'?(typeof value==='number'?laNum(value,0):'—'):'#'+row.league_rank,label=mode==='strength'?(typeof value==='number'?'strength index '+laNum(value,0):'league-average index unavailable'):'rank #'+row.league_rank+' of '+row.team_count;
    const peerRooms=((fsfflLeagueStructureState.positionLens==='three-year'?fsfflLeagueStructureState.threeYearRooms:fsfflLeagueStructureState.dynastyRooms)?.rooms||[]).filter(item=>item.position===position),higher=peerRooms.filter(item=>typeof item.room_raw==='number'&&item.room_raw>row.room_raw).length,tied=peerRooms.filter(item=>item.room_raw===row.room_raw).length,meanRank=higher+(tied+1)/2,share=(meanRank-1)/Math.max(1,row.team_count-1),band=share<=.2?'elite':share<=.42?'strong':share<=.7?'neutral':'weak';
    return '<button type="button" class="league-edge-cell '+band+'" data-room-team="'+laEsc(view.team_id)+'" data-room-position="'+laEsc(position)+'" aria-label="'+laEsc(view.display_name)+' '+laEsc(position)+' '+laEsc(label)+'; open team-position detail" title="'+laEsc(label)+'"><b>'+display+'</b></button>';
  }
  const rank=row.status==='ready'&&typeof row.league_rank==='number'?row.league_rank:null;
  if(rank===null){const reason=row.reason||laCurrentSlotDefinition(position)?.reason||'Governed Current slot evidence is unavailable';return '<button type="button" class="league-edge-cell missing" disabled title="'+laEsc(reason)+'">—</button>'}
  const count=row.team_count||fsfflLeagueStructureState.views.length,share=(rank-1)/Math.max(1,count-1),band=share<=.2?'elite':share<=.42?'strong':share<=.7?'neutral':'weak';
  const mode=fsfflLeagueStructureState.positionLensMode||'rank',index=row.strength_index,display=mode==='strength'?laNum(index,0):'#'+rank;
  const label=mode==='strength'?'strength index '+laNum(index,0):'rank #'+rank+' of '+count;
  const secondary='strength index '+laNum(index,0);
  return '<button type="button" class="league-edge-cell '+band+'" data-room-team="'+laEsc(view.team_id)+'" data-room-position="'+laEsc(position)+'" aria-label="'+laEsc(view.display_name)+' '+laEsc(position)+' '+laEsc(label)+'; open team-slot detail" title="'+laEsc(position)+' rank #'+rank+' of '+count+'; '+laEsc(secondary)+'"><b>'+display+'</b></button>';
}
function laPositionMatrix(){
  const mode=fsfflLeagueStructureState.positionLensMode||'rank',dynasty=fsfflLeagueStructureState.positionLens!=='current',canonicalCurrent=['QB','RB','WR','TE','FLEX','SUPERFLEX','K','DST'],positions=dynasty?['QB','RB','WR','TE']:[...laCurrentSlotOrder()].sort((a,b)=>{const ai=canonicalCurrent.indexOf(a),bi=canonicalCurrent.indexOf(b);return(ai<0?99:ai)-(bi<0?99:bi)}),views=[...fsfflLeagueStructureState.views].sort((a,b)=>{if(a.team_id===fsfflLeagueStructureState.managedTeamId)return-1;if(b.team_id===fsfflLeagueStructureState.managedTeamId)return 1;return a.display_name.localeCompare(b.display_name)});
  const franchiseWidth=104,positionWidth=64,columnCount=Math.max(1,positions.length),gridWidth=franchiseWidth+columnCount*positionWidth,gridStyle=(document.documentElement?.classList?.contains('fsffl-experience')?'--atlas-position-cols:'+columnCount:'grid-template-columns:'+franchiseWidth+'px repeat('+columnCount+','+positionWidth+'px)!important;width:'+gridWidth+'px!important;min-width:'+gridWidth+'px!important');
  const rows=views.map(view=>'<div class="league-edge-row '+(view.team_id===fsfflLeagueStructureState.managedTeamId?'managed':'')+'" style="'+gridStyle+'"><span class="league-edge-team"><strong>'+laEsc(view.display_name)+'</strong>'+(view.team_id===fsfflLeagueStructureState.managedTeamId?'<small>Your team</small>':'')+'</span>'+positions.map(position=>laPositionCell(view,position)).join('')+'</div>').join('');
  const header='<div class="league-edge-row header" style="'+gridStyle+'"><span>Franchise</span>'+positions.map(position=>'<span class="league-edge-position-header" aria-label="'+laEsc(position)+'">'+laEsc(position==='SUPERFLEX'?'SF':position)+'</span>').join('')+'</div>';
  const displayModes='<button type="button" data-position-lens="rank" class="'+(mode==='rank'?'active':'')+'">Rank</button><button type="button" data-position-lens="strength" class="'+(mode==='strength'?'active':'')+'">Strength Index</button>';
  const current=laCurrentContract(),week=typeof current?.completed_through_week==='number'?' through Week '+current.completed_through_week:'',terminal=current?.evidence_basis==='completed_actuals_only',basis=current?.evidence_basis==='preseason_remaining_prior'?'prior-based estimate for remaining games':(current?.players||[]).some(row=>/prior/i.test(row.ros_basis||''))?'remaining forecasts including labeled prior-based estimates':'published rest-of-season forecast';
  const threeYear=fsfflLeagueStructureState.positionLens==='three-year';
  const roomStatus=threeYear?(fsfflLeagueStructureState.threeYearStatus==='ready'?'3-Year Intrinsic room rank.':fsfflLeagueStructureState.threeYearStatus==='incomplete'?'3-Year Intrinsic coverage is incomplete. Each position is ranked once all its team rooms are complete.':fsfflLeagueStructureState.threeYearStatus==='loading'?'Loading 3-Year Intrinsic room values…':'3-Year Intrinsic room ranking is unavailable for this State.'):dynasty?(fsfflLeagueStructureState.dynastyRoomStatus==='loading'?'Loading Dynasty room values…':fsfflLeagueStructureState.dynastyRoomStatus==='building'?'Long-Term evidence is building…':fsfflLeagueStructureState.dynastyRoomStatus==='unavailable'?'Dynasty room ranking is unavailable for this State.':fsfflLeagueStructureState.dynastyRoomStatus==='stale'?'Dynasty room values are not loaded for this last-good State.':fsfflLeagueStructureState.dynastyRoomStatus==='last-good'?'Last-good Dynasty room rank while current intelligence rebuilds.':fsfflLeagueStructureState.dynastyRoomStatus==='incomplete'?'Career Intrinsic coverage is incomplete for league rosters. '+laEsc(laDynastyCoverageSummary())+'. Each position is ranked once all its team rooms are complete.':fsfflLeagueStructureState.dynastyRoomStatus==='last-good-incomplete'?'Last-good Dynasty data has incomplete Career Intrinsic coverage. '+laEsc(laDynastyCoverageSummary())+'. Each position is ranked once all its team rooms are complete.':'Career-forward room rank.'):(current?((terminal?'Current = completed regular-season actuals'+week+'; no ROS games remain.':'Current = finalized actuals'+week+' + '+basis+';')+' Strength is attributed to configured lineup slots. FLEX/SF stay separate from fixed positions.'+(current.status==='partial'?' Some configured slots lack supported authority.':'')):'Current completed-actuals + ROS evidence is unavailable.');
  const controls='<div class="league-position-lens-wrap"><div class="league-position-lens-row"><div class="league-position-lens" role="group" aria-label="Position outlook"><button type="button" data-position-view="current" class="'+(!dynasty?'active':'')+'">Current</button><button type="button" data-position-view="three-year" class="'+(threeYear?'active':'')+'">3-Year</button><button type="button" data-position-view="dynasty" class="'+(fsfflLeagueStructureState.positionLens==='dynasty'?'active':'')+'">Career</button></div><div class="league-position-lens" role="group" aria-label="Position map display">'+displayModes+'</div></div></div>';
  const notice=dynasty?(!['ready'].includes(threeYear?fsfflLeagueStructureState.threeYearStatus:fsfflLeagueStructureState.dynastyRoomStatus)?roomStatus:''):(!current||current.status==='partial'?'Some position rankings are unavailable.':'');
  const key='<ul class="atlas-heat-key" aria-label="Position rank color key">'+[['elite','Top tier'],['strong','Strong'],['neutral','Middle'],['weak','Lower tier'],['missing','Unavailable']].map(([tone,label])=>'<li><i class="'+tone+'" aria-hidden="true"></i>'+label+'</li>').join('')+'</ul>';
  return '<section class="league-section league-position-section"><div class="league-section-heading league-map-heading"><div><p class="eyebrow">Positions</p><h3>Position heat map</h3></div>'+controls+'</div>'+key+
    '<div class="league-edge-matrix league-edge-map">'+header+rows+'</div>'+(notice?'<p class="league-position-lens-note" role="status" aria-live="polite">'+notice+'</p>':'')+'</section>';
}
function laValueDot(row){
  const value=laValueModeValue(row),left=laValuePosition(value);if(left==null)return'';
  const detail=fsfflLeagueStructureState.valueLensMode==='difference'?'Intrinsic − Market '+(value>=0?'+':'')+Math.round(value*100)+' pts':laValueModeLabel()+' '+Math.round(value*100)+'th percentile';
  return '<button type="button" data-player-intelligence-id="'+laEsc(row.player_id)+'" class="league-value-dot pos-'+laEsc(String(row.position||'na').toLowerCase())+'" style="left:'+left.toFixed(1)+'%" title="'+laEsc(row.full_name)+' · '+laEsc(row.position)+' · '+laEsc(detail)+'"></button>';
}
function laValuePlayerDetail(row){
  const market=row.broad_market_value_index,intrinsic=row.intrinsic_value_index,gap=row.percentile_gap;
  const gapLabel=typeof gap==='number'&&Number.isFinite(gap)?(gap>=0?'+':'')+laNum(100*gap,1)+' pct pts':'—';
  return '<button type="button" class="league-value-player" data-player-intelligence-id="'+laEsc(row.player_id)+'"><div><strong>'+laEsc(row.full_name)+'</strong><small>'+laEsc(row.position)+(typeof row.age_years==='number'?' · age '+laNum(row.age_years,1):'')+'</small></div><span><b>'+laValueIndex(market)+'</b><small>Market</small></span><span><b>'+laValueIndex(intrinsic)+(row.intrinsic_index_overflow?'+':'')+'</b><small>Intrinsic</small></span><span><b>'+gapLabel+'</b><small>Percentile gap</small></span></button>';
}
function laValueDetail(teamId){
  const view=fsfflLeagueStructureState.views.find(item=>item.team_id===teamId);if(!view)return'';
  const rows=laValuePlayers(teamId).sort((a,b)=>String(a.position).localeCompare(String(b.position))||String(a.full_name).localeCompare(String(b.full_name)));
  return '<div class="league-value-detail"><div class="league-value-detail-heading"><strong>'+laEsc(view.display_name)+'</strong><small>Governed 0–10,000 Value Index · player-level only</small></div><div class="league-value-player-grid">'+(rows.map(laValuePlayerDetail).join('')||'<p>No rostered value-lens evidence is available for this team.</p>')+'</div></div>';
}
function laPairedValuePercentile(value){
  return Number.isFinite(value)&&value>=0&&value<=1?Math.round(value*100):null;
}
function laPairedValueRows(teamId){
  const rows=laValuePlayers(teamId).slice().sort((a,b)=>String(a.position).localeCompare(String(b.position))||String(a.full_name).localeCompare(String(b.full_name)));
  if(!rows.length)return '<p>No rostered player value evidence is available for the selected team.</p>';
  const point=(v,lane)=>v===null?'':'<i class="atlas-value-pair-point '+lane+'" style="left:'+v+'%"></i>';
  return '<p class="atlas-pair-caption">Player percentiles (0–100). A dash means that lens is unavailable.</p>'+
    '<table class="atlas-value-pairs"><thead><tr><th scope="col">Player</th><th scope="col"><i class="atlas-value-key market"></i>Broad Market</th><th scope="col"><i class="atlas-value-key intrinsic"></i>3-Year Intrinsic</th></tr></thead><tbody>'+
    rows.map(r=>{
      const market=laPairedValuePercentile(r.broad_market_percentile),intrinsic=laPairedValuePercentile(r.intrinsic_percentile);
      const plot='<span class="atlas-value-pair-track" aria-hidden="true">'+point(market,'market')+point(intrinsic,'intrinsic')+'</span>';
      return '<tr><th scope="row"><button type="button" class="atlas-value-profile" data-player-intelligence-id="'+laEsc(r.player_id)+'">'+
        '<strong>'+laEsc(r.full_name)+'</strong><small>'+laEsc(r.position)+'</small></button>'+plot+'</th>'+
        '<td>'+laEsc(market??'—')+'</td><td>'+laEsc(intrinsic??'—')+'</td></tr>';
    }).join('')+'</tbody></table>';
}
function laAtlasValueCards(teamId,teamName,controls,teamChooser,payload){
  const rows=laValuePlayers(teamId).slice().sort((a,b)=>String(a.full_name).localeCompare(String(b.full_name)));
  const scope=laAtlasScope(),saved=fsfflLeagueStructureState.editionValuePlayer;
  const hasValue=r=>[r.broad_market_percentile,r.intrinsic_percentile].some(v=>laPairedValuePercentile(v)!==null);
  const player=(saved?.scope===scope&&saved?.teamId===teamId&&rows.find(r=>String(r.player_id)===saved.id))||rows.find(r=>laPairedValuePercentile(r.broad_market_percentile)!==null&&laPairedValuePercentile(r.intrinsic_percentile)!==null)||rows.find(hasValue)||rows[0];
  const value=(label,raw,lane)=>{
    const v=laPairedValuePercentile(raw);
    return '<div class="nx-value-line '+lane+'"><div><span>'+laEsc(label)+'</span><strong>'+(v===null?'Unavailable':v+' / 100')+
      '</strong></div><span class="nx-value-track" aria-hidden="true">'+(v===null?'':'<i style="width:'+v+'%"></i>')+'</span></div>';
  };
  const chooser=player?'<label class="field-role nx-value-player"><span>Player</span><select data-atlas-value-player>'+
    rows.map(r=>'<option value="'+laEsc(r.player_id)+'"'+(r===player?' selected':'')+'>'+laEsc(r.full_name)+(r.position?' · '+laEsc(r.position):'')+'</option>').join('')+'</select></label>':'';
  const paired=rows.filter(r=>laPairedValuePercentile(r.broad_market_percentile)!==null&&laPairedValuePercentile(r.intrinsic_percentile)!==null).length;
  const rosterOpen=Boolean(leagueComparisonPanel()?.querySelector('.nx-value-roster')?.open);
  const career=player?.career_intrinsic_index;
  const careerValue=typeof career==='number'&&Number.isFinite(career)?laValueIndex(career)+(player.career_index_overflow?'+':''):'Unavailable';
  const plots=player?value('Broad Market percentile',player.broad_market_percentile,'market')+value('3-Year Intrinsic percentile',player.intrinsic_percentile,'intrinsic')+
    '<div class="nx-value-line"><div><span>Career Intrinsic <small>· 0–10,000 index</small></span><strong>'+careerValue+'</strong></div></div>':
    '<p>No rostered player value evidence is available for this franchise.</p>';
  return '<section class="league-section league-value-section nx-atlas-value-reference">'+
    '<article class="ed-paper nx-value-feature"><small>Franchise comparison · player values</small><h3>'+laEsc(teamName)+'</h3>'+
    '<div class="league-value-modes" role="group" aria-label="League value lens">'+controls+'</div>'+
    '<div class="nx-value-selectors">'+teamChooser+chooser+'</div>'+plots+
    '<details class="nx-value-roster"'+(rosterOpen?' open':'')+'><summary>Inspect roster and coverage <span>'+paired+' of '+rows.length+' paired</span></summary>'+
    '<p>Broad Market '+laEsc(payload?.broad_market?.status||'unavailable')+' · 3-Year Intrinsic '+laEsc(payload?.fsffl_intrinsic?.status||'unavailable')+'</p>'+laPairedValueRows(teamId)+'</details>'+
    (player?'<button type="button" class="nx-value-inspect" data-player-intelligence-id="'+laEsc(player.player_id)+'">Inspect '+laEsc(player.full_name)+'’s values <span aria-hidden="true">›</span></button>':'')+'</article></section>';
}
function laValueLensSection(){
  const payload=fsfflLeagueStructureState.valueLenses,views=fsfflLeagueStructureState.views;
  if(!payload&&fsfflLeagueStructureState.valueStatus==='loading')return '<section class="league-section league-value-section"><div class="league-section-heading"><div><p class="eyebrow">Value lenses</p><h3>Broad Market vs 3-Year Intrinsic</h3></div><small>Governed value lenses are loading independently. League structure remains usable.</small></div><div class="atlas-loading"><i></i><span>Preparing player-level Market / Intrinsic evidence…</span></div></section>';if(!payload)return '<section class="league-section league-value-section"><div class="league-section-heading"><div><p class="eyebrow">Value lenses</p><h3>Broad Market vs 3-Year Intrinsic</h3></div><small>Unavailable from the current runtime. Other Atlas surfaces remain independently usable.</small></div></section>';
  const edition=window.fsfflStudioEnabled;
  const mode=edition?(fsfflLeagueStructureState.editionValueMode||'compare'):fsfflLeagueStructureState.valueLensMode;
  const selected=views.find(v=>v.team_id===fsfflLeagueStructureState.selectedValueTeamId)?.team_id||
    views.find(v=>v.team_id===fsfflLeagueStructureState.managedTeamId)?.team_id||views[0]?.team_id||null;
  fsfflLeagueStructureState.selectedValueTeamId=selected;
  const modes=[['market','Broad Market'],['intrinsic','3-Year Intrinsic'],['difference','Difference']];
  const controls=(edition?[['compare','Paired'],['market','Broad Market'],['intrinsic','3-Year Intrinsic'],['difference','Difference']]:modes).map(([id,label])=>
    '<button type="button" data-value-mode="'+id+'" class="'+(mode===id?'active':'')+'" aria-pressed="'+(mode===id)+'">'+label+'</button>').join('');
  const selector=edition?'<label class="field-role atlas-value-focus">Franchise<select data-atlas-value-focus>'+
    views.map(view=>'<option value="'+laEsc(view.team_id)+'" '+(view.team_id===selected?'selected':'')+'>'+laEsc(view.display_name)+'</option>').join('')+'</select></label>':'';
  if(edition&&mode==='compare')return laAtlasValueCards(selected,views.find(view=>view.team_id===selected)?.display_name||'Franchise',controls,selector,payload);
  const axis=mode==='difference'?['Market higher','Even','Intrinsic higher']:['0','50','100'];
  const detail=()=> '<div class="league-value-axis"><span>'+axis[0]+'</span><span>'+axis[1]+'</span><span>'+axis[2]+'</span></div><div class="league-value-grid">'+views.map(view=>{const players=laValuePlayers(view.team_id),covered=players.filter(row=>laValueModeValue(row)!=null).length;return '<div class="league-value-row '+(view.team_id===selected?'selected ':'')+(view.team_id===fsfflLeagueStructureState.managedTeamId?'managed':'')+'"><button type="button" class="league-value-team-select" data-value-team="'+laEsc(view.team_id)+'"><span class="league-value-team"><strong>'+laEsc(view.display_name)+'</strong><small>'+covered+'/'+players.length+' covered</small></span></button><span class="league-value-strip">'+players.map(laValueDot).join('')+'</span></div>'}).join('')+'</div>'+laValueDetail(selected);
  return '<section class="league-section league-value-section"><div class="league-section-heading"><div><p class="eyebrow">Player value map</p><h3>'+
    (edition?'Market vs. Intrinsic':'Where do market price and FSFFL football economics disagree?')+'</h3></div>'+
    '<small>'+(edition?'Compare the two player-value lenses without combining them into a team score.':
    'Broad Market + 3-Year Intrinsic remain separate player-level lenses. No team Market total, team Intrinsic total, League Market Value, or buy/sell command.')+'</small></div>'+
    '<div class="league-value-toolbar"><div class="league-value-modes" role="group" aria-label="League value lens">'+controls+'</div>'+
    '<span>Market '+laEsc(payload?.broad_market?.status||'unavailable')+' · Intrinsic '+laEsc(payload?.fsffl_intrinsic?.status||'unavailable')+'</span></div>'+
    selector+(mode==='compare'?laPairedValueRows(selected):detail())+'</section>';
}
function laPressurePoint(){
  const managed=laManaged();if(!managed)return'';
  const strengths=laCurrentFixedStrengths(managed.team_id).sort((a,b)=>b.league_rank-a.league_rank),weak=strengths[0];
  if(!weak)return'';
  const suppliers=fsfflLeagueStructureState.views.map(view=>({view,strength:laCurrentStrength(view.team_id,weak.slot)})).filter(row=>row.view.team_id!==managed.team_id&&row.strength?.status==='ready'&&typeof row.strength.league_rank==='number').sort((a,b)=>a.strength.league_rank-b.strength.league_rank).slice(0,3);
  return '<section class="league-pressure"><div><p class="eyebrow">Your clearest pressure point</p><h3>'+laEsc(weak.slot)+' is '+laEsc(managed.display_name)+"'s weakest league-relative fixed slot</h3><p>#"+weak.league_rank+' of '+weak.team_count+' on completed-actuals + ROS optimized starter production. FLEX/SUPERFLEX contribution is ranked separately and does not move into this fixed slot. The teams at right show current supply; they are not trade recommendations.</p></div><div class="league-supply-list">'+suppliers.map(row=>'<span class="league-supply-team"><b>#'+row.strength.league_rank+' '+laEsc(weak.slot)+'</b><strong>'+laEsc(row.view.display_name)+'</strong><small>'+laNum(row.strength.strength_index,0)+' index</small></span>').join('')+'</div><button type="button" class="secondary-button" id="league-open-market">Investigate in Market</button></section>';
}
function laLandscapeRows(mode,yMode){
  const atlas=laAtlas(),map=atlas?.pick_map,teams=fsfflLeagueStructureState.views;
  const future=[...new Set((map?.seasons||[]).filter(y=>Number.isInteger(y)))].slice(0,3);
  const labels={capital:'First-Round Picks',age:'Average roster age',points:'Points scored',against:'Points allowed',maxpf:'Max PF',playoffs:'Playoff odds',bye:'Bye odds',title:'Title odds',finish:'Expected finish'};
  const yLabels={expected:'Expected wins',actual:'Wins'};
  yMode=yMode==='actual'?'actual':'expected';
  // Older publications omitted the coverage flag. Count a known zero only when every
  // franchise's original first can be located once in each displayed draft.
  const originalFirsts=new Set();
  let observed=0;
  for(const team of map?.teams||[])for(const right of team.owned||[]){
    if(right.round===1&&future.includes(right.season)&&right.owner_team_id===team.team_id){
      originalFirsts.add(right.season+'/'+right.original_team_id);observed++;
    }
  }
  const completeField=teams.length>0&&observed===teams.length*future.length&&
    teams.every(t=>future.every(year=>originalFirsts.has(year+'/'+t.team_id)));
  const capability=Boolean(future.length&&map?.rounds?.includes(1)&&
    (map.complete_ownership===true||map.complete_ownership==null&&completeField));
  if(!mode||mode==='capital'&&!capability)mode=capability?'capital':'points';
  const simulationsUsable=atlas?.simulation?.status==null||atlas.simulation.status==='ready';
  const sims=new Map((simulationsUsable?atlas?.simulation?.teams||[]:[]).map(t=>[t.team_id,t]));
  const picks=new Map((map?.teams||[]).map(t=>[t.team_id,t]));
  const scores=new Map((atlas?.standings||[]).map(t=>[t.team_id,t]));
  const measures=teams.map(t=>{
    const sim=sims.get(t.team_id),inventory=picks.get(t.team_id);
    const count=Array.isArray(inventory?.owned)&&capability?inventory.owned.filter(r=>r.round===1&&future.includes(r.season)).length:null;
    const age=t.players?.length&&t.known_age_count===t.players.length?t.roster_average_age:null;
    const standing=scores.get(t.team_id),odds=k=>{const v=laRaceProbability(sim,k);return Number.isFinite(v)?v*100:null;};
    const x={capital:count,age,points:standing?.points_for,against:standing?.points_against,maxpf:standing?.max_points_for,
      playoffs:odds('playoff_probability'),bye:odds('bye_probability'),title:odds('championship_probability'),
      finish:sim?.expected_finish}[mode];
    return {id:t.team_id,name:t.display_name,x,wins:yMode==='actual'?standing?.wins:sim?.expected_wins,playoffs:laRaceProbability(sim,'playoff_probability')};
  });
  const rows=measures.filter(r=>Number.isFinite(r.x)&&Number.isFinite(r.wins));
  return {mode,yMode,labels,yLabels,rows,measures,capability,future};
}
function laFranchisePlot(defaultMode){
  const m=window.fsfflMobile,scope=laAtlasScope(),saved=fsfflLeagueStructureState.plot;
  const choice=saved?.scope===scope&&saved.page===defaultMode?saved:{};
  const {mode,yMode,labels,yLabels,rows,measures,capability,future}=laLandscapeRows(choice.mode||defaultMode,choice.yMode);
  const franchises=fsfflLeagueStructureState.views;
  const requested=choice.id||fsfflLeagueStructureState.managedTeamId;
  const selected=franchises.find(t=>t.team_id===requested)||franchises[0];
  const point=selected&&rows.find(r=>r.id===selected.team_id);
  const selectedMeasures=selected&&measures.find(r=>r.id===selected.team_id);
  const partial=rows.length<franchises.length;
  const pick=(attr,label,options,chosen)=>'<label class="atlas-compact-control"><span>'+label+'</span><select data-'+attr+'>'+options.map(([key,name])=>'<option value="'+key+'" '+(key===chosen?'selected':'')+'>'+name+'</option>').join('')+'</select></label>';
  const controls='<div class="atlas-map-controls">'+pick('map-wins','Plot',Object.entries(yLabels),yMode)+pick('map-mode','Against',Object.entries(labels).filter(([key])=>key!=='capital'||capability),mode)+'</div>';
  const oddsAxis=['playoffs','bye','title'].includes(mode);
  const fmtX=v=>oddsAxis?laRaceOdds(v/100):Number.isFinite(v)?m.fmt(v,mode==='capital'?0:1):'—';
  const tickX=v=>oddsAxis?m.fmt(v,Number.isInteger(v)?0:1)+'%':fmtX(v);
  const grouped=new Map();
  for(const r of rows){const key=r.x+'/'+r.wins;if(!grouped.has(key))grouped.set(key,[]);grouped.get(key).push(r);}
  const groups=[...grouped.values()].sort((a,b)=>Number(a.includes(point))-Number(b.includes(point)));
  const title='The league landscape';
  const extent=values=>{if(!values.length)return [0,1];const low=Math.floor(Math.min(...values)),high=Math.ceil(Math.max(...values));return [Math.max(0,low-1),Math.max(low+1,high+1)];};
  const [xmin,paddedXmax]=extent(rows.map(r=>r.x)),[ymin,ymax]=extent(rows.map(r=>r.wins));
  const xmax=oddsAxis?Math.min(100,paddedXmax):paddedXmax;
  const x=n=>35+277*(n-xmin)/(xmax-xmin),y=n=>234-208*(n-ymin)/(ymax-ymin);
  const ticks=(lo,hi)=>[lo,(lo+hi)/2,hi];
  const median=values=>{const ordered=[...values].sort((a,b)=>a-b),i=Math.floor(ordered.length/2);return (ordered[i]+ordered[Math.floor((ordered.length-1)/2)])/2;};
  const cutX=rows.length?median(rows.map(r=>r.x)):null,cutY=rows.length?median(rows.map(r=>r.wins)):null;
  const quadrants=mode==='capital'&&rows.length?'<rect x="35" y="26" width="'+(x(cutX)-35)+'" height="'+(y(cutY)-26)+'" fill="#f9f3e2"/>'+
    '<rect x="'+x(cutX)+'" y="26" width="'+(312-x(cutX))+'" height="'+(y(cutY)-26)+'" fill="#e2f2e8"/>'+
    '<rect x="35" y="'+y(cutY)+'" width="'+(x(cutX)-35)+'" height="'+(234-y(cutY))+'" fill="#eaf2f8"/>'+
    '<rect x="'+x(cutX)+'" y="'+y(cutY)+'" width="'+(312-x(cutX))+'" height="'+(234-y(cutY))+'" fill="#deedf5"/>'+
    '<path d="M35 '+y(cutY)+'H312M'+x(cutX)+' 26V234" class="atlas-map-median"/>':'';
  
  const selectedLabel=point?(()=>{const cx=x(point.x),cy=y(point.wins),side=cx>195?-1:1,up=cy>48;const lx=cx+side*13,ly=cy+(up?-11:18);
    return '<line class="atlas-map-leader" x1="'+(cx+side*5)+'" y1="'+(cy+(up?-5:5))+'" x2="'+(lx-side*2)+'" y2="'+(ly-3)+'"/><text class="atlas-map-selected-label" x="'+lx+'" y="'+ly+'" text-anchor="'+(side<0?'end':'start')+'">'+m.esc(point.name.length>19?point.name.slice(0,18)+'…':point.name)+'</text>';})():'';
  const chart=rows.length?'<svg class="club-plot" viewBox="0 0 330 278" role="img" aria-label="'+title+'"><rect x="35" y="26" class="atlas-map-field" width="277" height="208" fill="#edf5f3"/>'+quadrants+
    ticks(ymin,ymax).map(t=>'<path d="M35 '+y(t)+'h277"/><text x="30" y="'+(y(t)+3)+'" text-anchor="end">'+m.fmt(t,1)+'</text>').join('')+
    ticks(xmin,xmax).map(t=>'<path d="M'+x(t)+' 26v208"/><text x="'+x(t)+'" y="249" text-anchor="middle">'+tickX(t)+'</text>').join('')+
    '<text x="35" y="15">'+yLabels[yMode]+'</text><text x="174" y="271" text-anchor="middle">'+labels[mode]+'</text>'+
    groups.map(group=>{const r=group[0],selected=group.includes(point),cx=x(r.x),cy=y(r.wins);
      return '<g '+(group.length===1?'data-map-team="'+m.esc(r.id)+'"':'data-map-group="'+m.esc(r.id)+'"')+' class="'+(selected?'selected':'')+'"><title>'+m.esc(group.map(t=>t.name).join(', '))+'</title><circle cx="'+cx+'" cy="'+cy+'" r="'+(group.length>1?9:selected?6:4)+'"/><circle class="hit" cx="'+cx+'" cy="'+cy+'" r="13"/>'+(group.length>1?'<text class="atlas-map-count" x="'+cx+'" y="'+(cy+3)+'" text-anchor="middle">'+group.length+'</text>':'')+'</g>';
    }).join('')+selectedLabel+'</svg>':'<p>No franchises have both measures in this snapshot.</p>';
  const groupChoice=groups.find(g=>g.length>1&&g[0].id===choice.group);
  const groupHTML=groupChoice?'<div class="atlas-map-group-chooser"><strong>'+groupChoice.length+' teams share this point</strong>'+groupChoice.map(t=>'<button type="button" data-map-team="'+m.esc(t.id)+'">'+m.esc(t.name)+'</button>').join('')+'</div>':'';
  const chartTable=rows.length?'<details class="mf-details atlas-plot-table"><summary>Compare all chart values</summary><table><thead><tr><th scope="col">Franchise</th><th scope="col">'+yLabels[yMode]+'</th><th scope="col">'+m.esc(labels[mode])+'</th></tr></thead><tbody>'+
    rows.map(row=>'<tr><th scope="row">'+m.esc(row.name)+'</th><td>'+m.fmt(row.wins,1)+'</td><td>'+m.esc(fmtX(row.x))+'</td></tr>').join('')+'</tbody></table></details>':'';
  const coverage=partial&&rows.length?'<p class="atlas-map-key">Showing '+rows.length+' of '+franchises.length+' franchises with both measures.</p>':'';
  const chooser=selected?'<label class="atlas-compact-control"><span>Find team</span><select data-map-club>'+
    franchises.map(t=>'<option value="'+m.esc(t.team_id)+'" '+(selected.team_id===t.team_id?'selected':'')+'>'+m.esc(t.display_name)+'</option>').join('')+
    '</select></label>':'';
  return '<section class="field-board club-map" data-map-page="'+m.esc(defaultMode)+'"><header><div><small>'+m.esc(mode==='capital'?future.join(' / '):'Current league snapshot')+'</small><h3>'+title+'</h3></div></header>' +controls+chart+groupHTML+coverage+
    (!capability?'<p class="atlas-map-key">First-round pick counts are unavailable in this snapshot.</p>':'')+
    (selected&&!point&&rows.length?'<p class="atlas-map-key">This franchise is not plotted because one of the measures is unavailable.</p>':'')+
    (selected?'<div class="atlas-map-focus"><small>Franchise in focus</small><h4 tabindex="-1">'+m.esc(selected.display_name)+'</h4>'+
    '<fsffl-franchise-profile hidden data-layout="atlas" data-team="'+laEsc(selected.team_id)+'" data-source-state="'+laEsc(laAtlas().league_state_id)+'" data-generation="'+laEsc(laAtlas().publication_generation_id)+'"></fsffl-franchise-profile>'+
    m.stats([[yLabels[yMode],m.fmt(selectedMeasures?.wins,yMode==='actual'?0:1)],[labels[mode],fmtX(selectedMeasures?.x)],...(mode==='playoffs'?[]:[['Playoffs',laRaceOdds(selectedMeasures?.playoffs)]])])+
    chooser+m.link('mf-owner-team',selected.team_id,'Scout this owner')+'</div>':'')+'</section>'+chartTable;
}
function laCapitalPickIntel(row){
  if(row.settled_slot){
    const value=row.slot_intrinsic;
    const numbers=value?'3-Year '+laNum(value.three_year)+' · Career '+laNum(value.career)+'<br>Preliminary Intrinsic · raw units':'Slot Intrinsic unavailable';
    return laEsc(row.position_label)+' · '+(row.position_status==='official'?'Official':'Settled')+'<br>'+numbers;
  }
  if(row.position_reason)return laEsc(row.position_reason);
  const projection=row.projected_slot||null,value=row.fsffl_intrinsic_pick_value||null,estimate=value?.origin_aware_estimate||value?.generic_fallback_estimate||null;const slot=projection&&typeof projection.expected_slot==='number'?'Expected slot '+projection.expected_slot.toFixed(1)+(typeof projection.median_slot==='number'?' · median '+projection.median_slot.toFixed(0):''):null;const bands=projection?'Early '+laProb(projection.early_probability)+' · Mid '+laProb(projection.mid_probability)+' · Late '+laProb(projection.late_probability):null;const intrinsic=estimate&&typeof estimate?.distribution?.mean==='number'?'3-Year Intrinsic '+laNum(estimate.distribution.mean,1):null;const authority=value?.origin_aware_estimate?'Team-of-origin value':value?.generic_fallback_estimate?'Generic class fallback':null;return [slot,bands,intrinsic,authority].filter(Boolean).join('<br>')}
function laCapitalOwnershipTable(rows,team,find,outgoing=false){
  const esc=window.fsfflMobile.esc;
  return '<table class="atlas-capital-trail-table"><thead><tr><th scope="col" aria-label="Round or selection">Pick</th><th scope="col" aria-label="Original owner">Original</th><th scope="col" aria-label="Current owner">Current</th><th scope="col">Status</th></tr></thead><tbody>'+
    rows.slice().sort((a,b)=>Number(a.round)-Number(b.round)).map(row=>{
      const origin=(typeof row.original_team_name==='string'&&row.original_team_name.trim())||find(row.original_team_id)?.team_name||(outgoing?team.team_name:null);
      const owner=(typeof row.owner_team_name==='string'&&row.owner_team_name.trim())||find(row.owner_team_id)?.team_name||(outgoing?null:team.team_name);
      const comparable=row.original_team_id!=null&&row.owner_team_id!=null;
      const [status,tone]=outgoing?['Traded away','traded']:row.status==='acquired'||(comparable&&String(row.original_team_id)!==String(row.owner_team_id))?['Acquired','acquired']:
        row.status==='retained'||row.status==='original'||(comparable&&String(row.original_team_id)===String(row.owner_team_id))?['Retained','retained']:['Unverified','unverified'];
      return '<tr><th scope="row">'+esc(row.settled_slot?row.round+'.'+String(row.settled_slot).padStart(2,'0'):row.round??'—')+'</th><td>'+esc(origin||'Unavailable')+'</td><td>'+esc(owner||'Unavailable')+'</td>'+
        '<td><span class="atlas-capital-status '+tone+'">'+status+'</span></td></tr>';
    }).join('')+'</tbody></table>';
}
function laCapitalEstimates(year,team,held,outgoing){
  const m=window.fsfflMobile;
  const ownedRecords=(held||[]).map(pick=>({pick,relation:'Held'}));
  const outgoingRecords=outgoing.map(pick=>({pick,relation:'Traded away'}));
  const estimates=[...ownedRecords,...outgoingRecords].sort((a,b)=>a.pick.round-b.pick.round).map(entry=>({...entry,intel:laCapitalPickIntel(entry.pick)})).filter(row=>row.intel);
  const expanded=Boolean(leagueComparisonPanel()?.querySelector('.atlas-capital-estimates')?.open);
  return '<details class="mf-details atlas-capital-estimates"'+(expanded?' open':'')+'><summary>Pick Value Estimates</summary>'+
    '<section aria-label="Pick value estimates for '+m.esc(team.team_name)+'"><h4>'+m.esc(year)+' · '+m.esc(team.team_name)+'</h4>'+
    '<p>A settled position follows league rules. Official positions come from the draft board. Intrinsic estimates can change even after the slot is known.</p>'+
    (estimates.length?'<ul>'+estimates.map(({pick,relation,intel})=>'<li><div><strong>Round '+m.esc(pick.round??'—')+'</strong><small>'+m.esc(relation)+
    (pick.original_team_name?' · originally '+m.esc(pick.original_team_name):'')+'</small></div><span>'+intel+'</span></li>').join('')+'</ul>':
    '<p>No pick value estimates are available for this team and draft in this snapshot.</p>')+
    '<button type="button" class="secondary-button" data-mf-owner-team="'+m.esc(team.team_id)+'">Scout this owner</button></section></details>';
}
function laRookieBoard(year,teams,selected){
  const picks=teams.flatMap(t=>(t.owned||[]).filter(p=>Number(p.season)===year));
  if(!picks.some(p=>p.settled_slot||['provisional','conflict'].includes(p.position_status)))return '';
  const rounds=[...new Set(picks.map(p=>p.round))].sort((a,b)=>a-b);
  const round=rounds.includes(fsfflLeagueStructureState.draftRound)?fsfflLeagueStructureState.draftRound:rounds[0];
  const entries=picks.filter(p=>p.round===round).sort((a,b)=>
    (a.settled_slot??Infinity)-(b.settled_slot??Infinity)||String(a.original_team_name).localeCompare(String(b.original_team_name)));
  const known=entries.filter(p=>p.settled_slot).length;
  const moved=entries.filter(p=>p.original_team_id!==p.owner_team_id).length;
  const tabs=rounds.map(r=>'<button type="button" data-draft-round="'+laEsc(r)+'" aria-pressed="'+(r===round)+'">Round '+laEsc(r)+'</button>').join('');
  const rows=entries.map(p=>{
    const yours=p.owner_team_id===selected.team_id;
    const traded=p.original_team_id!==p.owner_team_id;
    const slot=p.settled_slot?round+'.'+String(p.settled_slot).padStart(2,'0'):'—';
    const status={settled:'Settled',official:'Official',conflict:'Disputed',provisional:'Provisional'}[p.position_status]||'Open';
    const detail=traded?'From '+(p.original_team_name||'unknown origin'):'Own pick';
    return '<button type="button" data-pick-team="'+laEsc(p.owner_team_id)+'" class="rookie-entry'+(yours?' held':'')+'">'+
      '<b>'+laEsc(slot)+'</b><span>'+laEsc(p.owner_team_name)+'<small>'+laEsc(detail)+'</small></span>'+
      '<em class="'+(p.settled_slot?'known':'pending')+'">'+status+'</em></button>';
  }).join('');
  return '<section class="rookie-board" aria-label="'+year+' draft order"><header><small>Rookie draft · '+year+'</small>'+
    '<h3>'+known+' of '+entries.length+' positions known</h3><p>'+moved+' traded · Select a pick to see its current holder’s inventory.</p></header>'+
    '<div class="rookie-rounds" role="group" aria-label="Draft round">'+tabs+'</div><div class="rookie-entries">'+rows+'</div></section>';
}
function laGraphicCapital(){
  const m=window.fsfflMobile,atlas=laAtlas(),map=atlas?.pick_map;
  if(!map?.teams?.length||!map.seasons?.length)return m.section('Draft capital','<p>No season inventory was returned for this snapshot.</p>');
  const seasons=map.seasons.map(Number).filter(Number.isInteger);
  const chosenYear=Number(fsfflLeagueStructureState.pickYear);
  const year=seasons.includes(chosenYear)?chosenYear:seasons[0];
  if(!year)return m.section('Draft capital','<p>No season inventory was returned for this snapshot.</p>');
  fsfflLeagueStructureState.pickYear=year;
  const teams=map.teams,find=id=>id==null?null:teams.find(t=>String(t.team_id)===String(id));
  const selected=find(fsfflLeagueStructureState.selectedPickTeamId)||find(fsfflLeagueStructureState.managedTeamId)||teams[0];
  fsfflLeagueStructureState.selectedPickTeamId=selected.team_id;
  const owns=team=>Array.isArray(team.owned)?team.owned.filter(row=>Number(row.season)===year):null;
  const held=owns(selected);
  const stamp=String(atlas.as_of??'').match(/^\d{4}-\d{2}-\d{2}/)?.[0];
  const choose='<div class="atlas-capital-dock"><div><small>Draft capital</small><strong>'+m.esc(year)+' pick ownership</strong></div>'+
    '<label class="field-role"><span>Draft year</span><select data-capital-year>'+seasons.map(v=>'<option value="'+v+'" '+(v===year?'selected':'')+'>'+v+'</option>').join('')+'</select></label></div>';
  const outgoing=Array.isArray(selected.traded_away_original_picks)?selected.traded_away_original_picks.filter(row=>row&&Number(row.season)===year):[];
  const ownership=held?.length?laCapitalOwnershipTable(held,selected,find):
    '<p class="atlas-capital-empty">'+(held?'No picks shown for this draft.':'Ownership is unavailable for this draft.')+'</p>';
  const outgoingOpen=Boolean(leagueComparisonPanel()?.querySelector('.atlas-capital-more')?.open);
  const outgoingControl=outgoing.length?'<details class="mf-details atlas-capital-more atlas-capital-outgoing"'+(outgoingOpen?' open':'')+'>'+
    '<summary><span>Traded Away</span><span class="atlas-capital-outgoing-count">'+outgoing.length+
    (map.complete_ownership===true?' traded away':' outgoing shown')+'</span></summary><section aria-label="'+m.esc(year)+' outgoing picks">'+
    '<h4>'+m.esc(year)+' outgoing picks</h4>'+laCapitalOwnershipTable(outgoing,selected,find,true)+'</section></details>':'';
  const focus='<section class="field-board atlas-capital-focus" id="atlas-capital-ownership" aria-labelledby="atlas-capital-team"><small>Ownership trail</small>'+
    '<h3 id="atlas-capital-team" tabindex="-1">'+m.esc(selected.team_name)+'</h3>'+
    '<p class="atlas-capital-source">League snapshot'+(stamp?' · '+m.esc(stamp):'')+' · '+(held?held.length+' '+(held.length===1?'pick':'picks')+' shown':'Counts unavailable')+'</p>'+ownership+'</section>';
  const ledger='<section class="field-board capital-ledger" aria-labelledby="atlas-capital-league"><header><div><small>League inventory</small><h3 id="atlas-capital-league">Pick ownership ledger</h3></div></header>'+
    '<p>Select a franchise to see its ownership trail.</p>'+
    '<div class="atlas-capital-head" aria-hidden="true"><span>Franchise</span><span>Rounds</span><span>Picks</span></div>'+
    teams.map(t=>{const owned=owns(t);return '<button type="button" class="rights-team" aria-pressed="'+(t===selected)+'" aria-controls="atlas-capital-ownership" data-pick-team="'+m.esc(t.team_id)+'"><b>'+m.esc(t.team_name)+'</b><span>'+
    ((owned||[]).slice().sort((a,b)=>a.round-b.round).map(r=>'<i class="round-'+m.esc(r.round)+'">'+m.esc(r.round)+'</i>').join('')+'')+'</span><strong>'+m.esc(owned?.length??'—')+'</strong></button>';}).join('')+'</section>';
  return '<div class="atlas-capital-flow">'+choose+laRookieBoard(year,teams,selected)+focus+outgoingControl+laCapitalEstimates(year,selected,held,outgoing)+ledger+'</div>';
}
function laCompetitiveMap(){
  const groups=laStateGroups(),order=[['contender','Contenders'],['competitive','Competitive'],['developing','Developing'],['rebuilding','Rebuilding'],['unknown','Unclassified']];
  return '<section class="league-section"><div class="league-section-heading"><div><p class="eyebrow">Competitive shape</p><h3>Who sits in which part of the race?</h3></div><small>Calculated state comes from Team Utility and Simulation; owner strategic posture is separate.</small></div><div class="league-state-lanes">'+order.map(([key,label])=>'<article class="league-state-lane '+key+'"><div><span>'+label+'</span><b>'+groups[key].length+'</b></div><div class="league-team-chips">'+(groups[key].map(view=>{const outcome=laOutcome(view);return '<span class="league-team-chip '+(view.team_id===fsfflLeagueStructureState.managedTeamId?'managed':'')+'"><strong>'+laEsc(view.display_name)+'</strong>'+(typeof outcome?.expected_wins==='number'?'<small>'+laNum(outcome.expected_wins,1)+' wins</small>':'')+'</span>'}).join('')||'<small>None</small>')+'</div></article>').join('')+'</div></section>';
}
function laAgeStructure(){
  const rows=fsfflLeagueStructureState.views.filter(view=>typeof view.roster_average_age==='number').sort((a,b)=>a.roster_average_age-b.roster_average_age);
  if(!rows.length)return'';
  return '<section class="league-section"><div class="league-section-heading"><div><p class="eyebrow">Age profile</p><h3>Which rosters are younger or older?</h3></div><small>Canonical point-in-time ages only. Missing ages are counted, not imputed.</small></div><div class="league-age-track">'+rows.map(view=>'<article class="league-age-row '+(view.team_id===fsfflLeagueStructureState.managedTeamId?'managed':'')+'"><div class="league-age-team"><strong>'+laEsc(view.display_name)+'</strong><small>'+String(view.known_age_count||0)+' known ages</small></div><div class="league-age-reading"><b>'+laNum(view.roster_average_age,1)+'</b><span>roster avg</span></div><div class="league-age-reading"><b>'+laNum(view.starter_average_age,1)+'</b><span>starter avg · '+String(view.known_starter_age_count||0)+' known</span></div></article>').join('')+'</div></section>';
}
function laPickStructure(){
  const rows=[...fsfflLeagueStructureState.views].map(view=>({view,picks:view.draft_picks?.length||0})).sort((a,b)=>b.picks-a.picks||a.view.display_name.localeCompare(b.view.display_name)),maxPicks=Math.max(1,...rows.map(row=>row.picks));
  return '<section class="league-section"><div class="league-section-heading"><div><p class="eyebrow">Future flexibility</p><h3>Who controls more future pick inventory?</h3></div><small>Canonical owned-pick count only. No player/pick percentiles are summed into a team value.</small></div><div class="league-pick-band">'+rows.map(row=>'<article class="league-pick-row '+(row.view.team_id===fsfflLeagueStructureState.managedTeamId?'managed':'')+'"><div><strong>'+laEsc(row.view.display_name)+'</strong><small>'+row.picks+' owned pick'+(row.picks===1?'':'s')+'</small></div><i><b style="width:'+(100*row.picks/maxPicks).toFixed(1)+'%"></b></i><span>'+row.picks+'</span></article>').join('')+'</div></section>';
}
function laDepthStructure(){
  const rows=fsfflLeagueStructureState.views.filter(view=>laResilience(view)).sort((a,b)=>(laResilience(b)?.bench_forecasted_count??-1)-(laResilience(a)?.bench_forecasted_count??-1));
  if(!rows.length)return '';
  return '<section class="ed-paper atlas-depth-card"><small>Positions</small><h3>Depth &amp; Fragility</h3><div class="atlas-depth-heading"><span>Franchise</span><span>Bench depth</span><span>Biggest lineup drop</span></div>'+
    rows.map(view=>{const r=laResilience(view),managed=view.team_id===fsfflLeagueStructureState.managedTeamId;
      return '<article class="atlas-depth-team'+(managed?' managed':'')+'"><strong>'+laEsc(view.display_name)+'</strong><span aria-label="Bench depth">'+laEsc(r.bench_forecasted_count??'—')+'</span><span aria-label="Biggest lineup drop">'+
      (Number.isFinite(r.largest_single_player_lineup_drop)?laNum(r.largest_single_player_lineup_drop,1)+' pts':'—')+
      '</span>'+(laFragilityDrivers(view).length?'<div class="atlas-depth-driver"><small>Biggest risk</small> '+laFragilityDriverLinks(view)+'</div>':'')+'</article>';
    }).join('')+'</section>';
}
function laEvidenceDetail(){
  const entries={
    overview:[['Record','Completed wins, losses and ties.'],['Playoff, bye and title odds','Chances of making the playoffs, earning a first-round bye or winning the championship.'],['Expected wins','Projected final regular-season win total.'],['Max PF','Total points from a team’s best possible lineup each week. In Sleeper, bench and taxi players count.'],['—','Unavailable, not zero.']],
    map:[['Wins','Completed regular-season wins.'],['Expected wins','Projected final regular-season win total.'],['First-Round Picks','Picks the team owns in the displayed draft classes, regardless of projected slot.'],['Max PF','Total points from a team’s best possible lineup each week. In Sleeper, bench and taxi players count.'],['Median lines','The midpoint of each measure among the teams shown.']],
    positions:[['Position strength','Starter production for the selected slot, compared with the league. Current columns follow configured league starter slots.'],['Strength Index','100 is the league average for that slot or position.'],['Fixed slots','Fixed QB, RB, WR and TE slots exclude FLEX and SUPERFLEX.'],['Bench depth','Bench players with a forecast.'],['Biggest lineup drop','Largest projected drop in starter points if one player is unavailable.']],
    value:[['Broad Market','How a player is valued across dynasty leagues.'],['3-Year Intrinsic','NEXT’s estimate of a player’s on-field contribution under this league’s rules over three seasons.'],['Career Intrinsic','NEXT’s career-horizon estimate on a 0–10,000 index, not a percentile.'],['Player percentile','The selected player’s league-relative value from 0 to 100, not a franchise grade. Missing evidence is not zero.']],
    picks:[['Owned picks','Picks a franchise currently owns, including acquired picks.'],['Projected slot','An estimate of where a pick will land, not a finalized draft position.']],
    owners:[['Completed trades','Trades recorded in the league’s history.'],['Trade network','Connections between owners who have traded with each other.']]
  }[fsfflLeagueStructureState.activeTab]||[];
  return entries.length?'<details class="mf-details league-evidence-detail"><summary>Definitions</summary><dl class="atlas-definitions">'+entries.map(([term,meaning])=>'<div><dt>'+laEsc(term)+'</dt><dd>'+laEsc(meaning)+'</dd></div>').join('')+'</dl></details>':'';
}

function laTabButton(id,label){return '<button type="button" data-atlas-tab="'+id+'" class="'+(fsfflLeagueStructureState.activeTab===id?'active':'')+'">'+laEsc(label)+'</button>'}
function laAtlasHeader(){
  const asOf=laAtlas()?.as_of;
  if(window.fsfflStudioEnabled){
    const tab=fsfflLeagueStructureState.activeTab;
    const headlines={overview:['The '+(laAtlas()?.season||state.context?.season||'')+' Race','Current season standings and playoff outlook.'],map:['Franchise Map','Compare the league, then focus a team.'],positions:['Position heat map','See how each franchise ranks by position.'],value:['Franchise values','Compare Market and Intrinsic side by side.'],picks:['Draft capital','See who owns the upcoming picks.'],owners:['Owners','Find a franchise and scout its owner.']};
    const [title,context]=headlines[tab]||headlines.overview;
    const header=window.fsfflEdition.masthead({section:'League Atlas',title,context});
    const nav='<nav class="mf-tabs league-atlas-tabs" aria-label="League views">'+[['overview','Race'],['map','Map'],['positions','Positions'],['value','Values'],['picks','Capital'],['owners','Owners']].map(([key,label])=>laTabButton(key,label)).join('')+'</nav>';
    return header+nav;
  }
  return '<section class="league-atlas-header"><div><p class="eyebrow">League intelligence</p><h2>League Atlas</h2><p class="lead">'+(window.fsfflStudioEnabled?'The playoff race, position battles and future picks.':'See the whole league. Understand the landscape. Drill into governed evidence.')+'</p></div><span><small>STATE AS OF</small><b>'+(asOf?laEsc(new Date(asOf).toLocaleString()):'Unavailable')+'</b></span></section><nav class="league-atlas-tabs">'+laTabButton('overview','Overview')+laTabButton('positions','Position & Depth')+laTabButton('value','Value Map')+laTabButton('picks','Pick Map')+'</nav>';
}
function laRecord(row){if(!row)return'—';return row.ties?row.wins+'-'+row.losses+'-'+row.ties:row.wins+'-'+row.losses}
function laProb(value){return typeof value==='number'&&Number.isFinite(value)?Math.round(value*100)+'%':'—'}
function laRaceProbability(outcome,key){
  const value=outcome?.[key];
  return !outcome?.[key.replace('_probability','_unavailability_reason')]&&Number.isFinite(value)&&value>=0&&value<=1?value:null;
}
function laRaceOdds(value){
  if(window.fsfflMobile?.formatOdds)return window.fsfflMobile.formatOdds(value);
  if(!Number.isFinite(value)||value<0||value>1)return '—';
  if(value>0&&value<.001)return '<0.1%';
  if(value<1&&value>.999)return '>99.9%';
  return (value*100).toFixed(1).replace(/\.0$/,'')+'%';
}
function laRaceSortValue(row,key){
  const sim=laSimulation(row.team_id);
  if(key==='rank')return row.rank;
  if(key==='points_for')return row.points_for;
  if(key==='points_against')return row.points_against;
  if(key==='max_points_for')return row.max_points_for;
  if(key==='expected_finish')return sim?.expected_finish;
  if(['playoff_probability','championship_probability','bye_probability','first_place_probability'].includes(key))return laRaceProbability(sim,key);
  if(key==='expected_wins')return sim?.expected_wins;
  return null;
}
function laRaceSorted(standings){
  const key=fsfflLeagueStructureState.raceSortKey||'rank',direction=fsfflLeagueStructureState.raceSortDirection==='desc'?-1:1;
  return [...standings].sort((a,b)=>{
    const av=laRaceSortValue(a,key),bv=laRaceSortValue(b,key),am=typeof av!=='number'||!Number.isFinite(av),bm=typeof bv!=='number'||!Number.isFinite(bv);
    if(am&&bm)return a.rank-b.rank||String(a.team_name).localeCompare(String(b.team_name));
    if(am)return 1;if(bm)return-1;
    const delta=(av-bv)*direction;if(Math.abs(delta)>1e-12)return delta;
    return a.rank-b.rank||String(a.team_name).localeCompare(String(b.team_name));
  });
}
function laRaceSortHeader(key,label){
  const active=fsfflLeagueStructureState.raceSortKey===key,indicator=active?(fsfflLeagueStructureState.raceSortDirection==='asc'?'↑':'↓'):'↕';
  return '<button type="button" class="atlas-race-sort '+(active?'active':'')+'" data-race-sort="'+key+'"><span>'+laEsc(label)+'</span><b aria-hidden="true">'+indicator+'</b></button>';
}
function laRaceHeaderDock(){
  const metrics=[
    '<span class="atlas-race-head-record" data-race-metric="record">Record</span>',
    '<span data-race-metric="points_for">'+laRaceSortHeader('points_for','PF')+'</span>',
    '<span data-race-metric="points_against">'+laRaceSortHeader('points_against','PA')+'</span>',
    '<span data-race-metric="max_points_for">'+laRaceSortHeader('max_points_for','Max PF')+'</span>',
    '<span data-race-metric="expected_finish">'+laRaceSortHeader('expected_finish','Projected Finish')+'</span>',
    '<span data-race-metric="playoff_probability">'+laRaceSortHeader('playoff_probability','Playoffs')+'</span>',
    '<span data-race-metric="championship_probability">'+laRaceSortHeader('championship_probability','Championship')+'</span>',
    '<span data-race-metric="expected_wins">'+laRaceSortHeader('expected_wins','Projected Final Wins')+'</span>',
    '<span data-race-metric="first_place_probability">'+laRaceSortHeader('first_place_probability','1st Place')+'</span>'
  ].join('');
  return '<div class="atlas-race-head-dock" aria-label="League Race column headers">'
    +'<div class="atlas-race-head-fixed"><div class="atlas-race-head-fixed-group"></div><div class="atlas-race-head-fixed-metrics"><span>'+laRaceSortHeader('rank','Rank')+'</span><span class="atlas-race-head-team-label">Team/Owner</span></div></div>'
    +'<div class="atlas-race-head-viewport"><div class="atlas-race-head-track"><div class="atlas-race-head-groups"><span>Current Season</span><span>Outlook from Today</span></div><div class="atlas-race-head-metrics">'+metrics+'</div></div></div>'
    +'</div>';
}
function bindLeagueRaceHeaderScroll(){
  const wrap=document.querySelector('.atlas-race-table-wrap'),track=document.querySelector('.atlas-race-head-track');
  if(!wrap||!track)return;
  const sync=()=>{track.style.transform='translate3d('+(-wrap.scrollLeft)+'px,0,0)'};
  sync();wrap.addEventListener('scroll',sync,{passive:true});
}
function laMove(row){const value=row?.movement_vs_current_rank;if(typeof value!=='number'||!Number.isFinite(value)||Math.abs(value)<.25)return'→';return(value>0?'↑ ':'↓ ')+Math.abs(value).toFixed(1)}
function laRankDelta(pre,current){if(typeof pre!=='number'||typeof current!=='number')return'—';const d=pre-current;if(d===0)return'→';return(d>0?'↑ ':'↓ ')+Math.abs(d)}
function laProbDelta(pre,current){
  if(![pre,current].every(value=>Number.isFinite(value)&&value>=0&&value<=1))return'—';
  if(window.fsfflMobile?.formatProbabilityDelta)return window.fsfflMobile.formatProbabilityDelta(current-pre);
  const d=Number(((current-pre)*100).toFixed(1));return(d>0?'+':'')+d+' pp';
}

const laRaceLenses=[['standings','Standings'],['points_for','Scoring'],['expected_wins','Projected wins'],['playoff_probability','Playoffs'],['bye_probability','Bye'],['championship_probability','Title']];
function laRaceBoard(standings){
  const scope=laAtlasScope();
  let selection=fsfflLeagueStructureState.raceBoard;
  if(selection?.scope!==scope){
    selection={scope,metric:'standings',id:fsfflLeagueStructureState.managedTeamId};
    fsfflLeagueStructureState.raceBoard=selection;
  }
  const key=selection.metric,prob=key.endsWith('_probability');
  const relationship=window.fsfflStudioLibrary.rankRelationship(standings.map(t=>({id:t.team_id,x:t.points_for,
    y:laSimulation(t.team_id)?.expected_wins})),'Observed scoring','Projected final wins');
  const rows=standings.map(row=>{
    const value=laRaceSortValue(row,key);
    return {row,value};
  }).filter(x=>Number.isFinite(x.value)&&(!prob||x.value>=0&&x.value<=1)).sort((a,b)=>b.value-a.value||a.row.rank-b.row.rank);
  const focus=standings.find(r=>r.team_id===selection.id)||rows[0]?.row||standings[0];
  const high=prob?1:Math.max(1,...rows.map(x=>x.value));
  const format=v=>prob?laRaceOdds(v):laNum(v,1);
  const lines=rows.map(({row,value})=>'<button type="button" class="ed-race-line" data-ed-race-team="'+laEsc(row.team_id)+'" aria-pressed="'+(row.team_id===focus?.team_id)+'"><span>'+laEsc(row.team_name)+'</span><i aria-hidden="true"><em style="width:'+Math.max(0,100*value/high)+'%"></em></i><strong>'+laEsc(format(value))+'</strong></button>').join('');
  const sim=focus&&laSimulation(focus.team_id);
  const odds=key=>laRaceOdds(laRaceProbability(sim,key));
  const m=window.fsfflMobile;
  const chooser=focus?'<label class="field-role atlas-race-focus"><span class="atlas-sr-only">Franchise</span><select data-atlas-race-focus>'+
    standings.map(row=>'<option value="'+laEsc(row.team_id)+'" '+(row.team_id===focus.team_id?'selected':'')+'>'+laEsc(row.team_name)+'</option>').join('')+'</select></label>':'';
  const detail=focus?'<aside class="ed-race-reader atlas-season-focus" tabindex="-1"><small>This season</small><h3>'+laEsc(focus.team_name)+'</h3>'+
    chooser+'<p class="atlas-race-summary">Standing #'+laEsc(focus.rank)+' · '+laEsc(laRecord(focus))+
      (Number.isFinite(sim?.expected_wins)?' · '+laNum(sim.expected_wins,1)+' expected wins':'')+'</p>'+
    m.stats([['Playoffs',odds('playoff_probability')],['Bye',odds('bye_probability')],['Title odds',odds('championship_probability')]])+'</aside>':'';
  const compact=standings.length?'<table class="ed-race-standings" aria-label="League standings and simulated odds">'+
    '<thead><tr><th scope="col" aria-label="Rank">#</th><th scope="col">Franchise</th><th scope="col">Record</th><th scope="col">Playoff odds</th><th scope="col">Title odds</th></tr></thead><tbody>'+
    [...standings].sort((a,b)=>a.rank-b.rank||String(a.team_name).localeCompare(String(b.team_name))).map(row=>{
      const outcome=laSimulation(row.team_id),selected=row.team_id===focus?.team_id;
      return '<tr class="'+(selected?'selected':'')+'"><td>'+laEsc(row.rank)+'</td><th scope="row"><button type="button" data-ed-race-team="'+laEsc(row.team_id)+'" aria-pressed="'+selected+'">'+laEsc(row.team_name)+'</button></th><td>'+
        laEsc(laRecord(row))+'</td><td>'+laEsc(laRaceOdds(laRaceProbability(outcome,'playoff_probability')))+'</td><td>'+
        laEsc(laRaceOdds(laRaceProbability(outcome,'championship_probability')))+'</td></tr>';
    }).join('')+'</tbody></table>':'<p>No standings are available for this league snapshot.</p>';
  const week=laAtlas().last_completed_week;
  const coverage=laAtlas().league_state_id===state.context?.state_id &&
    laAtlas().publication_generation_id===state.context?.publication_generation_id
    ? m.oddsCoverage?.(state.context)||'' : '';
  const measure=laRaceLenses.find(([id])=>id===key)?.[1]||'Scoring';
  return '<section class="ed-paper ed-race-board"><small>Current season'+(week?' · through Week '+laEsc(week):'')+
    '</small><h2>The league race</h2>'+coverage+detail+'<label class="atlas-compact-control"><span>View</span><select data-race-view>'+laRaceLenses.map(([id,label])=>'<option value="'+id+'" '+(id===key?'selected':'')+'>'+label+'</option>').join('')+'</select></label>'+
    (key==='standings'?''+compact:
      '<p class="atlas-race-unit">'+laEsc(measure)+' · '+(prob?'simulated odds':key==='expected_wins'?'projected regular-season wins':'actual fantasy points')+'</p>'+
      (lines||'<p>This measure is unavailable for the selected league snapshot.</p>')+
      (rows.length<standings.length&&rows.length?'<p>'+rows.length+' of '+standings.length+' teams have this measure. Switch to Standings to see all teams.</p>':'')+
      (relationship&&key==='points_for'?'<p><b>'+laEsc(relationship.title)+'</b> · '+laEsc(relationship.text)+'</p>':''))+'</section>';
}
function laExpandedStandings(standings){
  const stat=(label,value)=>'<div><dt>'+label+'</dt><dd>'+laEsc(value)+'</dd></div>';
  return '<div class="atlas-expanded-standings">'+laRaceSorted(standings).map(row=>{
    const outcome=laSimulation(row.team_id),odds=key=>laRaceOdds(laRaceProbability(outcome,key));
    return '<article><h4>#'+laEsc(row.rank)+' '+laEsc(row.team_name)+'</h4><dl>'+
      stat('Record',laRecord(row))+stat('PF',laNum(row.points_for,1))+stat('PA',laNum(row.points_against,1))+
      stat('Max PF',laNum(row.max_points_for,1))+stat('Expected wins',laNum(outcome?.expected_wins,1))+
      stat('Expected finish',laNum(outcome?.expected_finish,1))+stat('Playoff odds',odds('playoff_probability'))+
      stat('Title odds',odds('championship_probability'))+stat('1st-place odds',odds('first_place_probability'))+'</dl></article>';
  }).join('')+'</div>';
}
function laOverview(){
  const standings=laAtlas()?.standings||[],sim=laAtlas()?.simulation||{},managed=fsfflLeagueStructureState.managedTeamId,managedStanding=managed?laStanding(managed):null,managedSim=managed?laSimulation(managed):null,lastWeek=laAtlas()?.last_completed_week;
  const raceRows=laRaceSorted(standings).map(row=>{const s=laSimulation(row.team_id),view=fsfflLeagueStructureState.views.find(v=>v.team_id===row.team_id);return '<tr class="'+(row.team_id===managed?'managed':'')+'" data-race-team="'+laEsc(row.team_id)+'"><td class="atlas-race-rank-sticky"><b>#'+row.rank+'</b></td><td class="atlas-race-team-sticky"><span><strong>'+laEsc(row.team_name)+'</strong>'+(window.fsfflStudioEnabled?'':'<small>'+laEsc(laState(view?.utility?.calculated_competitive_state))+'</small>')+'</span></td><td data-race-metric="record">'+laRecord(row)+'</td><td data-race-metric="points_for">'+laNum(row.points_for,1)+'</td><td data-race-metric="points_against">'+laNum(row.points_against,1)+'</td><td data-race-metric="max_points_for">'+laNum(row.max_points_for,1)+'</td><td data-race-metric="expected_finish">'+laNum(s?.expected_finish,1)+'</td><td data-race-metric="playoff_probability">'+laEsc(laRaceOdds(laRaceProbability(s,'playoff_probability')))+'</td><td data-race-metric="championship_probability">'+laEsc(laRaceOdds(laRaceProbability(s,'championship_probability')))+'</td><td data-race-metric="expected_wins">'+laNum(s?.expected_wins,1)+'</td><td data-race-metric="first_place_probability">'+laEsc(laRaceOdds(laRaceProbability(s,'first_place_probability')))+'</td></tr>'}).join('');
  const colgroup='<colgroup><col class="atlas-col-rank"><col class="atlas-col-team"><col class="atlas-col-record"><col class="atlas-col-pf"><col class="atlas-col-pa"><col class="atlas-col-maxpf"><col class="atlas-col-finish"><col class="atlas-col-playoffs"><col class="atlas-col-champ"><col class="atlas-col-wins"><col class="atlas-col-first"></colgroup>';
  const raceTable=laRaceHeaderDock()+'<div class="atlas-race-table-wrap"><table class="atlas-race-table">'+colgroup+'<tbody>'+raceRows+'</tbody></table></div>';
  const maxPoints=Math.max(0,...standings.map(row=>Number.isFinite(row.points_for)?row.points_for:0));
  const race=window.fsfflStudioEnabled && Number.isFinite(standings.find(row=>row.team_id===managed)?.points_for) && maxPoints>0
    ? '<div class="race-scoreboard"><h4>Points scored</h4>'+[...standings].filter(row=>Number.isFinite(row.points_for)).sort((a,b)=>b.points_for-a.points_for).map(row=>{
        return '<div class="race-line"><span>'+laEsc(row.team_name)+'</span><i aria-hidden="true"><b style="width:'+Math.max(0,100*row.points_for/maxPoints)+'%"></b></i><strong>'+laNum(row.points_for,1)+'</strong></div>';
      }).join('')+'</div><details class="race-receipt"><summary>Full standings and season outlook</summary>'+raceTable+'</details>':raceTable;

  const pre=laAtlas()?.preseason_expectation||{};
  let preHtml='';
  if(pre.status==='ready'){
    const preByTeam=new Map((pre.teams||[]).map(row=>[row.team_id,row]));
    preHtml='<div class="atlas-preseason-compare">'+standings.map(current=>{const before=preByTeam.get(current.team_id),now=laSimulation(current.team_id);if(!before)return'';return '<article class="atlas-preseason-row"><strong>'+laEsc(current.team_name)+'</strong><span><b>#'+before.rank+' → #'+current.rank+'</b><small>rank '+laRankDelta(before.rank,current.rank)+'</small></span><span><b>'+laEsc(laRaceOdds(laRaceProbability(before,'playoff_probability')))+' → '+laEsc(laRaceOdds(laRaceProbability(now,'playoff_probability')))+'</b><small>playoffs '+laProbDelta(before.playoff_probability,laRaceProbability(now,'playoff_probability'))+'</small></span><span><b>'+laEsc(laRaceOdds(laRaceProbability(before,'championship_probability')))+' → '+laEsc(laRaceOdds(laRaceProbability(now,'championship_probability')))+'</b><small>champ '+laProbDelta(before.championship_probability,laRaceProbability(now,'championship_probability'))+'</small></span></article>'}).join('')+'</div>';
  }else{
    preHtml='<div class="atlas-unavailable atlas-preseason-compact"><strong>'+laEsc(laAtlas()?.season||state.context?.season||'')+' preseason baseline unavailable</strong><p>'+'No saved preseason outlook is available.'+'</p></div>';
  }
  const groups=laStateGroups();
  const shape=[['contender','Contender'],['competitive','Competitive'],['developing','Developing'],['rebuilding','Rebuilding']].map(item=>'<article class="'+item[0]+'"><b>'+groups[item[0]].length+'</b><span>'+item[1]+'</span><small>'+groups[item[0]].map(v=>laEsc(v.display_name)).join(' · ')+'</small></article>').join('');
  const simulationCopy=sim.status==='ready'
    ?Number(sim.simulation_count||0).toLocaleString()+' governed simulations using current standings, rosters and Forecast evidence.'
    :'Current standings and roster State are shown. Season outlook is unavailable for this snapshot.';
  const worldDescriptions={expected_like:['Typical league outcome','A representative scoring path across the league.'],plausible_upside:['Higher-scoring league outcome','League-wide scoring is above its typical level.'],plausible_downside:['Lower-scoring league outcome','League-wide scoring is below its typical level.'],extreme_tail:['Unusual team-outcome pattern','The combined distance of teams’ simulated points from expectation is unusually large.'],biggest_blowout:['Largest simulated blowout','The widest margin in one simulated matchup.'],biggest_upset:['Largest simulated upset','The strongest result against pregame expectation.'],strong_team_misses_playoffs:['Strong team misses playoffs','A high-ranked team finishes outside the playoff field.'],low_seed_champion:['Lower-seeded champion','A lower playoff seed wins the title.']};
  const worlds=sim?.multiverse?.worlds||[],managedWorlds=managed?worlds.map(world=>({world,outcome:(world?.team_outcomes||[]).find(outcome=>outcome?.team_id===managed)||null})).filter(item=>item.outcome):[],worldCopy=managedWorlds.length?'<details class="league-section atlas-season-scenarios"><summary><span><b>Season scenarios</b><small>'+managedWorlds.length+' examples from the same '+Number(sim.simulation_count||0).toLocaleString()+'-run Simulation</small></span></summary><p class="atlas-scenario-note">Scenario labels describe the league-wide condition used to select each example. Rarity is how often that condition or event appeared in this same run; a typical example is selected for representativeness. Neither is your team’s odds. Your finish is that world’s simulated result, not a team-specific upside/downside or a separate probability.</p><div class="atlas-world-grid">'+managedWorlds.map(({world,outcome})=>{const copy=worldDescriptions[world.category]||['Simulated league scenario','Example from the governed Simulation.'],rarity=world?.rarity?.label||'example';return '<article><strong>'+laEsc(copy[0])+'</strong><span>'+(typeof outcome.regular_season_rank==='number'?'Your team: #'+outcome.regular_season_rank+' regular-season finish':'Your team result unavailable')+(outcome.champion?' · champion':'')+'</span><small>'+laEsc(copy[1])+' '+laEsc(String(rarity).charAt(0).toUpperCase()+String(rarity).slice(1)+' example')+'</small></article>'}).join('')+'</div></details>':'';
  const landscape=window.fsfflStudioEnabled?window.fsfflVisuals.leagueRace(standings,{...sim,teams:(sim.teams||[]).map(outcome=>({...outcome,
    playoff_probability:laRaceProbability(outcome,'playoff_probability')}))},managed):'';
  if(window.fsfflStudioEnabled){
    return '<div class="atlas-race-layout">'+laRaceBoard(standings)+
      '<details class="mf-details atlas-race-evidence"><summary>Standings &amp; evidence</summary>'+
      '<details class="mf-details"><summary>Full standings and season metrics</summary>'+laExpandedStandings(standings)+'</details>'+
      '<details class="mf-details"><summary>Preseason expectations</summary>'+preHtml+'</details>'+worldCopy+
      (landscape?'<details class="mf-details"><summary>Scoring and playoff chances</summary>'+landscape+'</details>':'')+
      '</details></div>';
  }
  return '<section class="atlas-glance"><article><small>Teams</small><strong>'+(standings.length||fsfflLeagueStructureState.views.length||'—')+'</strong><span>canonical State</span></article><article><small>Last completed</small><strong>'+(lastWeek?'Week '+lastWeek:'Preseason')+'</strong><span>completed matchups only</span></article><article><small>Your rank</small><strong>'+(managedStanding?'#'+managedStanding.rank:'—')+'</strong><span>'+(managedStanding?laRecord(managedStanding):'team not selected')+'</span></article><article><small>Your playoff / champ</small><strong>'+laEsc(laRaceOdds(laRaceProbability(managedSim,'playoff_probability')))+' / '+laEsc(laRaceOdds(laRaceProbability(managedSim,'championship_probability')))+'</strong><span>'+(sim.status==='ready'?Number(sim.simulation_count||0).toLocaleString()+' simulations':'Simulation unavailable')+'</span></article></section><section class="league-section league-race-section"><div class="league-section-heading"><div><p class="eyebrow">Current Season + Outlook from Today</p><h3>League Race</h3></div><small>'+laEsc(simulationCopy)+'</small></div>'+race+'</section>'+worldCopy+'<section class="league-section"><div class="league-section-heading"><div><p class="eyebrow">Preseason expectation → now</p><h3>What changed since the frozen baseline?</h3></div><small>'+(pre.status==='ready'?(pre.as_of?laEsc(pre.as_of):'frozen baseline'):'governed unavailable state')+'</small></div>'+preHtml+'</section><section class="league-section"><div class="league-section-heading"><div><p class="eyebrow">Competitive shape</p><h3>Governed Team Utility interpretation</h3></div><small>Interpretation layer; factual standings and Simulation remain above.</small></div><div class="atlas-shape-grid">'+shape+'</div></section>'+laPressurePoint()+laAgeStructure();
}
function laPositionsTab(){return laPositionMatrix()+laDepthStructure()}
function laValueTab(){return laValueLensSection()}
function laPickTab(){
  const map=laAtlas()?.pick_map||{},years=map.seasons||[],teams=map.teams||[];if(!fsfflLeagueStructureState.pickYear&&years.length)fsfflLeagueStructureState.pickYear=years[0];const year=fsfflLeagueStructureState.pickYear;
  if(!years.length)return'<section class="league-section atlas-unavailable"><h3>Pick Map unavailable</h3><p>No future draft-pick inventory is present in canonical State.</p></section>';
  const max=Math.max(1,...teams.map(team=>(team.by_year||[]).find(row=>Number(row.season)===Number(year))?.total_picks||0));
  const horizon=Math.max(...years);const rows=teams.map(team=>{const yr=(team.by_year||[]).find(row=>Number(row.season)===Number(year))||{total_picks:0,round_counts:{}};return{team,yr}}).sort((a,b)=>b.yr.total_picks-a.yr.total_picks||a.team.team_name.localeCompare(b.team.team_name)).map(item=>'<button type="button" class="atlas-pick-row" data-pick-team="'+laEsc(item.team.team_id)+'"><span class="atlas-pick-team"><strong>'+laEsc(item.team.team_name)+'</strong><small>'+year+' picks: '+item.yr.total_picks+' · '+item.team.total_owned_picks+' total through '+horizon+'</small></span><i><b style="width:'+(100*item.yr.total_picks/max).toFixed(1)+'%"></b></i><span class="atlas-pick-count"><b>'+String(item.yr.round_counts?.['1']||0)+'</b><small>1st</small></span><span class="atlas-pick-count"><b>'+String(item.yr.round_counts?.['2']||0)+'</b><small>2nd</small></span><span class="atlas-pick-count"><b>'+String(item.yr.round_counts?.['3']||0)+'</b><small>3rd</small></span><span class="atlas-pick-count"><b>'+String(item.yr.total_picks||0)+'</b><small>'+year+' total</small></span></button>').join('');
  return '<section class="league-section"><div class="league-section-heading"><div><p class="eyebrow">Pick Map</p><h3>Who controls future draft capital?</h3></div><small>Canonical ownership only · no arbitrary pick-value master score. Selected-year inventory is kept separate from all-horizon inventory.</small></div><div class="atlas-year-tabs">'+years.map(y=>'<button type="button" data-pick-year="'+y+'" class="'+(Number(y)===Number(year)?'active':'')+'">'+y+'</button>').join('')+'</div><div class="atlas-pick-table"><div class="atlas-pick-row header"><span>Team</span><span>Concentration</span><span>1st</span><span>2nd</span><span>3rd</span><span>'+year+' total</span></div>'+rows+'</div></section>';
}

function laRoomDrawer(){
  const room=fsfflLeagueStructureState.selectedRoom;if(!room)return'';
  if(fsfflLeagueStructureState.positionLens==='three-year')return laThreeYearRoomDrawer(room);
  const view=fsfflLeagueStructureState.views.find(v=>v.team_id===room.teamId),dynasty=fsfflLeagueStructureState.positionLens==='dynasty',rank=dynasty?laDynastyRoom(room.teamId,room.position):laCurrentStrength(room.teamId,room.position);if(!view)return'';
  const eligible=dynasty?[room.position]:laCurrentEligiblePositions(room.position);
  const currentEvidence=player=>laCurrentPlayerEvidence(room.teamId,player.player_id);
  const currentAssigned=player=>currentEvidence(player)?.assigned_slot||null;
  const valueEvidence=player=>(fsfflLeagueStructureState.valueLenses?.players||[]).find(v=>v.player_id===player.player_id)||null;
  const currentIntrinsic=player=>{const value=valueEvidence(player)?.intrinsic_value_index;return typeof value==='number'&&Number.isFinite(value)?value:null};
  const players=(view.players||[]).filter(p=>eligible.includes(p.position)).slice().sort((a,b)=>{
    if(dynasty)return (b.projected_starter?1:0)-(a.projected_starter?1:0)||(Number(b.season_fantasy_points_projection)||-1)-(Number(a.season_fantasy_points_projection)||-1);
    const av=currentIntrinsic(a),bv=currentIntrinsic(b);
    if(av!==null||bv!==null){if(av===null)return 1;if(bv===null)return-1;if(Math.abs(bv-av)>1e-12)return bv-av}
    return String(a.full_name||a.player_id).localeCompare(String(b.full_name||b.player_id))
  });
  const depthBucket=player=>player.roster_slot==='IR'?'IR':player.roster_slot==='TAXI'?'TAXI':(dynasty?player.projected_starter:currentAssigned(player)===room.position)?'STARTER':'BENCH',depthCount=bucket=>players.filter(player=>depthBucket(player)===bucket).length,depthSummary='<div class="atlas-depth-summary"><span><b>'+String(depthCount('STARTER'))+'</b><small>'+(dynasty?'projected':'selected-slot')+' starters</small></span><span><b>'+String(depthCount('BENCH'))+'</b><small>other eligible depth</small></span><span><b>'+String(depthCount('IR'))+'</b><small>IR</small></span><span><b>'+String(depthCount('TAXI'))+'</b><small>taxi</small></span></div>';
  const resilience=dynasty?laResilience(view):null;
  const driverIds=dynasty?(resilience?.largest_single_player_lineup_drop_player_ids||[]):[],driverLabel=dynasty?laFragilityDriverLabel(view):'';
  const summary=dynasty
    ?'<span><b>'+(typeof rank?.room_raw==='number'?laNum(rank.room_raw,1):'—')+'</b><small>raw career-forward room</small></span><span><b>'+(typeof rank?.league_rank==='number'?'#'+rank.league_rank+' / '+rank.team_count:'—')+'</b><small>league rank</small></span><span><b>'+(typeof rank?.strength_index==='number'?laNum(rank.strength_index,0):'—')+'</b><small>league-average index</small></span><span><b>'+String(laRosterBreadth(room.teamId,room.position)?.rostered_player_count??'—')+'</b><small>rostered · breadth</small></span>'
    :'<span><b>'+(typeof rank?.league_rank==='number'?'#'+rank.league_rank+' / '+rank.team_count:'—')+'</b><small>slot strength rank</small></span><span><b>'+laNum(rank?.strength_index,0)+'</b><small>strength index</small></span><span><b>'+laNum(rank?.expected_points,1)+'</b><small>actuals + ROS slot pts</small></span>';
  const longTermStatus=fsfflLeagueStructureState.longTermStatus,longTermCopy=longTermStatus==='loading'?'Loading Foundation 4 player evidence…':longTermStatus==='building'?'Long-Term Intrinsic shadow is building. Reopen this detail after the refresh completes.':longTermStatus==='ready'?'The raw holistic career-forward reference contributes to the Dynasty room total. Y4–Y7 values below are annual Shapley marginal references, not full projected fantasy points.':longTermStatus==='unavailable'?'Long-Term Intrinsic request is temporarily unavailable; reopen this detail to retry. No substitute value is used.':longTermStatus==='stale'?'Long-Term Intrinsic is not loaded for this last-good State.':'Long-Term Intrinsic loads when Dynasty player detail is opened.';
  const playerRows=players.map(player=>{const value=valueEvidence(player),longTerm=dynasty?(fsfflLeagueStructureState.longTermEvidence||{})[player.player_id]:null,evidence=currentEvidence(player),role=dynasty?(player.projected_starter?(player.projected_lineup_slot||'Projected starter'):(player.roster_slot||'Roster')):(evidence?.assigned_slot?('Current '+evidence.assigned_slot+(evidence.assigned_slot_index?' '+evidence.assigned_slot_index:'')):(player.roster_slot||'Roster')),driver=dynasty&&driverIds.includes(player.player_id),age=typeof player.age_years==='number'?'age '+laNum(player.age_years,1):'age unavailable',points=evidence?.season_outlook_points,projection=typeof points==='number'?laNum(points,1)+(laCurrentContract()?.completed_through_week===18?' final season pts':/prior/i.test(evidence?.ros_basis||'')?' pts · prior-based remaining estimate':' actuals + ROS pts'):(dynasty?'projection unavailable':'Current outlook unavailable'),market=typeof value?.broad_market_value_index==='number'?laValueIndex(value.broad_market_value_index):'—',intrinsic=typeof value?.intrinsic_value_index==='number'?laValueIndex(value.intrinsic_value_index)+(value?.intrinsic_index_overflow?'+':''):'—',marketPct=typeof value?.broad_market_percentile==='number'?Math.round(value.broad_market_percentile*100)+'th pct':'pct unavailable',intrinsicPct=typeof value?.intrinsic_percentile==='number'?Math.round(value.intrinsic_percentile*100)+'th pct':'pct unavailable',longTermState=fsfflLeagueStructureState.longTermStatus,longTermAnnual=dynasty&&Array.isArray(longTerm?.uncertainty?.long_horizon_y4_y7)?longTerm.uncertainty.long_horizon_y4_y7.map(row=>'Y'+row.year_index+' '+laNum(row.reference_center,1)).join(' · '):null,career=dynasty?(typeof longTerm?.raw_career_forward_reference==='number'?laNum(longTerm.raw_career_forward_reference,1):(longTermState==='ready'?'not reported':longTermState==='idle'?'not loaded':longTermState==='stale'?'not loaded for this last-good state':longTermState)):null,longTermEvidence=dynasty?'<small class="atlas-long-term-evidence">Career Intrinsic · raw economic value: '+career+(longTermAnnual?' · Y4–Y7 marginal Shapley: '+longTermAnnual:'')+'</small>':'';return '<button type="button" class="'+(player.player_id===fsfflLeagueStructureState.focusPlayerId?'atlas-deep-link-focus':'')+'" data-player-intelligence-id="'+laEsc(player.player_id)+'"><span><strong>'+laEsc(player.full_name)+'</strong><small>'+laEsc(role)+' · '+age+' · '+projection+(evidence?.participation_assumption?' · No additional production assumed':evidence?.low_confidence?' · Limited projection evidence':'')+(driver?' · fragility driver':'')+'</small>'+longTermEvidence+'</span><span><b>'+market+'</b><small>Market · '+marketPct+'</small></span><span><b>'+intrinsic+'</b><small>3-Year Intrinsic · '+intrinsicPct+'</small></span><span title="raw Career '+laEsc(value?.raw_career_forward_reference??'unavailable')+'"><b>'+(typeof value?.career_intrinsic_index==='number'?laValueIndex(value.career_intrinsic_index)+(value?.career_index_overflow?'+':''):'Unavailable')+'</b><small>Career Intrinsic · 0–10,000</small></span></button>'}).join('');
  const dynastyNote=dynasty?'<p class="atlas-scenario-note">Dynasty room raw totals sum each rostered player’s holistic career-forward reference once at actual position, including starters, bench, IR and taxi. The roster count is separate breadth evidence. Market and display indices do not enter the total.</p>':'<p class="atlas-scenario-note">Current strength includes only players assigned to this configured lineup slot. Other eligible rostered players below are depth evidence and do not enter the slot-strength numerator. Player rows are ordered by Current Intrinsic Value.</p>';
  return '<aside class="atlas-drawer"><button type="button" data-atlas-close class="atlas-drawer-close" aria-label="Close">×</button><header><p class="eyebrow">Team-position detail</p><h3>'+laEsc(view.display_name)+' · '+laEsc(room.position)+'</h3><p>'+(dynasty?'Governed career-forward room allocation and separate player evidence.':'Governed completed-actuals + ROS slot evidence with depth kept separate.')+'</p></header><div class="atlas-room-summary">'+summary+'</div>'+depthSummary+dynastyNote+(dynasty?'<p class="atlas-scenario-note">'+laEsc(longTermCopy)+'</p>':'')+'<div class="atlas-player-room">'+(playerRows||'<p>No eligible rostered players for this slot.</p>')+'</div><p class="atlas-foot">'+(dynasty?'Room rank sums raw holistic career-forward player references. Player-level Market, Current Intrinsic, and Long-Term display indices remain separate evidence; roster count is breadth only.':'Current rank = finalized actuals + governed ROS production assigned to this configured lineup slot. FLEX/SUPERFLEX are separate columns; selected-slot starter counts exclude players assigned elsewhere. No team-wide fragility is shown without governed slot-specific resilience evidence. Atlas does not create trade recommendations.')+'</p></aside>';
}
function laPickDrawer(){
  const id=fsfflLeagueStructureState.selectedPickTeamId;if(!id)return'';const team=(laAtlas()?.pick_map?.teams||[]).find(t=>t.team_id===id);if(!team)return'';
  const sortRows=items=>(Array.isArray(items)?items.filter(Boolean):[]).sort((a,b)=>a.season-b.season||a.round-b.round),ownedRows=sortRows(team.owned),tradedRows=sortRows(team.traded_away_original_picks);

  const renderPickRows=items=>items.map(row=>{const intel=laCapitalPickIntel(row),status=row.status==='acquired'?'Acquired':row.status==='traded_away'?'Traded away':'Original pick';return '<article class="'+laEsc(row.status)+'"><span><strong>'+row.season+' · Round '+row.round+'</strong><small>'+laEsc(status)+'</small></span><b>'+laEsc(status)+'</b><p>'+(row.status==='acquired'?'Originally from '+laEsc(row.original_team_name||'another team'):row.status==='traded_away'?'Now owned by '+laEsc(row.owner_team_name||'another team'):'Originally owned by '+laEsc(team.team_name)+' · retained')+'</p>'+(intel?'<small class="atlas-pick-intel">'+intel+'</small>':'')+'</article>'}).join('');
  if(window.fsfflStudioEnabled){
    const seasons=[...new Set([...ownedRows,...tradedRows].map(r=>r.season))].sort((a,b)=>a-b);
    const rounds=[...new Set([...ownedRows,...tradedRows].map(r=>r.round))].sort((a,b)=>a-b);
    const counts=seasons.map(year=>'<tr><th>'+laEsc(year)+'</th>'+rounds.map(round=>{
      const n=ownedRows.filter(row=>row.season===year&&row.round===round).length;
      return '<td class="'+(n?'ed-capital-held':'')+'">'+n+'</td>';
    }).join('')+'</tr>').join('');
    const openedYear=seasons.includes(Number(fsfflLeagueStructureState.pickYear))?Number(fsfflLeagueStructureState.pickYear):seasons[0];
    const groups=seasons.map(year=>{
      const owned=ownedRows.filter(row=>row.season===year),moved=tradedRows.filter(row=>row.season===year);
      return '<details class="ed-right-season"'+(year===openedYear?' open':'')+'><summary>'+year+' draft <span>'+owned.length+' held</span></summary>'+
        '<div class="atlas-pick-detail">'+renderPickRows(owned)+'</div>'+
        (moved.length?'<h4>Traded away</h4><div class="atlas-pick-detail">'+renderPickRows(moved)+'</div>':'')+'</details>';
    }).join('');
    const intro='<header><small>Franchise capital</small><h2>'+laEsc(team.team_name)+'</h2><p>'+ownedRows.length+' owned rights · '+(team.first_round_count??ownedRows.filter(row=>row.round===1).length)+' first-round picks</p></header>';
    return '<aside class="atlas-drawer ed-capital-drawer" aria-label="Draft rights"><button type="button" data-atlas-close class="atlas-drawer-close" aria-label="Close">×</button>'+intro+
      (seasons.length?'<table class="ed-capital-grid"><caption>Rights held by draft and round</caption><thead><tr><th>Draft</th>'+
        rounds.map(r=>'<th>R'+r+'</th>').join('')+'</tr></thead><tbody>'+counts+'</tbody></table>':'<p>No future rights in this inventory.</p>')+
      '<button class="secondary-button" data-mf-owner-team="'+laEsc(id)+'">Scout this owner</button>'+groups+'</aside>';
  }
  return '<aside class="atlas-drawer"><button type="button" data-atlas-close class="atlas-drawer-close" aria-label="Close">×</button><header><p class="eyebrow">Pick ownership + outlook</p><h3>'+laEsc(team.team_name)+'</h3><p>'+team.total_owned_picks+' picks currently owned · '+team.first_round_count+' first-round picks. Future slot outlook comes from governed Simulation; FSFFL pick value comes from Value.</p></header><section class="atlas-pick-group"><h4>Currently owned</h4><p>Original picks retained and picks acquired from other teams.</p><div class="atlas-pick-detail">'+(renderPickRows(ownedRows)||'<p>No future picks currently owned.</p>')+'</div></section>'+(tradedRows.length?'<section class="atlas-pick-group atlas-traded-picks"><h4>Traded away</h4><p>Original picks no longer owned by this team.</p><div class="atlas-pick-detail">'+renderPickRows(tradedRows)+'</div></section>':'')+'<p class="atlas-foot">Pick ownership and original team are shown separately. Slot probabilities come from Simulation. Team-of-origin 3-Year Intrinsic uses the pick’s original team outlook; generic class fallback is shown separately.</p></aside>';
}
function laAtlasScope(){
  return JSON.stringify([state.context?.user_id,state.context?.league_id,state.context?.team_id,
    state.context?.state_id,state.context?.publication_generation_id,laAtlas().league_state_id,laAtlas().publication_generation_id]);
}
function laOwnersTab(){
  const m=window.fsfflMobile,season=Number(laAtlas().season||state.context?.season);
  const years=Number.isInteger(season)&&season>1900?Array.from({length:12},(_,i)=>season-i):[];
  const selectedTeam=fsfflLeagueStructureState.managedTeamId;
  const views=[...fsfflLeagueStructureState.views].sort((a,b)=>
    Number(b.team_id===selectedTeam)-Number(a.team_id===selectedTeam)||a.display_name.localeCompare(b.display_name));
  const scope=laAtlasScope(),ownerView=fsfflLeagueStructureState.ownersView;
  const selected=ownerView?.scope===scope?ownerView.mode:'directory';
  const controls='<div class="atlas-owner-switch">'+
    window.fsfflEdition.choices('Owners view','atlas-owners-view',[['directory','Directory'],['network','Trade Network']],selected)+'</div>';
  const network=years.length?'<section class="ed-paper atlas-owner-network atlas-owner-card"><small>Completed deals</small><h2>Trade Network</h2>'+controls+''+
    '<p>Open a season to see the trading network and the receipts behind each connection.</p>'+
    '<label class="field-role">Season<select data-atlas-trade-year>'+years.map(y=>'<option>'+y+'</option>').join('')+
    '</select></label><button type="button" class="mf-action" data-atlas-open-trades>Show trade network</button>'+
    '<p data-atlas-trade-status role="status"></p><div data-atlas-trade-exhibit></div></section>':
    '<section class="ed-paper atlas-owner-card"><h2>Trade Network</h2>'+controls+'<p>No season archive is available.</p></section>';
  const directory='<section class="ed-paper atlas-owner-card"><small>League franchises</small><h2>Owner directory</h2>'+controls+
    '<div class="atlas-owner-list">'+views.map(v=>m.link('mf-owner-team',v.team_id,v.display_name,v.team_id===selectedTeam?'Your franchise':'')).join('')+'</div></section>';
  return '<div class="field-workspace atlas-owners-layout">'+(selected==='network'?network:directory)+'</div>';
}
function laBindOwnerTradeNetwork(panel){
  panel?.querySelectorAll?.('[data-atlas-owners-view]')?.forEach(button=>button.onclick=()=>{
    const mode=button.dataset.atlasOwnersView==='network'?'network':'directory';
    if(fsfflLeagueStructureState.ownersView?.mode===mode&&fsfflLeagueStructureState.ownersView?.scope===laAtlasScope())return;
    fsfflLeagueStructureState.ownersView={scope:laAtlasScope(),mode};
    renderLeagueComparison();
    leagueComparisonPanel()?.querySelector('[data-atlas-owners-view="'+mode+'"]')?.focus({preventScroll:true});
  });
  const host=panel?.querySelector('.atlas-owner-network');
  if(!host)return;
  const button=host.querySelector('[data-atlas-open-trades]'),select=host.querySelector('[data-atlas-trade-year]');
  const output=host.querySelector('[data-atlas-trade-exhibit]'),status=host.querySelector('[data-atlas-trade-status]');
  select.onchange=()=>{output.replaceChildren();status.textContent='';};
  button.onclick=async()=>{
    const year=Number(select.value),cutoff=state.context?.state_id,scope=laAtlasScope();
    if(!cutoff||!Number.isInteger(year)||!window.fsfflAttachArchiveExhibits)return;
    const current=()=>host.isConnected&&state.route==='league_comparison'&&fsfflLeagueStructureState.activeTab==='owners'&&
      scope===laAtlasScope()&&Number(select.value)===year;
    button.disabled=select.disabled=true;
    output.replaceChildren();status.textContent='Reading completed trade receipts…';
    try{
      const result=await api('/api/behavioral/trade-results/'+year+'?state_id='+encodeURIComponent(cutoff),{method:'POST'});
      if(!current())return;
      if(result?.season!==year||!Array.isArray(result.trades))throw new Error('Unverified trade archive');
      if(!result.trades.length){status.textContent='No completed trade receipts are available for this season.';return;}
      window.fsfflAttachArchiveExhibits(output,result,['trading']);
      const exhibit=output.querySelector('details');
      if(exhibit)exhibit.open=true;
      status.textContent='';
    }catch(_error){if(current())status.textContent='Could not open this season’s verified trade archive. Try again.';}
    finally{if(current())button.disabled=select.disabled=false;}
  };
}
function laActiveTab(){if(window.fsfflStudioEnabled&&fsfflLeagueStructureState.activeTab==='map')return '<div class="field-workspace atlas-map-layout">'+laFranchisePlot('capital')+'</div>';
  if(window.fsfflStudioEnabled&&fsfflLeagueStructureState.activeTab==='owners')return laOwnersTab();
  if(window.fsfflStudioEnabled&&fsfflLeagueStructureState.activeTab==='picks')return laGraphicCapital()+'<details class="mf-details"><summary>Full pick map</summary>'+laPickTab()+'</details>';if(fsfflLeagueStructureState.activeTab==='positions')return laPositionsTab();if(fsfflLeagueStructureState.activeTab==='value')return laValueTab();if(fsfflLeagueStructureState.activeTab==='picks')return laPickTab();return laOverview()}
function laEvidenceStrip(){return '<footer class="atlas-evidence-strip"><span>State '+laEsc(String(laAtlas()?.league_state_id||'unavailable').slice(0,12))+'…</span><span>Simulation '+(laAtlas()?.simulation?.status==='ready'?Number(laAtlas()?.simulation?.simulation_count||0).toLocaleString()+' runs':'unavailable')+'</span><span>Value '+laEsc(fsfflLeagueStructureState.valueLenses?.status||fsfflLeagueStructureState.valueStatus)+'</span><span>Cold '+(typeof fsfflLeagueStructureState.loadMs==='number'?Math.round(fsfflLeagueStructureState.loadMs)+' ms':'—')+'</span></footer>'}
function bindLeagueActions(){
  const board=leagueComparisonPanel()?.querySelector('.ed-race-board');
  const lens=board?.querySelector('[data-race-view]');
  if(lens)lens.onchange=()=>{if(!laRaceLenses.some(([key])=>key===lens.value))return;fsfflLeagueStructureState.raceBoard.metric=lens.value;renderLeagueComparison();window.fsfflMobile?.restorePickerFocus?.(leagueComparisonPanel()?.querySelector('[data-race-view]'));};
  const focusControl=board?.querySelector('[data-atlas-race-focus]');
  if(focusControl)focusControl.onchange=()=>{
    fsfflLeagueStructureState.raceBoard.id=focusControl.value;
    renderLeagueComparison();
    window.fsfflMobile?.restorePickerFocus?.(leagueComparisonPanel()?.querySelector('[data-atlas-race-focus]'));
  };
  laBindOwnerTradeNetwork(leagueComparisonPanel());
  if(board)board.onclick=event=>{
    const b=event.target.closest('button');if(!b)return;
    const selection=fsfflLeagueStructureState.raceBoard;
    if(laRaceLenses.some(([id])=>id===b.dataset.edRaceLens))selection.metric=b.dataset.edRaceLens;
    else if(b.dataset.edRaceTeam)selection.id=b.dataset.edRaceTeam;
    else return;
    const attr=b.dataset.edRaceLens?'data-ed-race-lens':'data-ed-race-team';
    renderLeagueComparison();
    const panel=leagueComparisonPanel();
    if(b.dataset.edRaceTeam&&selection.metric==='standings')panel?.querySelector('.atlas-season-focus')?.focus();
    else panel?.querySelector('['+attr+'="'+CSS.escape(b.getAttribute(attr))+'"]')?.focus({preventScroll:true});
  };
  const plot=document.querySelector('.club-map');
  if(plot){const change=(mode,id,yMode,group)=>{fsfflLeagueStructureState.plot={scope:laAtlasScope(),page:plot.dataset.mapPage,mode,id,yMode,group};renderLeagueComparison();};
    const mode=plot.querySelector('[data-map-mode]'),club=plot.querySelector('[data-map-club]'),wins=plot.querySelector('[data-map-wins]');
    mode.onchange=()=>{change(mode.value,club?.value,wins.value);window.fsfflMobile?.restorePickerFocus?.(document.querySelector('[data-map-mode]'));};
    if(club)club.onchange=()=>{change(mode.value,club.value,wins.value);window.fsfflMobile?.restorePickerFocus?.(document.querySelector('[data-map-club]'));};
    plot.querySelectorAll('.atlas-map-group-chooser [data-map-team]').forEach(button=>button.onclick=()=>{change(mode.value,button.dataset.mapTeam,wins.value);document.querySelector('.atlas-map-focus h4')?.focus({preventScroll:true});});
    wins.onchange=()=>{change(mode.value,club?.value,wins.value);window.fsfflMobile?.restorePickerFocus?.(document.querySelector('[data-map-wins]'));};
    const chart=plot.querySelector('.club-plot');
    if(chart)chart.onclick=event=>{
      const matrix=chart.getScreenCTM();
      if(!matrix)return;
      const cursor=chart.createSVGPoint();cursor.x=event.clientX;cursor.y=event.clientY;
      const here=cursor.matrixTransform(matrix.inverse());
      // Use the nearest coordinate, not SVG paint order, for overlapping touch targets.
      const nearest=[...chart.querySelectorAll('g[data-map-team],g[data-map-group]')].map(dot=>{
        const hit=dot.querySelector('circle.hit');
        return {dot,d:Math.hypot(here.x-Number(hit.getAttribute('cx')),here.y-Number(hit.getAttribute('cy')))};
      }).filter(v=>v.d<=14).sort((a,b)=>a.d-b.d)[0]?.dot;
      if(!nearest)return;
      if(nearest.dataset.mapGroup){change(mode.value,club?.value,wins.value,nearest.dataset.mapGroup);document.querySelector('.atlas-map-group-chooser button')?.focus({preventScroll:true});}
      else{change(mode.value,nearest.dataset.mapTeam,wins.value);document.querySelector('.atlas-map-focus h4')?.focus({preventScroll:true});}
    };}
  const year=document.querySelector('[data-capital-year]');if(year)year.onchange=()=>{fsfflLeagueStructureState.pickYear=Number(year.value);renderLeagueComparison();window.fsfflMobile?.restorePickerFocus?.(document.querySelector('[data-capital-year]'));};

  document.querySelector('#league-open-market')?.addEventListener('click',()=>{if(typeof setRoute==='function')setRoute('opportunities')});
  document.querySelectorAll('[data-race-sort]').forEach(button=>button.addEventListener('click',()=>{const key=button.dataset.raceSort||'rank';if(fsfflLeagueStructureState.raceSortKey===key){fsfflLeagueStructureState.raceSortDirection=fsfflLeagueStructureState.raceSortDirection==='asc'?'desc':'asc'}else{fsfflLeagueStructureState.raceSortKey=key;fsfflLeagueStructureState.raceSortDirection=(key==='rank'||key==='expected_finish')?'asc':'desc'}renderLeagueComparison()}));
  document.querySelectorAll('[data-position-lens]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.positionLensMode=button.dataset.positionLens==='strength'?'strength':'rank';renderLeagueComparison()}));
  document.querySelectorAll('[data-position-view]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.positionLens=['dynasty','three-year'].includes(button.dataset.positionView)?button.dataset.positionView:'current';fsfflLeagueStructureState.positionLensMode='rank';fsfflLeagueStructureState.selectedRoom=null;renderLeagueComparison();if(fsfflLeagueStructureState.positionLens==='three-year')void laLoadThreeYearRooms();if(fsfflLeagueStructureState.positionLens==='dynasty')void laLoadDynastyRooms()}));
  document.querySelectorAll('[data-mf-owner-team]').forEach(button=>button.onclick=()=>window.fsfflNavigateTo({route:'behavioral_intelligence',ownerTeamId:button.dataset.mfOwnerTeam}));
  document.querySelectorAll('[data-mf-owners]').forEach(button=>button.onclick=()=>setRoute('behavioral_intelligence'));
  document.querySelectorAll('[data-atlas-tab]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.activeTab=button.dataset.atlasTab||'overview';fsfflLeagueStructureState.selectedRoom=null;fsfflLeagueStructureState.selectedPickTeamId=null;renderLeagueComparison()}));
  document.querySelectorAll('[data-room-team][data-room-position]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.selectedRoom={teamId:button.dataset.roomTeam,position:button.dataset.roomPosition};fsfflLeagueStructureState.selectedPickTeamId=null;renderLeagueComparison();if(fsfflLeagueStructureState.positionLens==='dynasty')void laLoadLongTermEvidence()}));
  document.querySelectorAll('[data-atlas-close]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.selectedRoom=null;fsfflLeagueStructureState.selectedPickTeamId=null;renderLeagueComparison()}));
  const valueFocus=leagueComparisonPanel()?.querySelector('[data-atlas-value-focus]');
  if(valueFocus)valueFocus.onchange=()=>{
    fsfflLeagueStructureState.selectedValueTeamId=valueFocus.value;
    renderLeagueComparison();
    window.fsfflMobile?.restorePickerFocus?.(leagueComparisonPanel()?.querySelector('[data-atlas-value-focus]'));
  };
  const valuePlayer=leagueComparisonPanel()?.querySelector('[data-atlas-value-player]');
  if(valuePlayer)valuePlayer.onchange=()=>{
    fsfflLeagueStructureState.editionValuePlayer={scope:laAtlasScope(),teamId:fsfflLeagueStructureState.selectedValueTeamId,id:valuePlayer.value};
    renderLeagueComparison();
    window.fsfflMobile?.restorePickerFocus?.(leagueComparisonPanel()?.querySelector('[data-atlas-value-player]'));
  };
  document.querySelectorAll('[data-value-mode]').forEach(button=>button.addEventListener('click',()=>{
    const mode=button.dataset.valueMode||'difference';
    if(window.fsfflStudioEnabled)fsfflLeagueStructureState.editionValueMode=mode;
    if(mode!=='compare')fsfflLeagueStructureState.valueLensMode=mode;
    renderLeagueComparison();
    leagueComparisonPanel()?.querySelector('[data-value-mode="'+mode+'"]')?.focus({preventScroll:true});
  }));
  document.querySelectorAll('[data-value-team]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.selectedValueTeamId=button.dataset.valueTeam||null;renderLeagueComparison()}));
  document.querySelectorAll('[data-draft-round]').forEach(button=>button.addEventListener('click',()=>{
    fsfflLeagueStructureState.draftRound=Number(button.dataset.draftRound);
    renderLeagueComparison();
    leagueComparisonPanel()?.querySelector('[data-draft-round][aria-pressed="true"]')?.focus({preventScroll:true});
  }));
  document.querySelectorAll('[data-pick-year]').forEach(button=>button.addEventListener('click',()=>{fsfflLeagueStructureState.pickYear=Number(button.dataset.pickYear);renderLeagueComparison()}));
  document.querySelectorAll('[data-pick-team]').forEach(button=>button.addEventListener('click',()=>{
    fsfflLeagueStructureState.selectedPickTeamId=button.dataset.pickTeam||null;fsfflLeagueStructureState.selectedRoom=null;renderLeagueComparison();
    const target=leagueComparisonPanel()?.querySelector('#atlas-capital-team');
    if(target){target.scrollIntoView({block:'center'});target.focus({preventScroll:true});}
  }));
  bindLeagueRaceHeaderScroll();
}
// Advancement is supplied by State. Never pair teams by seed, array order or score.
function laPlayoffBoard(atlas) {
  const games=atlas.winners_bracket, verified=atlas.playoff_path_verified===true;
  const weeks=[...new Set(games.map(g=>g.week))].sort((a,b)=>a-b);
  const rounds=weeks.map(week=>games.filter(g=>g.week===week));
  const teams=atlas.bracket_team_names||{};
  const name=id=>teams[id]||laStanding(id)?.team_name||'Team unlisted';
  const byId=new Map(games.map(g=>[g.game,g]));
  const labels=new Map();
  const title=i=>!verified?'Week '+weeks[i]:i===weeks.length-1?'Championship':
    i===weeks.length-2?'Semifinals':i===0?'Opening round':'Round '+(i+1);
  // Keep the actual branches adjacent even when the provider interleaves games.
  if(verified){
    for(let i=rounds.length-1;i>0;i--){
      const parents=rounds[i].flatMap(g=>[g.left_from,g.right_from]).filter(id=>id!=null);
      rounds[i-1].sort((a,b)=>parents.indexOf(a.game)-parents.indexOf(b.game));
    }
  }
  rounds.forEach((round,i)=>round.forEach((g,j)=>labels.set(g.game,
    (i===weeks.length-2?'Semi ':i===0?'Game ':'R'+(i+1)+' · ')+(j+1))));
  const participants=games.flatMap(g=>[g.left,g.right]).filter(Boolean);
  const managed=fsfflLeagueStructureState.managedTeamId||atlas.managed_team_id;
  const selected=participants.includes(managed)?managed:participants[0];
  function side(game,key,i){
    const id=game[key],from=game[key+'_from'],points=game[key+'_points'];
    const feeder=verified&&from!=null&&byId.has(from);
    const winner=verified&&game.winner===id&&id;
    const bye=verified&&i===1&&from==null;
    const next=feeder?'Winner of '+labels.get(from):'Opponent pending';
    const number=Number.isFinite(points)?'<strong>'+laNum(points,2)+'</strong>':'';
    if(!id)return '<div class="path-side pending"><span>'+laEsc(next)+'</span>'+number+'</div>';
    const mark=winner?'<b aria-label="Winner">✓</b>':bye?'<b>Bye</b>':'';
    const content='<span>'+laEsc(name(id))+'</span>'+mark+number;
    if(!verified)return '<div class="path-side">'+content+'</div>';
    return '<button type="button" class="path-side'+(winner?' won':'')+'" data-path-team="'+laEsc(id)+'" aria-pressed="'+(selected===id)+'">'+content+'</button>';
  }
  function matchup(game,i){
    const last=i===weeks.length-1;
    const parents=verified?[game.left_from,game.right_from].filter(n=>n!=null):[];
    return '<div class="path-game" data-path-game="'+laEsc(game.game)+'" data-from="'+parents.join(' ')+'">'+
      (!verified?'':last?'<div class="path-title">Title game</div>':
        '<div class="path-title">'+labels.get(game.game)+(game.winner?' · Final':'')+'</div>')+
      side(game,'left',i)+side(game,'right',i)+'</div>';
  }
  const body=rounds.map((round,i)=>'<div class="path-round"><div class="path-label">'+
    '<b>'+laEsc(title(i))+'</b>'+(verified?'<span>Week '+laEsc(weeks[i])+'</span>':'')+'</div>'+
    '<div class="path-games">'+round.map(g=>matchup(g,i)).join('')+'</div></div>').join('');
  const champion=verified&&rounds.at(-1)[0].winner;
  const lead=champion?name(champion)+' wins the title':verified?'Road to the title':'Playoff matchups';
  const read=verified?'<div class="path-read" aria-live="polite"></div>':
    '<div class="path-read">Showing reported matchups. The full playoff path is unconfirmed.</div>';
  return '<section aria-label="Playoff bracket" class="bracket-board'+(verified?' linked':'')+
    (rounds.some(r=>r.length>2)?' wide-field':'')+'"><header><div><small>Playoff bracket</small><h2>'+laEsc(lead)+'</h2></div>'+
    (verified?'<span>Tap a team to<br>follow its path</span>':'')+'</header>'+read+
    '<div class="path-tree" style="--rounds:'+weeks.length+'"><svg aria-hidden="true"></svg>'+body+'</div></section>';
}

function laTracePlayoffs(board,id){
  const atlas=laAtlas(),games=atlas.winners_bracket;
  const name=t=>atlas.bracket_team_names?.[t]||laStanding(t)?.team_name||'Team unlisted';
  const match=games.filter(g=>g.left===id||g.right===id).sort((a,b)=>b.week-a.week)[0];
  if(!match)return;
  const opponent=match.left===id?match.right:match.left;
  const next=games.find(g=>g.left_from===match.game||g.right_from===match.game);
  const waiting=next&&(next.left_from===match.game?next.right:next.left);
  let read;
  if(match.winner)read=match.winner===id?' won the championship.':' lost to '+name(match.winner)+' in Week '+match.week+'.';
  else if(!opponent){
    const feeder=games.find(g=>g.game===(match.left===id?match.right_from:match.left_from));
    read=feeder?.left&&feeder.right?' faces the winner of '+name(feeder.left)+' vs '+name(feeder.right)+' in Week '+match.week+'.':
      ' awaits an opponent in Week '+match.week+'.';
  }else read=' faces '+name(opponent)+' in Week '+match.week+'. '+(!next?'The winner takes the title.':
    'The winner '+(waiting?'faces '+name(waiting):'advances')+' in Week '+next.week+'.');
  const reader=board.querySelector('.path-read');
  reader.innerHTML='<strong>'+laEsc(name(id))+'</strong>'+laEsc(read);
  for(const side of board.querySelectorAll('[data-path-team]'))side.setAttribute('aria-pressed',String(side.dataset.pathTeam===id));
  const route=new Set();
  for(const g of [...games].sort((a,b)=>a.week-b.week)){
    if(g.left===id||g.right===id||route.has(g.left_from)||route.has(g.right_from)){
      route.add(g.game);
      if(g.loser===id)break;
    }
  }
  for(const card of board.querySelectorAll('[data-path-game]'))card.classList.toggle('on-route',route.has(Number(card.dataset.pathGame)));
  laConnectGames(board);
}

function laConnectGames(board){
  const tree=board.querySelector('.path-tree'),svg=tree.querySelector('svg');
  const box=tree.getBoundingClientRect();
  const across=getComputedStyle(tree).gridAutoFlow==='column';
  const cards=new Map([...tree.querySelectorAll('[data-path-game]')].map(node=>[node.dataset.pathGame,node]));
  const paths=[];
  if(across||!board.classList.contains('wide-field')){
    for(const card of cards.values()){
      if(!card.dataset.from)continue;
      const b=card.getBoundingClientRect();
      for(const from of card.dataset.from.split(' ')){
        const parent=cards.get(from);
        if(!parent)continue;
        const a=parent.getBoundingClientRect();
        const x=(across?a.right:a.left+a.width/2)-box.left,y=(across?a.top+a.height/2:a.bottom)-box.top;
        const tx=(across?b.left:b.left+b.width/2)-box.left,ty=(across?b.top+b.height/2:b.top)-box.top;
        const d=across?'H'+((x+tx)/2)+'V'+ty+'H'+tx:'V'+(ty-3)+'H'+tx+'V'+ty;
        const lit=parent.classList.contains('on-route')&&card.classList.contains('on-route');
        paths.push('<path class="'+(lit?'lit':'')+'" d="M'+x+' '+y+d+'"/>');
      }
    }
  }
  svg.innerHTML=paths.join('');
  for(const line of svg.querySelectorAll('.lit'))svg.append(line);
}

let laBracketObserver;
function laBindBracket(panel){
  laBracketObserver?.disconnect();
  const board=panel?.querySelector('.bracket-board.linked');
  if(!board)return;
  const selected=board.querySelector('[data-path-team][aria-pressed=true]');
  if(!selected)return;
  laTracePlayoffs(board,selected.dataset.pathTeam);
  board.onclick=e=>{
    const side=e.target.closest('[data-path-team]');
    if(side)laTracePlayoffs(board,side.dataset.pathTeam);
  };
  laBracketObserver=new ResizeObserver((_,observer)=>{
    if(!board.isConnected)observer.disconnect();
    else laConnectGames(board);
  });
  laBracketObserver.observe(board.querySelector('.path-tree'));
}

function laWinnersBracket(){
  const atlas=laAtlas(), games=atlas.winners_bracket||[];
  if(!games.length)return '';
  if(window.fsfflStudioEnabled)return laPlayoffBoard(atlas);
  const names=atlas.bracket_team_names||{};
  const side=(id,points)=>laEsc(names[id]||'To be decided')+(Number.isFinite(points)?' '+points.toFixed(2):'');
  return '<section class="league-section"><h3>Playoff bracket</h3>'+games.map(g=>
    '<p>Week '+laEsc(String(g.week))+' · '+side(g.left,g.left_points)+' vs '+side(g.right,g.right_points)+'</p>'
  ).join('')+'</section>';
}
function renderLeagueComparison(){
  const panel=leagueComparisonPanel();if(!panel)return;const views=fsfflLeagueStructureState.views;
  laConsumeDeepLinkIntent();
  if(!views.length||!fsfflLeagueStructureState.atlas){panel.innerHTML=laWinnersBracket()||'<p class="eyebrow">League Atlas</p><h2>No governed league structure is available yet.</h2><p class="lead">Load current league evidence from Home, then return here.</p>';laBindBracket(panel);return}
  panel.classList.add('league-structure-panel','league-atlas-north-star');
  const freshness=fsfflLeagueStructureState.atlas?.intelligence_freshness||{};
  const staleBanner=freshness.stale?'<aside class="league-last-good-status" role="status"><strong>State current · last-good intelligence</strong><span>Derived fields as of '+laEsc(freshness.served_as_of||'last-good snapshot')+'.</span></aside>':'';
  const bracket=(!window.fsfflStudioEnabled||fsfflLeagueStructureState.activeTab==='overview')?laWinnersBracket():'';
  panel.innerHTML=staleBanner+laAtlasHeader()+'<main class="league-atlas-content">'+bracket+laActiveTab()+laEvidenceDetail()+'</main>'+laRoomDrawer()+(window.fsfflStudioEnabled&&fsfflLeagueStructureState.activeTab==='picks'?'':laPickDrawer());
  laBindBracket(panel);bindLeagueActions();setTimeout(laApplyDeepLinkFocus,0);laRecordDynastyUsefulRender();
}
function laRecordDynastyUsefulRender(){
  if(window.fsfflJourneyUsefulRenderRecorded)return;
  const rooms=fsfflLeagueStructureState.dynastyRooms,atlas=fsfflLeagueStructureState.atlas;
  if(fsfflLeagueStructureState.positionLens!=='dynasty'||fsfflLeagueStructureState.dynastyRoomStatus!=='ready'||!rooms||!atlas)return;
  if(rooms.league_state_id!==atlas.league_state_id||rooms.publication_generation_id!==atlas.publication_generation_id)return;
  requestAnimationFrame(()=>{
    if(window.fsfflJourneyUsefulRenderRecorded||document.visibilityState!=='visible')return;
    const panel=leagueComparisonPanel(),lens=panel?.querySelector('[data-position-view="dynasty"].active'),rankCells=panel?.querySelectorAll('.league-edge-map [data-room-team]')||[];
    const visible=Boolean(panel&&panel.getBoundingClientRect().width>0&&lens&&rankCells.length>0);
    if(!visible)return;
    window.fsfflJourneyUsefulRenderRecorded=true;
    const memory=performance.memory;
    if(typeof window.fsfflJourneyEvent==='function'){
      window.fsfflJourneyEvent('first_useful_dynasty_render',{outcome:'visible_exact_generation',visible:true,target_state_id:atlas.league_state_id,served_state_id:rooms.league_state_id,publication_generation_id:rooms.publication_generation_id,first_useful_render_ms:Math.round(performance.now()-(window.fsfflJourneyStartedAt||performance.timeOrigin)),memory_supported:Boolean(memory&&Number.isFinite(memory.usedJSHeapSize)),memory_heap_bytes:memory&&Number.isFinite(memory.usedJSHeapSize)?memory.usedJSHeapSize:0,row_count:rankCells.length});
      window.fsfflFlushJourney?.();
    }
  });
}
async function loadLeagueValueLenses(){
  const requestId=++fsfflLeagueValueLensRequestId;
  const requestedStateId=fsfflLeagueStructureState.atlas?.league_state_id||null;
  const requestedGeneration=fsfflLeagueStructureState.atlas?.publication_generation_id||null;
  const stillCurrent=(payloadGeneration=requestedGeneration)=>laValueLensResponseMatches(requestId,fsfflLeagueValueLensRequestId,requestedStateId,fsfflLeagueStructureState.atlas?.league_state_id||null,requestedGeneration,fsfflLeagueStructureState.atlas?.publication_generation_id||null,payloadGeneration);
  fsfflLeagueStructureState.valueStatus='loading';renderLeagueComparison();
  for(let attempt=0;attempt<80;attempt+=1){
    window.fsfflJourneyEvent?.('value_lens_attempt',{attempt:attempt+1,target_state_id:requestedStateId||'',publication_generation_id:requestedGeneration||''});
    try{
      const payload=await api('/api/league/value-lenses');
      if(!stillCurrent(payload?.publication_generation_id||null))return;
      if(payload?.status==='loading'||payload?.build_status==='queued'||payload?.build_status==='running'){
        const retryWaitMs=Number(payload?.retry_after_ms)||1500;window.fsfflJourneyEvent?.('value_lens_retry_wait',{outcome:'building',attempt:attempt+1,retry_wait_ms:retryWaitMs,target_state_id:requestedStateId||'',publication_generation_id:requestedGeneration||''});await new Promise(resolve=>setTimeout(resolve,retryWaitMs));if(!stillCurrent())return;continue;
      }
      fsfflLeagueStructureState.valueLenses=payload;fsfflLeagueStructureState.valueStatus=payload?.status||'ready';fsfflLeagueStructureState.valueError=null;renderLeagueComparison();return;
    }catch(error){
      if(!stillCurrent())return;
      fsfflLeagueStructureState.valueLenses=null;fsfflLeagueStructureState.valueStatus='unavailable';fsfflLeagueStructureState.valueError=error.message||String(error);renderLeagueComparison();return;
    }
  }
  if(stillCurrent()){fsfflLeagueStructureState.valueStatus='unavailable';fsfflLeagueStructureState.valueError='Governed value-lens preparation did not complete within the bounded polling window.';renderLeagueComparison()}
}
let fsfflThreeYearRequestId=0;
async function laLoadThreeYearRooms(){
  const atlas=fsfflLeagueStructureState.atlas,requestedStateId=atlas?.league_state_id,requestedGeneration=atlas?.publication_generation_id;
  if(!requestedStateId||!requestedGeneration||fsfflLeagueStructureState.threeYearStatus==='loading')return;
  const cached=fsfflLeagueStructureState.threeYearRooms;
  if(cached?.league_state_id===requestedStateId&&cached?.publication_generation_id===requestedGeneration)return;
  const requestId=++fsfflThreeYearRequestId;
  const current=()=>laAtlasEvidenceRequestMatches(requestId,fsfflThreeYearRequestId,requestedStateId,fsfflLeagueStructureState.atlas?.league_state_id,requestedGeneration,fsfflLeagueStructureState.atlas?.publication_generation_id);
  const abandon=()=>{if(requestId===fsfflThreeYearRequestId&&fsfflLeagueStructureState.threeYearStatus==='loading')fsfflLeagueStructureState.threeYearStatus='idle';};
  fsfflLeagueStructureState.threeYearStatus='loading';renderLeagueComparison();
  for(let attempt=0;attempt<3;attempt+=1){
    try{
      const query=new URLSearchParams({state_id:requestedStateId,publication_generation_id:requestedGeneration});
      const payload=await api(`/api/league/three-year-position-rooms?${query}`);
      if(!current()){abandon();return;}
      if(payload?.status==='superseded'){
        fsfflLeagueStructureState.threeYearStatus='idle';
        if(typeof loadContext==='function')await loadContext();
        return;
      }
      if(payload?.league_state_id!==requestedStateId||payload?.publication_generation_id!==requestedGeneration)throw new Error('3-Year publication mismatch');
      if(payload.status==='preparing'&&attempt<2){await new Promise(resolve=>setTimeout(resolve,1500));if(!current()){abandon();return;}continue;}
      if(payload.status!=='ready'||!Array.isArray(payload.rooms))throw new Error('3-Year room evidence unavailable');
      fsfflLeagueStructureState.threeYearRooms=payload;
      fsfflLeagueStructureState.threeYearStatus=payload.dynasty_rank_readiness?.status==='incomplete'?'incomplete':'ready';
      renderLeagueComparison();return;
    }catch(error){
      if(!current()){abandon();return;}
      // A transient Safari GET failure must not permanently blank the chart.
      if(error instanceof TypeError&&attempt<2){await new Promise(resolve=>setTimeout(resolve,750*(attempt+1)));if(!current()){abandon();return;}continue;}
      fsfflLeagueStructureState.threeYearRooms=null;fsfflLeagueStructureState.threeYearStatus='unavailable';renderLeagueComparison();return;
    }
  }
}
function laThreeYearRoomDrawer(room){
  const view=fsfflLeagueStructureState.views.find(row=>row.team_id===room.teamId);if(!view)return'';
  const rank=laDynastyRoom(room.teamId,room.position),values=new Map((fsfflLeagueStructureState.threeYearRooms?.players||[]).map(row=>[row.player_id,row]));
  const players=(view.players||[]).filter(row=>row.position===room.position).map(row=>{const evidence=values.get(row.player_id),assumption=evidence?.input_assumption?'<small>Input assumption · '+laEsc(evidence.input_assumption)+'</small>':'';return '<button type="button" data-player-intelligence-id="'+laEsc(row.player_id)+'"><span><strong>'+laEsc(row.full_name)+'</strong><small>3-Year Intrinsic · raw economic value</small>'+assumption+'</span><span><b>'+laNum(evidence?.raw_intrinsic_value,2)+'</b></span></button>'}).join('');
  return '<aside class="atlas-drawer"><button type="button" data-atlas-close class="atlas-drawer-close" aria-label="Close">×</button><header><p class="eyebrow">3-Year Intrinsic</p><h3>'+laEsc(view.display_name)+' · '+laEsc(room.position)+'</h3></header><p>Room raw value: '+laNum(rank?.room_raw,2)+' · League rank: '+(typeof rank?.league_rank==='number'?'#'+rank.league_rank:'Unavailable')+'</p><p>Sum of existing discounted Y1–Y3 Shapley values. Unavailable player evidence is shown as a dash. Market, Career later horizons and player display indexes do not enter this sum.</p><div class="atlas-player-room">'+players+'</div></aside>';
}
async function laLoadDynastyRooms(){
  const requestedStateId=fsfflLeagueStructureState.atlas?.league_state_id||null;
  const requestedGeneration=fsfflLeagueStructureState.atlas?.publication_generation_id||null;
  if(fsfflLeagueStructureState.dynastyRoomStatus==='loading')return;
  if(['ready','incomplete'].includes(fsfflLeagueStructureState.dynastyRoomStatus)&&requestedGeneration&&fsfflLeagueStructureState.dynastyRooms?.league_state_id===requestedStateId&&fsfflLeagueStructureState.dynastyRooms?.publication_generation_id===requestedGeneration)return;
  const requestId=++fsfflLeagueDynastyRoomsRequestId;
  const stillCurrent=()=>laAtlasEvidenceRequestMatches(requestId,fsfflLeagueDynastyRoomsRequestId,requestedStateId,fsfflLeagueStructureState.atlas?.league_state_id||null,requestedGeneration,fsfflLeagueStructureState.atlas?.publication_generation_id||null);
  const abandonSuperseded=()=>{if(requestId===fsfflLeagueDynastyRoomsRequestId||fsfflLeagueDynastyRoomsLoadingRequestId!==requestId)return;fsfflLeagueDynastyRoomsLoadingRequestId=0;if(fsfflLeagueStructureState.dynastyRoomStatus==='loading')fsfflLeagueStructureState.dynastyRoomStatus='idle';const atlasGeneration=fsfflLeagueStructureState.atlas?.publication_generation_id||null;if(fsfflLeagueStructureState.positionLens==='dynasty'&&atlasGeneration!==requestedGeneration){renderLeagueComparison();void laLoadDynastyRooms()}return};
  fsfflLeagueDynastyRoomsLoadingRequestId=requestId;fsfflLeagueStructureState.dynastyRoomStatus='loading';renderLeagueComparison();
  for(let attempt=0;attempt<20;attempt+=1){
    if(typeof window.fsfflJourneyEvent==='function')window.fsfflJourneyEvent('dynasty_attempt',{attempt:attempt+1,target_state_id:requestedStateId||'',publication_generation_id:requestedGeneration||''});
    let lastResponse=null;
    try{
      const query=new URLSearchParams({state_id:requestedStateId||'',publication_generation_id:requestedGeneration||''});
      const payload=await api(`/api/league/dynasty-position-rooms?${query}`);lastResponse=payload;
      if(!stillCurrent()){abandonSuperseded();return;}
      if(payload?.status==='superseded'){
        window.fsfflJourneyEvent?.('dynasty_publication_superseded',{outcome:'superseded',target_state_id:requestedStateId||'',superseding_state_id:payload.superseding_state_id||'',superseding_publication_generation_id:payload.superseding_publication_generation_id||'',handoff_to_generation:payload.superseding_publication_generation_id||''});
        fsfflLeagueDynastyRoomsLoadingRequestId=0;fsfflLeagueStructureState.dynastyRooms=null;fsfflLeagueStructureState.dynastyRoomStatus='idle';renderLeagueComparison();
        if(typeof loadContext!=='function'||!await loadContext())throw new Error('The Atlas publication advanced; refresh Product Context to promote Atlas before retrying Dynasty.');
        return;
      }
      if(payload?.league_state_id&&payload.league_state_id!==requestedStateId){window.fsfflJourneyEvent?.('dynasty_state_mismatch',{outcome:'failure',target_state_id:requestedStateId||'',served_state_id:payload.league_state_id||'',publication_generation_id:payload.publication_generation_id||''});throw new Error('Career-forward room evidence belongs to a different league State')}
      if(requestedGeneration&&payload?.publication_generation_id!==requestedGeneration){window.fsfflJourneyEvent?.('dynasty_generation_mismatch',{outcome:'failure',target_state_id:requestedStateId||'',served_state_id:payload?.league_state_id||'',publication_generation_id:payload?.publication_generation_id||'',handoff_to_generation:requestedGeneration});throw new Error('Career-forward room evidence belongs to a different publication generation')}
      if(payload?.status==='preparing'||payload?.status==='building'||payload?.build_status==='queued'||payload?.build_status==='running'){
        fsfflLeagueStructureState.dynastyRoomStatus='building';renderLeagueComparison();
        const retryWaitMs=Number(payload?.retry_after_ms)||1500;window.fsfflJourneyEvent?.('dynasty_retry_wait',{outcome:'building',attempt:attempt+1,retry_wait_ms:retryWaitMs,target_state_id:requestedStateId||'',publication_generation_id:requestedGeneration||''});await new Promise(resolve=>setTimeout(resolve,retryWaitMs));if(!stillCurrent()){abandonSuperseded();return;}continue;
      }
      if(payload?.status!=='ready'||!Array.isArray(payload?.rooms))throw new Error(payload?.reason||'Holistic career-forward room evidence is unavailable');
      fsfflLeagueStructureState.dynastyRooms=payload;const rankIncomplete=payload?.dynasty_rank_readiness?.status==='incomplete';const lastGood=payload?.dynasty_evidence_status==='last_good'||payload?.intelligence_freshness?.stale;fsfflLeagueStructureState.dynastyRoomStatus=lastGood?(rankIncomplete?'last-good-incomplete':'last-good'):(rankIncomplete?'incomplete':'ready');window.fsfflJourneyEvent?.('dynasty_evidence_loaded',{outcome:fsfflLeagueStructureState.dynastyRoomStatus,target_state_id:requestedStateId||'',served_state_id:payload?.league_state_id||'',publication_generation_id:payload?.publication_generation_id||'',attempt:attempt+1});renderLeagueComparison();return;
    }catch(error){
      if(!stillCurrent()){window.fsfflJourneyEvent?.('dynasty_request_abandoned',{outcome:'superseded',attempt:attempt+1,target_state_id:requestedStateId||'',served_state_id:lastResponse?.league_state_id||'',publication_generation_id:lastResponse?.publication_generation_id||''});abandonSuperseded();return;}
      const mismatch=String(error?.message||'').includes('different publication generation')?'generation_mismatch':String(error?.message||'').includes('different league State')?'state_mismatch':'unavailable';window.fsfflJourneyFailureRecorded=true;window.fsfflJourneyEvent?.('dynasty_request_failed',{outcome:mismatch,attempt:attempt+1,target_state_id:requestedStateId||'',served_state_id:lastResponse?.league_state_id||'',publication_generation_id:lastResponse?.publication_generation_id||''});window.fsfflFlushJourney?.();
      fsfflLeagueStructureState.dynastyRooms=null;fsfflLeagueStructureState.dynastyRoomStatus='unavailable';renderLeagueComparison();return;
    }
  }
  if(!stillCurrent()){abandonSuperseded();return;}
  fsfflLeagueStructureState.dynastyRoomStatus='building';renderLeagueComparison();
}
async function laLoadLongTermEvidence(){
  if(!['idle','building','unavailable'].includes(fsfflLeagueStructureState.longTermStatus))return;
  const requestedStateId=fsfflLeagueStructureState.atlas?.league_state_id||null;
  const requestedGeneration=fsfflLeagueStructureState.atlas?.publication_generation_id||null;
  if(fsfflLeagueStructureState.atlas?.intelligence_freshness?.stale){fsfflLeagueStructureState.longTermEvidence=null;fsfflLeagueStructureState.longTermStatus='stale';renderLeagueComparison();return}
  const requestId=++fsfflLeagueLongTermRequestId;
  const stillCurrent=()=>laAtlasEvidenceRequestMatches(requestId,fsfflLeagueLongTermRequestId,requestedStateId,fsfflLeagueStructureState.atlas?.league_state_id||null,requestedGeneration,fsfflLeagueStructureState.atlas?.publication_generation_id||null);
  fsfflLeagueStructureState.longTermStatus='loading';renderLeagueComparison();
  try{
    const payload=await api('/api/value/long-term-intrinsic-shadow-v1');
    if(!stillCurrent())return;
    if(fsfflLeagueStructureState.atlas?.intelligence_freshness?.stale){fsfflLeagueStructureState.longTermEvidence=null;fsfflLeagueStructureState.longTermStatus='stale';renderLeagueComparison();return}
    if(payload?.status==='building'||payload?.build_status==='queued'||payload?.build_status==='running'){
      fsfflLeagueStructureState.longTermStatus='building';renderLeagueComparison();return;
    }
    if(payload?.league_state_id!==requestedStateId){fsfflLeagueStructureState.longTermEvidence=null;fsfflLeagueStructureState.longTermStatus='stale';renderLeagueComparison();return}
    if(!Array.isArray(payload?.estimates))throw new Error('Long-Term Intrinsic estimates are unavailable');
    fsfflLeagueStructureState.longTermEvidence=Object.fromEntries(payload.estimates.map(row=>[row.player_id,row]));
    fsfflLeagueStructureState.longTermStatus='ready';renderLeagueComparison();
  }catch(_error){if(!stillCurrent())return;fsfflLeagueStructureState.longTermEvidence=null;fsfflLeagueStructureState.longTermStatus='unavailable';renderLeagueComparison()}
}
function laAtlasPayloadsAligned(atlasPayload,teamViewsPayload,requestedStateId,expectedGeneration=null){
  if(!atlasPayload?.league_state_id||atlasPayload.league_state_id!==teamViewsPayload?.league_state_id)return false;
  if(requestedStateId&&atlasPayload.league_state_id!==requestedStateId)return false;
  const atlasGeneration=atlasPayload.publication_generation_id||null;
  const teamViewsGeneration=teamViewsPayload.publication_generation_id||null;
  if(atlasGeneration!==teamViewsGeneration)return false;
  return !expectedGeneration||(atlasGeneration===expectedGeneration&&teamViewsGeneration===expectedGeneration);
}
function laValueLensResponseMatches(requestId,currentRequestId,requestedStateId,currentStateId,requestedGeneration,currentGeneration,payloadGeneration){
  if(requestId!==currentRequestId||requestedStateId!==currentStateId||requestedGeneration!==currentGeneration)return false;
  return payloadGeneration===requestedGeneration;
}
function laAtlasContextTarget(context,force=false,requestedGeneration=null){
  const readiness=context?.capability_readiness||{},served=readiness.served_last_good||{};
  const usingLastGood=!force&&readiness.overall_status==='rebuilding'&&served.available===true&&served.league_state_id&&served.publication_generation_id;
  return {
    canonicalStateId:context?.state_id||null,
    stateId:usingLastGood?served.league_state_id:(context?.state_id||null),
    generationId:requestedGeneration||(usingLastGood?served.publication_generation_id:(readiness.publication?.generation_id||context?.publication_generation_id||null)),
  };
}
let fsfflLeagueValueLensRequestId=0;
let fsfflLeagueDynastyRoomsRequestId=0;
let fsfflLeagueDynastyRoomsLoadingRequestId=0;
let fsfflLeagueLongTermRequestId=0;
function laAtlasEvidenceRequestMatches(requestId,currentRequestId,requestedStateId,currentStateId,requestedGeneration,currentGeneration){
  return requestId===currentRequestId&&requestedStateId===currentStateId&&requestedGeneration===currentGeneration;
}
function laHandlePublishedIntelligence(){
  if(state?.route!=='league'||!fsfflLeagueStructureState.atlas)return;
  const target=laAtlasContextTarget(state?.context||{},false,null);
  const currentGeneration=fsfflLeagueStructureState.atlas?.publication_generation_id||null;
  const currentStateId=fsfflLeagueStructureState.atlas?.league_state_id||null;
  if(target.generationId&&target.stateId&&(target.generationId!==currentGeneration||target.stateId!==currentStateId)){
    void loadFsfflLeagueComparison({force:true,expectedGeneration:target.generationId});
  }
}
window.addEventListener('fsffl:intelligence-status-updated',laHandlePublishedIntelligence);
async function loadFsfflLeagueComparison(options={}){
  const force=options?.force===true,target=laAtlasContextTarget(state?.context,force,options?.expectedGeneration||null);
  const expectedGeneration=target.generationId,expectedStateId=target.stateId;
  if(fsfflLeagueComparisonLoadPromise){
    await fsfflLeagueComparisonLoadPromise;
    if(fsfflLeagueStructureState.atlas?.publication_generation_id===expectedGeneration&&fsfflLeagueStructureState.atlas?.league_state_id===expectedStateId)return;
  }
  const request=fetchFsfflLeagueComparison({force,expectedGeneration});
  fsfflLeagueComparisonLoadPromise=request;
  try{return await request}
  finally{if(fsfflLeagueComparisonLoadPromise===request)fsfflLeagueComparisonLoadPromise=null}
}
async function fetchFsfflLeagueComparison({force=false,expectedGeneration=null}={}){
  const panel=leagueComparisonPanel();if(!panel)return;
  if(!state?.context?.league_id){panel.innerHTML='<p class="eyebrow">League Atlas</p><h2>Connect a league first.</h2><p class="lead">Load a league from Home to see its competitive landscape.</p>';return}
  const context=state?.context||{},contextStateId=context.state_id||null;
  const target=laAtlasContextTarget(context,force,expectedGeneration);
  const stateId=target.stateId;
  const started=typeof performance!=='undefined'&&typeof performance.now==='function'?performance.now():Date.now();
  expectedGeneration=target.generationId;
  const atlasGeneration=fsfflLeagueStructureState.atlas?.publication_generation_id||null;
  const publicationMatches=expectedGeneration===atlasGeneration;
  if(!force&&publicationMatches&&fsfflLeagueStructureState.atlas&&stateId&&fsfflLeagueStructureState.atlas.league_state_id===stateId&&fsfflLeagueStructureState.views.length){
    const ended=typeof performance!=='undefined'&&typeof performance.now==='function'?performance.now():Date.now();fsfflLeagueStructureState.warmMs=Math.max(0,ended-started);renderLeagueComparison();if(!fsfflLeagueStructureState.valueLenses&&fsfflLeagueStructureState.valueStatus!=='loading')void loadLeagueValueLenses();return;
  }
  panel.innerHTML='<div class="atlas-loading"><i></i><strong>League Atlas</strong><span>Loading State, Simulation and league structure independently of Intrinsic.</span></div>';
  try{
    let atlasPayload=null,teamViewsPayload=null;
    for(let attempt=0;attempt<3;attempt+=1){
      window.fsfflJourneyEvent?.('atlas_alignment_attempt',{attempt:attempt+1,target_state_id:stateId||'',publication_generation_id:expectedGeneration||''});
      const results=await Promise.all([api('/api/league/atlas'),api('/api/league/team-views')]);
      if(laAtlasPayloadsAligned(results[0],results[1],stateId,expectedGeneration)){atlasPayload=results[0];teamViewsPayload=results[1];break}
      if(attempt<2){window.fsfflJourneyEvent?.('atlas_alignment_retry_wait',{attempt:attempt+1,retry_wait_ms:150,target_state_id:stateId||'',publication_generation_id:expectedGeneration||''});await new Promise(resolve=>setTimeout(resolve,150))}
    }
    if(!leagueComparisonPanel())return;
    const latestContext=state?.context||{},latestTarget=laAtlasContextTarget(latestContext,force,null);
    if(!atlasPayload||!teamViewsPayload||atlasPayload.league_state_id!==stateId||latestContext.state_id!==contextStateId||latestTarget.stateId!==stateId||latestTarget.generationId!==expectedGeneration)throw new Error('League State changed while the Atlas and roster views were loading. Reload to align the evidence.');
    if(expectedGeneration&&atlasPayload.publication_generation_id!==expectedGeneration){
      throw new Error('League Atlas is waiting for the matching published intelligence generation.');
    }
    const retainedViewState=force?{
      activeTab:fsfflLeagueStructureState.activeTab,
      positionLens:fsfflLeagueStructureState.positionLens,
      positionLensMode:fsfflLeagueStructureState.positionLensMode,
      raceSortKey:fsfflLeagueStructureState.raceSortKey,
      raceSortDirection:fsfflLeagueStructureState.raceSortDirection,
      selectedValueTeamId:fsfflLeagueStructureState.selectedValueTeamId,
      selectedRoom:fsfflLeagueStructureState.selectedRoom,
      selectedPickTeamId:fsfflLeagueStructureState.selectedPickTeamId,
      pickYear:fsfflLeagueStructureState.pickYear,
    }:null;
    fsfflLeagueDynastyRoomsRequestId+=1;fsfflLeagueLongTermRequestId+=1;fsfflThreeYearRequestId+=1;
    fsfflLeagueStructureState.atlas=atlasPayload;fsfflLeagueStructureState.views=teamViewsPayload.team_views||[];fsfflLeagueStructureState.currentPositionDepth=teamViewsPayload.current_position_depth||null;
    fsfflLeagueStructureState.valueLenses=null;fsfflLeagueStructureState.valueStatus='idle';fsfflLeagueStructureState.valueError=null;fsfflLeagueStructureState.longTermEvidence=null;fsfflLeagueStructureState.longTermStatus='idle';fsfflLeagueStructureState.dynastyRooms=null;fsfflLeagueStructureState.dynastyRoomStatus='idle';fsfflLeagueStructureState.threeYearRooms=null;fsfflLeagueStructureState.threeYearStatus='idle';fsfflLeagueStructureState.positionLens=retainedViewState?.positionLens||'current';fsfflLeagueStructureState.positionLensMode=retainedViewState?.positionLensMode||'rank';
    fsfflLeagueStructureState.managedTeamId=state?.context?.team_id||fsfflLeagueStructureState.atlas?.managed_team_id||null;
    fsfflLeagueStructureState.activeTab=retainedViewState?.activeTab||'overview';
    fsfflLeagueStructureState.raceSortKey=retainedViewState?.raceSortKey||'rank';fsfflLeagueStructureState.raceSortDirection=retainedViewState?.raceSortDirection||'asc';
    fsfflLeagueStructureState.selectedValueTeamId=retainedViewState?.selectedValueTeamId||null;
    fsfflLeagueStructureState.selectedRoom=retainedViewState?.selectedRoom||null;fsfflLeagueStructureState.selectedPickTeamId=retainedViewState?.selectedPickTeamId||null;
    fsfflLeagueStructureState.pickYear=retainedViewState?.pickYear||fsfflLeagueStructureState.atlas?.pick_map?.seasons?.[0]||null;
    if(!force){fsfflLeagueStructureState.selectedRoom=null;fsfflLeagueStructureState.selectedPickTeamId=null}
    const ended=typeof performance!=='undefined'&&typeof performance.now==='function'?performance.now():Date.now();fsfflLeagueStructureState.loadMs=Math.max(0,ended-started);
    renderLeagueComparison();void loadLeagueValueLenses();
    if(fsfflLeagueStructureState.positionLens==='three-year')void laLoadThreeYearRooms();if(fsfflLeagueStructureState.positionLens==='dynasty')void laLoadDynastyRooms();
    if(fsfflLeagueStructureState.positionLens==='dynasty'&&fsfflLeagueStructureState.selectedRoom)void laLoadLongTermEvidence();
  }catch(error){if(!leagueComparisonPanel())return;panel.innerHTML='<p class="eyebrow">League Atlas</p><h2>Unable to load league intelligence.</h2><p class="lead">'+laEsc(error.message||error)+'</p><p class="lead">Missing evidence is never replaced with a decorative score.</p>'}
}
function installLeagueComparisonStyles(){
  if(!document.querySelector('link[data-fsffl-league-atlas-css]')){const link=document.createElement('link');link.rel='stylesheet';link.dataset.fsfflLeagueAtlasCss='true';link.href='/static/league_atlas.css?v=20261007-atlas-css-bdc09eb36b88';document.head.appendChild(link)}
  if(document.querySelector('#fsffl-league-atlas-v1-style'))return;
  const style=document.createElement('style');style.id='fsffl-league-atlas-v1-style';
  style.textContent='.league-last-good-status{display:flex;align-items:center;gap:7px;min-height:28px;padding:5px 8px;margin:0 0 8px;border:1px solid #765526;border-radius:8px;background:rgba(155,106,42,.07);color:#d7bc8c;font-size:9px;line-height:1.25}.league-last-good-status strong{white-space:nowrap}.league-last-good-status span{color:#bda77f;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.league-structure-panel{padding:0!important;background:transparent!important;border:0!important;box-shadow:none!important}.atlas-deep-link-focus{box-shadow:inset 0 0 0 2px #38bdf8!important;background-color:rgba(56,189,248,.12)!important}.league-structure-hero{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(280px,.85fr);gap:16px;margin-bottom:16px}.league-structure-hero>div:first-child,.league-takeaway,.league-section,.league-pressure,.league-detail{border:1px solid var(--line);border-radius:18px;background:linear-gradient(145deg,#0b1424,#09101d);box-shadow:0 16px 34px rgba(0,0,0,.16)}.league-structure-hero>div:first-child{padding:22px}.league-takeaway{padding:20px;display:flex;flex-direction:column;justify-content:center;gap:8px}.league-takeaway span,.league-section-heading>small,.league-value-toolbar>span{color:var(--muted);font-size:10px}.league-section{padding:18px;margin:14px 0}.league-section-heading{display:flex;justify-content:space-between;align-items:end;gap:16px;margin-bottom:14px}.league-edge-matrix{overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch;border:1px solid var(--line);border-radius:14px;position:relative}.league-edge-row{display:grid;grid-auto-flow:row;border-top:1px solid var(--line)}.league-edge-row:first-child{border-top:0}.league-edge-row.header{font-size:10px;color:var(--muted);text-transform:uppercase}.league-edge-row.header>span{white-space:nowrap;overflow:visible}.league-edge-row.header>span:not(:first-child){display:flex;align-items:center;justify-content:center;text-align:center}.league-edge-row>span{padding:9px 10px;box-sizing:border-box;min-width:0}.league-edge-row>span:first-child{position:sticky;left:0;z-index:2;background:#09111e;border-right:1px solid var(--line)}.league-edge-row.header>span:first-child{z-index:3}.league-edge-row.managed>span:first-child{background:#0c1928}.league-edge-cell{display:flex;align-items:center;justify-content:center;gap:5px;border-left:1px solid var(--line);min-width:0;white-space:nowrap}.league-edge-cell small{font-size:9px;color:var(--muted)}.league-edge-cell.elite{background:rgba(54,211,153,.13)}.league-edge-cell.strong{background:rgba(78,156,255,.10)}.league-edge-cell.weak{background:rgba(239,103,103,.08)}.league-edge-team{display:grid}.league-edge-team small{color:#63aafc;font-size:9px}.league-edge-row.managed{background:rgba(46,142,255,.05)}.league-value-toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:10px}.league-value-modes{display:flex;gap:6px;flex-wrap:wrap}.league-value-modes button{border:1px solid var(--line);border-radius:999px;background:#08101c;color:var(--muted);padding:7px 10px;font-size:10px;font-weight:700}.league-value-modes button.active{color:#fff;border-color:#3d83c9;background:#10243a}.league-value-axis{display:grid;grid-template-columns:1fr 1fr 1fr;padding:0 8px 5px 150px;color:var(--muted);font-size:9px}.league-value-axis span:nth-child(2){text-align:center}.league-value-axis span:last-child{text-align:right}.league-value-grid{border:1px solid var(--line);border-radius:14px;overflow:hidden}.league-value-row{width:100%;display:grid;grid-template-columns:140px minmax(0,1fr);gap:10px;align-items:center;border:0;border-top:1px solid var(--line);background:#09111e;color:inherit;padding:9px 10px;text-align:left}.league-value-row:first-child{border-top:0}.league-value-row.selected{box-shadow:inset 0 0 0 1px #3d83c9}.league-value-team{display:grid;min-width:0}.league-value-team strong{font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.league-value-team small{font-size:9px;color:var(--muted)}.league-value-strip{position:relative;height:22px;border-left:1px solid var(--line);border-right:1px solid var(--line);background:linear-gradient(90deg,transparent 49.7%,rgba(255,255,255,.12) 50%,transparent 50.3%)}.league-value-dot{position:absolute;top:50%;width:7px;height:7px;border-radius:50%;transform:translate(-50%,-50%);background:#7ca8db}.league-value-dot.pos-rb{background:#8ee0bd}.league-value-dot.pos-wr{background:#d6a5ff}.league-value-dot.pos-te{background:#f2cc7e}.league-value-detail{margin-top:10px;border:1px solid var(--line);border-radius:12px;padding:11px}.league-value-detail>div:first-child{display:flex;justify-content:space-between}.league-value-player-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:8px}.league-value-player{display:grid;grid-template-columns:minmax(0,1fr) repeat(3,auto);gap:8px;align-items:center;border:1px solid var(--line);border-radius:9px;padding:8px}.league-value-player>div,.league-value-player>span{display:grid}.league-value-player>span{text-align:right}.league-value-player small{font-size:8px;color:var(--muted)}.league-pressure{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(240px,.9fr) auto;gap:16px;align-items:center;padding:18px;margin:14px 0}.league-pressure p{color:var(--muted);font-size:11px}.league-supply-list{display:grid;gap:6px}.league-supply-team{display:grid;grid-template-columns:auto 1fr auto;gap:8px;font-size:10px}.league-two-column{display:grid;grid-template-columns:1fr 1fr;gap:14px}.league-state-lanes,.league-age-track,.league-pick-band{display:grid;gap:7px}.league-state-lane,.league-age-row,.league-depth-row{border:1px solid var(--line);border-radius:10px;padding:9px}.league-state-lane>div:first-child{display:flex;justify-content:space-between}.league-team-chips{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}.league-team-chip{border:1px solid var(--line);border-radius:999px;padding:4px 7px}.league-team-chip small{font-size:8px;color:var(--muted)}.league-age-row{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:10px}.league-age-reading{display:grid;text-align:right}.league-age-reading span{font-size:8px;color:var(--muted)}.league-pick-row{display:grid;grid-template-columns:minmax(120px,1fr) minmax(120px,2fr) auto;gap:10px;align-items:center}.league-pick-row>div{display:grid}.league-pick-row small{font-size:8px;color:var(--muted)}.league-pick-row>i{height:8px;border-radius:999px;background:#08101c;border:1px solid var(--line);overflow:hidden}.league-pick-row>i>b{display:block;height:100%;background:#4e9cff}.league-detail{margin:14px 0}.league-detail summary{padding:15px 18px;font-weight:700}.league-detail>p,.league-evidence-copy{padding:0 18px 16px;color:var(--muted);font-size:11px;line-height:1.5}.league-depth-grid{padding:0 18px 18px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.league-depth-row{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:10px}.league-depth-row>span{display:grid;text-align:right}.league-depth-row small{font-size:8px;color:var(--muted)}@media(max-width:900px){.league-structure-hero,.league-two-column{grid-template-columns:1fr}.league-pressure{grid-template-columns:1fr}.league-value-player-grid,.league-depth-grid{grid-template-columns:1fr}.league-section-heading,.league-value-toolbar{align-items:flex-start;flex-direction:column}}@media(max-width:560px){.league-structure-hero>div:first-child,.league-takeaway,.league-section,.league-pressure{border-radius:14px;padding:14px}.league-value-axis{padding-left:105px}.league-value-row{grid-template-columns:95px minmax(0,1fr);gap:7px}.league-value-player{grid-template-columns:minmax(0,1fr) repeat(3,34px)}.league-pick-row{grid-template-columns:minmax(90px,1fr) minmax(90px,1.5fr) auto}}';
  document.head.appendChild(style);
}
let fsfflLeagueComparisonLoadPromise=null;
function renderFsfflLeagueComparison(options={}){installLeagueComparisonStyles();return loadFsfflLeagueComparison(options)}
window.renderFsfflLeagueComparison=renderFsfflLeagueComparison;
window.fsfflLeagueAtlasDiagnostics=()=>({version:'20261005-dynasty-handoff383a',league_state_id:fsfflLeagueStructureState.atlas?.league_state_id||null,publication_generation_id:fsfflLeagueStructureState.atlas?.publication_generation_id||null,cold_load_ms:fsfflLeagueStructureState.loadMs,warm_render_ms:fsfflLeagueStructureState.warmMs,value_status:fsfflLeagueStructureState.valueLenses?.status||fsfflLeagueStructureState.valueStatus,simulation_status:fsfflLeagueStructureState.atlas?.simulation?.status||'unavailable',preseason_status:fsfflLeagueStructureState.atlas?.preseason_expectation?.status||'unavailable',current_position_depth_status:fsfflLeagueStructureState.currentPositionDepth?.status||'unavailable'});

