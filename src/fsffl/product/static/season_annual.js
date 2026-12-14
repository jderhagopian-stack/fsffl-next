(() => {
  const h=reportEsc, num=reportNum, pct=reportPct;
  const titles={almanac:'Preseason Preview',review:'Year in Review'};
  const sheet=(label,body)=>`<section class="sa-sheet"><p class="sa-label">${h(label)}</p>${body}</section>`;
  const story=s=>s?`<h4>${h(s.headline)}</h4><p>${h(s.body)}</p>`:'';
  const match=(team,g)=>`Week ${g.week} against ${h(g.opponent)} · ${num(g.points,2)}–${num(g.opposingPoints,2)}`;
  function dossier(t,index,pre,history,scale){
    const metrics=pre?[[num(t.wins),'Projected wins'],[pct(t.playoff),'Playoffs'],[pct(t.title),'Title']]:
      [[h(t.record),'Record'],[num(t.points,2),'Points scored'],[num(t.allPlay,1),'Schedule-neutral wins']];
    let body=pre&&t.outlookStory ? `<p class="sa-label">Preseason outlook · ${h(t.competitiveState)}</p>${story(t.outlookStory)}` : '';
    body+=story(t.story);
    if(pre){
      if(t.players.length)body+=`<h4>Projected starters</h4><ul class="sa-lineup">${t.players.map(p=>
        `<li><small>${h(p.slot)}</small> <button data-sa-player="${h(p.id)}">${h(p.name)}</button><b>${num(p.points)}</b></li>`).join('')}</ul><small>Projected points over the full NFL season</small>`;
      if(t.picks)body+=`<h4>Draft hand</h4><p>${t.picks.map(p=>`${p.year} round ${p.round}${p.count>1?` × ${p.count}`:''}`).join(' · ')||'No picks held.'}</p>`;
    }else{
      body+=`<h4>The high score</h4><p>${match(t,t.best)} (${t.best.won?'win':t.best.tied?'tie':'loss'}).</p>`;
      if(t.loss && t.loss.week!==t.best.week)body+=`<h4>The hardest loss to swallow</h4><p>${match(t,t.loss)}. Their highest score in a loss.</p>`;
    }
    if(history){
      const gap=t.wins+t.ties/2-t.allPlay;
      const question=gap>1?`Their scores were worth about ${num(t.allPlay)} wins against the whole league. Can they score enough to repeat that ${h(t.record)} record if the schedule turns?`:
        gap< -1?`Their ${h(t.record)} finish undersells the scoring. Against every opponent each week, those scores were worth ${num(t.allPlay)} wins. Can they keep that pace?`:
        `Their ${h(t.record)} finish tracked the scoring fairly closely. Can they lift their weekly floor toward that ${num(t.best.points,2)}-point high?`;
      body=`<h4>The question for opening day</h4><p>${question}</p><p>Last season’s high: ${match(t,t.best)}.</p>`;
    }
    if(t.weekly?.length && scale>0){
      body+=`<figure class="sa-trend"><figcaption>${history?'Last season':'Regular season'} · points by week</figcaption><div>${t.weekly.map((v,w)=>`<i style="height:${Math.max(0,v)/scale*100}%" title="Week ${w+1} · ${num(v,2)} points"></i>`).join('')}</div><small>W1 <span>W${t.weekly.length}</span></small></figure>`;
    }
    return `<article class="sa-dossier" id="sa-team-${index}"><h3>${h(t.name)}</h3><div class="sa-metrics">${metrics.map(([v,k])=>`<div><b>${v}</b><small>${k}</small></div>`).join('')}</div>${body}</article>`;
  }
  function featureChart(chart){
    const peak=chart.kind==="probability"?100:Math.max(1,...chart.rows.map(r=>r.value));
    const rows=chart.rows.map(r=>{
      let mark;
      if(chart.kind==='rank'){
        const offset=(r.value-1)/Math.max(chart.max-1,1)*100;
        mark=`<i class="sa-rank-track"><em style="left:${offset}%"></em></i>`;
      }else if(chart.kind==='picks'){
        mark=`<i class="sa-pick-marks">${'<em></em>'.repeat(r.own)}${'<em class="via"></em>'.repeat(r.value-r.own)}</i>`;
      }else{
        mark=`<i class="sa-point-track"><em style="width:${Math.max(0,r.value)/peak*100}%"></em></i>`;
      }
      return `<li><span>${h(r.label)}</span><div aria-hidden="true">${mark}</div><b>${chart.kind==='rank'?'#':''}${h(r.value)}</b></li>`;
    }).join('');
    return `<figure class="sa-evidence"><figcaption>${h(chart.title)}</figcaption><small>${h(chart.unit)}</small><ul>${rows}</ul>${chart.ifTraded?`<div class="sa-terms"><span><small>Offer at WR</small><b>${h(chart.ifTraded.outgoing)}</b></span><span><small>Next WR in reserve</small><b>${h(chart.ifTraded.remaining)}</b></span></div>`:''}${chart.kind==='rank'?`<div class="sa-axis">1st <span>Last</span></div>`:chart.kind==='picks'?'<small class="sa-key"><b>■</b> Own first <b>▧</b> Acquired first</small>':''}</figure>`;
  }
  function folio(name,page){
    return `<footer class="sa-folio"><span>${h(name)}</span><b>Franchise file · ${page} / 2</b></footer>`;
  }
  function openingReceipt(t,issue){
    const tape=issue.tradeTape||[];
    if(!tape.length||issue.teams.filter(team=>team.name===t.name).length!==1)return '';
    const starters=t.players.filter(p=>Number.isFinite(p.points));
    const matches=[];
    for(const player of starters){
      if(issue.teams.flatMap(team=>team.players).filter(p=>p.name===player.name).length!==1)continue;
      const touches=tape.filter(d=>d.parties.some(p=>p.incoming.includes(player.name)||p.outgoing.includes(player.name)));
      const last=touches.sort((a,b)=>b.closed.localeCompare(a.closed))[0];
      if(!last||touches.filter(d=>d.closed===last.closed).length!==1)continue;
      const recipient=last.parties.filter(p=>p.incoming.includes(player.name));
      if(recipient?.length===1&&recipient[0].name===t.name&&recipient[0].outgoing.length)
        matches.push({player,deal:last,party:recipient[0]});
    }
    matches.sort((a,b)=>b.player.points-a.player.points||a.player.name.localeCompare(b.player.name));
    if(!matches.length)return '';
    const {player,deal,party}=matches[0];
    const paid=party.outgoing.filter(a=>!a.startsWith('$'));
    if(!paid.length)return '';
    const price=paid.slice(0,2).join(' and ');
    return `<aside class="sa-origin"><h4>How this lineup was built</h4><p>On ${h(deal.date.slice(5))}, ${h(t.name)} acquired ${h(player.name)}${party.incoming.length>1?' in a package':''}. ${h(price)} ${paid.length>1?'were':'was'} ${paid.length===party.outgoing.length&&paid.length<=2?'the return':'part of the price'}. By opening day, ${h(player.name)} had the projected ${h(player.slot)} start.</p></aside>`;
  }
  function scoutingPage(t,index,file,fileIndex,leagueNote='',identity=''){
    const roster=file?.players;
    const names=new Map();
    for(const player of roster||[])if(player.name)names.set(player.name,names.has(player.name)?null:player.id);
    const labels=[...names.keys()].filter(n=>names.get(n)).sort((a,b)=>b.length-a.length);
    const linked=text=>{
      let rest=text, html='';
      while(rest){
        let first=rest.length, found;
        for(const name of labels){
          const i=rest.indexOf(name);
          if(i>=0&&i<first){first=i;found=name}
        }
        html+=h(rest.slice(0,first));
        if(!found)break;
        html+=`<button class="sa-inline-player" data-sa-player="${h(names.get(found))}">${h(found)}</button>`;
        rest=rest.slice(first+found.length);
      }
      return html;
    };
    const f=t.feature;
    const metric=(value,label)=>`<span><b>${h(value)}</b><small>${h(label)}</small></span>`;
    const odds=v=>v>0&&v<.001?'<0.1%':pct(v);
    const metrics=[
      Number.isFinite(t.wins)&&metric(num(t.wins,1),'Projected wins'),
      Number.isFinite(t.playoff)&&metric(odds(t.playoff),'Playoff chance'),
      Number.isFinite(t.title)&&metric(odds(t.title),'Title chance'),
      file?.picksKnown&&metric(file.picks.filter(p=>p.round===1).length,'First-round picks')
    ].filter(Boolean).join('');
    return `<article id="sa-team-${index}" class="sa-feature sa-franchise"><header><p class="sa-kicker">Franchise file <span>${h(t.competitiveState)}</span></p><h3>${h(t.name)}</h3>${identity?`<p class="sa-identity">${h(identity)}</p>`:''}<p class="sa-file-question">${h(f.headline)}</p></header>
      <div class="sa-tale sa-team-metrics">${metrics}</div>
      <h4>The team in one take</h4><p class="sa-deck">${linked(f.lead)}</p>
      ${featureChart(f.chart)}
      ${f.breaking?`<div class="sa-room"><section><h4>The breaking point</h4><p>${linked(f.breaking)}</p></section><section><h4>The path to the title</h4><p>${linked(f.path)}</p></section></div>`:''}
      <aside class="sa-call"><h4>The GM decision</h4><p>${linked(f.call)}</p></aside>
      ${f.turn?`<p class="sa-reconsider"><b>What would change my mind</b> · ${linked(f.turn)}</p>`:''}
      ${leagueNote?`<p class="sa-file-angle"><b>From the league desk</b> ${linked(leagueNote)}</p>`:''}
      <a class="sa-file-nav" href="#sa-inventory-${fileIndex}">See the roster and picks →</a></article>${folio(t.name,1)}`;

  }
  function gmFile(team,date,index,paired=false,receipt='',scouts=[],scoutIndex=null,projected=[]){
    const forecast=new Map(scouts.filter(p=>p.team===team.id).map(p=>[p.id,p.points]));
    const savedBench=new Set(team.players.filter(p=>p.slot==='BENCH').map(p=>p.id));
    const promoted=projected.filter(p=>savedBench.has(p.id));
    const audition=promoted.length?`<p class="sa-roster-audition"><b>Off the bench in the projection</b> ${promoted.map(p=>`${h(p.name)} at ${h(p.slot)}`).join(' · ')}</p>`:'';
    const groups = new Map();
    for(const player of team.players){
      if(!groups.has(player.position))groups.set(player.position,[]);
      groups.get(player.position).push(player);
    }
    const firsts=team.picks.filter(p=>p.round===1);
    const superflex=team.players.find(p=>p.slot==='SUPERFLEX' && p.position!=='QB');
    const own=firsts.filter(p=>p.origin===team.name);
    const incoming=firsts.filter(p=>p.origin!==team.name);
    let take;
    if(superflex)take=`${superflex.name} was in the Superflex spot. What would it cost to put a second quarterback there?`;
    else if(team.picksKnown && incoming.length)take=`Another team's season matters here. ${incoming[0].origin} originally owned a ${incoming[0].year} first that now belongs to ${team.name}. Keep the pick and a rough season for its original owner could pay off.`;
    else if(team.picksKnown && !firsts.length && team.picks.length)take='There is no first-rounder in this draft hand. Buying a starter would mean dealing from the roster or asking the other owner to take later picks.';
    else if(team.picksKnown && own.length)take=`The ${own[0].year} first is still in hand. That's the first question when someone offers a veteran: does the upgrade justify handing over your own draft position?`;
    const reserveOrder={BENCH:1,IR:2,TAXI:3};
    const role=p=>reserveOrder[p.slot]??0;
    const label=p=>role(p)===0 ? `Starter · ${p.slot}` : ({BENCH:'Bench',IR:'IR',TAXI:'Taxi'})[p.slot];
    for(const players of groups.values()){
      players.sort((a,b)=>role(a)-role(b) || a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
    }
    const positions=['QB','RB','WR','TE','K','DST'];
    const posRank=pos=>positions.includes(pos)?positions.indexOf(pos):positions.length;
    const roster=[...groups].sort(([a],[b])=>posRank(a)-posRank(b)||a.localeCompare(b)).map(([pos,players])=>
      `<section><h4>${h(pos)} · ${players.length}</h4><ul>${players.map(p=>`<li><button data-sa-player="${h(p.id)}">${h(p.name)}</button><small>${h(label(p))}</small>${forecast.size?`<b class="sa-roster-points">${Number.isFinite(forecast.get(p.id))?num(forecast.get(p.id),1):'—'}</b>`:''}</li>`).join('')}</ul></section>`).join('');
    const years=[...new Set(team.picks.map(p=>p.year))];
    const draft=years.map(y=>`<section><h4>${y}</h4><ul>${team.picks.filter(p=>p.year===y).map(p=>`<li>Round ${p.round} · ${p.origin===team.name?'own pick':'via '+h(p.origin)}</li>`).join('')}</ul></section>`).join('');
    return sheet('Front office file · '+date,`<article class="sa-file" id="sa-inventory-${index}"><h3>${h(team.name)}</h3><p>${team.players.length} players · ${team.picksKnown?`${team.picks.length} draft picks · ${firsts.length} first-rounders`:"Draft holdings unverified"}</p>${!paired&&team.decision?story(team.decision):''}${!paired&&take&&!(superflex&&team.decision)?`<blockquote>${h(take)}</blockquote>`:''}${receipt}${audition}<h4>The roster</h4>${forecast.size?'<p class="sa-inventory-key">Saved lineup slots · Full-season projected points · — means no forecast</p>':''}<div class="sa-depth${forecast.size?' sa-scored-depth':''}">${roster}</div><h4>The draft hand</h4><div class="sa-picks">${team.picksKnown?(draft||'No picks held.'):'The saved roster does not establish the complete draft hand.'}</div>${paired?`<a class="sa-file-nav" href="#sa-team-${scoutIndex}">← Back to the scouting report</a>`:''}</article>${paired?folio(team.name,2):''}`);
  }
  function capitalComparison(issue,useWins=false){
    if(!issue.inventory || !issue.teams.length)return;
    const oddsKey=useWins?'wins':issue.teams.every(t=>Number.isFinite(t.title))?'title':'playoff';
    const metric=useWins?'projected wins':oddsKey==='title'?'championship':'playoff';
    const holdings=new Map(issue.inventory.teams.filter(t=>t.picksKnown).map(t=>[t.id,t]));
    const rows=issue.teams.flatMap(t=>{
      const file=holdings.get(t.id);
      return file&&Number.isFinite(t[oddsKey])?[{id:t.id,name:t.name,odds:t[oddsKey],firsts:file.picks.filter(p=>p.round===1).length}]:[];
    });
    if(rows.length<2)return;
    const maxX=Math.max(1,...rows.map(r=>r.firsts));
    const maxY=useWins?Math.max(4,4*Math.ceil(Math.max(...rows.map(r=>r.odds))/4)):Math.min(1,Math.max(.1,Math.ceil(Math.max(...rows.map(r=>r.odds))*10)/10));
    const byOdds=[...rows].sort((a,b)=>b.odds-a.odds||b.firsts-a.firsts);
    const richest=[...rows].sort((a,b)=>b.firsts-a.firsts||b.odds-a.odds)[0];
    const top=byOdds[0];
    const lean=byOdds.find(r=>r!==top&&r.firsts<top.firsts&&r!==richest);
    const leads=[...new Set([top,lean,richest].filter(Boolean))];
    const rate=r=>useWins?num(r.odds,1):r.odds>0&&r.odds<.001?'<0.1%':pct(r.odds);
    return {rows,maxX,maxY,oddsKey,metric,top,lean,richest,leads,rate};
  }
  function capitalPlot(chapter,issue){
    const useWins=Boolean(issue.chapters?.scouts?.length)&&issue.teams.every(t=>Number.isFinite(t.wins));
    const comparison=capitalComparison(issue,useWins);
    if(!comparison)return;
    const {rows,maxX,maxY,oddsKey,metric,top,lean,richest,leads,rate}=comparison;
    const marks=rows.map((r,i)=>{
      const k=leads.indexOf(r);
      return `<button type="button" aria-label="${h(r.name)}" class="sa-dot ${k>=0?'sa-dot-key':''} ${i===0?'sa-selected':''}" data-plot-index="${i}" style="left:${r.firsts/maxX*100}%;bottom:${r.odds/maxY*100}%"></button>`;
    }).join('');
    const ticks=[0,1,2,3,4].map(i=>`<i style="bottom:${i*25}%"><span>${useWins?num(i*maxY/4,0):num(i*maxY*25,maxY<.2?1:0)+'%'}</span></i>`).join('');
    const xTicks=Array.from({length:maxX+1},(_,i)=>i).filter(i=>i===maxX||i%Math.ceil(maxX/8)===0)
      .map(i=>`<small style="left:${i/maxX*100}%">${i}</small>`).join('');
    const labelled=[...leads].sort((a,b)=>b.odds-a.odds);
    const labels=labelled.map((r,i)=>{
      const y=(i+.5)/labelled.length*100;
      return `<button type="button" data-label-index="${rows.indexOf(r)}" style="top:${y}%">${h(r.name)}</button>`;
    }).join('');
    const leaders=labelled.map((r,i)=>`<line x1="${r.firsts/maxX*100}" y1="${100-r.odds/maxY*100}" x2="100" y2="${(i+.5)/labelled.length*100}" vector-effect="non-scaling-stroke"/>`).join('');
    const rest=rows.filter(r=>!leads.includes(r)).map(r=>`<li>${h(r.name)} <b>${r.firsts} · ${h(rate(r))}</b></li>`).join('');
    const options=rows.map((r,i)=>`<option value="${i}">${h(r.name)} · ${r.firsts} first${r.firsts===1?'':'s'} · ${h(rate(r))}</option>`).join('');
    chapter('Opening argument / Draft capital',useWins?'Who can afford a bad September?':oddsKey==='title'?'Who can buy a better shot at the title?':'Who can afford to chase January?',
      `<p>${h(top.name)} led the ${metric} board at ${h(rate(top))} with ${top.firsts} first-round picks in hand. ${richest!==top?`${h(richest.name)} controlled ${richest.firsts} firsts at ${h(rate(richest))}. Those owners could hear the same offer and have entirely different reasons to pick up the phone.`:'The leader also held the most firsts.'}</p>
       <figure class="sa-capital"><figcaption>First-round picks × ${metric}${useWins?'':' chance'}</figcaption><div class="sa-plot-frame"><div class="sa-scatter"><svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">${leaders}</svg><div class="sa-gridlines">${ticks}</div>${marks}<div class="sa-xaxis">${xTicks}</div></div><div class="sa-point-names">${labels}</div></div><small class="sa-xlabel">Future first-round picks held</small>
       <label class="sa-plot-select">Find a franchise <select>${options}</select></label><div class="sa-printfield"><small>Rest of the field · firsts and ${metric}${useWins?'':' chance'}</small><ul>${rest}</ul></div></figure>
       ${lean&&useWins?`<p><b>One starter on the market.</b> ${h(lean.name)} projects for ${rate(lean)} wins. ${lean.firsts===1?'Spend a first on help and the last first is gone.':`It holds ${lean.firsts} firsts.`} ${h(top.name)} could pay the same price and still have ${top.firsts-1}.</p>`:lean?`<p><b>The price of one pick.</b> ${h(lean.name)} had ${lean.firsts} first${lean.firsts===1?'':'s'} and a ${h(rate(lean))} ${metric} chance. An upgrade that costs one first would leave ${top.firsts-1} on ${h(top.name)}’s books${lean.firsts>0?` and ${lean.firsts-1} on ${h(lean.name)}’s.`:`; ${h(lean.name)} would have to acquire the pick first.`}</p>`:''}`);
  }

  function productionAgeChapter(chapter,issue){
    const profiles=issue.chapters.ages||{};
    const all=issue.teams.map(t=>({name:t.name,...profiles[t.id]}));
    const rows=all.filter(t=>Number.isFinite(t.pointsAge)).sort((a,b)=>(b.pointsAge-b.rosterAge)-(a.pointsAge-a.rosterAge));
    if(!rows.length)return;
    const lo=Math.floor(Math.min(...rows.map(r=>Math.min(r.rosterAge,r.pointsAge))))-1;
    const hi=Math.ceil(Math.max(...rows.map(r=>Math.max(r.rosterAge,r.pointsAge))))+1;
    const pos=x=>(x-lo)/(hi-lo)*100;
    const a=rows[0], young=rows.at(-1);
    const lines=rows.map(r=>{
      const x=pos(r.rosterAge),y=pos(r.pointsAge);
      return `<li><span>${h(r.name)}</span><i aria-hidden="true"><b style="left:${Math.min(x,y)}%;width:${Math.abs(y-x)}%"></b><em style="left:${x}%"></em><strong style="left:${y}%"></strong></i><small>${num(r.rosterAge,1)} → ${num(r.pointsAge,1)}</small></li>`;
    }).join('');
    const missing=all.filter(r=>!Number.isFinite(r.pointsAge)).map(r=>r.missing?.length?`${r.name} (missing projection for ${r.missing.join(', ')})`:r.name);
    chapter('05 / Age and production','How old are the points?',
      `<p>${h(a.name)} averaged ${num(a.rosterAge,1)} years across the roster. Weight the projected starters by the points each was expected to score, and the age moves to <b>${num(a.pointsAge,1)}</b>. ${a.pointsAge>a.rosterAge?'The young names on the roster make the scoring core look younger than it is.':''}</p>
       <figure class="sa-age"><figcaption>The roster on paper and the lineup doing the scoring</figcaption><small>○ Average roster age &nbsp; ● Age weighted by projected starter points</small><ul>${lines}</ul></figure>
       ${young!==a&&young.pointsAge<young.rosterAge?`<p><b>The reverse case.</b> ${h(young.name)}’s projected points came from a younger lineup (${num(young.pointsAge,1)}) than the roster average (${num(young.rosterAge,1)}).</p>`:''}
       ${missing.length?`<small>Outside this comparison: ${h(missing.join('; '))}.</small>`:''}`);
  }
  function lineupMarket(chapter,issue){
    const depth=issue.chapters.depth;
    const slots=issue.chapters.format?.slots;
    if(!depth||!slots)return;
    const wrs=issue.teams.flatMap(t=>{
      const r=depth[t.id]?.WR;
      return r&&r.count===slots.WR?[{team:t, ...r}]:[];
    });
    if(slots.WR>=2&&wrs.length>=2){
      const doors=[...wrs].filter(r=>r.reserve).map(r=>{
        const fits=wrs.filter(o=>o.team.id!==r.team.id&&r.reserve.points>o.starter.points);
        return {...r,fits};
      }).sort((a,b)=>b.fits.length-a.fits.length||b.reserve.points-a.reserve.points);
      const lead=doors[0];
      const peak=Math.max(1,...wrs.flatMap(r=>[r.starter.points,r.reserve?.points||0]));
      const omitted=issue.teams.filter(t=>!wrs.some(r=>r.team.id===t.id));
      const bands=[...wrs].sort((a,b)=>b.starter.points-a.starter.points).map(r=>{
        const dot=p=>100*p.points/peak;
        const a=dot(r.starter), b=r.reserve?dot(r.reserve):a;
        return `<li><div><b>${h(r.team.name)}</b><small>${h(r.starter.name)} · ${num(r.starter.points,0)}</small></div><i aria-hidden="true"><em style="left:${Math.min(a,b)}%;width:${Math.abs(a-b)}%"></em>${r.reserve?`<u style="left:${b}%"></u>`:''}<strong style="left:${a}%"></strong></i><small>${r.reserve?h(r.reserve.name)+' · '+num(r.reserve.points,0):'No unused active WR'}</small></li>`;
      }).join('');
      const fit=lead?.fits.slice().sort((a,b)=>a.starter.points-b.starter.points)[0];
      chapter('Roster economics / Wide receivers',lead?.fits.length?`${lead.reserve.name} has a job somewhere`:'Who catches the last starting spot?',
        `<p>Every owner has to start ${slots.WR} receivers. ${fit?`${h(lead.reserve.name)} sits outside ${h(lead.team.name)}’s projected lineup, yet his forecast beats the last dedicated WR starter on ${lead.fits.length} of the other ${wrs.length-1} teams we can compare. Start the conversation at ${h(fit.team.name)}, where ${h(fit.starter.name)} holds that spot.`:'The distance between the last starter and the next receiver tells you which teams can absorb a missed Sunday.'}</p>
         <figure class="sa-depth-chart"><figcaption>The last starting WR and the next man up</figcaption><small>● Lowest projected points among dedicated WR starters &nbsp; ○ Best active WR outside the projected lineup · NFL season points</small><ul>${bands}</ul>${omitted.length?`<small>Incomplete starter or reserve comparison · ${h(omitted.map(t=>t.name).join(', '))}</small>`:''}</figure>`);
    }
    if(!slots.SUPERFLEX)return;
    const spare=issue.teams.flatMap(t=>{
      const p=depth[t.id]?.QB?.reserve;
      return p?[{t,p}]:[];
    }).sort((a,b)=>b.p.points-a.p.points);
    const seats=issue.teams.flatMap(t=>t.players.filter(p=>p.slot==='SUPERFLEX'&&Number.isFinite(p.points)).map(p=>({t,p})));
    if(!spare.length||!seats.length)return;
    const owner=spare[0], seat=[...seats].filter(r=>r.t.id!==owner.t.id).sort((a,b)=>a.p.points-b.p.points)[0];
    if(!seat||owner.p.points<=seat.p.points)return;
    chapter('Roster economics / Superflex','The quarterback on somebody else’s bench',
      `<p>${h(owner.t.name)} can leave ${h(owner.p.name)} outside the lineup. ${h(seat.t.name)} has ${h(seat.p.name)} penciled in at Superflex. Set the two preseason forecasts beside each other and you can see why the second owner might make a call.</p>`+
      featureChart({kind:'points',title:'One open negotiation',unit:'Projected full-season fantasy points · individual players',rows:[{label:owner.p.name,value:Math.round(owner.p.points)},{label:seat.p.name,value:Math.round(seat.p.points)}]})+
      `<div class="sa-room"><section><h4>Why pick up the phone?</h4><p>${h(owner.p.name)} projects for ${num(owner.p.points-seat.p.points,0)} more points over an NFL season. That buys ${h(seat.t.name)} a reason to ask for a price.</p></section><section><h4>Why hang up?</h4><p>${h(owner.t.name)} would be trading its highest-projected unused quarterback. The return has to justify living through the next missed QB start.</p></section></div>`);
  }

  function receiptTerms(assets){
    const others=[], picks=new Map();
    let cash=0;
    for(const asset of assets){
      const faab=asset.match(/^\$(\d+) FAAB$/);
      const pick=asset.match(/^(.+) · (\d{4}) Round (\d+)$/);
      if(faab)cash+=Number(faab[1]);
      else if(pick){
        const key=pick[1]+' · '+pick[2];
        if(!picks.has(key))picks.set(key,[]);
        picks.get(key).push(pick[3]);
      }else others.push(asset);
    }
    for(const [key,rounds] of picks){
      others.push(key+' '+(rounds.length===1?'round ':'rounds ')+rounds.join(', '));
    }
    if(cash)others.push('$'+cash+' FAAB');
    return others.join(' · ')||'No assets recorded';
  }

  // A single starter exchanged for multiple starters and future picks makes a
  // cover only when the opening lineups and both halves of the receipt agree.
  function coverExchange(issue){
    const names=new Map(), starters=new Map();
    for(const team of issue.teams){
      names.set(team.name,names.has(team.name)?null:team);
      for(const player of team.players)starters.set(player.name,starters.has(player.name)?null:{team,player});
    }
    const candidates=[];
    for(const deal of issue.tradeTape||[]){
      if(deal.parties.length!==2)continue;
      for(const seller of deal.parties){
        const buyer=deal.parties.find(p=>p!==seller);
        if(seller.outgoing.length!==1||!names.get(seller.name)||!names.get(buyer.name)||seller.name===buyer.name)continue;
        const [asset]=seller.outgoing, star=starters.get(asset);
        if(star?.team.name!==buyer.name||buyer.incoming.length!==1||buyer.incoming[0]!==asset)continue;
        if(JSON.stringify([...seller.incoming].sort())!==JSON.stringify([...buyer.outgoing].sort()))continue;
        const players=[], picks=[];
        for(const term of seller.incoming){
          const pick=term.match(/^(.+) · (\d{4}) Round (\d+)$/);
          if(pick)picks.push({origin:pick[1],year:Number(pick[2]),round:Number(pick[3])});
          else if(starters.get(term)?.team.name===seller.name)players.push(starters.get(term).player);
        }
        if(players.length<2||!picks.length||players.length+picks.length!==seller.incoming.length||
           new Set(seller.incoming).size!==seller.incoming.length)continue;
        candidates.push({deal,seller,buyer,star:star.player,players,picks});
      }
    }
    return candidates.sort((a,b)=>b.players.length-a.players.length||b.picks.length-a.picks.length||
      a.deal.closed.localeCompare(b.deal.closed)||a.deal.id.localeCompare(b.deal.id))[0];
  }

  function tradeCover(issue,lead){
    const {seller,buyer,star,players,picks,deal}=lead;
    const otherFlex=issue.teams.find(t=>t.name===buyer.name)?.players.find(p=>p.slot==='FLEX'&&p.id!==star.id);
    const number=n=>['zero','one','two','three','four','five','six','seven','eight','nine'][n]||String(n);
    const playerMark=p=>`<div class="sa-kit"><i aria-hidden="true">${h(p.slot)}</i><span>${h(p.name)}<small>Projected ${h(p.slot)}</small></span></div>`;
    const years=[...new Set(picks.map(p=>p.year))].sort((a,b)=>a-b);
    const runway=years.map(year=>`<section><h4>${year}</h4>${picks.filter(p=>p.year===year).sort((a,b)=>a.round-b.round)
      .map(p=>`<div><b>R${p.round}</b><span>${h(p.origin)}</span></div>`).join('')}</section>`).join('');
    return `<header class="sa-cover sa-swap-cover"><p>The Preseason Almanac · ${issue.season}</p>
      <h2>${h(star.name)} bought ${number(players.length)} starters and ${number(picks.length)} ${picks.length===1?'pick':'picks'}.</h2>
      <p class="sa-swap-deck">${h(new Date(deal.closed).toLocaleDateString('en-US',{month:'long',day:'numeric',timeZone:'UTC'}))} · The deal seen through the opening lineups.</p>
      <figure class="sa-field-swap"><figcaption>Who starts where</figcaption><div class="sa-halves">
      <section><h4>${h(buyer.name)}</h4>${playerMark(star)}</section><section><h4>${h(seller.name)}</h4>${players.map(playerMark).join('')}</section></div></figure>
      <figure class="sa-pick-runway"><figcaption>${h(seller.name)} also received these picks</figcaption><div>${runway}</div></figure>
      <p class="sa-opinion"><b>My opening-day call</b> I’d take the ${h(seller.name)} side. ${h(players.map(p=>p.name).join(' and '))} already have jobs, and the picks can wait. ${otherFlex?`${h(buyer.name)} has a case too: ${h(otherFlex.name)} already projects at FLEX. I’d pay for ${h(star.name)} if I trusted that depth to hold up.`:`I’d take ${h(star.name)} if I could cover the other starting jobs the package would fill.`}</p>
      <small>Lineups projected on ${h(issue.asOf)} · <a class="sa-cover-index" href="#sa-contents">Issue contents</a></small></header>`;
  }

  function tradeAfterlife(chapter,tape,issue,big,coverDeal){
    const starts=new Map(), clubs=new Map();
    for(const team of issue.teams){
      clubs.set(team.name,clubs.has(team.name)?null:team);
      for(const p of team.players)starts.set(p.name,starts.has(p.name)?null:{team,p});
    }
    const later=tape.filter(d=>d.closed>big.closed).sort((a,b)=>a.closed.localeCompare(b.closed));
    const exchanges=new Map();
    for(const party of big.parties)for(const asset of party.incoming){
      const dest=starts.get(asset);
      if(!dest||!clubs.get(party.name))continue;
      let holder=party.name,lastStamp='';
      const moves=[];
      for(const deal of later){
        const sold=deal.parties.filter(side=>side.outgoing.includes(asset));
        const bought=deal.parties.filter(side=>side.incoming.includes(asset));
        if(!sold.length&&!bought.length)continue;
        if(sold.length!==1||bought.length!==1||sold[0].name!==holder||!clubs.get(bought[0].name)||lastStamp===deal.closed){
          holder=null;break;
        }
        moves.push({deal,seller:sold[0]});
        holder=bought[0].name;lastStamp=deal.closed;
      }
      if(holder!==dest.team.name)continue;
      for(const move of moves){
        if(move.deal.id===coverDeal?.id)continue;
        const key=JSON.stringify([move.deal.id,move.seller.name]);
        if(!exchanges.has(key))exchanges.set(key,{...move,assets:[]});
        exchanges.get(key).assets.push(asset);
      }
    }
    const stories=[...exchanges.values()];
    if(!stories.length)return;
    const month=new Date(big.closed).toLocaleString('en-US',{month:'long',timeZone:'UTC'});
    function jobs(assets,owner){
      return assets.flatMap(asset=>{
        const start=starts.get(asset);
        return start?.team.name===owner?[`${asset} (${start.p.slot})`]:[];
      });
    }
    stories.sort((a,b)=>a.deal.closed.localeCompare(b.deal.closed));
    for(let i=0;i<Math.min(stories.length,6);i+=3){
      const body=stories.slice(i,i+3).map(({deal,seller,assets})=>{
        const boughtJobs=jobs(seller.incoming,seller.name);
        const picks=seller.incoming.filter(a=>/ · \d{4} Round \d+$/.test(a));
        const destinations=[...new Set(assets.map(a=>starts.get(a).team.name))];
        const finish=destinations.map(n=>n+' projected to start '+jobs(assets,n).join(' and ')).join('. ')+'.';
        const payoff=boughtJobs.length&&picks.length?
          `${seller.name} turned the package into ${boughtJobs.join(' and ')} in the projected lineup and ${picks.length===1?'a draft pick':picks.length+' draft picks'}. ${finish}`:
          `${finish} ${seller.name} took back ${receiptTerms(seller.incoming)}${seller.outgoing.length>assets.length?' and included another asset to get the deal done':''}.`;
        if(stories.length>1&&assets.length===1&&seller.incoming.length===1){
          return `<section class="sa-receipt sa-short-trade"><small>${h(deal.date)} · ${h(seller.name)}</small><h4>${h(assets[0])}</h4><p>${h(seller.name)} sent ${h(receiptTerms(seller.outgoing))} for <b>${h(receiptTerms(seller.incoming))}</b>. ${h(finish)}</p></section>`;
        }
        const columns=[['Sent',seller.outgoing],['Received',seller.incoming]].map(([label,terms])=>{
          const tiles=terms.map(term=>{
            const pick=term.match(/^(.+) · (\d{4}) Round (\d+)$/);
            const assignment=starts.get(term);
            if(pick)return `<li class="sa-receipt-pick"><b>R${h(pick[3])}</b><span>${h(pick[2])} pick<small>Originally ${h(pick[1])}</small></span></li>`;
            return `<li><b>${assignment?h(assignment.p.slot):'·'}</b><span>${h(term)}${assignment?`<small>Projected starter · ${h(assignment.team.name)}</small>`:''}</span></li>`;
          }).join('');
          return `<div><strong>${h(seller.name)} · ${label}</strong><ul>${tiles}</ul></div>`;
        }).join('');
        return `<section class="sa-receipt sa-featured-return"><small>${h(deal.date)} · ${h(seller.name)}’s return</small><h4>${h(assets.join(' and '))}</h4><p class="sa-payoff">${h(payoff)}</p>
          <div class="sa-receipt-cols">${columns}</div>
          </section>`;
      }).join('');
      chapter('The trade tape / After the blockbuster',i===0?`Where the ${month} haul went`:'What the next deal bought',
        `<p>${i===0?'Follow the picks as well as the players. Here’s what the sellers had to put in to get those returns.':'The smaller returns tell a different story. Follow the pick as well as the player.'}</p><div class="sa-tape-stories">${body}</div>`);
    }
  }
  function positionBoard(issue,pos,n){
    const scouts=issue.chapters?.scouts||[];
    const rows=[], unresolved=[];
    for(const team of issue.teams){
      const room=scouts.filter(p=>p.team===team.id&&p.pos===pos&&!['IR','TAXI'].includes(p.slot));
      if(room.length<n||room.some(p=>!Number.isFinite(p.points))){
        unresolved.push(team.name+' ('+(room.length<n?'too few active '+pos+'s':'incomplete forecast')+')');
        continue;
      }
      room.sort((a,b)=>b.points-a.points||a.id.localeCompare(b.id));
      rows.push({team,player:room[n-1]});
    }

    rows.sort((a,b)=>b.player.points-a.player.points||a.team.id.localeCompare(b.team.id));
    return {rows,unresolved};
  }
  function rosterStress(chapter,issue){
    const {scouts,format}=issue.chapters;
    if(!scouts?.length||!format?.slots)return;
    for(const [pos,n] of [['QB',format.slots.QB+1],['WR',format.slots.WR]]){
      if(!n||n<2||(pos==='QB'&&!format.slots.SUPERFLEX))continue;
      const {rows,unresolved}=positionBoard(issue,pos,n);
      if(rows.length<2)continue;
      const best=rows[0],last=rows.at(-1),max=Math.max(1,best.player.points);
      const title=pos==='QB'&&n===2?'The second quarterback tax.':pos==='QB'?`The QB${n} tax.`:`Who’s your WR${n}?`;
      const comparison=pos==='QB'?`${best.team.name} could get to quarterback No. ${n} and still write down ${best.player.name}. At the other end of the measured rooms, ${last.team.name} reaches ${last.player.name} at the same spot.`:
        `Take the first ${n-1} receivers off every team’s board. ${best.team.name} can still start ${best.player.name}. For ${last.team.name}, the same job falls to ${last.player.name}.`;
      const lines=rows.map(r=>`<li><div><b>${h(r.team.name)}</b><button data-sa-player="${h(r.player.id)}">${h(r.player.name)}</button></div><i><em style="width:${Math.max(0,r.player.points)/max*100}%"></em></i><strong>${num(r.player.points,1)}</strong></li>`).join('');
      chapter('Front office / Lineup stress',title,`<p>${h(comparison)}</p><figure class="sa-ladder"><figcaption>${pos}${n} on each active roster</figcaption><small>Full-season projected fantasy points · ranked within position</small><ol>${lines}</ol></figure><p class="sa-take"><b>The price of depth</b> ${num(best.player.points-last.player.points,1)} projected points separate those two players over the NFL season. That’s why the same ${pos==='QB'?'backup quarterback':'fourth receiver'} can draw very different bids.</p>${unresolved.length?`<small>Outside the ranking · ${h(unresolved.join(', '))}</small>`:''}`);
    }
  }

  function scoringRoom(chapter,issue){
    const rows=issue.chapters.scouts;
    if(!rows?.length)return;
    const known=rows.filter(p=>Number.isFinite(p.points)), missing=rows.filter(p=>!Number.isFinite(p.points));
    const backs=known.filter(p=>p.pos==='RB').sort((a,b)=>b.points-a.points||a.id.localeCompare(b.id));
    const startingGaps=missing.filter(p=>!['BENCH','IR','TAXI'].includes(p.slot));
    const coverage=missing.length?`<aside class="sa-file-angle"><b>The blind spot</b> ${known.length} of ${rows.length} rostered players have forecasts. ${startingGaps.length?`The saved starting lineups include ${h(startingGaps.map(p=>p.name).join(', '))} without a projection.`:'Every saved starter has a projection.'}</aside>`:'';
    if(backs.length>=2){
      const teams=new Map(issue.teams.map(t=>[t.id,t.name]));
      const top=backs[0], next=backs[1], topSix=backs.slice(0,6);
      const owners=[...new Set(topSix.map(p=>p.team))];
      chapter('Model room / Running backs','Somebody has to carry the ball.',
        `<p>${h(teams.get(top.team))} starts the year with ${h(top.name)} atop the measured RB board. The gap to ${h(next.name)} is ${num(top.points-next.points,1)} projected points. The first ${topSix.length} backs belong to ${owners.length} franchises.</p>`+
        featureChart({kind:'points',title:'The leading rostered backs',unit:'Opening full-season fantasy-point forecasts',rows:backs.slice(0,10).map(p=>({label:p.name,value:Number(p.points.toFixed(1))}))})+coverage);
    }

  }
  function leagueChapters(issue,field,coverDeal){
    const c=issue.chapters, teams=issue.teams, name=id=>teams.find(t=>t.id===id)?.name||id;
    const pages=[];
    function chapter(section,title,body){
      const dept=section.startsWith('Model room')?'Model room':section.includes('Draft capital')?'Capital':section.includes('offseason')||section.includes('blockbuster')?'Trade tape':
        section.includes('schedule')||section.includes('stretch')?'Schedule':section.includes('state of the league')||section.includes('projections')?'The field':'Scouting';
      const id='sa-chapter-'+(pages.length+1);
      pages.push({dept,title,id,section,html:sheet(section,`<article id="${id}" data-dept="${h(dept)}" class="sa-chapter sa-front"><h3>${h(title)}</h3>${body}</article><footer class="sa-desk-foot">${h(issue.season)} Preseason Almanac <b>${h(dept)} · ${pages.length+1}</b></footer>`)});
    }
    const paragraph=text=>`<p>${h(text)}</p>`;
    const sub=(title,text)=>`<h4>${h(title)}</h4>${paragraph(text)}`;
    const tape=issue.tradeTape||[], format=c.format;

    const leader=teams[0], tail=teams.at(-1);
    const line=format?.playoffs, inside=teams[line-1], outside=teams[line];
    if(tape.length){
      const activity=new Map();
      for(const r of tape)for(const p of r.parties)activity.set(p.name,(activity.get(p.name)||0)+1);
      const active=[...activity].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]));
      const months=new Map();
      for(const r of tape)months.set(r.date.slice(0,7),(months.get(r.date.slice(0,7))||0)+1);
      const busy=[...months].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]))[0];
      const monthName=m=>new Date(m+'-01T12:00:00Z').toLocaleString('en-US',{month:'short',timeZone:'UTC'});
      const ordered=[...months].sort((a,b)=>a[0].localeCompare(b[0]));
      const trend=new Map(ordered);
      const firstMonth=ordered[0][0], lastMonth=ordered.at(-1)[0];
      if(firstMonth.slice(0,4)===lastMonth.slice(0,4)){
        for(let m=Number(firstMonth.slice(5));m<=Number(lastMonth.slice(5));m++){
          const key=firstMonth.slice(0,5)+String(m).padStart(2,'0');
          if(!trend.has(key))trend.set(key,0);
        }
      }
      const bars=[...trend].sort(([a],[b])=>a.localeCompare(b)).map(([m,count])=>
        `<li><span>${h(monthName(m))}</span><i aria-hidden="true"><em style="width:${100*count/busy[1]}%"></em></i><b>${count}</b></li>`).join('');
      chapter('Trade tape / The offseason','An offseason with no chill.',
        paragraph(`If your phone rang this offseason, there was a fair chance it was ${active[0][0]}. They were on one side of ${active[0][1]} of the ${tape.length} completed trades in the opening archive.`)+
         `<figure class="sa-months"><figcaption>When the market woke up</figcaption><p>${h(monthName(busy[0]))} accounted for ${busy[1]} of the ${tape.length} completed trades.</p><ul>${bars}</ul><small>Completed trades in the opening archive, by month</small></figure>`+
        `<div class="sa-callers">${active.slice(0,4).map(([name,n])=>`<div><b>${n}</b><span>${h(name)}</span></div>`).join('')}</div><small>Completed trades involving each franchise</small>`);

      const big=[...tape].sort((a,b)=>b.parties.length-a.parties.length||b.parties.flatMap(p=>p.incoming).length-a.parties.flatMap(p=>p.incoming).length)[0];
      const firsts=big.parties.map(p=>[p.name,p.incoming.filter(a=>/Round 1$/.test(a)).length]).sort((a,b)=>b[1]-a[1]);
      const marketHeadline=big.parties.length>=4?`The ${new Date(big.closed).toLocaleString('en-US',{month:'long',timeZone:'UTC'})} earthquake.`:firsts[0][1]>1?`${firsts[0][1]} firsts changed one team’s calendar`:big.parties.length+' front offices, one deal';
      const keyDeals=[...new Map([big, ...[...months.keys()].sort().map(month=>{
        const batch=tape.filter(d=>d.date.startsWith(month));
        return batch.sort((a,b)=>b.parties.flatMap(p=>p.incoming).length-a.parties.flatMap(p=>p.incoming).length||a.closed.localeCompare(b.closed))[0];
      })].map(d=>[d.id,d])).values()].sort((a,b)=>a.closed.localeCompare(b.closed));
      chapter('The offseason / Trading tape',`${tape.length} receipts before kickoff.`,
        `<p>Start in ${h(monthName(ordered[0][0]))}. Follow the largest package by recorded pieces each active month, from the first deal-making rush to the final draft rights changing hands.</p><div class="sa-press-tape">${keyDeals.map(d=>{
          const party=[...d.parties].sort((a,b)=>b.incoming.length-a.incoming.length)[0];
          return `<section><time>${h(d.date.slice(5))}</time><div><h4>${h(party.name)}</h4><p><b>Received</b> ${h(receiptTerms(party.incoming))}</p><p><b>Sent</b> ${h(receiptTerms(party.outgoing))}</p></div></section>`;
        }).join('')}</div>`);
      const hands=big.parties.map(p=>{
        const team=teams.find(t=>t.name===p.name);
        const starters=(team?.players||[]).filter(player=>p.incoming.includes(player.name));
        return {name:p.name,starters,firsts:p.incoming.filter(a=>/ · \d{4} Round 1$/.test(a)).length};
      });
      const jobs=[...hands].sort((a,b)=>b.starters.length-a.starters.length)[0];
      const rights=[...hands].sort((a,b)=>b.firsts-a.firsts)[0];
      const verdict=jobs!==rights&&jobs.starters.length&&rights.firsts?
        `<p class="sa-file-angle"><b>My September verdict</b> For this season I’d take ${h(jobs.name)}’s return. ${h(new Intl.ListFormat('en-US').format(jobs.starters.map(p=>p.name)))} projected to start by September. ${h(rights.name)} bought time with ${rights.firsts} first-round ${rights.firsts===1?'pick':'picks'} in the deal. What those picks ultimately buy will decide the longer argument.</p>`:'';
      chapter('The trade tape / The blockbuster',marketHeadline,
        paragraph(`${big.date}. ${firsts[0][1]?firsts[0][0]+' came away with '+firsts[0][1]+' first-round picks. ':''}Look at the price in the outgoing column. Then turn the page to see which pieces moved again before kickoff.`)+
        `<div class="sa-trade-grid">${big.parties.map(p=>`<section><h4>${h(p.name)}</h4><p><b>Got</b> ${h(receiptTerms(p.incoming))}</p><p><b>Gave</b> ${h(receiptTerms(p.outgoing))}</p></section>`).join('')}</div>`+verdict);
      tradeAfterlife(chapter,tape,issue,big,coverDeal);
    }
    chapter('The field / The state of the league','How good are they, really?',
      paragraph(inside&&outside?`${inside.name} projects for ${num(inside.wins,1)} wins. ${outside.name} comes in at ${num(outside.wins,1)}. In a league with ${line} playoff places, those are two rather different Septembers separated by ${num(Math.abs(inside.wins-outside.wins),1)} projected wins.`:
        `${leader.name} opens on ${num(leader.wins,1)} projected wins and ${tail.name} on ${num(tail.wins,1)}.`)+field);
    rosterStress(chapter,issue);
    const games=format?.games||[], waves=Object.entries(c.byes);
    if(games.length||waves.length){
      const weeks=[...new Set(waves.flatMap(([,w])=>w))].sort((a,b)=>a-b);
      const heat=weeks.length?`<table class="sa-bye"><caption>Weeks with a projected empty starting spot</caption><thead><tr><th>Franchise</th>${weeks.map(w=>`<th>W${w}</th>`).join('')}</tr></thead><tbody>${waves.map(([tid,ww])=>`<tr><th>${h(name(tid))}</th>${weeks.map(w=>ww.includes(w)?'<td aria-label="Unfilled">●</td>':'<td>·</td>').join('')}</tr>`).join('')}</tbody></table>`:'';
      chapter('06 / The schedule','Circle these Sundays',heat+waves.map(([tid,ww])=>{
        const weeks=ww.map(w=>{const g=games.find(g=>g.week===w&&(g.left===tid||g.right===tid));return 'Week '+w+(g?' against '+name(g.left===tid?g.right:g.left):'');});
        return sub(name(tid),weeks.join(' · '));}).join('')+
        (waves.length?paragraph('These teams projected to leave a spot empty even after reshuffling for byes. A reserve who can cover one of those weeks has a job before the season starts.'):'')+
        (games.length?paragraph(`Matchups from the ${format.asOf} schedule. Week 1 opens with ${name(games[0].left)} against ${name(games[0].right)} in one of the scheduled games.`):''));
    }
    capitalPlot(chapter,issue);
    scoringRoom(chapter,issue);
    const qb=c.superflex.QB||0,total=Object.values(c.superflex).reduce((a,b)=>a+b,0);
    if(total){
      const exceptions=teams.flatMap(t=>t.players.filter(p=>p.slot==='SUPERFLEX').flatMap(p=>{
        const pos=issue.inventory?.teams.find(file=>file.id===t.id)?.players.find(r=>r.id===p.id)?.position;
        return pos&&pos!=='QB'?[`${t.name} projected to start ${p.name}, a ${pos}, there.`]:[];
      }));
      const jersey=Object.entries(c.superflex).map(([pos,n])=>Array.from({length:n},()=>`<i class="${pos==='QB'?'':'sa-alt'}">${h(pos)}</i>`).join('')).join('');
      chapter('04 / Inside the lineup','The second quarterback changes the market',
        paragraph(`${qb} of ${total} projected Superflex jobs went to quarterbacks. ${exceptions[0]||'An owner shopping for QB depth is bidding against franchises with a second starting job to fill.'}`)+
        `<figure class="sa-starters"><figcaption>Who gets the extra start?</figcaption><div>${jersey}</div><small>One square per projected Superflex start</small></figure>`+
        (format?.slots.WR?sub('The other squeeze',`Every owner needs ${format.slots.WR} receivers before filling FLEX. That accounts for ${format.slots.WR*teams.length} starting jobs. A fourth receiver on one roster can be a weekly starter on the next.`):'')+
        (format?`<p class="sa-rule-strip">${Object.entries(format.slots).map(([pos,n])=>`<span><b>${n}</b> ${h(pos)}</span>`).join('')}</p>`:''));
    }
    if(Object.keys(c.leaders).length){
      const pairs=Object.values(c.leaders).filter(pair=>pair.length===2).sort((a,b)=>(b[0].points-b[1].points)-(a[0].points-a[1].points));
      const top=pairs[0], close=pairs.at(-1);
      chapter('05 / Players to watch' ,'The names setting the pace',
        paragraph('Start with the two highest full-season projections among rostered players at each position. The gap within each pair tells you where the opening board had a clear favorite and where a Sunday could flip the order.')+
        (top?sub('The biggest gap',`${top[0].name} led ${top[1].name} by ${num(top[0].points-top[1].points,1)} projected points across the NFL season. That was the widest gap between the top two at any listed position.`):'')+
        (close&&close!==top?paragraph(`At the other extreme, just ${num(close[0].points-close[1].points,1)} separated ${close[0].name} and ${close[1].name}.`):'')+
        `<div class="sa-room">${Object.entries(c.leaders).sort().map(([pos,pair])=>`<section><h4>${h(pos)}</h4>${pair.map(p=>`<p><button class="sa-player-link" data-sa-player="${h(p.id)}">${h(p.name)}</button> <b>${num(p.points,1)}</b><br><small>${h(name(p.team))}</small></p>`).join('')}</section>`).join('')}</div>`);
    }
    const watch=[],seen=new Set();
    for(const player of c.auditions||[]){
      if(!seen.has(player.team)){watch.push(player);seen.add(player.team)}
      if(watch.length===4)break;
    }
    if(watch.length)chapter('05 / Players to watch','The bench has a different opinion',
      paragraph('These players were on the saved bench but made the projected lineup. That split gives their owners a specific Week 1 decision. Here are the highest full-season projections among those players, one per franchise.')+
      `<div class="sa-room">${watch.map(p=>`<section><h4>${h(name(p.team))}</h4><p><button class="sa-player-link" data-sa-player="${h(p.id)}">${h(p.name)}</button></p><b>Bench → ${h(p.slot)}</b><p>${num(p.points,1)} projected full-season points.</p></section>`).join('')}</div>`);
    lineupMarket(chapter,issue);
    productionAgeChapter(chapter,issue);
    if(games.length){
      const panel=new Map(teams.map(t=>[t.id,t]));
      const comparable=games.filter(g=>panel.has(g.left)&&panel.has(g.right)&&g.week<=3);
      const opening=teams.map(t=>{
        const opp=comparable.filter(g=>g.left===t.id||g.right===t.id).sort((a,b)=>a.week-b.week)
          .map(g=>panel.get(g.left===t.id?g.right:g.left));
        return {team:t,opp,mean:opp.length?opp.reduce((n,o)=>n+o.wins,0)/opp.length:0};
      });
      if(opening.every(t=>t.opp.length===3)){
        opening.sort((a,b)=>b.mean-a.mean);
        const tough=opening[0],easy=opening.at(-1);
        chapter('06 / Opening stretch','Three games can distort the standings',
          paragraph(`${tough.team.name} drew the toughest first three opponents by average preseason win projection. A slow start against ${tough.opp.map(o=>o.name).join(', ')} would be a poor reason on its own to sell a starter.`)+
          featureChart({kind:'points',title:'The first three opponents',unit:'Average projected regular-season wins of those opponents',rows:opening.map(r=>({label:r.team.name,value:Number(r.mean.toFixed(1))}))})+
          sub('Read the other end, too',`${easy.team.name} opens against ${easy.opp.map(o=>o.name).join(', ')}. If that brings a fast start, check the scoring before paying a contender’s price at the deadline.`));
      }
    }
    return pages;
  }
  function calendarBackPage(issue){
    const format=issue.chapters.format;
    if(!format?.games?.length)return '';
    const clubs=[...issue.teams].filter(t=>Number.isFinite(t.playoff)).sort((a,b)=>b.playoff-a.playoff);
    if(clubs.length!==issue.teams.length||format.playoffs<1||format.playoffs>=clubs.length)return '';
    const games=format.games.filter(g=>g.week>=1&&g.week<=format.weeks);
    const meeting=(left,right)=>games.find(g=>(g.left===left.id&&g.right===right.id)||(g.left===right.id&&g.right===left.id));
    const stories=[];
    const [favorite,challenger]=clubs;
    const top=meeting(favorite,challenger);
    const firstFlex=favorite.players.find(p=>p.slot==='FLEX'), secondFlex=challenger.players.find(p=>p.slot==='FLEX');
    if(top)stories.push({week:top.week,title:`${favorite.name} vs. ${challenger.name}`,
      text:`The top two teams on the opening playoff board get the same measuring stick in Week ${top.week}. ${firstFlex&&secondFlex?`Put ${firstFlex.name} beside ${secondFlex.name}. Those are the opening FLEX choices I’d revisit when the lineups lock.`:'Keep the opening projections handy when they meet.'}`});
    const inside=clubs[format.playoffs-1],outside=clubs[format.playoffs],bubble=meeting(inside,outside);
    if(bubble&&(!top||bubble!==top))stories.push({week:bubble.week,title:`${inside.name} vs. ${outside.name}`,
      text:`One projected just inside the ${format.playoffs}-team field, the other just outside. Their opening playoff chances were ${pct(inside.playoff)} and ${pct(outside.playoff)}. An owner considering a rental can put an actual opponent and a date on the purchase.`});
    const warnings=issue.chapters.byes;
    const exposed=games.find(g=>!([top,bubble].includes(g))&&(warnings[g.left]?.includes(g.week)||warnings[g.right]?.includes(g.week)));
    if(exposed){
      const id=warnings[exposed.left]?.includes(exposed.week)?exposed.left:exposed.right;
      const owner=clubs.find(t=>t.id===id), opponent=clubs.find(t=>t.id===(exposed.left===id?exposed.right:exposed.left));
      if(owner&&opponent)stories.push({week:exposed.week,title:`${owner.name} vs. ${opponent.name}`,
        text:`${owner.name} projects to leave a starting job empty after accounting for byes. Here’s the date to judge a depth pickup by. Can that player actually fill the vacancy when ${opponent.name} comes up?`});
    }
    if(!stories.length)return '';
    stories.sort((a,b)=>a.week-b.week);
    return sheet('The back page / Dates for the group chat',`<article class="sa-chapter sa-calendar"><h3>Put it on the calendar.</h3><p>Come back to these games when an owner says the roster is fine as it is.</p>${stories.map(s=>`<section><small>Week ${s.week}</small><h4>${h(s.title)}</h4><p>${h(s.text)}</p></section>`).join('')}</article>`);
  }
  function reviewMagazine(issue) {
    const e=issue.editorial, teams=issue.teams, weeks=issue.weeks;
    const press=e.version==='magazine-v5', current=press||e.version==='magazine-v4', styled=current||e.version==='magazine-v3';
    const colors=['#8bbf9d','#dcab70','#a0bfdc','#ce8e79','#b0b582','#c5a4cb','#75a0a4','#dbb6a5','#a7c593','#c4b18a','#a8a3ce','#aec6cf'];
    const esc=h, signed=x=>x<0?'−'+num(Math.abs(x),2):'+'+num(x,2);
    const cases=m=>{
      const tone=m.kind==='question'?'question':m.kind==='near_miss'?'miss':
        ['fade','cost'].includes(m.kind)?'cost':['trade','waiver','free_agent'].includes(m.kind)?'gain':'plain';
      const deal=m.impact && [m.received,m.sent].some(items=>items?.length);
      const packageRows=deal?'<dl class="yr-package">'+[['Received',m.received],['Sent',m.sent]]
        .filter(([,items])=>items?.length).map(([side,items])=>`<div><dt>${side}</dt><dd>${items.map(esc).join(' · ')}</dd></div>`).join('')+'</dl>':'';
      return `<section class="yr-case yr-tone-${tone}${press&&m.week&&m.label?.startsWith('Week ')?' yr-timeline-case':''}"><small>${esc(m.label||'')}</small><h4>${esc(m.title)}</h4>${packageRows}<p>${esc(deal?m.impact:m.body)}</p></section>`;
    };
    const page=(section,kind,html)=>`<section class="sa-sheet yr-section yr-${kind}${styled?' yr-editorial':''}" data-yr-section="${kind}"${current?' data-yr-current="true"':''}${press?' data-yr-press="true"':''}><p class="yr-kicker">${esc(section)}</p>${html}</section>`;
    const totals=Array(teams.length).fill(0);
    const timeline=Array.from({length:weeks},(_,i)=>teams.map((t,j)=>{
      totals[j]+=Number(t.weekly[i]);return [j,totals[j]];
    }).sort((a,b)=>b[1]-a[1]||a[0]-b[0]).map(([j])=>j));
    const aliases=[], seen=new Set();
    for(const t of teams){
      const words=(t.name.toUpperCase().match(/[A-Z0-9]+/g)||[]).filter(Boolean);
      if(words[0]==='THE' && words.length>1) words.shift();
      if(words.at(-1)==='X' && words.length>1) words.pop();
      const stem=(words.length>1?words.map(w=>w[0]).join('').slice(0,4):words[0]?.slice(0,4))||'TM';
      let label=stem, suffix=2;
      while(seen.has(label)) {const extra=String(suffix++);label=stem.slice(0,4-extra.length)+extra;}
      aliases.push(label);seen.add(label);
    }
    const track=current?Math.max(76,12*(teams.length-1)):76;
    const rankY=(position)=>10+track*position/Math.max(1,teams.length-1);
    const plotEnd=current?405:433;
    const series=teams.map((_,j)=>`<polyline fill="none" stroke="${colors[j%colors.length]}" stroke-width="2" points="${timeline.map((a,i)=>`${23+(plotEnd-23)*i/Math.max(1,weeks-1)},${rankY(a.indexOf(j))}`).join(' ')}"></polyline>`).join('');
    const rightLabels=current?timeline.at(-1).map((j,i)=>{
      const color=colors[j%colors.length], y=rankY(i);
      return `<line x1="${plotEnd}" x2="413" y1="${y}" y2="${y}" stroke="${color}"></line><text class="yr-series-name" x="418" y="${y+3.8}" style="fill:${color}"><title>${esc(teams[j].name)}</title>${esc(aliases[j])}</text>`;
    }).join(''):'';
    const index=teams.map((t,i)=>`<a href="#sa-yr-team-${i}"${press?` data-yr-franchise="${i}"`:''}><b>${current?`<em class="yr-alias">${esc(aliases[i])}</em> `:''}${esc(t.name)}</b><span>${esc(t.record)} · ${num(t.points,2)} pts</span></a>`);
    const nightly=(t,p)=>{
      const low=Math.min(0,...t.weekly,...e.median), high=Math.max(1,...teams.flatMap(u=>u.weekly)), y=v=>(current?96:106)-(current?74:84)*(v-low)/(high-low);
      const step=398/weeks;
      const grid=[0,1,2,3].map(i=>{const value=low+(high-low)*i/3;return `<line x1="30" x2="435" y1="${y(value)}" y2="${y(value)}" stroke="#d2dbd2"></line><text x="23" y="${y(value)+3}" text-anchor="end">${Math.round(value)}</text>`;}).join('');
      const bars=t.weekly.map((v,k)=>`<rect x="${31+k*step}" y="${Math.min(y(0),y(v))}" width="${Math.max(2,step-5)}" height="${Math.abs(y(v)-y(0))}" fill="${k+1===(p.definingGame.week>weeks?t.best.week:p.definingGame.week)?'#a96a34':'#477b66'}"><title>Week ${k+1}: ${num(v,2)} points</title></rect><text x="${31+k*step+(step-5)/2}" y="${current?113:124}" text-anchor="middle">${k+1}</text>`).join('');
      const median=e.median.map((v,k)=>`${31+k*step+(step-5)/2},${y(v)}`).join(' ');
      return `<figure class="yr-trend"><figcaption>Weekly scoring <span>Gold: ${p.definingGame.week>weeks?'team high':'featured week'} · Red: league median</span></figcaption><svg viewBox="0 0 440 ${current?120:132}" role="img" aria-label="Weekly scoring chart with league median" xmlns="http://www.w3.org/2000/svg"><line x1="20" x2="430" y1="${y(0)}" y2="${y(0)}" stroke="#8b9e93"></line>${grid}${bars}<polyline fill="none" stroke="#923b27" stroke-width="2" points="${median}"></polyline></svg><details class="yr-score-details"><summary>Weekly point totals</summary><ol>${t.weekly.map((v,k)=>`<li>W${k+1} · ${num(v,2)}</li>`).join('')}</ol></details></figure>`;
    };
    const spotlight=press&&e.spotlight?.length?`<aside class="yr-spotlight" aria-label="Season at a glance">${e.spotlight.map(s=>`<div><small>${esc(s.label)}</small><b>${esc(s.value)}</b><span>${esc(s.team)}</span><i>${esc(s.detail)}</i></div>`).join('')}</aside>`:'';
    const masthead=press?`<div class="yr-cover-brand">YEAR <i>IN</i> REVIEW <span>THE ${esc(issue.season)} SEASON</span></div>`:'';
    const cover=page(`${issue.season} / Year in Review`,'mast',`${masthead}<h2>${esc(e.cover.title)}</h2><p class="yr-deck">${esc(e.cover.body)}</p>
      <figure class="yr-race"><figcaption>The scoring race <span>Cumulative points rank</span></figcaption><svg viewBox="0 0 456 ${track+21}" role="img" aria-label="Changes in scoring rank across the regular season" xmlns="http://www.w3.org/2000/svg"><text x="0" y="13">1</text><text x="0" y="${rankY(teams.length-1)+3}">${teams.length}</text>${series}${rightLabels}</svg><p><span>Week 1</span><span>Week ${weeks}</span></p></figure>${press?'<p class="yr-contents-label">FRANCHISE FILES</p>':''}<nav class="yr-index" aria-label="Open a franchise file">${index.join('')}</nav>`);
    const maxGap=Math.max(1,...teams.map(t=>Math.abs(t.wins+.5*t.ties-t.allPlay)));
    const gapCell=(gap)=>`<span class="${gap<0?'yr-negative':gap>0?'yr-positive':'yr-even'}" role="cell">${gap===0?'0.00':signed(gap)}${press?`<i class="yr-gap-track" aria-hidden="true"><u style="width:${Math.abs(gap)/maxGap*48}%;${gap<0?'right':'left'}:50%"></u></i>`:''}</span>`;
    const board=page('League scoreboard','board',`<h3>Same scores. Different records.</h3>${spotlight}<div class="yr-tally" role="table" aria-label="Actual and schedule-neutral results"><div class="yr-standing" role="row"><b role="columnheader">Team</b><b role="columnheader">Points</b><b role="columnheader">W–L</b><b role="columnheader">Neutral</b><b role="columnheader">Gap</b></div>${teams.map((t,i)=>{const gap=Math.round((t.wins+.5*t.ties-t.allPlay)*100)/100;return `<div class="yr-standing" role="row"><span role="cell"><a href="#sa-yr-team-${i}">${esc(t.name)}</a></span><span role="cell">${num(t.points,2)}</span><span role="cell">${esc(t.record)}</span><span role="cell">${num(t.allPlay,2)}</span>${gapCell(gap)}</div>`;}).join('')}</div><p class="yr-method">Neutral wins are the weekly share of all opponents beaten, with ties counting half. Gap is actual wins with half credit for ties, minus neutral wins.</p>`);
    const story=page('Around the league','stories',`<h3>${esc(e.feature.title)}</h3><p>${esc(e.feature.body)}</p>
      ${e.moments.map(m=>cases({...m,label:'Week '+m.week})).join('')}
      ${issue.final?cases({label:'The result book',kind:'final',title:issue.final.winner+' won the title',body:`The final was ${num(issue.final.points,2)} to ${num(issue.final.against,2)} against ${issue.final.loser}.`}):''}`);
    const profiles=teams.map((t,i)=>{
      const p=e.profiles[t.id];
      const metrics=`<div class="yr-metrics"><div><small>Record</small><b>${esc(t.record)}</b></div><div><small>Points</small><b>${num(t.points,2)}</b></div><div><small>Neutral wins</small><b>${num(t.allPlay,2)}</b></div></div>`;
      const question=cases({label:'The offseason question',kind:'question',title:p.question,body:p.questionWhy||''});
      const halves=p.halfSplits? `<aside class="yr-halves"><div><small>FIRST HALF · PTS/G</small><b>${num(p.halfSplits[0],2)}</b></div><div><small>SECOND HALF · PTS/G</small><b>${num(p.halfSplits[1],2)}</b></div><div><small>CHANGE</small><b>${signed(p.halfSplits[1]-p.halfSplits[0])}</b></div></aside>`:'';
      const hardware=p.awards?.length?`<section class="yr-hardware"><h4>Season hardware</h4><dl>${p.awards.map(a=>`<div class="yr-award yr-award-${esc(a.kind)}"><dt>${esc(a.label)}</dt><dd><b>${esc(a.player)}</b><span>${esc(a.detail)}</span></dd></div>`).join('')}</dl></section>`:'';
      const season=page('Franchise file / The season','team',`<div id="sa-yr-team-${i}" class="yr-teamhead"${press?` data-yr-team-page="${i}"`:''}><p class="yr-team-name">${esc(t.name)}${press?`<span>${esc(aliases[i])} / SCORING NO. ${i+1}</span>`:''}</p><h3>${esc(p.headline)}</h3><p class="yr-standfirst">${esc(p.standfirst)}</p></div>${metrics}${nightly(t,p)}${halves}${hardware}${cases({...p.definingGame,label:press?(p.definingGame.playoff?'The playoff turn':'The game to remember'):'The game that explained it'})}`);
      const mvp=p.mvp?`<div class="yr-mvp"><div><small>Team MVP · actual starts</small><b>${esc(p.mvp.name)}</b></div><div><b>${num(p.mvp.points,2)} pts</b><small>${p.mvp.starts} starts</small></div></div>`:'';
      const desk=page('Franchise file / The Decision Desk','desk',`<div class="yr-deskhead"><p class="yr-desk-name">${esc(t.name)}${press?`<span>${esc(aliases[i])} / MOVES & MVP</span>`:''}</p><h3>The Decision Desk</h3>${mvp}</div>${p.desk.map(cases).join('')}${question}`);
      return season+desk;
    }).join('');
    const ledger=press&&e.ledger?.length?`<section class="yr-ledger"><p class="yr-ledger-kicker">THE LAST WORD</p><h4>From the season ledger</h4>${e.ledger.map(m=>`<div><small>${esc(m.label)}</small><b>${esc(m.title)}</b><p>${esc(m.detail)}</p></div>`).join('')}</section>`:'';
    return cover+board+story+profiles+page('Back page / The league','index',`<h3>Find your franchise</h3><nav class="yr-index">${index.join('')}</nav>${ledger}`);
  }
  function edition(issue){
    if(issue.kind === 'review' && ['magazine-v1','magazine-v2','magazine-v3','magazine-v4','magazine-v5'].includes(issue.editorial?.version)) return reviewMagazine(issue);
    const pre=issue.kind==='preseason', history=issue.kind==='preseason-history', teams=issue.teams;
    const first=teams[0], tied=teams.filter(t=>pre?t.wins===first.wins:t.points===first.points);
    const headline=tied.length>1?(pre?'A tie atop the win projections':'A tie for the scoring crown'):
      pre?`${first.name} set the pace`:`${first.name} led the league in scoring`;
    const intro=pre?`The highest preseason win projection was ${num(first.wins,1)}. These expectations were recorded on ${issue.asOf}.`:
      `${num(first.points,2)} points across ${issue.weeks} regular-season games.`;
    const peak=Math.max(...teams.map(t=>pre?t.wins:t.points),1);
    const race=pre&&issue.chapters&&teams.some(t=>Number.isFinite(t.playoff));
    const board=teams.map((t,i)=>`<a class="sa-row${pre&&issue.chapters?.format?.playoffs===i?' sa-cutline':''}" href="#sa-team-${i}"><span>${h(t.name)}${pre&&issue.chapters&&t.competitiveState?`<small class="sa-race-state">${h(t.competitiveState)}</small>`:''}</span>${race?`<b>${num(t.wins,1)}</b><div class="sa-odds-cell">${Number.isFinite(t.playoff)?`<i><em style="width:${t.playoff*100}%"></em></i><b>${t.playoff>0&&t.playoff<.001?'&lt;0.1%':pct(t.playoff)}</b>`:'<small>Unavailable</small>'}</div>`:`<i><em style="width:${Math.max(0,(pre?t.wins:t.points)/peak*100)}%"></em></i><b>${num(pre?t.wins:t.points,pre?1:2)}</b>`}</a>`).join('');
    let cover=`<header class="sa-cover"><p>${issue.season} · League annual</p><h2>${pre||history?'The Preseason Almanac':'The Season in Review'}</h2><h3>${history?`The field after ${issue.previousSeason}`:h(headline)}</h3><p>${history?`${h(first.name)} ${tied.length>1?'shared the scoring lead':'led the league'} with ${num(first.points,2)} points last season.`:h(intro)}</p></header>`;
    if(!pre && issue.final)cover+=`<p class="sa-final"><strong>${h(issue.final.winner)} took the title.</strong> Week ${issue.final.week} finished ${num(issue.final.points,2)}–${num(issue.final.against,2)} against ${h(issue.final.loser)}.</p>`;
    if(!pre && !issue.final)cover+='<p>The championship result is unverified.</p>';
    if(issue.archivedOpening)cover+='<p>Win projections and playoff chances come from the original preseason simulation. That edition did not verify championship odds.</p>';
    if(history)cover+='<p>This edition opens with last season’s results. Team win and title projections are unavailable in this edition.</p>';
    if(pre && teams.some(t=>t.picks===null))cover+='<p>The archived outlook has team projections. Player and pick details appear only for matching preseason rosters.</p>';
    const boardTitle=pre?'Projected regular-season wins':history?`${issue.previousSeason} regular-season points`:'Regular-season points';
    const field=`<h4>${boardTitle}</h4>${pre&&issue.chapters?.format?.playoffs?`<small>Dashed line · ${issue.chapters.format.playoffs} playoff places</small>`:''}${race?'<div class="sa-race-labels"><span>Franchise</span><span>Wins</span><span>Playoff chance</span></div>':''}<div class="sa-board ${race?'sa-race-board':''}">${board}</div>`;
    const cap=pre&&issue.chapters&&capitalComparison(issue);
    const fullStory=cap&&cap.rows.length===teams.length&&cap.leads.length===3&&cap.lean.firsts===1&&cap.lean.odds>0.5&&cap.richest.odds<cap.lean.odds;
    const lead=pre&&issue.chapters&&coverExchange(issue);
    const magazine=issue.chapters?.scouts?.length&&pre;
    const fileAngles=new Map();
    if(magazine){
      const wr=issue.chapters.format?.slots?.WR;
      const board=wr>=2?positionBoard(issue,'WR',wr).rows:[];
      let claim='',deck='';
      if(board.length>=2){
        const best=board[0],last=board.at(-1);
        const gap=best.player.points-last.player.points;
        if(gap>=1){
          claim=`The ${Math.round(gap)}-point gap hiding at WR${wr}.`;
          deck=`${best.player.name} fills the WR${wr} spot for ${best.team.name}. ${last.team.name} turns to ${last.player.name}. The full-season projections put them at opposite ends of the measured field.`;
          fileAngles.set(best.team.id,`${best.player.name} gives you the highest-scoring projected WR${wr} among the measured rooms. Before you trade away that depth, price the player who would take his place.`);
          fileAngles.set(last.team.id,`${last.player.name} is your projected WR${wr}. An upgrade there has a starting job waiting, even if your other receivers stay healthy.`);
        }
      }
      if(teams.every(t=>Number.isFinite(t.wins))){
        const race=capitalComparison(issue,true);
        if(race?.lean){
          const {top,lean}=race;
          for(const [team,note] of [[top,`You hold ${top.firsts} firsts. Even after spending one on a starter, you would have ${top.firsts-1} left to work with.`],[lean,`Your ${num(lean.odds,1)} projected wins put you in the conversation. ${lean.firsts===1?'If help costs your last first, make sure it fixes a starting spot.':lean.firsts===0?'To offer a first for help, you would have to acquire one first.':`An upgrade priced at a first would leave you with ${lean.firsts-1}.`}`]]){
            if(!fileAngles.has(team.id))fileAngles.set(team.id,note);
          }
        }
      }
      const selected=issue.openingStories?.[0];
      if(selected){
        claim=selected.headline;
        deck=selected.body;
      }
      const inventory=issue.inventory?.teams||[];
      const picks=inventory.length===teams.length&&inventory.every(t=>t.picksKnown)?inventory.reduce((n,t)=>n+t.picks.length,0):null;
      cover=`<header class="sa-cover sa-mast"><p>League annual · Opening edition</p><div class="sa-cover-year">${h(issue.season)}</div><h2>Preseason <em>Almanac</em></h2>
       <p class="sa-mast-deck">${claim?`<strong>${h(claim)}</strong> ${h(deck)}`:lead?`Inside the ${h(lead.star.name)} trade. Who filled the jobs, who kept the picks, and who can afford to do it again?`:'The trades, the depth charts and the race for the playoffs.'}</p>
       <div class="sa-mast-facts"><span><b>${teams.length}</b>franchises</span><span><b>${issue.chapters.scouts.length}</b>rostered players</span>${picks!==null?`<span><b>${picks}</b>draft rights</span>`:''}</div>
       <small>Opening snapshot · ${h(issue.asOf)} · <a href="#sa-contents">Inside the issue</a></small></header>`;
    }else if(lead)cover=tradeCover(issue,lead);
    else if(fullStory){
      const {lean,top,richest,metric,rate}=cap;
      const clubs=[lean,top,richest].map(r=>`<li><span>${h(r.name)}</span><b>${r.firsts} ${r.firsts===1?'first':'firsts'}</b><small>${h(rate(r))} ${metric} chance</small></li>`).join('');
      cover=`<header class="sa-cover sa-cover-story"><p>The Preseason Almanac · ${h(issue.season)}</p><h2>The price of one first</h2><p>Offer ${h(lean.name)} and ${h(top.name)} the same starter for a first. Both have a reason to buy. For ${h(lean.name)}, that empties the cupboard. ${h(top.name)} would still own ${top.firsts-1} firsts.</p><ul>${clubs}</ul><p>${h(richest.name)} can afford the deal. With ${h(rate(richest))} ${metric} odds, what would buying one more starter actually accomplish?</p><small>Opening outlook · ${h(issue.asOf)}</small></header>`;
    }
    const pages=[sheet(pre||history?'Preseason edition':'Season book',cover+(issue.chapters?'':field))];
    if(issue.chapters){
      const chapters=leagueChapters(issue,field,lead?.deal);
      const contents=['Trade tape','The field','Scouting','Schedule','Capital','Model room'].map(dept=>{
        const articles=chapters.filter(c=>c.dept===dept);
        if(!articles.length)return '';
        return `<section><h4>${h(dept)}</h4>${articles.map(c=>`<a href="#${c.id}">${h(c.title)}</a>`).join('')}</section>`;
      }).join('');
      const mostActive=new Map();
      for(const deal of issue.tradeTape||[])for(const party of deal.parties)mostActive.set(party.name,(mostActive.get(party.name)||0)+1);
      const caller=[...mostActive].sort((a,b)=>b[1]-a[1])[0];
      const opener=caller?`${caller[0]} had a hand in ${caller[1]} of the league’s ${issue.tradeTape.length} preseason trades. The best way to read this season is to follow what changed hands, then see who projected to start.`:'The opening lineup tells you what a team can do on Sunday. Its bench and draft picks tell you what the owner can do about it.';
      const index=sheet('Inside the issue',`<article id="sa-contents" class="sa-chapter sa-contents"><h3>Before the first Sunday</h3>
        <p>From the offseason trade floor to the last job on each roster.</p>
        <nav>${contents}<section><h4>GM files</h4><a href="#sa-team-0">Open the franchise scouting reports</a></section></nav></article>`);
      const stories=chapters.map(c=>c.html);
      if(magazine){
        const letter=sheet('From the editor',`<article class="sa-chapter sa-letter"><h3>Count the jobs.</h3>
          <p>${h(opener)}</p>
          ${lead?`<blockquote>${h(lead.seller.name)} could put ${h(lead.players.map(p=>p.name).join(' and '))} straight into the lineup. ${h(lead.buyer.name)} wanted the single spot occupied by ${h(lead.star.name)}. That disagreement is the season in miniature.</blockquote>`:''}
${issue.openingStories?.length>1?issue.openingStories.slice(1).map(story=>`<h4>${h(story.headline)}</h4><p>${h(story.body)}</p>`).join(''):`<h4>Who can stand to lose a starter?</h4><p>Read down the quarterback and receiver rooms. The owner with the strongest first name on the board can still have the hardest time filling the last job on Sunday.</p>
          <h4>What’s worth saving for next year?</h4><p>Put the pick ledger beside the projected standings. Spending a first looks different when it is your last one, especially with another owner holding several ways back into the draft.</p>`}</article>`);
        if(lead){
          const offset=chapters.findIndex(c=>c.section==='The trade tape / After the blockbuster');
          stories.splice(offset>=0?offset:0,0,sheet('Inside the trade',tradeCover(issue,lead)));
        }
        stories.unshift(letter,index);
      }else stories.splice(lead?5:0,0,index);
      pages.push(...stories);
    }
    if(issue.inventory){
      const dated=issue.inventory, files=dated.teams;
      const ranked=files.map((t,i)=>({t,i,firsts:t.picks.filter(p=>p.round===1).length})).sort((a,b)=>b.firsts-a.firsts);
      const lead=ranked[0];
      const angles=[];
      if(lead && files.every(t=>t.picksKnown) && lead.firsts>0 && lead.firsts>ranked[1]?.firsts){
        const starter=lead.t.players.find(p=>p.slot==='QB');
        const flex=lead.t.players.find(p=>p.slot==='SUPERFLEX' && p.position!=='QB');
        angles.push(`<h3>Who controls the next draft?</h3><p>${h(lead.t.name)} held more firsts than anyone else in the league: ${lead.firsts}. ${starter&&flex?`${h(starter.name)} filled the quarterback spot and ${h(flex.name)} lined up at Superflex. Check the projected Superflex starter in the GM file before spending a first on that spot.`:'Any owner looking to buy a first had a reason to call them.'}</p>`);
      }
      pages.push(sheet('Inside the front offices',angles.join('')+`<h3>Open a franchise file</h3><p>Rosters and pick ownership as of ${h(dated.asOf)}.</p><nav class="sa-index">${files.map((t,i)=>{
        const scout=teams.findIndex(row=>row.id===t.id&&row.feature);
        return `<div><a href="#${scout>=0?'sa-team-'+scout:'sa-inventory-'+i}">${h(t.name)}</a>${scout>=0?`<a class="sa-index-roster" aria-label="Roster and picks for ${h(t.name)}" href="#sa-inventory-${i}">Roster &amp; picks →</a>`:''}</div>`;
      }).join('')}</nav>`));
    }
    if(issue.deals?.length&&!issue.tradeTape?.length){
      pages.push(sheet('The offseason',`<h3>What the offseason cost</h3>${issue.deals.map(d=>`<article class="sa-dossier"><small>${h(d.date)}</small><h4>${h(d.left)} and ${h(d.right)}</h4>${story(d.story)}<div class="sa-exchange">${[[d.left,d.incoming],[d.right,d.outgoing]].map(([name,assets])=>`<div><b>${h(name)} received</b><ul>${assets.map(asset=>`<li>${h(asset)}</li>`).join('')}</ul></div>`).join('')}</div></article>`).join('')}`));
    }
    if(!pre && !history){
      const peak=teams.reduce((a,b)=>a.best.points>=b.best.points?a:b);
      const close=issue.closest;
      pages.push(sheet('Sundays worth remembering',`<h3>League high</h3><p>${h(peak.name)} put up ${num(peak.best.points,2)} against ${h(peak.best.opponent)} in Week ${peak.best.week}.</p>
        ${story(issue.hardLuck)}${close?`<h3>Down to ${num(close.margin,2)} points</h3><p>${h(close.team)} edged ${h(close.opponent)} ${num(close.points,2)}–${num(close.opposingPoints,2)} in Week ${close.week}. That was the smallest winning margin of the regular season.</p>`:''}`));

    }
    const scale=Math.max(0,...teams.flatMap(t=>t.weekly||[]));
    if(issue.chapters&&issue.inventory){
      const files=issue.inventory.teams;
      const indexes=new Map(files.map((file,index)=>[file.id,index]));
      teams.forEach((team,index)=>{
        pages.push(sheet('Preseason scouting · '+issue.asOf,team.feature?scoutingPage(team,index,files[indexes.get(team.id)],indexes.get(team.id),fileAngles.get(team.id),issue.franchiseIdentities?.[team.id]):dossier(team,index,true,false,0)));
        const fileIndex=indexes.get(team.id);
        pages.push(gmFile(files[fileIndex],issue.inventory.asOf,fileIndex,Boolean(team.feature),openingReceipt(team,issue),issue.chapters.scouts,index,team.players));
      });
      pages.push(calendarBackPage(issue));
      return pages.join('');
    }
    const size=pre&&teams.some(t=>t.players.length)?1:2;
    for(let i=0;i<teams.length;i+=size)pages.push(sheet(pre?'Franchise files':history?`${issue.previousSeason} franchise files`:'Season files',teams.slice(i,i+size).map((t,j)=>dossier(t,i+j,pre,history,scale)).join('')));
    if(issue.inventory)issue.inventory.teams.forEach((t,i)=>pages.push(gmFile(t,issue.inventory.asOf,i)));
    return pages.join('');
  }
  let css, reviewScript;
  function bindReview(out, issue, active, style) {
    const button = out.querySelector('[data-sa-pdf]');
    const article = out.querySelector('.sa-edition');
    const season = issue.season;
    const current = () => active() && article.isConnected && out.contains(article) &&
      issue.kind === 'review' && issue.season === season && reportPanel() === out.closest('.panel') &&
      (!state.route || state.route === 'reports');
    button.onclick = async () => {
      if (button.disabled || !current()) return;
      button.disabled = true;
      button.textContent = 'Preparing PDF…';
      try {
        await Promise.all([
          lazyProductScript('fsfflSaveReviewPdf', '/static/weekly_pdf.js', 'Unable to load PDF tools',
            () => weeklyPdfScriptPromise, value => weeklyPdfScriptPromise = value, reportPdfAssetRevision)
            .catch(error => { weeklyPdfScriptPromise = null; throw error; }),
          lazyProductScript('fsfflReviewLayout', '/static/review_pdf.js', 'Unable to load review layout',
            () => reviewScript, value => reviewScript = value, reportPdfAssetRevision)
            .catch(error => { reviewScript = null; throw error; })
        ]);
        button.disabled = false;
        button.textContent = 'Save PDF';
        if (!current()) return;
        await window.fsfflSaveReviewPdf(button, current, window.fsfflReviewLayout(article, issue, style));
      } catch {
        button.disabled = false;
        button.textContent = 'Retry PDF';
      }
    };
  }
  function home(kind){
    const panel=reportPanel(),league=state.context?.league_id,season=Number(state.context?.season);
    const active=()=>panel.isConnected&&fsfflReportState.kind===kind&&state.context?.league_id===league&&panel.contains(form);
    panel.innerHTML=reportSwitcher()+`<h2>${titles[kind]}</h2><form class="sa-controls"><label>Season <input type="number" required min="${season-11}" max="${season}" value="${kind==='review'?season-1:season}"></label> ${kind==='review'?'<label>Edition <select data-yr-edition><option value="magazine">Magazine</option><option value="archive">Original</option></select></label>':''} <button class="primary-button">Open edition</button></form><div class="sa-output" aria-live="polite"></div>`;
    wireReportSwitcher();
    const form=panel.querySelector('form'),out=panel.querySelector('.sa-output');
    form.onsubmit=async event=>{
      event.preventDefault();
      if(form.querySelector('button').disabled)return;
      const year=Number(form.querySelector('input').value), submit=form.querySelector('button');
      submit.disabled=true;out.textContent='Opening the edition…';
      const selected=form.querySelector('[data-yr-edition]')?.value;
      try{
        css??=fetch('/static/season_annual.css',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error('Unable to load the annual layout.');return r.text()}).catch(e=>{css=null;throw e});
        const [issue,style]=await Promise.all([api(`/api/reports/annual/${kind==='review'?'review':'preseason'}/${year}${selected==='magazine'?'?edition=magazine':''}`,{method:'POST'}),css]);
        if(!active())return;
        const controls = kind === 'review'
          ? '<button class="secondary-button" data-sa-print>Print</button> <button class="secondary-button" data-sa-pdf>Save PDF</button>'
          : '<button class="secondary-button" data-sa-print>Print / Save PDF</button>';
        const editionNote=selected==='magazine' && !issue.editorial
          ? '<p>The magazine needs a verified, completed season. Showing the original review.</p>' : '';
        out.innerHTML=controls+editionNote+'<div class="sa-edition">'+edition(issue)+'</div>';
        if(kind === 'review') bindReview(out, issue, active, style);
        const node=document.createElement('style');node.textContent=style;out.prepend(node);
        out.querySelector('[data-sa-print]').onclick=()=>{
          const tab=window.open('','_blank');if(!tab)return;
          tab.opener=null;tab.document.title=titles[kind]+' '+year;
          tab.document.head.append(node.cloneNode(true));tab.document.body.append(out.querySelector('.sa-edition').cloneNode(true));tab.print();
        };
        out.onchange=e=>{
          if(!e.target.matches('.sa-plot-select select'))return;
          const chart=e.target.closest('.sa-capital');
          chart.querySelectorAll('.sa-dot').forEach(dot=>dot.classList.toggle('sa-selected',dot.dataset.plotIndex===e.target.value));
        };
        out.onclick=e=>{
          const point=e.target.closest('.sa-dot,[data-label-index]');
          if(point){
            const select=point.closest('.sa-capital').querySelector('select');
            select.value=point.dataset.plotIndex??point.dataset.labelIndex;
            select.dispatchEvent(new Event('change',{bubbles:true}));
            return;
          }
          const player=e.target.closest('[data-sa-player]');if(player)window.fsfflPlayerIntelligence?.open(player.dataset.saPlayer)};
      }catch(e){if(active())out.textContent=e.message}finally{submit.disabled=false}
    };
  }
  window.fsfflSeasonAnnual={home,edition};
})();
