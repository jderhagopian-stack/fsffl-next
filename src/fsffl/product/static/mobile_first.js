// Mobile-first readers. Charts consume the rows already admitted by their destination.
window.fsfflMobile = (() => {
  const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (n,d=0) => Number.isFinite(n) ? n.toLocaleString(undefined,{maximumFractionDigits:d}) : '—';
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
  const pairEligible=r=>[r.market_percentile,r.intrinsic_percentile].every(n=>Number.isFinite(n)&&n>=0&&n<=1);
  function playerPlot(rows,selected){
    const field=rows.filter(pairEligible);
    if(!field.length)return section('Where do valuations disagree?','<p>Paired market and three-year valuations are unavailable for these filters.</p>');
    const gap=r=>r.intrinsic_percentile-r.market_percentile;
    const focus=field.find(r=>r.player_id===selected)||field.reduce((a,b)=>Math.abs(gap(b))>Math.abs(gap(a))?b:a);
    const x=r=>42+246*r.market_percentile, y=r=>155-130*r.intrinsic_percentile;
    const circles=field.map(r=>`<circle cx="${x(r)}" cy="${y(r)}" r="3.2" data-mf-point="${esc(r.player_id)}"><title>${esc(r.full_name)}</title></circle>`).join('');
    const pp=Math.abs(100*gap(focus));
    const delta=pp<.05?'Both percentiles align.':fmt(pp,1)+' percentile points '+(gap(focus)>0?'higher':'lower')+' on three-year Intrinsic.';
    return section('Where do valuations disagree?',`<figure class="mf-plane"><svg viewBox="0 0 320 191" role="img" aria-label="Broad Market and three-year Intrinsic percentiles for ${field.length} players">
      <path d="M42 25V155H288" class="axis"/><path d="M42 90H288 M165 25V155" class="grid"/><path d="M42 155L288 25" class="equal"/>
      <text x="36" y="30" text-anchor="end">100</text><text x="36" y="158" text-anchor="end">0</text><text x="42" y="170">0</text><text x="288" y="170" text-anchor="end">100</text>
      <text x="165" y="186" text-anchor="middle">Broad Market percentile</text><text transform="translate(12 92) rotate(-90)" text-anchor="middle">3-Year Intrinsic percentile</text>
      ${circles}<circle class="selected" cx="${x(focus)}" cy="${y(focus)}" r="6"/></svg><figcaption>${field.length} of ${rows.length} matched · diagonal marks equal percentiles</figcaption></figure>
      <label class="mf-field">Inspect player<select data-mf-inspect>${field.map(r=>`<option value="${esc(r.player_id)}" ${r===focus?'selected':''}>${esc(r.full_name)}</option>`).join('')}</select></label>
      <button class="mf-link mf-insight" data-player-intelligence-id="${esc(focus.player_id)}" data-pi-owner-team-id="${esc(focus.owner_team_id)}"><span><b>${esc(focus.full_name)}</b><small>${esc(delta)}</small></span><i>↗</i></button>`,'Published valuations');
  }
  const playerMeasures=[['market_index','Broad Market index'],['intrinsic_index','3-Year Intrinsic index'],['career_index','Career Intrinsic index'],['projection','Season forecast · pts'],['age','Age · years']];
  function comparePlayers(rows,ids){
    if(rows.length<2)return section('Compare players','<p>Two players are needed for a comparison. Broaden your search or filters.</p>');
    const a=rows.find(r=>r.player_id===ids[0])||rows[0];
    const b=rows.find(r=>r.player_id===ids[1]&&r!==a)||rows.find(r=>r!==a);
    const select=(row,index)=>`<label class="mf-field">Player ${index+1}<select data-mf-compare="${index}">${rows.map(r=>`<option value="${esc(r.player_id)}" ${r===row?'selected':''}>${esc(r.full_name)}</option>`).join('')}</select></label>`;
    return section('How do they compare?',`<div class="mf-match">${select(a,0)}${select(b,1)}</div><div class="mf-compare">${playerMeasures.map(([key,label])=>{
      const av=a[key],bv=b[key],max=Math.max(av||0,bv||0,1);
      return `<div><span>${esc(label)}</span><div class="mf-duel"><b>${fmt(av,1)}</b><i style="--fill:${Number.isFinite(av)?100*av/max:0}%"></i><i style="--fill:${Number.isFinite(bv)?100*bv/max:0}%"></i><b>${fmt(bv,1)}</b></div></div>`;
    }).join('')}</div><p>Each row compares the same measure. A dash means that player has no published value.</p>`, 'Same league snapshot');
  }
  return {esc,fmt,cover,section,stats,link,playerPlot,comparePlayers};
})();
