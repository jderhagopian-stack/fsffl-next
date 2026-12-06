// Every destination reads the same immutable, account-scoped edition.
(() => {
  let edition;
  const scope = c => JSON.stringify([c?.user_id,c?.league_id,c?.team_id,c?.state_id,c?.publication_generation_id]);
  const percent = p => Number.isFinite(p) ? (100*p).toLocaleString(undefined,{maximumFractionDigits:2})+'%' : 'Unavailable';
  const questions = {
    compare_future_returns:'Which trades improve future lineups at an acceptable current cost?',
    test_title_upside:'Would strengthening a starting slot improve this season’s title chances?',
    test_lineup_succession:'Which starting slots need successors as today’s roster ages?'
  };
  const race = {
    eliminated_by_record:'Out of playoff reach by record',
    qualified_by_record:'Playoff place secured by record',
    no_simulated_qualification:'No playoff finishes in this simulation',
    qualified_in_all_simulations:'Qualified in every simulated season',
    in_race:'Playoff race in progress',unavailable:'Qualification evidence unavailable'
  };
  function read(c,key) {
    if(edition?.key===key)return edition.pending;
    const query=new URLSearchParams({state_id:c.state_id,publication_generation_id:c.publication_generation_id});
    const pending=api('/api/franchise-intelligence?'+query).catch(error=>{
      if(edition?.pending===pending)edition=null;
      throw error;
    });
    edition={key,pending};
    return pending;
  }
  function render(team,panel,expanded,baseline) {
    const escape=window.fsfflMobile.esc;
    const points = n => n.toLocaleString(undefined,{maximumFractionDigits:0});
    const track=team.fixed_roster;
    const maximum=Math.max(1,...track.map(row=>Number.isFinite(row.expected_points)?row.expected_points:0));
    const bars=track.map(row=>{
      const filled=Number.isFinite(row.expected_points);
      const coverage=row.status==='covered_players_only'?row.missing_roster_forecasts+' active roster forecasts missing':
        row.status==='complete'?'All active roster players covered':row.status==='missing_roster'?'Roster unavailable':'Starting slots unfilled';
      const choices=(row.assignments||[]).map(a=>'<div><dt><span>'+escape(a.slot)+' '+escape(a.slot_index)+
        '</span>'+escape(a.name)+'</dt><dd>'+points(a.points)+'</dd></div>').join('');
      const dispersion=Number.isFinite(row.sd_upper_bound)?'<p>Maximum possible lineup standard deviation: '+
        points(row.sd_upper_bound)+' pts. A prediction interval requires evidence about how player outcomes move together.</p>':'';
      return '<li><details class="fi-year"><summary><span>'+escape(row.season)+'</span><div><i aria-hidden="true" style="width:'+
        (filled?Math.max(0,row.expected_points)*100/maximum:0)+'%"></i><small>'+escape(coverage)+'</small></div><b>'+
        (filled?points(row.expected_points):'—')+'</b></summary>'+(choices?'<h5>Projected starters · annual points</h5><dl class="fi-lineup">'+
        choices+'</dl>':'')+dispersion+'</details></li>';
    }).join('');
    const strengths=team.position_strengths.map(r=>'<li><span>'+escape(r.position)+'</span><b>#'+escape(r.rank)+
      '</b> of '+escape(r.teams)+'</li>').join('');
    const options=team.strategic_questions.map(k=>questions[k]).filter(Boolean);
    const rule=panel.qualification_basis==='settings_derived_standard'?' · standard rules inferred from league settings':'';
    const note=panel.forecast_vintage?String(panel.forecast_vintage).replaceAll('_',' '):'unavailable';
    return '<details class="fi-window"'+(expanded?' open':'')+'><summary><span>'+(baseline?'Pre-trade franchise outlook':'Franchise outlook')+'</span><strong>'+
      escape(race[team.race]||race.unavailable)+'</strong></summary><div class="fi-content"><div><h4>Current-season race</h4>'+
      '<dl>'+[['Playoffs',team.playoff_probability],['Championship',team.title_probability],['Regular-season first',team.first_place_probability]].map(
        ([label,p])=>'<div><dt>'+label+'</dt><dd>'+percent(p)+'</dd></div>').join('')+'</dl><p>'+
      (Number.isFinite(team.simulation_count)?points(team.simulation_count)+' simulated seasons':'Simulation unavailable')+escape(rule)+'</p></div>'+
      '<div><h4>Fixed-roster starting points</h4>'+(bars?'<ol>'+bars+'</ol>':'<p>Annual lineup estimates unavailable for this edition.</p>')+
      '<p>Best eligible lineup for each full season. Current-year source: '+escape(note)+'. Picks and future moves are excluded.</p></div></div>'+
      (strengths?'<div class="fi-rooms"><h4>Current starter strength by position</h4><ul>'+strengths+'</ul></div>':'')+
      (options.length?'<div class="fi-questions"><h4>Questions to investigate</h4><ul>'+options.map(q=>'<li>'+q+'</li>').join('')+'</ul></div>':'')+
      '<footer>'+escape(team.confirmed_rights)+' confirmed draft rights · '+(team.declared_posture?'Declared owner intent: '+escape(team.declared_posture):
        'No declared owner intent in this edition')+' · As of '+escape(panel.as_of.slice(0,10))+'</footer></details>';
  }
  class FranchiseAssessment extends HTMLElement {
    async connectedCallback() {
      if(!window.fsfflStudioEnabled)return;
      const c=state.context, key=scope(c);
      const missing='This edition has no published franchise outlook.';
      if(!(c?.league_id && c.team_id && c.state_id && c.publication_generation_id)){
        this.textContent=missing;return;
      }
      if((this.dataset.sourceState && this.dataset.sourceState!==c.state_id) ||
         (this.dataset.generation && this.dataset.generation!==c.publication_generation_id)){
        this.textContent='The decision uses a different franchise edition.';return;
      }
      try {
        const panel=await read(c,key);
        if(!this.isConnected || scope(state.context)!==key)return;
        const team=panel.status==='ready' && panel.league_id===c.league_id && panel.league_state_id===c.state_id &&
          panel.publication_generation_id===c.publication_generation_id &&
          panel.teams?.find(row=>row.team_id===(this.dataset.team||c.team_id));
        if(team)this.innerHTML=render(team,panel,this.hasAttribute('expanded'),this.hasAttribute('data-source-state'));
        else this.textContent=missing;
      } catch {
        if(this.isConnected && scope(state.context)===key)this.textContent='Franchise outlook could not be loaded.';
      }
    }
  }
  customElements.define('fsffl-franchise-assessment',FranchiseAssessment);
})();
