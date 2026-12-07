// Presentation readers for Franchise and Players. All measures arrive from the active publication.
window.fsfflEdition = (() => {
  const {esc, fmt} = window.fsfflMobile;
  const odds=value=>window.fsfflMobile.formatOdds?.(value)??(Number.isFinite(value)?fmt(100*value,1)+'%':'—');
  const oddsDelta=(value,digits)=>window.fsfflMobile.formatProbabilityDelta?.(value,digits)??(Number.isFinite(value)?(value>0?'+':'')+fmt(100*value,digits)+' pp':'—');
  const supportedPositions = new Set(['QB', 'RB', 'WR', 'TE']);

  function positionTile(position) {
    const color = supportedPositions.has(position) ? position : 'other';
    return '<i class="ed-tile" data-position="' + color + '">' + esc(position || '—') + '</i>';
  }

  function masthead({section, title, context, metrics = '', team = false}) {
    const initials = (title || '').trim().split(/\s+/).slice(0, 3).map(word => word[0]).join('');
    const mark = team ? '<span class="ed-crest" aria-hidden="true">' + esc(initials) + '</span>' :
      '<span class="ed-scout-mark" aria-hidden="true"></span>';
    return '<header class="ed-mast ' + (team ? 'ed-team' : 'ed-players') + '">' +
      '<div class="ed-mast-copy"><small>' + esc(section) + '</small><h1>' + esc(title) +
      '</h1><p>' + esc(context) + '</p></div>' + mark + metrics + '</header>';
  }

  function tradeNavigation(active, {evaluate = false, negotiate = false} = {}) {
    const steps = [['discover','Discover'],['build','Build'],['evaluate','Evaluate'],['negotiate','Negotiate']];
    return '<nav class="mf-tabs" data-trade-workspace-nav aria-label="Trade workspace">'+steps.map(([key,label])=>
      '<button type="button" data-mf-'+key+' aria-pressed="'+(key===active)+'"'+
      (key==='evaluate'&&!evaluate?' disabled':'')+(key==='negotiate'&&!negotiate?' hidden':'')+'>'+label+'</button>').join('')+'</nav>';
  }

  function choices(label,attribute,items,selected) {
    return '<div class="ed-choice-set" role="group" aria-label="'+esc(label)+'">'+items.map(([key,title])=>
      '<button type="button" data-'+attribute+'="'+esc(key)+'" aria-pressed="'+(key===selected)+'">'+esc(title)+'</button>').join('')+'</div>';
  }

  function attachFranchiseFits(rows,depth,teamId){
    const rooms=new Map((depth?.strengths||[]).filter(s=>s.team_id===teamId&&s.status==='ready'&&
      Number.isInteger(s.league_rank)&&s.league_rank>0&&s.league_rank<=s.team_count).map(s=>[s.slot,s]));
    const reserves=new Map(),values=new Map(),coveredReserves=new Map();
    const developmentalReserves=new Map();
    const horizons=[['threeYear','three_raw','intrinsic_status'],['career','career_raw','career_status']];
    for(const r of rows){
      if(r.owner_team_id!==teamId || !r.confirmedReserve || r.role!=='reserve' || ['IR','TAXI'].includes(r.slot))continue;
      for(const [lens,field,status] of horizons){
        if(r[status]!=='ready'||!Number.isFinite(r[field]))continue;
        if(lens==='career' && Number.isFinite(r.age)){
          if(!developmentalReserves.has(r.position))developmentalReserves.set(r.position,[]);
          developmentalReserves.get(r.position).push(r);
        }
        const id=lens+'/'+r.position,other=values.get(id);
        if(!other || r[field]<other[field] || r[field]===other[field]&&r.player_id<other.player_id)values.set(id,r);
      }
    }
    for(const r of rows){
      if(!r.free_identity || !['active','injured','pup'].includes(r.activity))continue;
      for(const [lens,field,status] of horizons){
        const peer=values.get(lens+'/'+r.position);
        if(!peer || r[status]!=='ready' || !Number.isFinite(r[field]) || r[field]<=peer[field])continue;
        const fit={reserveId:peer.player_id,reserve:peer.full_name,gain:r[field]-peer[field],unit:lens==='career'?'Career marginal pts':'3-year marginal pts'};
        (r.reserveFits??={})[lens]=fit;
        if(lens==='career' && Number.isFinite(r.age)){
          const peers=developmentalReserves.get(r.position)||[];
          let older;
          for(const candidate of peers){
            if(candidate.age-r.age<2 || candidate.career_raw>=r.career_raw)continue;
            if(!older || candidate.career_raw<older.career_raw ||
                candidate.career_raw===older.career_raw && candidate.player_id<older.player_id)older=candidate;
          }
          if(older)r.reserveFits.development={reserveId:older.player_id,reserve:older.full_name,
            gain:r.career_raw-older.career_raw,unit:fit.unit,years:older.age-r.age};
        }
      }
    }
    const key=r=>JSON.stringify([r.position,r.forecastModel,r.forecastDate]);
    for(const r of rows){
      if(r.owner_team_id!==teamId||r.role!=='reserve'||!r.confirmedReserve||r.slot==='IR'||r.slot==='TAXI'||
          !r.forecastModel||!r.forecastDate||r.forecast_status!=='ready'||!Number.isFinite(r.publishedProjection))continue;
      const k=key(r),other=reserves.get(k);
      if(r.career_status==='ready'&&Number.isFinite(r.career_raw)){
        if(!coveredReserves.has(k))coveredReserves.set(k,[]);
        coveredReserves.get(k).push(r);
      }
      if(!other||r.publishedProjection<other.publishedProjection)reserves.set(k,r);
    }
    for(const r of rows){
      if(!r.free_identity||!['active','injured','pup'].includes(r.activity)||r.forecast_status!=='ready'||!Number.isFinite(r.publishedProjection))continue;
      const peer=reserves.get(key(r)),room=rooms.get(r.position);
      if(!peer||r.publishedProjection<=peer.publishedProjection)continue;
      r.franchiseFit={reserveId:peer.player_id,reserve:peer.full_name,gain:r.publishedProjection-peer.publishedProjection,rank:room?.league_rank,count:room?.team_count};
      if(r.career_status==='ready'&&Number.isFinite(r.career_raw)){
        const options=(coveredReserves.get(key(r))||[]).filter(p=>
          r.publishedProjection>p.publishedProjection && r.career_raw>=p.career_raw)
          .sort((a,b)=>a.publishedProjection-b.publishedProjection || a.player_id.localeCompare(b.player_id));
        if(options.length>=2){
          const first=options[0];
          (r.reserveFits??={}).flexibility={reserveId:first.player_id,reserve:first.full_name,
            gain:r.publishedProjection-first.publishedProjection,unit:'season pts',reserveOptions:options.map(p=>p.player_id)};
        }
      }
    }
  }

  function positionRooms(rows) {
    const ready = rows.filter(row => row.status === 'ready' && Number.isInteger(row.league_rank) &&
      Number.isInteger(row.team_count) && row.league_rank > 0 && row.league_rank <= row.team_count);
    if (!ready.length) return '<p>Room rankings are awaiting a complete league comparison.</p>';
    return '<div class="ed-rooms">' + ready.map(row => {
      const room = row.position === 'SUPERFLEX' ? 'SF' : row.position;
      return '<button type="button" data-franchise-current-slot="' + esc(row.position) +
        '"><span>' + esc(room) + '</span><b>#' + row.league_rank + '</b><small>of ' +
        row.team_count + '</small></button>';
    }).join('') + '</div>';
  }

  function lineupField(view, rows, key, metric, hasStarters, group) {
    const rooms = new Map();
    const ceiling = Math.max(0,...rows.map(r=>Number.isFinite(r.value)?r.value:0));
    for (const row of rows) {
      const position=row.p.position||'Unlisted';
      if (!rooms.has(position)) rooms.set(position,[]);
      rooms.get(position).push(row);
    }
    function playerTile({p,value,overflow}) {
      const role=p.projected_starter?'Starter'+(p.projected_lineup_slot?' · '+p.projected_lineup_slot:''):
        ['IR','TAXI'].includes(p.roster_slot)?p.roster_slot:hasStarters?'Reserve':'Roster';
      const share=Number.isFinite(value)&&ceiling>0?Math.max(0,value)/ceiling*100:0;
      return '<button type="button" data-player-intelligence-id="'+esc(p.player_id)+'" data-pi-owner-team-id="'+esc(view.team_id)+'">'+
        '<small>'+esc(role)+'</small><strong>'+esc(p.full_name)+'</strong><b>'+fmt(value,1)+(overflow&&Number.isFinite(value)?'+':'')+'</b>'+
        '<i aria-hidden="true" style="width:'+share+'%"></i></button>';
    }
    if(hasStarters&&group==='starters'){
      const slots=rows.filter(r=>r.p.projected_starter);
      return '<section class="ed-field nx-lineup" data-lens="'+esc(key)+'"><header><small>'+esc(metric)+
        '</small><h3>Starting lineup</h3></header><div class="nx-lineup-grid">'+slots.map(playerTile).join('')+
        '</div><footer>Published starter assignments. Bars share a scale for the selected measure.</footer></section>';
    }
    const groups=[...rooms].sort(([a],[b])=>{
      const order=['QB','RB','WR','TE','K','DEF'];
      return (order.includes(a)?order.indexOf(a):99)-(order.includes(b)?order.indexOf(b):99)||a.localeCompare(b);
    });
    return '<section class="ed-field" data-lens="'+esc(key)+'"><header><small>'+esc(metric)+'</small><h3>'+(!hasStarters||group==='all'?'Depth by position':group==='bench'?'Reserve depth':'Starting lineup')+'</h3></header>'+
      (groups.map(([position,group])=>'<div class="ed-field-room"><b>'+esc(position)+'</b><div>'+
        group.sort((a,b)=>Number(!!b.p.projected_starter)-Number(!!a.p.projected_starter)||(b.value??-Infinity)-(a.value??-Infinity)).map(playerTile).join('')+
        '</div></div>').join('')||'<p>No players in this group.</p>')+
      '<footer>'+(hasStarters?'Starter assignments follow the published lineup.':'Starter assignments unavailable.')+' Bars compare the selected measure across visible players.</footer></section>';
  }

  function seasonFraction(year, first, last) {
    return last > first ? (year - first) / (last - first) : 0.5;
  }

  // A calendar year is shared by both series. An unobserved season breaks its line.
  function productionChart(names, series, basis) {
    const data=series.map(rows=>rows.filter(r=>Number.isInteger(r.year)&&Number.isFinite(r.points)&&(r.basis==='Actual'||r.basis===basis)));
    const all=data.flat();
    if(!all.length)return '<p>No seasons have the selected measure.</p>';
    const years=[...new Set(all.map(r=>r.year))].sort((a,b)=>a-b);
    const first=years[0],last=years.at(-1),min=Math.min(0,...all.map(r=>r.points)),max=Math.max(1,...all.map(r=>r.points));
    const x=year=>42+362*seasonFraction(year,first,last);
    const y=value=>152-(value-min)/(max-min)*124;
    const axis=[0,.5,1].map(f=>{
      const value=min+f*(max-min),pos=y(value);
      return '<path class="ed-grid" d="M42 '+pos+'H404"/><text x="35" y="'+(pos+4)+'" text-anchor="end">'+fmt(value,0)+'</text>';
    }).join('');
    const ticks=years.filter((year,i)=>i===0||i===years.length-1||
      ((year-first)%Math.max(1,Math.ceil((last-first)/5))===0&&last-year>=(last-first)/10));
    const paths=data.map((rows,index)=>{
      const dots=rows.map(row=>'<circle data-chart-year="'+row.year+'" cx="'+x(row.year)+'" cy="'+y(row.points)+'" r="3.7" class="'+(row.basis==='Actual'?'actual':'future')+'"><title>'+
        esc(names[index])+' · '+row.year+' · '+esc(row.basis)+' · '+fmt(row.points,1)+' pts</title></circle>').join('');
      const actuals=rows.filter(row=>row.basis==='Actual').sort((a,b)=>a.year-b.year);
      const future=rows.filter(row=>row.basis===basis).sort((a,b)=>a.year-b.year);
      function line(points,style){
        return '<path class="'+style+'" d="'+points.map((row,i)=>(i&&row.year===points[i-1].year+1?'L':'M')+x(row.year)+' '+y(row.points)).join(' ')+'"/>';
      }
      const bridge=actuals.at(-1);
      const projected=bridge&&future.length&&bridge.year===future[0].year-1?[bridge,...future]:future;
      return '<g class="ed-series s'+index+'">'+line(actuals,'actual')+line(projected,'future')+dots+'</g>';
    }).join('');
    return '<div class="ed-production-plot"><div class="ed-series-key">'+names.map((name,i)=>'<b class="s'+i+'">'+esc(name)+'</b>').join('')+
      '</div><small>Season fantasy points · solid actuals, dashed '+esc(basis.toLowerCase())+'</small>'+
      '<svg viewBox="0 0 430 182" role="img" aria-label="'+esc(names.join(' and ')+' annual fantasy points, actual and '+basis)+'">'+axis+paths+
      ticks.map(year=>'<text x="'+x(year)+'" y="175" text-anchor="middle">'+year+'</text>').join('')+'</svg></div>';
  }

  // Compare only matching annual observations. Keep actuals and forecast medians separate.
  function annualComparison(players, series) {
    const rows = new Map();
    series.forEach((observations, index) => {
      for (const {year, basis, points} of observations) {
        if (!Number.isInteger(year) || !Number.isFinite(points)) continue;
        const key = year + basis;
        if (!rows.has(key)) rows.set(key, {year, basis, values:[null, null]});
        rows.get(key).values[index] = points;
      }
    });
    if (!rows.size) return '<p>Annual observations are unavailable for this pair.</p>';
    const sorted = [...rows.values()].sort((a,b) => a.year - b.year || a.basis.localeCompare(b.basis));
    const scale = Math.max(1, ...sorted.flatMap(row => row.values.map(value => Math.abs(value ?? 0))));
    const body = sorted.map(({year, basis, values}) => '<tr><th scope="row">' + year +
      '<small>' + esc(basis) + '</small></th>' + values.map(value => '<td>' + fmt(value,1) +
        (value !== null && value >= 0 ? '<i aria-hidden="true" style="width:' + (100*value/scale) + '%"></i>' : '') +
      '</td>').join('') + '</tr>').join('');
    return '<table class="ed-annual"><caption>Annual fantasy points · league scoring</caption><thead><tr><th>Season</th>' +
      players.map(name => '<th scope="col">' + esc(name) + '</th>').join('') + '</tr></thead><tbody>' + body +
      '</tbody></table><p>A dash marks a missing observation.</p>';
  }
  function competitiveChart(pair,title,scenarioLabel) {
    const fields=[['expected_wins','Expected wins',''],['playoff_probability','Playoffs','%'],['championship_probability','Title','%']];
    const rows=fields.flatMap(([key,title,unit])=>{
      const values=[pair?.baseline?.[key],pair?.scenario?.[key]];
      if(!values.every(Number.isFinite))return [];
      const ceiling=unit?1:Math.max(...values,1);
      return '<div class="ed-result-measure"><h4>'+title+'</h4>'+values.map((v,i)=>
        '<div><span>'+(i?esc(scenarioLabel):'Baseline')+'</span><i aria-hidden="true"><em style="width:'+Math.min(100,100*v/ceiling)+'%"></em></i><b>'+
        (unit?esc(odds(v)):fmt(v,2))+'</b></div>').join('')+'</div>';
    });
    return rows.length?'<section class="ed-result-chart"><h3>'+esc(title)+'</h3>'+rows.join('')+'</section>':'';
  }

  function tradeImpact(result,teams) {
    const fields=[['expected_wins','Expected wins',false],['playoff_probability','Playoff odds',true],['championship_probability','Title odds',true]];
    const pairs=teams.map(({id,label})=>({label,pair:result?.competitive_snapshots_by_team?.[id]}));
    const display=(value,percent)=>percent?esc(odds(value)):fmt(value,2);
    const moves=fields.map(([key])=>pairs.map(({pair})=>{
      const before=pair?.baseline?.[key],after=pair?.scenario?.[key];
      return Number.isFinite(before)&&Number.isFinite(after)?after-before:null;
    }));
    if(!pairs.some(({pair})=>fields.some(([key])=>Number.isFinite(pair?.baseline?.[key])||Number.isFinite(pair?.scenario?.[key]))))return '';
    const maxima=moves.map(row=>Math.max(0,...row.filter(Number.isFinite).map(Math.abs)));
    return '<section class="nx-trade-impact"><h3>Before / After</h3><p>Compared with making no trade. Each measure uses one bar scale across both teams.</p>'+
      pairs.map(({label,pair},j)=>'<table><caption>'+esc(label)+'</caption><thead><tr><th scope="col">Measure</th><th scope="col">Before</th><th scope="col">After</th><th scope="col">Change</th></tr></thead><tbody>'+
        fields.map(([key,title,percent],i)=>{
          const v=moves[i][j],w=maxima[i]>0&&v!==null?50*Math.abs(v)/maxima[i]:0;
          const shown=v===null?null:Number((v*(percent?100:1)).toFixed(2));
          const tone=shown>0?'gain':shown<0?'loss':'flat';
          const reading=percent?oddsDelta(v,2):shown===null?'—':(shown>0?'+':'')+fmt(shown,2);
          const bar=shown===null?'':'<i class="nx-impact-bar" aria-hidden="true"><span style="left:'+(v<0?50-w:50)+'%;width:'+w+'%"></span></i>';
          return '<tr><th scope="row">'+title+'</th><td>'+display(pair?.baseline?.[key],percent)+'</td><td>'+
            display(pair?.scenario?.[key],percent)+'</td><td data-nx-tone="'+tone+'">'+reading+bar+'</td></tr>';
        }).join('')+'</tbody></table>').join('')+'<small>pp = percentage points. A dash means the matched evidence is unavailable.</small></section>';
  }

  function resultComparison(result) {
    const delta=result.team_delta||{}, before=delta.calculated_state_before, after=delta.calculated_state_after;
    const economics=delta.asset_portfolio?.mean_value,assessment=result.material_assessment?.asset_portfolio_mean;
    let meaning='';
    if(before && after)meaning='<p>Competitive window · <b>'+esc(before===after?before:before+' → '+after)+'</b></p>';
    if(Number.isFinite(economics))meaning+='<p>Asset portfolio · <b>'+(economics>0?'+':'')+fmt(economics,1)+
      ' Cardinal points</b>'+(assessment?' · '+esc(assessment):'')+'</p>';
    else if(result.scenario_kind && !result.move)meaning+='<p>The same assets remain on this roster throughout the availability test.</p>';
    return competitiveChart(result.competitive_snapshots,'Baseline and scenario','Scenario')+
      (meaning?'<section class="ed-result-meaning"><h3>Dynasty implications</h3>'+meaning+'</section>':'');
  }

  function forecastVintages(profile) {
    const f=profile.forecast||{}, c=profile.season_comparison||{}, y1=(f.rows||[]).find(r=>r.year_index===1);
    const date=v=>typeof v==='string' && /^\d{4}-\d{2}-\d{2}/.test(v)?v.slice(0,10):'Date unavailable';
    const lanes=[['Preseason opening',c.preseason_points,date(c.preseason_as_of)],
      ['Current-season model',y1?.fantasy_points,(f.current_evidence_basis==='preseason_baseline'?'Preserved preseason inputs · ':'')+date(y1?.as_of||f.current_as_of)],
      ['Updated outlook',c.outlook_points,(Number.isFinite(c.actual_points)&&Number.isFinite(c.ros_points)?fmt(c.actual_points,1)+' earned + '+fmt(c.ros_points,1)+' remaining':'Earned + remaining')+(Number.isInteger(c.completed_through_week)?' · through W'+c.completed_through_week:'')+' · '+date(c.as_of)]];
    return '<section class="ed-vintages"><h3>Which forecast am I reading?</h3>'+lanes.map(([label,value,note])=>
      '<div><span><b>'+label+'</b><small>'+esc(note)+'</small></span><strong>'+fmt(value,1)+(Number.isFinite(value)?' pts':'')+'</strong></div>').join('')+'</section>';
  }

  function careerHorizon(value) {
    const h=value?.career_horizons;
    if(!h?.annual?.length)return '<p class="ed-source">Annual Career value contributions are unavailable for this publication.</p>';
    const annual=h.annual.filter(r=>Number.isFinite(r.center));
    if(!annual.length)return '';
    const values=annual.flatMap(r=>[r.center,r.authority_low,r.authority_high]).filter(Number.isFinite);
    const low=Math.min(0,...values),high=Math.max(0,...values);
    const position=v=>100*(v-low)/(high-low||1);
    const bars=annual.map(row=>{
      const bounded=Number.isFinite(row.authority_low)&&Number.isFinite(row.authority_high);
      const range=bounded?'<small>Policy range '+fmt(row.authority_low,1)+' to '+fmt(row.authority_high,1)+'</small>':'';
      const start=Math.min(position(0),position(row.center)),end=Math.max(position(0),position(row.center));
      return '<div><b>'+esc(row.year)+'</b><i aria-hidden="true"><em style="left:'+start+'%;width:'+(end-start)+'%"></em></i>'+
        '<strong>'+fmt(row.center,1)+'</strong>'+range+'</div>';
    });
    return '<section class="ed-career-horizons"><small>Career Intrinsic</small><h3>Where the dynasty value falls</h3>'+
      '<p>Marginal fantasy points contributed to dynasty value each season. The policy range shows how the valuation changes across supported policies.</p>'+
      bars.join('')+(Number.isFinite(h.terminal)?'<footer>Year 8 onward · '+fmt(h.terminal,1)+' cumulative marginal points</footer>':'')+'</section>';
  }

  function comparisonBasis(result) {
    const evidence=result?.simulation_counterfactual_delta;
    const names={common_random_numbers:'matched simulation draws',aggregate_difference:'difference between simulation averages'};
    if(!evidence)return '';
    const regular=names[evidence.comparison_method],title=names[evidence.championship_comparison_method];
    if(!regular||!title)return '';
    return '<p class="ed-comparison-basis">'+(regular===title?'Season and title odds use '+regular+'.':
      'Regular season uses '+regular+'. Title odds use '+title+'.')+'</p>';
  }
  return {attachFranchiseFits, choices, seasonFraction, competitiveChart, resultComparison, forecastVintages, careerHorizon, comparisonBasis, masthead, positionRooms, lineupField, positionTile, annualComparison, productionChart, tradeImpact, tradeNavigation};
})();
