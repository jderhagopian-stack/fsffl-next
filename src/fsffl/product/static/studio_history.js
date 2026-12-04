// Render only the linked season explicitly opened by the authenticated owner.
window.fsfflStudioHistory = (() => {
  const titles={trading:'League Trading Ecosystem',genealogy:'Asset Genealogy',fingerprint:'Championship Fingerprint',rise:'Rise and Fall of Franchises'};
  const source=id=>['trading','genealogy'].includes(id)?'trades':'championship';
  const endpoint=(id,year)=>source(id)==='trades'?'/api/behavioral/trade-results/'+year:'/api/reports/championship/'+year;
  function render(id,payload,{esc,table,bars,num,networkMode,assetType,championYear,dimension}) {
    const receipt = (trade,target) => '<details'+(typeof target==='string'?' id="'+target+'"':'')+'><summary>'+esc(trade.completed.slice(0,10))+' · '+trade.sides.map(s=>esc(s.franchise)).join(' / ')+'</summary>'+
      trade.sides.map(s=>'<p><b>'+esc(s.franchise)+'</b><br>Sent: '+esc(s.outgoing.join(' + ')||'None recorded')+'<br>Received: '+esc(s.incoming.join(' + ')||'None recorded')+'</p>').join('')+'</details>';
    if(id==='trading') {
      const hasSlots=payload.trades.every(t=>t.sides.every(s=>s.roster!=null)) && payload.trades.length>0;
      const bySlot=hasSlots && networkMode==='franchise';
      const identity=side=>bySlot?side.roster:side.owner;
      const unit=bySlot?'franchise':'owner';
      const controls=hasSlots?'<label>Group deals by<select data-network-mode><option value="owner" '+(!bySlot?'selected':'')+'>Owner</option><option value="franchise" '+(bySlot?'selected':'')+'>Franchise slot</option></select></label>':'';
      const pairs=new Map(), owners=new Map();
      const remember=side=>{if(identity(side)!=null)owners.set(identity(side),side.franchise);};
      (payload.participants||[]).forEach(remember);
      for(const trade of payload.trades){
        const sides=trade.sides.filter(s=>identity(s)!=null);
        sides.forEach(remember);
        for(let i=0;i<sides.length;i++)for(const b of sides.slice(i+1)){
          const a=identity(sides[i]), other=identity(b), key=JSON.stringify([a,other].sort());
          if(a===other)continue;
          if(!pairs.has(key))pairs.set(key,{a,b:other,label:sides[i].franchise+' ↔ '+b.franchise,trades:new Map()});
          pairs.get(key).trades.set(trade.id,trade);
        }
      }
      const links=[...pairs.values()].sort((a,b)=>b.trades.size-a.trades.size);
      const nodes=new Map([...owners].map(([owner,name],i)=>{
        const angle=i*2*Math.PI/owners.size-Math.PI/2;
        return [owner,{x:140+95*Math.cos(angle),y:116+90*Math.sin(angle),name,index:i+1}];
      }));
      const max=Math.max(1,...links.map(link=>link.trades.size));
      const lines=links.map((link,i)=>{
        link.index=i+1;
        const a=nodes.get(link.a),b=nodes.get(link.b);
        const label=esc(link.label+' · '+link.trades.size+' shared deals');
        const target='studio-deals-'+a.index+'-'+link.index;
        return '<a href="#'+target+'" data-studio-evidence="'+target+'" aria-label="'+label+'"><title>'+label+'</title>'+
          '<path d="M'+a.x+' '+a.y+'L'+b.x+' '+b.y+'" stroke="transparent" stroke-width="12"/>'+
          '<line x1="'+a.x+'" y1="'+a.y+'" x2="'+b.x+'" y2="'+b.y+'" stroke="#7793b8" stroke-width="'+(1+5*link.trades.size/max)+'"/></a>';
      }).join('');
      const marks=[...nodes.values()].map(n=>{
        const target='studio-partner-'+n.index;
        return '<a href="#'+target+'" data-studio-evidence="'+target+'" aria-label="'+esc(n.name)+'"><title>'+esc(n.name)+'</title>'+
          '<circle cx="'+n.x+'" cy="'+n.y+'" r="11" fill="#183d77"/><text text-anchor="middle" x="'+n.x+'" y="'+(n.y+4)+'">'+n.index+'</text></a>';
      }).join('');
      return controls+'<p>'+esc(payload.season)+' · '+payload.trades.length+' completed receipts. A thicker link means more shared deals. Each '+unit+' pair counts once per receipt. A multi-team deal can connect several pairs.</p>'+
        '<svg class="studio-network" viewBox="0 0 280 232" role="group" aria-label="Trading relationships by '+unit+'">'+lines+marks+'</svg>'+
        [...nodes].map(([owner,n])=>{
          const adjacent=links.filter(l=>l.a===owner||l.b===owner);
          return '<details id="studio-partner-'+n.index+'"><summary>'+n.index+' · '+esc(n.name)+' · '+adjacent.length+' partners</summary>'+
            (adjacent.map(l=>'<details id="studio-deals-'+n.index+'-'+l.index+'"><summary>'+esc(l.label)+' · '+l.trades.size+' deals</summary>'+[...l.trades.values()].map(receipt).join('')+'</details>').join('')||'<p>No verified owner pair.</p>')+'</details>';
        }).join('')+(payload.participants?'':'<p>This archive lists owners appearing on verified receipts.</p>');
    }
    if(id==='genealogy') {
      function timeline(events,asset){
        if(events.length<2)return '';
        return '<nav class="studio-timeline" aria-label="Acquisition timeline">'+events.map((event,i)=>{
          const target='studio-transfer-'+asset+'-'+i;
          return '<a data-studio-evidence="'+target+'" href="#'+target+'"><time>'+esc(event.trade.completed.slice(0,10))+'</time>'+
            '<span>'+esc(event.side.franchise)+'</span></a>';
        }).join('')+'</nav>';
      }
      const players=new Map();
      for(const trade of payload.trades)for(const side of trade.sides)for(const player of side.players||[]){
        if(!player.asset)continue;
        if(!players.has(player.asset))players.set(player.asset,[]);
        players.get(player.asset).push({player,side,trade});
      }
      const picker=players.size?'<label>Trace an asset<select data-asset-type><option value="picks" '+(assetType!=='players'?'selected':'')+'>Draft rights</option><option value="players" '+(assetType==='players'?'selected':'')+'>Players</option></select></label>':'';
      if(players.size && assetType==='players'){
        return picker+'<p>Verified player acquisitions in '+esc(payload.season)+'. Open a transfer for the full exchange. The receipts do not establish continuous ownership between trades.</p>'+
          [...players.values()].map((events,asset)=>{
            events.sort((a,b)=>a.trade.completed.localeCompare(b.trade.completed));
            return '<details><summary>'+esc(events[0].player.name)+' · '+events.length+' acquisitions</summary>'+timeline(events,asset)+'<ol class="studio-trail">'+
              events.map(({side,trade,player},i)=>'<li>'+esc(player.sender||'Origin unverified')+' → '+esc(side.franchise)+receipt(trade,'studio-transfer-'+asset+'-'+i)+'</li>').join('')+'</ol></details>';
          }).join('');
      }
      const rights=new Map();
      for(const trade of payload.trades)for(const side of trade.sides)for(const p of side.rights||side.firsts||[]){
        if(!rights.has(p.right))rights.set(p.right,[]);
        rights.get(p.right).push({trade,side,p});
      }
      return picker+'<p>Acquired draft rights · '+esc(payload.season)+'. Each path starts with the whole transaction. Further transfers and draft selections use the receipt reader’s verified evidence.</p>'+
        ([...rights].map(([key,events],asset)=>{
          events.sort((a,b)=>a.trade.completed.localeCompare(b.trade.completed));
          return '<details><summary>'+esc(events[0].p.label||key.replace('sleeper:pick:','Draft right · ').split(':').join(' / '))+'</summary>'+timeline(events,asset)+
        events.map(({trade,side,p},i)=>
          '<p>'+esc(side.franchise)+' acquired this right.</p>'+receipt(trade,'studio-transfer-'+asset+'-'+i)+
          (Number.isInteger(p.start)?'<ol class="studio-trail">'+side.pickTrail.slice(p.start+1,p.start+p.length).map(event=>'<li>'+esc(event)+'</li>').join('')+'</ol>':
          (p.package?'<p>Later package '+esc(p.package.id)+' · players received: '+esc(p.package.players.join(' + ')||'None recorded')+'</p>':'')+
          '<p>'+esc(p.selected?'Draft selection verified.':p.reused?'Moved in a later deal.':'Further use unverified.')+'</p>')).join('')+'</details>';}).join('')||'<p>No acquired rights are indexed in this archive.</p>');
    }
    const issue=payload.edition;
    if(id==='fingerprint'){
      const rows=issue.leagueChampions||[];
      if(!rows.length)return '<p>This edition has no verified championship cohort.</p>';
      const measures={
        allPlay:{label:'Regular-season all-play rate',unit:'%',read:r=>Number.isFinite(r.allPlay)?100*r.allPlay:null},
        ppg:{label:'Regular-season points per game',unit:'pts/game',read:r=>r.regularGames>0&&Number.isFinite(r.points)?r.points/r.regularGames:null},
        final:{label:'Title-game points',unit:'pts',read:r=>r.finalScore??(r.year===issue.season?issue.winningPoints:null)},
        margin:{label:'Final margin',unit:'pts',read:r=>r.margin}
      };
      const key=Object.hasOwn(measures,dimension)?dimension:'allPlay', measure=measures[key];
      const anchor=rows.find(r=>r.year===championYear)||rows.at(-1);
      const bases=new Map((issue.scoringRanks||[]).map(panel=>[panel.year,panel.basis]));
      const basis=bases.get(anchor.year);
      const cohort=rows.filter(r=>key==='allPlay'||r.year===anchor.year||(basis && bases.get(r.year)===basis));
      const eligible=cohort.filter(r=>Number.isFinite(measure.read(r)));
      const controls='<label>Champion<select data-champion-year>'+rows.map(r=>'<option value="'+r.year+'" '+(r===anchor?'selected':'')+'>'+esc(r.year+' · '+r.name)+'</option>').join('')+'</select></label>'+
        '<label>Dimension<select data-dimension>'+Object.entries(measures).map(([id,m])=>'<option value="'+id+'" '+(key===id?'selected':'')+'>'+esc(m.label)+'</option>').join('')+'</select></label>';
      return controls+'<p>'+esc(issue.leagueName)+' · Championship Magazine through '+esc(issue.season)+'. '+
        (key==='allPlay'?'Regular-season all-play compares each weekly score to the other teams in that season.':'Point comparisons require the selected season or verified matching scoring rules, lineup format, season length and league size.')+'</p>'+
        '<h4>'+esc(anchor.name)+' · '+num(measure.read(anchor))+(Number.isFinite(measure.read(anchor))?' '+esc(measure.unit):'')+'</h4><p>'+eligible.length+' of '+cohort.length+' eligible seasons have this measure.</p>'+
        bars(eligible.map(r=>[r.year+' · '+r.name,measure.read(r)]),measure.unit)+
        table(['Year','Champion','Record','Regular-season points per game','Title-game pts','Final margin (pts)'],rows.map(r=>[
          r.year,r.name,r.record,num(r.regularGames?r.points/r.regularGames:null),num(r.finalScore??(r.year===issue.season?issue.winningPoints:null)),num(r.margin)]))+
        (issue.finalists?.length?'<h4>'+esc(issue.season)+' finalists</h4>'+table(['Franchise','Record','Regular-season points','Final score'],
          issue.finalists.map(r=>[r.name,r.record,num(r.points),num(r.finalScore)])):'')+
        '<p>Point totals use each season’s league scoring. An unavailable dimension has no verified observation in this edition.</p>';
    }
    const panels=issue.scoringRanks || [];
    if(panels.length){
      const latest=panels.at(-1);
      const maximum=Math.max(2,...panels.map(p=>p.teams.length));
      const rankPlot=team=>{
        const rows=panels.map(panel=>({panel,entry:panel.teams.find(r=>r.slot===team.slot && r.owner && r.owner===team.owner)}));
        const earliest=panels[0].year,span=Math.max(1,latest.year-earliest);
        const x=p=>30+250*(p.year-earliest)/span, y=rank=>15+100*(rank-1)/(maximum-1);
        const marks=rows.map(({panel,entry},i)=>{
          if(!entry)return '';
          const prior=rows[i-1];
          const join=prior?.entry && panel.basis && panel.basis===prior.panel.basis && panel.year===prior.panel.year+1 && String(panel.previous)===prior.panel.league;
          const link=join?'<line x1="'+x(prior.panel)+'" y1="'+y(prior.entry.rank)+'" x2="'+x(panel)+'" y2="'+y(entry.rank)+'" stroke="#225bd5" stroke-width="2"/>':'';
          return link+'<circle cx="'+x(panel)+'" cy="'+y(entry.rank)+'" r="4" fill="#225bd5"/><text x="'+x(panel)+'" y="138" text-anchor="middle">'+esc(panel.year)+'</text>';
        }).join('');
        return '<details><summary>'+esc(team.name)+' · #'+num(team.rank)+'</summary><figure class="studio-scatter"><figcaption>Rank by regular-season points · first at top</figcaption><svg viewBox="0 0 312 148" role="img" aria-label="Scoring rank by season">'+marks+'</svg></figure>'+
          table(['Season','Franchise','Scoring rank','Regular-season points'],rows.map(({panel,entry})=>[panel.year,entry?.name||'Unmatched',num(entry?.rank),num(entry?.points)]))+'</details>';
      };
      return '<p>Ranked within each completed season by points scored. Ties share rank. Lines require consecutive linked seasons, matching scoring and lineup rules, and the same owner in the same franchise slot.</p>'+
        [...latest.teams].filter(t=>t.owner).sort((a,b)=>a.rank-b.rank).map(rankPlot).join('');
    }
    const seasons=issue.timeline||[];
    return '<p>Recorded seasons of the '+esc(issue.season)+' champion under the matched owner. Each row uses the recorded regular season. A missing year has no observation.</p>'+
      bars(seasons.map(r=>[String(r.year),r.games?100*r.wins/r.games:null]),'% wins')+
      table(['Season','Record','Points','Postseason finish'],seasons.map(r=>[r.year,r.record,num(r.points),r.finish||'Unverified']));
  }
  return {titles,source,endpoint,render};
})();
