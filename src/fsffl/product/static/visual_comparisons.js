// Presentation of already-published values. Each chart owns its units and scale.
(() => {
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function choices(title, charts) {
    if (!charts.length) return '';
    const options = charts.map((chart, i) => '<option value="'+i+'">'+escape(chart.label)+'</option>').join('');
    return '<section class="visual-comparison"><header><h3>'+escape(title)+'</h3>'+
      (charts.length>1?'<select aria-label="'+escape(title)+' measure" data-visual-choice>'+options+'</select>':'')+'</header>'+
      charts.map((chart,i)=>'<div data-visual-panel'+(i?' hidden':'')+'>'+chart.body+'</div>').join('')+'</section>';
  }
  document.addEventListener('change', event => {
    if (!event.target.matches('[data-visual-choice]')) return;
    const panels=event.target.closest('.visual-comparison').querySelectorAll('[data-visual-panel]');
    panels.forEach((panel,i)=>panel.hidden=i!==event.target.selectedIndex);
  });
  function bilateral(title, metrics, names, {stacked=false}={}) {
    const hasEvidence=metrics.some(metric=>metric.values.some(Number.isFinite));
    if(!hasEvidence)return '';
    const charts=metrics.filter(metric=>stacked||metric.values.some(Number.isFinite)).map(metric=>{
      const scale=Math.max(0,...metric.values.filter(Number.isFinite).map(Math.abs));
      const body=metric.values.map((value,i)=>{
        const known=Number.isFinite(value);
        const width=known && scale?50*Math.abs(value)/scale:0;
        return '<div class="swing-row"><span>'+escape(names[i])+'</span><b>'+escape(known?metric.format(value):'Unavailable')+'</b>'+
          '<div class="swing-track" aria-hidden="true"><i class="'+(value<0?'loss':'gain')+'" style="width:'+width+'%"></i></div></div>';
      }).join('');
      return {label:metric.label,body:'<p class="figure-unit">'+escape(metric.label)+'</p>'+body};
    });
    return stacked?'<section class="visual-comparison nx-comparison-stacked"><header><h3>'+escape(title)+'</h3></header>'+charts.map(chart=>'<div class="nx-comparison-measure">'+chart.body+'</div>').join('')+'</section>':choices(title,charts);
  }
  function leagueRace(standings, simulation, managed) {
    if(simulation?.status!=='ready')return '';
    const format=value=>escape(window.fsfflMobile?.formatOdds?.(value)??(100*value).toFixed(1)+'%');
    const outlook=new Map((simulation.teams||[]).map(r=>[r.team_id,r.playoff_probability]));
    const rows=standings.filter(r=>Number.isFinite(r.points_for) && Number.isFinite(outlook.get(r.team_id)) &&
      outlook.get(r.team_id)>=0 && outlook.get(r.team_id)<=1);
    if(rows.length<2 || rows.every(r=>r.points_for===rows[0].points_for))return '';
    const lo=Math.floor(Math.min(...rows.map(r=>r.points_for))),hi=Math.ceil(Math.max(...rows.map(r=>r.points_for)));
    const active=Math.max(0,rows.findIndex(r=>r.team_id===managed));
    const leaders=[...rows].sort((a,b)=>b.points_for-a.points_for);
    const leader=leaders[0],chance=outlook.get(leader.team_id);
    const finding=rows.length>=6 && rows.length===standings.length && leader.points_for>leaders[1].points_for && chance<.5?
      '<p class="comparison-discovery"><b>'+escape(leader.team_name)+'</b> leads '+rows.length+' franchises in points scored, with a '+format(chance)+' simulated playoff chance.</p>':'';
    return finding+'<section class="league-landscape"><p class="figure-unit">Season to date · Simulated playoff chances</p><h3>The playoff picture</h3>'+
      '<div class="landscape-y">Playoffs · 100%</div><div class="landscape-plot">'+rows.map((r,i)=>{
        const odds=outlook.get(r.team_id)*100,points=r.points_for.toLocaleString(undefined,{maximumFractionDigits:1});
        const name=escape(r.team_name);
        return '<button type="button" data-landscape-team="'+i+'" aria-label="'+name+' · '+points+' points scored · ' +format(outlook.get(r.team_id))+' playoffs" aria-pressed="'+(active===i)+'" style="left:'+100*(r.points_for-lo)/(hi-lo)+'%;bottom:'+odds+'%"></button>';
      }).join('')+'</div><div class="landscape-y">0%</div><div class="landscape-axis"><span>'+lo.toLocaleString()+'</span>Points scored<span>'+hi.toLocaleString()+'</span></div>'+
      '<label><select aria-label="Franchise in the playoff picture" data-landscape-select>'+rows.map((r,i)=>'<option value="'+i+'"'+(i===active?' selected':'')+'>'+escape(r.team_name)+'</option>').join('')+'</select></label>'+
      '<div class="landscape-readout" aria-live="polite">'+rows.map((r,i)=>'<p data-landscape-readout'+(i===active?'':' hidden')+'><b>'+r.points_for.toLocaleString(undefined,{maximumFractionDigits:1})+'</b> points scored · <b>'+format(outlook.get(r.team_id))+'</b> playoff chance <button type="button" class="mf-owner-link" data-mf-owner-team="'+escape(r.team_id)+'">Scout this owner ↗</button></p>').join('')+'</div></section>';
  }
  function highlight(root,index) {
    root.querySelector('[data-landscape-select]').value=index;
    root.querySelectorAll('[data-landscape-team]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.landscapeTeam===index));
    root.querySelectorAll('[data-landscape-readout]').forEach((p,i)=>p.hidden=String(i)!==index);
  }
  document.addEventListener('click',event=>{
    const dot=event.target.closest('[data-landscape-team]');
    if(dot)highlight(dot.closest('.league-landscape'),dot.dataset.landscapeTeam);
  });
  document.addEventListener('change',event=>{
    if(event.target.matches('[data-landscape-select]'))highlight(event.target.closest('.league-landscape'),event.target.value);
  });
  function positionRace(views, contract) {
    if (!contract?.strengths?.length) return '';
    const names=new Map(views.map(v=>[v.team_id,v.display_name]));
    const charts=(contract.slot_order||[]).map(slot=>{
      const rows=contract.strengths.filter(r=>r.slot===slot && names.has(r.team_id) && r.status==='ready' &&
        Number.isInteger(r.team_count) && Number.isInteger(r.league_rank) && r.league_rank>=1 && r.league_rank<=r.team_count)
        .sort((a,b)=>a.league_rank-b.league_rank);
      if (!rows.length) return null;
      const body=rows.map(r=>'<div class="race-line"><span>'+escape(names.get(r.team_id))+'</span>'+
        '<i aria-hidden="true"><b style="width:'+(100*(r.team_count+1-r.league_rank)/r.team_count)+'%"></b></i><strong>#'+r.league_rank+'</strong></div>').join('');
      return {label:slot,body:'<p class="figure-unit">Current lineup rank · '+escape(slot)+'</p>'+body};
    }).filter(Boolean);
    return choices('Who leads each position?',charts);
  }
  function playerComparison(rows) {
    const paired=rows.filter(r=>[r.market_percentile,r.intrinsic_percentile].every(v=>Number.isFinite(v)&&v>=0&&v<=1));
    if(!paired.length)return '';
    const directions=[['3-Year higher',1],['Market higher',-1]];
    const charts=directions.map(([label,dir])=>{
      const ranked=paired.filter(r=>dir*r.value_gap>0).sort((a,b)=>dir*(b.value_gap-a.value_gap)).slice(0,3);
      if(!ranked.length)return null;
      const body=ranked.map(row=>{
        const market=100*row.market_percentile,intrinsic=100*row.intrinsic_percentile;
        return '<button type="button" class="player-lens-row" data-player-intelligence-id="'+escape(row.player_id)+'" data-pi-owner-team-id="'+escape(row.owner_team_id)+'">'+
          '<span>'+escape(row.position)+' · <strong>'+escape(row.full_name)+'</strong></span><span>'+Math.round(market)+' / '+Math.round(intrinsic)+'</span>'+
          '<i aria-hidden="true"><b style="left:'+Math.min(market,intrinsic)+'%;width:'+Math.abs(market-intrinsic)+'%"></b><em style="left:'+market+'%"></em><em style="left:'+intrinsic+'%"></em></i></button>';
      }).join('');
      return {label,body:'<p class="figure-unit">Percentile · <b class="market-key">Market</b> / <b class="intrinsic-key">3-Year</b></p>'+body};
    }).filter(Boolean);
    const widest=paired.slice().sort((a,b)=>Math.abs(b.intrinsic_percentile-b.market_percentile)-Math.abs(a.intrinsic_percentile-a.market_percentile))[0];
    const gap=100*(widest.intrinsic_percentile-widest.market_percentile);
    const lead=paired.length>=12&&Math.abs(gap)>=20?'<p class="comparison-discovery"><b>'+escape(widest.full_name)+'</b> · '+Math.abs(gap).toFixed(1)+' percentile points '+(gap>0?'higher':'lower')+' on 3-Year Intrinsic than Market. '+paired.length+' matched players in this view.</p>':'';
    return lead+choices('Where opinions split',charts);
  }
  window.fsfflVisuals={bilateral,leagueRace,positionRace,playerComparison};
})();
