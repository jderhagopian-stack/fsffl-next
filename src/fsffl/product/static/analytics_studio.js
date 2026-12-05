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
    if (['rosterAge','starterAge','pointsAge'].includes(key)) return team.lineup?.[key];
    if (key === 'share') {
      const cohort = production(team);
      return cohort ? Math.max(...cohort.rows.map(p=>p.points))*100/cohort.total : null;
    }
    const weeks = team.weeks.filter(w=>w.week<=through);
    if (!weeks.length || data.teams.length < 2) return null;
    if (key === 'wins') return weeks.reduce((sum,w)=>sum+(w.result==='W'?1:w.result==='T'?.5:0),0);
    if (key === 'allPlay') return weeks.reduce((sum,w)=>sum+w.credit,0)/(data.teams.length-1);
    return null;
  }
  function bars(rows,unit) {
    const max = Math.max(0,...rows.map(r=>Number.isFinite(r[1]) ? r[1] : 0));
    return '<dl class="studio-bars">'+rows.map(([label,n])=>'<div><dt>'+esc(label)+'</dt><dd><strong>'+esc(num(n))+(Number.isFinite(n)?' '+esc(unit):'')+'</strong><span aria-hidden="true"><i style="width:'+(max && Number.isFinite(n)?100*n/max:0)+'%"></i></span></dd></div>').join('')+'</dl>';
  }
  window.fsfflLineupBrief = view => {
    const starters=(view.players||[]).filter(p=>p.projected_starter).map(p=>({
      id:p.player_id,name:p.full_name,position:p.position,points:p.season_fantasy_points_projection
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
    return '<section class="lineup-brief"><p class="figure-unit">Projected starters · Season points</p><h3>'+esc(headline)+'</h3>'+
      '<div class="production-band" aria-hidden="true">'+rooms.map(([pos,total])=>'<i class="pos-'+positionClass(pos)+'" style="width:'+share(total)+'%"></i>').join('')+'</div>'+
      '<div class="production-key">'+rooms.map(([pos,total])=>'<span><i class="pos-'+positionClass(pos)+'"></i>'+esc(pos)+' <b>'+num(share(total))+'%</b></span>').join('')+'</div>'+
      '<details><summary>See the starters</summary><div class="studio">'+anatomy({id:view.team_id,name:view.display_name,lineup:{starters}})+'</div></details></section>';
  };
  window.fsfflStudioFranchise = view => {
    const roster=view.players || [], starters=roster.filter(p=>p.projected_starter);
    const rows=[
      ['Roster',roster.length>0 && view.known_age_count===roster.length ? view.roster_average_age : null],
      ['Projected starters',starters.length>0 && view.known_starter_age_count===starters.length ? view.starter_average_age : null]
    ];
    return '<section class="studio"><header><p>Franchise HQ</p><h2>How old is your starting lineup?</h2></header><section>'+
      bars(rows,'years')+'<button data-open-studio>Explore Analytics Studio</button></section></section>';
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
  function lineupTiles(team,cohort,groups) {
    const positive=[...groups].filter(([,points])=>points>0);
    const controls=positive.map(([position,points])=>
      `<option value="${esc(position)}">${esc(position)} · ${num(100*points/cohort.total)}% of points</option>`).join('');
    return '<div class="anatomy-canvas"><label>Position group<select data-anatomy-focus><option value="">All starters</option>'+controls+'</select></label>'+
      '<div class="studio-treemap" aria-label="Projected full-season points grouped by position and starter">'+positive.map(([pos,n])=>{
        const tiles=cohort.rows.filter(p=>p.position===pos && p.points>0).map(p=>
          '<button type="button" data-player-intelligence-id="'+esc(p.id)+'" data-pi-owner-team-id="'+esc(team.id)+
          '" style="height:'+100*p.points/n+'%" aria-label="'+esc(p.name)+' · '+num(p.points)+' points">'+
          '<span>'+esc(p.name)+'</span><small>'+esc(pos)+' · '+num(p.points)+' pts</small></button>').join('');
        return '<div data-anatomy-room="'+esc(pos)+'" style="width:'+100*n/cohort.total+'%">'+tiles+'</div>';
      }).join('')+'</div></div>';
  }
  document.addEventListener('change',event=>{
    if(!event.target.matches('[data-anatomy-focus]'))return;
    for(const room of event.target.closest('.anatomy-canvas').querySelectorAll('[data-anatomy-room]')){
      room.hidden=Boolean(event.target.value && room.dataset.anatomyRoom!==event.target.value);
      room.classList.toggle('solo',room.dataset.anatomyRoom===event.target.value);
    }
  });
  function anatomy(team) {
    const cohort = production(team);
    if (!cohort) return '<p>A complete projected lineup with nonnegative season points and a positive total is needed to show shares.</p>';
    const groups = positionTotals(cohort);
    return '<p>'+esc(team.name)+' · '+cohort.rows.length+' projected starters · '+num(cohort.total)+' full-season points</p>'+
      lineupTiles(team,cohort,groups)+
      bars([...groups],'pts')+'<details><summary>Inspect starter contributions</summary>'+playerList(team,cohort)+'</details>';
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
  function scatter(rows,xLabel,yLabel,subject='franchises') {
    const points=rows.filter(([,x,y])=>Number.isFinite(x)&&Number.isFinite(y));
    if(!points.length)return '<p>No matched '+esc(subject)+' at this cutoff.</p>';
    const limit=Math.max(1,...points.flatMap(([,x,y])=>[x,y]));
    const x=n=>44+250*n/limit, y=n=>174-150*n/limit;
    return '<figure class="studio-scatter"><figcaption>'+esc(yLabel)+' by '+esc(xLabel)+'</figcaption>'+
      '<svg viewBox="0 0 320 216" role="img" aria-label="'+esc(yLabel+' by '+xLabel)+'">'+
      '<path d="M44 24V174H294" fill="none" stroke="#52657b"/><path d="M44 174L294 24" stroke="#92a4bd" stroke-dasharray="4 4"/>'+
      '<text x="28" y="184">0</text><text x="39" y="27" text-anchor="end">'+num(limit)+'</text><text x="278" y="195">'+num(limit)+'</text>'+axisNames(xLabel,yLabel)+
      points.map(([name,a,b],index)=>'<circle data-scatter-point="'+index+'" r="4" cx="'+x(a)+'" cy="'+y(b)+'" fill="#225bd5"><title>'+esc(name)+' · '+num(a)+' / '+num(b)+'</title></circle>').join('')+
      '</svg><label>Inspect '+esc(subject)+'<select data-scatter-select><option value="">Choose one</option>'+
      points.map(([name,a,b],index)=>'<option value="'+index+'">'+esc(name)+' · '+num(a)+' / '+num(b)+'</option>').join('')+
      '</select></label><small>Dashed line: equal values. '+points.length+' of '+rows.length+' '+esc(subject)+' have both measures.</small></figure>';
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
  function exportGraphic(title,basis,labels,rows,encoding) {
    const caption=[];
    for(const word of basis.split(' ')){
      const last=caption.length-1;
      if(last<0 || caption[last].length+word.length>82)caption.push(word);
      else caption[last]+=' '+word;
    }
    const offset=18*(caption.length-1);
    const width=760, rowHeight=30, chartY=128+offset, hasPlot=['Scatter','Trend'].includes(encoding);
    const height=chartY+(hasPlot?220:0)+(rows.length+1)*rowHeight+22;
    const text=(x,y,label,size=15)=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'">'+esc(label)+'</text>';
    const max=Math.max(1,...rows.map(r=>Number.isFinite(r.at(-1))?r.at(-1):0));
    let content=text(22,36,title,24)+caption.map((line,i)=>text(22,65+18*i,line,13)).join('');
    if(hasPlot){
      content+=text(22,96+offset,encoding==='Trend'?(labels[1]+' by covered week'):labels[2]+' by '+labels[1],14);
      const plot=(encoding==='Trend'?trend(rows,labels[1]):scatter(rows,labels[1],labels[2])).match(/<svg[^>]*>([\s\S]*)<\/svg>/);
      if(plot)content+='<svg x="22" y="'+(103+offset)+'" width="320" height="216" viewBox="0 0 320 216">'+plot[1]+'</svg>';
    }
    const y0=chartY+(hasPlot?220:0);
    content+=text(22,y0,labels[0])+text(330,y0,labels.slice(1).join(' / '));
    rows.forEach(([name,...values],i)=>{
      const y=y0+rowHeight*(i+1);
      if(encoding==='Bars' && Number.isFinite(values[0]))content+='<rect x="480" y="'+(y-12)+'" width="'+(250*values[0]/max)+'" height="12" fill="#225bd5"/>';
      content+=text(22,y,name)+text(330,y,values.map(num).join(' / '));
    });
    const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'" viewBox="0 0 '+width+' '+height+'"><title>'+esc(title)+'</title><rect width="100%" height="100%" fill="white"/><g font-family="sans-serif" fill="#0b1f44">'+content+'</g></svg>';
    download('fsffl-chart.svg',new Blob([svg],{type:'image/svg+xml'}));
  }
  function exportRows(headers,rows) {
    const cell=v=>{
      const text=String(v??'');
      const safe=typeof v==='string' && /^[\s]*[=+@-]/.test(text) ? "'"+text : text;
      return '"'+safe.replaceAll('"','""')+'"';
    };
    const csv=[headers,...rows].map(r=>r.map(cell).join(',')).join('\r\n');
    download('fsffl-studio.csv',new Blob([csv],{type:'text/csv;charset=utf-8'}));
  }
  window.fsfflWeeklyCover = async function(root,context) {
    if(!root || !context?.team_id || !context.state_id)return;
    const {state_id,league_id,team_id,user_id}=context;
    const generationOf=scope=>scope?.capability_readiness?.publication?.generation_id || scope?.publication_generation_id;
    const generation=generationOf(context);
    let data;
    try{data=await api('/api/analytics/studio?state_id='+encodeURIComponent(state_id));}catch{return;}
    if(!root.isConnected || state.route!=='reports' || state.context?.user_id!==user_id ||
        state.context?.state_id!==state_id || state.context?.league_id!==league_id || state.context?.team_id!==team_id ||
        data?.stateId!==state_id || data.leagueId!==league_id || generationOf(state.context)!==generation ||
        (generation && data.generation!==generation) || !Array.isArray(data.missingWeeks) || data.missingWeeks.length)return;
    const team=data.teams.find(t=>t.id===team_id);
    const weeks=team?.weeks;
    if(!weeks?.length || weeks.length!==data.weeks.length || weeks.some(w=>!['W','L','T'].includes(w.result)))return;
    const counts=key=>weeks.filter(w=>w.result===key).length;
    const record=counts('W')+'–'+counts('L')+(counts('T')?'–'+counts('T'):'');
    root.innerHTML='<b>'+esc(team.name)+' · '+record+'</b><span>Through Week '+esc(weeks.at(-1).week)+'</span><span class="week-form">'+
      weeks.map(w=>'<i class="form-'+w.result+'" title="Week '+esc(w.week)+'">'+w.result+'</i>').join('')+'</span>';
  };
  let collection=null;
  function selectNetworkNode(event,host){
    const node=event.target.closest('[data-partner-node]');
    if(!node)return false;
    event.preventDefault();
    const control=host.querySelector('[data-history-focus="partner"]');
    control.value=node.dataset.partnerNode;
    control.dispatchEvent(new Event('change',{bubbles:true}));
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
          const response=await api('/api/reports/championship/'+year+'?rank_panel=true&state_id='+encodeURIComponent(context.state_id),{method:'POST'});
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
          options.focus[key]=event.target.value;draw();body.querySelector('[data-history-focus="'+key+'"]')?.focus();return;
        }
        for(const key of ['networkMode','assetType','championYear','dimension']){
          if(!Object.hasOwn(event.target.dataset,key))continue;
          if(key==='networkMode')delete options.focus.partner;
          options[key]=key==='championYear'?Number(event.target.value):event.target.value;
          const selector=event.target.getAttributeNames().find(name=>name.startsWith('data-'));
          draw();body.querySelector('['+selector+']')?.focus();break;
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
      target.querySelector('summary')?.focus();
    }
    return true;
  }
  window.fsfflOpenStudio = async function(root,context,historyLanding=false) {
    const stateId=context.state_id, league=context.league_id, managed=context.team_id;
    const account=context.user_id;
    const active=()=>state.context?.user_id===account && root.isConnected && state.route==='reports' && state.context?.state_id===stateId && state.context?.league_id===league && state.context?.team_id===managed;
    let data;
    try {data=await api('/api/analytics/studio?state_id='+encodeURIComponent(stateId));}
    catch(error){if(active())root.textContent=error.message;return;}
    if (!active() || data.stateId!==stateId || data.leagueId!==league || (context.publication_generation_id && data.generation!==context.publication_generation_id)) return;
    const initialKey=data.teams.some(t=>Number.isFinite(t.lineup?.pointsAge))?'pointsAge':data.weeks.length?'wins':'pointsAge';
    const q={tab:historyLanding?'Explore':'Discover',id:historyLanding?'rise':'age',key:initialKey,team:managed||data.teams[0]?.id,week:String(data.cutoff),type:'Bars',subset:'all',order:'high'};
    const scope=JSON.stringify([account,league,stateId,data.generation]);
    if(collection?.scope!==scope)collection={scope,saved:[]};
    const saved=collection.saved;
    const metrics=data.metrics;
    const weekly=()=>['wins','allPlay'].includes(q.key);
    const canTrend=()=>weekly() && q.subset!=='all' && data.weeks.length>0;
    function chartData(){
      if(q.type==='Trend' && canTrend()){
        const team=data.teams.find(t=>t.id===q.subset);
        const covered=new Set(data.weeks);
        const rows=Array.from({length:Number(q.week)},(_,i)=>[i+1,covered.has(i+1)?value(team,q.key,data,i+1):null]);
        return {rows,labels:['Week',metrics[q.key].label]};
      }
      const pair=q.type==='Scatter'?metrics[q.key].pair:null;
      const series=data.teams.filter(t=>q.subset==='all'||t.id===q.subset).map(t=>({
        id:t.id,row:[t.name,...(pair?[value(t,pair,data,Number(q.week))]:[]),value(t,q.key,data,Number(q.week))]
      }));
      series.sort(({row:a},{row:b})=>{
        if(q.order==='name')return a[0].localeCompare(b[0]);
        if(a.at(-1)==null || b.at(-1)==null)return Number(a.at(-1)==null)-Number(b.at(-1)==null);
        return q.order==='low'?a.at(-1)-b.at(-1):b.at(-1)-a.at(-1);
      });
      return {rows:series.map(entry=>entry.row),teamIds:series.map(entry=>entry.id),labels:['Franchise',...(pair?[metrics[pair].label]:[]),metrics[q.key].label]};
    }
    function rankedBars(rows,ids,unit){
      const max=Math.max(0,...rows.map(r=>Number.isFinite(r[1])?r[1]:0));
      return '<div class="builder-bars">'+rows.map(([label,v],i)=>
        `<button data-builder-team="${esc(ids[i])}" title="Inspect ${esc(label)}"><span>${esc(label)}</span><i><em style="width:${max&&Number.isFinite(v)?100*v/max:0}%"></em></i><b>${esc(num(v))} ${Number.isFinite(v)?esc(unit):''}</b></button>`).join('')+'</div>';
    }
    const history=window.fsfflStudioHistory;
    let archive=null, pending=false, historyError='';
    let year=data.season-1, networkMode='owner', assetType='picks', championYear=null, dimension='allPlay';
    let focus={minRankYear:data.season-11};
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
      return '<label>Archive season<input type="number" data-season min="'+(data.season-11)+'" max="'+data.season+'" value="'+year+'"></label> '+
        '<button data-archive '+(pending?'disabled':'')+'>'+(pending?'Reading archive…':'Open season evidence')+'</button>'+
        (q.id==='rise'?'<button data-regular-season '+(pending?'disabled':'')+'>Open regular-season ranks only</button>':'')+
        (historyError?'<p role="status">'+esc(historyError)+'</p>':'')+
        (loaded?history.render(q.id,archive.payload,{esc,table,bars,num,focus,networkMode,assetType,championYear,dimension}):'<p>Opening a season reads its existing report or requests the linked evidence.</p>');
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
    let advancedOpen=false;
    function render(){
      if(!active())return;
      const team=data.teams.find(t=>t.id===q.team)||data.teams[0];
      if(!team){root.textContent='Connect a league with a roster to explore its evidence.';return;}
      let body='';
      const week=Number(q.week);
      const weeks=select('week','Through week',[...new Set([...data.weeks,data.cutoff])].map(w=>[String(w),String(w)]),q.week);
      if(q.tab==='Discover') {
        body='<div class="gallery-intro"><small>'+esc(data.season)+' · League intelligence</small><h3>Featured discoveries</h3></div>'+gallery(team,week)+'<h3 class="gallery-archive-title">From the archive</h3>'+archiveGallery()+'<details class="studio-library"><summary>All exhibits</summary>'+
          '<div class="studio-cards">'+Object.entries(exhibits).filter(([id])=>!(id in history.titles)).map(([id,title])=>'<button data-exhibit="'+id+'">'+esc(title)+' <span aria-hidden="true">↗</span></button>').join('')+'</div></details>';
      } else if(q.tab==='Explore') {
        body=select('id','Exhibit',Object.entries(exhibits),q.id)+
          (['age','anatomy','positions','market','picks'].includes(q.id)?select('team','Franchise',data.teams.map(t=>[t.id,t.name]),team.id):'')+
          (q.id==='standings'?weeks:'')+'<h3>'+esc(exhibits[q.id])+'</h3>'+(q.id in history.titles?historical():['positions','market'].includes(q.id)?lensView():exhibit(data,team,q.id,week));
      } else if(q.tab==='Create') {
        const {label:title,unit}=metrics[q.key], {rows,labels,teamIds}=chartData();
        const values=table(labels,rows.map(([name,...ns])=>[name,...ns.map(num)]));
        const graphic=q.type==='Table'?values:
          (q.type==='Bars'?rankedBars(rows,teamIds,unit):q.type==='Scatter'?scatter(rows,labels[1],labels[2]):trend(rows,'Cumulative '+title.toLowerCase()+' across covered weeks',title))+
          '<details><summary>View chart data</summary>'+values+'</details>';
        const primary=select('key','Compare franchises by',Object.entries(metrics).map(([id,m])=>[id,m.label]),q.key)+
          select('type','Display',[['Bars','Bars'],['Table','Table'],...(metrics[q.key].pair?[['Scatter','Matched scatter']]:[]),...(canTrend()?[['Trend','Weekly trend']]:[])],q.type);
        const advanced='<details class="studio-advanced" '+(advancedOpen?'open':'')+'><summary>Franchise, order and cutoff</summary><div class="studio-filter-grid">'+select('subset','Franchises',[['all','All franchises'],...data.teams.map(t=>[t.id,t.name])],q.subset)+
          (q.type==='Trend'?'':select('order','Order',[['high','Highest first'],['low','Lowest first'],['name','Franchise name']],q.order))+
          (weekly()?weeks:'');
        const subject=q.subset==='all'?'All franchises':data.teams.find(t=>t.id===q.subset)?.name;
        body=`<div class="chart-workbench"><figure class="builder-result" tabindex="-1"><small>Chart Builder · ${esc(data.season)}</small><figcaption>${esc(title)}</figcaption>
          <p>${esc(subject)} · ${esc(unit)}${weekly()?' · Through Week '+esc(q.week):''}</p>${q.subset==='all'?'':'<button class="builder-reset" data-builder-all>All franchises ↗</button>'}<div class="builder-palette">${primary}</div>${graphic}</figure>
          <aside class="chart-settings"><h4>Chart options</h4>${advanced}</div></details>
          <details><summary>Measure and coverage</summary><p>${esc(metrics[q.key].definition)}</p>${weekly()?coverage(data,week):''}</details>
          <div class="builder-actions"><button data-save>Save to collection</button><button data-export>Download CSV</button><button data-graphic>Download chart</button></div></aside></div>`;
      } else {
        body='<h3>Your collection</h3><p>Chart settings are held in this browser session for this account and publication. Reloading the page clears them.</p>'+
          (saved.length?saved.map((s,i)=>'<article class="studio-saved"><button data-open="'+i+'">'+esc(s.name||metrics[s.key].label)+' · '+esc(s.type)+'</button> '+
            '<button aria-pressed="'+Boolean(s.pinned)+'" data-pin="'+i+'">'+(s.pinned?'Unpin':'Pin')+'</button> <button data-remove="'+i+'">Remove</button>'+
            '<label>Chart name<input data-name="'+i+'" maxlength="80" value="'+esc(s.name||metrics[s.key].label)+'"></label></article>').join(''):'<p>Save a comparison from Chart Builder to revisit it here.</p>');
      }
      root.innerHTML='<header><p>'+esc(data.league)+' · '+esc(data.season)+'</p><h2>Analytics Studio</h2><small>State as of '+esc(data.asOf.slice(0,10))+'</small></header><nav aria-label="Studio views">'+
        ['Discover','Explore','Create','Collect'].map(t=>'<button aria-pressed="'+(q.tab===t)+'" data-tab="'+t+'">'+t+'</button>').join('')+'</nav><section>'+body+'</section>';

    }
    root.onchange=e=>{
      if(e.target.dataset.historyFocus){
        const key=e.target.dataset.historyFocus;
        focus[key]=e.target.value;render();root.querySelector('[data-history-focus="'+key+'"]')?.focus();return;
      }
      if(e.target.matches('[data-scatter-select]')){
        for(const dot of e.target.closest('figure').querySelectorAll('[data-scatter-point]')){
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
        render();root.querySelector(control)?.focus();return;
      }
      if(e.target.hasAttribute('data-asset-type')){assetType=e.target.value;render();root.querySelector('[data-asset-type]')?.focus();return;}
      if(e.target.hasAttribute('data-network-mode')){networkMode=e.target.value;delete focus.partner;render();root.querySelector('[data-network-mode]')?.focus();return;}
      if(e.target.hasAttribute('data-name')){
        saved[Number(e.target.dataset.name)].name=e.target.value.trim().slice(0,80);render();return;
      }
      if(e.target.hasAttribute('data-season')){
        if(e.target.reportValidity()){year=Number(e.target.value);historyError='';render();}
        return;
      }
      if(e.target.dataset.choice){advancedOpen=Boolean(root.querySelector('.studio-advanced')?.open);q[e.target.dataset.choice]=e.target.value;if((q.type==='Scatter'&&!metrics[q.key].pair)||(q.type==='Trend'&&!canTrend()))q.type='Bars';render();root.querySelector('[data-choice="'+e.target.dataset.choice+'"]')?.focus();}};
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
      if(b.hasAttribute('data-rank-years')){
        const current=archive;
        await loadRankPanels(b,focus,current?.payload?.edition,()=>active()&&archive===current&&q.id==='rise'&&q.tab==='Explore',render);
        return;
      }
      if(b.hasAttribute('data-load-lens')){
        const id=q.id;
        b.disabled=true;
        try {
          const payload=await api('/api/league/value-lenses');
          const served=payload.presentation_continuity?.served_league_state_id || payload.league_state_id || payload.stateId;
          if(!data.generation || served!==stateId || (payload.publication_generation_id||payload.generation)!==data.generation)
            throw new Error('This comparison has no matching published evidence.');
          lenses[id]=payload;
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
          const response=await api(history.endpoint(id,selected)+'?state_id='+encodeURIComponent(stateId)+(ranksOnly?'&rank_panel=true':''),{method:'POST'});
          const payload=ranksOnly?{edition:{season:selected,scoringRanks:[response.panel]}}:response;
          if(active() && year===selected){archive={key:history.source(id)+'/'+selected,payload,ranksOnly};focus={minRankYear:data.season-11};}
        }catch(error){if(active() && q.id===id && year===selected)historyError=error.message;}
        finally{pending=false;render();}
        return;
      }
      if(b.hasAttribute('data-pin')){
        const item=saved[Number(b.dataset.pin)];item.pinned=!item.pinned;
        saved.sort((a,b)=>Number(Boolean(b.pinned))-Number(Boolean(a.pinned)));render();return;
      }
      if(b.hasAttribute('data-graphic')){
        const {rows,labels}=chartData(), metric=metrics[q.key];
        const period=['wins','allPlay'].includes(q.key)?' · covered weeks '+data.weeks.filter(w=>w<=Number(q.week)).join(','):'';
        exportGraphic(metric.label+' ('+metric.unit+')','FSFFL NEXT · '+data.league+' · '+data.season+' · '+data.asOf.slice(0,10)+' · '+metric.basis+period+(q.subset!=='all'?' · '+data.teams.find(t=>t.id===q.subset).name:''),labels,rows,q.type);
        return;
      }
      if(b.hasAttribute('data-export')){
        const {rows,labels}=chartData();
        const isWeekly=['wins','allPlay'].includes(q.key);
        exportRows([...labels,'Unit','League','Franchise filter','Season','Cutoff','Basis','Definition','Covered weeks','State','Publication','Metric version'],
          rows.map(row=>[...row,metrics[q.key].unit,data.league,q.subset==='all'?'All franchises':data.teams.find(t=>t.id===q.subset).name,data.season,data.asOf,
            metrics[q.key].basis,metrics[q.key].definition,
            isWeekly?data.weeks.filter(w=>w<=Number(q.week)).join(' '):'',data.stateId,data.generation,data.version]));
        return;
      }
      if(b.hasAttribute('data-builder-all')||b.dataset.builderTeam){
        q.subset=b.dataset.builderTeam||'all';
        q.type=b.dataset.builderTeam&&weekly()&&data.weeks.length?'Trend':'Bars';
        render();root.querySelector('.builder-result')?.focus();return;
      }
      if(b.hasAttribute('data-weekly-chart'))Object.assign(q,{tab:'Create',subset:q.team,key:'wins',type:'Trend'});
      else if(b.dataset.tab)q.tab=b.dataset.tab;
      else if(b.dataset.exhibit){q.id=b.dataset.exhibit;q.tab='Explore';}
      else if(b.hasAttribute('data-save')){if(!saved.some(s=>s.key===q.key&&s.type===q.type&&s.week===q.week&&s.order===q.order&&s.subset===q.subset))saved.push({key:q.key,type:q.type,week:q.week,order:q.order,subset:q.subset});q.tab='Collect';}
      else if(b.hasAttribute('data-open')){const {key,type,week,order,subset}=saved[Number(b.dataset.open)];Object.assign(q,{key,type,week,order,subset,tab:'Create'});}
      else if(b.hasAttribute('data-remove'))saved.splice(Number(b.dataset.remove),1);
      else return;
      render();root.querySelector('nav [aria-pressed="true"]')?.focus();
    };
    render();
  };
})();
