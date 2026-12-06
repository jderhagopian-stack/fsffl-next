// Presentation-only: loaded solely by the HQ and Atlas host elements.
(() => {
  let last;
  const esc = value => String(value ?? '').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
  const number = value => Number.isFinite(value) ? value.toLocaleString(undefined,{maximumFractionDigits:0}) : 'Unavailable';
  const percent = value => Number.isFinite(value) ? (value*100).toLocaleString(undefined,{maximumFractionDigits:1})+'%' : 'Unavailable';
  const matches=(a,b)=>a?.state_id===b?.state_id&&a?.publication_generation_id===b?.publication_generation_id&&a?.team_id===b?.team_id&&a?.league_id===b?.league_id;
  const row=(label,value)=>'<div><dt>'+esc(label)+'</dt><dd>'+esc(value)+'</dd></div>';
  function read(c){
    if (last && matches(last.context,c)) return last.promise;
    const q = new URLSearchParams({state_id:c.state_id,publication_generation_id:c.publication_generation_id});
    const promise = fetch('/api/franchise-profile?'+q,{cache:'no-store',credentials:'same-origin'})
      .then(r=>r.ok?r.json():null).catch(()=>null);
    last={context:{...c},promise};
    // Failed and unavailable artifacts may become available after background publication.
    promise.then(data=>{if (last?.promise===promise && (!data || data.status==='unavailable')) last=null;});
    return promise;
  }
  function year(y) {
    let title = esc(y.year)+' · '+esc(number(y.expected_points))+(Number.isFinite(y.expected_points)?' pts':'');
    if (Number.isInteger(y.rank)) title+=' · #'+esc(y.rank)+' of '+esc(y.comparable)+' covered lineups';
    let note = y.forecasts_missing ? y.forecasts_missing+' active forecasts missing' : 'Active roster covered';
    if (Number.isInteger(y.rank_from) && y.rank_from!==y.rank_to) note+=' · coverage test #'+y.rank_from+' to #'+y.rank_to;
    let depth = y.depth_test_name ? '<p>Without '+esc(y.depth_test_name)+': '+(Number.isFinite(y.starter_loss)?esc(number(y.starter_loss))+' fewer projected points':'no covered legal replacement lineup')+'.</p>' : '';
    return '<details><summary>'+title+'</summary><p>'+esc(note)+'</p>'+depth+
      (y.starters.length?'<dl>'+y.starters.map(a=>row(a.slot+' '+a.slot_index+' · '+a.name,number(a.points))).join('')+'</dl>':'<p>No complete projected lineup.</p>')+'</details>';
  }
  function render(team,profile) {
    const r=team.current,d=team.dynasty;
    return '<section class="fp-section" aria-label="Franchise outlook"><header><small>FRANCHISE OUTLOOK</small><span>As of '+esc(profile.as_of.slice(0,10))+'</span></header><div class="fp-grid">'+
      '<section><small>THIS SEASON</small><h3>'+esc(r.label)+'</h3>'+
      (r.clinched?'<p class="fp-badge">Playoff berth clinched</p>':'')+
      '<dl>'+row('Playoffs',percent(r.berth))+row('Championship',percent(r.title))+row('Bye',percent(r.bye))+'</dl>'+
      '<p>'+esc(Number.isFinite(r.trials)?number(r.trials)+' simulated seasons':'Simulation unavailable')+'</p></section>'+
      '<section><small>DYNASTY OUTLOOK</small><h3>'+esc(d.label)+'</h3>'+
      (d.provisional?'<p class="fp-badge">Provisional</p>':'')+
      (d.years.length?d.years.map(year).join(''):'<p>Matching future lineup projections are not available for this edition.</p>')+
      '<p><strong>Draft flexibility:</strong> '+esc(number(team.rights))+' confirmed picks · '+esc(number(team.firsts))+' first-round.</p></section>'+
      '</div><footer>Fixed roster. Ranks use available forecasts; picks are not projected lineup points. No owner intent inferred.</footer></section>';
  }
  class FranchiseProfile extends HTMLElement {
    async connectedCallback(){
      if (!window.fsfflStudioEnabled || typeof state==='undefined') return;
      const c=state.context;
      if (!c?.state_id || !c.publication_generation_id || !c.team_id || !c.league_id) return;
      if ((this.dataset.sourceState && this.dataset.sourceState!==c.state_id) ||
          (this.dataset.generation && this.dataset.generation!==c.publication_generation_id)) return;
      const p=await read(c);
      if (!this.isConnected || !matches(state.context,c) || !p || p.status!=='ready' || p.league_id!==c.league_id ||
          p.league_state_id!==c.state_id || p.managed_team_id!==c.team_id || p.publication_generation_id!==c.publication_generation_id) return;
      const t=p.teams.find(x=>x.team_id===(this.dataset.team||c.team_id));
      if(!t)return;
      this.innerHTML=render(t,p);
      this.hidden=false;
    }
  }
  customElements.define('fsffl-franchise-profile',FranchiseProfile);
})();
