// Presentation readers for Franchise and Players. All measures arrive from the active publication.
window.fsfflEdition = (() => {
  const {esc, fmt} = window.fsfflMobile;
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
        '<small>'+esc(role)+'</small><strong>'+esc(p.full_name)+'</strong><b>'+fmt(value,key==='production'?1:0)+(overflow&&Number.isFinite(value)?'+':'')+'</b>'+
        '<i aria-hidden="true" style="width:'+share+'%"></i></button>';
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
  function comparisonBasis(result) {
    const evidence=result?.simulation_counterfactual_delta;
    const names={common_random_numbers:'matched simulation draws',aggregate_difference:'difference between simulation averages'};
    if(!evidence)return '';
    const regular=names[evidence.comparison_method],title=names[evidence.championship_comparison_method];
    if(!regular||!title)return '';
    return '<p class="ed-comparison-basis">'+(regular===title?'Season and title odds use '+regular+'.':
      'Regular season uses '+regular+'. Title odds use '+title+'.')+'</p>';
  }
  return {seasonFraction, comparisonBasis, masthead, positionRooms, lineupField, positionTile, annualComparison, productionChart};
})();
