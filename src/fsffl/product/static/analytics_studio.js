// The query string provides a reversible beta opt-in across existing shell routes.
window.fsfflStudioEnabled = new URLSearchParams(location.search).get('experience') === '2';
(() => {
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num = value => Number.isFinite(value) ? value.toLocaleString(undefined,{maximumFractionDigits:1}) : 'Unavailable';
  const metrics = {
    rosterAge: ['Roster age', 'years'], starterAge: ['Starter age', 'years'], pointsAge: ['Age of projected points', 'years'],
    wins: ['Head-to-head wins', 'wins'], allPlay: ['All-play wins', 'wins'], share: ['Largest starter share', '%']
  };
  const exhibits = {age:'The Age of Your Points', standings:'The Alternate Standings', anatomy:'Franchise Anatomy',
    exposure:'Production Concentration', positions:'Positional Power Map', market:'Where the Market Disagrees', picks:'Draft Capital Calendar', ...window.fsfflStudioHistory.titles};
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
  window.fsfflStudioFranchise = view => {
    const roster=view.players || [], starters=roster.filter(p=>p.projected_starter);
    const rows=[
      ['Roster',roster.length>0 && view.known_age_count===roster.length ? view.roster_average_age : null],
      ['Projected starters',starters.length>0 && view.known_starter_age_count===starters.length ? view.starter_average_age : null]
    ];
    return '<section class="studio"><header><p>Franchise HQ</p><h2>Where youth meets your lineup</h2></header><section>'+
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
  function anatomy(team) {
    const cohort = production(team);
    if (!cohort) return '<p>A complete projected lineup with nonnegative season points and a positive total is needed to show shares.</p>';
    const groups = new Map();
    for (const p of cohort.rows) groups.set(p.position,(groups.get(p.position)||0)+p.points);
    return '<p>'+esc(team.name)+' · '+cohort.rows.length+' projected starters · '+num(cohort.total)+' full-season points</p>'+
      '<div class="studio-mosaic" aria-hidden="true">'+[...groups].filter(([,n])=>n>0).map(([pos,n])=>
        '<span style="width:'+100*n/cohort.total+'%">'+esc(pos)+'</span>').join('')+'</div>'+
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
        bars(['rosterAge','starterAge','pointsAge'].map(k=>[metrics[k][0],team.lineup?.[k]]),'yr')+
        '<details><summary>How the ages compare</summary><p>Each rostered player counts once in roster age. Starter age uses the projected lineup. Production age weights those starters by their full-season projected points.</p></details>';
      case 'standings': return coverage(data,through)+table(['Franchise','H2H wins','All-play wins'],
        data.teams.map(t=>[t.name,num(value(t,'wins',data,through)),num(value(t,'allPlay',data,through))]));
      case 'anatomy': return anatomy(team);
      case 'exposure': return '<p>Largest individual share of a team’s projected starting points over the full NFL season.</p>'+bars(comparisons(data,'share',through),'%');
      case 'picks': {
        const rows=data.picks.filter(p=>p.owner===team.id).sort((a,b)=>a.year-b.year||a.round-b.round);
        const names=new Map(data.teams.map(t=>[t.id,t.name]));
        return '<p>Recorded draft rights held by '+esc(team.name)+'. '+data.picks.filter(p=>!p.owner).length+' rights have unresolved ownership.</p>'+
          (rows.length ? table(['Class','Round','Origin','Window'],rows.map(p=>[p.year,p.round,names.get(p.origin)||'Unknown',p.confirmed?'Recorded':'Unconfirmed'])):'<p>No owned rights recorded.</p>');
      }
    }
  }
  function scatter(rows,xLabel,yLabel) {
    const points=rows.filter(([,x,y])=>Number.isFinite(x)&&Number.isFinite(y));
    if(!points.length)return '<p>No franchise has both measures at this cutoff.</p>';
    const limit=Math.max(1,...points.flatMap(([,x,y])=>[x,y]));
    const x=n=>44+250*n/limit, y=n=>174-150*n/limit;
    return '<figure class="studio-scatter"><figcaption>'+esc(yLabel)+' by '+esc(xLabel)+'</figcaption>'+
      '<svg viewBox="0 0 320 204" role="img" aria-label="Matched measures by franchise. Exact values follow.">'+
      '<path d="M44 24V174H294" fill="none" stroke="#52657b"/><path d="M44 174L294 24" stroke="#92a4bd" stroke-dasharray="4 4"/>'+
      '<text x="28" y="184">0</text><text x="8" y="27">'+num(limit)+'</text><text x="278" y="195">'+num(limit)+'</text>'+
      points.map(([name,a,b])=>'<circle r="4" cx="'+x(a)+'" cy="'+y(b)+'" fill="#225bd5"><title>'+esc(name)+' · '+num(a)+' / '+num(b)+'</title></circle>').join('')+
      '</svg><small>Dashed line: equal values. '+points.length+' of '+rows.length+' franchises have both measures.</small></figure>';
  }
  function exportRows(headers,rows) {
    const cell=v=>{
      const text=String(v??'');
      const safe=typeof v==='string' && /^[\s]*[=+@-]/.test(text) ? "'"+text : text;
      return '"'+safe.replaceAll('"','""')+'"';
    };
    const csv=[headers,...rows].map(r=>r.map(cell).join(',')).join('\r\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download='fsffl-studio.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  let collection=null;
  window.fsfflOpenStudio = async function(root,context) {
    const stateId=context.state_id, league=context.league_id, managed=context.team_id;
    const account=context.user_id;
    const active=()=>state.context?.user_id===account && root.isConnected && state.route==='reports' && state.context?.state_id===stateId && state.context?.league_id===league && state.context?.team_id===managed;
    let data;
    try {data=await api('/api/analytics/studio?state_id='+encodeURIComponent(stateId));}
    catch(error){if(active())root.textContent=error.message;return;}
    if (!active() || data.stateId!==stateId || data.leagueId!==league) return;
    const q={tab:'Discover',id:'age',key:'pointsAge',team:managed||data.teams[0]?.id,week:String(data.cutoff),type:'Bars'};
    const scope=JSON.stringify([account,league,stateId,data.generation]);
    if(collection?.scope!==scope)collection={scope,saved:[]};
    const saved=collection.saved;
    const counterpart={pointsAge:'rosterAge', rosterAge:'pointsAge',starterAge:'rosterAge',wins:'allPlay',allPlay:'wins'};
    function chartData(){
      const pair=q.type==='Scatter'?counterpart[q.key]:null;
      const rows=data.teams.map(t=>[t.name,...(pair?[value(t,pair,data,Number(q.week))]:[]),value(t,q.key,data,Number(q.week))]);
      rows.sort((a,b)=>(b.at(-1)??-Infinity)-(a.at(-1)??-Infinity));
      return {rows,labels:['Franchise',...(pair?[metrics[pair][0]]:[]),metrics[q.key][0]]};
    }
    const history=window.fsfflStudioHistory;
    let archive=null, pending=false, historyError='';
    let year=data.season-1;
    const lenses = {};
    function lensView(){
      const payload=lenses[q.id];
      if(!payload)return '<button data-load-lens>Read published comparison</button>';
      if(payload.error)return '<p>'+esc(payload.error)+'</p><button data-load-lens>Retry</button>';
      if(q.id==='positions'){
        const rows=payload.strengths.filter(r=>r.team_id===q.team);
        return '<p>Current starting slots · 100 equals league-average production at the slot.</p>'+
          table(['Slot','Strength index','League rank'],rows.map(r=>[r.slot,num(r.strength_index),num(r.league_rank)]));
      }
      const rows=payload.players.filter(p=>p.owner_team_id===q.team && Number.isFinite(p.broad_market_percentile) && Number.isFinite(p.intrinsic_percentile));
      return '<p>Broad Market and 3-Year Intrinsic percentiles · '+rows.length+' players with both measures.</p>'+
        table(['Player','Market percentile','Intrinsic percentile'],rows.map(p=>[p.full_name,num(100*p.broad_market_percentile),num(100*p.intrinsic_percentile)]));
    }
    function historical(){
      const key=history.source(q.id)+'/'+year;
      const loaded=archive?.key===key;
      return '<label>Archive season<input type="number" data-season min="'+(data.season-11)+'" max="'+data.season+'" value="'+year+'"></label> '+
        '<button data-archive '+(pending?'disabled':'')+'>'+(pending?'Reading archive…':'Open season evidence')+'</button>'+
        (historyError?'<p role="status">'+esc(historyError)+'</p>':'')+
        (loaded?history.render(q.id,archive.payload,{esc,table,bars,num}):'<p>Opening a season reads its existing report or requests the linked evidence.</p>');
    }
    function render(){
      if(!active())return;
      const team=data.teams.find(t=>t.id===q.team)||data.teams[0];
      if(!team){root.textContent='Connect a league with a roster to explore its evidence.';return;}
      let body='';
      const week=Number(q.week);
      const weeks=select('week','Through week',[...new Set([...data.weeks,data.cutoff])].map(w=>[String(w),String(w)]),q.week);
      if(q.tab==='Discover') {
        const share=value(team,'share',data,week);
        body='<h3>'+esc(team.name)+'</h3>'+(Number.isFinite(share)?'<p>One starter supplies <strong>'+num(share)+'%</strong> of projected lineup points.</p>':'')+
          '<div class="studio-cards">'+Object.entries(exhibits).map(([id,title])=>'<button data-exhibit="'+id+'">'+esc(title)+' <span aria-hidden="true">↗</span></button>').join('')+'</div>';
      } else if(q.tab==='Explore') {
        body=select('id','Exhibit',Object.entries(exhibits),q.id)+
          (['age','anatomy','positions','market','picks'].includes(q.id)?select('team','Franchise',data.teams.map(t=>[t.id,t.name]),team.id):'')+
          (q.id==='standings'?weeks:'')+'<h3>'+esc(exhibits[q.id])+'</h3>'+(q.id in history.titles?historical():['positions','market'].includes(q.id)?lensView():exhibit(data,team,q.id,week));
      } else if(q.tab==='Create') {
        const [title,unit]=metrics[q.key], {rows,labels}=chartData();
        body='<h3>Chart Builder</h3>'+select('key','Compare franchises by',Object.entries(metrics).map(([id,m])=>[id,m[0]]),q.key)+
          select('type','Display',[['Bars','Bars'],['Table','Table'],...(counterpart[q.key]?[['Scatter','Matched scatter']]:[])],q.type)+
          (['wins','allPlay'].includes(q.key)?weeks+coverage(data,week):'')+'<h4>'+esc(title)+'</h4>'+
          (q.type==='Bars'?bars(rows,unit):(q.type==='Scatter'?scatter(rows,labels[1],labels[2]):'')+table(labels,rows.map(([name,...ns])=>[name,...ns.map(num)])))+
          '<button data-save>Save to collection</button> <button data-export>Download CSV</button>';
      } else {
        body='<h3>Your collection</h3><p>Chart settings are held in this browser session for this account and publication. Reloading the page clears them.</p>'+
          (saved.length?saved.map((s,i)=>'<div><button data-open="'+i+'">'+esc(metrics[s.key][0])+' · '+esc(s.type)+'</button> <button data-remove="'+i+'">Remove</button></div>').join(''):'<p>Save a comparison from Chart Builder to revisit it here.</p>');
      }
      root.innerHTML='<header><p>'+esc(data.league)+' · '+esc(data.season)+'</p><h2>Analytics Studio</h2><small>State as of '+esc(data.asOf.slice(0,10))+'</small></header><nav aria-label="Studio views">'+
        ['Discover','Explore','Create','Collect'].map(t=>'<button aria-pressed="'+(q.tab===t)+'" data-tab="'+t+'">'+t+'</button>').join('')+'</nav><section>'+body+'</section>';
    }
    root.onchange=e=>{
      if(e.target.hasAttribute('data-season')){
        if(e.target.reportValidity()){year=Number(e.target.value);historyError='';render();}
        return;
      }
      if(e.target.dataset.choice){q[e.target.dataset.choice]=e.target.value;if(q.type==='Scatter'&&!counterpart[q.key])q.type='Bars';render();root.querySelector('[data-choice="'+e.target.dataset.choice+'"]')?.focus();}};
    root.onclick=async e=>{
      const b=e.target.closest('button');if(!b||!active())return;
      if(b.hasAttribute('data-load-lens')){
        const id=q.id;
        b.disabled=true;
        try {
          const payload=await api(id==='positions'?'/api/analytics/studio/positions?state_id='+encodeURIComponent(stateId):'/api/league/value-lenses');
          const served=payload.presentation_continuity?.served_league_state_id || payload.league_state_id || payload.stateId;
          if(!data.generation || served!==stateId || (payload.publication_generation_id||payload.generation)!==data.generation)
            throw new Error('This comparison has no matching published evidence.');
          lenses[id]=payload;
        }catch(error){lenses[id]={error:error.message};}
        render();
        return;
      }
      if(b.hasAttribute('data-archive')){
        if(pending || !Number.isInteger(year) || year<data.season-11 || year>data.season)return;
        const id=q.id, selected=year;
        pending=true;historyError='';render();
        try{
          const payload=await api(history.endpoint(id,selected),{method:'POST'});
          if(active())archive={key:history.source(id)+'/'+selected,payload};
        }catch(error){if(active() && q.id===id && year===selected)historyError=error.message;}
        finally{pending=false;render();}
        return;
      }
      if(b.hasAttribute('data-export')){
        const {rows,labels}=chartData();
        const isWeekly=['wins','allPlay'].includes(q.key);
        exportRows([...labels,'Unit','League','Season','Cutoff','Basis','Covered weeks','State','Publication','Metric version'],
          rows.map(row=>[...row,metrics[q.key][1],data.league,data.season,data.asOf,
            isWeekly?'Completed regular-season slates':'Published roster and projected lineup',
            isWeekly?data.weeks.filter(w=>w<=Number(q.week)).join(' '):'',data.stateId,data.generation,data.version]));
        return;
      }
      if(b.dataset.tab)q.tab=b.dataset.tab;
      else if(b.dataset.exhibit){q.id=b.dataset.exhibit;q.tab='Explore';}
      else if(b.hasAttribute('data-save')){if(!saved.some(s=>s.key===q.key&&s.type===q.type&&s.week===q.week))saved.push({...q});q.tab='Collect';}
      else if(b.hasAttribute('data-open'))Object.assign(q,saved[Number(b.dataset.open)],{tab:'Create'});
      else if(b.hasAttribute('data-remove'))saved.splice(Number(b.dataset.remove),1);
      else return;
      render();root.querySelector('nav [aria-pressed="true"]')?.focus();
    };
    render();
  };
})();
