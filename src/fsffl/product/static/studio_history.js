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
      const months=[...new Set(payload.trades.map(t=>t.completed.slice(0,7)))].sort();
      const month=months.includes(focus.month)?focus.month:'';
      const allTyped=payload.trades.every(t=>t.sides.every(s=>Array.isArray(s.rights)&&Array.isArray(s.players)));
      const category=allTyped?focus.assetClass:'';
      const monthCounts=new Map(months.map(m=>[m,new Set()]));
      for(const trade of payload.trades){
        if(!category||trade.sides.some(s=>s[category]?.length))monthCounts.get(trade.completed.slice(0,7)).add(trade.id);
      }
      const peak=Math.max(1,...[...monthCounts.values()].map(ids=>ids.size));
      const calendar='<div class="ed-trade-calendar" aria-label="Completed trades by month">'+months.map(m=>{
        const count=monthCounts.get(m).size;
        return '<button type="button" data-trade-month="'+esc(m)+'" aria-label="'+esc(m)+' · '+count+' deals" aria-pressed="'+(month===m)+'"><b>'+count+'</b><i style="height:'+Math.round(40*count/peak)+'px"></i><span>'+esc(m.slice(5))+'</span></button>';
      }).join('')+'</div>';
      const deals=payload.trades.filter(t=>(!month||t.completed.startsWith(month))&&
        (!category||t.sides.some(s=>s[category]?.length)));
      const filters='<label>Trade month<select data-history-focus="month"><option value="">Entire season</option>'+
        months.map(m=>`<option ${m===month?'selected':''}>${esc(m)}</option>`).join('')+'</select></label>'+
        (allTyped?'<label>Package includes<select data-history-focus="assetClass"><option value="">All packages</option>'+
          [['rights','Draft rights'],['players','Players']].map(([k,l])=>`<option value="${k}" ${category===k?'selected':''}>${l}</option>`).join('')+'</select></label>':'');
      const pairs=new Map(), owners=new Map();
      const remember=side=>{if(identity(side)!=null)owners.set(identity(side),side.franchise);};
      (payload.participants||[]).forEach(remember);
      for(const trade of deals){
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
      const personalDeals=selected?new Set(deals.filter(t=>t.sides.some(s=>identity(s)===highlighted)).map(t=>t.id)).size:0;
      const leading=partners[0];
      const partnerName=leading&&selected?nodes.get(leading.a===highlighted?leading.b:leading.a)?.name:null;
      const concentration=personalDeals&&partnerName?'<p><b>'+esc(partnerName)+'</b> participated in '+
        leading.trades.size+' of '+personalDeals+' recorded deals involving '+esc(selected[1].name)+' ('+
        Math.round(100*leading.trades.size/personalDeals)+'%).</p>':'';
      const routes=partners.slice(0,4).map(l=>`<button data-studio-evidence="studio-deals-${nodes.get(l.a).index}-${l.index}"><span>${esc(l.label)}</span><b>${l.trades.size} deals</b></button>`).join('');
      const selector='<label>Highlight a franchise<select data-history-focus="partner"><option value="">League wide</option>'+
        [...nodes].map(([key,n])=>`<option value="${esc(key)}" ${key===highlighted?'selected':''}>${esc(n.name)}</option>`).join('')+'</select></label>';
      return `<div class="trade-atlas"><div class="atlas-heading"><small>${esc(payload.season)} · Trading ecosystem</small>
        <h3>${selected?esc(selected[1].name):'Who trades together?'}</h3></div>
        <div class="atlas-spread"><svg class="studio-network" viewBox="-80 -8 440 253" role="group" aria-label="Trading relationships by ${unit}">${lines}${marks}</svg>
        <div class="partner-routes"><h4>${selected?'Trading partners':'Most active pairs'}</h4>${concentration}${routes||'No recorded pair'}</div></div><h4>Completed trades by month</h4>${calendar}<div class="atlas-controls">${selector}${controls}${filters}</div>
        <p>${deals.length} of ${payload.trades.length} completed receipts · Thicker links mean more shared deals. Select a pair for its receipts.</p></div>`+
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
      if(focus.requestedRight&&!inventories.picks.has(focus.requestedRight.id))return '<p>No acquisition receipt for '+
        esc(focus.requestedRight.label)+' in this archive season. Choose another season to continue the trace.</p>';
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
      function familyPath(trade,side){
        const graph=payload.family;
        if(!graph?.branches?.length||side.roster==null)return '';
        const receipts=new Map(payload.trades.map(t=>[t.id,t]));
        const byAsset=new Map([...inventories.players,...inventories.picks]);
        const description=asset=>byAsset.has(asset)?label(asset,byAsset.get(asset)):asset;
        const root=String(trade.id);
        const path=[{id:root,slot:side.roster}];
        const branches=(id,slot)=>graph.branches.filter(e=>e.source===id&&e.roster===slot&&(receipts.has(e.target)||graph.drafts[e.target]));
        let trail;
        try{trail=JSON.parse(focus.branch||'[]');}catch{trail=[];}
        if(Array.isArray(trail)&&trail[0]?.id===root&&trail[0]?.slot===side.roster){
          for(const next of trail.slice(1)){
            const last=path.at(-1);
            if(!next||path.some(s=>s.id===next.id)||!branches(last.id,last.slot).some(e=>e.target===next.id&&
              (next.slot===last.slot||e.receivedBy!=null&&e.receivedBy===next.slot)))break;
            path.push(next);
          }
        }
        const {id:cursor,slot}=path.at(-1),links=branches(cursor,slot);
        if(!links.length&&path.length===1)return '';
        const selected=receipts.get(cursor),draft=graph.drafts[cursor];
        const branchesOut=links.flatMap(e=>{
          const draft=graph.drafts[e.target], asset=description(e.asset);
          const step=(roster,action)=>({value:JSON.stringify([...path,{id:e.target,slot:roster}]),asset,action});
          const options=[step(slot,draft?'Drafted '+draft.name:'Inspect return package')];
          const buyer=receipts.get(e.target)?.sides.find(s=>s.roster===e.receivedBy);
          if(buyer)options.push(step(e.receivedBy,'Follow to '+buyer.franchise));
          return options;
        });
        const caption=({id,slot})=>graph.drafts[id]?'Drafted '+graph.drafts[id].name:
          receipts.get(id).completed.slice(0,10)+' · '+(receipts.get(id).sides.find(s=>s.roster===slot)?.franchise||'trade');
        return `<section class="family-path"><small>Exchange family · ${esc(side.franchise)}</small><h4>Where did the return go?</h4>
          <input type="hidden" data-history-focus="branch"><ol class="custody-path">${path.map((step,i)=>`<li><button data-family-step="${esc(JSON.stringify(path.slice(0,i+1)))}" ${i===path.length-1?'aria-current="step"':''}>${esc(caption(step))}</button></li>`).join('')}</ol>
          ${draft?'<p>Selected '+esc(draft.name)+' at '+esc(draft.slot)+'</p>':path.length>1?receipt(selected):''}
          ${branchesOut.length?`<ul class="custody-branches">${branchesOut.map(b=>`<li><button data-family-step="${esc(b.value)}"><small>${esc(b.asset)}</small>${esc(b.action)} ↗</button></li>`).join('')}</ul>`:'<small>No later verified exchange in this archive.</small>'}
          </section>`;
      }
      function renderExchange({trade,side,item}){
        const id='studio-transfer-selected';
        const linked=item.package;
        const subsequent=(item.successorTransfers||[]).map(key=>payload.successorReceipts?.[key])
          .filter(row=>row && row.season===payload.season+1 && Array.isArray(row.sides));
        const laterEvidence=subsequent.length?'<h4>Linked-season trade receipts</h4>'+subsequent.map(row=>receipt(row)).join(''):'';
        const trail=Number.isInteger(item.start)?(side.pickTrail||[]).slice(item.start+1,item.start+item.length):[];
        return `<article class="asset-tree"><p class="graph-caption">${esc(trade.completed.slice(0,10))} · ${esc(side.franchise)}</p>
          ${familyPath(trade,side)}${exchangeGraph(trade,side,item,id)}
          ${linked?`<details id="${id}-later"><summary>Later package evidence</summary><p>Transaction ${esc(linked.id)} · ${esc((linked.players||[]).join(' + ')||'No player return recorded')}.</p></details>`:''}
          ${receipt(trade,id)}${laterEvidence}
          ${kind==='picks'&&!trail.length?'<p>'+ (item.selected?'Draft selection verified.':item.reused?'Moved in a later deal.':'Further use unverified.')+'</p>':''}
          ${trail.length?`<section class="ed-custody-trail"><h4>Verified movements and draft outcome</h4><ol>${trail.map(t=>'<li>'+esc(t)+'</li>').join('')}</ol></section>`:''}
          </article>`;
      }
      const timeline=events.length>1?'<ol class="ed-custody-years" aria-label="Recorded acquisitions">'+events.map(e=>
        '<li><button type="button" data-acquisition-id="'+esc(e.trade.id)+'" aria-pressed="'+(e===selectedEvent)+'"><small>'+
        esc(e.trade.completed.slice(0,10))+'</small><b>'+esc(e.side.franchise)+'</b></button></li>').join('')+'</ol>':'';
      return `<section class="lineage-exhibit"><small>${esc(payload.season)} · Asset Genealogy</small><h3>${esc(label(key,events))}</h3>
        <div class="atlas-controls"><label>Asset type<select data-asset-type>${family}</select></label><label>Trace an asset<select data-history-focus="asset">${options}</select></label>${deals}</div>
        <p>Each fork shows the whole exchange. Separate acquisitions are shown only where a receipt identifies this asset.</p>${timeline}${renderExchange(selectedEvent)}</section>`;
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
      const peers=issue.scoringRanks?.find(p=>p.year===anchor.year);
      const obs=peers?.teams?.filter(t=>Number.isFinite(t.points))||[];
      const field=obs.length && Number.isFinite(anchor.points)?'<h4>Against the whole '+esc(anchor.year)+' field</h4>'+
        bars([...obs].sort((a,b)=>b.points-a.points).map(t=>[t.name,t.points]),'regular-season pts'):'';
      const titleGame=anchor.year===issue.season && issue.finalComparison?.length&&issue.finalComparison.every(r=>Number.isFinite(r.left?.points)&&Number.isFinite(r.right?.points))?'<h4>Where the final was won</h4>'+
        table(['Lineup slot',issue.champion,issue.runnerUp,'Point margin'],issue.finalComparison.map(r=>[
          r.slot||'Starter',r.left.name+' · '+num(r.left.points),r.right.name+' · '+num(r.right.points),num(r.left.points-r.right.points)])):'';
      const finalists=anchor.year===issue.season&&issue.finalists?.length===2?issue.finalists:[];
      // Finalist rows carry equivalent wins. Champion-cohort rows already carry a rate.
      const games=anchor.regularGames ?? issue.weekly?.length;
      function finalistRate(team){
        const valid=rate=>Number.isFinite(rate)&&rate>=0&&rate<=1;
        if(valid(team.allPlayRate))return 100*team.allPlayRate;
        if(team===finalists[0]&&team.name===anchor.name&&valid(anchor.allPlay))return 100*anchor.allPlay;
        const count=team.regularGames??games;
        return Number.isInteger(count)&&count>0&&Number.isFinite(team.allPlay)&&team.allPlay>=0&&team.allPlay<=count
          ?100*team.allPlay/count:null;
      }
      const finalistMeasures=[
        ['Title-game points','pts',t=>t.finalScore],
        ['Regular-season all-play','%',finalistRate]
      ];
      const finalPairs=finalistMeasures.filter(([, ,read])=>finalists.length===2&&finalists.every(t=>Number.isFinite(read(t))));
      const finalBrief=finalPairs.length?'<section class="final-match"><small>'+esc(anchor.year)+' final</small><h3>'+esc(finalists[0].name)+' vs '+esc(finalists[1].name)+'</h3>'+
        finalPairs.map(([label,unit,read])=>'<div><h4>'+label+'</h4>'+bars(finalists.map(t=>[t.name,read(t)]),unit)+'<small>Champion minus runner-up · '+num(read(finalists[0])-read(finalists[1]))+' '+(unit==='%'?'percentage points':unit)+'</small></div>').join('')+
        (finalPairs.some(pair=>pair[2]===finalistRate)&&finalists.some(t=>!Number.isFinite(t.allPlayRate)&&!(t===finalists[0]&&t.name===anchor.name&&Number.isFinite(anchor.allPlay)))?'<small>Historical finalist rates derived from rounded all-play wins are approximate.</small>':'')+'</section>':'';
      const finalistProfiles=anchor.year===issue.season && issue.finalists?.length===2?
        [['scoringSpread','Regular-season scoring variability','pts (SD)'],['scheduleGap','Head-to-head minus all-play','wins'],
         ['topShare','Largest title-lineup contribution','%'],['pointsAge','Age of title-game points','years']].filter(([key])=>issue.finalists.every(t=>Number.isFinite(t.profile?.[key]))):[];
      const finalistChart=finalistProfiles.length?'<h4>Champion and challenger</h4>'+finalistProfiles.map(([key,label,unit])=>'<h5>'+esc(label)+'</h5>'+
        bars(issue.finalists.map(t=>[t.name,t.profile[key]]),unit)).join(''):'';
      const routes=anchor.year===issue.season?(issue.starters||[]).filter(p=>p.route&&Number.isFinite(p.points)):[];
      const channels=new Map();
      routes.forEach(p=>channels.set(p.route,(channels.get(p.route)||0)+p.points));
      const construction=channels.size?'<h4>How the title lineup was acquired</h4>'+bars([...channels],'final pts')+
        '<p>'+routes.length+' of '+issue.starters.length+' starters have a verified arrival route.</p>':'';
      const prices=anchor.year===issue.season?(issue.investments||[]).filter(r=>Number.isFinite(r.firsts)):[];
      const spend=prices.length?'<h4>Draft capital in the title lineup</h4>'+
        bars(prices.map(r=>[r.name+' deal · '+r.year,r.firsts]),'firsts sent')+
        '<p>First-round rights sent in each recorded exchange for a final starter. Each figure covers the whole deal.</p>'+
        prices.map(r=>'<details><summary>'+esc(r.name)+' · full exchange</summary><p>Sent '+esc(r.sent.join(' + '))+'</p><p>Received '+esc(r.received.join(' + '))+'</p></details>').join(''):'';
      return finalBrief+'<div class="champion-profile"><small>Championship Fingerprint · '+esc(anchor.year)+'</small><h3>'+esc(anchor.name)+'</h3><p>Highlighted marker shows the selected champion in each eligible cohort.</p><div class="cohort-strips">'+strips+'</div></div><div class="atlas-controls">'+controls+versus+'</div><p>'+esc(issue.leagueName)+' · Championship Magazine through '+esc(issue.season)+'. '+
        (key==='allPlay'?'Regular-season all-play compares each weekly score to the other teams in that season.':'Point comparisons require the selected season or verified matching scoring rules, lineup format, season length and league size.')+'</p>'+field+finalistChart+titleGame+construction+spend+
        '<h4>'+esc(anchor.name)+' · '+num(measure.read(anchor))+(Number.isFinite(measure.read(anchor))?' '+esc(measure.unit):'')+'</h4><p>'+eligible.length+' of '+cohort.length+' eligible seasons have this measure.</p>'+
        bars(eligible.map(r=>[r.year+' · '+r.name,measure.read(r)]),measure.unit)+
        table(['Year','Champion','Record','Regular-season points per game','Title-game pts','Final margin (pts)'],rows.map(r=>[
          r.year,r.name,r.record,num(r.regularGames?r.points/r.regularGames:null),num(r.finalScore??(r.year===issue.season?issue.winningPoints:null)),num(r.margin)]))+
        (issue.finalists?.length?'<h4>'+esc(issue.season)+' finalists</h4>'+table(['Franchise','Record','Regular-season points','Final score'],
          issue.finalists.map(r=>[r.name,r.record,num(r.points),num(r.finalScore)])):'')+
        '<p>Point totals use each season’s league scoring. An unavailable dimension has no verified observation in this edition.</p>';
    }
    const published=issue.scoringRanks||[];
    const panels=[...new Map([...published,...(focus.rankPanels||[])].map(p=>[p.year,p])).values()].sort((a,b)=>a.year-b.year);
    const metrics={points:['Points scored','pts'],wins:['Head-to-head wins','wins'],winPct:['Head-to-head win rate','%'],
      allPlay:['All-play win rate','%'],ppg:['Points per game','pts/game'],against:['Points against','pts'],
      margin:['Average scoring margin','pts/game'],peak:['Highest weekly score','pts'],floor:['Lowest weekly score','pts']};
    for(const [key,label,unit] of [['deals','Completed trades','deals'],['firstsIn','Firsts acquired in trades','rights'],['firstsOut','Firsts sent in trades','rights']]){
      if(panels.some(p=>p.teams.some(t=>Number.isFinite(t.values?.[key]))))metrics[key]=[label,unit];
    }
    const metric=Object.hasOwn(metrics,focus.metric)?focus.metric:'points';
    const [measure,unit]=metrics[metric];
    // All franchises in a verified regular-season panel played the same number of weeks.
    const observedWeeks=new Map(panels.flatMap(p=>p.teams.map(t=>[t,p.weeks])));
    const legacyPpg=t=>metric==='ppg' && Number.isInteger(observedWeeks.get(t)) && observedWeeks.get(t)>0 && Number.isFinite(t?.points);
    const rankOf=t=>metric==='points'||legacyPpg(t)?t?.rank:t?.ranks?.[metric];
    const valueOf=t=>legacyPpg(t)?t.points/observedWeeks.get(t):metric==='points'?t?.points:t?.values?.[metric];
    const byOwner=focus.track==='owner';
    const identity=t=>JSON.stringify(byOwner?[t.slot,t.owner]:[t.slot]);
    const slots=new Map();
    for(const panel of panels)for(const t of panel.teams){
      if(!byOwner||t.owner){
        const entry={...t,lastYear:panel.year};
        slots.set(identity(t),entry);
        observedWeeks.set(entry,panel.weeks);
      }
    }
    const franchises=[...slots.values()].sort((a,b)=>b.lastYear-a.lastYear||(rankOf(a)??Infinity)-(rankOf(b)??Infinity));
    const selected=franchises.find(t=>identity(t)===focus.rank)||franchises[0];
    const rowsFor=t=>panels.map(panel=>({panel,entry:panel.teams.find(r=>identity(r)===identity(t))}));
    const missing=panels.filter(p=>!p.teams.every(t=>t.ranks)).map(p=>p.year);
    if(!panels.length&&Number.isInteger(issue.season))missing.push(issue.season);
    const earliest=panels[0];
    const more=earliest?.previous && earliest.year>Number(focus.minRankYear||0);
    const load=(years,caption)=>`<button type="button" data-rank-years="${years.join(',')}" ${focus.rankPending?'disabled':''}>${esc(caption)}</button>`;
    const activityYears=panels.filter(p=>p.year<focus.activeSeason&&!p.teams.every(t=>Number.isFinite(t.ranks?.deals))).map(p=>p.year);
    const activityButton=activityYears.length?`<button data-rank-years="${activityYears[activityYears.length-1]}" data-activity="true" ${focus.rankPending?'disabled':''}>Add ${activityYears[activityYears.length-1]} trade and draft-capital ranks</button>`:'';
    const actions=activityButton+(missing.length?load(missing,'Load all scorecard metrics · '+missing.join(', ')):'')+
      (more?load([earliest.year-1],'Add '+(earliest.year-1)+' season'):'')+
      (focus.rankStatus?'<p role="status">'+esc(focus.rankStatus)+'</p>':'');
    if(!selected)return actions+'<p>No verified franchise rank in this edition.</p>'+
      (issue.timeline?.length?table(['Season','Champion record','Regular-season points'],issue.timeline.map(r=>[r.year,r.record,num(r.points)])):'');
    const maximum=Math.max(2,...panels.map(p=>p.teams.length));
    const x=year=>54+218*(year-earliest.year)/Math.max(1,panels.at(-1).year-earliest.year);
    const y=rank=>14+120*(rank-1)/(maximum-1);
    const paths=(team,highlight)=>{
      let prior;
      const color=highlight?'#08765a':'#a6bad2';
      return rowsFor(team).map(({panel,entry})=>{
        const rank=rankOf(entry);
        if(!Number.isFinite(rank)){prior=null;return '';}
        const linked=prior&&panel.year===prior.year+1&&panel.previous!=null&&String(panel.previous)===String(prior.league);
        const line=linked?`<line x1="${x(prior.year)}" y1="${y(prior.rank)}" x2="${x(panel.year)}" y2="${y(rank)}" stroke="${color}" stroke-width="${highlight?3:1}"/>`:'';
        prior={year:panel.year,league:panel.league,rank};
        return line+(highlight?`<text x="${x(panel.year)}" y="${y(rank)-6}" text-anchor="middle" class="rank-value">#${rank}</text>`:'')+`<circle cx="${x(panel.year)}" cy="${y(rank)}" r="${highlight?4:2}" fill="${color}"><title>${esc(entry.name)} · ${panel.year} · #${rank}</title></circle>`;
      }).join('');
    };
    const axisPanels=panels.filter((p,i)=>i===panels.length-1 || i%Math.ceil(panels.length/5)===0);
    const plot=lines=>`<svg viewBox="0 0 312 176" role="img" aria-label="${esc(measure)} rank by regular season, first at top">
        <text transform="translate(12 77) rotate(-90)" text-anchor="middle">League rank</text>
        ${[...new Set([1,Math.ceil(maximum/2),maximum])].map(r=>`<text x="40" y="${y(r)+3}" text-anchor="end">#${r}</text><path d="M46 ${y(r)}H285" stroke="#d7e1ed"/>`).join('')}${lines}
        ${axisPanels.map(p=>`<text x="${x(p.year)}" y="151" text-anchor="middle">${p.year}</text>`).join('')}
        <text x="158" y="169" text-anchor="middle">Regular season (year)</text></svg>`;
    const selector=(key,label,options,chosen)=>`<label>${label}<select data-history-focus="${key}">${options.map(([v,text])=>`<option value="${esc(v)}" ${v===chosen?'selected':''}>${esc(text)}</option>`).join('')}</select></label>`;
    const controls=selector('metric','Rank franchises by',Object.entries(metrics).map(([k,m])=>[k,m[0]]),metric)+
      selector('track','Follow',[['slot','Franchise slot'],['owner','Owner tenure in franchise']],byOwner?'owner':'slot')+
      selector('rank','Highlight franchise',franchises.map(t=>[identity(t),t.name]),identity(selected));
    const yearRows=t=>rowsFor(t).map(({panel,entry})=>[panel.year,entry?.name||'Unmatched',Number.isFinite(rankOf(entry))?'#'+rankOf(entry):'Unavailable',num(valueOf(entry))]);
    const headers=['Season','Franchise','League rank',measure+' ('+unit+')'];
    const hasRank=panels.some(p=>p.teams.some(t=>Number.isFinite(rankOf(t))));
    const latest=rowsFor(selected).filter(({entry})=>Number.isFinite(rankOf(entry))).at(-1);
    const headline=esc(selected.name)+(latest?' · #'+rankOf(latest.entry)+' in '+latest.panel.year:'');
    const changes=panels.slice(1).filter((p,i)=>p.previous!=null && String(p.previous)===String(panels[i].league) &&
      p.basis && panels[i].basis && p.basis!==panels[i].basis).map(p=>p.year);
    const leagueTable='<details><summary>All franchise ranks by season</summary>'+
      table(['Franchise',...panels.map(p=>p.year)],franchises.map(t=>[t.name,...rowsFor(t).map(({entry})=>
        Number.isFinite(rankOf(entry))?'#'+rankOf(entry):'—')]))+'</details>';
    const current=panels.at(-1),prior=panels.at(-2);
    const now=current.teams.find(t=>identity(t)===identity(selected)),then=prior?.teams.find(t=>identity(t)===identity(selected));
    const connected=now&&then&&current.year===prior.year+1&&current.previous!=null&&String(current.previous)===String(prior.league);
    const movement=connected&&Number.isFinite(rankOf(now))&&Number.isFinite(rankOf(then))?
      `<p><b>${esc(now.name)}</b> · #${rankOf(then)} in ${prior.year} → #${rankOf(now)} in ${current.year} for ${esc(measure.toLowerCase())}.</p>`:'';
    const peer=now&&window.fsfflStudioLibrary?.historicalPeer(current,prior,now.slot);
    const comparable=peer?`<aside class="historical-comparison"><small>Across the archive</small><h4>A similar season for ${esc(now.name)}</h4>
      <p>Among the ${peer.size-1} other franchises in ${prior.year}, only ${esc(peer.peer.name)} finished within one place on all three measures.</p>
      ${table(['League rank',current.year+' · '+now.name,prior.year+' · '+peer.peer.name],[['Points scored','points'],['Wins','wins'],['Trade activity','deals']].map(([label,key])=>[label,'#'+now.ranks[key],'#'+peer.peer.ranks[key]]))}</aside>`:'';
    const available=rowsFor(selected).filter(({entry})=>Number.isFinite(rankOf(entry)));
    const inspection=available.find(({panel})=>String(panel.year)===focus.inspectYear)||available.at(-1);
    const preceding=inspection&&available.find(({panel})=>panel.year===inspection.panel.year-1 &&
      panel.league!=null && String(panel.league)===String(inspection.panel.previous) &&
      panel.basis && panel.basis===inspection.panel.basis && panel.teams.length===inspection.panel.teams.length);
    const shift=preceding?rankOf(preceding.entry)-rankOf(inspection.entry):null;
    const shiftReading=preceding?' · '+(shift===0?'Held rank':(shift>0?'Rose ':'Fell ')+Math.abs(shift)+' place'+(Math.abs(shift)===1?'':'s'))+' since '+preceding.panel.year:'';
    const seasonInspector=inspection?'<div class="ed-rank-inspector">'+
      selector('inspectYear','Inspect a season',available.map(({panel})=>[String(panel.year),String(panel.year)]),String(inspection.panel.year))+
      '<strong>#'+rankOf(inspection.entry)+'</strong><span>'+esc(inspection.entry.name)+' · '+
      esc(measure)+' · '+num(valueOf(inspection.entry))+' '+esc(unit)+shiftReading+'</span></div>':'';
    return `<figure class="rank-race"><figcaption><small>Regular season · ${esc(measure)}</small><h3>${headline}</h3></figcaption>
      ${hasRank?plot(franchises.filter(t=>t!==selected).map(t=>paths(t,false)).join('')+paths(selected,true)):'<p>This edition has no verified ranks for this measure. Open the season scorecards below.</p>'}${seasonInspector}<div class="atlas-controls">${controls}</div></figure>`+
      (changes.length?'<p>League settings changed entering '+esc(changes.join(', '))+'. Each point still shows the finish under that year’s rules.</p>':'')+
      movement+comparable+actions+'<p>Each rank is relative to that season’s league. #1 is the highest value. Ties share rank. A gap means the season, franchise link or measure is unverified.</p>'+leagueTable+
      franchises.map(t=>'<details><summary>'+esc(t.name)+'</summary>'+plot(paths(t,true))+table(headers,yearRows(t))+'</details>').join('');
  }
  return {titles,source,endpoint,render};
})();
