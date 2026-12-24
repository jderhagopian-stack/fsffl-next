// The query string provides a reversible beta opt-in across existing shell routes.
window.fsfflStudioEnabled = new URLSearchParams(location.search).get('experience') === '2';
if(window.fsfflStudioEnabled)document.documentElement.classList.add('fsffl-experience');
(() => {
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = value => Number.isFinite(value) ? value.toLocaleString(undefined,{maximumFractionDigits:1}) : 'Unavailable';
  const exhibits = {age:'The Age of Your Points', standings:'The Alternate Standings', anatomy:'Franchise Anatomy',
    exposure:'Production Concentration', positions:'Positional Power Map', market:'Where the Market Disagrees', picks:'Draft Capital Calendar', ...window.fsfflStudioHistory.titles};
  window.fsfflRequestLeagueId = function(current) {
    if (document.querySelector('.league-connect-dialog')) return Promise.resolve(null);
    const dialog = document.createElement('dialog');
    dialog.className = 'league-connect-dialog';
    dialog.setAttribute('aria-labelledby','connect-dialog-heading');
    dialog.innerHTML = '<form method="dialog"><h2 id="connect-dialog-heading">Connect a Sleeper league</h2>'+
      '<p></p><label>League ID<input name="league" inputmode="numeric" autocomplete="off" required></label>'+
      '<div><button class="secondary-button" type="button" value="cancel">Cancel</button>'+
      '<button class="primary-button" type="submit" value="connect">Connect</button></div></form>';
    dialog.querySelector('p').textContent = current ? 'Current league: '+current : 'Use the league ID from Sleeper settings.';
    dialog.querySelector('button[value=cancel]').onclick = () => dialog.close('cancel');
    document.body.appendChild(dialog);
    return new Promise(resolve => {
      dialog.addEventListener('close', () => {
        const value = dialog.returnValue === 'connect' ? dialog.querySelector('input').value.trim() : null;
        dialog.remove();
        resolve(value);
      }, {once:true});
      dialog.showModal();
      dialog.querySelector('input').focus();
    });
  };
  function installMobileTeamSwitcher() {
    const controls = document.querySelector('.topbar .context-controls');
    const team = document.getElementById('team-select');
    if (!window.fsfflStudioEnabled || !controls || !team) return;
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'scope-switch';
    controls.id = 'experience-scope-controls';
    trigger.setAttribute('aria-controls', controls.id);
    controls.before(trigger);
    function sync() {
      const name = team.selectedOptions[0]?.textContent || 'Select team';
      trigger.textContent = name;
      trigger.setAttribute('aria-label', 'Change league or managed team. Current team: ' + name);
    }
    function setOpen(open) {
      trigger.setAttribute('aria-expanded', String(open));
      controls.classList.toggle('scope-open', open);
    }
    trigger.addEventListener('click', () => setOpen(trigger.getAttribute('aria-expanded') !== 'true'));
    document.addEventListener('click', event => {
      if (!controls.contains(event.target) && !trigger.contains(event.target)) setOpen(false);
    });
    controls.addEventListener('change', sync);
    controls.addEventListener('keydown', event => {
      if (event.key === 'Escape') { setOpen(false); trigger.focus(); }
    });
    new MutationObserver(sync).observe(team, {childList:true, subtree:true, attributes:true});
    sync();
    setOpen(false);
  }
  installMobileTeamSwitcher();
  function production(team) {
    const rows = team.lineup?.starters || [];
    if (!rows.length || rows.some(p => !Number.isFinite(p.points) || p.points < 0)) return null;
    const total = rows.reduce((sum,p) => sum+p.points,0);
    return total > 0 ? {rows,total} : null;
  }
  function value(team,key,data,through) {
    if(['expectedWins','playoffOdds','titleOdds','byeOdds','firstPlaceOdds','remainingWins','winsSpread'].includes(key))return team.outlook?.[key];
    if (['rosterAge','starterAge','pointsAge'].includes(key)) return team.lineup?.[key];
    if(key==='ageGap')return Number.isFinite(team.lineup?.pointsAge)&&Number.isFinite(team.lineup?.rosterAge)?team.lineup.pointsAge-team.lineup.rosterAge:null;
    if(key==='firsts'){
      const rights=data.picks.filter(p=>p.round===1);
      return rights.length&&rights.every(p=>p.confirmed&&p.owner)?rights.filter(p=>p.owner===team.id).length:null;
    }
    if (['share','topThree','starterPoints'].includes(key)) {
      const cohort = production(team);
      if(key==='starterPoints')return cohort?.total;
      if(key==='topThree')return cohort?.rows.length>=3?100*[...cohort.rows].sort((a,b)=>b.points-a.points).slice(0,3).reduce((n,p)=>n+p.points,0)/cohort.total:null;
      return cohort ? Math.max(...cohort.rows.map(p=>p.points))*100/cohort.total : null;
    }
    const weeks = team.weeks.filter(w=>w.week<=through);
    if (!weeks.length || data.teams.length < 2) return null;
    const wins=weeks.reduce((sum,w)=>sum+(w.result==='W'?1:w.result==='T'?.5:0),0);
    const allPlay=weeks.reduce((sum,w)=>sum+w.credit,0)/(data.teams.length-1);
    if(key==='wins')return wins;
    if(key==='allPlay')return allPlay;
    if(key==='scheduleGap')return wins-allPlay;
    if(weeks.every(w=>Number.isFinite(w.points))){
      const scores=weeks.map(w=>w.points);
      const sum=scores.reduce((n,v)=>n+v,0);
      if(key==='pointsFor')return sum;
      if(key==='perGame')return sum/weeks.length;
      if(key==='floor')return Math.min(...scores);
      if(key==='ceiling')return Math.max(...scores);
    }
    return null;
  }
  function bars(rows,unit,ceiling) {
    const max = ceiling ?? Math.max(0,...rows.map(r=>Number.isFinite(r[1]) ? r[1] : 0));
    return '<dl class="studio-bars">'+rows.map(([label,n])=>'<div><dt>'+esc(label)+'</dt><dd><strong>'+esc(num(n))+(Number.isFinite(n)?' '+esc(unit):'')+'</strong><span aria-hidden="true"><i style="width:'+(max && Number.isFinite(n)?100*n/max:0)+'%"></i></span></dd></div>').join('')+'</dl>';
  }
  window.fsfflLineupBrief = view => {
    if(view.current_lineup_complete===false)return '<p>Starter contributions unavailable · incomplete published lineup.</p>';
    const starters=(view.players||[]).filter(p=>p.projected_starter).map(p=>({
      id:p.player_id,name:p.full_name,position:p.position,points:p.season_fantasy_points_projection,age:p.age_years
    }));
    const cohort=production({lineup:{starters}});
    if(!cohort || starters.some(p=>!p.position))return '';
    const totals=new Map();
    starters.forEach(p=>totals.set(p.position,(totals.get(p.position)||0)+p.points));
    const rooms=[...totals.entries()].sort((a,b)=>b[1]-a[1]);
    const share=points=>100*points/cohort.total;
    const positionClass=position=>['QB','RB','WR','TE'].includes(position)?position:'other';
    const headline=rooms.length>1 && rooms[0][1]===rooms[1][1]?'Where your points come from':
      rooms[0][0]+' supplies '+num(share(rooms[0][1]))+'% of your starting points';
    if(window.fsfflStudioEnabled){
      const concentration=window.fsfflStudioLibrary.productionConcentration(starters);
      const segments=rooms.map(([position,points])=>'<i class="ed-share pos-'+positionClass(position)+'" style="width:'+share(points)+'%"></i>').join('');
      const keys=rooms.map(([position,points])=>'<button type="button" data-ed-anatomy="'+esc(position)+'"><i class="ed-share pos-'+positionClass(position)+'"></i>'+
        '<b>'+esc(position)+'</b><span>'+num(share(points))+'%</span></button>').join('');
      return '<section class="lineup-brief ed-contribution"><p class="figure-unit">Projected starter contribution</p><h3>'+esc(headline)+'</h3>'+
        (concentration?'<p>'+esc(concentration.text)+'</p>':'')+'<div class="ed-production-strip" aria-hidden="true">'+segments+'</div><div class="ed-share-key">'+keys+'</div>'+
        '<small>'+cohort.rows.length+' starters · '+num(cohort.total)+' season points'+(view.current_lineup_note?' · '+esc(view.current_lineup_note):'')+'</small></section>';
    }
    return '<section class="lineup-brief"><p class="figure-unit">Projected starters · Season points</p><h3>'+esc(headline)+'</h3>'+
      '<div class="production-band" aria-hidden="true">'+rooms.map(([pos,total])=>'<i class="pos-'+positionClass(pos)+'" style="width:'+share(total)+'%"></i>').join('')+'</div>'+
      '<div class="production-key">'+rooms.map(([pos,total])=>'<span><i class="pos-'+positionClass(pos)+'"></i>'+esc(pos)+' <b>'+num(share(total))+'%</b></span>').join('')+'</div>'+
      '<details><summary>See the starters</summary><div class="studio">'+anatomy({id:view.team_id,name:view.display_name,lineup:{starters,positions:rosterRooms(view.players)}})+'</div></details></section>';
  };
  function franchiseAnatomyTeam(view) {
    return {id:view.team_id,name:view.display_name,lineup:{seasonNote:view.current_lineup_note,positions:rosterRooms(view.players||[]),starters:(view.current_lineup_complete===false?[]:view.players||[]).filter(p=>p.projected_starter).map(p=>({
      id:p.player_id,name:p.full_name,position:p.position,points:p.season_fantasy_points_projection,age:p.age_years
    }))}};
  }
  window.fsfflFranchiseAnatomy = (view,{inFranchise=false}={}) => {
    return '<section class="studio mf-anatomy">'+(inFranchise?'<header class="nx-anatomy-head"><small>Projected points · starting lineup</small><h2>Where your points come from</h2></header>':'<h3>Franchise Anatomy</h3>')+anatomy(franchiseAnatomyTeam(view),{inFranchise})+'</section>';
  };
  window.fsfflStudioFranchise = (view,{inFranchise=false}={}) => {
    const roster=view.players || [], starters=roster.filter(p=>p.projected_starter);
    const rows=[
      ['Roster',roster.length>0 && view.known_age_count===roster.length ? view.roster_average_age : null],
      ['Projected starters',starters.length>0 && view.known_starter_age_count===starters.length ? view.starter_average_age : null]
    ];
    if(window.fsfflStudioEnabled)rows.push(['Age of projected points',view.projected_points_age]);
    return (inFranchise?'<section class="studio nx-age-card"><header class="nx-anatomy-head"><small>Roster and production · years</small><h2>Age of Your Points</h2></header><section>':'<section class="studio"><header><p>Franchise HQ</p><h2>How old is your starting lineup?</h2></header><section>')+
      bars(rows,inFranchise?'yr':'years',inFranchise?Math.max(35,...rows.map(([,n])=>Number.isFinite(n)?n:0)):undefined)+'<button data-open-studio>Explore Analytics Studio</button></section></section>'+
      (inFranchise?franchiseAnatomyEvidence(franchiseAnatomyTeam(view)):'');
  };
  function table(headers,rows) {
    return '<div class="studio-table"><table><thead><tr>'+headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+
      rows.map(r=>'<tr>'+r.map(c=>'<td>'+esc(c)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  }
  function option(id,label,selected) {return '<option value="'+esc(id)+'"'+(id===selected?' selected':'')+'>'+esc(label)+'</option>';}
  function select(key,label,items,current) {
    return '<label>'+esc(label)+'<select data-choice="'+key+'">'+items.map(([id,name])=>option(id,name,current)).join('')+'</select></label>';
  }
  function playerList(team,cohort) {
    return '<ul class="studio-players">'+[...cohort.rows].sort((a,b)=>b.points-a.points).map(p=>
      '<li><button data-player-intelligence-id="'+esc(p.id)+'" data-pi-owner-team-id="'+esc(team.id)+'">'+esc(p.name)+'</button><span>'+
      esc(p.position)+' · '+num(p.points)+' pts · '+num(100*p.points/cohort.total)+'%</span></li>').join('')+'</ul>';
  }
  function positionTotals(cohort){
    const groups=new Map();
    for(const player of cohort.rows)groups.set(player.position,(groups.get(player.position)||0)+player.points);
    return groups;
  }
  function lineupTiles(team,cohort,groups,{inFranchise=false}={}) {
    const positive=[...groups].filter(([,points])=>points>0);
    const totalReading=cohort.rows.length+' projected starters · '+num(cohort.total)+' full-season points'+(team.lineup?.seasonNote?' · '+team.lineup.seasonNote:'');
    const controls=positive.map(([position,points])=>{
      const contributors=cohort.rows.filter(row=>row.position===position);
      const leader=contributors.reduce((best,p)=>p.points>best.points?p:best);
      const leadShare=num(100*leader.points/points);
      const reading=contributors.length+' projected starter'+(contributors.length===1?'':'s')+' · '+num(points)+' points · '+num(100*points/cohort.total)+'% of lineup production. '+leader.name+' supplies '+leadShare+'% of this position’s points.';
      return '<option value="'+esc(position)+'" data-reading="'+esc(reading)+'">'+esc(position)+' · '+num(100*points/cohort.total)+'% of points</option>';
    }).join('');
    const lineupControl='<label>'+(inFranchise?'Zoom':'Position group')+'<select data-anatomy-focus><option value="" data-reading="'+esc(totalReading)+'">All starters</option>'+controls+'</select></label>'+
      '<p class="ed-anatomy-reading" aria-live="polite">'+esc(totalReading)+'</p>';
    const legend=inFranchise?'<div class="nx-room-legend" aria-hidden="true">'+positive.map(([pos,n])=>'<span style="width:'+100*n/cohort.total+'%">'+esc(pos)+'</span>').join('')+'</div>':'';
    return '<div class="anatomy-canvas'+(inFranchise?' nx-reference-anatomy':'')+'">'+(inFranchise?legend:lineupControl)+
      '<div class="studio-treemap" aria-label="Projected full-season points grouped by position and starter">'+positive.map(([pos,n])=>{
        const tiles=cohort.rows.filter(p=>p.position===pos && p.points>0).map(p=>
          '<button type="button" data-player-intelligence-id="'+esc(p.id)+'" data-pi-owner-team-id="'+esc(team.id)+
          '" style="height:'+100*p.points/n+'%" aria-label="'+esc(p.name)+' · '+num(p.points)+' points · '+num(100*p.points/cohort.total)+'% of starting points">'+
          '<span>'+esc(inFranchise?(String(p.name??'').trim().split(/\s+/).filter(part=>!/^(Jr\.?|Sr\.?|II|III|IV)$/i.test(part)).at(-1)||p.name):p.name)+'</span><small>'+
          num(100*p.points/cohort.total)+'%'+(inFranchise?'':' · '+num(p.points)+' pts')+'</small></button>').join('');
        return '<div data-anatomy-room="'+esc(pos)+'" style="width:'+100*n/cohort.total+'%">'+tiles+'</div>';
      }).join('')+'</div>'+(inFranchise?'<div class="nx-anatomy-controls">'+lineupControl+'</div>':'')+'</div>';
  }
  document.addEventListener('change',event=>{
    if(!event.target.matches('[data-anatomy-focus]'))return;
    const canvas=event.target.closest('.anatomy-canvas');
    canvas.querySelector('.ed-anatomy-reading').textContent=event.target.selectedOptions[0].dataset.reading;
    const legend=canvas.querySelector('.nx-room-legend');
    if(legend)legend.hidden=Boolean(event.target.value);
    const reveal=canvas.closest('.mf-anatomy')?.querySelector('.nx-pos-read');
    if(reveal){
      const selected=event.target.value||reveal.dataset.initial;
      reveal.querySelectorAll('[data-nx-position]').forEach(panel=>panel.hidden=panel.dataset.nxPosition!==selected);
    }
    for(const room of canvas.querySelectorAll('[data-anatomy-room]')){
      room.hidden=Boolean(event.target.value && room.dataset.anatomyRoom!==event.target.value);
      room.classList.toggle('solo',room.dataset.anatomyRoom===event.target.value);
    }
  });
  function rosterRooms(players){
    const counts={};
    for(const p of players)counts[p.position]=(counts[p.position]||0)+1;
    return counts;
  }

  function anatomyAgeBands(cohort) {
    return cohort.rows.every(p=>Number.isFinite(p.age))?['Under 25','25–28','29 and over'].map((label,i)=>[label,
      100*cohort.rows.filter(p=>(p.age<25?0:p.age<29?1:2)===i).reduce((n,p)=>n+p.points,0)/cohort.total]):[];
  }
  function anatomyDepth(team,cohort,groups) {
    const positions=team.lineup?.positions||{};
    return Object.keys(positions).length?table(['Position','Rostered','Projected starters','Projected points'],
      Object.entries(positions).map(([pos,n])=>[pos,n,cohort.rows.filter(p=>p.position===pos).length,num(groups.get(pos)||0)])):'';
  }
  function anatomyDrill(team,cohort,groups) {
    const order=['QB','RB','WR','TE','K','DEF','DST'];
    const rank=pos=>order.includes(pos)?order.indexOf(pos):order.length;
    const positions=Object.entries(team.lineup?.positions||{}).sort(([a],[b])=>rank(a)-rank(b)||a.localeCompare(b));
    const band=pos=>'<span class="nx-evidence-pos pos-'+(['QB','RB','WR','TE'].includes(pos)?pos.toLowerCase():'other')+'">'+esc(pos)+'</span>';
    const header=(name,short=name)=>'<th scope="col"'+(short!==name?' aria-label="'+esc(name)+'"':'')+'>'+esc(short)+'</th>';
    const table=(className,label,head,body)=>'<table class="nx-evidence-table '+className+'" aria-label="'+label+
      '"><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table>';
    const depth=positions.length?'<details><summary>Roster depth by position</summary>'+
      table('nx-depth-ledger','Roster depth by position',header('Position','Pos')+header('Rostered')+
        header('Projected starters','Starters')+header('Projected points','Proj. pts'),
        positions.map(([pos,n])=>'<tr><th scope="row">'+band(pos)+'</th><td>'+num(n)+'</td><td>'+
          cohort.rows.filter(p=>p.position===pos).length+'</td><td>'+num(groups.get(pos)??0)+'</td></tr>').join(''))+'</details>':'';
    const ranked=[...cohort.rows].sort((a,b)=>b.points-a.points||String(a.name??'').localeCompare(String(b.name??'')));
    return depth+'<details><summary>Inspect starter contributions</summary>'+
      table('nx-starter-ledger','Individual projected starter contributions',
        header('Starter')+header('Projected points','Proj. pts')+header('Share of starter points','Share'),
        ranked.map(p=>'<tr><th scope="row"><button type="button" data-player-intelligence-id="'+esc(p.id)+
          '" data-pi-owner-team-id="'+esc(team.id)+'">'+band(p.position)+'<span>'+esc(p.name)+'</span></button></th><td>'+
          num(p.points)+'</td><td>'+num(100*p.points/cohort.total)+'%</td></tr>').join(''))+'</details>';
  }
  function franchiseAnatomyEvidence(team){
    const cohort=production(team);
    if(!cohort)return '';
    const bands=anatomyAgeBands(cohort);
    return '<section class="studio nx-anatomy-evidence"><header class="nx-anatomy-head"><small>Starting lineup · projected points</small><h2>Production by Age Band</h2></header>'+
      (bands.length?bars(bands,'%',100):'<p>Age bands require a known age for every projected starter.</p>')+
      anatomyDrill(team,cohort,positionTotals(cohort))+'</section>';
  }
  function anatomy(team,{inFranchise=false}={}) {
    const cohort = production(team);
    if (!cohort) return '<p>A complete projected lineup with nonnegative season points and a positive total is needed to show shares.</p>';
    const groups = positionTotals(cohort);
    const sorted=[...cohort.rows].sort((a,b)=>b.points-a.points);
    const top=sorted.slice(0,3).reduce((n,p)=>n+p.points,0);
    const bands=inFranchise?[]:anatomyAgeBands(cohort);
    const roomOrder=[...groups].filter(([,pts])=>pts>0).sort((a,b)=>b[1]-a[1]);
    const contribution=inFranchise&&roomOrder.length?'<section class="nx-pos-read" data-initial="'+esc(roomOrder[0][0])+'">'+roomOrder.map(([pos,pts],idx)=>{
      const names=cohort.rows.filter(p=>p.position===pos&&p.points>0).sort((a,b)=>b.points-a.points);
      const lines=names.map(p=>[p.name,100*p.points/cohort.total]);
      return '<div data-nx-position="'+esc(pos)+'"'+(idx?' hidden':'')+'><small>Position zoom · '+num(100*pts/cohort.total)+'% of starter points</small>'+
        '<h3>'+esc(pos)+' contribution</h3>'+bars(lines,'%')+'</div>';
    }).join('')+'</section>':'';
    const concentration=sorted.length>=3?inFranchise?'<p class="nx-concentration-line"><strong>'+num(100*top/cohort.total)+'%</strong> from '+sorted.slice(0,3).map(p=>esc(p.name)).join(', ')+'</p>':
      '<div class="anatomy-concentration"><b>'+num(100*top/cohort.total)+'%</b><span>of starter points come from '+sorted.slice(0,3).map(p=>esc(p.name)).join(', ')+'</span></div>':'';
    const mix=inFranchise?'':anatomyDepth(team,cohort,groups);
    return lineupTiles(team,cohort,groups,{inFranchise})+concentration+contribution+
      (inFranchise?'':(bands.length?'<section class="nx-anatomy-age"><h3>Which ages supply the points?</h3>'+bars(bands,'%')+'</section>':'')+
         (mix?'<details><summary>Roster depth by position</summary>'+mix+'</details>':'')+
         bars([...groups],'pts')+'<details><summary>Inspect starter contributions</summary>'+playerList(team,cohort)+'</details>');
  }
  function comparisons(data,key,through) {
    return data.teams.map(t=>[t.name,value(t,key,data,through)]).sort((a,b)=>(b[1]??-Infinity)-(a[1]??-Infinity));
  }
  function coverage(data,through) {
    const available=data.weeks.filter(w=>w<=through), missing=data.missingWeeks.filter(w=>w<=through);
    return '<p>Regular season through Week '+through+' · '+available.length+' complete slates · ties count as half a win.'+
      (missing.length?' Missing weeks: '+missing.join(', ')+'. Comparisons use covered weeks only.':'')+'</p>';
  }
  function exhibit(data,team,id,through) {
    switch(id) {
      case 'age': return '<p>'+esc(team.name)+' · Full roster and projected starting lineup · years</p>'+
        bars(['rosterAge','starterAge','pointsAge'].map(k=>[data.metrics[k].label,team.lineup?.[k]]),'yr')+
        '<details><summary>How the ages compare</summary><p>Each rostered player counts once in roster age. Starter age uses the projected lineup. Production age weights those starters by their full-season projected points.</p></details>';
      case 'standings': {
        const rows=data.teams.map(t=>[t.name,value(t,'wins',data,through),value(t,'allPlay',data,through)]);
        rows.sort((a,b)=>(b[2]??-1)-(a[2]??-1));
        return coverage(data,through)+scatter(rows,'Head-to-head wins','All-play wins')+
          table(['Franchise','H2H wins','All-play wins'],rows.map(([name,h2h,all])=>[name,num(h2h),num(all)]));
      }
      case 'anatomy': return anatomy(team);
      case 'exposure': return '<p>Largest individual share of a team’s projected starting points over the full NFL season.</p>'+bars(comparisons(data,'share',through),'%');
      case 'picks': {
        const rows=data.picks.filter(p=>p.owner===team.id).sort((a,b)=>a.year-b.year||a.round-b.round);
        const names=new Map(data.teams.map(t=>[t.id,t.name]));
        if(!rows.length)return '<p>No draft rights are recorded as held by '+esc(team.name)+'.</p>';
        const years=[...new Set(rows.map(p=>p.year))], rounds=[...new Set(rows.map(p=>p.round))].sort((a,b)=>a-b);
        const classes=years.map(year=>'<tr><th scope="row">'+esc(year)+'</th>'+rounds.map(round=>{
          const rights=rows.filter(p=>p.year===year && p.round===round);
          if(!rights.length)return '<td>0</td>';
          return '<td><details><summary aria-label="'+esc(year+' round '+round+' · '+rights.length+' recorded rights')+'">'+rights.length+'</summary><ul>'+
            rights.map(p=>'<li>'+esc(names.get(p.origin)||'Unknown origin')+' · '+(p.confirmed?'Recorded window':'Unconfirmed window')+'</li>').join('')+'</ul></details></td>';
        }).join('')+'</tr>').join('');
        return '<p>Draft rights held by '+esc(team.name)+'. Each cell counts recorded rights. Open a count for its original franchises and draft windows.</p>'+
          '<div class="studio-table"><table class="studio-calendar"><thead><tr><th scope="col">Class</th>'+rounds.map(r=>'<th scope="col">Round '+esc(r)+'</th>').join('')+
          '</tr></thead><tbody>'+classes+'</tbody></table></div><p>'+data.picks.filter(p=>!p.owner).length+' league rights have unresolved ownership.</p>';

      }
    }
  }
  function axisNames(horizontal,vertical){
    return '<text x="172" y="208" text-anchor="middle" font-size="10">'+esc(horizontal)+'</text>'+
      '<text transform="translate(11 90) rotate(-90)" text-anchor="middle" font-size="10">'+esc(vertical)+'</text>';
  }
  function scatter(rows,xLabel,yLabel,subject='franchises',equality=true,overlay=false) {
    const points=rows.filter(([,x,y])=>Number.isFinite(x)&&Number.isFinite(y));
    if(!points.length)return '<p>No matched '+esc(subject)+' at this cutoff.</p>';
    const domain=values=>{
      const lo=Math.min(...values),hi=Math.max(...values),pad=hi===lo?Math.max(1,Math.abs(lo)*.05):(hi-lo)*.08;
      return [lo>=0?Math.max(0,lo-pad):lo-pad,hi+pad];
    };
    const [xmin,xmax]=domain(equality?points.flatMap(r=>r.slice(1)):points.map(r=>r[1]));
    const [ymin,ymax]=equality?[xmin,xmax]:domain(points.map(r=>r[2]));
    const x=n=>45+244*(n-xmin)/(xmax-xmin),y=n=>174-147*(n-ymin)/(ymax-ymin);
    const median=ns=>{ns.sort((a,b)=>a-b);return (ns[Math.floor((ns.length-1)/2)]+ns[Math.floor(ns.length/2)])/2;};
    const guides=overlay&&points.length>=3?`<path d="M${x(median(points.map(r=>r[1])))} 27V174 M45 ${y(median(points.map(r=>r[2])))}H289" stroke="#ad5d20" fill="none" stroke-dasharray="2 3"/>`:'';
    return '<figure class="studio-scatter"><figcaption>'+esc(yLabel)+' by '+esc(xLabel)+'</figcaption>'+
      '<svg viewBox="0 0 320 216" role="img" aria-label="'+esc(yLabel+' by '+xLabel)+'">'+
      '<path class="scatter-grid" d="M45 63H289 M45 100H289 M45 137H289 M106 27V174 M167 27V174 M228 27V174"/><path d="M44 24V174H294" fill="none" stroke="#52657b"/>'+(equality?'<path d="M45 174L289 27" stroke="#92a4bd" stroke-dasharray="4 4"/>':'')+
      '<text x="44" y="191">'+num(xmin)+'</text><text x="40" y="174" text-anchor="end">'+num(ymin)+'</text><text x="40" y="27" text-anchor="end">'+num(ymax)+'</text><text x="292" y="191" text-anchor="end">'+num(xmax)+'</text><text x="167" y="191" text-anchor="middle">'+num((xmin+xmax)/2)+'</text><text x="40" y="103" text-anchor="end">'+num((ymin+ymax)/2)+'</text>'+axisNames(xLabel,yLabel)+guides+
      points.map(([name,a,b],index)=>'<circle data-scatter-point="'+index+'" r="4" cx="'+x(a)+'" cy="'+y(b)+'" fill="#225bd5"><title>'+esc(name)+' · '+num(a)+' / '+num(b)+'</title></circle>').join('')+
      '</svg><label>Inspect '+esc(subject)+'<select data-scatter-select><option value="">Choose one</option>'+
      points.map(([name,a,b],index)=>'<option value="'+index+'" data-reading="'+esc(name+' · '+xLabel+' '+num(a)+' · '+yLabel+' '+num(b))+'">'+esc(name)+' · '+num(a)+' / '+num(b)+'</option>').join('')+
      '</select></label><output class="scatter-reading" aria-live="polite"></output><small>'+(equality?'Dashed line: equal values. ':'Independent axis scales. ')+(guides?'Copper lines show the matched cohort medians. ':'')+points.length+' of '+rows.length+' '+esc(subject)+' have both measures.</small></figure>';
  }
  function distribution(rows,label){
    const seen=rows.filter(r=>Number.isFinite(r[1])).sort((a,b)=>a[1]-b[1]);
    if(!seen.length)return '<p>No observations with this measure.</p>';
    const low=seen[0][1],high=seen.at(-1)[1],count=high===low?1:Math.min(12,Math.ceil(Math.sqrt(seen.length)));
    const width=(high-low)/count,bins=Array.from({length:count},()=>[]);
    for(const row of seen)bins[width?Math.min(count-1,Math.floor((row[1]-low)/width)):0].push(row);
    const max=Math.max(...bins.map(b=>b.length)),step=246/count;
    return '<figure class="studio-scatter distribution-chart"><figcaption>'+esc(label)+' · frequency</figcaption>'+
      '<svg viewBox="0 0 320 216" role="img" aria-label="Distribution of '+esc(label)+'">'+
      bins.map((bin,i)=>`<rect x="${45+step*i}" y="${170-134*bin.length/max}" width="${step-2}" height="${134*bin.length/max}" fill="#11775c"><title>${bin.length} observations</title></rect>`).join('')+
      '<path d="M44 30V170H292" stroke="#455e72" fill="none"/><text x="38" y="39" text-anchor="end">'+max+'</text><text x="44" y="188">'+num(low)+'</text><text x="291" y="188" text-anchor="end">'+num(high)+'</text>'+
      axisNames(label,'Observations')+'</svg><small>'+seen.length+' of '+rows.length+' observations covered · equal-width intervals</small>'+
      '<details><summary>Inspect intervals</summary>'+bins.map((bin,i)=>'<details><summary>'+num(low+i*width)+' to '+num(low+(i+1)*width)+' · '+bin.length+'</summary>'+
      table(['Observation',label],bin.map(([name,n])=>[name,num(n)]))+'</details>').join('')+'</details></figure>';
  }
  function trend(rows,label,measure=label){
    if(!rows.some(([,v])=>Number.isFinite(v)))return '<p>No complete week has this measure.</p>';
    const max=Math.max(1,...rows.map(([,v])=>v??0));
    const x=week=>36+245*(week-1)/Math.max(1,rows.length-1);
    const y=v=>155-130*v/max;
    let path='', previous=false;
    const marks=rows.map(([week,v])=>{
      if(!Number.isFinite(v)){previous=false;return '';}
      path+=(previous?'L':'M')+x(week)+' '+y(v)+' ';
      previous=true;
      return '<circle r="3" cx="'+x(week)+'" cy="'+y(v)+'"><title>Week '+week+' · '+num(v)+'</title></circle>';
    }).join('');
    return '<figure class="studio-scatter"><figcaption>'+esc(label)+'</figcaption><svg viewBox="0 0 320 216" role="img" aria-label="'+esc(measure+' by week')+'">'+
      '<path d="M36 23V155H282" fill="none" stroke="#52657b"/><path d="'+path+'" fill="none" stroke="#225bd5" stroke-width="2"/><g fill="#225bd5">'+marks+
      '</g><text x="35" y="26" text-anchor="end">'+num(max)+'</text><text x="32" y="155" text-anchor="end">0</text><text x="27" y="177">W1</text>'+
      (rows.length>1?'<text x="270" y="177">W'+rows.length+'</text>':'')+axisNames('Regular-season week',measure)+'</svg></figure>';
  }
  function positionMap(data,team){
    if(!data.slots.length)return '<p>Current slot evidence is unavailable for this publication.</p>';
    const slots=[...new Set(data.slots.map(r=>r.slot))];
    const mapped=new Map(data.slots.map(r=>[JSON.stringify([r.team_id,r.slot]),r]));
    return '<p>Current projected starting slots. An index of 100 is league average. Select a rank for its index and coverage.</p>'+
      '<div class="studio-table"><table class="studio-power"><thead><tr><th scope="col">Franchise</th>'+slots.map(slot=>'<th scope="col">'+esc(slot)+'</th>').join('')+
      '</tr></thead><tbody>'+data.teams.map(t=>'<tr'+(t.id===team?' class="studio-selected"':'')+'><th scope="row">'+esc(t.name)+'</th>'+slots.map(slot=>{
        const row=mapped.get(JSON.stringify([t.id,slot]));
        if(!row)return '<td>Unavailable</td>';
        const rank=row.status==='ready'?row.league_rank:null, count=row.team_count;
        const shade=Number.isFinite(rank)&&count>1?Math.round(88-24*(count-rank)/(count-1)):96;
        return '<td><details><summary style="background:hsl(214 65% '+shade+'%)" aria-label="'+esc(t.name+' · '+slot+' · '+(rank?'rank '+rank:'unavailable'))+'">'+
          (rank?'#'+rank:'—')+'</summary><p>'+esc(row.reason||('Index '+num(row.strength_index)+' · '+num(count)+' teams'))+'</p></details></td>';
      }).join('')+'</tr>').join('')+'</tbody></table></div>';
  }
  function download(name,blob){
    const url=URL.createObjectURL(blob);
    const a=document.createElement('a');a.href=url;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function exportGraphic(title,basis,labels,rows,encoding,equality=true,overlay=false) {
    const caption=[];
    for(const word of basis.split(' ')){
      const last=caption.length-1;
      if(last<0 || caption[last].length+word.length>82)caption.push(word);
      else caption[last]+=' '+word;
    }
    const chartY=115+18*caption.length, width=780, rowHeight=31;
    const isPlot=['Scatter','Trend','Distribution'].includes(encoding);
    const displayed=isPlot?[]:rows.slice(0,12);
    const height=chartY+(isPlot?370:35+rowHeight*displayed.length)+48;
    const text=(x,y,label,size=15)=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'">'+esc(label)+'</text>';
    let content='<rect width="780" height="8" fill="#007353"/>'+text(30,37,'FSFFL NEXT  /  ANALYTICS STUDIO',14)+text(30,77,title,28)+
      caption.map((line,i)=>text(30,102+18*i,line,14)).join('');
    let note;
    if(isPlot){
      const figure=encoding==='Trend'?trend(rows,labels[1]):encoding==='Distribution'?distribution(rows,labels[1]):scatter(rows,labels[1],labels[2],'observations',equality,overlay);
      const plot=figure.match(/<svg([^>]*)>([\s\S]*?)<\/svg>/);
      if(plot){
        const view=plot[1].match(/viewBox="([^"]+)"/)?.[1]||'0 0 320 216';
        content+='<svg x="80" y="'+chartY+'" width="620" height="360" viewBox="'+view+'">'+plot[2]+'</svg>';
      }else content+=text(30,chartY+75,'No covered observations at this cutoff.');
      const matched=rows.filter(row=>row.slice(1).every(Number.isFinite)).length;
      note=matched+' of '+rows.length+' observations covered'+(encoding==='Scatter'&&overlay&&matched>=3?' · copper lines mark cohort medians':'');
    }else{
      const max=Math.max(1,...rows.map(r=>Number.isFinite(r.at(-1))?Math.abs(r.at(-1)):0));
      const signed=rows.some(r=>r.at(-1)<0);
      content+=text(30,chartY,labels[0])+text(392,chartY,labels[1]);
      displayed.forEach(([name,v],i)=>{
        const y=chartY+rowHeight*(i+1);
        content+=text(30,y,String(name).length>38?String(name).slice(0,37)+'…':name)+text(392,y,num(v));
        if(encoding==='Bars'&&Number.isFinite(v)){
          const w=(signed?108:220)*Math.abs(v)/max,origin=signed?634:526;
          content+='<rect x="'+(v<0?origin-w:origin)+'" y="'+(y-12)+'" width="'+w+'" height="12" fill="'+(v<0?'#a34b2d':'#225bd5')+'"/>';
        }
      });
      note='Showing '+displayed.length+' of '+rows.length+' observations in the selected order';
    }
    content+=text(30,height-19,note,14);
    const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'" viewBox="0 0 '+width+' '+height+'"><title>'+esc(title)+'</title><desc>'+esc(basis+' · '+labels.join(' / '))+'</desc><rect width="100%" height="100%" fill="white"/><g font-family="sans-serif" fill="#0b1f44">'+content+'</g></svg>';
    download('fsffl-'+encoding.toLowerCase()+'-'+title.toLowerCase().replace(/[^a-z0-9]+/g,'-').slice(0,64)+'.svg',new Blob([svg],{type:'image/svg+xml'}));
  }
  function exportRows(headers,rows,filename='fsffl-studio.csv') {
    const cell=v=>{
      const text=String(v??'');
      const safe=typeof v==='string' && /^[\s]*[=+@-]/.test(text) ? "'"+text : text;
      return '"'+safe.replaceAll('"','""')+'"';
    };
    const csv=[headers,...rows].map(r=>r.map(cell).join(',')).join('\r\n');
    download(filename,new Blob([csv],{type:'text/csv;charset=utf-8'}));
  }
  let datasetRead;
  function publishedStudio(context){
    const {user_id,league_id,team_id,state_id}=context;
    const publication_generation_id=context.capability_readiness?.publication?.generation_id||context.publication_generation_id;
    const url='/api/analytics/studio?state_id='+encodeURIComponent(state_id);
    if(!user_id||!league_id||!team_id||!publication_generation_id)return api(url);
    const key=JSON.stringify([user_id,league_id,team_id,state_id,publication_generation_id]);
    if(datasetRead?.key===key&&Date.now()<datasetRead.expires)return datasetRead.request;
    const entry={key,expires:Date.now()+20000};
    entry.request=api(url).catch(error=>{
      if(datasetRead===entry)datasetRead=null;
      throw error;
    });
    datasetRead=entry;
    entry.request.then(data=>{
      if(datasetRead===entry&&(data.generation!==publication_generation_id||data.stateId!==state_id||data.leagueId!==league_id||
        !data.teams?.length||data.teams.some(team=>!team.lineup)))datasetRead=null;
    },()=>{});
    return entry.request;
  }
  window.fsfflWeeklyCover = async function(root,context) {
    if(!root || !context?.team_id || !context.state_id)return;
    const {state_id,league_id,team_id,user_id}=context;
    const generationOf=scope=>scope?.capability_readiness?.publication?.generation_id || scope?.publication_generation_id;
    const generation=generationOf(context);
    let data;
    try{data=await publishedStudio(context);}catch{return;}
    if(!root.isConnected || state.route!=='reports' || state.context?.user_id!==user_id ||
        state.context?.state_id!==state_id || state.context?.league_id!==league_id || state.context?.team_id!==team_id ||
        data?.stateId!==state_id || data.leagueId!==league_id || generationOf(state.context)!==generation ||
        (generation && data.generation!==generation) || !Array.isArray(data.missingWeeks) || data.missingWeeks.length)return;
    const team=data.teams.find(t=>t.id===team_id);
    const weeks=team?.weeks;
    if(!weeks?.length || weeks.length!==data.weeks.length || weeks.some(w=>!['W','L','T'].includes(w.result)))return;
    const leads=window.fsfflStudioLibrary.discoveries(data,value,data.cutoff);
    const change=window.fsfflStudioLibrary.scoringMovement(data,data.cutoff);
    const spread=leads.find(f=>f.key==='winsSpread');
    const finding=leads.find(f=>f.key==='scheduleGap');
    const desk=root.closest('.press-spread')?.querySelector('[data-weekly-discovery]');
    if(desk){
      const subject=finding?.team||team,series=subject.weeks||[];
      const peak=series.reduce((max,w)=>Math.max(max,w.points??0),0);
      const covered=series.length===data.weeks.length&&series.every((w,i)=>w.week===data.weeks[i]&&Number.isFinite(w.points)&&w.points>=0);
      desk.innerHTML=(finding?'<b>'+esc(subject.name)+'</b><p>'+num(Math.abs(finding.amount))+' '+(finding.amount>0?'more':'fewer')+' wins than all-play through Week '+esc(data.cutoff)+'.</p>':'')+
        (change?'<p>'+esc(change.text)+'</p>':'')+
        (spread?'<p><b>'+esc(spread.team.name)+'</b> has the widest simulated wins spread, '+num(spread.amount)+' wins (SD), against a league median of '+num(spread.median)+'.</p>':'')+
        (covered&&peak>0?'<figure class="weekly-ribbon"><figcaption>Weekly scoring · '+esc(subject.name)+'</figcaption><div aria-hidden="true">'+series.map(w=>'<i style="height:'+100*w.points/peak+'%"></i>').join('')+'</div>'+
          '<label>Week <select data-ribbon-week>'+series.map((w,i)=>'<option value="'+i+'">'+esc(w.week)+'</option>').join('')+'</select></label> <output aria-live="polite"></output></figure>':'');
      const select=desk.querySelector('[data-ribbon-week]');
      if(select){
        const columns=desk.querySelectorAll('.weekly-ribbon i'),reading=desk.querySelector('output');
        const inspect=()=>{
          const i=select.selectedIndex,w=series[i];
          columns.forEach((bar,j)=>bar.classList.toggle('selected',j===i));
          reading.textContent=num(w.points)+' pts';
        };
        select.selectedIndex=series.length-1;select.onchange=inspect;inspect();
      }
    }
    const counts=key=>weeks.filter(w=>w.result===key).length;
    const record=counts('W')+'–'+counts('L')+(counts('T')?'–'+counts('T'):'');
    const latest=weeks.at(-1);
    const headline=Number.isFinite(latest.points)?'<span class="ed-press-score"><strong>'+num(latest.points)+'</strong> pts · Week '+esc(latest.week)+' '+({W:'win',L:'loss',T:'tie'}[latest.result])+'</span>':'';
    root.innerHTML=headline+'<b>'+esc(team.name)+' · '+record+'</b><span>Through Week '+esc(weeks.at(-1).week)+'</span><span class="week-form">'+
      weeks.map(w=>'<i class="form-'+w.result+'" title="Week '+esc(w.week)+'">'+w.result+'</i>').join('')+'</span>'+(finding&&!desk?'<span>'+esc(finding.team.name)+' · '+num(Math.abs(finding.amount))+' '+(finding.amount>0?'more':'fewer')+' wins than all-play through Week '+data.cutoff+'</span>':'');
  };
  let collection=null;
  function selectNetworkNode(event,host){
    const acquisition=event.target.closest('[data-acquisition-id]');
    if(acquisition){
      const select=host.querySelector('[data-history-focus="deal"]');
      select.value=acquisition.dataset.acquisitionId;
      select.dispatchEvent(new Event('change',{bubbles:true}));
      return true;
    }
    const period=event.target.closest('[data-trade-month]');
    if(period){
      const select=host.querySelector('[data-history-focus="month"]');
      select.value=select.value===period.dataset.tradeMonth?'':period.dataset.tradeMonth;
      select.dispatchEvent(new Event('change',{bubbles:true}));
      return true;
    }
    const step=event.target.closest('[data-family-step]');
    if(step){
      const control=step.closest('.family-path').querySelector('[data-history-focus="branch"]');
      control.value=step.dataset.familyStep;control.dispatchEvent(new Event('change',{bubbles:true}));
      host.querySelector('.custody-path [aria-current="step"]')?.focus();
      return true;
    }
    const node=event.target.closest('[data-partner-node]');
    if(!node)return false;
    event.preventDefault();
    const control=host.querySelector('[data-history-focus="partner"]');
    const key=node.dataset.partnerNode;
    control.value=control.value===key?'':key;
    control.dispatchEvent(new Event('change',{bubbles:true}));
    // Redrawing replaces the focused element. Keep keyboard users on the map.
    if(event.detail===0)host.querySelector(key?'[data-partner-node="'+CSS.escape(key)+'"]':'.studio-network [data-partner-node]')?.focus({preventScroll:true});
    return true;
  }
  async function loadRankPanels(button,focus,edition,active,draw){
    if(focus.rankPending||!edition)return;
    const context=state.context;
    const valid=()=>active() && state.context?.user_id===context.user_id && state.context?.state_id===context.state_id &&
      state.context?.league_id===context.league_id;
    focus.rankPending=true;
    const years=button.dataset.rankYears.split(',').map(Number);
    const errors=[];
    try{
      for(const year of years){
        if(!valid())return;
        focus.rankStatus='Reading '+year+' regular-season scores…';draw();
        try{
          const response=await api('/api/reports/championship/'+year+'?rank_panel=true'+(button.hasAttribute('data-activity')?'&activity=true':'')+'&state_id='+encodeURIComponent(context.state_id),{method:'POST'});
          if(!valid())return;
          const panel=response.panel;
          const known=[...(edition.scoringRanks||[]),...(focus.rankPanels||[])];
          const expected=known.find(p=>p.year===year)?.league || known.find(p=>p.year===year+1)?.previous ||
            (year===edition.season?edition.leagueId:null);
          if(panel?.year!==year || (expected && String(panel.league)!==String(expected)) || !panel.teams?.length ||
            !panel.teams.every(t=>t.ranks))throw new Error('Season ranks could not be verified.');
          const frozen=edition.scoringRanks?.find(p=>p.year===year);
          if(frozen && (panel.teams.length!==frozen.teams.length || frozen.teams.some(t=>{
            const other=panel.teams.find(r=>r.slot===t.slot);
            return !other || t.rank!==other.rank || t.points!==other.points || t.owner!==other.owner;
          })))throw new Error('Final scorecards differ from this edition. Its published ranks are preserved.');
          focus.rankPanels=[...(focus.rankPanels||[]).filter(p=>p.year!==year),panel];
        }catch(error){errors.push(year+' · '+error.message);}
      }
    }finally{
      focus.rankPending=false;
      focus.rankStatus=errors.join(' ');
      if(valid())draw();
    }
  }
  window.fsfflAttachArchiveExhibits = function(host,payload,ids) {
    if (!window.fsfflStudioEnabled || !host) return;
    const history=window.fsfflStudioHistory;
    for(const id of ids){
      const drawer=document.createElement('details');
      drawer.className='studio archive-exhibit';
      drawer.innerHTML='<summary>'+esc(history.titles[id])+'</summary><div></div>';
      host.append(drawer);
      const body=drawer.querySelector('div');
      const options={esc,table,bars,num,focus:{minRankYear:(state.context?.season||payload.edition?.season||0)-11},initialOwner:host.closest('[data-trade-owner]')?.dataset.tradeOwner,networkMode:'owner',assetType:'picks',championYear:null,dimension:'allPlay'};
      const draw=()=>{body.innerHTML=history.render(id,payload,options);};
      drawer.ontoggle=()=>{if(drawer.open && !body.childElementCount)draw();};
      body.onchange=event=>{
        if(event.target.dataset.historyFocus){
          const key=event.target.dataset.historyFocus;
          options.focus[key]=event.target.value;draw();window.fsfflMobile?.restorePickerFocus?.(body.querySelector('[data-history-focus="'+key+'"]'));return;
        }
        for(const key of ['networkMode','assetType','championYear','dimension']){
          if(!Object.hasOwn(event.target.dataset,key))continue;
          if(key==='networkMode')delete options.focus.partner;
          options[key]=key==='championYear'?Number(event.target.value):event.target.value;
          const selector=event.target.getAttributeNames().find(name=>name.startsWith('data-'));
          draw();window.fsfflMobile?.restorePickerFocus?.(body.querySelector('['+selector+']'));break;
        }
      };
      body.addEventListener('click',event=>{
        const button=event.target.closest('[data-rank-years]');
        if(button){void loadRankPanels(button,options.focus,payload.edition,()=>body.isConnected,draw);return;}
        selectNetworkNode(event,body)||openEvidence(event,body);
      });
    }
  };
  function openEvidence(event,host){
    const link=event.target.closest('[data-studio-evidence]');
    if(!link)return false;
    event.preventDefault();
    const target=host.querySelector('#'+CSS.escape(link.dataset.studioEvidence));
    if(target){
      let detail=target;
      while(detail){detail.open=true;detail=detail.parentElement?.closest('details');}
      const owner=target.closest('.trade-owner');
      if(owner && target.matches('.trade-pair')){
        // A map jump needs both headings in view for Sent and Received to be clear.
        owner.querySelector('summary').after(target);
        target.querySelector('summary').focus({preventScroll:true});
        owner.scrollIntoView({block:'start'});
      }else target.querySelector('summary')?.focus();
    }
    return true;
  }
  window.fsfflOpenStudio = async function(root,context,historyLanding=false,initialExhibit='rise',initialRight=null,seasonFile=null,archiveYear=null) {
    const stateId=context.state_id, league=context.league_id, managed=context.team_id;
    const account=context.user_id;
    const openToken=Symbol();root.studioOpenToken=openToken;
    const active=()=>root.studioOpenToken===openToken && state.context?.publication_generation_id===context.publication_generation_id && state.context?.user_id===account && root.isConnected && state.route==='reports' && state.context?.state_id===stateId && state.context?.league_id===league && state.context?.team_id===managed;
    let data;
    try {data=await publishedStudio(context);}
    catch(error){if(active())root.textContent=error.message;return;}
    if (!active() || data.stateId!==stateId || data.leagueId!==league || (context.publication_generation_id && data.generation!==context.publication_generation_id)) return;
    const initialKey=data.teams.some(t=>Number.isFinite(t.lineup?.pointsAge))?'pointsAge':data.weeks.length?'wins':'pointsAge';
    const q={tab:historyLanding?'Explore':'Discover',id:historyLanding&&Object.hasOwn(window.fsfflStudioHistory.titles,initialExhibit)?initialExhibit:'age',key:initialKey,team:managed||data.teams[0]?.id,week:String(data.cutoff),type:'Bars',subset:'all',order:'high',subject:'franchise',x:'',group:'all',overlay:'none',draftSource:'rights',archiveYear:String(data.season-1),compareOwner:false};
    const scope=JSON.stringify([account,league,stateId,data.generation]);
    if(collection?.scope!==scope)collection={scope,saved:[]};
    const shelf=collection;
    const saved=shelf.saved;
    const libraryUrl='/api/analytics/studio/collection?state_id='+encodeURIComponent(stateId);
    let saving=false,libraryMessage='';
    async function openCollection(){
      if(shelf.loaded)return;
      shelf.opening??=api(libraryUrl).finally(()=>{shelf.opening=null;});
      const response=await shelf.opening;
      if(!active())return;
      if(shelf.loaded)return;
      if(response.durable){
        saved.splice(0,saved.length,...response.items);
        shelf.revision=response.revision;
      }
      shelf.durable=response.durable;
      shelf.loaded=true;
    }
    function bookmark(exhibit=''){
      const {subject,key,x,type,week,archiveYear,order,subset,group,overlay,draftSource}=q;
      return {subject:exhibit?'franchise':subject,key,x,type:exhibit?'Exhibit':type,week,archiveYear:exhibit?String(year):archiveYear,
        order,overlay,draftSource,firstYear:!exhibit&&subject==='season'?String(frames.get(frameKey())?.panels?.[0]?.year||archiveYear):!exhibit&&subject==='owner'&&q.compareOwner?String(Number(archiveYear)-1):archiveYear,subset:exhibit?q.team:subset,group,exhibit,stateId,generation:data.generation||null,
        pinned:false,name:exhibit?exhibits[exhibit]:metrics[key].label};
    }
    async function editShelf(change){
      if(saving||libraryMessage&&!shelf.loaded){q.tab='Collect';render();return;}
      saving=true;libraryMessage='';render();
      try{
        await openCollection();
        if(!active())return;
        const next=saved.map(item=>({...item}));
        change(next);
        if(next.length>40)throw new Error('Your collection holds 40 items. Remove one to save another.');
        if(shelf.durable){
          const result=await api(libraryUrl,{method:'PUT',body:JSON.stringify({revision:shelf.revision,items:next})});
          shelf.revision=result.revision;
        }
        saved.splice(0,saved.length,...next);
      }catch(err){libraryMessage=err.message;shelf.loaded=false;}
      finally{saving=false;if(active()){q.tab='Collect';render();}}
    }
    function saveView(exhibit='',freeze=false){
      const item=bookmark(exhibit);
      if(freeze){
        const chart=chartData();
        if(!canFreeze(chart))return;
        item.frozen={as_of:data.asOf,labels:chart.labels,rows:chart.rows,entity_ids:chart.teamIds};
        const observed=['wins','allPlay','scheduleGap','pointsFor','perGame','floor','ceiling'];
        const end=Number(q.week);
        const covered=end>0 && data.weeks.filter(w=>w<=end).length===end && !data.missingWeeks.some(w=>w<=end);
        if(q.subject==='franchise' && covered && data.comparisonBasis && observed.includes(q.key) &&
          (q.type!=='Scatter'||observed.includes(q.x)))item.frozen.comparison_basis=data.comparisonBasis;
      }
      const sameObservations=(a,b)=>!a||!b ? a==null&&b==null :
        Date.parse(a.as_of)===Date.parse(b.as_of)&&JSON.stringify(a.labels)===JSON.stringify(b.labels)&&
        JSON.stringify(a.rows)===JSON.stringify(b.rows)&&(a.comparison_basis??null)===(b.comparison_basis??null)&&
        JSON.stringify(a.entity_ids)===JSON.stringify(b.entity_ids);
      const identical=old=>sameObservations(old.frozen,item.frozen)&&
        Object.keys(item).every(k=>['name','pinned','frozen'].includes(k)||item[k]===old[k]);
      return editShelf(items=>{if(!items.some(identical))items.push(item);});
    }
    const library=window.fsfflStudioLibrary;
    const frames=new Map();
    let metrics=data.metrics,sourceError='',loadingSource=false;
    const frameKey=()=>q.subject==='draft'&&q.draftSource==='rights'?'draft-rights/'+q.archiveYear:q.subject==='draft'&&q.draftSource==='resume'?'drafts/'+q.archiveYear:q.subject==='player'?'player':(q.subject==='season'?'season/':'receipts/')+q.archiveYear;
    let ownerEvidence=null;
    const isArchive=()=>!['player','franchise'].includes(q.subject);
    const weekly=()=>q.subject==='franchise'&&(metrics[q.key]?.window==='weekly'||['wins','allPlay'].includes(q.key));
    const canTrend=()=>weekly()&&['allPlay','wins','pointsFor'].includes(q.key)&&q.subset!=='all'&&data.weeks.length>0;
    const period=k=>metrics[k]?.window||(['wins','allPlay'].includes(k)?'weekly':'snapshot');
    const axes=()=>Object.keys(metrics).filter(k=>k!==q.key&&period(k)===period(q.key));
    const equality=()=>[['rosterAge','starterAge','pointsAge'],['wins','allPlay'],['market','intrinsic']].some(keys=>
      keys.includes(q.x)&&keys.includes(q.key)) && metrics[q.x]?.unit===metrics[q.key]?.unit;
    const label=k=>metrics[k].label+' ('+metrics[k].unit+')';
    function subjects(){
      if(q.subject==='owner'&&q.compareOwner)return library.ownerComparison(frames.get(frameKey()),frames.get('receipts/'+(Number(q.archiveYear)-1)));
      return q.subject==='franchise'?data.teams:library.frame(q.subject,frames.get(frameKey()));
    }
    function align(){
      metrics=q.subject==='franchise'?data.metrics:library.catalog[q.subject];
      if(q.subject==='draft'&&q.draftSource==='resume')
        metrics=Object.fromEntries(Object.entries(metrics).filter(([key])=>!['originalStarts','originalStarterPoints'].includes(key)));
      if(q.subject==='owner'&&!q.compareOwner)metrics=Object.fromEntries(Object.entries(metrics).filter(([key])=>!['tradeChange','partnerChange'].includes(key)));
      if(q.subject==='season'&&q.group==='all'&&frames.get(frameKey())?.panels?.length>1)
        metrics=Object.fromEntries(Object.entries(metrics).filter(([id,metric])=>metric.unit==='rank'||id==='allPlay'));
      if(!Object.hasOwn(metrics,q.key)){q.key=Object.keys(metrics)[0];if(metrics[q.key].unit==='rank')q.order='low';}
      if(!axes().includes(q.x))q.x=metrics[q.key].pair||axes()[0]||'';
      if(q.type==='Scatter'&&!axes().length||q.type==='Trend'&&!canTrend())q.type='Bars';
    }
    function chartData(){
      if(q.type==='Trend'&&canTrend()){
        const team=data.teams.find(t=>t.id===q.subset);
        const covered=new Set(data.weeks);
        return {rows:Array.from({length:Number(q.week)},(_,i)=>[i+1,covered.has(i+1)?value(team,q.key,data,i+1):null]),labels:['Week',label(q.key)]};
      }
      const pair=q.type==='Scatter'?q.x:null;
      const read=(t,k)=>q.subject==='franchise'?value(t,k,data,Number(q.week)):t.values[k];
      const rows=subjects().filter(t=>(q.subset==='all'||t.id===q.subset)&&(q.group==='all'||t.group===q.group));
      const series=rows.map(t=>({id:t.id,row:[t.name,...(pair?[read(t,pair)]:[]),read(t,q.key)]})).sort(({row:a},{row:b})=>{
        if(q.order==='name')return a[0].localeCompare(b[0]);
        if(a.at(-1)==null || b.at(-1)==null)return Number(a.at(-1)==null)-Number(b.at(-1)==null);
        return q.order==='low'?a.at(-1)-b.at(-1):b.at(-1)-a.at(-1);
      });
      return {rows:series.map(t=>t.row),teamIds:series.map(t=>t.id),labels:[library.subjects[q.subject],...(pair?[label(pair)]:[]),label(q.key)]};
    }
    function canFreeze(chart){
      return ['franchise','player'].includes(q.subject)&&['Bars','Scatter'].includes(q.type)&&chart.rows.length>0&&chart.rows.length<=32&&
        Array.isArray(chart.teamIds) && chart.teamIds.length===chart.rows.length && new Set(chart.teamIds).size===chart.rows.length &&
        chart.teamIds.every(id=>typeof id==='string' && id.length>0 && id.length<=240) && chart.labels.every(l=>l.length<=140)&&chart.rows.every(r=>typeof r[0]==='string'&&r[0].length<=160)&&chart.rows.some(r=>r.slice(1).every(Number.isFinite));
    }
    let inspectedFreeze=-1;
    function frozenReading(item,index){
      const f=item.frozen;
      if(!f)return '';
      const observations=f.rows.filter(r=>r.slice(1).every(Number.isFinite));
      const scatterplot=item.type==='Scatter',opened=inspectedFreeze===index;
      const scale=values=>{
        const low=Math.min(0,...values),high=Math.max(0,...values);
        return n=>high === low ? 0.5 : (n-low)/(high-low);
      };
      const xs=scale(observations.map(row=>row[1])),ys=scale(observations.map(row=>row.at(-1)));
      const marks=observations.map((row,i)=>{
        const x=scatterplot?4+152*xs(row[1]):4+152*(i+.5)/observations.length,y=38-34*ys(row.at(-1));
        return scatterplot?'<circle cx="'+x+'" cy="'+y+'" r="2.3"/>':'<line x1="'+x+'" y1="'+(38-34*ys(0))+'" x2="'+x+'" y2="'+y+'" stroke="currentColor" stroke-width="3"/>';
      }).join('');
      const guide='<path d="M4 3V38H156" fill="none" stroke="#99b4a7" stroke-width=".6"/>';
      const legend=scatterplot?'Horizontal · '+esc(f.labels[1])+'<br>Vertical · '+esc(f.labels[2]):esc(f.labels[1]);
      const graphic='<figure><svg viewBox="0 0 160 42" class="ed-saved-preview" role="img" aria-label="'+esc(f.labels.slice(1).join(' and ')+' · '+observations.length+' observations')+'">'+guide+marks+'</svg><figcaption>'+legend+'</figcaption></figure>';
      const change=opened?library.frozenChange(item,saved):null;
      const movement=change?f.labels.slice(1).map((label,axis)=>{
        const measured=change.rows.filter(row=>Number.isFinite(row[axis+1]));
        const extent=Math.max(0,...measured.map(row=>Math.abs(row[axis+1])));
        if(!extent)return '';
        // Include ties at third place. A large tie group is better read in the complete table.
        const ranked=measured.filter(row=>row[axis+1]!==0).sort((a,b)=>Math.abs(b[axis+1])-Math.abs(a[axis+1]));
        const threshold=Math.abs(ranked[Math.min(2,ranked.length-1)][axis+1]);
        const leaders=ranked.filter(row=>Math.abs(row[axis+1])>=threshold);
        if(leaders.length>5)return '';
        return '<figure class="ed-observation-change"><figcaption>Largest changes · '+esc(label)+'</figcaption>'+
          leaders.map(row=>{
            const delta=row[axis+1],width=50*Math.abs(delta)/extent;
            return '<div><span>'+esc(row[0])+'</span><i aria-hidden="true"><em style="left:'+
              (delta<0?50-width:50)+'%;width:'+width+'%"></em></i><b>'+(delta>0?'+':'')+esc(num(delta))+'</b></div>';
          }).join('')+'</figure>';
      }).join(''):'';
      const comparison=change?'<details><summary>Change since '+esc(change.prior.frozen.as_of.slice(0,10))+'</summary>'+
        '<p>Saved observations through weeks '+esc(change.prior.week)+' and '+esc(item.week)+'. Values show later minus earlier.</p>'+movement+
        table(f.labels,change.rows.map(([name,...ns])=>[name,...ns.map(n=>n==null?'—':num(n))]))+'</details>':'';
      const details=opened?'<div>'+table(f.labels,f.rows.map(([name,...ns])=>[name,...ns.map(n=>n==null?'—':String(n))]))+
        '<details><summary>Source identifiers</summary><p>State '+esc(item.stateId)+' · Publication '+esc(item.generation||'Unavailable')+'</p></details><button data-export-frozen="'+index+'">Download original CSV</button>'+comparison+'</div>':'';
      return '<section class="ed-frozen"><small>Saved observations · '+esc(f.as_of.slice(0,10))+'</small>'+graphic+
        '<button data-inspect-frozen="'+index+'" aria-expanded="'+opened+'">Original values and source</button>'+details+'</section>';
    }
    async function readSubject(earlier=false,activity=false){
      const key=frameKey(),subject=q.subject,current=frames.get(key),oldest=current?.panels?.[0];
      const year=earlier&&oldest?oldest.year-1:Number(q.archiveYear);
      if((frames.has(key)&&!earlier&&!activity)||loadingSource)return;
      sourceError='';loadingSource=true;render();
      try{
        let input;
        if(subject==='player'){
          input=lenses.market?.players?lenses.market:await api('/api/league/value-lenses');
          const served=input.presentation_continuity?.served_league_state_id||input.league_state_id||input.stateId;
          if(!data.generation||served!==stateId||(input.publication_generation_id||input.generation)!==data.generation)throw new Error('Player valuations require the matching publication.');
          lenses.market=input;
        }else{
          if(!Number.isInteger(year)||year<data.season-11||year>data.season)throw new Error('Choose a covered league season.');
          if(subject==='draft'&&q.draftSource==='resume'){
            const payload=ownerEvidence||await api('/api/behavioral/profiles?state_id='+encodeURIComponent(stateId));
            if(payload.stateId!==stateId||payload.leagueId!==league)throw new Error('Verified owner draft history is unavailable.');
            ownerEvidence=payload;
            input={selections:library.resumeSelections(payload,year,data.asOf)};
          }else if(subject==='season'){
            const response=await api(history.endpoint('rise',year)+'?rank_panel=true'+(activity?'&activity=true':'')+'&state_id='+encodeURIComponent(stateId),{method:'POST'});
            if(response.panel?.year!==year)throw new Error('Season ranks could not be verified.');
            if(earlier&&String(oldest.previous)!==String(response.panel.league))throw new Error('The earlier season has no verified league link.');
            if(activity&&current?.panels?.at(-1)?.league!==response.panel.league)throw new Error('The archived league does not match this chart.');
            input={panels:earlier?[response.panel,...current.panels]:activity?[...current.panels.slice(0,-1),response.panel]:[response.panel]};
          }else{
            input=await api(history.endpoint('trading',year)+'?state_id='+encodeURIComponent(stateId)+(subject==='draft'?'&include_family=true':''),{method:'POST'});
            if(input.season!==year||!Array.isArray(input.trades))throw new Error('Season receipts could not be verified.');
          }
        }
        if(active()){frames.set(key,input);if(earlier&&key===frameKey())q.group='all';}
      }catch(error){if(active()&&key===frameKey())sourceError=error.message;}
      finally{loadingSource=false;render();}
    }
    async function compareOwnerSeasons(){
      const year=Number(q.archiveYear),key='receipts/'+(year-1);
      if(loadingSource||year>=data.season||year-1<data.season-11)return;
      loadingSource=true;sourceError='';render();
      try{
        const earlier=frames.get(key)||await api(history.endpoint('trading',year-1)+'?state_id='+encodeURIComponent(stateId),{method:'POST'});
        if(earlier.season!==year-1||!Array.isArray(earlier.trades))throw new Error('The preceding trade archive could not be verified.');
        if(active())frames.set(key,earlier);
        if(active()&&q.subject==='owner'&&Number(q.archiveYear)===year){q.compareOwner=true;q.key='tradeChange';}
      }catch(error){if(active()&&q.subject==='owner'&&Number(q.archiveYear)===year)sourceError=error.message;}
      finally{loadingSource=false;render();}
    }
    function rankedBars(rows,ids,unit){
      const max=Math.max(0,...rows.map(r=>Number.isFinite(r[1])?Math.abs(r[1]):0));
      const signed=rows.some(r=>r[1]<0);
      return '<div class="builder-bars">'+rows.map(([label,v],i)=>
        `<button data-builder-team="${esc(ids[i])}" title="Inspect ${esc(label)}"><span>${esc(label)}</span><i class="${signed?'signed':''}"><em class="${v<0?'negative':'positive'}" style="width:${max&&Number.isFinite(v)?(signed?50:100)*Math.abs(v)/max:0}%"></em></i><b>${esc(num(v))} ${Number.isFinite(v)?esc(unit):''}</b></button>`).join('')+'</div>';
    }
    const history=window.fsfflStudioHistory;
    let archive=null, pending=false, historyError='';
    const tradeFile=['trading','genealogy'].includes(initialExhibit)&&Array.isArray(seasonFile?.trades);
    const fileYear=tradeFile?seasonFile.season:seasonFile?.edition?.season;
    const opened=historyLanding&&(initialExhibit==='fingerprint'||tradeFile)&&Number.isInteger(fileYear)&&fileYear>=data.season-11&&fileYear<=data.season;
    if(opened)archive={key:history.source(q.id)+'/'+fileYear,payload:seasonFile};
    const requestedYear=Number.isInteger(archiveYear)&&archiveYear>=data.season-11&&archiveYear<=data.season?archiveYear:data.season-1;
    let year=opened?fileYear:requestedYear, networkMode='owner', assetType='picks', championYear=opened?fileYear:null, dimension='allPlay';
    let focus={minRankYear:data.season-11,activeSeason:data.season,requestedRight:initialRight,asset:initialRight?.id};
    const lenses = {};
    function lensView(){
      if(q.id==='positions'){
        return positionMap(data,q.team);
      }
      const payload=lenses[q.id];
      if(!payload)return '<button data-load-lens>Read published comparison</button>';
      if(payload.error)return '<p>'+esc(payload.error)+'</p><button data-load-lens>Retry</button>';
      const rows=payload.players.filter(p=>p.owner_team_id===q.team && Number.isFinite(p.broad_market_percentile) && Number.isFinite(p.intrinsic_percentile));
      const points=rows.map(p=>[p.full_name,100*p.broad_market_percentile,100*p.intrinsic_percentile]);
      return '<p>Broad Market and 3-Year Intrinsic percentiles · '+rows.length+' players with both measures.</p>'+
        scatter(points,'Broad Market percentile','3-Year Intrinsic percentile','players')+
        table(['Player','Market percentile','Intrinsic percentile'],points.map(([name,m,i])=>[name,num(m),num(i)]));

    }
    function historical(){
      const key=history.source(q.id)+'/'+year;
      const loaded=archive?.key===key && (!archive.ranksOnly||q.id==='rise');
      const controls='<label>Archive season<input type="number" data-season min="'+(data.season-11)+'" max="'+data.season+'" value="'+year+'"></label> '+
        '<button data-archive '+(pending?'disabled':'')+'>'+(pending?'Reading archive…':'Open season evidence')+'</button>'+
        (q.id==='rise'?'<button data-regular-season '+(pending?'disabled':'')+'>Open regular-season ranks only</button>':'')+
        (historyError?'<p role="status">'+esc(historyError)+'</p>':'');
      if(!loaded)return controls+'<p>Choose a season to read its linked evidence.</p>';
      return history.render(q.id,archive.payload,{esc,table,bars,num,focus,networkMode,assetType,championYear,dimension})+
        '<details class="ed-exhibit-controls"><summary>Change archive season</summary>'+controls+'</details>';
    }
    function gallery(team,week) {
      const entries = [];
      function feature(id, caption, chart) {
        entries.push('<article class="studio-exhibit"><small>'+esc(team.name)+'</small><h3>'+esc(exhibits[id])+
          '</h3>'+chart+'<p>'+esc(caption)+'</p><button data-exhibit="'+id+'">Explore exhibit →</button></article>');
      }
      const records = data.teams.map(t=>[t.name,value(t,'wins',data,week),value(t,'allPlay',data,week)]);
      const wins=value(team,'wins',data,week), field=value(team,'allPlay',data,week);
      if (Number.isFinite(wins) && Number.isFinite(field)) {
        feature('standings','Through Week '+week+' · '+num(wins)+' head-to-head wins and '+num(field)+' all-play wins across the covered weeks.',
          scatter(records,'Head-to-head wins','All-play wins'));
      }
      if (team.weeks.length>1 && !data.missingWeeks.some(w=>w<=week)){
        const season=team.weeks.filter(w=>w.week<=week).map(w=>[w.week,value(team,'wins',data,w.week)]).sort((a,b)=>a[0]-b[0]);
        if(season.length>1) {
          entries.push('<article class="studio-exhibit"><small>'+esc(team.name)+'</small><h3>The season so far</h3>'+
            trend(season,'Cumulative head-to-head wins')+'<button data-weekly-chart>Explore weekly trend →</button></article>');
        }
      }
      const cohort=production(team);
      if (cohort) {
        const leaders=[...cohort.rows].sort((a,b)=>b.points-a.points);
        const groups=positionTotals(cohort);
        const lead=leaders[0];
        feature('anatomy',lead.name+' accounts for '+num(100*lead.points/cohort.total)+'% of projected starting points.',lineupTiles(team,cohort,groups));
      }
      const ages=['pointsAge','starterAge','rosterAge'].map(key=>[data.metrics[key].label,team.lineup?.[key]]);
      if (ages.some(row=>Number.isFinite(row[1]))) feature('age','Production-weighted age alongside the starting lineup and full roster.',bars(ages,'yr'));
      return entries.length?'<div class="studio-gallery">'+entries.join('')+'</div>':'';
    }
    function discoveryLead(week){
      const findings=library.discoveries(data,value,week);
      const movement=library.scoringMovement(data,week);
      const relation=library.rankRelationship(data.teams.map(t=>({id:t.id,x:value(t,'starterPoints',data,week),y:value(t,'titleOdds',data,week)})),'Projected lineup points','Title probability');
      const chosen=library.selectFindings([...findings.map(f=>({...f,subject:f.team.id,family:f.id})),movement,relation],context.team_id);
      if(!chosen.length)return '';
      const copy=f=>f.key==='winsSpread'?'standard deviation in final wins across simulated seasons':f.key==='ageGap'?'older than the roster average':f.key==='share'?'of starting points from one player':
        f.amount>=0?'more head-to-head wins than all-play wins':'fewer head-to-head wins than all-play wins';
      return '<div class="discovery-leads">'+chosen.map(f=>f.action?
        '<article class="discovery-story"><small>'+esc(f.basis)+'</small><h3>'+esc(f.title)+'</h3><p>'+esc(f.text)+'</p>'+
        (f.action==='trend'?bars([['First three weeks',f.before],['Latest three weeks',f.after]],'%',100):'')+
        '<button data-discovery-action="'+f.action+'" data-subject="'+esc(f.subject||'')+'">Explore the evidence →</button></article>':
        `<article class="discovery-story"><small>${esc(f.team.name)} · ${f.signed?'Through Week '+week:f.key==='winsSpread'?'Season simulation':'Projected lineup'}</small>
        <h3>${esc(f.title)}</h3><strong>${num(Math.abs(f.amount))}<em>${esc(f.unit)}</em></strong><p>${copy(f)}.</p>
        <div>League median ${f.signed?'absolute gap ':''}${num(f.median)} ${esc(f.unit)} · ${f.count} franchises</div>
        <button data-discovery-team="${esc(f.team.id)}" data-exhibit="${esc(f.id)}">See the comparison →</button></article>`).join('')+'</div>';
    }
    function ownerStory(){
      const current=frames.get('receipts/'+q.archiveYear),prior=frames.get('receipts/'+(Number(q.archiveYear)-1));
      const lead=Number(q.archiveYear)<data.season&&library.ownerShift(current,prior);
      if(!lead)return '';
      const n=lead.row.values.tradeChange;
      return `<article class="discovery-story"><small>Trade activity · ${lead.priorYear}–${lead.year}</small>
        <h3>${esc(lead.row.name)} changed pace</h3><strong>${Math.abs(n)} <em>${n>0?'more':'fewer'} trades</em></strong>
        <p>${lead.row.values.deals-n} completed deals in ${lead.priorYear} and ${lead.row.values.deals} in ${lead.year}. The median absolute change among ${lead.count} returning owners was ${num(lead.median)}.</p>
        <button data-owner-shift>Compare trading seasons →</button></article>`;
    }
    function archiveGallery() {
      const covers=[
        ['genealogy','Trace an asset','M10 32H36Q42 32 45 22L52 12H90 M36 32H90 M36 32Q42 32 45 42L52 52H90'],
        ['trading','Explore trading partners','M12 38L39 9L78 19L88 48L38 52Z M12 38L78 19 M39 9L38 52 M39 9L88 48'],
        ['rise','Follow the standings','M8 49L34 20L61 34L92 9 M8 18L34 42L61 14L92 27 M8 32L34 29L61 47L92 41'],
        ['fingerprint','Compare champions','M12 14H73 M25 27H92 M8 40H68 M36 53H84']
      ];
      return '<div class="archive-gallery">'+covers.map(([id,action,path])=>
        `<button type="button" class="archive-cover cover-${id}" data-exhibit="${id}"><svg viewBox="0 0 100 64" aria-hidden="true"><path d="${path}"/></svg>
        <span><strong>${esc(exhibits[id])}</strong><small>${action} →</small></span></button>`).join('')+'</div>';
    }
    const researchViews=[
      {title:'Does the schedule flatter the standings?',key:'wins',x:'allPlay',type:'Scatter'},
      {title:'How old is each scoring core?',key:'pointsAge',x:'rosterAge',type:'Scatter'},
      {title:'Who controls future firsts?',key:'firsts',type:'Bars'},
      {title:'Who has both draft capital and a title shot?',key:'titleOdds',x:'firsts',type:'Scatter'},
      {title:'Which contenders have the widest range of finishes?',key:'winsSpread',x:'expectedWins',type:'Scatter'},
      {title:'Who can finish first in the regular season?',key:'firstPlaceOdds',x:'remainingWins',type:'Scatter'},
      {title:'How tight is the playoff race?',key:'playoffOdds',x:'expectedWins',type:'Scatter'}
    ];
    function researchBoard(week){
      const actions=researchViews.map((study,i)=>{
        const covered=data.teams.filter(t=>Number.isFinite(value(t,study.key,data,week))&&(!study.x||Number.isFinite(value(t,study.x,data,week))));
        if(covered.length<(study.x?2:1))return '';
        return '<button type="button" data-ed-study="'+i+'"><small>'+esc(study.type==='Scatter'?'Scatterplot':'Ranked bars')+' · '+covered.length+' clubs</small><b>'+esc(study.title)+'</b><span>Open chart →</span></button>';
      }).join('');
      return actions?'<section class="ed-paper ed-study-board"><small>Chart Builder</small><h3>Start with a league question</h3><div>'+actions+'</div></section>':'';
    }
    let advancedOpen=false;
    function render(){
      if(!active())return;
      align();
      const team=data.teams.find(t=>t.id===q.team)||data.teams[0];
      if(!team){root.textContent='Connect a league with a roster to explore its evidence.';return;}
      let body='';
      const week=Number(q.week);
      const weeks=select('week','Through week',[...new Set([...data.weeks,data.cutoff])].map(w=>[String(w),String(w)]),q.week);
      if(q.tab==='Discover') {
        body='<div class="gallery-intro"><small>'+esc(data.season)+' · League intelligence</small><h3>Featured exhibits</h3></div>'+gallery(team,week)+discoveryLead(week)+ownerStory()+researchBoard(week)+'<h3 class="gallery-archive-title">From the archive</h3>'+archiveGallery()+'<details class="studio-library"><summary>All exhibits</summary>'+
          '<div class="studio-cards">'+Object.entries(exhibits).filter(([id])=>!(id in history.titles)).map(([id,title])=>'<button data-exhibit="'+id+'">'+esc(title)+' <span aria-hidden="true">↗</span></button>').join('')+'</div></details>';
      } else if(q.tab==='Explore') {
        const settings=select('id','Exhibit',Object.entries(exhibits),q.id)+
          (['age','anatomy','positions','market','picks'].includes(q.id)?select('team','Franchise',data.teams.map(t=>[t.id,t.name]),team.id):'')+(q.id==='standings'?weeks:'');
        const exhibitView=q.id in history.titles?historical():['positions','market'].includes(q.id)?lensView():exhibit(data,team,q.id,week);
        body='<div class="ed-exhibit-canvas">'+(historyLanding?'':'<h3>'+esc(exhibits[q.id])+'</h3>')+exhibitView+'</div>'+
          '<details class="ed-exhibit-controls"><summary>Choose exhibit or franchise</summary>'+settings+'</details><button data-save-exhibit>Save exhibit</button>';
      } else if(q.tab==='Create') {
        const {label:title,unit}=metrics[q.key], {rows,labels,teamIds}=chartData();
        const values=table(labels,rows.map(([name,...ns])=>[name,...ns.map(num)]));
        const graphic=q.type==='Table'?values:
          (q.type==='Bars'?rankedBars(rows,teamIds,unit):q.type==='Scatter'?scatter(rows,labels[1],labels[2],library.subjects[q.subject].toLowerCase(),equality(),q.overlay==='median'):q.type==='Distribution'?distribution(rows,label(q.key)):trend(rows,'Cumulative '+title.toLowerCase()+' across covered weeks',title))+
          '<details><summary>View chart data</summary>'+values+'</details>';
        const primary=select('subject','Explore',Object.entries(library.subjects),q.subject)+select('key',q.type==='Scatter'?'Vertical axis':'Measure',Object.entries(metrics).map(([id,m])=>[id,m.label]),q.key)+
          select('type','Display',[['Bars','Ranked bars'],['Table','Table'],['Distribution','Distribution'],...(axes().length?[['Scatter','Scatterplot']]:[]),...(canTrend()?[['Trend','Weekly trend']]:[])],q.type)+(q.type==='Scatter'?select('x','Horizontal axis',axes().map(k=>[k,label(k)]),q.x):'');
        const options=subjects(),groups=[...new Set(options.map(t=>t.group).filter(Boolean))];
        const advanced='<details class="studio-advanced" '+(advancedOpen?'open':'')+'><summary>Filters, order and cutoff</summary><div class="studio-filter-grid">'+(groups.length?select('group',q.subject==='player'?'Position':'Group',[['all','All groups'],...groups.map(g=>[g,g])],q.group):'')+select('subset','Highlight or isolate',[['all','All observations'],...options.filter(t=>q.group==='all'||t.group===q.group).map(t=>[t.id,t.name])],q.subset)+
          (q.type==='Trend'?'':select('order','Order',[['high','Highest first'],['low','Lowest first'],['name','Alphabetical']],q.order))+
          (weekly()?weeks:'')+(q.type==='Scatter'?select('overlay','Reference lines',[['none','None'],['median','Cohort medians']],q.overlay):'');
        const subject=q.subset==='all'?library.subjects[q.subject]:options.find(t=>t.id===q.subset)?.name;
        const needs=q.subject!=='franchise'&&!frames.has(frameKey());
        const readControl=q.subject==='franchise'?'':(q.subject==='draft'?select('draftSource','Selection evidence',[['rights','Exercised draft rights'],['resume','Owner draft records']],q.draftSource):'')+(isArchive()?'<label>Season<input data-builder-year type="number" min="'+(data.season-11)+'" max="'+data.season+'" value="'+esc(q.archiveYear)+'"></label>':'')+
          (needs?'<button data-read-subject '+(loadingSource?'disabled':'')+'>'+(loadingSource?'Reading…':'Open '+(isArchive()?'season evidence':'published player valuations'))+'</button>':'')+
          (q.subject==='owner'&&!needs&&!q.compareOwner&&Number(q.archiveYear)<data.season&&Number(q.archiveYear)>data.season-11?'<button data-compare-owners '+(loadingSource?'disabled':'')+'>Compare with '+(Number(q.archiveYear)-1)+'</button>':'')+
          (q.subject==='season'&&!needs&&Number(q.archiveYear)<data.season&&!frames.get(frameKey()).panels.at(-1).teams.every(t=>t.ranks?.deals!=null)?'<button data-builder-activity '+(loadingSource?'disabled':'')+'>Read '+esc(q.archiveYear)+' trade and draft-capital ranks</button>':'')+
          (q.subject==='season'&&frames.get(frameKey())?.panels?.[0]?.previous && frames.get(frameKey()).panels[0].year>data.season-11?'<button data-prior-season '+(loadingSource?'disabled':'')+'>Add preceding season</button>':'')+
          (sourceError?'<p role="status">'+esc(sourceError)+'</p>':'');
        const inspected=q.subset==='all'?null:options.find(t=>t.id===q.subset);
        const drill=inspected?.receipt?inspected.receipt.sides.map(side=>'<article><b>'+esc(side.franchise)+'</b><p>Received '+esc(side.incoming.join(' + '))+'</p><p>Sent '+esc(side.outgoing.join(' + '))+'</p></article>').join(''):
          inspected?.team?'<button data-player-intelligence-id="'+esc(inspected.id)+'" data-pi-owner-team-id="'+esc(inspected.team)+'">Open player dossier</button>':'';
        body=`<div class="chart-workbench"><figure class="builder-result" tabindex="-1"><small>Chart Builder · ${esc(q.subject==='owner'&&q.compareOwner?(Number(q.archiveYear)-1)+'–'+q.archiveYear:isArchive()?q.archiveYear:data.season)}</small><figcaption>${esc(title)}</figcaption>
          <p>${esc(subject)} · ${esc(unit)}${weekly()?' · Through Week '+esc(q.week):''}</p>${q.subset==='all'?'':'<button class="builder-reset" data-builder-all>Show all ↗</button>'}${needs?'':graphic}${drill}</figure>
          <aside class="chart-settings"><h4>Refine this chart</h4><div class="builder-palette">${primary}${q.type==='Scatter'?'<button type="button" data-swap-axes>Swap axes ⇄</button>':''}${readControl}</div>${advanced}</div></details>
          <details><summary>Measure and coverage</summary><p>${esc(metrics[q.key].definition)}</p>${weekly()?coverage(data,week):''}</details>
          <div class="builder-actions"><button data-save>Save to collection</button>${canFreeze({rows,labels,teamIds})?'<button data-freeze>Save frozen chart</button>':''}<button data-export>Download CSV</button><button data-graphic>Download chart</button></div></aside></div>`;
      } else {
        const status=libraryMessage||(!shelf.loaded?'Opening collection…':shelf.durable?'Private to your account and this league.':'Saved for this session. Account storage is unavailable.');
        body='<h3>Your collection</h3><p role="status">'+esc(status)+'</p>'+(libraryMessage?'<button data-reload-library>Reload collection</button>':'')+
          saved.map((item,i)=>{
            const catalog=item.subject==='franchise'?data.metrics:library.catalog[item.subject]||{};
            const axes=[item.type==='Scatter'?item.x:null,item.key].filter(Boolean).map(k=>catalog[k]?.label||k);
            const vintage=item.stateId===stateId&&item.generation===(data.generation||null);
            return '<article class="studio-saved"><small>'+esc(item.type==='Exhibit'?'Exhibit':library.subjects[item.subject])+' · '+esc(item.type)+'</small>'+
              '<p>'+esc(item.type==='Exhibit'?(exhibits[item.exhibit]||'Exhibit'):axes.join(' × '))+' · '+(vintage?'Current publication':'Earlier publication')+'</p>'+
              frozenReading(item,i)+'<button data-open="'+i+'">'+esc(item.name||item.key)+(vintage?'':' · Apply to current data')+'</button> '+
              '<button aria-pressed="'+item.pinned+'" data-pin="'+i+'">'+(item.pinned?'Unpin':'Pin')+'</button> <button data-remove="'+i+'">Remove</button>'+
              '<label>Name<input data-name="'+i+'" maxlength="80" value="'+esc(item.name)+'"></label></article>';
          }).join('')+(!saved.length&&shelf.loaded?'<p>Save a chart or exhibit to start your collection.</p>':'');

      }
      const readingHistory=historyLanding&&q.tab==='Explore'&&q.id in history.titles;
      const reportNav=root.querySelector(':scope > nav.studio-destinations');
      const heading={section:readingHistory?'Historical exhibit':'Research desk',title:readingHistory?exhibits[q.id]:'Analytics Studio',context:data.league+' · '+data.season+' · State as of '+data.asOf.slice(0,10)};
      const embeddedReport=root.closest('#generic-screen[data-nx-reports]')&&typeof window.fsfflReportSectionHeader==='function';
      root.innerHTML=(embeddedReport?window.fsfflReportSectionHeader({...heading,quiet:!readingHistory}):window.fsfflEdition.masthead(heading))+'<nav aria-label="Studio views">'+
        ['Discover','Explore','Create','Collect'].map(t=>'<button aria-pressed="'+(q.tab===t)+'" data-tab="'+t+'">'+t+'</button>').join('')+'</nav><section>'+body+'</section>';
      if(reportNav)root.querySelector(':scope > .ed-mast')?.after(reportNav);

    }
    root.onchange=e=>{
      if(e.target.dataset.historyFocus){
        const key=e.target.dataset.historyFocus;
        if(key==='asset')delete focus.requestedRight;
        focus[key]=e.target.value;render();window.fsfflMobile?.restorePickerFocus?.(root.querySelector('[data-history-focus="'+key+'"]'));return;
      }
      if(e.target.matches('[data-scatter-select]')){
        const figure=e.target.closest('figure');
        figure.querySelector('.scatter-reading').textContent=e.target.selectedOptions[0]?.dataset.reading||'';
        for(const dot of figure.querySelectorAll('[data-scatter-point]')){
          const selected=dot.dataset.scatterPoint===e.target.value;
          dot.setAttribute('r',selected?'7':'4');
          dot.setAttribute('fill',selected?'#007950':'#225bd5');
          dot.setAttribute('stroke',selected?'#082f26':'none');
          if(selected)dot.parentNode.append(dot);
        }
        return;
      }
      if(e.target.matches('[data-champion-year],[data-dimension]')){
        if(e.target.hasAttribute('data-champion-year'))championYear=Number(e.target.value);
        else dimension=e.target.value;
        const control=e.target.hasAttribute('data-champion-year')?'[data-champion-year]':'[data-dimension]';
        render();window.fsfflMobile?.restorePickerFocus?.(root.querySelector(control));return;
      }
      if(e.target.hasAttribute('data-asset-type')){delete focus.requestedRight;assetType=e.target.value;render();window.fsfflMobile?.restorePickerFocus?.(root.querySelector('[data-asset-type]'));return;}
      if(e.target.hasAttribute('data-network-mode')){networkMode=e.target.value;delete focus.partner;render();window.fsfflMobile?.restorePickerFocus?.(root.querySelector('[data-network-mode]'));return;}
      if(e.target.hasAttribute('data-name')){
        const i=Number(e.target.dataset.name),name=e.target.value.trim().slice(0,80);void editShelf(items=>{items[i].name=name;});return;
      }
      if(e.target.hasAttribute('data-season')){
        if(e.target.reportValidity()){year=Number(e.target.value);historyError='';render();}
        return;
      }
      if(e.target.hasAttribute('data-builder-year')){if(e.target.reportValidity()){q.compareOwner=false;q.archiveYear=e.target.value;q.subset=q.group='all';sourceError='';render();}return;}
      if(e.target.dataset.choice==='subject'){q.compareOwner=false;q.subset=q.group='all';q.x='';sourceError='';}
      if(e.target.dataset.choice==='group')q.subset='all';
      if(e.target.dataset.choice==='draftSource'){q.subset=q.group='all';sourceError='';}
      if(e.target.dataset.choice==='key'&&q.subject==='season'&&metrics[e.target.value]?.unit==='rank')q.order='low';
      if(e.target.dataset.choice){advancedOpen=Boolean(root.querySelector('.studio-advanced')?.open);q[e.target.dataset.choice]=e.target.value;align();render();window.fsfflMobile?.restorePickerFocus?.(root.querySelector('[data-choice="'+e.target.dataset.choice+'"]'));}};
    root.onclick=async e=>{
      if(!active())return;
      const point=e.target.closest('[data-scatter-point]');
      if(point){
        const select=point.closest('figure').querySelector('[data-scatter-select]');
        select.value=point.dataset.scatterPoint;
        select.dispatchEvent(new Event('change',{bubbles:true}));
        return;
      }
      if(selectNetworkNode(e,root)||openEvidence(e,root))return;
      const b=e.target.closest('button');if(!b)return;
      if(b.hasAttribute('data-ed-study')){
        const study=researchViews[Number(b.dataset.edStudy)];if(!study)return;
        Object.assign(q,{tab:'Create',subject:'franchise',key:study.key,x:study.x||'',type:study.type,week:String(data.cutoff),subset:'all',group:'all',order:'high',overlay:study.x?'median':'none'});
        render();root.querySelector('.builder-result')?.focus();return;
      }
      if(b.hasAttribute('data-swap-axes')&&q.type==='Scatter'&&axes().includes(q.x)){
        [q.key,q.x]=[q.x,q.key];
        align();render();root.querySelector('[data-swap-axes]')?.focus();return;
      }
      if(b.hasAttribute('data-owner-shift')){
        Object.assign(q,{subject:'owner',compareOwner:true,tab:'Create',key:'tradeChange',type:'Bars',subset:'all',group:'all',order:'high'});
        render();return;
      }
      if(b.hasAttribute('data-builder-activity')){await readSubject(false,true);return;}
      if(b.hasAttribute('data-compare-owners')){await compareOwnerSeasons();return;}
      if(b.hasAttribute('data-read-subject')||b.hasAttribute('data-prior-season')){await readSubject(b.hasAttribute('data-prior-season'));return;}
      if(b.hasAttribute('data-rank-years')){
        const current=archive;
        await loadRankPanels(b,focus,current?.payload?.edition,()=>active()&&archive===current&&q.id==='rise'&&q.tab==='Explore',render);
        return;
      }
      if(b.hasAttribute('data-load-lens')){
        const id=q.id;
        b.disabled=true;
        try {
          const payload=frames.get('player')||await api('/api/league/value-lenses');
          const served=payload.presentation_continuity?.served_league_state_id || payload.league_state_id || payload.stateId;
          if(!data.generation || served!==stateId || (payload.publication_generation_id||payload.generation)!==data.generation)
            throw new Error('This comparison has no matching published evidence.');
          lenses[id]=payload;frames.set('player',payload);
        }catch(error){lenses[id]={error:error.message};}
        render();
        return;
      }
      if(b.hasAttribute('data-archive')||b.hasAttribute('data-regular-season')){
        const ranksOnly=b.hasAttribute('data-regular-season');
        if(pending || !Number.isInteger(year) || year<data.season-11 || year>data.season)return;
        const id=q.id, selected=year;
        pending=true;historyError='';render();
        try{
          const response=await api(history.endpoint(id,selected)+'?state_id='+encodeURIComponent(stateId)+(ranksOnly?'&rank_panel=true':id==='genealogy'?'&include_family=true':''),{method:'POST'});
          const payload=ranksOnly?{edition:{season:selected,scoringRanks:[response.panel]}}:response;
          if(active() && year===selected){
            if(response.familyUnavailable)historyError=response.familyUnavailable;
            if(history.source(id)==='trades'){frames.set('receipts/'+selected,payload);if(payload.selections)frames.set('draft-rights/'+selected,payload);}
            else if(payload.edition?.scoringRanks?.length){
              const panel=payload.edition.scoringRanks.find(p=>p.year===selected);
              if(panel?.teams.every(t=>t.ranks))frames.set('season/'+selected,{panels:[panel]});
            }
            archive={key:history.source(id)+'/'+selected,payload,ranksOnly};focus={minRankYear:data.season-11,activeSeason:data.season,requestedRight:focus.requestedRight,asset:focus.requestedRight?.id};}
        }catch(error){if(active() && q.id===id && year===selected)historyError=error.message;}
        finally{pending=false;render();}
        return;
      }
      if(b.hasAttribute('data-pin')){
        const i=Number(b.dataset.pin);await editShelf(items=>{items[i].pinned=!items[i].pinned;items.sort((a,b)=>Number(b.pinned)-Number(a.pinned));});return;
      }
      if(b.hasAttribute('data-inspect-frozen')){
        inspectedFreeze=inspectedFreeze===Number(b.dataset.inspectFrozen)?-1:Number(b.dataset.inspectFrozen);
        render();root.querySelector('[data-inspect-frozen="'+b.dataset.inspectFrozen+'"]')?.focus();return;
      }
      if(b.hasAttribute('data-save-exhibit')){await saveView(q.id);return;}
      if(b.hasAttribute('data-reload-library')||b.dataset.tab==='Collect'){
        q.tab='Collect';libraryMessage='';render();
        try{await openCollection();}catch(err){libraryMessage=err.message;}
        render();return;
      }
      if(b.hasAttribute('data-graphic')){
        const {rows,labels}=chartData(), metric=metrics[q.key];
        const panelYears=q.subject==='season'?frames.get(frameKey())?.panels.map(p=>p.year):null;
        const period=(weekly()?' · covered weeks '+data.weeks.filter(w=>w<=Number(q.week)).join(','):'')+
          (panelYears?.length>1?' · seasons '+panelYears.join(', '):'')+(q.subject==='owner'&&q.compareOwner?' · compared with '+(Number(q.archiveYear)-1):'')+
          (q.group==='all'?'':' · '+q.group);
        exportGraphic(metric.label+' ('+metric.unit+')','FSFFL NEXT · '+data.league+' · '+(isArchive()?q.archiveYear:data.season)+' · '+(isArchive()?'season archive':data.asOf.slice(0,10))+' · '+metric.basis+period+(q.subset!=='all'?' · '+(subjects().find(t=>t.id===q.subset)?.name||'Unmatched'):''),labels,rows,q.type,equality(),q.overlay==='median');
        return;
      }
      if(b.hasAttribute('data-export-frozen')){
        const item=saved[Number(b.dataset.exportFrozen)],f=item?.frozen;
        if(f)exportRows([...f.labels,'Entity ID','Observed as of','State','Publication'],
          f.rows.map((row,i)=>[...row,f.entity_ids?.[i]||'',f.as_of,item.stateId,item.generation||'']),
          'fsffl-frozen-'+f.as_of.slice(0,10)+'.csv');
        return;
      }
      if(b.hasAttribute('data-export')){
        const {rows,labels}=chartData();
        const isWeekly=weekly();
        exportRows([...labels,'Unit','League','Franchise filter','Season','Cutoff','Basis','Definition','Covered weeks','State','Publication','Metric version'],
          rows.map(row=>[...row,metrics[q.key].unit,data.league,q.subset==='all'?'All franchises':subjects().find(t=>t.id===q.subset)?.name||'Unmatched',isArchive()?q.archiveYear:data.season,isArchive()?'Season archive':data.asOf,
            metrics[q.key].basis,metrics[q.key].definition,
            isWeekly?data.weeks.filter(w=>w<=Number(q.week)).join(' '):'',data.stateId,data.generation,data.version]));
        return;
      }
      if(b.hasAttribute('data-builder-all')||b.dataset.builderTeam){
        q.subset=b.dataset.builderTeam||'all';
        q.type=b.dataset.builderTeam&&canTrend()?'Trend':'Bars';
        render();root.querySelector('.builder-result')?.focus();return;
      }
      if(b.dataset.discoveryAction){
        const trend=b.dataset.discoveryAction==='trend';
        Object.assign(q,{tab:'Create',subject:'franchise',group:'all',subset:trend?b.dataset.subject:'all',
          key:trend?'allPlay':'titleOdds',x:trend?'':'starterPoints',type:trend?'Trend':'Scatter'});
      }
      else if(b.hasAttribute('data-weekly-chart'))Object.assign(q,{tab:'Create',subject:'franchise',group:'all',subset:q.team,key:'wins',type:'Trend'});
      else if(b.dataset.tab)q.tab=b.dataset.tab;
      else if(b.dataset.exhibit==='outlook'&&b.dataset.discoveryTeam){q.tab='Create';q.subject='franchise';q.key='winsSpread';q.type='Bars';q.subset='all';q.group='all';q.order='high';}
      else if(b.dataset.exhibit){if(b.dataset.discoveryTeam)q.team=b.dataset.discoveryTeam;q.id=b.dataset.exhibit;q.tab='Explore';}
      else if(b.hasAttribute('data-freeze')){await saveView('',true);return;}
      else if(b.hasAttribute('data-save')){await saveView();return;}
      else if(b.hasAttribute('data-open')){
        const s=saved[Number(b.dataset.open)];
        if(s.type==='Exhibit'){
          if(!Object.hasOwn(exhibits,s.exhibit))return;
          Object.assign(q,{tab:'Explore',id:s.exhibit,team:data.teams.some(t=>t.id===s.subset)?s.subset:managed,week:String(Math.min(data.cutoff,Number(s.week)))});
          year=Number(s.archiveYear);
        }else{
          Object.assign(q,{subject:s.subject,compareOwner:false,draftSource:s.draftSource||'rights',overlay:s.overlay||'none',key:s.key,x:s.x,type:s.type,week:String(Math.min(data.cutoff,Number(s.week))),order:s.order,subset:s.subset,group:s.group,archiveYear:s.archiveYear,tab:'Create'});
          if(q.subject!=='franchise'){
            const originalGroup=q.group;
            await readSubject();
            if(!active())return;
            if(q.subject==='owner'&&s.firstYear&&Number(s.firstYear)===Number(s.archiveYear)-1)await compareOwnerSeasons();
            if(q.subject==='season'){
              if(['deals','firstsIn','firstsOut','activityRank'].some(k=>k===s.key||k===s.x)&&frames.has(frameKey())&&!frames.get(frameKey()).panels.at(-1).teams.every(t=>t.ranks?.deals!=null))await readSubject(false,true);
              const cached=frames.get(frameKey());
              if(cached)frames.set(frameKey(),{panels:cached.panels.filter(p=>p.year>=Number(s.firstYear||s.archiveYear))});
              let first=frames.get(frameKey())?.panels?.[0];
              while(first?.previous && first.year>Number(s.firstYear||s.archiveYear) && !sourceError){
                const previous=first.year;
                await readSubject(true);
                first=frames.get(frameKey())?.panels?.[0];
                if(!first||first.year>=previous)break;
              }
            }
            q.group=originalGroup;q.key=s.key;q.x=s.x;q.type=s.type;
          }
          if(q.subject==='franchise'&&q.subset!=='all'&&!data.teams.some(t=>t.id===q.subset))q.subset='all';
        }
      }
      else if(b.hasAttribute('data-remove')){const i=Number(b.dataset.remove);await editShelf(items=>items.splice(i,1));return;}
      else return;
      render();root.querySelector('nav [aria-pressed="true"]')?.focus();
    };
    render();
  };
})();
