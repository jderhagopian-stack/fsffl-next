/* Player Intelligence North Star — presentation only.
 * Data authority: canonical State, governed Forecast, Broad Market and Shapley Intrinsic.
 */
(function(){
  'use strict';
  const VERSION='20261222-player-reader';
  const POLL_MS=1500,MAX_POLLS=80;
  let activeId=null,activeTab='overview',overview=null,history=null,generation=0,sheetScrollTop=0,historyView=null,careerScrollLeft=null,marketContext=null;
  let selectedWeek=null, opener=null, inspectedSeason=null, openedScope=null, expandYears=false;
  const scope=()=>JSON.stringify([state?.context?.user_id,state?.context?.league_id,state?.context?.team_id,state?.context?.state_id,state?.context?.publication_generation_id]);
  const expandedSeasons=new Set();

  const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#039;");
  const finite=v=>typeof v==='number'&&Number.isFinite(v);
  const num=(v,d=1)=>finite(v)?v.toLocaleString(undefined,{minimumFractionDigits:d,maximumFractionDigits:d}):'—';
  const idx=v=>finite(v)?Math.round(v).toLocaleString():'—';
  const pct=v=>finite(v)?`Percentile ${Math.round(v*100)}`:'—';
  const normalizedPlayerId=value=>{const id=String(value??'').trim();return id&&!['null','undefined','none'].includes(id.toLowerCase())?id:null};
  const tabClass=name=>activeTab===name?'active':'';

  function ensure(){
    let root=document.querySelector('#player-intelligence-root');
    if(root)return root;
    root=document.createElement('div');root.id='player-intelligence-root';root.hidden=true;
    root.innerHTML='<div class="pi-backdrop" data-pi-close></div><section class="pi-sheet" tabindex="-1" role="dialog" aria-modal="true" aria-label="Player Intelligence"><div class="pi-loading">Loading Player Intelligence…</div></section>';
    root.addEventListener('keydown', event => {
      if (event.key !== 'Tab') return;
      const controls = [...root.querySelectorAll('button:not(:disabled),a[href],summary,input:not(:disabled),select:not(:disabled)')]
        .filter(node => node.getClientRects().length);
      const first = controls[0], last = controls.at(-1), active = document.activeElement;
      if (!first || (event.shiftKey ? active === first || active === sheet() : active === last)) {
        event.preventDefault();
        (event.shiftKey ? last : first)?.focus();
      }
    });
    document.body.appendChild(root);
    root.addEventListener('click',event=>{if(event.target.closest('[data-pi-close]'))close()});
    return root;
  }
  function sheet(){return ensure().querySelector('.pi-sheet')}
  function close(){const root=ensure();root.hidden=true;document.body.classList.remove('pi-open');if(opener?.isConnected)opener.focus({preventScroll:true});opener=null;activeId=null;activeTab='overview';overview=null;history=null;historyView=null;careerScrollLeft=null;marketContext=null;sheetScrollTop=0;expandedSeasons.clear();generation+=1}
  // Safari can leave focus on a previous map control when tapping a button.
  function open(playerId,context=null,returnTo=document.activeElement){const id=normalizedPlayerId(playerId);if(!id)return;expandYears=false;inspectedSeason=null;selectedWeek=null;openedScope=scope();activeId=id;activeTab='overview';overview=null;history=null;historyView=null;careerScrollLeft=null;marketContext=context&&typeof context==='object'?{...context}:null;sheetScrollTop=0;expandedSeasons.clear();generation+=1;const g=generation;const root=ensure();if(root.hidden)opener=returnTo;root.hidden=false;sheet().focus({preventScroll:true});document.body.classList.add('pi-open');sheet().innerHTML='<div class="pi-loading"><i></i><strong>Loading Player Intelligence…</strong><span>Forecast, value lenses, and stats load independently.</span></div>';void loadOverview(g,id);void loadHistory(g,id)}

  async function loadOverview(g,id){
    try{
      let payload=null;
      for(let attempt=0;attempt<MAX_POLLS;attempt+=1){
        if(g!==generation)return;
        payload=await api(`/api/player-intelligence/${encodeURIComponent(id)}`);
        if(g!==generation)return;
        overview=payload;render();
        if(!['queued','running'].includes(payload?.value?.intrinsic_status)&&payload?.season_comparison?.status!=='preparing')break;
        await new Promise(resolve=>setTimeout(resolve,Number(payload?.retry_after_ms)||POLL_MS));
      }
      if(g!==generation)return;
    }catch(error){
      if(g!==generation)return;
      sheet().innerHTML=`<button class="pi-close" data-pi-close aria-label="Close">×</button><div class="pi-error"><strong>Player Intelligence unavailable.</strong><p>${esc(error.message||error)}</p></div>`;
    }
  }

  async function loadHistory(g,id){
    try{
      let payload=null;
      for(let attempt=0;attempt<MAX_POLLS;attempt+=1){
        if(g!==generation)return;
        payload=await api(`/api/player-intelligence/${encodeURIComponent(id)}/history`);
        if(g!==generation)return;
        if(payload?.status!=='loading')break;
        history=payload;render();
        await new Promise(resolve=>setTimeout(resolve,Number(payload?.retry_after_ms)||POLL_MS));
      }
      if(g!==generation)return;
      history=payload;render();
    }catch(error){
      if(g!==generation)return;
      history={status:'unavailable',message:error.message||String(error),seasons:[]};render();
    }
  }

  function forecastRows(){return overview?.forecast?.rows||[]}
  function y1(){return forecastRows().find(row=>row.year_index===1)||null}
  function forecastBands(row){
    const u=row?.uncertainty||{};
    const quantiles=[u.p10,u.p25,u.p50,u.p75,u.p90].filter(finite);
    if(quantiles.some((n,i)=>i>0&&n<quantiles[i-1]))return {p10:null,p25:null,p50:null,p75:null,p90:null};
    return {p10:finite(u.p10)?u.p10:null,p25:finite(u.p25)?u.p25:null,p50:finite(u.p50)?u.p50:null,p75:finite(u.p75)?u.p75:null,p90:finite(u.p90)?u.p90:null};
  }
  function seasonKind(row){
    if(row.kind==='actual')return 'Actual';
    if(row.season!==y1()?.target_season)return 'Forecast';
    const c=overview?.season_comparison||{};
    if(c.completed_through_week===18)return 'Final';
    if(String(c.ros_basis||'').includes('prior'))return 'Estimate';
    return overview.forecast?.current_evidence_basis==='preseason_baseline'?'Preseason':'Outlook';
  }
  function trajectoryRows(){
    const actual=(history?.status==='ready'?history.seasons:[]).map(row=>({kind:'actual',season:row.season,expected:row.fantasy_points,median:null,p25:null,p75:null,p10:null,p90:null,ppg:row.fantasy_ppg,rank:row.position_rank}));
    const future=forecastRows().filter(row=>!window.fsfflStudioEnabled||row.year_index===1||overview?.forecast?.future_freshness?.status==='current').map(row=>{const bands=forecastBands(row);return{kind:'forecast',season:row.target_season,expected:row.fantasy_points,median:bands.p50,p25:bands.p25,p75:bands.p75,p10:bands.p10,p90:bands.p90,ppg:row.fantasy_ppg,rank:null}});
    // The closing year's published points are observed. Keep only one point for that season.
    if(window.fsfflStudioEnabled&&overview?.season_comparison?.completed_through_week===18){
      const final=future.find(r=>r.season===y1()?.target_season);
      if(final){
        final.kind='actual';
        return [...actual.filter(r=>r.season!==final.season),...future].sort((a,b)=>a.season-b.season);
      }
    }
    return [...actual,...future].sort((a,b)=>a.season-b.season);
  }
  function chart(preview=false){
    const allRows=trajectoryRows();if(!allRows.length)return'<div class="pi-empty">Trajectory data is unavailable.</div>';
    const actualAll=allRows.filter(row=>row.kind==='actual'),forecastAll=allRows.filter(row=>row.kind==='forecast');
    const rows=preview && !window.fsfflStudioEnabled?[...actualAll.slice(-2),...forecastAll]:allRows;
    const values=[];rows.forEach(row=>[row.expected,row.median,row.p25,row.p75,row.p10,row.p90].forEach(value=>{if(finite(value))values.push(value)}));
    const minimum=Math.min(...values,0),maximum=Math.max(...values,1),range=maximum-minimum;
    const fitted=window.fsfflStudioEnabled&&(preview||!expandYears);
    const width=fitted?(window.innerWidth<620?390:preview?510:660):Math.max(preview?500:620,100+rows.length*(preview?58:72)),height=fitted?(preview?185:225):260,pad={left:preview||fitted?44:12,right:20,top:24,bottom:40},plotW=width-pad.left-pad.right,plotH=height-pad.top-pad.bottom,step=rows.length>1?plotW/(rows.length-1):0;
    const firstYear=rows[0].season,lastYear=rows.at(-1).season;
    const x=index=>pad.left+(window.fsfflStudioEnabled?plotW*window.fsfflEdition.seasonFraction(rows[index].season,firstYear,lastYear):
      rows.length>1?index*step:plotW/2);
    const y=value=>pad.top+plotH-((value-minimum)/range)*plotH;
    const indexed=rows.map((row,index)=>({row,index})),actual=indexed.filter(item=>item.row.kind==='actual'),forecast=indexed.filter(item=>item.row.kind==='forecast');
    const bridge=forecast.length&&actual.length?[actual[actual.length-1],...forecast]:forecast;
    function segments(items,hasEvidence){
      const groups=[];
      let current;
      for(const item of items){
        if(!hasEvidence(item.row)){current=null;continue;}
        if(!current||item.row.season!==current[current.length-1].row.season+1){current=[];groups.push(current);}
        current.push(item);
      }
      return groups;
    }
    const points=(items,key)=>items.map(item=>`${x(item.index).toFixed(1)},${y(item.row[key]).toFixed(1)}`).join(' ');
    function trace(items,key,cls){
      return segments(items,row=>finite(row[key])).map(group=>`<polyline class="${cls}" points="${points(group,key)}"></polyline>`).join('');
    }
    function band(lower,upper,cls){
      return segments(forecast,row=>finite(row[lower])&&finite(row[upper])&&row[lower]<=row[upper]).map(group=>group.length===1?
        `<line class="${cls} pi-single-band" x1="${x(group[0].index)}" x2="${x(group[0].index)}" y1="${y(group[0].row[lower])}" y2="${y(group[0].row[upper])}"></line>`:
        `<polygon class="${cls}" points="${points(group,upper)} ${points([...group].reverse(),lower)}"></polygon>`).join('');
    }
    const seasonStep=window.fsfflStudioEnabled&&lastYear>firstYear?plotW/(lastYear-firstYear):step;
    const firstForecast=forecast[0],boundary=firstForecast&&firstForecast.index>0?x(firstForecast.index)-seasonStep/2:null;
    const grid=[0,.25,.5,.75,1].map(f=>{const gy=pad.top+plotH-(f*plotH),label=minimum+range*f;return `<line class="pi-grid-line" x1="${pad.left}" x2="${width-pad.right}" y1="${gy.toFixed(1)}" y2="${gy.toFixed(1)}"></line>${preview||fitted?`<text class="pi-axis-label" x="${pad.left-8}" y="${(gy+4).toFixed(1)}" text-anchor="end">${num(label,0)}</text>`:''}`}).join('');
    const actualLine=trace(actual,'expected','pi-actual-line');
    const expectedLine=trace(bridge,'expected','pi-expected-line');
    const medianLine=trace(forecast,'median','pi-median-line');
    const shortYears=fitted&&seasonStep>=29&&rows.length>6;
    const yearLabel=index=>shortYears||!fitted||rows.length<=6||index===0||index===rows.length-1||index===firstForecast?.index||((index%Math.ceil(rows.length/5)===0)&&Math.abs(index-(firstForecast?.index??-10))>1&&rows.length-1-index>1);
    const dots=indexed.map(item=>{const row=item.row,px=x(item.index),py=y(row.expected),title=`${row.season} · ${seasonKind(row)} ${num(row.expected,1)} pts${finite(row.median)?` · Median ${num(row.median,1)}`:''}${finite(row.p25)&&finite(row.p75)?` · IQR ${num(row.p25,1)}–${num(row.p75,1)}`:''}`;return `<g data-pi-point="${item.index}"><title>${esc(title)}</title>${window.fsfflStudioEnabled&&finite(row.expected)?`<circle class="pi-hit" cx="${px}" cy="${py}" r="15" fill="transparent"></circle>`:''}${finite(row.expected)?`<circle class="pi-chart-point ${row.kind}" cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="4"></circle>`:''}${finite(row.median)&&(!finite(row.expected)||Math.abs(row.median-row.expected)>.01)?`<circle class="pi-chart-point median" cx="${px.toFixed(1)}" cy="${y(row.median).toFixed(1)}" r="3"></circle>`:''}<text class="pi-season-label" x="${px.toFixed(1)}" y="${height-14}" text-anchor="middle">${yearLabel(item.index)?esc(shortYears?'’'+String(row.season).slice(-2):row.season):''}</text></g>`}).join('');
    const inspect=window.fsfflStudioEnabled?'<label class="pi-inspect-season">Inspect a season<select data-pi-season>'+
      rows.map((row,index)=>'<option value="'+index+'">'+esc(row.season)+' · '+seasonKind(row)+'</option>').join('')+
      '</select></label>':'';
    const mode=preview?'preview':'full';
    const pointScale=preview||fitted?'':`<div class="pi-career-point-scale"><svg viewBox="0 0 44 ${height}" preserveAspectRatio="none" role="img" aria-label="Fantasy points scale">${[0,.25,.5,.75,1].map(f=>`<text class="pi-career-axis-label" x="36" y="${(pad.top+plotH-f*plotH+4).toFixed(1)}" text-anchor="end">${num(minimum+range*f,0)}</text>`).join('')}</svg></div>`;
    return `<div class="pi-trajectory-frame ${preview?'preview':''} ${fitted?'ed-fit':''}"><small class="pi-plot-unit">Season fantasy points</small>${(!window.fsfflStudioEnabled||!preview)&&overview?.forecast?.future_source?.label?'<small class="pi-plot-unit">'+esc(overview.forecast.future_source.label)+'</small>':''}<div class="pi-career-plot">${pointScale}<div class="pi-trajectory-scroll" data-pi-trajectory="${mode}"><svg class="pi-trajectory-svg" viewBox="0 0 ${width} ${height}" style="min-width:${width}px" role="img" aria-label="Continuous career trajectory from historical actuals into current-season forecast, Year 2, and Year 3">${grid}${band('p10','p90','pi-outer-band')}${band('p25','p75','pi-iqr-band')}${boundary!==null?`<line class="pi-boundary" x1="${boundary.toFixed(1)}" x2="${boundary.toFixed(1)}" y1="${pad.top}" y2="${pad.top+plotH}"></line><text class="pi-phase-label-svg" x="${Math.min(boundary+8,width-78).toFixed(1)}" y="${pad.top-9}">FORECAST</text><text class="pi-phase-label-svg actual" x="${Math.min(boundary-8,width-90).toFixed(1)}" y="${pad.top-9}" text-anchor="end">ACTUAL</text>`:''}${actualLine}${expectedLine}${medianLine}${dots}</svg></div></div><small class="pi-plot-period">NFL season (year)</small>${inspect}<div class="pi-chart-key"><span><i class="actual-line"></i>Actual</span><span><i class="expected-line"></i>Expected</span><span><i class="median-line"></i>Median (P50)</span>${(!window.fsfflStudioEnabled||forecast.some(({row})=>finite(row.p25)&&finite(row.p75)))?'<span><i class="iqr"></i>IQR (P25–P75)</span>':''}${(!window.fsfflStudioEnabled||forecast.some(({row})=>finite(row.p10)&&finite(row.p90)))?'<span><i class="outer"></i>P10–P90</span>':''}</div></div>`;
  }
  const statLabels={pass_att:'Pass att',pass_cmp:'Completions',pass_yd:'Pass yds',pass_td:'Pass TD',pass_int:'INT',rush_att:'Rush att',rush_yd:'Rush yds',rush_td:'Rush TD',rec_tgt:'Targets',rec:'Receptions',rec_yd:'Rec yds',rec_td:'Rec TD',fum:'Fumbles',fum_lost:'Fumbles lost'};
  function statGrid(stats){return Object.entries(stats||{}).filter(([,value])=>finite(value)).map(([key,value])=>`<span><small>${esc(statLabels[key]||key)}</small><b>${num(value,key.includes('yd')||key.includes('att')||key==='pass_cmp'||key==='rec_tgt'||key==='rec'?0:1)}</b></span>`).join('')}
  function positionStats(row){
    const primary=statGrid(row?.stats||{}),more=statGrid(row?.more_stats||{});
    return `${primary}${more?`<details class="pi-more-stats"><summary>More stats</summary><div class="pi-stat-grid pi-stat-grid-more">${more}</div></details>`:''}`;
  }
  const historyDefinitions={
    passing:{label:'Passing',columns:[['pass_att','Pass att'],['pass_cmp','Comp'],['pass_yd','Pass yds'],['pass_td','Pass TD'],['pass_int','INT']]},
    rushing:{label:'Rushing',columns:[['rush_att','Rush att'],['rush_yd','Rush yds'],['rush_td','Rush TD']]},
    receiving:{label:'Receiving',columns:[['rec_tgt','Targets'],['rec','Rec'],['rec_yd','Rec yds'],['rec_td','Rec TD']]},
    fantasy:{label:'Fantasy',columns:[['fantasy_points','FPTS'],['fantasy_ppg','PPG']]},
  };
  function historicalRows(){return history?.status==='ready'?[...(history.seasons||[])].sort((a,b)=>b.season-a.season):[]}
  function projectedRow(){const row=overview?.forecast?.current_projected_stats;if(!row)return null;return{kind:'projected',...row}}
  function statValue(row,key){
    if(key==='fantasy_points'||key==='fantasy_ppg')return row?.[key];
    return row?.stats?.[key];
  }
  function positionViews(){
    const pos=overview?.player?.position;
    if(pos==='QB')return['passing','rushing','fantasy'];
    if(pos==='RB')return['rushing','receiving','fantasy'];
    if(pos==='WR'||pos==='TE')return['receiving','rushing','fantasy'];
    return['fantasy'];
  }
  function availableStatViews(rows){
    const projected=projectedRow(),candidateRows=projected?[projected,...rows]:rows,views=[];
    for(const key of positionViews()){
      if(key==='fantasy'){views.push(key);continue}
      const def=historyDefinitions[key];
      if(candidateRows.some(row=>def.columns.some(([field])=>finite(statValue(row,field)))))views.push(key);
    }
    return views.length?views:['fantasy'];
  }
  function historyBoard(actual, views, projected) {
    const def=historyDefinitions[historyView];
    const category=historyView==='fantasy'?'fantasy_points':{passing:'pass_yd',rushing:'rush_yd',receiving:'rec_yd'}[historyView];
    const unit=historyView==='fantasy'?'fantasy pts':historyView+' yards';
    const labels={pass_att:'Att',pass_cmp:'Cmp',pass_yd:'Yds',pass_td:'TD',rush_att:'Att',rush_yd:'Yds',rush_td:'TD',rec_tgt:'Tgt',rec_yd:'Yds',rec_td:'TD'};
    const format=(key,value)=>num(value,key==='fantasy_points'||key==='fantasy_ppg'?1:0);
    const options=views.map(view=>`<button type="button" data-pi-history-view="${view}" aria-pressed="${view===historyView}" class="${view===historyView?'active':''}">${historyDefinitions[view].label}</button>`).join('');
    const years=actual.filter(row=>finite(statValue(row,category)));
    const peak=Math.max(...years.map(row=>statValue(row,category)));
    const best=years.filter(row=>statValue(row,category)===peak);
    const high=best.length?`<p class="pi-stat-high">Season high <strong>${best.map(r=>esc(r.season)).join(', ')} · ${format(category,peak)} ${unit}</strong></p>`:'';
    const columns=def.columns.map(([key,label])=>`<th scope="col" title="${esc(label)}">${esc(labels[key]||label)}</th>`).join('');
    const body=actual.map(row=>{
      const cells=def.columns.map(([key])=>{
        const n=statValue(row,key);
        const meter=key===category&&finite(n)&&n>=0&&peak>0?
          `<i aria-hidden="true" class="pi-stat-meter"><i style="width:${100*n/peak}%"></i></i>`:'';
        return `<td>${meter}${format(key,n)}</td>`;
      }).join('');
      return `<tr class="${best.includes(row)?'pi-highlight':''}"><th scope="row">${esc(row.season)}</th><td>${num(row.games_played,0)}</td>${cells}</tr>`;
    }).join('');
    const table=body?`<div class="pi-history-table-wrap"><table class="pi-history-table"><thead><tr><th>Season</th><th>GP</th>${columns}</tr></thead><tbody>${body}</tbody></table></div>
      <p class="pi-foot">Completed seasons in your league’s scoring. A dash means no published value.</p>`:
      `<p class="pi-foot">${!history||history.status==='loading'?'Loading season history…':esc(history.message||'No completed seasons available.')}</p>`;
    const projection=projected?def.columns.filter(([k])=>finite(statValue(projected,k))).map(([k,l])=>esc(l)+' '+format(k,statValue(projected,k))).join(' · '):'';
    const note=projection?`<details><summary>${esc(projected.season)} · ${esc(projected.label||'Season outlook')}</summary><p>${projection}</p>
      ${historyView==='fantasy'&&finite(projected.fantasy_ppg)?'<p>Current rate per 17 scheduled games.</p>':''}</details>`:'';
    return `<div class="pi-history-segments" role="group" aria-label="Stat category">${options}</div>${high}${table}${note}`;
  }

  function statsTable(){
    const actual=historicalRows(),projected=projectedRow(),views=availableStatViews(actual);
    if(window.fsfflStudioEnabled){
      if(!historyView||!views.includes(historyView))historyView='fantasy';
      return historyBoard(actual,['fantasy',...views.filter(v=>v!=='fantasy')],projected);
    }
    if(!historyView||!views.includes(historyView))historyView=views[0];
    const def=historyDefinitions[historyView];
    const rows=[...(projected?[projected]:[]),...actual];
    const segments=`<div class="pi-history-segments" role="tablist" aria-label="Player stat category">${views.map(view=>`<button type="button" data-pi-history-view="${view}" class="${view===historyView?'active':''}">${historyDefinitions[view].label}</button>`).join('')}</div>`;
    const head=`<tr><th>Season</th><th>GP</th>${def.columns.map(([key,label])=>`<th title="${esc(label)}">${esc(label)}</th>`).join('')}</tr>`;
    const body=rows.map(row=>{const isProjected=row.kind==='projected',gp=row.games_played;return `<tr class="${isProjected?'projected':''}"><td><strong>${row.season}</strong>${isProjected?'<span class="pi-projected-badge">'+(esc(row.label||'Season outlook'))+'</span>':''}</td><td>${num(gp,0)}</td>${def.columns.map(([key])=>`<td>${num(statValue(row,key),key==='fantasy_ppg'?1:0)}</td>`).join('')}</tr>`}).join('');
    const projectedNote=projected?`<p class="pi-projected-note"><strong>${esc(projected.season)} season points</strong> · ${esc(projected.evidence_basis||'basis unavailable')}. Unsupported projected fields remain unavailable; no football stats are inferred from fantasy points.</p>`:'<p class="pi-projected-note unavailable">Current-season governed projected football stats are unavailable.</p>';
    const loading=!history||history.status==='loading'?'<div class="pi-loading-inline"><i></i>Loading historical actuals…</div>':history.status!=='ready'?`<div class="pi-empty pi-empty-compact"><strong>Historical actuals unavailable.</strong><p>${esc(history.message||'No canonical history is available.')}</p></div>`:'';
    const table=`<div class="pi-history-table-wrap"><table class="pi-history-table"><thead>${head}</thead><tbody>${body}</tbody></table></div>`;
    return `${projectedNote}${segments}${table}${loading}<p class="pi-foot">Historical fantasy scoring uses current league rules. Historical rows are actuals; the cyan current-season row is Forecast authority only.</p>`;
  }
  function forecastRead(row, rows) {
    const upcoming = rows.filter(r => r.kind === 'forecast' && r.season !== y1()?.target_season && finite(r.expected));
    const choices = upcoming.map(r => `<button type="button" data-pi-year="${rows.indexOf(r)}" aria-pressed="${r===row}">${esc(r.season)}</button>`).join('');
    const current = rows.find(r => r.season === y1()?.target_season);
    const actual = row.kind === 'actual';
    const label = upcoming.includes(row) ? 'Season forecast' : `${row.season} · ${seasonKind(row)}`;
    const change = upcoming.includes(row) && current?.expected > 0 ? (row.expected/current.expected-1)*100 : null;
    const comparison = finite(change) && Math.abs(change)>=.05 ?
      `<p>${change>0?'Up':'Down'} <strong>${num(Math.abs(change))}%</strong> from the ${esc(current.season)} ${seasonKind(current).toLowerCase()} of ${num(current.expected)} pts.</p>` : '';
    const median = !actual && finite(row.median) ? `<span><b>${num(row.median)}</b>Median</span>` : '';
    return `<div class="pi-reader-line"><strong>${esc(label)}</strong>${choices?`<div class="pi-years">${choices}</div>`:''}</div>
      <div class="pi-reader-score"><div><strong>${num(row.expected)}</strong> ${actual?'pts scored':'expected pts'}</div>${median}</div>${comparison}`;
  }

  function outcomeRange(row) {
    if(row.kind!=='forecast')return '';
    const values=[row.p10,row.p25,row.median,row.p75,row.p90];
    const known=values.filter(finite);
    // Do not extrapolate beyond the published quantiles, even for a one-sided range.
    const middle=finite(row.p25)&&finite(row.p75),outer=finite(row.p10)&&finite(row.p90);
    if(!middle&&!outer)return '';
    const x=n=>known.at(-1)===known[0]?175:12+326*(n-known[0])/(known.at(-1)-known[0]);
    const bar=(lo,hi,color,width)=>`<line x1="${x(lo)}" x2="${x(hi)}" y1="20" y2="20" stroke="${color}" stroke-width="${width}"/>`;
    const point=(n,color)=>`<circle cx="${x(n)}" cy="20" r="4.5" fill="${color}" stroke="white" stroke-width="1.5"/>`;
    const labels=['10th pct.','25th','Median','75th','90th pct.'];
    const details=values.map((n,i)=>finite(n)?`<span><b>${num(n)}</b>${labels[i]}</span>`:'').join('');
    const note=middle?`The middle 50% of outcomes span <b>${num(row.p25)}–${num(row.p75)} points</b>.`:
      `The middle 80% of outcomes span <b>${num(row.p10)}–${num(row.p90)} points</b>.`;
    return `<h3>${esc(row.season)} range of outcomes</h3>
      <svg viewBox="0 0 350 40" aria-hidden="true">
        ${outer?bar(row.p10,row.p90,'#d8d3f5',10):''}${middle?bar(row.p25,row.p75,'#796cca',17):''}
        ${outer?point(row.p10,'#796cca')+point(row.p90,'#796cca'):''}
        ${finite(row.median)?`<path d="M${x(row.median)} 5v30" stroke="#162e53" stroke-width="2"/>${point(row.median,'#162e53')}`:''}
      </svg><div class="pi-quantiles">${details}</div><p>${note}</p>`;
  }

  function weeklyScoring() {
    const c=overview.season_comparison, through=c?.completed_through_week;
    if(!Number.isInteger(through)||through<1||through>18)return '';
    // Season Comparison stores cumulative points. Never allocate a multi-week gap to one week.
    const totals=new Map([[0,0]]);
    for(const row of seasonObservations(c))totals.set(row.week,row.points);
    const weeks=Array.from({length:through},(_,i)=>{
      const total=totals.get(i+1), previous=totals.get(i);
      return {week:i+1,total,points:finite(total)&&finite(previous)?total-previous:null};
    });
    const available=weeks.filter(w=>finite(w.points));
    if(!available.length)return '';
    const high=available.reduce((a,b)=>b.points>a.points?b:a);
    const selected=available.find(w=>w.week===selectedWeek)||high;
    const upper=Math.max(1,high.points),lower=Math.min(0,...available.map(w=>w.points));
    const y=n=>130-104*(n-lower)/(upper-lower), step=326/through;
    const ticks=[lower,(upper+lower)/2,upper].map(n=>
      `<line x1="30" x2="356" y1="${y(n)}" y2="${y(n)}" class="pi-grid-line"/>
       <text x="26" y="${y(n)+4}" text-anchor="end">${num(n,upper-lower<2?1:0)}</text>`).join('');
    const bars=weeks.map(({week,points,total},i)=>{
      const x=30+(i+.5)*step, width=Math.min(36,step*.68), chosen=selected.week===week;
      const label=`<text x="${x}" y="151" text-anchor="middle">${week}</text>`;
      if(!finite(points))return `${label}<text x="${x}" y="${y(0)-8}" text-anchor="middle">—</text>`;
      return `<g data-pi-week="${week}" class="${chosen?'chosen':''}"><title>Week ${week} · ${num(points)} pts · ${num(total)} total</title>
        <rect x="${x-width/2}" width="${width}" y="${Math.min(y(0),y(points))}" height="${Math.max(2,Math.abs(y(points)-y(0)))}" rx="2.5"/>
        ${label}${chosen?`<text x="${Math.min(x,340)}" y="${Math.min(y(0),y(points))-7}" text-anchor="middle">${num(points)}</text>`:''}
        <rect x="${x-step/2}" width="${step}" height="156" fill-opacity="0"/></g>`;
    }).join('');
    const stepper=(dir,title,symbol)=>{
      const target=available[available.indexOf(selected)+dir];
      return `<button type="button" aria-label="${title} week" data-pi-step="${dir}" ${target?`data-pi-week="${target.week}"`:'disabled'}>${symbol}</button>`;
    };
    const complete=available.length===through;
    return `<div class="pi-reader-line"><strong>${esc(c.season)} scoring · Through Week ${through}</strong></div>
      <div class="pi-reader-score"><div><strong>${num(c.actual_points)}</strong> pts scored</div>
      <span><b>${num(high.points)} pts</b>${complete?'High':'Known high'} · Week ${high.week}</span></div>
      <div class="pi-section-head"><h3>Week by week</h3><small>Fantasy pts</small></div>
      <svg viewBox="0 0 360 157" role="img" aria-label="Fantasy points added by NFL week">${ticks}${bars}</svg>
      <div class="pi-week-control">${stepper(-1,'Previous','‹')}<output aria-live="polite">W${selected.week} · ${num(selected.points)} pts · ${num(selected.total)} total</output>${stepper(1,'Next','›')}</div>
      <details><summary>How is weekly scoring calculated?</summary><p>Each bar shows the change in cumulative league points. A flat week doesn’t tell us whether the player appeared.${complete?'':' A dash means weekly scoring is unavailable.'}</p></details>`;
  }

  function seasonObservations(c) {
    return (c.weekly_actuals||[]).filter(r=>Number.isInteger(r.week)&&r.week>0&&r.week<=c.completed_through_week&&finite(r.points));
  }

  function annualCoverage(valuePanel=false){
    const f=overview?.forecast, source=f?.future_source, v=overview?.value||{};
    if(!window.fsfflStudioEnabled || f?.future_freshness?.status!=='current')return '';
    const missing=source?.missing_seasons;
    if(source?.status==='unavailable' && Array.isArray(missing) && missing.length && missing.every(Number.isInteger)){
      const week=Number.isInteger(source.completed_week)?' through NFL Week '+source.completed_week:'';
      return '<p class="ed-source"><b>No projection for '+missing.join(' or ')+'.</b> The annual forecast'+week+
        ' has no matching entry. Dynasty lineups leave this player out for '+(missing.length===1?'that season.':'those seasons.')+'</p>';
    }
    if(valuePanel && source?.status==='qualified' && !finite(v.intrinsic_value_index) && !finite(v.career_intrinsic_index)
        && !['queued','running'].includes(v.intrinsic_status) && [2,3].every(i=>forecastRows().some(r=>r.year_index===i && finite(r.fantasy_points)))){
      return '<p class="ed-source">Both future seasons have projections. Intrinsic values are separately calculated and unavailable here.</p>';
    }
    return '';
  }
  function forecastTable(){
    const rows=forecastRows(), coverage=annualCoverage();
    if(!rows.length)return coverage||'<div class="pi-empty">No published projections available.</div>';
    if(window.fsfflStudioEnabled){
      const cells=rows.map(row=>{
        const u=forecastBands(row),final=row.year_index===1&&overview.season_comparison?.completed_through_week===18;
        const range=(a,b)=>finite(a)&&finite(b)?num(a)+'–'+num(b):'—';
        return '<tr data-pi-forecast-row="'+esc(row.target_season)+'"><th scope="row">'+esc(row.target_season)+'</th><td>'+num(row.fantasy_points)+(final?' final':'')+
          '</td><td>'+num(u.p50)+'</td><td>'+range(u.p25,u.p75)+'</td></tr>';
      });
      const detail=rows.map(row=>{
        const u=forecastBands(row), rate=finite(row.fantasy_ppg)?num(row.fantasy_ppg)+' per game · '+esc(row.ppg_basis):'No game rate available';
        return '<p><b>'+esc(row.target_season)+'</b> · '+rate+
          (finite(u.p10)&&finite(u.p90)?' · P10–P90: '+num(u.p10)+'–'+num(u.p90)+' pts':'')+'</p>';
      }).join('');
      const dated=rows.some(r=>r.year_index>1)&&overview.forecast?.future_freshness?.status!=='current'?
        '<p>Future rows below are unconfirmed or from an earlier forecast. Only current projections appear in the chart.</p>':'';
      return coverage+dated+'<table class="pi-history-table pi-bands"><thead><tr><th>Year</th><th>Points</th><th>Median</th><th>Middle 50%</th></tr></thead><tbody>'+
        cells.join('')+'</tbody></table><p>Points show the expected total until the season ends. A dash means no published estimate.</p>'+
        '<details><summary>Scoring rates and wider ranges</summary>'+detail+'</details>';
    }
    return `<div class="pi-forecast-list">${rows.map(row=>{const u=row.uncertainty||{},ppgAvailable=finite(row.fantasy_ppg),ppg=ppgAvailable?`${num(row.fantasy_ppg,1)} PPG`:'PPG unavailable',basis=String(row.ppg_basis||'').replace(/^unavailable:\s*/i,''),iqr=finite(u.p25)&&finite(u.p75)?`${num(u.p25,0)}–${num(u.p75,0)}`:'Unavailable',outer=finite(u.p10)&&finite(u.p90)?`${num(u.p10,0)}–${num(u.p90,0)}`:'Unavailable';return `<article><div class="pi-forecast-card-head"><small>${row.year_index===1?'Current season':`Year ${row.year_index}`} · ${row.target_season}</small><strong>${num(row.fantasy_points,1)} pts</strong><span>Expected · governed economic centerline</span><em>${ppg}${basis?` · ${esc(basis)}`:''}</em></div><div class="pi-forecast-metrics"><span><small>Median (P50)</small><b>${num(u.p50,0)}</b></span><span><small>IQR (P25–P75)</small><b>${iqr}</b></span><span><small>P10–P90</small><b>${outer}</b></span></div></article>`}).join('')}</div>`;
  }
  function intrinsicReason(v){
    if(finite(v?.intrinsic_value_index))return null;
    if(['queued','running'].includes(v?.intrinsic_status))return'Canonical Shapley Intrinsic is still preparing server-side.';
    return v?.intrinsic_error||v?.intrinsic_status_reason||'Governed 3-Year Intrinsic is unavailable for the current league state.';
  }
  function valueRead(){
    const v=overview?.value||{},gap=finite(v.intrinsic_percentile)&&finite(v.broad_market_percentile)?v.intrinsic_percentile-v.broad_market_percentile:null;
    if(!finite(gap)){const reason=intrinsicReason(v);return reason?`3-Year Intrinsic unavailable: ${reason}`:'Comparison is unavailable until both governed lenses are ready.'}
    if(Math.abs(gap)<.025)return'Broad Market and 3-Year Intrinsic are closely ranked within their separate lenses.';
    return gap>0?'3-Year Intrinsic above Broad Market.':'3-Year Intrinsic below Broad Market.';
  }
  function intrinsicDisplay(v){if(finite(v?.intrinsic_value_index))return idx(v.intrinsic_value_index);if(['queued','running'].includes(v?.intrinsic_status))return'Preparing…';return'Unavailable'}
  function valueGauge(value){const ratio=finite(value)?Math.max(0,Math.min(1,value/10000)):0;return `<span class="pi-value-gauge" aria-hidden="true">${[.2,.4,.6,.8,1].map((threshold,index)=>`<i class="${ratio>=threshold-.12?'on':''}" style="height:${8+index*4}px"></i>`).join('')}</span>`}
  function valueCard(label,value,percentile){
    const overflow=label==='Career Intrinsic'?overview?.value?.career_index_overflow:label==='3-Year Intrinsic'?overview?.value?.intrinsic_index_overflow:false;
    const shown=finite(value)?idx(value)+(overflow?'+':''):label==='3-Year Intrinsic'?intrinsicDisplay(overview?.value||{}):'Unavailable';
    const support=label==='Career Intrinsic'?(finite(overview?.value?.raw_career_forward_reference)?'raw Career '+num(overview.value.raw_career_forward_reference,1):esc(overview?.value?.career_presentation?.reason||'Career evidence unavailable')):finite(percentile)?pct(percentile):label==='3-Year Intrinsic'?esc(intrinsicReason(overview?.value||{})||'Governed value ready'):'—';
    return `<article class="pi-value-card"><div class="pi-value-card-copy"><small>${esc(label)}</small><strong>${shown}</strong><span>0–10,000 Value Index</span><em>${support}${overflow?' · above display reference':''}</em></div>${valueGauge(value)}</article>`;
  }
  function seasonLead(){
    const c=overview.season_comparison||{}, week=c.completed_through_week, final=week===18;
    const ready=c.status==='ready'&&finite(c.outlook_points);
    const prior=finite(c.preseason_points), change=c.change_from_preseason;
    const comparison=prior?'<div class="pi-prior"><span>'+(ready&&finite(change)&&!final&&(finite(c.actual_points)||finite(c.ros_points))?'vs. preseason':'Preseason '+num(c.preseason_points))+'</span>'+
      (ready&&finite(change)?'<strong class="'+(change<0?'down':'')+'">'+(change>0?'+':'')+num(change)+' pts</strong>':'')+'</div>':'';
    const label=[c.season,final?'Final points':'Outlook',week&&!final?'Through W'+week:''].filter(Boolean).join(' · ');
    const heading='<div class="pi-lead-top"><h3>'+esc(label)+'</h3></div>';
    const details='<details><summary>How is this calculated?</summary>'+seasonOutlook()+
      '<p>The preseason line shows an even scoring pace. The dashed blue line, when available, connects the latest total to the published outlook. Shading shows the remaining forecast range when supplied.</p></details>';
    const progress=seasonProgressChart(c,true);
    if(!ready)return '<section class="pi-lead">'+heading+'<div class="pi-lead-score"><b>'+
      (c.status==='preparing'?'Preparing…':'Outlook unavailable')+'</b>'+comparison+'</div>'+progress+details+'</section>';
    const earned=c.actual_points, remaining=c.ros_points, basis=String(c.ros_basis||'').toLowerCase();
    const priorBased=basis.includes('prior');
    const note=final?'':c.participation_reason||(c.participation_assumption||basis.includes('no-nfl-team')?
      'No additional production is assumed.':priorBased?'Remaining points use a preseason estimate.':
      remaining===0?'The published forecast adds no further points.':
      basis.includes('single-source')?'The remaining forecast uses one source.':c.low_confidence?'Low confidence in the remaining forecast.':'');
    const bar=!final&&finite(earned)&&finite(remaining)&&earned>=0&&remaining>=0&&earned+remaining>0?
      '<div class="pi-progress" aria-hidden="true"><i style="flex:'+earned+'"></i><i style="flex:'+remaining+'"></i></div>':'';
    const parts=!final&&(finite(earned)||finite(remaining))?
      '<div class="pi-split"><span>Scored <b>'+num(earned)+'</b></span><span>'+(priorBased?'Prior estimate':'Remaining')+' <b>'+num(remaining)+'</b></span>'+(prior?'<span>Preseason <b>'+num(c.preseason_points)+'</b></span>':'')+'</div>':'';
    return '<section class="pi-lead">'+heading+'<div class="pi-lead-score"><div><strong>'+num(c.outlook_points)+
      '</strong> fantasy pts</div>'+comparison+'</div>'+(progress?'':bar)+parts+(note?'<p>'+esc(note)+'</p>':'')+progress+details+'</section>';
  }

  function valuationBoard(v) {
    const lenses = [
      ['Broad Market',v.broad_market_value_index,false,v.broad_market_percentile],
      ['3-Year Intrinsic',v.intrinsic_value_index,v.intrinsic_index_overflow,v.intrinsic_percentile],
      ['Career Intrinsic',v.career_intrinsic_index,v.career_index_overflow,null]
    ];
    const current=v.intrinsic_percentile,market=v.broad_market_percentile;
    const validRank=n=>finite(n)&&n>=0&&n<=1;
    const comparable=validRank(current)&&validRank(market)&&finite(v.intrinsic_value_index)&&finite(v.broad_market_value_index);
    const finding=comparable&&window.fsfflStudioLibrary.valuationDivergence(market,current);
    const statement=p=>p>=.999?'the top 0.1%':'the top '+num(100*(1-p))+'%';
    const insight=comparable?`<p>${finding?esc(finding.text):`Broad Market puts this player in <b>${statement(market)}</b>. 3-Year Intrinsic places him in <b>${statement(current)}</b>.`}</p>`:'';
    const rows=lenses.map(([label,value,overflow,p])=>{
      const index=finite(value)?idx(value)+(overflow?'+':''):`<small>${label==='3-Year Intrinsic'?intrinsicDisplay(v):'Unavailable'}</small>`;
      const percentile=finite(value)&&validRank(p)?`${num(100*p)}<i><i style="width:${100*p}%"></i></i>`:'<small>Unavailable</small>';
      return `<tr><th scope="row">${label}</th><td>${index}</td><td>${percentile}</td></tr>`;
    }).join('');
    return `<section class="ed-dossier-values"><h3>Market vs. Intrinsic</h3>${insight}
      <table><thead><tr><th>Value</th><th>Index</th><th>Percentile</th></tr></thead><tbody>${rows}</tbody></table>
      ${annualCoverage(true)}
      <details><summary>How do these values compare?</summary>
        <p>Broad Market reflects market pricing. Intrinsic weighs contributions over three years or the rest of a career. Each index uses its own 0–10,000 scale. A + marks a value above scale. Compare percentile ranks in each player pool.</p>
        ${!finite(v.intrinsic_value_index)?`<p>${esc(intrinsicReason(v))}</p>`:''}
        ${v.career_input_assumption?`<p>${esc(v.career_input_assumption)}</p>`:''}
        ${window.fsfflEdition.careerHorizon(v)}
      </details></section>`;
  }
  function valueComparison(){
    const v=overview?.value||{},market=v.broad_market_percentile,intrinsic=v.intrinsic_percentile;
    if(!finite(market)||!finite(intrinsic))return `<div class="pi-compare-card unavailable"><span class="pi-compare-icon">!</span><div><strong>Value comparison unavailable</strong><p>${esc(intrinsicReason(v)||'Both governed lenses must be ready before comparison.')}</p></div></div>`;
    const gap=intrinsic-market,relative=Math.abs(gap),aligned=relative<.025,up=gap>0;
    const headline=aligned?'Broad Market and 3-Year Intrinsic are closely aligned.':`3-Year Intrinsic ${up?'above':'below'} Broad Market.`;
    return `<div class="pi-compare-card"><span class="pi-compare-icon">${aligned?'↔':up?'↑':'↓'}</span><div><strong>${esc(headline)}</strong><p>Comparison uses percentile ranks. Broad Market ${num(100*market,1)} · 3-Year Intrinsic ${num(100*intrinsic,1)}. The indexes have separate references; their difference is not trade value.</p></div></div>`;
  }
  function projectionCard(){
    const row=y1();
    const comparison=overview?.season_comparison||{},ready=finite(comparison.outlook_points),points=ready?comparison.outlook_points:row?.fantasy_points;
    return `<article class="pi-summary-card"><div><small>${ready?'Updated season outlook':'Season Projection'}</small><strong>${num(points,1)}</strong><span>fantasy points</span><em>${ready?'Actuals + remaining forecast':finite(row?.fantasy_ppg)?`${num(row.fantasy_ppg,1)} PPG`:'PPG unavailable'}</em></div></article>`;
  }

  function seasonOutlook(){
    const c=overview?.season_comparison||{},week=c.completed_through_week;
    if(c.status==='preparing')return '<section class="pi-season-panel pi-season-pending pi-season-outlook"><h3>Season outlook</h3><p>Preparing the published season comparison…</p></section>';
    if(c.status==='needs_refresh')return '<section class="pi-season-panel pi-season-pending pi-season-outlook"><h3>Season outlook</h3><p>Refresh Intelligence to compare preseason, earned production, and the remaining forecast.</p></section>';
    if(!c.season)return '';
    const prior=c.preseason_points,earned=c.actual_points,ros=c.ros_points,total=c.outlook_points,delta=c.change_from_preseason;
    const basis=String(c.ros_basis||''),priorFallback=basis.includes('prior'),single=basis.includes('single-source'),unsigned=basis.includes('no-nfl-team');
    const qualification=c.participation_reason|| (unsigned?'No additional production assumed while off an NFL roster.':single?'Remaining forecast uses one source with first-party fumbles completion.':priorFallback?'Remaining forecast uses the preserved preseason prior.':'');
    const date=value=>{const d=new Date(value);return value&&!Number.isNaN(d.getTime())?d.toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'}):'Date unavailable'};
    const bar=finite(earned)&&finite(ros)&&earned>=0&&ros>=0&&earned+ros>0?`<div class="pi-season-stack" role="img" aria-label="${esc(num(earned))} earned points plus ${esc(num(ros))} projected points"><span style="flex:${earned}" class="earned"></span><span style="flex:${ros}" class="remaining"></span></div><div class="pi-season-stack-labels"><span>Earned ${num(earned)}</span><span>Projected ${num(ros)}</span></div>`:'';
    const rows=[['Preseason projection',prior,finite(prior)?`${c.preseason_basis==='captured_preseason_inputs_current_scoring'?'Captured inputs · current scoring':'Frozen snapshot'} · ${date(c.preseason_as_of)}`:'No complete captured projection','prior'],['Actuals to date',earned,`Completed games through Week ${week??'—'}`,'earned'],['Rest-of-season projection',ros,week===18?'Season complete':c.participation_assumption?'No additional production assumed':unsigned?'No remaining projection':priorFallback?'Prior-based estimate':ros===0?'No additional points projected':'Remaining games only','remaining'],['Updated season outlook',total,finite(earned)&&finite(ros)?`${num(earned)} earned + ${num(ros)} projected`:'Complete evidence unavailable','total']];
    if(window.fsfflStudioEnabled){
      const heading=week===18?'Final points':'Season outlook';
      const breakdown=rows.map(([label,value,note,kind])=>'<div class="'+kind+'"><dt><span><strong>'+
        (kind==='total'?heading:label)+'</strong><small>'+esc(note)+'</small></span></dt><dd>'+num(value)+'</dd></div>').join('');
      return '<section class="pi-season-outlook"><div class="pi-season-heading"><h3>'+esc(c.season)+' · '+heading+'</h3><small>'+
        esc(date(c.as_of))+' · Your league scoring</small></div>'+
        '<dl class="pi-season-breakdown">'+breakdown+'</dl>'+(qualification?'<p>'+esc(qualification)+'</p>':'')+'</section>';
    }
    return `<section class="pi-season-outlook"><div class="pi-season-heading"><div><h3>Season outlook</h3><p>${esc(c.season)} · Your league scoring</p></div><small>As of ${esc(date(c.as_of))}</small></div><article class="pi-season-panel pi-season-total"><small>UPDATED SEASON OUTLOOK</small><div class="pi-season-big"><strong>${num(total)}</strong><span>fantasy points${finite(delta)?`<em class="${delta<0?'down':'up'}">${delta>0?'+':''}${num(delta)} vs preseason</em>`:''}</span></div>${bar}<p>${week===18?'Final season actuals':priorFallback?'Actuals plus a prior-based remaining estimate':'Actuals through Week '+(week??'—')+' + projection for remaining games'}</p>${qualification?`<p class="pi-season-qualification">${esc(qualification)}</p>`:''}${!finite(total)?`<p>${esc(c.reason||'Complete season-outlook evidence is unavailable.')}</p>`:''}</article><article class="pi-season-panel"><h3>How the outlook adds up</h3><dl class="pi-season-breakdown">${rows.map(([label,value,note,kind])=>`<div class="${kind}"><dt><i></i><span><strong>${label}</strong><small>${esc(note)}</small></span></dt><dd>${num(value)}</dd></div>`).join('')}</dl></article>${seasonProgressChart(c)}<p class="pi-season-foot">Same scoring rules. Preseason snapshot remains unchanged.</p></section>`;
  }

  function seasonProgressChart(c,compact=false){
    const w=c.completed_through_week,prior=c.preseason_points,earned=c.actual_points;
    const total=c.status==='ready'?c.outlook_points:null,final=w===18;
    const actual=seasonObservations(c);
    // A frozen preseason total alone cannot describe a player's progress.
    if(!actual.length&&(compact||!finite(prior)))return '';
    const project=!final&&finite(w)&&finite(earned)&&finite(total)&&finite(c.ros_points);
    const hasRange=project&&finite(c.ros_p10)&&finite(c.ros_p90)&&c.ros_p10<=c.ros_p90;
    const values=[0,prior,total,earned,...actual.map(row=>row.points)].filter(finite);
    if(hasRange)values.push(earned+c.ros_p10,earned+c.ros_p90);
    const lower=Math.min(...values),upper=Math.max(1,...values),range=upper-lower;
    const width=600,height=compact?262:260,p={l:52,r:30,t:30,b:38};
    const x=week=>p.l+(week/18)*(width-p.l-p.r),y=points=>height-p.b-((points-lower)/range)*(height-p.t-p.b);
    const grid=[0,.5,1].map(f=>{
      const value=lower+f*range;
      return `<line x1="${p.l}" x2="${width-p.r}" y1="${y(value)}" y2="${y(value)}" class="pi-grid-line"/>
        <text x="${p.l-8}" y="${y(value)+5}" text-anchor="end" class="pi-axis-label">${num(value,0)}</text>`;
    }).join('');
    const baseline=finite(prior)?`<path class="pi-season-prior-line" d="M ${x(0)} ${y(0)} L ${x(18)} ${y(prior)}"/>`:'';
    const band=hasRange?`<polygon class="pi-outer-band" points="${x(w)},${y(earned)} ${x(18)},${y(earned+c.ros_p90)} ${x(18)},${y(earned+c.ros_p10)}"/>`:'';
    const future=project?`<path class="pi-season-ros-line" d="M ${x(w)} ${y(earned)} L ${x(18)} ${y(total)}"/>`:'';
    // Each observation is already cumulative. Leave gaps in incomplete weekly evidence.
    const lines=actual.map(({week,points},i)=>{
      const prev=actual[i-1];
      const start=week===1?'M '+x(0)+' '+y(0)+' L ':prev?.week===week-1?'L ':'M ';
      return start+x(week)+' '+y(points);
    }).join(' ');
    const marks=actual.map(({week,points})=>
      `<circle cx="${x(week)}" cy="${y(points)}" r="${week===w?6:3}" class="pi-earned-dot"><title>Week ${week} · ${num(points)} pts</title></circle>`
    ).join('');
    const cutoff=finite(w)&&w>0&&!final?`<line class="pi-boundary" x1="${x(w)}" x2="${x(w)}" y1="${p.t}" y2="${height-p.b}"/>
      <text x="${Math.max(115,Math.min(x(w),width-170))}" y="18" text-anchor="middle" class="pi-season-today">${compact?'W':'Through W'}${w}</text>`:'';
    const end=finite(total)?`<circle class="${final?'pi-earned-dot':'pi-season-end'}" cx="${x(18)}" cy="${y(total)}" r="5"/>
      <text x="${x(18)}" y="${y(total)-12}" text-anchor="end" class="pi-season-today">${num(total)}</text>`:'';
    const ticks=[0,5,9,13,18].map(week=>`<text class="pi-season-label" text-anchor="middle" x="${x(week)}" y="${height-9}">${compact?(week?'W'+week:'Start'):week}</text>`).join('');
    const remaining=String(c.ros_basis||'').includes('prior')?'Prior estimate':'Remaining';
    const legend=`<div class="pi-season-legend">${baseline?'<span class="prior">Preseason pace</span>':''}${lines?'<span class="earned">Scored</span>':''}${future?'<span class="remaining">'+remaining+'</span>':''}</div>`;
    const note=(baseline?'The preseason line shows an even scoring pace. ':'')+
      (band?'Shading marks the published range for remaining points.':future?'The dashed blue line connects the last score to the season outlook.':'');
    const chart=`<svg class="pi-season-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Season progress in cumulative fantasy points by NFL week">
      ${grid}${baseline}${band}${cutoff}<path class="pi-season-earned-line" d="${lines}"/>${marks}${future}${end}${ticks}</svg>`;
    if(compact)return `<div class="pi-season-preview"><h4>Season progress</h4><small>Cumulative points</small>${chart}${legend}</div>`;
    return `<article class="pi-season-panel"><h3>Season progress</h3><small class="pi-plot-unit">Cumulative fantasy points</small>
      ${chart}<small class="pi-plot-period">NFL week</small>${legend}${note?'<p class="pi-season-foot">'+note+'</p>':''}</article>`;
  }
  function overviewCards(){const v=overview?.value||{};return `<div class="pi-summary-grid">${projectionCard()}${valueCard('Broad Market',v.broad_market_value_index,v.broad_market_percentile)}${valueCard('3-Year Intrinsic',v.intrinsic_value_index,v.intrinsic_percentile)}${valueCard('Career Intrinsic',v.career_intrinsic_index,null)}${v.career_input_assumption?`<p class="pi-muted">${esc(v.career_input_assumption)}</p>`:''}</div>`}
  function forecastProvenance(){
    const f=overview?.forecast||{};
    if(window.fsfflStudioEnabled){
      const date=String(f.current_as_of||'').slice(0,10);
      const status=f.future_freshness?.status;
      return '<div class="pi-provenance"><strong>'+esc(f.current_evidence_basis||'Season outlook unavailable')+
        '</strong><span>'+(date?'As of '+esc(date):'Date unavailable')+'</span>'+
        (status==='stale_last_good'?'<p>Future seasons come from an older forecast. They are excluded from the current chart.</p>':'')+'</div>';
    }
    return `<div class="pi-provenance"><strong>${esc(f.current_evidence_basis||'Season outlook unavailable')}</strong><span>As of ${esc(f.current_as_of||'—')}</span></div>`;
  }

  function captureViewState(){
    const host=sheet();sheetScrollTop=host.scrollTop;
    const trajectory=host.querySelector('[data-pi-trajectory="full"]');
    if(trajectory&&trajectory.scrollWidth>trajectory.clientWidth)careerScrollLeft=trajectory.scrollLeft;
  }
  function positionCareerTrajectory(forceDefault=false){
    const scroller=sheet().querySelector('[data-pi-trajectory="full"]');if(!scroller)return;
    requestAnimationFrame(()=>{const max=Math.max(0,scroller.scrollWidth-scroller.clientWidth);if(forceDefault||careerScrollLeft===null)scroller.scrollLeft=max;else scroller.scrollLeft=Math.min(max,careerScrollLeft);});
  }
  function restoreViewState(){
    const host=sheet();
    host.querySelectorAll('[data-pi-history-view]').forEach(button=>button.addEventListener('click',()=>{historyView=button.dataset.piHistoryView||historyView;render();
      host.querySelector('[data-pi-history-view="'+historyView+'"]')?.focus({preventScroll:true});}));
    const full=host.querySelector('[data-pi-trajectory="full"]');if(full)full.addEventListener('scroll',()=>{careerScrollLeft=full.scrollLeft},{passive:true});
    requestAnimationFrame(()=>{host.scrollTop=sheetScrollTop});
    positionCareerTrajectory(false);
  }
  function marketActions(){
    const ctx=marketContext||{},id=activeId;if(!id)return"";
    const actions=[];
    if(ctx.rosterStatus==="available")actions.push(["waiver","Evaluate add/drop"]);
    else if(ctx.managed===true)actions.push(["shop","Shop player"]);
    else if(ctx.ownerTeamId)actions.push(["target","Target player"],["owner","Open current owner"]);
    if(!actions.length)return"";
    return "<section class='pi-market-actions'><small>Market actions</small><div>"+actions.map(([key,label])=>"<button type='button' class='secondary-button' data-pi-market-action='"+key+"'>"+label+"</button>").join("")+"</div></section>";
  }
  function runMarketAction(action){
    const id=activeId,ctx=marketContext?{...marketContext}:{};if(!id)return;
    close();
    if(action==="waiver"){window.fsfflMarketNorthStar?.openFreeAgent?.(id);return}
    if(action==="shop"){window.fsfflMarketNorthStar?.openTradeFinder?.("shop","player:"+id);return}
    if(action==="target"){window.fsfflMarketNorthStar?.openTradeFinder?.("target","player:"+id);return}
    if(action==="owner"&&ctx.ownerTeamId){window.fsfflMarketNorthStar?.openOwner?.(ctx.ownerTeamId)}
  }

  function render(){
    if(!overview)return;
    const studio=window.fsfflStudioEnabled;
    captureViewState();
    const p=overview.player,v=overview.value||{},projected=overview.forecast?.current_projected_stats||{};
    const preview=studio?'<button class="pi-drill-button" type="button" data-pi-jump="career">Explore the career forecast →</button>':
      `<section class="pi-section pi-trajectory-section"><div class="pi-section-head"><div><small>Season fantasy points</small><h3>Recent actuals → Forecast</h3></div><button type="button" class="pi-drill-button" data-pi-jump="career">Open detail</button></div>${chart(true)}</section>`;
    const expanded=new Set([...sheet().querySelectorAll('details[open] > summary')].map(d=>d.textContent));
    const evidence=`${forecastProvenance()}${studio?window.fsfflEdition.forecastVintages(overview)+'<details class="pi-value-details"><summary>Valuation evidence</summary>'+valueCard('Broad Market',v.broad_market_value_index,v.broad_market_percentile)+valueCard('3-Year Intrinsic',v.intrinsic_value_index,v.intrinsic_percentile)+valueCard('Career Intrinsic',v.career_intrinsic_index,null)+'</details>':''}${studio?'<details class="pi-evidence-technical"><summary>Sources and model details</summary>':''}
        <div class="pi-method-grid"><article><small>Current Forecast model</small><strong>${esc(overview.forecast?.current_model_version||'—')}</strong><span>This season uses the published outlook. The next two seasons use the annual forecasts.</span></article><article><small>Projected stat evidence</small><strong>${esc((projected.model_versions||[]).join(', ')||'Unavailable')}</strong><span>Sources: ${esc((projected.source_ids||[]).join(', ')||'none')} · basis: ${esc(projected.evidence_basis||'unavailable')}</span></article><article><small>Value presentation</small><strong>${esc(v.value_presentation?.contract_version||'Unavailable')}</strong><span>Market and Intrinsic each have their own reference scale.</span></article><article><small>History scoring</small><strong>${esc(history?.scoring_basis||'Scored under current league rules when loaded')}</strong><span>Historical points are scored with your league rules.</span></article><article><small>Intrinsic readiness</small><strong>${esc(v.intrinsic_status||'unavailable')}</strong><span>${esc(intrinsicReason(v)||v.intrinsic_status_reason||'Governed value available')}</span></article><article><small>Raw Shapley audit</small><strong>${num(v.raw_shapley_marginal_points,1)}</strong><span>Marginal points measure the player’s contribution to a roster.</span></article></div><p class="pi-foot">Raw Market and raw Shapley quantities are never subtracted. Future Y2/Y3 points come directly from Forecast authority; they are not inferred from Intrinsic. League Market Value remains unavailable by design.</p>${studio?'</details>':''}`;
    const closeControl='<button type="button" class="pi-close" data-pi-close aria-label="Close Player Intelligence">×</button>';
    sheet().innerHTML=`${studio?'':closeControl}
      <header class="pi-player-head"><div class="pi-avatar">${window.fsfflStudioEnabled?esc(p.position||'') : esc((p.full_name||'?').split(' ').map(x=>x[0]).slice(0,2).join(''))}</div><div class="pi-player-identity"><p class="eyebrow">Player Intelligence</p><h2>${esc(p.full_name)}</h2><span>${esc(p.position)} · ${esc(p.nfl_team||'NFL team unlisted')} · age ${esc(p.age_years??'—')}${studio&&marketContext?.ownerTeamName?' · '+esc(marketContext.ownerTeamName):''}</span></div></header>
      <nav class="pi-tabs" aria-label="Player sections"><button data-pi-tab="overview" class="${tabClass('overview')}">Overview</button><button data-pi-tab="career" class="${tabClass('career')}">${studio?'Forecast':'Career & Forecast'}</button><button data-pi-tab="stats" class="${tabClass('stats')}">Stats</button>${studio?closeControl:`<button data-pi-tab="methods" class="${tabClass('methods')}">Methods / Evidence</button>`}</nav>
      <div class="pi-tab ${tabClass('overview')}" data-pi-panel="overview">
        ${studio?seasonLead()+valuationBoard(v):overviewCards()}
        ${studio?preview:''}
        ${studio?'<div class="pi-plays"><button type="button" class="mf-action" data-pi-compare>Compare</button>'+marketActions()+'</div>':marketActions()}
        ${!studio&&finite(v.broad_market_value_index)&&finite(v.intrinsic_value_index)?valueComparison():''}
        ${studio?'':'<details class="pi-method pi-overview-why"><summary>Why this value?</summary><p>Broad Market and 3-Year Intrinsic use the same 0–10,000 presentation ruler but remain separate governed lenses. Percentiles are secondary context.</p></details>'+preview}
      </div>
      <div class="pi-tab ${tabClass('career')}" data-pi-panel="career">
        ${studio?'':seasonOutlook()}
        <div class="pi-career-continuation">
          <section class="pi-season-panel pi-career-hero">
            ${studio?'<div class="pi-forecast-read" aria-live="polite"></div>':''}
            <div class="pi-section-head"><h3>${studio?'Career trajectory':'Career trajectory: Actual → Forecast'}</h3>
              ${studio?`<button type="button" class="pi-drill-button" data-pi-zoom aria-pressed="${expandYears}">${expandYears?'Fit career':'Zoom in'}</button>`:''}
            </div>${chart(false)}
          </section>
          ${studio?'<section class="pi-outcomes" aria-live="polite" hidden></section>':''}
          <section class="pi-season-panel pi-career-details"><h3>${studio?'Year by year':'Forecast details'}</h3>
            ${studio?'':'<p class="pi-career-caption">Current season + Y2 / Y3</p>'}${forecastTable()}
          </section>
        </div>
        ${studio?`<details class="pi-forecast-sources"><summary>Forecast sources and scoring</summary>${evidence}</details>`:''}
      </div>
      <div class="pi-tab ${tabClass('stats')}" data-pi-panel="stats">
        ${studio?`<section class="pi-weekly">${weeklyScoring()}</section>`:''}
        <section class="pi-section pi-stats-hero"><div class="pi-section-head"><div>${studio?'<h3>Season history</h3>':'<small>Stats</small><h3>Projected current season + historical actuals</h3>'}</div></div>${statsTable()}</section>
      </div>
      ${studio?'':`<div class="pi-tab ${tabClass('methods')}" data-pi-panel="methods">${evidence}</div>`}`;
    sheet().querySelectorAll('details > summary').forEach(d=>{if(expanded.has(d.textContent))d.parentElement.open=true;});
    bindTabs();restoreViewState();
  }
  function bindTabs(){
    const host=sheet();
    const weekly=host.querySelector('.pi-weekly');
    if(weekly)weekly.onclick=event=>{
      const target=event.target.closest('[data-pi-week]');
      if(!target)return;
      selectedWeek=Number(target.dataset.piWeek);
      const open=weekly.querySelector('details')?.open;
      weekly.innerHTML=weeklyScoring();
      if(open)weekly.querySelector('details').open=true;
      if(target.dataset.piStep)weekly.querySelector('[data-pi-step="'+target.dataset.piStep+'"]')?.focus({preventScroll:true});
    };
    const rows=trajectoryRows();
    for(const control of host.querySelectorAll('[data-pi-season]')){
      const frame=control.closest('.pi-trajectory-frame');
      const read=host.querySelector('.pi-forecast-read'),outcomes=host.querySelector('.pi-outcomes');
      const update=reveal=>{
        const row=rows[Number(control.value)];
        if(!row)return;
        if(reveal)inspectedSeason=row.kind+row.season;
        read.innerHTML=forecastRead(row,rows);
        outcomes.innerHTML=outcomeRange(row);
        outcomes.hidden=!outcomes.innerHTML;
        for(const tr of host.querySelectorAll('[data-pi-forecast-row]')){
          tr.classList.toggle('pi-highlight',tr.dataset.piForecastRow===String(row.season));
        }
        for(const dot of frame.querySelectorAll('[data-pi-point]')){
          const selected=dot.dataset.piPoint===control.value;
          dot.classList.toggle('selected',selected);
          if(selected&&reveal&&expandYears)dot.scrollIntoView({block:'nearest',inline:'nearest'});
        }
      };
      read.onclick=event=>{
        const button=event.target.closest('[data-pi-year]');
        if(!button)return;
        control.value=button.dataset.piYear;
        update(true);
        read.querySelector('[aria-pressed=true]')?.focus({preventScroll:true});
      };
      const selected=rows.find(r=>r.kind+r.season===inspectedSeason)||
        rows.find(r=>r.kind==='forecast'&&r.season!==y1()?.target_season&&finite(r.expected))||
        rows.find(r=>r.kind==='forecast'&&r.season===y1()?.target_season)||rows.filter(r=>r.kind==='actual').at(-1)||rows[0];
      if(selected){control.value=String(rows.indexOf(selected));update(false);}
      control.onchange=()=>update(true);
      frame.querySelector('svg.pi-trajectory-svg').onclick=event=>{
        const point=event.target.closest('[data-pi-point]');
        if(point){control.value=point.dataset.piPoint;control.onchange();}
      };
    }
    const zoom=host.querySelector('[data-pi-zoom]');
    if(zoom)zoom.onclick=()=>{expandYears=!expandYears;careerScrollLeft=null;render();host.querySelector('[data-pi-zoom]')?.focus({preventScroll:true});};
    const compare=host.querySelector('[data-pi-compare]');
    if(compare)compare.onclick=()=>{const playerId=activeId;close();window.fsfflNavigateTo({route:'opportunities',marketTab:'player_board',scoutingPage:'compare',playerId,stateId:state.context.state_id,leagueId:state.context.league_id});};
    const tabs=host.querySelectorAll('[data-pi-tab]');
    for(const button of tabs){
      button.setAttribute('aria-pressed',String(button.dataset.piTab===activeTab));
      button.onclick=()=>{
        captureViewState();
        activeTab=button.dataset.piTab||'overview';
        for(const option of tabs){
          option.classList.toggle('active',option===button);
          option.setAttribute('aria-pressed',String(option===button));
        }
        for(const panel of host.querySelectorAll('[data-pi-panel]')){
          panel.classList.toggle('active',panel.dataset.piPanel===activeTab);
        }
        host.scrollTop=0;
        if(activeTab==='career')positionCareerTrajectory(careerScrollLeft===null);
      };
    }
    host.querySelectorAll('[data-pi-jump="career"]').forEach(drill=>drill.onclick=()=>{
      const tab=host.querySelector('[data-pi-tab="career"]');
      tab.click();
      tab.focus({preventScroll:true});
      if(!window.fsfflStudioEnabled)host.querySelector('.pi-career-hero')?.scrollIntoView({block:'start'});
    });
    host.querySelectorAll('[data-pi-market-action]').forEach(button=>button.addEventListener('click',()=>runMarketAction(button.dataset.piMarketAction)));
  }
  document.addEventListener('click',event=>{const trigger=event.target.closest('[data-player-intelligence-id]');if(!trigger)return;const id=normalizedPlayerId(trigger.dataset.playerIntelligenceId);if(!id)return;const ctx={ownerTeamId:trigger.dataset.piOwnerTeamId||null,ownerTeamName:trigger.dataset.piOwnerTeamName||null,rosterStatus:trigger.dataset.piRosterStatus||null,managed:trigger.dataset.piManaged==='true'||(trigger.dataset.piManaged===undefined&&state?.route==='my_team')};event.preventDefault();event.stopPropagation();open(id,ctx,trigger)},true);
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&activeId!==null)close()});
  window.addEventListener('fsffl:product-context-updated',()=>{if(activeId&&openedScope!==scope())close();});
  window.fsfflPlayerIntelligence={open,close,version:VERSION};
})();
