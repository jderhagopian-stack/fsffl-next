// Render only the linked season explicitly opened by the authenticated owner.
window.fsfflStudioHistory = (() => {
  const titles={trading:'League Trading Ecosystem',genealogy:'Asset Genealogy',fingerprint:'Championship Fingerprint',rise:'Rise and Fall of Franchises'};
  const source=id=>['trading','genealogy'].includes(id)?'trades':'championship';
  const endpoint=(id,year)=>source(id)==='trades'?'/api/behavioral/trade-results/'+year:'/api/reports/championship/'+year;
  function render(id,payload,{esc,table,bars,num}) {
    const receipt = trade => '<details><summary>'+esc(trade.completed.slice(0,10))+' · '+trade.sides.map(s=>esc(s.franchise)).join(' / ')+'</summary>'+
      trade.sides.map(s=>'<p><b>'+esc(s.franchise)+'</b><br>Sent: '+esc(s.outgoing.join(' + ')||'None recorded')+'<br>Received: '+esc(s.incoming.join(' + ')||'None recorded')+'</p>').join('')+'</details>';
    if(id==='trading') {
      const pairs=new Map();
      for(const trade of payload.trades){
        const sides=trade.sides.filter(s=>s.owner);
        for(let i=0;i<sides.length;i++)for(const b of sides.slice(i+1)){
          const a=sides[i], key=JSON.stringify([a.owner,b.owner].sort());
          if(a.owner===b.owner)continue;
          if(!pairs.has(key))pairs.set(key,{label:a.franchise+' ↔ '+b.franchise,trades:new Map()});
          pairs.get(key).trades.set(trade.id,trade);
        }
      }
      const links=[...pairs.values()].sort((a,b)=>b.trades.size-a.trades.size);
      return '<p>'+esc(payload.season)+' · '+payload.trades.length+' completed receipts. Each owner pair counts once per shared receipt. A multi-team deal can connect several pairs. Vacant teams have no owner link.</p>'+
        bars(links.map(l=>[l.label,l.trades.size]),'deals')+links.map(l=>'<details><summary>'+esc(l.label)+' · '+l.trades.size+'</summary>'+[...l.trades.values()].map(receipt).join('')+'</details>').join('');
    }
    if(id==='genealogy') {
      const rights=new Map();
      for(const trade of payload.trades)for(const side of trade.sides)for(const p of side.firsts||[]){
        if(!rights.has(p.right))rights.set(p.right,[]);
        rights.get(p.right).push({trade,side,p});
      }
      return '<p>First-round rights acquired in '+esc(payload.season)+'. Open a right to follow its verified receipts. Later packages keep all returned players together.</p>'+
        ([...rights].map(([key,events])=>'<details><summary>'+esc(key.replace('sleeper:pick:','Draft right · ').split(':').join(' / '))+'</summary>'+
        [...events].sort((a,b)=>a.trade.completed.localeCompare(b.trade.completed)).map(({trade,side,p})=>
          '<p>'+esc(side.franchise)+' acquired this right.</p>'+receipt(trade)+
          (p.package?'<p>Later package '+esc(p.package.id)+' · players received: '+esc(p.package.players.join(' + ')||'None recorded')+'</p>':'')+
          '<p>'+esc(p.selected?'Draft selection verified.':p.reused?'Moved in a later deal.':'Further use unverified.')+'</p>').join('')+'</details>').join('')||'<p>No acquired first-round rights were verified in these receipts.</p>');
    }
    const issue=payload.edition;
    if(id==='fingerprint'){
      const rows=issue.leagueChampions||[];
      return '<p>'+esc(issue.leagueName)+' · Championship Magazine through '+esc(issue.season)+'. Regular-season all-play compares each weekly score to the other teams in that season.</p>'+
        bars(rows.map(r=>[r.year+' · '+r.name,Number.isFinite(r.allPlay)?100*r.allPlay:null]),'%')+
        table(['Year','Champion','Record','Final margin (pts)'],rows.map(r=>[r.year,r.name,r.record,num(r.margin)]));
    }
    const seasons=issue.timeline||[];
    return '<p>Recorded seasons of the '+esc(issue.season)+' champion under the matched owner. Each row uses the recorded regular season. A missing year has no observation.</p>'+
      bars(seasons.map(r=>[String(r.year),r.games?100*r.wins/r.games:null]),'% wins')+
      table(['Season','Record','Points','Postseason finish'],seasons.map(r=>[r.year,r.record,num(r.points),r.finish||'Unverified']));
  }
  return {titles,source,endpoint,render};
})();
