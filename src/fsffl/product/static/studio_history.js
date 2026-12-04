// Render only the linked season explicitly opened by the authenticated owner.
window.fsfflStudioHistory = (() => {
  const titles={trading:'League Trading Ecosystem',genealogy:'Asset Genealogy',fingerprint:'Championship Fingerprint',rise:'Rise and Fall of Franchises'};
  const source=id=>['trading','genealogy'].includes(id)?'trades':'championship';
  const endpoint=(id,year)=>source(id)==='trades'?'/api/behavioral/trade-results/'+year:'/api/reports/championship/'+year;
  function render(id,payload,{esc,table,bars,num,networkMode,assetType}) {
    const receipt = trade => '<details><summary>'+esc(trade.completed.slice(0,10))+' · '+trade.sides.map(s=>esc(s.franchise)).join(' / ')+'</summary>'+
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
      const lines=links.map(link=>{
        const a=nodes.get(link.a),b=nodes.get(link.b);
        return '<line x1="'+a.x+'" y1="'+a.y+'" x2="'+b.x+'" y2="'+b.y+'" stroke="#7793b8" stroke-width="'+(1+5*link.trades.size/max)+'"/>';
      }).join('');
      const marks=[...nodes.values()].map(n=>'<g><circle cx="'+n.x+'" cy="'+n.y+'" r="11" fill="#183d77"/><text text-anchor="middle" x="'+n.x+'" y="'+(n.y+4)+'">'+n.index+'</text></g>').join('');
      return controls+'<p>'+esc(payload.season)+' · '+payload.trades.length+' completed receipts. A thicker link means more shared deals. Each '+unit+' pair counts once per receipt. A multi-team deal can connect several pairs.</p>'+
        '<svg class="studio-network" viewBox="0 0 280 232" role="img" aria-label="Trading relationships by '+unit+'">'+lines+marks+'</svg>'+
        [...nodes].map(([owner,n])=>{
          const adjacent=links.filter(l=>l.a===owner||l.b===owner);
          return '<details><summary>'+n.index+' · '+esc(n.name)+' · '+adjacent.length+' partners</summary>'+
            (adjacent.map(l=>'<details><summary>'+esc(l.label)+' · '+l.trades.size+' deals</summary>'+[...l.trades.values()].map(receipt).join('')+'</details>').join('')||'<p>No verified owner pair.</p>')+'</details>';
        }).join('')+(payload.participants?'':'<p>This archive lists owners appearing on verified receipts.</p>');
    }
    if(id==='genealogy') {
      const players=new Map();
      for(const trade of payload.trades)for(const side of trade.sides)for(const player of side.players||[]){
        if(!player.asset)continue;
        if(!players.has(player.asset))players.set(player.asset,[]);
        players.get(player.asset).push({player,side,trade});
      }
      const picker=players.size?'<label>Trace an asset<select data-asset-type><option value="picks" '+(assetType!=='players'?'selected':'')+'>Draft rights</option><option value="players" '+(assetType==='players'?'selected':'')+'>Players</option></select></label>':'';
      if(players.size && assetType==='players'){
        return picker+'<p>Verified player acquisitions in '+esc(payload.season)+'. Open a transfer for the full exchange. The receipts do not establish continuous ownership between trades.</p>'+
          [...players.values()].map(events=>'<details><summary>'+esc(events[0].player.name)+' · '+events.length+' acquisitions</summary><ol class="studio-trail">'+
            events.sort((a,b)=>a.trade.completed.localeCompare(b.trade.completed)).map(({side,trade,player})=>
              '<li>'+esc(player.sender||'Origin unverified')+' → '+esc(side.franchise)+receipt(trade)+'</li>').join('')+'</ol></details>').join('');
      }
      const rights=new Map();
      for(const trade of payload.trades)for(const side of trade.sides)for(const p of side.rights||side.firsts||[]){
        if(!rights.has(p.right))rights.set(p.right,[]);
        rights.get(p.right).push({trade,side,p});
      }
      return picker+'<p>Acquired draft rights · '+esc(payload.season)+'. Each path starts with the whole transaction. Further transfers and draft selections use the receipt reader’s verified evidence.</p>'+
        ([...rights].map(([key,events])=>'<details><summary>'+esc(events[0].p.label||key.replace('sleeper:pick:','Draft right · ').split(':').join(' / '))+'</summary>'+
        [...events].sort((a,b)=>a.trade.completed.localeCompare(b.trade.completed)).map(({trade,side,p})=>
          '<p>'+esc(side.franchise)+' acquired this right.</p>'+receipt(trade)+
          (Number.isInteger(p.start)?'<ol class="studio-trail">'+side.pickTrail.slice(p.start+1,p.start+p.length).map(event=>'<li>'+esc(event)+'</li>').join('')+'</ol>':
          (p.package?'<p>Later package '+esc(p.package.id)+' · players received: '+esc(p.package.players.join(' + ')||'None recorded')+'</p>':'')+
          '<p>'+esc(p.selected?'Draft selection verified.':p.reused?'Moved in a later deal.':'Further use unverified.')+'</p>')).join('')+'</details>').join('')||'<p>No acquired rights are indexed in this archive.</p>');
    }
    const issue=payload.edition;
    if(id==='fingerprint'){
      const rows=issue.leagueChampions||[];
      return '<p>'+esc(issue.leagueName)+' · Championship Magazine through '+esc(issue.season)+'. Regular-season all-play compares each weekly score to the other teams in that season.</p>'+
        bars(rows.map(r=>[r.year+' · '+r.name,Number.isFinite(r.allPlay)?100*r.allPlay:null]),'%')+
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
