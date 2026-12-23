// Mobile-first readers. Charts consume the rows already admitted by their destination.
window.fsfflMobile = (() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (n,d=0) => Number.isFinite(n) ? n.toLocaleString(undefined,{maximumFractionDigits:d}) : '—';
  // Simulated chances are fractions, not percentile ranks or factual clinch states.
  function formatOdds(value, unavailable='—') {
    if (!Number.isFinite(value) || value<0 || value>1) return unavailable;
    if (value>0 && value<.001) return '<0.1%';
    if (value<1 && value>.999) return '>99.9%';
    return (value*100).toFixed(1).replace(/\.0$/,'')+'%';
  }
  function oddsCoverage(context) {
    if (!context?.simulation_provisional_bench || !context.simulation_ready) return '';
    const names=(context.simulation_checked_reserves||[]).map(esc).join(', ');
    return '<details class="fp-atlas-evidence"><summary>Provisional odds · Why?</summary>'+
      '<p>Missing projections for '+(names||'some reserves')+'. We tested twice each player’s scoring pace, '+
      'using the higher average from the season or the last four recorded weeks. '+
      'No starters changed. A bigger role could change these odds.</p></details>';
  }
  function formatProbabilityDelta(value, digits=1) {
    if (!Number.isFinite(value) || Math.abs(value)>1) return '—';
    const rounded=Number((100*value).toFixed(digits));
    return (rounded>0?'+':'')+rounded+' pp';
  }
  // A replacement native select can reopen if focused during a touch change.
  // Keep desktop and hardware-keyboard navigation without reopening the phone picker.
  let lastControlInput='';
  if(typeof document!=='undefined'){
    document.addEventListener?.('pointerdown',event=>{lastControlInput=event.pointerType||'mouse';},true);
    document.addEventListener?.('keydown',event=>{
      if(!event.altKey&&!event.ctrlKey&&!event.metaKey)lastControlInput='keyboard';
    },true);
  }
  function restorePickerFocus(control) {
    if(control?.tagName!=='SELECT')return;
    const coarse=window.matchMedia?.('(pointer: coarse)')?.matches===true;
    if(lastControlInput!=='keyboard'&&(lastControlInput==='touch'||lastControlInput==='pen'||coarse))return;
    control.focus({preventScroll:true});
  }
  function cover(section,title,caption,content='') {
    return `<header class="mf-cover"><small>${esc(section)}</small><h2>${esc(title)}</h2>${caption?'<p>'+esc(caption)+'</p>':''}${content}</header>`;
  }
  function stats(rows) {
    return '<dl class="mf-stats">'+rows.map(([label,value])=>`<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`).join('')+'</dl>';
  }
  function link(attr,value,title,copy='') {
    return `<button type="button" class="mf-link" data-${attr}="${esc(value)}"><span><b>${esc(title)}</b>${copy?'<small>'+esc(copy)+'</small>':''}</span><i aria-hidden="true">↗</i></button>`;
  }
  function section(question,body,meta='') {
    return `<section class="mf-section"><header><h3>${esc(question)}</h3>${meta?'<small>'+esc(meta)+'</small>':''}</header>${body}</section>`;
  }
  function playerPlot(rows, selected, contextAttrs = () => '') {
    const field = rows.filter(row => [row.market_percentile, row.intrinsic_percentile].every(
      value => Number.isFinite(value) && value >= 0 && value <= 1));
    if (!field.length) return '<section class="ed-chart"><h3>Where the market disagrees</h3>' +
      '<p>Paired percentiles are unavailable for this selection.</p></section>';
    const gap = row => row.intrinsic_percentile - row.market_percentile;
    const focus = field.find(row => row.player_id === selected) ||
      field.reduce((a, b) => Math.abs(gap(a)) >= Math.abs(gap(b)) ? a : b);
    const x = row => 32 + 250 * row.market_percentile;
    const y = row => 157 - 136 * row.intrinsic_percentile;
    const ticks = [0, 25, 50, 75, 100].map(tick => {
      const col = 32 + 2.5 * tick, line = 157 - 1.36 * tick;
      return '<path d="M32 ' + line + ' H282 M' + col + ' 21 V157"/><text x="25" y="' +
        (line + 3) + '" text-anchor="end">' + tick + '</text><text x="' + col +
        '" y="173" text-anchor="middle">' + tick + '</text>';
    }).join('');
    const point = row => '<circle data-mf-point="' + esc(row.player_id) + '" cx="' + x(row) +
      '" cy="' + y(row) + '" r="3"><title>' + esc(row.full_name) + '</title></circle>';
    const percent = value => fmt(value * 100, 1);
    const anchor = focus.market_percentile > .52 ? 'end' : 'start';
    const tagX = x(focus) + (anchor === 'end' ? -6 : 6);
    const tagY = y(focus) + (focus.intrinsic_percentile > .83 ? 14 : -9);
    const focusTag = '<text class="ed-point-label" text-anchor="' + anchor + '" x="' + tagX + '" y="' +
      tagY + '">' + esc(focus.full_name) + '</text>';
    const evidence = '<dl class="ed-pair"><div><dt>Market percentile</dt><dd>' +
      percent(focus.market_percentile) + '</dd></div><div><dt>3-Year percentile</dt><dd>' +
      percent(focus.intrinsic_percentile) + '</dd></div></dl>';
    const delta = gap(focus);
    return '<div class="ed-map-reader"><section class="ed-chart"><header><small>Valuation map</small><h3>Where the market disagrees</h3></header>' +
      '<figure><figcaption>3-Year Intrinsic percentile</figcaption><svg viewBox="0 0 304 180" role="img" aria-label="Market and three-year Intrinsic percentiles">' +
      ticks + '<path class="ed-equality" d="M32 157L282 21"/>' + field.map(point).join('') +
      focusTag + '<circle class="ed-focus" cx="' + x(focus) + '" cy="' + y(focus) + '" r="5"/></svg>' +
      '<figcaption>Broad Market percentile</figcaption></figure><p class="ed-chart-note">' +
      field.length + ' of ' + rows.length + ' matched · Diagonal marks equal percentiles</p></section>' +
      '<section class="ed-inspection"><header><small>Selected player</small><h3>'+esc(focus.full_name)+'</h3><p>'+
      esc([focus.position,focus.owner_team_name||focus.roster_status].filter(Boolean).join(' · '))+'</p></header><label>Inspect a player<select data-mf-inspect>' + field.map(row =>
        '<option value="' + esc(row.player_id) + '"' + (row === focus ? ' selected' : '') + '>' +
        esc(row.full_name) + '</option>').join('') + '</select></label>' + evidence +
      '<p>' + (delta === 0 ? 'The two percentiles align.' : 'Three-year Intrinsic is ' +
        percent(Math.abs(delta)) + ' percentile points ' + (delta > 0 ? 'higher.' : 'lower.')) +
      '</p><button type="button" data-player-intelligence-id="' + esc(focus.player_id) + '" ' + contextAttrs(focus) + '>Open player dossier ↗</button></section></div>';
  }
  const playerMeasures=[['market_index','Broad Market index'],['intrinsic_index','3-Year Intrinsic index'],['career_index','Career Intrinsic index'],['projection','Season forecast · pts'],['age','Age · years']];
  function comparePlayers(rows,ids,contextAttrs=()=> '',selectedUniverse=rows){
    const a=selectedUniverse.find(r=>r.player_id===ids[0])||null;
    const b=selectedUniverse.find(r=>r.player_id===ids[1]&&r!==a)||null;
    const select=(row,index)=>{
      // Search limits candidate options, never the two already selected identities.
      const other=index===0?b:a;
      const choices=rows.filter(r=>r!==other);
      if(row&&!choices.includes(row))choices.unshift(row);
      return `<label class="mf-field">Player ${index+1}<select data-mf-compare="${index}"><option value="">Choose a player</option>${choices.map(r=>`<option value="${esc(r.player_id)}" ${r===row?'selected':''}>${esc(r.full_name)}</option>`).join('')}</select></label>`;
    };
    const picker='<div class="mf-match">'+select(a,0)+select(b,1)+'</div>';
    if(!a||!b)return section('Compare players',picker+'<p>Choose two different players to compare.</p>');
    function reading(player,key){
      const overflow=key==='intrinsic_index'&&player.intrinsic_overflow||key==='career_index'&&player.career_overflow;
      return fmt(player[key],1)+(Number.isFinite(player[key])&&overflow?'+':'');
    }
    function profile(player){
      return '<button class="ed-profile-link" data-player-intelligence-id="'+esc(player.player_id)+'" '+contextAttrs(player)+
        '>Open '+esc(player.full_name)+' ↗</button>';
    }
    return section('Head-to-head measures',picker+'<p class="nx-compare-key"><span>'+esc(a.full_name)+'</span><span>'+esc(b.full_name)+'</span></p><div class="mf-compare">'+playerMeasures.map(([key,label])=>{
      const av=a[key],bv=b[key],max=Math.max(av||0,bv||0,1);
      const both=[av,bv].every(n=>Number.isFinite(n)&&n>=0);
      const fill=value=>both?'<i style="--fill:'+100*value/max+'%"></i>':'<i class="ed-no-bar"></i>';
      return '<div><span>'+esc(label)+'</span><div class="mf-duel"><b>'+reading(a,key)+'</b>'+fill(av)+fill(bv)+'<b>'+reading(b,key)+'</b></div></div>';
    }).join('')+'</div><p>Each row has its own unit. A dash marks a missing observation.</p><div class="mf-match">'+profile(a)+profile(b)+'</div>', 'Same league snapshot');
  }
  return {esc,fmt,formatOdds,oddsCoverage,formatProbabilityDelta,restorePickerFocus,cover,section,stats,link,playerPlot,comparePlayers};
})();
