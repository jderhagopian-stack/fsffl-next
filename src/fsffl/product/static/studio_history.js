// Render only the linked season explicitly opened by the authenticated owner.
window.fsfflStudioHistory = (() => {
  const titles={trading:'League Trading Ecosystem',genealogy:'Asset Genealogy',fingerprint:'Championship Fingerprint',rise:'Rise and Fall of Franchises'};
  const source=id=>['trading','genealogy'].includes(id)?'trades':'championship';
  const endpoint=(id,year)=>source(id)==='trades'?'/api/behavioral/trade-results/'+year:'/api/reports/championship/'+year;
  function render(id,payload,{esc,table,bars,num,networkMode,assetType,championYear,dimension,focus={},initialOwner}) {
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
      const selected=[...nodes].find(([key])=>String(key)===String(focus.partner??(bySlot?'':initialOwner)));
      const highlighted=selected?.[0];
      const max=Math.max(1,...links.map(link=>link.trades.size));
      const lines=links.map((link,i)=>{
        link.index=i+1;
        const a=nodes.get(link.a),b=nodes.get(link.b);
        const label=esc(link.label+' · '+link.trades.size+' shared deals');
        const target='studio-deals-'+a.index+'-'+link.index;
        const active=highlighted===link.a || highlighted===link.b;
        return `<a href="#${target}" data-studio-evidence="${target}" aria-label="${label}"><title>${label}</title>
          <path d="M${a.x} ${a.y}L${b.x} ${b.y}" stroke="transparent" stroke-width="12"/>
          <line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="${active?'#05825c':'#7893ae'}" opacity="${selected && !active ? 0.16 : 0.85}" stroke-width="${1+5*link.trades.size/max}"/></a>`;
      }).join('');
      const marks=[...nodes].map(([key,n])=>{
        const label=esc(n.name);
        const onLeft=n.x<140, outside=n.x<95||n.x>185;
        const nameX=outside?n.x+(onLeft?-17:17):n.x;
        const nameY=outside?n.y+3:n.y+(n.y<116?-17:22);
        const parts=n.name.trim().split(/\s+/);
        const distinctive=parts.filter(w=>!['the','a'].includes(w.toLowerCase()));
        const words=distinctive.length?distinctive:parts;
        const monogram=words.slice(0,2).map(w=>[...w][0]).join('').toUpperCase();
        return `<a href="#studio-partner-${n.index}" data-partner-node="${esc(key)}" aria-label="Highlight ${label}"><title>${label}</title>
          <circle cx="${n.x}" cy="${n.y}" r="13" fill="${key===highlighted?'#087454':'#19385e'}"/>
          <text text-anchor="middle" x="${n.x}" y="${n.y+4}">${esc(monogram)}</text><text class="franchise-map-name" x="${nameX}" y="${nameY}" text-anchor="${outside?(onLeft?'end':'start'):'middle'}">${esc(words.slice(0,2).join(' ').slice(0,16))}</text></a>`;
      }).join('');
      const partners=selected?links.filter(l=>l.a===highlighted||l.b===highlighted):links;
      const routes=partners.slice(0,4).map(l=>`<button data-studio-evidence="studio-deals-${nodes.get(l.a).index}-${l.index}"><span>${esc(l.label)}</span><b>${l.trades.size} deals</b></button>`).join('');
      const selector='<label>Highlight a franchise<select data-history-focus="partner"><option value="">League wide</option>'+
        [...nodes].map(([key,n])=>`<option value="${esc(key)}" ${key===highlighted?'selected':''}>${esc(n.name)}</option>`).join('')+'</select></label>';
      return `<div class="trade-atlas"><div class="atlas-heading"><small>${esc(payload.season)} · Trading ecosystem</small>
        <h3>${selected?esc(selected[1].name):'Who trades together?'}</h3></div><div class="atlas-controls">${selector}${controls}</div>
        <div class="atlas-spread"><svg class="studio-network" viewBox="-80 -8 440 253" role="group" aria-label="Trading relationships by ${unit}">${lines}${marks}</svg>
        <div class="partner-routes"><h4>${selected?'Trading partners':'Most active pairs'}</h4>${routes||'No recorded pair'}</div></div>
        <p>${payload.trades.length} completed receipts · Thicker links mean more shared deals. Select a pair for its receipts.</p></div>`+
        [...nodes].map(([owner,n])=>{
          const adjacent=links.filter(l=>l.a===owner||l.b===owner);
          return '<details id="studio-partner-'+n.index+'"><summary>'+n.index+' · '+esc(n.name)+' · '+adjacent.length+' partners</summary>'+
            (adjacent.map(l=>'<details id="studio-deals-'+n.index+'-'+l.index+'"><summary>'+esc(l.label)+' · '+l.trades.size+' deals</summary>'+[...l.trades.values()].map(receipt).join('')+'</details>').join('')||'<p>No verified owner pair.</p>')+'</details>';
        }).join('')+(payload.participants?'':'<p>This archive lists owners appearing on verified receipts.</p>');
    }
    if(id==='genealogy') {
      const inventories={picks:new Map(),players:new Map()};
      for(const trade of payload.trades)for(const side of trade.sides){
        const firsts=new Map((side.firsts||[]).map(p=>[p.right,p]));
        const rights=(side.rights||side.firsts||[]).map(right=>({...firsts.get(right.right),...right}));
        for(const [kind,items] of [['picks',rights],['players',side.players||[]]]){
          for(const item of items){
            const key=item.right||item.asset;
            if(!key)continue;
            const map=inventories[kind];
            if(!map.has(key))map.set(key,[]);
            map.get(key).push({item,trade,side});
          }
        }
      }
      const kind=inventories[assetType]?.size?assetType:(inventories.picks.size?'picks':'players');
      const assets=inventories[kind];
      if(!assets.size)return '<p>No verified acquisitions in this archive.</p>';
      const weight=events=>events.some(e=>e.item.package?.players?.length)?2:events.length>1?1:0;
      const ordered=[...assets].sort((a,b)=>weight(b[1])-weight(a[1]));
      const key=assets.has(focus.asset)?focus.asset:ordered[0][0];
      const events=[...assets.get(key)].sort((a,b)=>a.trade.completed.localeCompare(b.trade.completed));
      function label(key,entries){
        const item=entries[0].item;
        if(item.name||item.label)return item.name||item.label;
        const pick=/^sleeper:pick:(\d{4}):(\d+):(\d+)$/.exec(key);
        if(!pick)return key;
        const [,season,round,slot]=pick;
        const origin=payload.participants?.find(p=>String(p.roster)===slot)?.franchise;
        return season+' Round '+round+' pick · '+(origin||'original roster '+slot);
      }
      const options=ordered.map(([id,rows])=>`<option value="${esc(id)}" ${id===key?'selected':''}>${esc(label(id,rows))}</option>`).join('');
      const family=Object.keys(inventories).filter(k=>inventories[k].size).map(k=>`<option value="${k}" ${k===kind?'selected':''}>${k==='picks'?'Draft rights':'Players'}</option>`).join('');
      function exchangeGraph(trade,side,item,id){
        const graph=[],edges=[];
        const labelOf=text=>String(text).length>26?String(text).slice(0,24)+'…':String(text);
        function node(x,y,title,caption,target,style=''){
          graph.push(`<a href="#${target}" data-studio-evidence="${target}" class="flow-node ${style}" aria-label="${esc(title+' · '+caption)}"><title>${esc(title+' · '+caption)}</title>
            <rect x="${x}" y="${y}" width="172" height="42" rx="5"/><text x="${x+8}" y="${y+15}">${esc(caption)}</text>
            <text class="asset-name" x="${x+8}" y="${y+32}">${esc(labelOf(title))}</text></a>`);
        }
        function connect(x1,y1,x2,y2){
          const middle=(x1+x2)/2;
          edges.push(`<path d="M${x1} ${y1} C${middle} ${y1} ${middle} ${y2} ${x2} ${y2}"/>`);
        }
        const linked=item.package;
        const later=linked?.players||[];
        const rows=Math.max(1,side.outgoing.length,side.incoming.length);
        const height=rows*52+22,center=height/2;
        node(220,center-21,side.franchise,trade.completed.slice(0,10),id,'deal');
        function fan(items,x,caption,toRight,target){
          items.forEach((name,index)=>{
            const y=12+index*52;
            node(x,y,name,caption,target);
            if(toRight)connect(392,center,x,y+21);else connect(x+172,y+21,220,center);
          });
        }
        function diagram(height,description){
          return `<div class="lineage-scroll" tabindex="0" aria-label="${description}"><svg viewBox="0 0 616 ${height}" role="group" aria-label="${description}"><g class="flow-edges">${edges.join('')}</g>${graph.join('')}</svg></div>`;
        }
        fan(side.outgoing,4,'Sent',false,id);
        fan(side.incoming,438,'Received in deal',true,id);
        const acquisition=diagram(height,'Assets sent and received in the completed exchange');
        let followUp='';
        if(linked){
          graph.length=0;
          edges.length=0;
          const returnHeight=Math.max(1,later.length)*52+22;
          const middle=returnHeight/2;
          node(4,middle-21,label(key,events),'Tracked from this receipt',id,'tracked');
          node(220,middle-21,'Later package','Verified transfer',id+'-later','deal');
          connect(176,middle,220,middle);
          later.forEach((name,index)=>{
            const y=12+index*52;
            node(438,y,name,'Package return',id+'-later');
            connect(392,middle,438,y+21);
          });
          followUp=diagram(returnHeight,'Tracked draft right and players received in its later package');
        }
        const leaves=(items,target)=>items.map(name=>`<li><button data-studio-evidence="${target}">${esc(name)}</button></li>`).join('');
        const mobile=`<div class="lineage-mobile"><button class="lineage-hub" data-studio-evidence="${id}"><small>Completed exchange</small><strong>${esc(side.franchise)}</strong></button>
          <div class="lineage-lanes"><div><strong>Sent</strong><ul>${leaves(side.outgoing,id)}</ul></div>
          <div><strong>Received</strong><ul>${leaves(side.incoming,id)}</ul></div></div>
          ${linked?`<div class="lineage-next"><button class="lineage-hub" data-studio-evidence="${id}-later"><small>Tracked right in a later package</small><strong>${esc(label(key,events))}</strong></button>
          <strong>Players received in that deal</strong><ul>${leaves(later,id+'-later')}</ul></div>`:''}</div>`;
        return mobile+acquisition+followUp;
      }
      const selectedEvent=events.find(e=>String(e.trade.id)===focus.deal)||events.find(e=>e.item.package)||events[0];
      const deals=events.length>1?`<label>Acquisition<select data-history-focus="deal">${events.map(e=>`<option value="${esc(e.trade.id)}" ${e===selectedEvent?'selected':''}>${esc(e.trade.completed.slice(0,10)+' · '+e.side.franchise)}</option>`).join('')}</select></label>`:'';
      function renderExchange({trade,side,item}){
        const id='studio-transfer-selected';
        const linked=item.package;
        const trail=Number.isInteger(item.start)?(side.pickTrail||[]).slice(item.start+1,item.start+item.length):[];
        return `<article class="asset-tree"><p class="graph-caption">${esc(trade.completed.slice(0,10))} · ${esc(side.franchise)}</p>
          ${exchangeGraph(trade,side,item,id)}
          ${linked?`<details id="${id}-later"><summary>Later package evidence</summary><p>Transaction ${esc(linked.id)} · ${esc((linked.players||[]).join(' + ')||'No player return recorded')}.</p></details>`:''}
          ${receipt(trade,id)}
          ${kind==='picks'&&!trail.length?'<p>'+ (item.selected?'Draft selection verified.':item.reused?'Moved in a later deal.':'Further use unverified.')+'</p>':''}
          ${trail.length?`<details><summary>Verified movements and draft outcome</summary><ul>${trail.map(t=>'<li>'+esc(t)+'</li>').join('')}</ul></details>`:''}
          </article>`;
      }
      return `<section class="lineage-exhibit"><small>${esc(payload.season)} · Asset Genealogy</small><h3>${esc(label(key,events))}</h3>
        <div class="atlas-controls"><label>Asset type<select data-asset-type>${family}</select></label><label>Trace an asset<select data-history-focus="asset">${options}</select></label>${deals}</div>
        <p>Each fork shows the whole exchange. Separate acquisitions are shown only where a receipt identifies this asset.</p>${renderExchange(selectedEvent)}</section>`;
    }
    const issue=payload.edition;
    if(id==='fingerprint'){
      const rows=issue.leagueChampions||[];
      if(!rows.length)return '<p>This edition has no verified championship cohort.</p>';
      const measures={
        allPlay:{label:'Regular-season all-play rate',unit:'%',read:r=>Number.isFinite(r.allPlay)?100*r.allPlay:null},
        ppg:{label:'Regular-season points per game',unit:'pts/game',read:r=>Number.isFinite(r.regularGames)&&r.regularGames>0&&Number.isFinite(r.points)?r.points/r.regularGames:null},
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
      const rivals=rows.filter(r=>r.year!==anchor.year);
      const peer=rivals.find(r=>String(r.year)===focus.peer)||rivals.at(-1);
      const versus=peer?`<label>Compare with<select data-history-focus="peer">${rivals.map(r=>`<option value="${r.year}" ${r===peer?'selected':''}>${esc(r.year+' · '+r.name)}</option>`).join('')}</select></label>`:'';
      const strips=Object.entries(measures).map(([id,m])=>{
        const group=rows.filter(r=>id==='allPlay'||r.year===anchor.year||(basis&&bases.get(r.year)===basis));
        const values=group.map(r=>m.read(r)).filter(Number.isFinite);
        const selected=m.read(anchor);
        const comparison=peer && group.includes(peer)?m.read(peer):null;
        if(!values.length)return '';
        const lo=Math.min(...values,0),hi=id==='allPlay'?100:Math.max(...values,1);
        const pos=v=>100*(v-lo)/(hi-lo);
        return `<article><small>${esc(m.label)}</small><strong>${Number.isFinite(selected)?num(selected)+' '+esc(m.unit):'Unavailable'}</strong>
          <div class="cohort-axis">${group.filter(r=>Number.isFinite(m.read(r))).map(r=>`<i class="${r===anchor?'champion':r===peer?'peer':''}" style="left:${pos(m.read(r))}%" title="${esc(r.year+' · '+r.name+' · '+num(m.read(r))+' '+m.unit)}"></i>`).join('')}</div>
          ${peer?`<small class="fingerprint-peer">${esc(peer.year+' · '+peer.name)} · ${Number.isFinite(comparison)?num(comparison)+' '+esc(m.unit):'No comparable observation'}</small>`:''}
          <span>${num(lo)} — ${num(hi)} ${esc(m.unit)} · ${values.length} observed</span></article>`;
      }).join('');
      return '<div class="atlas-controls">'+controls+versus+'</div><div class="champion-profile"><small>Championship Fingerprint · '+esc(anchor.year)+'</small><h3>'+esc(anchor.name)+'</h3><p>Highlighted marker shows the selected champion in each eligible cohort.</p><div class="cohort-strips">'+strips+'</div></div><p>'+esc(issue.leagueName)+' · Championship Magazine through '+esc(issue.season)+'. '+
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
        return '<details><summary>'+esc(team.name)+' · #'+num(team.rank)+' in '+esc(team.lastYear)+'</summary><figure class="studio-scatter"><figcaption>Rank by regular-season points · first at top</figcaption><svg viewBox="0 0 312 148" role="img" aria-label="Scoring rank by season">'+marks+'</svg></figure>'+
          table(['Season','Franchise','Scoring rank','Regular-season points'],rows.map(({panel,entry})=>[panel.year,entry?.name||'Unmatched',num(entry?.rank),num(entry?.points)]))+'</details>';
      };
      const identity=t=>JSON.stringify([t.slot,t.owner]);
      const tenures=new Map();
      for(const panel of panels)for(const team of panel.teams){
        if(team.owner)tenures.set(identity(team),{...team,lastYear:panel.year});
      }
      const entries=[...tenures.values()].sort((a,b)=>b.lastYear-a.lastYear||a.rank-b.rank);
      const chosen=entries.find(t=>identity(t)===focus.rank)||entries[0];
      const span=Math.max(1,latest.year-panels[0].year);
      const x=year=>36+238*(year-panels[0].year)/span;
      const y=rank=>18+133*(rank-1)/(maximum-1);
      const paths=entries.slice().sort((a,b)=>Number(a===chosen)-Number(b===chosen)).map(team=>{
        let prior=null;
        const color=team===chosen?'#19a977':'#a6bad2';
        return panels.map(panel=>{
          const entry=panel.teams.find(t=>t.slot===team.slot&&t.owner===team.owner);
          if(!Number.isFinite(entry?.rank)){prior=null;return '';}
          const linked=prior&&panel.basis&&panel.basis===prior.panel.basis&&panel.year===prior.panel.year+1&&String(panel.previous)===prior.panel.league;
          const line=linked?`<line x1="${x(prior.panel.year)}" y1="${y(prior.rank)}" x2="${x(panel.year)}" y2="${y(entry.rank)}" stroke="${color}" stroke-width="${team===chosen?3:1}"/>`:'';
          prior={panel,rank:entry.rank};
          return line+`<circle cx="${x(panel.year)}" cy="${y(entry.rank)}" r="${team===chosen?4:2}" fill="${color}"><title>${esc(entry.name)} · ${panel.year} · #${entry.rank}</title></circle>`;
        }).join('');
      }).join('');
      const plot=chosen?`<figure class="rank-race"><figcaption><small>Regular season · points scored</small><h3>${esc(chosen.name)} · #${num(chosen.rank)} in ${esc(chosen.lastYear)}</h3></figcaption>
        <label>Highlight franchise<select data-history-focus="rank">${entries.map(t=>`<option value="${esc(identity(t))}" ${t===chosen?'selected':''}>${esc(t.name)}</option>`).join('')}</select></label>
        <svg viewBox="0 0 312 180" role="img" aria-label="Franchise scoring ranks by season, first at top">${[...new Set([1,Math.ceil(maximum/2),maximum])].map(r=>`<text x="0" y="${y(r)+4}">#${r}</text><path d="M30 ${y(r)}H285" stroke="#d7e1ed"/>`).join('')}${paths}
          ${panels.map(panel=>`<text x="${x(panel.year)}" y="174" text-anchor="middle">${esc(panel.year)}</text>`).join('')}</svg></figure>`:'';
      return plot+'<p>The highlighted line follows the selected franchise. Gaps indicate a missing or incompatible season. Ranks use regular-season points scored. Ties share rank. Lines require consecutive linked seasons, matching scoring and lineup rules, and the same owner in the same franchise slot.</p>'+
        entries.map(rankPlot).join('');
    }
    const seasons=issue.timeline||[];
    return '<p>Recorded seasons of the '+esc(issue.season)+' champion under the matched owner. Each row uses the recorded regular season. A missing year has no observation.</p>'+
      bars(seasons.map(r=>[String(r.year),r.games?100*r.wins/r.games:null]),'% wins')+
      table(['Season','Record','Points','Postseason finish'],seasons.map(r=>[r.year,r.record,num(r.points),r.finish||'Unverified']));
  }
  return {titles,source,endpoint,render};
})();
