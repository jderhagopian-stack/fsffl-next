/* FSFFL NEXT Market North Star.
 * Presentation and workflow composition only.
 * Search, Value, Forecast, Decision, Simulation and Behavioral authority remain server-owned.
 */
(function(){
  "use strict";
  const VERSION="20260925-market-current-beta-corrective1";
  const SAVE_KEY="fsffl.market.savedOpportunities";
  const WATCH_KEY="fsffl.market.watchedPlayers";
  const TABS=[
    ["for_you","Opportunities","Find your next move"],
    ["player_board","Player Board","Discover for yourself"],
    ["free_agents","Free Agents","Add without a trade"]
  ];
  const POSTURES=[
    ["default_calculated","Calculated"],
    ["win_now","Contend / Win now"],
    ["balanced","Balanced"],
    ["retool","Retool"],
    ["rebuild","Rebuild"]
  ];
  const market={
    tab:"for_you",
    readOnly:false,
    playerRows:[],
    playerLoading:false,
    playerLoaded:false,
    playerError:null,
    playerReadiness:null,
    playerForecastSummary:null,
    playerIntrinsicSummary:null,
    playerRefreshTimer:null,
    boardFilters:{query:"",position:"",age:"",owner:"",nfl:"",roster:"",role:""},
    boardSort:{key:"market_index",direction:"desc"},
    freeFilters:{query:"",position:"",nfl:""},
    freeSort:{key:"market_index",direction:"desc"},
    finderFilters:{position:"",team:"",status:"",deal:"",assets:"",sort:"authority"},
    detailKey:"",
    pathKey:"",
    detailSection:"overview",
    waiverPlayer:null,
    waiverDrop:"",
    waiverComparison:null,
    waiverResult:null,
    waiverBusy:false,
    waiverSeq:0
  };

  const esc=value=>String(value??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#039;");
  const finite=value=>typeof value==="number"&&Number.isFinite(value);
  const num=(value,digits=1)=>finite(value)?value.toLocaleString(undefined,{minimumFractionDigits:digits,maximumFractionDigits:digits}):"Unavailable";
  const integer=value=>finite(value)?Math.round(value).toLocaleString():"Unavailable";
  const age=value=>finite(value)?(Number.isInteger(value)?String(value):value.toFixed(1)):"Unavailable";
  const words=value=>String(value||"").replaceAll("_"," ");
  const unique=values=>[...new Set(values.filter(Boolean))];
  function storageSet(key){try{return new Set(JSON.parse(localStorage.getItem(key)||"[]"))}catch(_){return new Set()}}
  function persistSet(key,set){try{localStorage.setItem(key,JSON.stringify([...set]))}catch(_){}}

  const opp=()=>{try{return typeof fsfflOpportunityState!=="undefined"?fsfflOpportunityState:null}catch(_){return null}};
  const panel=()=>document.querySelector("#generic-screen .panel");
  const context=()=>{try{return state?.context||window.state?.context||{}}catch(_){return{}}};
  const onMarket=()=>{try{return state?.route==="opportunities"||window.state?.route==="opportunities"}catch(_){return false}};
  const tradeRows=()=>opp()?.payload?.trade_discovery?.candidates||[];
  const marketDiscovery=payload=>payload?.market_discovery||opp()?.payload?.market_discovery||{};
  const opportunities=payload=>marketDiscovery(payload)?.opportunities||[];
  const forYouOpportunities=payload=>marketDiscovery(payload)?.for_you||[];
  const candidatePaths=payload=>marketDiscovery(payload)?.candidate_paths||[];
  const pathById=(payload,id)=>candidatePaths(payload).find(path=>String(path.path_id)===String(id))||null;
  const opportunityById=(payload,id)=>opportunities(payload).find(item=>String(item.opportunity_id)===String(id))||null;
  const representative=path=>path?.representative_package||null;
  const rowKey=row=>String(row?.counterparty_team_id||"")+":"+(row?.send||[]).map(x=>x.asset_ref).join("+")+":"+(row?.receive||[]).map(x=>x.asset_ref).join("+");
  const refs=items=>(items||[]).map(x=>x.asset_ref).filter(Boolean);
  const labels=items=>(items||[]).map(x=>x.label||x.asset_ref).filter(Boolean);
  const selectedIntent=()=>window.fsfflMarketIntent?.selected?.()||{intent:"",value:""};
  const selectedPosture=()=>window.fsfflOpportunityPosture?.selectedPosture?.()||"default_calculated";
  function authority(row){
    const action=String(row?.action_authority||row?.recommendation_authority||"").toLowerCase();
    const shape=String(row?.decision_shape||row?.focal_decision_shape||"").toLowerCase();
    if(action==="actionable"||action==="recommended")return{key:"recommended",label:"Recommended",copy:"Existing Decision authority supports action."};
    if(!row?.bilateral_decision_evaluated)return{key:"needs",label:"Needs full evaluation",copy:"Search found a plausible structure; Decision has not evaluated this package."};
    if(shape.includes("support")||shape.includes("counter")||shape.includes("review")||action==="market_test_only")return{key:"investigate",label:"Worth investigating",copy:"Governed Decision evidence supports deeper review without predicting acceptance."};
    return{key:"match",label:"Market match only",copy:"Search found a structural match without recommendation authority."};
  }
  function reason(row){
    if(row?.focal_position_strength_rank)return "Addresses "+esc(row.target_position||"a roster need")+" · current league position rank #"+esc(row.focal_position_strength_rank)+".";
    if(finite(row?.market_gap_ratio))return "Closest market match within the current governed Search neighborhood.";
    if((row?.send||[]).length>1)return "Consolidation path surfaced by the governed Search layer.";
    return authority(row).copy;
  }
  function ownerProfile(teamId){return(opp()?.behavior?.profiles||[]).find(x=>String(x.current_team_id)===String(teamId))||null}
  function ownerCoverage(teamId){
    const p=ownerProfile(teamId);
    if(!p)return"Owner history unavailable";
    const trades=Number(p.trade_count||0);
    return trades?trades+" observed completed trade"+(trades===1?"":"s"):(Number(p.event_count||0)+" observed events");
  }
  function packageMarkup(row){
    return "<div class='market-ns-package'><span><small>You give</small><strong>"+esc(labels(row?.send).join(" + ")||"Unavailable")+"</strong></span><i aria-hidden='true'>→</i><span><small>You get</small><strong>"+esc(labels(row?.receive).join(" + ")||row?.target_position||"Unavailable")+"</strong></span></div>";
  }
  function statusPill(row){const a=authority(row);return"<span class='market-ns-status "+a.key+"'>"+esc(a.label)+"</span>"}
  let scoutingPage='discover', inspectedPlayer='', comparedPlayers=[];
  function scoutingNav(){
    const board=market.tab==='player_board',players=board||market.tab==='free_agents';
    if(!players)return window.fsfflEdition.tradeNavigation('discover',window.fsfflTradeNavigation?.availability());
    const tabs=[['discover','Discover'],['rankings','Rankings'],['compare','Compare'],['free_agents','Free agents']];
    return '<nav class="mf-tabs" aria-label="Player scouting">'+tabs.map(([key,label])=>
      '<button type="button" data-mf-page="'+key+'" aria-pressed="'+(board?key===scoutingPage:key===market.tab)+'">'+label+'</button>').join('')+'</nav>';
  }
  function showScouting(page){
    if(page==='build'){window.setRoute('trade_center');return;}
    if(['free_agents','for_you'].includes(page)){openTab(page);return;}
    scoutingPage=page;openTab('player_board');
  }
  async function readPlayerSeasons(player, snapshot) {
    const base='/api/player-intelligence/'+encodeURIComponent(player.player_id);
    const [profile,history]=await Promise.all([api(base),api(base+'/history').catch(()=>null)]);
    if(!snapshot.state_id||!snapshot.publication_generation_id||profile.league_state_id!==snapshot.state_id||
       profile.publication_generation_id!==snapshot.publication_generation_id||profile.player?.player_id!==player.player_id){
      throw new Error('The league publication changed. Reopen the player to load this edition.');
    }
    const validHistory=history?.status==='ready'&&history.league_state_id===snapshot.state_id&&history.player_id===player.player_id&&
      (!history.publication_generation_id||history.publication_generation_id===snapshot.publication_generation_id);
    const actual=validHistory?(history.seasons||[]).map(r=>({year:r.season,basis:'Actual',points:r.fantasy_points})):[];
    const future=(profile.forecast?.rows||[]).filter(r=>r.year_index===1||profile.forecast.future_freshness?.status==='current');
    return {vintages:window.fsfflEdition.forecastVintages(profile),rows:actual.concat(future.flatMap(r=>[
      {year:r.target_season,basis:'Forecast median',points:r.uncertainty?.p50},
      {year:r.target_season,basis:'Forecast expected',points:r.fantasy_points}
    ])),pending:history?.status==='loading'};
  }
  function wireProduction(container,players,pair) {
    const section=document.createElement('section');
    section.className='mf-section ed-production';
    section.innerHTML='<h3>'+(pair?'Production by season':'Career trajectory')+'</h3><button type="button" class="mf-action">'+
      (pair?'Compare annual points':'Read career trajectory')+'</button><div aria-live="polite"></div>';
    container.append(section);
    const button=section.querySelector('button'),result=section.querySelector('[aria-live]');
    button.onclick=async()=>{
      const snapshot={...context()};
      const active=()=>section.isConnected&&['user_id','team_id','league_id','state_id','publication_generation_id'].every(k=>context()[k]===snapshot[k]);
      button.disabled=true;result.textContent='Reading player seasons…';
      try{
        const reports=await Promise.all(players.map(player=>readPlayerSeasons(player,snapshot)));
        if(!active())return;
        const names=players.map(p=>p.full_name),series=reports.map(r=>r.rows);
        result.innerHTML='<label class="ed-line-choice">Forecast line<select><option>Forecast median</option><option>Forecast expected</option></select></label><div data-ed-lines></div>';
        const select=result.querySelector('select');
        function draw(){
          const plotted=series.map(points=>points.filter(r=>r.basis==='Actual'||r.basis===select.value));
          const view=result.querySelector('[data-ed-lines]');
          const years=[...new Set(plotted.flat().filter(r=>finite(r.points)).map(r=>r.year))].sort((a,b)=>a-b);
          const missingMedian=select.value==='Forecast median'&&series.some(rows=>rows.some(r=>r.basis==='Forecast expected'&&finite(r.points)&&
            !rows.some(other=>other.year===r.year&&other.basis==='Forecast median'&&finite(other.points))));
          view.innerHTML=window.fsfflEdition.productionChart(names,plotted,select.value)+
            (missingMedian?'<p class="ed-measure-note">Some seasons have an expected forecast only. Select Forecast expected to inspect them.</p>':'')+
            (pair&&years.length?'<label class="ed-line-choice">Inspect season<select data-ed-year>'+years.map(year=>'<option>'+year+'</option>').join('')+'</select></label><output class="ed-pair-season" aria-live="polite"></output>':'')+
            (pair?window.fsfflEdition.annualComparison(names,plotted):'');
          const yearControl=view.querySelector('[data-ed-year]');
          if(!yearControl)return;
          function inspectYear(){
            const year=Number(yearControl.value);
            view.querySelector('.ed-pair-season').innerHTML=names.map((name,i)=>{
              const readings=plotted[i].filter(r=>r.year===year&&finite(r.points)).map(r=>esc(r.basis)+' · '+num(r.points,1)+' pts');
              return '<div><b>'+esc(name)+'</b><span>'+ (readings.join('<br>')||'No observation')+'</span></div>';
            }).join('');
          }
          yearControl.value=String(years.at(-1));yearControl.onchange=inspectYear;inspectYear();
          view.querySelector('svg')?.addEventListener('click',e=>{
            const dot=e.target.closest('[data-chart-year]');
            if(dot){yearControl.value=dot.dataset.chartYear;inspectYear();}
          });
        }
        select.onchange=draw;draw();
        const vintages=document.createElement('details');vintages.className='ed-forecast-key';
        vintages.innerHTML='<summary>Forecast vintages</summary>'+reports.map((report,i)=>'<h4>'+esc(names[i])+'</h4>'+report.vintages).join('');
        result.append(vintages);
        const pending=reports.some(r=>r.pending);
        if(pending)result.insertAdjacentHTML('beforeend','<p>Historical seasons are loading. Check again for the full trajectory.</p>');
        button.hidden=!pending;button.textContent='Check historical seasons';
      }catch(error){if(active())result.textContent=error.message||'Season evidence unavailable.';}
      finally{if(active())button.disabled=false;}
    };
  }
  const publicationId=c=>c.capability_readiness?.publication?.generation_id||c.publication_generation_id;
  const compareScope=c=>JSON.stringify([c.user_id,c.team_id,c.league_id,c.state_id,publicationId(c)]);
  let pairScope='', pairReads=new Map(), pairRender=null, pairBasis='Forecast expected', pairYear=null;
  function clearPairReads(){
    pairScope='';pairReads.clear();pairRender=null;pairBasis='Forecast expected';pairYear=null;
  }
  function readCompareEvidence(entry,leg){
    const slot=entry[leg],snapshot=entry.snapshot;
    if(slot.status==='loading')return;
    slot.status='loading';pairRender?.();
    const path='/api/player-intelligence/'+encodeURIComponent(entry.player.player_id)+(leg==='history'?'/history':'');
    Promise.resolve().then(()=>api(path)).then(report=>{
      const sameState=report?.league_state_id===snapshot.state_id;
      // Completed history is keyed by exact State and does not include a publication ID.
      const samePublication=report?.publication_generation_id===snapshot.publication_generation_id||
        (leg==='history'&&report?.status==='ready'&&!report.publication_generation_id);
      const identity=leg==='history'?report?.player_id:report?.player?.player_id;
      if(!sameState||!samePublication||identity!==entry.player.player_id)throw new Error('Outdated player evidence');
      if(leg==='history'){
        slot.status=report.status==='ready'?'ready':report.status==='loading'?'pending':'unavailable';
        slot.rows=slot.status==='ready'?(report.seasons||[]).map(r=>({year:r.season,basis:'Actual',points:r.fantasy_points})):[];
      }else{
        const rows=(report.forecast?.rows||[]).filter(r=>r.year_index===1||report.forecast.future_freshness?.status==='current');
        slot.rows=rows.flatMap(r=>[
          {year:r.target_season,basis:'Forecast median',points:r.uncertainty?.p50},
          {year:r.target_season,basis:'Forecast expected',points:r.fantasy_points}
        ]);
        slot.status=slot.rows.some(row=>finite(row.points))?'ready':'unavailable';
        slot.vintages=window.fsfflEdition.forecastVintages(report);
      }
    }).catch(()=>{slot.status='failed';}).finally(()=>{
      if(pairReads.get(entry.player.player_id)===entry&&compareScope(context())===pairScope)pairRender?.();
    });
  }
  function wireAnnualComparison(body,players){
    pairRender=null;
    const c=context(),scope=compareScope(c),snapshot={state_id:c.state_id,publication_generation_id:publicationId(c)};
    if(pairScope!==scope){clearPairReads();pairScope=scope;}
    for(const [id] of pairReads)if(!players.some(player=>player.player_id===id))pairReads.delete(id);
    if(players.length!==2||!snapshot.state_id||!snapshot.publication_generation_id)return;
    const entries=players.map(player=>{
      if(!pairReads.has(player.player_id))pairReads.set(player.player_id,{player,snapshot,
        profile:{status:'idle',rows:[]},history:{status:'idle',rows:[]}});
      return pairReads.get(player.player_id);
    });
    const names=players.map(p=>p.full_name);
    const section=document.createElement('section');
    section.className='mf-section ed-production nx-compare-production';
    section.innerHTML='<h3>Production by season</h3><label class="ed-line-choice">Forecast line<select><option>Forecast expected</option><option>Forecast median</option></select></label>'+
      '<div data-nx-compare-chart></div><div data-nx-compare-status aria-live="polite"></div><details class="ed-forecast-key" hidden><summary>Forecast vintages</summary><div></div></details>';
    body.append(section);
    const select=section.querySelector('select'),chart=section.querySelector('[data-nx-compare-chart]'),
      status=section.querySelector('[data-nx-compare-status]'),vintages=section.querySelector('details');
    select.value=pairBasis;
    function render(){
      if(!section.isConnected||compareScope(context())!==scope)return;
      const series=entries.map(e=>[...e.history.rows,...e.profile.rows]);
      const plotted=series.map(rows=>rows.filter(r=>r.basis==='Actual'||r.basis===pairBasis));
      const years=[...new Set(plotted.flat().filter(r=>Number.isInteger(r.year)&&finite(r.points)).map(r=>r.year))].sort((a,b)=>a-b);
      const expectedOnly=pairBasis==='Forecast median'&&series.some(rows=>rows.some(r=>r.basis==='Forecast expected'&&finite(r.points)&&
        !rows.some(other=>other.year===r.year&&other.basis==='Forecast median'&&finite(other.points))));
      chart.innerHTML=(years.length?window.fsfflEdition.productionChart(names,plotted,pairBasis):'')+
        (expectedOnly?'<p>Some seasons have an expected forecast only. Switch the forecast line to see them.</p>':'')+
        (years.length?'<label class="ed-line-choice">Inspect season<select data-ed-year>'+years.map(year=>'<option>'+year+'</option>').join('')+
          '</select></label><output class="ed-pair-season" aria-live="polite"></output>'+window.fsfflEdition.annualComparison(names,plotted):'');
      if(years.length){
        const yearControl=chart.querySelector('[data-ed-year]');
        function inspect(){
          pairYear=Number(yearControl.value);
          chart.querySelector('output').innerHTML=names.map((name,i)=>'<div><b>'+esc(name)+'</b><span>'+
            (plotted[i].filter(r=>r.year===pairYear&&finite(r.points)).map(r=>esc(r.basis)+' · '+num(r.points,1)+' pts').join('<br>')||'No observation')+'</span></div>').join('');
        }
        yearControl.value=String(years.includes(pairYear)?pairYear:years.at(-1));yearControl.onchange=inspect;inspect();
        chart.querySelector('svg')?.addEventListener('click',e=>{const dot=e.target.closest('[data-chart-year]');if(dot){yearControl.value=dot.dataset.chartYear;inspect();}});
      }
      const evidence=entries.map((e,i)=>e.profile.vintages?'<h4>'+esc(names[i])+'</h4>'+e.profile.vintages:'').join('');
      vintages.hidden=!evidence;vintages.querySelector('div').innerHTML=evidence;
      status.innerHTML=entries.map((entry,i)=>['profile','history'].map(leg=>{
        const value=entry[leg].status,label=leg==='history'?'history':'forecast',name=esc(names[i]);
        if(value==='ready')return '';
        if(['loading','idle'].includes(value))return '<p>Loading '+name+'’s '+label+'…</p>';
        return '<div class="nx-compare-status"><span>'+name+'’s '+label+
          (value==='pending'?' is still preparing.':' is unavailable.')+'</span><button type="button" class="mf-action" data-compare-retry="'+i+':'+leg+
          '" aria-label="Retry '+name+'’s '+label+'">'+(value==='pending'?'Check again':'Retry')+'</button></div>';
      }).join('')).join('')||(!years.length?'<p>No seasons have the selected measure.</p>':'');
      status.querySelectorAll('[data-compare-retry]').forEach(button=>button.onclick=()=>{
        const [i,leg]=button.dataset.compareRetry.split(':');readCompareEvidence(entries[Number(i)],leg);
      });
    }
    select.onchange=()=>{pairBasis=select.value;render();};
    pairRender=render;render();
    entries.forEach(entry=>['profile','history'].forEach(leg=>{
      if(entry[leg].status==='idle')readCompareEvidence(entry,leg);
    }));
  }
  const boardFilterLabels={
    query:value=>'Search: '+value.trim(),
    position:value=>value,
    age:value=>({u24:'Under 24','24-26':'24–26','27-29':'27–29','30p':'30+'}[value]||value),
    owner:value=>market.playerRows.find(row=>String(row.owner_team_id||'')===value)?.owner_team_name||'Selected franchise',
    nfl:value=>'NFL: '+value,
    roster:value=>({managed:'My roster',rostered:'Rostered',available:'Available'}[value]||value),
    role:value=>({starter:'Projected starters',reserve:'Projected reserves'}[value]||value),
  };
  function activeBoardFilterKeys(){
    return Object.keys(boardFilterLabels).filter(key=>String(market.boardFilters[key]||'').trim());
  }
  function boardFilterChips(){
    const keys=activeBoardFilterKeys();
    return !keys.length?'':'<div class="nx-board-filter-chips" role="group" aria-label="Active player filters">'+keys.map(key=>{
      const label=esc(boardFilterLabels[key](market.boardFilters[key]));
      return '<button type="button" data-board-remove="'+key+'" aria-label="Remove '+label+' filter">'+label+' <span aria-hidden="true">×</span></button>';
    }).join('')+'<button type="button" data-board-clear aria-label="Clear all player filters">Clear all</button></div>';
  }
  function wireBoardFilterChips(body,render){
    function remove(key){
      const before=activeBoardFilterKeys();
      if(key&&!before.includes(key))return;
      if(key)market.boardFilters[key]='';
      else before.forEach(field=>{market.boardFilters[field]='';});
      rankingLimit=36;
      render(body);
      const after=[...body.querySelectorAll('[data-board-remove]')];
      const next=key&&after[Math.min(before.indexOf(key),after.length-1)];
      (next||body.querySelector(key?'.mf-scout-filters > summary, .nx-player-rank-filters > summary':'.board-search')||body.querySelector('.board-search'))?.focus({preventScroll:true});
    }
    body.querySelectorAll('[data-board-remove]').forEach(button=>button.onclick=()=>remove(button.dataset.boardRemove));
    const clear=body.querySelector('[data-board-clear]');
    if(clear)clear.onclick=()=>remove('');
  }
  function discoveryEmptyCopy(managed){
    const {owner,roster}=market.boardFilters;
    if(roster==='available')return ['“Available” shows free agents, not trade targets. Remove it to browse trade leads.','“Available” excludes players on your roster.'];
    if(roster==='managed')return ['“My roster” only shows players you already own. Remove it to look for trade targets.','No sell leads on your roster match.'];
    if(owner&&owner===managed)return ['The selected franchise is yours. Remove that filter to look for trade targets.','No sell leads on your roster match.'];
    if(owner)return ['No undervalued trade targets match.','The selected franchise is not yours. Remove that filter to see your sell leads.'];
    return ['No undervalued trade targets match.','No sell leads on your roster match.'];
  }
  function discoveryBoard(rows){
    const managed=String(context().team_id??'');
    const comparable=managed&&freeStateIsCurrent?rows.filter(row=>row.board_identity&&row.discovery_owner&&
      row.market_status==='ready'&&row.intrinsic_status==='ready'&&finite(row.value_gap)&&
      [row.market_percentile,row.intrinsic_percentile].every(v=>finite(v)&&v>=0&&v<=1)):[];
    const leads=ours=>comparable.filter(row=>{
      const gap=Math.round(row.value_gap*10)/10;
      return ours?String(row.owner_team_id)===managed&&gap<0:String(row.owner_team_id)!==managed&&gap>0;
    }).sort((a,b)=>(ours?a.value_gap-b.value_gap:b.value_gap-a.value_gap)||String(a.full_name).localeCompare(String(b.full_name))||
      a.player_id.localeCompare(b.player_id)).slice(0,3).map(row=>'<button type="button" class="ed-scout-row" data-player-intelligence-id="'+esc(row.player_id)+'" '+playerActionContext(row)+'>'+
      window.fsfflEdition.positionTile(row.position)+'<span><b>'+esc(row.full_name)+'</b><small>'+esc(ours?'Your roster':row.owner_team_name||'Other franchise')+'</small></span>'+
      '<strong class="'+(ours?'nx-scout-negative':'nx-scout-positive')+'">'+(row.value_gap>0?'+':'')+num(row.value_gap,1)+' <small>pp</small></strong></button>').join('');
    const [acquireEmpty,sellEmpty]=discoveryEmptyCopy(managed);
    const blocks=[['Acquire',leads(false),acquireEmpty],['Consider selling',leads(true),sellEmpty]];
    return '<section class="mf-section nx-scout-board"><header><h3>Scouting Board</h3><small>3-Year Intrinsic vs. Broad Market</small></header>'+
      boardFilterChips()+(!managed||!freeStateIsCurrent?'<p>Trade leads need current league rosters and values.</p>':
        '<div class="nx-scout-groups">'+blocks.map(([title,entries,empty])=>'<section><h4>'+title+'</h4>'+(entries||'<p>'+empty+'</p>')+'</section>').join('')+'</div>')+
      '<p>Percentile-point gaps are leads, not trade recommendations.</p></section>';
  }
  function scoutingBody(body){
    const m=window.fsfflMobile,rows=boardRows(),f=market.boardFilters;
    const search='<label class="mf-field mf-search">Search players<input type="search" class="board-search" placeholder="Name, team or position" value="'+esc(f.query)+'"></label>';
    const positions=[...new Set(market.playerRows.map(r=>r.position).filter(Boolean))].sort();
    const owners=[...new Map(market.playerRows.filter(r=>r.owner_team_id).map(r=>[r.owner_team_id,r.owner_team_name])).entries()];
    const ownerFilter='<label class="mf-field">Franchise<select data-ed-owner><option value="">All franchises</option>'+owners.map(([id,name])=>'<option value="'+esc(id)+'" '+(id===f.owner?'selected':'')+'>'+esc(name||id)+'</option>').join('')+'</select></label>';
    const filters='<label class="mf-field">Position<select data-mf-position><option value="">All positions</option>'+positions.map(pos=>'<option '+(pos===f.position?'selected':'')+'>'+esc(pos)+'</option>').join('')+'</select></label>';
    const clear='<button type="button" class="mf-clear" data-mf-clear>Reset filters</button>';
    const toolbar='<div class="ed-searchbar">'+search+'<details class="mf-scout-filters" '+(f.position||f.owner||body.querySelector('.mf-scout-filters')?.open?'open':'')+'><summary>Filters'+(f.position?' · '+esc(f.position):'')+'</summary><div class="mf-filter-row">'+filters+ownerFilter+clear+'</div></details></div>';
    const discover=scoutingPage==='compare'?'':discoveryBoard(rows)+'<div class="ed-spread ed-scout-layout">'+m.playerPlot(rows,inspectedPlayer,playerActionContext)+'<aside class="ed-rail">'+
      m.section('Explore players',m.link('mf-next','rankings','Player rankings','Order the field by a single measure')+m.link('mf-next','compare','Head to head','Compare production and independent values')+m.link('mf-next','free_agents','Available talent','Open your league’s free agents'))+'</aside></div>';
    const inCompare=scoutingPage==='compare';
    const eligible=inCompare?market.playerRows.filter(row=>row.board_identity):[];
    const eligibleIds=new Set(eligible.map(row=>row.player_id));
    const candidates=inCompare?rows.filter(row=>eligibleIds.has(row.player_id)):[];
    if(inCompare){
      if(!comparedPlayers.length){
        const seen=new Set(candidates.map(row=>row.player_id));
        const first=[...candidates,...eligible.filter(row=>!seen.has(row.player_id))].slice(0,2);
        comparedPlayers=[first[0]?.player_id||'',first[1]?.player_id||''];
      }else comparedPlayers=[0,1].map(i=>eligibleIds.has(comparedPlayers[i])?comparedPlayers[i]:'');
    }
    body.innerHTML=toolbar+(inCompare?boardFilterChips()+m.comparePlayers(candidates,comparedPlayers,playerActionContext,eligible):discover);
    wireBoardFilterChips(body,scoutingBody);
    body.querySelector('.board-search').oninput=e=>{const caret=e.target.selectionStart;f.query=e.target.value;scoutingBody(body);const next=body.querySelector('.board-search');next.focus({preventScroll:true});next.setSelectionRange(caret,caret);};
    body.querySelector('[data-mf-position]').onchange=e=>{f.position=e.target.value;scoutingBody(body);window.fsfflMobile?.restorePickerFocus?.(body.querySelector('[data-mf-position]'));};
    body.querySelector('[data-ed-owner]').onchange=e=>{f.owner=e.target.value;scoutingBody(body);window.fsfflMobile?.restorePickerFocus?.(body.querySelector('[data-ed-owner]'));};
    body.querySelector('[data-mf-clear]').onclick=()=>{Object.keys(f).forEach(k=>{f[k]='';});scoutingBody(body);body.querySelector('.board-search').focus();};
    function inspect(id){inspectedPlayer=id;scoutingBody(body);body.querySelector('[data-mf-inspect]')?.focus({preventScroll:true});}
    const picker=body.querySelector('[data-mf-inspect]');if(picker)picker.onchange=e=>inspect(e.target.value);
    if(picker){
      const player=rows.find(r=>r.player_id===picker.value),inspector=picker.closest('.ed-inspection');
      if(player&&inspector){
        const details=document.createElement('div');details.className='ed-scout-evidence';
        const valueIndex=(v,overflow=false)=>finite(v)?m.fmt(v,0)+(overflow?'+':''):'Unavailable';
        details.innerHTML='<h4>Player intelligence</h4>'+m.stats([
          ['Broad Market',valueIndex(player.market_index)],['3-Year Intrinsic',valueIndex(player.intrinsic_index,player.intrinsic_overflow)],['Career Intrinsic',valueIndex(player.career_index,player.career_overflow)]
        ])+'<p>Value indexes: 0–10,000. Season points: '+m.fmt(player.projection,1)+'.</p>';
        inspector.append(details);wireProduction(details,[player],false);
      }
    }
    body.querySelectorAll('[data-mf-point]').forEach(dot=>dot.onclick=()=>inspect(dot.dataset.mfPoint));
    body.querySelectorAll('[data-mf-next]').forEach(button=>button.onclick=()=>showScouting(button.dataset.mfNext));
    if(inCompare)wireAnnualComparison(body,comparedPlayers.map(id=>eligible.find(row=>row.player_id===id)).filter(Boolean));
    else pairRender=null;
    const choices=[...body.querySelectorAll('[data-mf-compare]')];
    choices.forEach((control,i)=>control.onchange=()=>{
      comparedPlayers=choices.map(c=>c.value);
      pairYear=null;
      scoutingBody(body);window.fsfflMobile?.restorePickerFocus?.(body.querySelector('[data-mf-compare="'+i+'"]'));
    });
  }
  function tabNav(){
    return "<nav class='market-ns-tabs' role='tablist' aria-label='Explore views'>"+TABS.map(([key,label,question])=>"<button type='button' data-market-tab='"+key+"' class='"+(market.tab===key?"active":"")+"' aria-selected='"+(market.tab===key?"true":"false")+"'><strong>"+label+"</strong><small>"+question+"</small></button>").join("")+"</nav>";
  }
  function shell(payload=null){
    const host=panel();if(!host)return;
    host.classList.add("market-ns-v2");
    if(window.fsfflStudioEnabled){
      const player=['player_board','free_agents'].includes(market.tab);
      const discover=market.tab==='player_board'&&scoutingPage==='discover';
      const title=market.tab==='free_agents'?'Free agents':scoutingPage==='rankings'?'Rankings':scoutingPage==='compare'?'Head to head':'Scouting desk';
      host.innerHTML=(player?window.fsfflEdition.masthead({section:discover?'Players / Discover':'Players · '+(context().season||'Talent intelligence'),title,
        context:context().league_name||'League player intelligence'})+scoutingNav():window.fsfflEdition.masthead({section:'Transaction desk',title:'Trade workspace',context:context().league_name||'Discover, build, and evaluate trades.'})+scoutingNav())+
        '<div id="market-ns-body"></div>';
      if(discover){
        const eyebrow=host.querySelector('.ed-mast-copy>small');
        if(eyebrow){
          const line=document.createElement('div');line.className='nx-scout-eyebrow';
          eyebrow.replaceWith(line);line.append(eyebrow);
          line.insertAdjacentHTML('beforeend','<select aria-label="Scouting Board value lens"><option>3-Year lens</option>'+
            '<option disabled>Career lens (not available)</option></select>');
        }
      }
      host.querySelectorAll('[data-mf-page]').forEach(button=>button.onclick=()=>showScouting(button.dataset.mfPage));
      const tradeNav=host.querySelector('[data-trade-workspace-nav]');
      if(tradeNav){
        tradeNav.querySelector('[data-mf-build]').onclick=()=>showScouting('build');
        tradeNav.querySelector('[data-mf-evaluate]').onclick=()=>window.fsfflTradeNavigation?.visit('evaluate');
        tradeNav.querySelector('[data-mf-negotiate]').onclick=()=>window.fsfflTradeNavigation?.visit('negotiate');
      }
    }else{
    host.innerHTML="<header class='market-ns-head'><div><p class='eyebrow'>Explore</p><h1>"+(market.tab==="for_you"?"Make your next move count.":"Find something worth doing.")+"</h1><p>"+(market.tab==="for_you"?"Trade opportunities shaped around your franchise—and theirs.":"FSFFL can surface relevant opportunities, or you can explore the league on your own terms.")+"</p></div></header>"+tabNav()+"<div id='market-ns-body'></div><details class='market-ns-authority'><summary>Authority & evidence</summary><p>Search discovers candidate structures. Trade Center owns bilateral Decision, package consequences and exact Simulation. Broad Market and 3-Year Intrinsic remain separate. Missing evidence stays unavailable; acceptance probability is not estimated.</p></details>";
    }
    wireTabs();
    renderBody(payload||opp()?.payload||null);
  }
  function wireTabs(){
    panel()?.querySelectorAll("[data-market-tab]").forEach(button=>button.addEventListener("click",()=>openTab(button.dataset.marketTab)));
  }
  function consumeMarketDeepLink(){
    const pending=window.fsfflConsumeDeepLinkIntent?.("opportunities");
    if(!pending?.marketTab)return null;
    if(pending.marketTab==='player_board'&&['discover','rankings','compare'].includes(pending.scoutingPage))scoutingPage=pending.scoutingPage;
    if(pending.scoutingPage==='compare'&&pending.playerId&&pending.stateId===context().state_id&&pending.leagueId===context().league_id){
      scoutingPage='compare';comparedPlayers=[String(pending.playerId),''];
      Object.keys(market.boardFilters).forEach(k=>{market.boardFilters[k]='';});
    }
    if(pending.marketTab==='free_agents'&&pending.stateId===context().state_id&&pending.teamId===context().team_id&&['QB','RB','WR','TE'].includes(pending.position)){
      Object.assign(market.freeFilters,{query:'',nfl:'',position:pending.position});freePage=0;freeCollection='auto';
    }
    const pendingTab=pending.marketTab==="trade_finder"?"for_you":pending.marketTab;
    if(TABS.some(row=>row[0]===pendingTab))market.tab=pendingTab;
    if(pending.marketIntent&&pending.teamId&&(pending.stateId!==context().state_id||pending.teamId!==context().team_id))return;
    if(pending.marketIntent!=='goal'&&pending.marketIntent&&window.fsfflMarketIntent?.set)window.fsfflMarketIntent.set(pending.marketIntent,pending.marketValue||"");
    if(pending.marketIntent)window.fsfflStrategicExplore?.applyIntent?.(pending.marketIntent,pending.marketValue||"");
    return pending;
  }
  function openTab(key){
    if(key==="trade_finder")key="for_you";
    if(!TABS.some(row=>row[0]===key))return;
    market.tab=key;market.detailKey="";market.pathKey="";market.detailSection="overview";
    if((key==="for_you"||key==="trade_finder")&&opp()?.payload?.status!=="ready"){
      market.readOnly=false;
      shell();
      const body=document.querySelector("#market-ns-body");if(body)body.innerHTML=loading("Loading governed Search","Market will become useful before deep Decision or exact Simulation work runs.");
      if(typeof loadOpportunityWorkspace==="function")void loadOpportunityWorkspace({showLoading:false});
      return;
    }
    shell();
  }
  function loading(title,copy){return"<section class='market-ns-empty'><i></i><strong>"+esc(title)+"</strong><span>"+esc(copy)+"</span></section>"}
  function unavailable(title,copy){return"<section class='market-ns-empty'><strong>"+esc(title)+"</strong><span>"+esc(copy)+"</span></section>"}
  function renderBody(payload){
    if(window.fsfflStudioEnabled && onMarket())window.dispatchEvent(new CustomEvent('fsffl:market-tab-rendered',{detail:{marketTab:market.tab,scoutingPage}}));

    const body=document.querySelector("#market-ns-body");if(!body)return;
    if(market.tab==="for_you")return renderForYou(body,payload);
    if(market.tab==="trade_finder")return renderTradeFinder(body,payload);
    if(market.tab==="player_board")return renderPlayerBoard(body);
    if(market.tab==="free_agents")return renderFreeAgents(body);
  }

  function opportunityTitle(item,payload){
    const paths=(item?.representative_path_ids||[]).map(id=>pathById(payload,id)).filter(Boolean);
    const targets=unique(paths.map(path=>labels(representative(path)?.receive).join(" + ")).filter(Boolean));
    if(item?.objective_family==="upgrade_position"&&item?.need_dimension)return "Upgrade "+item.need_dimension+" starter quality";
    if(targets.length===1)return "Acquire "+targets[0];
    return item?.need_dimension&&item.need_dimension!=="UNKNOWN" ? item.need_dimension+" market opportunity" : "Strategic market opportunity";
  }
  function opportunityStatus(item){
    const value=String(item?.attention_status||"");
    if(value==="worth_attention")return{key:"investigate",label:"Worth attention",copy:"At least one path survived governed economic and bilateral screening."};
    if(value==="explorable")return{key:"needs",label:"Explorable",copy:"Strategically relevant, but not yet strong enough for For You."};
    if(value==="market_match_only")return{key:"match",label:"Market match only",copy:"Search found structures without enough governed support for scarce attention."};
    return{key:"match",label:"Suppressed",copy:"This family does not qualify for the attention frontier."};
  }
  function opportunityPill(item){const a=opportunityStatus(item);return"<span class='market-ns-status "+a.key+"'>"+esc(a.label)+"</span>"}
  function opportunityCard(item,payload){
    const a=opportunityStatus(item),paths=(item?.representative_path_ids||[]).map(id=>pathById(payload,id)).filter(Boolean),saved=storageSet(SAVE_KEY).has(String(item.opportunity_id));
    const targets=unique(paths.map(path=>labels(representative(path)?.receive).join(" + ")).filter(Boolean)).slice(0,3);
    const why=(item?.why_now||[])[0]||"A governed strategic path survived preliminary screening.";
    const risk=(item?.top_risks||[])[0]||"Exact competitive impact remains a Trade Center decision.";
    return"<article class='market-ns-opportunity "+a.key+"'><button type='button' data-market-open='"+esc(item.opportunity_id)+"'><span class='market-ns-orb'>↗</span><div><div class='market-ns-card-top'><small>"+esc(item.need_dimension||"Opportunity")+(saved?" · Saved":"")+"</small>"+opportunityPill(item)+"</div><h3>"+esc(opportunityTitle(item,payload))+"</h3><p>"+esc(why)+"</p><div class='market-ns-opportunity-evidence'><span><small>Candidate paths</small><strong>"+esc(paths.length)+" preliminarily screened</strong></span><span><small>Example targets</small><strong>"+esc(targets.join(" · ")||"See paths")+"</strong></span><span><small>Primary risk</small><strong>"+esc(risk)+"</strong></span></div><span class='market-ns-card-cta'>Open opportunity →</span></div></button></article>";
  }
  function renderForYou(body,payload){
    if(window.fsfflStrategicExplore)return window.fsfflStrategicExplore.render(body,payload);
    if(market.pathKey)return renderCandidatePathDetail(body,payload);
    if(market.detailKey)return renderOpportunityDetail(body,payload);
    if(!payload||payload.status!=="ready"){body.innerHTML=loading("Preparing your Market","For You waits for governed strategic, economic and bilateral evidence; it does not promote raw Search rows.");return}
    const readiness=payload?.surface_readiness?.for_you||{},rows=forYouOpportunities(payload);
    if(payload?.delivery?.completeness==="search_only"){
      body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>For You</p><h2>Your best paths right now.</h2><p>Search is ready. Bounded bilateral screening is still running before anything earns scarce attention.</p></div></section>"+loading("Screening distinct opportunity families","No raw Search row is promoted into For You while Decision evidence is pending.");
      return;
    }
    if(readiness.status==="blocked"){
      body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>For You</p><h2>Your best paths right now.</h2><p>Automatic opportunities remain gated until the required current team-utility and Value evidence is ready.</p></div></section>"+unavailable("For You is not ready yet","Trade Finder can still support explicit intent when its required evidence is available.");
      return;
    }
    body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>For You</p><h2>Your best paths right now.</h2><p>Distinct strategic opportunities that earned attention before exact Simulation.</p></div><small>"+rows.length+" worth-attention opportunit"+(rows.length===1?"y":"ies")+"</small></section><div class='market-ns-opportunity-list'>"+(rows.length?rows.map(item=>opportunityCard(item,payload)).join(""):unavailable("Nothing has earned For You space","Trade Finder and Player Board remain available without lowering the evidence bar."))+"</div>";
    body.querySelectorAll("[data-market-open]").forEach(button=>button.addEventListener("click",()=>{market.detailKey=button.dataset.marketOpen;market.pathKey="";market.detailSection="overview";renderBody(payload)}));
  }
  function pathsForOpportunity(item,payload){
    return (item?.representative_path_ids||[]).map(id=>pathById(payload,id)).filter(Boolean);
  }
  function renderOpportunityDetail(body,payload){
    const item=opportunityById(payload,market.detailKey);
    if(!item){market.detailKey="";return renderForYou(body,payload)}
    const paths=pathsForOpportunity(item,payload),section=market.detailSection,why=item.why_now||[],risks=item.top_risks||[];
    const overview="<div class='market-ns-detail-grid'><article><small>Why this exists</small><strong>"+esc(why[0]||"Governed strategic evidence")+"</strong><span>"+esc(why[1]||"Opportunity family established before package selection.")+"</span></article><article><small>Attention status</small><strong>"+esc(opportunityStatus(item).label)+"</strong><span>"+esc(opportunityStatus(item).copy)+"</span></article><article><small>Preliminary economics</small><strong>"+esc(words(item.preliminary_economic_band))+"</strong><span>Decision-owned screening; no synthetic opportunity score.</span></article><article><small>Bilateral plausibility</small><strong>"+esc(words(item.bilateral_plausibility))+"</strong><span>Not an acceptance probability.</span></article></div>";
    const pathMarkup="<div class='market-ns-paths'>"+paths.map(path=>{const row=representative(path);return"<article><div class='market-ns-path-heading'><div><small>"+esc(row?.counterparty_name||"Counterparty")+"</small><strong>"+esc(labels(row?.receive).join(" + ")||item.need_dimension)+"</strong></div><span>"+esc(words(path.bilateral_plausibility))+"</span></div><p>"+esc((path.risks||[])[0]||"Preliminary screen complete; exact competitive impact remains downstream.")+"</p><button type='button' class='secondary-button' data-market-path='"+esc(path.path_id)+"'>Open candidate path</button></article>"}).join("")+"</div>";
    const fit="<div class='market-ns-detail-grid'><article><small>Strategic need</small><strong>"+esc(item.need_dimension||"Unavailable")+"</strong></article><article><small>Target family</small><strong>"+esc(words(item.target_family||"Unavailable"))+"</strong></article><article><small>Path count</small><strong>"+esc(paths.length)+" screened</strong><span>"+esc(item.alternate_path_count||0)+" additional path(s) remain outside the first view.</span></article><article><small>Exact season impact</small><strong>Trade Center</strong><span>Simulation is not run merely to preview this Opportunity.</span></article></div>";
    body.innerHTML="<section class='market-ns-detail'><div class='market-ns-detail-top'><button type='button' class='text-button' data-market-back>‹ Back</button>"+opportunityPill(item)+"</div><div class='market-ns-detail-hero'><div><p class='eyebrow'>Opportunity Detail</p><h2>"+esc(opportunityTitle(item,payload))+"</h2><p class='market-ns-detail-copy'>Why first. Packages second. Exact transaction decisions remain downstream.</p></div><div class='market-ns-detail-actions'><button type='button' class='secondary-button' data-market-save>"+(storageSet(SAVE_KEY).has(String(item.opportunity_id))?"Saved ✓":"Save opportunity")+"</button></div></div><nav class='market-ns-detail-tabs'><button data-detail-section='overview' class='"+(section==="overview"?"active":"")+"'>Overview</button><button data-detail-section='paths' class='"+(section==="paths"?"active":"")+"'>Candidate Paths</button><button data-detail-section='fit' class='"+(section==="fit"?"active":"")+"'>Fit & Risk</button></nav>"+(section==="paths"?pathMarkup:section==="fit"?fit:overview)+(risks.length?"<div class='market-ns-risk-strip'><small>Top risk</small><strong>"+esc(risks[0])+"</strong></div>":"")+"</section>";
    body.querySelector("[data-market-back]")?.addEventListener("click",()=>{market.detailKey="";market.pathKey="";renderBody(payload)});
    body.querySelectorAll("[data-detail-section]").forEach(button=>button.addEventListener("click",()=>{market.detailSection=button.dataset.detailSection;renderOpportunityDetail(body,payload)}));
    body.querySelectorAll("[data-market-path]").forEach(button=>button.addEventListener("click",()=>{market.pathKey=button.dataset.marketPath;renderCandidatePathDetail(body,payload)}));
    body.querySelector("[data-market-save]")?.addEventListener("click",()=>{const set=storageSet(SAVE_KEY),key=String(item.opportunity_id);set.has(key)?set.delete(key):set.add(key);persistSet(SAVE_KEY,set);renderOpportunityDetail(body,payload)});
  }
  function renderCandidatePathDetail(body,payload){
    const path=pathById(payload,market.pathKey),item=opportunityById(payload,path?.opportunity_id),row=representative(path);
    if(!path||!item||!row){market.pathKey="";return renderOpportunityDetail(body,payload)}
    const alt=(path.alternate_packages||[])[0]||null,owner=path.owner_context_status==="observed_history"?"Observed history attached":"Owner history unavailable",risks=path.risks||[],screened=path.deep_evaluation_status==="prelim_screened",pathStatus=pathAuthority(path);
    body.innerHTML="<section class='market-ns-detail market-ns-path-detail'><div class='market-ns-detail-top'><button type='button' class='text-button' data-path-back>‹ Opportunity</button><span class='market-ns-status "+esc(pathStatus.key)+"'>"+esc(pathStatus.label)+"</span></div><div class='market-ns-detail-hero'><div><p class='eyebrow'>Candidate Path Detail</p><h2>"+esc(labels(row.receive).join(" + ")||item.need_dimension)+" via "+esc(row.counterparty_name||"counterparty")+"</h2><p class='market-ns-detail-copy'>"+(screened?"This route survived bounded preliminary screening. It is not a final trade verdict.":"This route is a governed market match; bounded bilateral screening has not run for it yet.")+"</p></div><div class='market-ns-detail-actions'><button type='button' class='primary-button' data-market-trade>Evaluate in Trade Center</button></div></div>"+packageMarkup(row)+"<div class='market-ns-detail-grid'><article><small>Strategic fit</small><strong>"+esc(item.need_dimension)+" · "+esc(item.strategic_relevance)+"</strong></article><article><small>Economics</small><strong>"+esc(words(path.economic_screen))+"</strong></article><article><small>Bilateral rationale</small><strong>"+esc(words(path.bilateral_plausibility))+"</strong><span>"+esc(words(path.negotiation_feasibility_shape||"unavailable"))+"</span></article><article><small>Owner context</small><strong>"+esc(owner)+"</strong><span>Descriptive only; no acceptance probability.</span></article></div>"+(risks.length?"<div class='market-ns-risk-strip'><small>Important sacrifice / risk</small><strong>"+esc(risks[0])+"</strong></div>":"")+(alt?"<div class='market-ns-alt-package'><small>Materially distinct alternative package</small>"+packageMarkup(alt)+"</div>":"")+"<p class='market-ns-deep-note'>Exact season impact has not been run for discovery. Trade Center owns full bilateral Decision and targeted 50,000-run Simulation.</p></section>";
    body.querySelector("[data-path-back]")?.addEventListener("click",()=>{market.pathKey="";renderOpportunityDetail(body,payload)});
    body.querySelector("[data-market-trade]")?.addEventListener("click",()=>window.fsfflOpenOpportunityInTradeCenter?.(row));
  }

  function currentCalculatedState(payload){
    return payload?.search_posture?.calculated_competitive_state||payload?.search_posture?.calculated_state||"unknown";
  }
  function finderMode(){
    const intent=selectedIntent().intent;
    return intent==="target"?"target":intent==="shop"?"shop":intent==="position"?"position":intent==="owner"?"owner":"improve";
  }
  function targetOptions(mode){
    const teamId=context().team_id;
    if(!market.playerLoaded)return[];
    if(mode==="shop")return market.playerRows.filter(row=>String(row.owner_team_id||"")===String(teamId));
    if(mode==="target")return market.playerRows.filter(row=>row.roster_status==="rostered"&&String(row.owner_team_id||"")!==String(teamId));
    return[];
  }
  function ownerOptions(){return(context().teams||[]).filter(team=>String(team.team_id)!==String(context().team_id)).map(team=>[team.team_id,team.display_name]).sort((a,b)=>String(a[1]).localeCompare(String(b[1])))}
  function intentValueControl(mode){
    const current=selectedIntent().value||"";
    if(mode==="position")return"<label><span>Position</span><select data-finder-intent-value><option value=''>Choose position</option>"+["QB","RB","WR","TE"].map(v=>"<option value='"+v+"'"+(current===v?" selected":"")+">"+v+"</option>").join("")+"</select></label>";
    if(mode==="owner")return"<label><span>Owner / team</span><select data-finder-intent-value><option value=''>Choose owner</option>"+ownerOptions().map(([id,name])=>"<option value='"+esc(id)+"'"+(String(current)===String(id)?" selected":"")+">"+esc(name)+"</option>").join("")+"</select></label>";
    if(mode==="target"||mode==="shop"){
      const rows=targetOptions(mode);
      return"<label><span>"+(mode==="target"?"Target player":"Player to shop")+"</span><select data-finder-intent-value><option value=''>Choose player</option>"+rows.map(row=>"<option value='player:"+esc(row.player_id)+"'"+(current==="player:"+row.player_id?" selected":"")+">"+esc(row.full_name)+" · "+esc(row.owner_team_name||row.roster_status)+"</option>").join("")+"</select></label>";
    }
    return"";
  }
  function pathAuthority(path){
    if(path?.bilateral_plausibility==="counterparty_dominated"||path?.bilateral_plausibility==="focal_dominated")return{key:"match",label:"High friction"};
    if(path?.deep_evaluation_status!=="prelim_screened")return{key:"needs",label:"Needs preliminary screen"};
    if(path?.bilateral_plausibility==="bilateral_supported")return{key:"investigate",label:"Prelim plausible"};
    if(path?.bilateral_plausibility==="bilateral_friction")return{key:"needs",label:"Bilateral friction"};
    return{key:"match",label:"Market match only"};
  }
  function finderPaths(payload){
    const f=market.finderFilters,intent=selectedIntent(),mode=finderMode(),selectedValue=String(intent.value||"");
    let paths=[...candidatePaths(payload)];
    const row=path=>representative(path)||{};
    if(mode!=="improve"&&!selectedValue)return[];
    if(mode==="position")paths=paths.filter(path=>String(row(path).target_position||"")===selectedValue);
    if(mode==="owner")paths=paths.filter(path=>String(path.counterparty_team_id||"")===selectedValue);
    if(mode==="target")paths=paths.filter(path=>(row(path).receive||[]).some(item=>String(item.asset_ref||"")===selectedValue));
    if(mode==="shop")paths=paths.filter(path=>(row(path).send||[]).some(item=>String(item.asset_ref||"")===selectedValue));
    if(f.position)paths=paths.filter(path=>String(row(path).target_position||"")===f.position);
    if(f.team)paths=paths.filter(path=>String(path.counterparty_team_id||"")===f.team);
    if(f.status)paths=paths.filter(path=>pathAuthority(path).key===f.status);
    if(f.deal==="one")paths=paths.filter(path=>(row(path).send||[]).length===1);
    if(f.deal==="multi")paths=paths.filter(path=>(row(path).send||[]).length>1);
    if(f.assets==="players")paths=paths.filter(path=>[...(row(path).send||[]),...(row(path).receive||[])].every(item=>item.asset_kind==="player"));
    if(f.assets==="picks")paths=paths.filter(path=>[...(row(path).send||[]),...(row(path).receive||[])].some(item=>item.asset_kind==="pick"));
    if(f.sort==="closest")paths.sort((a,b)=>(row(a).market_gap_ratio??Infinity)-(row(b).market_gap_ratio??Infinity)||(row(a).search_distance??Infinity)-(row(b).search_distance??Infinity));
    if(f.sort==="need")paths.sort((a,b)=>(row(a).focal_position_strength_index??Infinity)-(row(b).focal_position_strength_index??Infinity));
    if(f.sort==="authority"){
      const authorityRank=path=>path?.deep_evaluation_status==="prelim_screened"?({investigate:0,needs:1,match:2}[pathAuthority(path).key]??2):3;
      paths.sort((a,b)=>authorityRank(a)-authorityRank(b)||((row(a).market_gap_ratio??Infinity)-(row(b).market_gap_ratio??Infinity))||String(a.path_id||"").localeCompare(String(b.path_id||"")));
    }
    return paths;
  }
  function focusLifecycle(){
    return window.fsfflMarketFocus?.status?.()||{
      busy:false,dirty:false,needs_submit:false,error:"",configured:{...selectedIntent(),posture:selectedPosture()},
      submitted:null,completed:null,missing_required_value:false
    };
  }
  function focusCriteriaCopy(value){
    if(!value)return"";
    const mode=value.intent==="target"?"Target player":value.intent==="shop"?"Shop player":value.intent==="position"?"Target position":value.intent==="owner"?"Explore owner/team":"Improve team";
    const posture=POSTURES.find(row=>row[0]===value.posture)?.[1]||words(value.posture||"Calculated");
    return mode+(value.value?" · "+value.value:"")+" · "+posture;
  }
  function finderResultMarkup(payload,paths,lifecycle){
    if(lifecycle.busy){
      return loading("Finding opportunities","The submitted Search is running. No percentage progress is invented; prior results are hidden until this request completes.");
    }
    if(lifecycle.error){
      return unavailable("Search did not complete",lifecycle.error);
    }
    if(lifecycle.needs_submit){
      const copy=lifecycle.missing_required_value
        ?"Choose the required player, position, or owner, then submit the search."
        :"Your criteria changed. Prior results are stale and are hidden until you submit the new search.";
      return unavailable("Ready to find opportunities",copy);
    }
    if(paths.length){
      return paths.slice(0,80).map(path=>{
        const r=representative(path),a=pathAuthority(path);
        return"<article><button type='button' data-finder-open='"+esc(path.path_id)+"'><div><small>"+esc(r.target_position||"Trade path")+" · "+esc(r.counterparty_name||"Owner unavailable")+"</small><strong>"+esc(labels(r.receive).join(" + ")||"Target unavailable")+"</strong><span>"+esc(words(path.bilateral_plausibility))+" · "+esc(words(path.economic_screen))+"</span></div><span class='market-ns-status "+a.key+"'>"+esc(a.label)+"</span><b>"+esc((path.alternate_packages||[]).length+1)+" package variant"+(((path.alternate_packages||[]).length+1)===1?"":"s")+"</b></button></article>";
      }).join("");
    }
    const outcome=payload?.trade_discovery?.focus_outcome||lifecycle.completed?.outcome||null;
    if(outcome?.status==="zero"){
      return unavailable("No candidate path survived this submitted search",outcome.message||"The requested neighborhood was explored but did not produce a surviving candidate path.");
    }
    return unavailable("No paths match this view","The submitted Search may have results outside the current advanced filters.");
  }
  function renderTradeFinder(body,payload){
    if(window.fsfflStrategicExplore)return window.fsfflStrategicExplore.render(body,payload,{directed:true});
    if(market.pathKey)return renderCandidatePathDetail(body,payload);
    if(!payload||payload.status!=="ready"){body.innerHTML=loading("Loading Trade Finder","Server-owned Search is preparing the current candidate workspace.");return}
    if(!market.playerLoaded&&!market.playerLoading)void ensurePlayerUniverse();
    const lifecycle=focusLifecycle(),mode=finderMode(),f=market.finderFilters,paths=finderPaths(payload),calc=words(currentCalculatedState(payload)),diag=marketDiscovery(payload)?.diagnostics||{},screened=Number(diag.preliminary_decision_runs||0),families=Number(diag.path_families_created||candidatePaths(payload).length||0),searchOnly=payload?.delivery?.completeness==="search_only",screenCopy=searchOnly?"Preliminary screening is still running. Search-only matches remain explorable, not recommendations.":screened+" of "+families+" path families received the bounded preliminary Decision screen; unscreened paths remain explicitly marked.";
    const configured=focusCriteriaCopy(lifecycle.configured),completed=focusCriteriaCopy(lifecycle.completed),submitDisabled=lifecycle.busy||lifecycle.missing_required_value;
    const lifecycleCopy=lifecycle.busy
      ?"Running submitted criteria: "+focusCriteriaCopy(lifecycle.submitted)
      :lifecycle.needs_submit
        ?"Configured, not submitted: "+configured
        :completed
          ?"Completed criteria: "+completed
          :"Current automatic workspace; change criteria and submit to run focused discovery.";
    const primary="<div class='market-ns-finder-primary'><label><span>Strategic lens</span><select data-finder-posture>"+POSTURES.map(([key,label])=>"<option value='"+key+"'"+(selectedPosture()===key?" selected":"")+">"+label+"</option>").join("")+"</select></label>"+intentValueControl(mode)+"<div class='market-ns-submit-row'><button type='button' class='primary-button' data-finder-submit "+(submitDisabled?"disabled":"")+">"+(lifecycle.busy?"Finding opportunities…":"Find opportunities")+"</button><span aria-live='polite'>"+esc(lifecycleCopy)+"</span></div></div>";
    const advanced="<details class='market-ns-advanced'><summary>Advanced filters</summary><div class='market-ns-finder-controls'><label><span>Position</span><select data-finder-filter='position'><option value=''>All positions</option>"+["QB","RB","WR","TE"].map(v=>"<option value='"+v+"'"+(f.position===v?" selected":"")+">"+v+"</option>").join("")+"</select></label><label><span>Owner / team</span><select data-finder-filter='team'><option value=''>All owners</option>"+ownerOptions().map(([id,name])=>"<option value='"+esc(id)+"'"+(String(f.team)===String(id)?" selected":"")+">"+esc(name)+"</option>").join("")+"</select></label><label><span>Package shape</span><select data-finder-filter='deal'><option value=''>Any</option><option value='one'"+(f.deal==="one"?" selected":"")+">1-for-1</option><option value='multi'"+(f.deal==="multi"?" selected":"")+">Consolidation</option></select></label><label><span>Assets</span><select data-finder-filter='assets'><option value=''>Players / picks</option><option value='players'"+(f.assets==="players"?" selected":"")+">Players only</option><option value='picks'"+(f.assets==="picks"?" selected":"")+">Includes picks</option></select></label><label><span>Status</span><select data-finder-filter='status'><option value=''>Any status</option><option value='investigate'"+(f.status==="investigate"?" selected":"")+">Prelim plausible</option><option value='needs'"+(f.status==="needs"?" selected":"")+">Needs review</option><option value='match'"+(f.status==="match"?" selected":"")+">Market match / friction</option></select></label><label><span>Sort</span><select data-finder-filter='sort'><option value='search'"+(f.sort==="search"?" selected":"")+">Current Search order</option><option value='closest'"+(f.sort==="closest"?" selected":"")+">Closest market match</option><option value='need'"+(f.sort==="need"?" selected":"")+">Biggest roster need addressed</option><option value='authority'"+(f.sort==="authority"?" selected":"")+">Strongest preliminary evidence</option></select></label><button type='button' class='text-button market-ns-reset' data-finder-reset>Reset filters</button></div></details>";
    const visibleCount=(lifecycle.busy||lifecycle.needs_submit)?0:paths.length;
    body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>Trade Finder</p><h2>What are you trying to do?</h2><p>Configure first, then submit. Calculated competitive state remains "+esc(calc)+"; the strategic lens governs Search admission only where current evidence supports it.</p><p class='market-ns-screen-coverage'>"+esc(screenCopy)+"</p></div><small>"+visibleCount+" candidate path"+(visibleCount===1?"":"s")+"</small></section><div class='market-ns-finder'><div class='market-ns-mode-grid'>"+[["improve","Improve my team"],["target","Target a player"],["shop","Shop a player"],["position","Target a position"],["owner","Explore an owner / team"]].map(([key,label])=>"<button type='button' data-finder-mode='"+key+"' class='"+(mode===key?"active":"")+"'>"+label+"</button>").join("")+"</div>"+primary+advanced+"</div><div class='market-ns-result-list'>"+finderResultMarkup(payload,paths,lifecycle)+"</div>";
    wireFinder(body,payload,mode);
  }
  function wireFinder(body,payload,mode){
    body.querySelectorAll("[data-finder-mode]").forEach(button=>button.addEventListener("click",()=>{
      const next=button.dataset.finderMode;
      market.pathKey="";
      if(next==="improve")window.fsfflMarketIntent?.clear?.();else window.fsfflMarketIntent?.set?.(next,"");
      renderBody(payload);
    }));
    body.querySelector("[data-finder-intent-value]")?.addEventListener("change",event=>{if(mode!=="improve"){window.fsfflMarketIntent?.set?.(mode,event.target.value||"");renderBody(payload)}});
    body.querySelector("[data-finder-posture]")?.addEventListener("change",event=>{window.fsfflOpportunityPosture?.setPosture?.(event.target.value);renderBody(payload)});
    body.querySelector("[data-finder-submit]")?.addEventListener("click",()=>window.fsfflMarketFocus?.submit?.());
    body.querySelectorAll("[data-finder-filter]").forEach(select=>select.addEventListener("change",()=>{market.finderFilters[select.dataset.finderFilter]=select.value;renderBody(payload)}));
    body.querySelector("[data-finder-reset]")?.addEventListener("click",()=>{market.finderFilters={position:"",team:"",status:"",deal:"",assets:"",sort:"authority"};renderBody(payload)});
    body.querySelectorAll("[data-finder-open]").forEach(button=>button.addEventListener("click",()=>{const path=pathById(payload,button.dataset.finderOpen);market.pathKey=button.dataset.finderOpen;market.detailKey=path?.opportunity_id||"";renderCandidatePathDetail(body,payload)}));
  }

  function projectionFromPlayer(player){
    const forecasts=player?.forecasts||[];
    const obs=forecasts.find(item=>item.metric==="fantasy_points"&&item.horizon==="season")||forecasts.find(item=>item.metric==="fantasy_points");
    if(finite(obs?.distribution?.mean))return obs.distribution.mean;
    if(finite(player?.season_fantasy_points_projection))return player.season_fantasy_points_projection;
    return null;
  }
  function deriveRanks(rows){
    const ranked=[...rows].filter(row=>finite(row.market_index)).sort((a,b)=>b.market_index-a.market_index||String(a.full_name).localeCompare(String(b.full_name)));
    ranked.forEach((row,index)=>row.overall_rank=index+1);
    const positions=unique(ranked.map(row=>row.position));
    positions.forEach(position=>ranked.filter(row=>row.position===position).forEach((row,index)=>row.position_rank=index+1));
  }
  const freePageSize=12;
  let freePage=0, freeFitLens='production', freeCollection='auto', freeStateIsCurrent=false;
  let universeGeneration=0;
  async function ensurePlayerUniverse({refreshOptional=false}={}){
    if((market.playerLoaded&&!refreshOptional)||market.playerLoading)return;
    const generation=universeGeneration;
    market.playerLoading=true;if(!refreshOptional)market.playerError=null;renderBody(opp()?.payload||null);
    try{
      const results=await Promise.all([
        api("/api/league/value-lenses?universe=all"),
        api("/api/league/team-views").catch(()=>({team_views:[]}))
      ]);
      if(generation!==universeGeneration)return;
      const lenses=results[0]||{},league=results[1]||{};
      market.playerReadiness=lenses.surface_readiness||null;
      market.playerForecastSummary=lenses.all_player_forecast||null;
      market.playerIntrinsicSummary={
        ...(lenses.fsffl_intrinsic||{}),
        execution:lenses.intrinsic_execution||null
      };
      const analytics=new Map();
      const aligned=lenses.league_state_id&&lenses.league_state_id===league.league_state_id&&lenses.publication_generation_id===league.publication_generation_id;
      const duplicateOwnership=new Set();
      (aligned?league.team_views||[]:[]).forEach(team=>(team.players||[]).forEach(player=>{
        const id=String(player.player_id);
        if(analytics.has(id))duplicateOwnership.add(id);
        analytics.set(id,{...player,analytics_team_id:team.team_id,analytics_team_name:team.display_name});
      }));
      freeStateIsCurrent=!!lenses.league_state_id && lenses.league_state_id===context().state_id &&
        !!lenses.publication_generation_id && lenses.publication_generation_id===(context().capability_readiness?.publication?.generation_id||context().publication_generation_id);
      const identities=new Map();
      for(const row of lenses.players||[])identities.set(row.player_id,(identities.get(row.player_id)||0)+1);
      market.playerRows=(lenses.players||[]).map(row=>{
        const a=analytics.get(String(row.player_id)),serverProjection=finite(row.season_fantasy_points_projection)?row.season_fantasy_points_projection:null,projection=serverProjection??(a?projectionFromPlayer(a):null),serverPpg=finite(row.season_ppg_17)?row.season_ppg_17:null;
        return{
          board_identity:typeof row.player_id==='string'&&!!row.player_id.trim()&&!!row.full_name?.trim()&&
            identities.get(row.player_id)===1&&(!row.asset_ref||row.asset_ref==='player:'+row.player_id),
          discovery_owner:row.roster_status==='rostered'&&!!row.owner_team_id&&!duplicateOwnership.has(String(row.player_id))&&
            !!a&&String(a.analytics_team_id)===String(row.owner_team_id),
          free_identity:typeof row.player_id==='string' && !!row.player_id.trim() && !!row.full_name?.trim() &&
            !!row.position && row.roster_status==='available' && !row.owner_team_id && !a &&
            identities.get(row.player_id)===1 && (!row.asset_ref || row.asset_ref==='player:'+row.player_id),
          confirmedReserve:a?.projected_starter===false&&a.analytics_team_id===row.owner_team_id,
          publishedProjection:serverProjection,forecastModel:row.season_forecast_model_version,forecastDate:row.season_forecast_as_of,
          activity:row.player_status||'unknown',slot:a?.roster_slot,career_status:row.career_status,
          player_id:String(row.player_id),full_name:row.full_name,position:row.position,nfl_team:row.nfl_team||a?.nfl_team||null,age:row.age_years,
          owner_team_id:row.owner_team_id||null,owner_team_name:row.owner_team_name||null,roster_status:row.roster_status|| (row.owner_team_id?"rostered":"available"),
          projected_starter:a?.projected_starter===true,role:a?(a.projected_starter?"starter":"reserve"):(row.roster_status==="available"?"available":"unavailable"),
          projection,ppg:serverPpg??(finite(projection)?projection/17:null),forecast_status:row.season_forecast_status||"unavailable",forecast_reason:row.season_forecast_reason||null,
          market_percentile:row.broad_market_percentile,intrinsic_percentile:row.intrinsic_percentile,
          market_status:row.broad_market_status||"unavailable",market_reason:row.broad_market_reason||null,
          intrinsic_status:row.intrinsic_status||"unavailable",intrinsic_reason:row.intrinsic_reason||null,
          market_index:row.broad_market_value_index,intrinsic_index:row.intrinsic_value_index,
          three_raw:row.three_year_source==='career_current_y1_y3_components'?row.three_year_raw_intrinsic_value:null,
          career_index:row.career_intrinsic_index,career_raw:row.raw_career_forward_reference,intrinsic_overflow:row.intrinsic_index_overflow,career_overflow:row.career_index_overflow,
          market_percentile:row.broad_market_percentile,intrinsic_percentile:row.intrinsic_percentile,value_gap:(finite(row.broad_market_percentile)&&finite(row.intrinsic_percentile)?100*(row.intrinsic_percentile-row.broad_market_percentile):null),overall_rank:null,position_rank:null
        };
      });
      if(window.fsfflStudioEnabled&&aligned&&freeStateIsCurrent){
        const depth=league.current_position_depth;
        const scoped=depth?.league_state_id===lenses.league_state_id&&depth.league_id===context().league_id;
        window.fsfflEdition.attachFranchiseFits(market.playerRows,scoped?depth:null,context().team_id);
      }
      deriveRanks(market.playerRows);market.playerLoaded=true;
      if(lenses?.fsffl_intrinsic?.status==="building"||lenses?.surface_readiness?.status==="building_optional"){
        clearTimeout(market.playerRefreshTimer);
        const retry=Math.max(750,Math.min(5000,Number(lenses.fsffl_intrinsic?.retry_after_ms||lenses.surface_readiness?.retry_after_ms||1500)));
        market.playerRefreshTimer=setTimeout(()=>{market.playerLoaded=false;void ensurePlayerUniverse({refreshOptional:true})},retry);
      }
    }catch(error){if(generation===universeGeneration)market.playerError=error?.message||String(error)}finally{if(generation===universeGeneration){market.playerLoading=false;renderBody(opp()?.payload||null)}}
  }
  function optionList(values,current){return unique(values).sort().map(value=>"<option value='"+esc(value)+"'"+(String(current)===String(value)?" selected":"")+">"+esc(value)+"</option>").join("")}
  function boardRows(){
    const f=market.boardFilters,query=f.query.trim().toLowerCase();let rows=market.playerRows.filter(row=>{
      if(query&&!((row.full_name+" "+(row.owner_team_name||"")+" "+(row.nfl_team||"")+" "+row.position).toLowerCase().includes(query)))return false;
      if(f.position&&row.position!==f.position)return false;
      if(f.owner&&String(row.owner_team_id||"")!==f.owner)return false;
      if(f.nfl&&String(row.nfl_team||"")!==f.nfl)return false;
      if(f.roster==="managed"&&String(row.owner_team_id||"")!==String(context().team_id))return false;
      if(f.roster==="rostered"&&row.roster_status!=="rostered")return false;
      if(f.roster==="available"&&row.roster_status!=="available")return false;
      if(f.role&&row.role!==f.role)return false;
      if(f.age==="u24"&&!(finite(row.age)&&row.age<24))return false;
      if(f.age==="24-26"&&!(finite(row.age)&&row.age>=24&&row.age<=26.99))return false;
      if(f.age==="27-29"&&!(finite(row.age)&&row.age>=27&&row.age<=29.99))return false;
      if(f.age==="30p"&&!(finite(row.age)&&row.age>=30))return false;
      return true;
    });
    const sort=market.boardSort,key=sort.key,dir=sort.direction==="asc"?1:-1;
    rows.sort((a,b)=>{const av=a[key],bv=b[key];if(av==null&&bv==null)return String(a.full_name).localeCompare(String(b.full_name));if(av==null)return 1;if(bv==null)return-1;if(typeof av==="number"&&typeof bv==="number")return(av-bv)*dir;return String(av).localeCompare(String(bv))*dir});
    return rows;
  }
  function playerActionContext(row){
    const managed=String(row.owner_team_id||"")===String(context().team_id);
    return"data-pi-owner-team-id='"+esc(row.owner_team_id||"")+"' data-pi-owner-team-name='"+esc(row.owner_team_name||"")+"' data-pi-roster-status='"+esc(row.roster_status)+"' data-pi-managed='"+(managed?"true":"false")+"'";
  }
  function boardSortHeader(key,label,{secondary=false}={}){
    const active=market.boardSort.key===key,dir=active?market.boardSort.direction:"none",arrow=active?(dir==="asc"?" ↑":" ↓"):"";
    return"<th"+(secondary?" class='market-ns-secondary-col'":"")+" aria-sort='"+(active?(dir==="asc"?"ascending":"descending"):"none")+"'><button type='button' class='market-ns-sort-head"+(active?" active":"")+"' data-board-sort-key='"+esc(key)+"'>"+esc(label)+arrow+"</button></th>";
  }
  function playerRowMarkup(row){
    return"<tr><td class='market-ns-player-sticky'><button type='button' class='pi-player-link market-ns-player-link' data-player-intelligence-id='"+esc(row.player_id)+"' "+playerActionContext(row)+"><strong>"+esc(row.full_name)+"</strong><small>"+esc(row.position)+" · "+esc(row.nfl_team||"NFL team unavailable")+"</small></button></td><td>"+age(row.age)+"</td><td>"+esc(row.owner_team_name||(row.roster_status==="available"?"Available":"Unavailable"))+"</td><td title='"+esc(row.market_reason||"")+"'>"+integer(row.market_index)+"</td><td title='"+esc(row.intrinsic_reason||"")+"'>"+(integer(row.intrinsic_index)+(row.intrinsic_overflow?'+':''))+"</td><td title='Career index · 0–10,000; raw Career "+esc(row.career_raw??'unavailable')+"'>"+(integer(row.career_index)+(row.career_overflow?'+':''))+"</td><td class='market-ns-secondary-col'>"+(finite(row.value_gap)?num(row.value_gap,1):"Unavailable")+"</td><td class='market-ns-secondary-col'>"+num(row.ppg,1)+"</td><td class='market-ns-secondary-col'>"+num(row.projection,1)+"</td><td class='market-ns-secondary-col'>"+(row.overall_rank?"#"+row.overall_rank:"Unavailable")+"</td><td class='market-ns-secondary-col'>"+(row.position_rank?"#"+row.position_rank+" "+esc(row.position):"Unavailable")+"</td></tr>";
  }
  const rankingLabels={fit_gain:'Gain over reserve',market_index:'Broad Market',intrinsic_index:'3-Year Intrinsic',career_index:'Career Intrinsic',value_gap:'Percentile gap (pp)',ppg:'Projected PPG',projection:'Projected season pts',age:'Age',overall_rank:'Overall rank',position_rank:'Position rank',full_name:'Player name'};
  let rankingLimit=36;
  function rankingList(rows){
    const key=market.boardSort.key;
    return '<div class="ranking-controls"><label>Order by<select data-board-sort>'+Object.entries(rankingLabels).map(([id,label])=>'<option value="'+id+'">'+label+'</option>').join('')+'</select></label><button type="button" data-board-sort-key="'+esc(key)+'" aria-label="Reverse order">'+(market.boardSort.direction==='asc'?'Ascending':'Descending')+'</button></div>'+
      '<section class="ranking-list field-board"><div class="field-caption"><span>Player · franchise</span><span>'+esc(rankingLabels[key])+'</span></div>'+rows.slice(0,rankingLimit).map(r=>{
        const v=key==='full_name'?r.position:r[key];
        const n=finite(v)?num(v,['age','ppg','value_gap','projection'].includes(key)?1:0)+(key==='career_index'&&r.career_overflow||key==='intrinsic_index'&&r.intrinsic_overflow?'+':''):key==='full_name'?esc(v):['market_index','intrinsic_index','career_index'].includes(key)?'Unavailable':'—';
        return '<button class="field-player" data-player-intelligence-id="'+esc(r.player_id)+'" '+playerActionContext(r)+'>'+window.fsfflEdition.positionTile(r.position)+'<span><b>'+esc(r.full_name)+'</b><small>'+esc(r.owner_team_name||r.roster_status)+'</small></span><strong>'+n+'</strong></button>';
      }).join('')+(rows.length>rankingLimit?'<button class="mf-action" data-more-ranks>Show more players</button>':'')+(!rows.length?'<p>No matching players.</p>':'')+'</section>';
  }
  function renderPlayerBoard(body){
    if(!market.playerLoaded&&window.fsfflStudioEnabled){
      body.innerHTML='<section class="mf-section" role="status"><h3>'+(market.playerError?'Scouting data unavailable':'Reading the player board…')+'</h3>'+
        (market.playerError?'<p>'+esc(market.playerError)+'</p><button class="mf-action">Try again</button>':'')+'</section>';
      if(market.playerError)body.querySelector('button').onclick=()=>{market.playerError=null;void ensurePlayerUniverse();};
      else if(!market.playerLoading)void ensurePlayerUniverse();
      return;
    }
    if(!market.playerLoaded){body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>Player Board</p><h2>Explore the whole player market.</h2><p>Read-only league discovery with separate governed Value lenses.</p></div></section>"+(market.playerError?unavailable("Player Board unavailable",market.playerError):loading("Loading Player Board","Reading current State, Forecast team views and governed Value lenses. No Search or Decision work is launched."));if(!market.playerLoading&&!market.playerError)void ensurePlayerUniverse();return}
    if(window.fsfflStudioEnabled&&scoutingPage!=='rankings'){scoutingBody(body);return;}
    const filtersOpen=window.fsfflStudioEnabled && body.querySelector('.market-ns-board-advanced')?.open;
    const f=market.boardFilters,rows=boardRows(),positions=market.playerRows.map(x=>x.position),owners=market.playerRows.filter(x=>x.owner_team_id).map(x=>x.owner_team_name),nfl=market.playerRows.map(x=>x.nfl_team),forecast=market.playerForecastSummary||{},intrinsic=market.playerIntrinsicSummary||{};
    const intrinsicBuilding=intrinsic.status==="building"||market.playerReadiness?.status==="building_optional",intrinsicReadyCount=market.playerRows.filter(row=>row.intrinsic_status==="ready").length,forecastCopy=Number(forecast.covered_players||0)+" / "+Number(forecast.requested_players||market.playerRows.length)+" players have governed full-season Forecast coverage.",intrinsicCopy=intrinsicBuilding?"3-Year Intrinsic is preparing for the current State/Forecast coordinate; Broad Market remains live.":intrinsic.status==="unavailable"?"3-Year Intrinsic unavailable: "+String(intrinsic.reason||intrinsic.execution?.error||"current governed prerequisite is unavailable"):"3-Year Intrinsic covers "+intrinsicReadyCount+" / "+market.playerRows.length+" players.";
    body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>Player Board</p><h2>See the player market.</h2><p>Broad Market and 3-Year Intrinsic stay separate. "+esc(intrinsicCopy)+" "+esc(forecastCopy)+"</p></div><div class='market-ns-section-actions'><small>"+rows.length+" players</small></div></section><details class='market-ns-advanced market-ns-board-advanced'><summary>Filters & ordering</summary><div class='market-ns-board-controls'><input type='search' data-board-filter='query' value='"+esc(f.query)+"' placeholder='Search player, owner, NFL team or keyword'><select data-board-filter='position'><option value=''>All positions</option>"+optionList(positions,f.position)+"</select><select data-board-filter='age'><option value=''>All ages</option><option value='u24'"+(f.age==="u24"?" selected":"")+">Under 24</option><option value='24-26'"+(f.age==="24-26"?" selected":"")+">24-26</option><option value='27-29'"+(f.age==="27-29"?" selected":"")+">27-29</option><option value='30p'"+(f.age==="30p"?" selected":"")+">30+</option></select><select data-board-filter='owner'><option value=''>All fantasy teams</option>"+unique(market.playerRows.filter(x=>x.owner_team_id).map(x=>[x.owner_team_id,x.owner_team_name])).map(()=> "").join("")+"</select><select data-board-filter='nfl'><option value=''>All NFL teams</option>"+optionList(nfl,f.nfl)+"</select><select data-board-filter='roster'><option value=''>All roster statuses</option><option value='managed'"+(f.roster==="managed"?" selected":"")+">My roster</option><option value='rostered'"+(f.roster==="rostered"?" selected":"")+">Rostered</option><option value='available'"+(f.roster==="available"?" selected":"")+">Available</option></select><select data-board-filter='role'><option value=''>All projected roles</option><option value='starter'"+(f.role==="starter"?" selected":"")+">Projected starters</option><option value='reserve'"+(f.role==="reserve"?" selected":"")+">Projected reserves</option></select><select data-board-sort><option value='market_index'>Broad Market</option><option value='intrinsic_index'>3-Year Intrinsic</option><option value='age'>Age</option><option value='ppg'>PPG</option><option value='projection'>17-game projection</option><option value='overall_rank'>Overall rank</option><option value='position_rank'>Position rank</option><option value='full_name'>Player name</option></select></div></details><div class='market-ns-board-meta'><span>Broad Market and 3-Year Intrinsic are shown side by side and never blended.</span><span>Ranks are presentation ordering only · League Market Value: unavailable · Team Utility: not part of this board.</span></div>"+(window.fsfflStudioEnabled?rankingList(rows):"<div class='market-ns-player-table'><table><thead><tr>"+boardSortHeader("full_name","Player")+boardSortHeader("age","Age",{secondary:true})+"<th class='market-ns-secondary-col'>Fantasy team</th>"+boardSortHeader("market_index","Broad Market")+boardSortHeader("intrinsic_index","3-Year Intrinsic")+boardSortHeader("career_index","Career Intrinsic")+boardSortHeader("value_gap","Δ percentile pts",{secondary:true})+boardSortHeader("ppg","PPG",{secondary:true})+boardSortHeader("projection","17-game projection",{secondary:true})+boardSortHeader("overall_rank","Overall rank",{secondary:true})+boardSortHeader("position_rank","Position rank",{secondary:true})+"</tr></thead><tbody>"+(rows.length?rows.map(playerRowMarkup).join(""):"<tr><td colspan='11'>No players match these filters.</td></tr>")+"</tbody></table></div>");
    if(window.fsfflStudioEnabled){
      const filters=body.querySelector('.market-ns-board-advanced');
      filters.open=Boolean(filtersOpen);
      filters.classList.add('nx-player-rank-filters');
      const labels={position:'Position',age:'Age',owner:'Fantasy team',nfl:'NFL team',roster:'Roster status',role:'Projected role'};
      filters.querySelectorAll('select[data-board-filter]').forEach(control=>control.setAttribute('aria-label',labels[control.dataset.boardFilter]));
      filters.querySelector('[data-board-sort]')?.remove();
      const more=body.querySelector('[data-more-ranks]');if(more)more.onclick=()=>{rankingLimit+=36;renderPlayerBoard(body);body.querySelector('.ranking-list .field-player:nth-of-type('+String(rankingLimit-35)+')')?.focus();};
      const search=filters.querySelector('input[type=search]');
      search.className='board-search';
      search.setAttribute('aria-label','Search players, teams or owners');
      search.placeholder='Search players, teams or owners';
      filters.before(search);
      const quick=document.createElement('div');
      quick.className='nx-rank-positions';
      quick.innerHTML=window.fsfflEdition.choices('Position','nx-position',
        [['','All'],...['QB','RB','WR','TE'].filter(pos=>positions.includes(pos)).map(pos=>[pos,pos])],f.position);
      quick.querySelectorAll('[data-nx-position]').forEach(b=>b.onclick=()=>{
        market.boardFilters.position=b.dataset.nxPosition;rankingLimit=36;renderPlayerBoard(body);
        [...body.querySelectorAll('[data-nx-position]')].find(a=>a.dataset.nxPosition===b.dataset.nxPosition)?.focus();
      });
      search.after(quick);
      filters.insertAdjacentHTML('afterend',boardFilterChips());
      wireBoardFilterChips(body,renderPlayerBoard);

      const heading=body.querySelector('.market-ns-section-head');
      const coverage=document.createElement('details');
      coverage.className='board-coverage';
      const summary=document.createElement('summary');
      summary.textContent='Coverage and valuation details';
      coverage.append(summary,heading.querySelector('p:last-child'),body.querySelector('.market-ns-board-meta'));
      body.append(coverage);
      heading.querySelector('h2').textContent=rows.length+' player'+(rows.length===1?'':'s');
      heading.querySelector('.eyebrow').remove();
      heading.querySelector('.market-ns-section-actions').remove();
    }
    const ownerSelect=body.querySelector("[data-board-filter='owner']");if(ownerSelect){ownerSelect.innerHTML="<option value=''>All fantasy teams</option>"+[...new Map(market.playerRows.filter(x=>x.owner_team_id).map(x=>[String(x.owner_team_id),x.owner_team_name])).entries()].sort((a,b)=>String(a[1]).localeCompare(String(b[1]))).map(([id,name])=>"<option value='"+esc(id)+"'"+(f.owner===id?" selected":"")+">"+esc(name)+"</option>").join("")}
    const sort=body.querySelector("[data-board-sort]");if(sort)sort.value=market.boardSort.key;
    body.querySelectorAll("[data-board-filter]").forEach(control=>control.addEventListener(control.tagName==="INPUT"?"input":"change",()=>{market.boardFilters[control.dataset.boardFilter]=control.value;rankingLimit=36;
      const editing=window.fsfflStudioEnabled && control.type==="search";
      const caret=editing?control.selectionStart:null;
      renderPlayerBoard(body);
      if(editing){
        const field=body.querySelector('.board-search');
        field.focus({preventScroll:true});
        field.setSelectionRange(caret,caret);
      }else if(window.fsfflStudioEnabled){
        window.fsfflMobile?.restorePickerFocus?.(body.querySelector('[data-board-filter="'+control.dataset.boardFilter+'"]'));
      }
    }));
    sort?.addEventListener("change",()=>{market.boardSort={key:sort.value,direction:["age","full_name","overall_rank","position_rank"].includes(sort.value)?"asc":"desc"};renderPlayerBoard(body)});
    body.querySelectorAll("[data-board-sort-key]").forEach(button=>button.addEventListener("click",()=>{const key=button.dataset.boardSortKey,ascendingDefault=["age","full_name","overall_rank","position_rank"].includes(key),direction=market.boardSort.key===key?(market.boardSort.direction==="asc"?"desc":"asc"):(ascendingDefault?"asc":"desc");market.boardSort={key,direction};renderPlayerBoard(body)}));
  }

  function freeFitReason(row){
    const matches=tradeRows().filter(item=>String(item.target_position||"")===String(row.position||"")&&finite(item.focal_position_strength_rank));
    if(matches.length){
      matches.sort((a,b)=>(a.focal_position_strength_index??Infinity)-(b.focal_position_strength_index??Infinity));
      return "Addresses "+row.position+" depth · current league position rank #"+matches[0].focal_position_strength_rank+".";
    }
    if(finite(row.projection))return "Forecast available; team-specific roster-fit ranking is not available for this player.";
    return "Roster-fit evidence unavailable until governed Forecast coverage is available.";
  }
  function freeRows(){
    const f=market.freeFilters,query=f.query.trim().toLowerCase();let rows=market.playerRows.filter(row=>row.roster_status==="available");
    rows=rows.filter(row=>(!query||(row.full_name+" "+row.position+" "+(row.nfl_team||"")).toLowerCase().includes(query))&&(!f.position||row.position===f.position)&&(!f.nfl||row.nfl_team===f.nfl));
    const {key,direction}=market.freeSort;
    const read=key==='fit_gain'?row=>selectedFit(row)?.gain:row=>row[key];
    rows.sort((a,b)=>{
      const av=read(a),bv=read(b);
      if(av==null && bv==null)return String(a.full_name).localeCompare(String(b.full_name));
      if(av==null)return 1;
      if(bv==null)return -1;
      const compared=typeof av==='number'&&typeof bv==='number'?av-bv:String(av).localeCompare(String(bv));
      return direction==='asc'?compared:-compared;
    });
    return rows;
  }
  function selectedFit(row){
    if(!row)return null;
    return freeFitLens==='production'?row.franchiseFit:row.reserveFits?.[freeFitLens];
  }
  const fitLenses=[['production','Season production'],['threeYear','3-Year contribution'],['career','Career contribution'],['development','Developmental depth'],['flexibility','Multiple reserve options']];
  function matchesCollection(row,collection){
    if(collection==='fit')return !!selectedFit(row);
    if(collection==='forecast')return ['active','injured','pup'].includes(row.activity) && row.forecast_status==='ready' && finite(row.projection);
    if(collection==='intrinsic')return (row.intrinsic_status==='ready' && finite(row.intrinsic_index)) ||
      (row.career_status==='ready' && finite(row.career_index));
    return true;
  }
  function freeCard(row){
    const key=market.freeSort.key;
    const overflow=key==='intrinsic_index' && row.intrinsic_overflow || key==='career_index' && row.career_overflow;
    const status=String(row.activity).replaceAll('_',' ');
    const projection=row.forecast_status==='ready' && finite(row.projection)?num(row.projection,1)+' projected pts':'Season projection unavailable';
    const canEvaluate=freeStateIsCurrent && !!context().team_id;
    const fit=freeCollection==='fit'?selectedFit(row):row.franchiseFit;
    const contextLine=fit?'<small class="ed-roster-fit">+'+num(fit.gain,1)+' '+esc(fit.unit||'season pts')+' vs '+esc(fit.reserve)+(fit.years?' · '+num(fit.years,1)+' years younger':'')+
      (fit.reserveOptions?' · '+fit.reserveOptions.length+' eligible reserve comparisons':'')+(fit.rank?' · '+esc(row.position)+' #'+fit.rank+' of '+fit.count:'')+'</small>':'';
    return '<article class="ed-free-row"><button type="button" class="ed-scout-row" data-player-intelligence-id="'+esc(row.player_id)+'" '+
      playerActionContext(row)+'>'+window.fsfflEdition.positionTile(row.position)+'<span><b>'+esc(row.full_name)+'</b><small>'+
      esc([row.nfl_team,status,projection].filter(Boolean).join(' · '))+'</small>'+contextLine+'</span><strong>'+
      window.fsfflMobile.fmt(key==="fit_gain"?fit?.gain:row[key],1)+(overflow && finite(row[key])?'+':'')+'</strong></button>'+
      (canEvaluate?'<button type="button" class="ed-add" aria-label="Evaluate add/drop for '+esc(row.full_name)+'" data-free-evaluate="'+esc(row.player_id)+'">Add/drop</button>':'')+'</article>';
  }
  function waiverResultMarkup(result){
    if(!result)return"";if(result.error)return"<div class='market-ns-waiver-result'><strong>Evaluation unavailable</strong><span>"+esc(result.error)+"</span></div>";
    const delta=result.team_delta||{},competitive=delta.competitive||{},assessment=result.material_assessment||{};
    if(window.fsfflStudioEnabled){
      const displayDelta=(value,digits=2)=>finite(value)?(value>0?'+':'')+num(value,digits):'—';
      const percentDelta=value=>finite(value)?displayDelta(100*value,2)+' pp':'—';
      return '<div class="market-ns-waiver-result ed-waiver-result" role="status"><div><small>Add/drop decision</small><strong>'+
        esc(words(assessment.disposition||"Unavailable"))+'</strong><span>'+esc(words(result.action_authority||"Unavailable"))+'</span></div>'+
        '<div><small>Expected wins</small><strong>'+displayDelta(competitive.expected_wins)+'</strong></div>'+
        '<div><small>Playoff odds</small><strong>'+percentDelta(competitive.playoff_probability)+'</strong></div>'+
        '<div><small>Title odds</small><strong>'+percentDelta(competitive.championship_probability)+'</strong></div>'+
        '<div><small>Simulations</small><strong>'+integer(result.scenario_simulation_count)+'</strong></div></div>'+window.fsfflEdition.resultComparison(result)+window.fsfflEdition.comparisonBasis(result);
    }
    return"<div class='market-ns-waiver-result'><div><small>Governed disposition</small><strong>"+esc(words(assessment.disposition||"Unavailable"))+"</strong><span>Action authority: "+esc(words(result.action_authority||"Unavailable"))+"</span></div><div><small>Expected wins</small><strong>"+(finite(competitive.expected_wins)?(competitive.expected_wins>0?"+":"")+competitive.expected_wins.toFixed(2):"Unavailable")+"</strong></div><div><small>Playoff odds</small><strong>"+(finite(competitive.playoff_probability)?(competitive.playoff_probability>0?"+":"")+(competitive.playoff_probability*100).toFixed(1)+" pp":"Unavailable")+"</strong></div><div><small>Simulation</small><strong>"+(result.scenario_simulation_count?Number(result.scenario_simulation_count).toLocaleString():"Unavailable")+"</strong></div></div>";
  }
  function waiverEvaluator(){
    const add=market.waiverPlayer;if(!add)return"";
    const comparison=market.waiverComparison;
    const managed=market.playerRows.filter(row=>String(row.owner_team_id||"")===String(context().team_id) && (!window.fsfflStudioEnabled||!['TAXI','IR'].includes(row.slot))).sort((a,b)=>(a.projected_starter?1:0)-(b.projected_starter?1:0)||String(a.full_name).localeCompare(String(b.full_name)));
    return"<section class='market-ns-waiver'><div class='market-ns-detail-top'><div><p class='eyebrow'>Add / Drop Detail</p><h3>Add "+esc(add.full_name)+"</h3><p>"+(window.fsfflStudioEnabled&&comparison?"The roster comparison starts with "+esc(comparison.reserve)+". Choose any eligible drop or an open slot.":"Choose a drop candidate. The governed evaluator runs only when you ask.")+"</p></div><button type='button' class='text-button' data-waiver-close>Close</button></div><label><span>Drop from your roster</span><select data-waiver-drop><option value=''>Use open roster slot</option>"+managed.map(row=>"<option value='"+esc(row.player_id)+"'"+(market.waiverDrop===row.player_id?" selected":"")+">"+esc(row.full_name)+" · "+esc(row.position)+" · "+esc(row.role)+(comparison?.reserveOptions?.includes(row.player_id)?" · Qualifying reserve":"")+"</option>").join("")+"</select></label><button type='button' class='primary-button' data-waiver-run "+(market.waiverBusy?"disabled":"")+">"+(market.waiverBusy?"Running governed evaluation…":"Evaluate add/drop")+"</button>"+waiverResultMarkup(market.waiverResult)+"</section>";
  }
  function renderFreeAgents(body){
    if(!market.playerLoaded){body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>Free Agents</p><h2>What can I add without a trade?</h2><p>Available-player discovery is immediate; add/drop evaluation is explicit.</p></div></section>"+(market.playerError?unavailable("Free Agents unavailable",market.playerError):loading("Loading available players","Reading current State, Forecast and separate Value lenses."));if(!market.playerLoading&&!market.playerError)void ensurePlayerUniverse();return}
    const f=market.freeFilters,rows=freeRows(),nfl=market.playerRows.filter(x=>x.roster_status==="available").map(x=>x.nfl_team),forecast=market.playerForecastSummary||{},intrinsic=market.playerIntrinsicSummary||{},availableForecasted=market.playerRows.filter(x=>x.roster_status==="available"&&x.forecast_status==="ready").length,availableIntrinsic=market.playerRows.filter(x=>x.roster_status==="available"&&x.intrinsic_status==="ready").length,availableTotal=market.playerRows.filter(x=>x.roster_status==="available").length,intrinsicNote=intrinsic.status==="building"?"Intrinsic is preparing.":intrinsic.status==="unavailable"?"Intrinsic unavailable: "+String(intrinsic.reason||intrinsic.execution?.error||"governed prerequisite unavailable"):"Intrinsic coverage "+availableIntrinsic+" / "+availableTotal+".";
    const freeControls="<div class='market-ns-free-controls'><input type='search' data-free-filter='query' value='"+esc(f.query)+"' placeholder='Search available player'><select data-free-filter='position'><option value=''>All positions</option>"+optionList(["QB","RB","WR","TE"],f.position)+"</select><select data-free-filter='nfl'><option value=''>All NFL teams</option>"+optionList(nfl,f.nfl)+"</select><select data-free-sort><option value='market_index'>Broad Market</option><option value='intrinsic_index'>3-Year Intrinsic</option><option value='projection'>17-game projection</option><option value='ppg'>PPG</option><option value='age'>Age</option><option value='position_rank'>Position rank</option></select></div>";
    if(!window.fsfflStudioEnabled){
      body.innerHTML="<section class='market-ns-section-head'><div><p class='eyebrow'>Free Agents</p><h2>Available players</h2><p>No waiver priority is invented. Governed full-season Forecast coverage is "+availableForecasted+" / "+availableTotal+" available players; uncovered Forecast stays unavailable. "+esc(intrinsicNote)+"</p></div><small>"+rows.length+" available</small></section>"+waiverEvaluator()+freeControls+"<div class='market-ns-free-list'>"+(rows.length?rows.map(row=>"<article><button type='button' class='market-ns-free-player pi-player-link' data-player-intelligence-id='"+esc(row.player_id)+"' "+playerActionContext(row)+"><span><strong>"+esc(row.full_name)+"</strong><small>"+esc(row.position)+" · "+esc(row.nfl_team||"NFL team unavailable")+" · "+esc(freeFitReason(row))+"</small></span><span><small>PPG</small><b>"+num(row.ppg,1)+"</b></span><span><small>17-game</small><b>"+num(row.projection,1)+"</b></span><span><small>Broad Market</small><b>"+integer(row.market_index)+"</b></span><span><small>3-Year Intrinsic</small><b>"+(integer(row.intrinsic_index)+(row.intrinsic_overflow?'+':''))+"</b></span><span title='raw Career "+esc(row.career_raw??'unavailable')+"'><small>Career Intrinsic</small><b>"+(integer(row.career_index)+(row.career_overflow?'+':''))+"</b></span></button><button type='button' class='secondary-button' data-free-evaluate='"+esc(row.player_id)+"'>Evaluate add/drop</button></article>").join(""):unavailable("No available players match","Change the filters to broaden the list."))+"</div>";
    }
    if(window.fsfflStudioEnabled){
      const pool=market.playerRows.filter(r=>r.free_identity && r.activity!=='retired');
      if(freeCollection==='auto')freeCollection=rows.some(r=>r.franchiseFit)?'fit':'forecast';
      const eligible=rows.filter(r=>r.free_identity && r.activity!=='retired' && matchesCollection(r,freeCollection));
      const pages=Math.max(1,Math.ceil(eligible.length/freePageSize));
      freePage=Math.min(freePage,pages-1);
      const first=freePage*freePageSize, visible=eligible.slice(first,first+freePageSize);
      const orderControls=freeCollection==='fit'?freeControls.replace('<select data-free-sort>',"<select data-free-sort><option value='fit_gain'>Gain over reserve</option>"):freeControls;
      const controls=orderControls.replace("<option value='projection'>","<option value='career_index'>Career Intrinsic</option><option value='projection'>");
      body.innerHTML='<section class="ed-free-discovery"><header><small>Waiver scouting</small><h2>Who can help this roster?</h2></header>'+
        '<nav class="ed-collections" aria-label="Discovery group">'+
        [['fit','Roster fits'],['forecast','Projected'],['intrinsic','Dynasty coverage'],['all','All available']].map(([id,label])=>
          '<button type="button" data-ed-collection="'+id+'" aria-pressed="'+(freeCollection===id)+'"><b>'+
          pool.filter(r=>matchesCollection(r,id)).length+'</b><span>'+label+'</span></button>').join('')+
        '</nav><p>'+({fit:freeFitLens==='production'?'Both season projections use the same model and vintage.':freeFitLens==='flexibility'?'At least two same-position reserves can be exchanged for higher season production while preserving or improving Career contribution. The listed gain uses the lowest projected eligible reserve.':freeFitLens==='development'?'At least two years younger than a same-position reserve, with higher published Career contribution.':'Higher native contribution than a same-position reserve in this publication.',forecast:'Active or injured-list players with a published full-season projection.',
        intrinsic:'Available players with a published 3-Year or Career Intrinsic observation.',
        all:'Unrostered player identities in this league. Check activity and coverage before evaluating a move.'})[freeCollection]+'</p>'+(freeCollection==='fit'?'<label>Compare with your reserves<select data-fit-lens>'+
        fitLenses.map(([id,label])=>'<option value="'+id+'" '+(id===freeFitLens?'selected':'')+'>'+label+'</option>').join('')+'</select></label>':'')+'</section>'+
        waiverEvaluator()+controls+'<section class="ed-free-list"><header><h3>'+eligible.length+' matching '+(eligible.length===1?'player':'players')+
        '</h3><small>'+esc(rankingLabels[market.freeSort.key])+'</small></header>'+
        visible.map(freeCard).join('')+(visible.length?'':'<p>There are no matches in this group. Change the position, search or discovery group.</p>')+
        (pages>1?'<nav class="ed-pagination" aria-label="Free agent results"><button data-ed-turn="-1" '+(freePage===0?'disabled':'')+
        '>Previous</button><span>'+String(first+1)+'–'+String(first+visible.length)+' of '+eligible.length+'</span><button data-ed-turn="1" '+
        (freePage===pages-1?'disabled':'')+'>Next</button></nav>':'')+'</section>';
      const position=body.querySelector('[data-free-filter="position"]');
      position.innerHTML='<option value="">All positions</option>'+optionList(pool.map(r=>r.position),f.position);
      body.querySelectorAll('.market-ns-free-controls :is(input,select)').forEach((el,i)=>{
        el.setAttribute('aria-label',['Search free agents','Position','NFL team','Order by'][i]);
      });
      const lens=body.querySelector('[data-fit-lens]');
      if(lens)lens.onchange=()=>{freeFitLens=lens.value;market.freeSort={key:'fit_gain',direction:'desc'};freePage=0;renderFreeAgents(body);window.fsfflMobile?.restorePickerFocus?.(body.querySelector('[data-fit-lens]'));};
      body.querySelectorAll('[data-ed-collection]').forEach(button=>button.onclick=()=>{
        freeCollection=button.dataset.edCollection;
        if(freeCollection==='fit')market.freeSort={key:'fit_gain',direction:'desc'};
        else if(market.freeSort.key==='fit_gain')market.freeSort={key:'market_index',direction:'desc'};
        freePage=0;renderFreeAgents(body);
        body.querySelector('[data-ed-collection][aria-pressed="true"]')?.focus({preventScroll:true});
      });
      body.querySelectorAll('[data-ed-turn]').forEach(button=>button.onclick=()=>{
        freePage+=Number(button.dataset.edTurn);renderFreeAgents(body);
        const firstPlayer=body.querySelector('.ed-scout-row');
        firstPlayer?.focus({preventScroll:true});firstPlayer?.scrollIntoView({block:'nearest'});
      });
    }
    const sort=body.querySelector("[data-free-sort]");if(sort)sort.value=market.freeSort.key;
    body.querySelectorAll("[data-free-filter]").forEach(control=>control.addEventListener(control.tagName==="INPUT"?"input":"change",()=>{market.freeFilters[control.dataset.freeFilter]=control.value;freePage=0;
      const caret=control.type==='search'?control.selectionStart:null;renderFreeAgents(body);
      const next=body.querySelector('[data-free-filter="'+control.dataset.freeFilter+'"]');
      if(control.type==='search'){next.focus({preventScroll:true});next.setSelectionRange(caret,caret)}else window.fsfflMobile?.restorePickerFocus?.(next)}));
    sort?.addEventListener("change",()=>{freePage=0;market.freeSort={key:sort.value,direction:["age","position_rank"].includes(sort.value)?"asc":"desc"};renderFreeAgents(body)});
    body.querySelectorAll("[data-free-evaluate]").forEach(button=>button.addEventListener("click",()=>{market.waiverSeq++;market.waiverBusy=false;market.waiverPlayer=market.playerRows.find(row=>row.player_id===button.dataset.freeEvaluate)||null;market.waiverComparison=window.fsfflStudioEnabled?(freeCollection==='fit'?selectedFit(market.waiverPlayer):market.waiverPlayer?.franchiseFit):null;market.waiverDrop=market.waiverComparison?.reserveId||"";market.waiverResult=null;renderFreeAgents(body);document.querySelector(".market-ns-waiver")?.scrollIntoView({behavior:"smooth",block:"nearest"})}));
    body.querySelector("[data-waiver-close]")?.addEventListener("click",()=>{market.waiverSeq++;market.waiverBusy=false;market.waiverPlayer=null;market.waiverResult=null;renderFreeAgents(body)});
    body.querySelector("[data-waiver-drop]")?.addEventListener("change",event=>{market.waiverDrop=event.target.value||"";market.waiverSeq++;market.waiverResult=null;market.waiverBusy=false;renderFreeAgents(body);window.fsfflMobile?.restorePickerFocus?.(body.querySelector("[data-waiver-drop]"))});
    body.querySelector("[data-waiver-run]")?.addEventListener("click",runWaiver);
  }
  async function runWaiver(){
    if(!market.waiverPlayer||market.waiverBusy)return;const id=++market.waiverSeq,ctx=context(),stateId=ctx.state_id;
    market.waiverBusy=true;market.waiverResult=null;renderBody(opp()?.payload||null);
    try{
      const result=await api("/api/opportunities/waiver",{method:"POST",body:JSON.stringify({add_player_id:market.waiverPlayer.player_id,drop_player_id:market.waiverDrop||null})});
      if(id!==market.waiverSeq||context().state_id!==stateId)return;market.waiverResult=result;
    }catch(error){if(id===market.waiverSeq)market.waiverResult={error:error?.message||String(error)}}finally{if(id===market.waiverSeq){market.waiverBusy=false;renderBody(opp()?.payload||null)}}
  }

  function openOwner(teamId){
    if(!teamId)return;
    window.fsfflSetDeepLinkIntent?.({route:"behavioral_intelligence",ownerTeamId:String(teamId)});
    if(typeof setRoute==="function")setRoute("behavioral_intelligence");
  }
  function openTradeFinder(intent,value){
    window.fsfflSetDeepLinkIntent?.({route:"opportunities",marketTab:"for_you",marketIntent:intent||"",marketValue:value||""});
    if(typeof setRoute==="function")setRoute("opportunities");
  }
  function openFreeAgent(playerId){
    window.fsfflSetDeepLinkIntent?.({route:"opportunities",marketTab:"free_agents",playerId:String(playerId||"")});
    if(typeof setRoute==="function")setRoute("opportunities");
  }
  function bootReadOnly(tab){
    market.readOnly=true;market.tab=tab==="free_agents"?"free_agents":"player_board";market.detailKey="";
    const pending=consumeMarketDeepLink();
    shell(null);void ensurePlayerUniverse();
    if(pending?.playerId&&market.tab==="free_agents"){
      const opened=universeGeneration;const timer=setInterval(()=>{if(opened!==universeGeneration){clearInterval(timer);return;}if(market.playerLoaded){clearInterval(timer);const row=market.playerRows.find(x=>x.player_id===String(pending.playerId)&&(!window.fsfflStudioEnabled||freeStateIsCurrent&&x.free_identity&&x.activity!=='retired'));if(row){market.waiverPlayer=row;renderBody(null)}}},50);setTimeout(()=>clearInterval(timer),5000)
    }
  }
  function renderNorthStar(payload){
    market.readOnly=false;
    const pending=consumeMarketDeepLink();
    if(!pending&&market.tab==="player_board"&&payload?.status==="ready"){}else if(!pending&&!TABS.some(row=>row[0]===market.tab))market.tab="for_you";
    shell(payload);
  }
  let scoutingScope;
  function reset(){
    universeGeneration++;
    const c=context(),scope=JSON.stringify([c.user_id,c.league_id,c.team_id,c.state_id,publicationId(c)]);
    if(scoutingScope!==scope){freeFitLens='production';freePage=0;freeCollection='auto';freeStateIsCurrent=false;scoutingPage='discover';inspectedPlayer='';comparedPlayers=[];clearPairReads();scoutingScope=scope;
      for(const filters of [market.boardFilters,market.freeFilters])Object.keys(filters).forEach(key=>{filters[key]='';});}
    clearTimeout(market.playerRefreshTimer);market.playerRefreshTimer=null;market.playerRows=[];market.playerLoaded=false;market.playerLoading=false;market.playerError=null;market.playerReadiness=null;market.playerForecastSummary=null;market.playerIntrinsicSummary=null;market.detailKey="";market.pathKey="";market.waiverPlayer=null;market.waiverResult=null;market.waiverSeq+=1;market.waiverBusy=false;
  }

  window.fsfflMarketNorthStarV2=true;
  window.renderFsfflMarketNorthStar=renderNorthStar;
  window.fsfflMarketNorthStar={version:VERSION,activeTab:()=>market.tab,bootReadOnly,openTab,openTradeFinder,openFreeAgent,openOwner,render:renderNorthStar};
  window.addEventListener("fsffl:product-context-updated",reset);
  window.addEventListener("fsffl:market-focus-applied",()=>{if(onMarket())shell(opp()?.payload||null)});
  window.addEventListener("fsffl:market-focus-state-changed",()=>{if(onMarket()&&market.tab==="trade_finder")renderBody(opp()?.payload||null)});
})();