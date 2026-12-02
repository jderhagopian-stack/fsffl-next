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
    const peak=Math.max(1,...chart.rows.map(r=>r.value));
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
    return `<figure class="sa-evidence"><figcaption>${h(chart.title)}</figcaption><small>${h(chart.unit)}</small><ul>${rows}</ul>${chart.kind==='rank'?`<div class="sa-axis">1st <span>Last</span></div>`:chart.kind==='picks'?'<small class="sa-key"><b>■</b> Own first <b>▧</b> Acquired first</small>':''}</figure>`;
  }
  function folio(name,page){
    return `<footer class="sa-folio"><span>${h(name)}</span><b>Franchise file · ${page} / 2</b></footer>`;
  }
  function scoutingPage(t,index){
    const f=t.feature;
    return `<article id="sa-team-${index}" class="sa-feature"><header><p class="sa-kicker">${h(t.name)} <span>${h(t.competitiveState)}</span></p><h3>${h(f.headline)}</h3><p class="sa-deck">${h(f.lead)}</p></header>
      <div class="sa-tale"><span><b>${num(t.wins,1)}</b> projected wins</span><span><b>${t.playoff>0 && t.playoff<0.001?'&lt;0.1%':pct(t.playoff)}</b> playoff chance</span></div>
      ${featureChart(f.chart)}<aside class="sa-call"><h4>The GM call</h4><p>${h(f.call)}</p></aside><h4>What would change my mind</h4><p>${h(f.turn)}</p></article>${folio(t.name,1)}`;
  }
  function gmFile(team,date,index,paired=false){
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
    const roster=[...groups].sort(([a],[b])=>a.localeCompare(b)).map(([pos,players])=>
      `<section><h4>${h(pos)} · ${players.length}</h4><ul>${players.map(p=>`<li><button data-sa-player="${h(p.id)}">${h(p.name)}</button><small>${h(label(p))}</small></li>`).join('')}</ul></section>`).join('');
    const years=[...new Set(team.picks.map(p=>p.year))];
    const draft=years.map(y=>`<section><h4>${y}</h4><ul>${team.picks.filter(p=>p.year===y).map(p=>`<li>Round ${p.round} · ${p.origin===team.name?'own pick':'via '+h(p.origin)}</li>`).join('')}</ul></section>`).join('');
    return sheet('Front office file · '+date,`<article class="sa-file" id="sa-inventory-${index}"><h3>${h(team.name)}</h3><p>${team.players.length} players · ${team.picksKnown?`${team.picks.length} draft picks · ${firsts.length} first-rounders`:"Draft holdings unverified"}</p>${!paired&&team.decision?story(team.decision):''}${!paired&&take&&!(superflex&&team.decision)?`<blockquote>${h(take)}</blockquote>`:''}<h4>The roster</h4><div class="sa-depth">${roster}</div><h4>The draft hand</h4><div class="sa-picks">${team.picksKnown?(draft||'No picks held.'):'The saved roster does not establish the complete draft hand.'}</div></article>${paired?folio(team.name,2):''}`);
  }
  function edition(issue){
    const pre=issue.kind==='preseason', history=issue.kind==='preseason-history', teams=issue.teams;
    const first=teams[0], tied=teams.filter(t=>pre?t.wins===first.wins:t.points===first.points);
    const headline=tied.length>1?(pre?'A tie atop the win projections':'A tie for the scoring crown'):
      pre?`${first.name} set the pace`:`${first.name} led the league in scoring`;
    const intro=pre?`The highest preseason win projection was ${num(first.wins,1)}. These expectations were recorded on ${issue.asOf}.`:
      `${num(first.points,2)} points across ${issue.weeks} regular-season games.`;
    const peak=Math.max(...teams.map(t=>pre?t.wins:t.points),1);
    const board=teams.map((t,i)=>`<a class="sa-row" href="#sa-team-${i}"><span>${h(t.name)}</span><i><em style="width:${Math.max(0,(pre?t.wins:t.points)/peak*100)}%"></em></i><b>${num(pre?t.wins:t.points,pre?1:2)}</b></a>`).join('');
    let cover=`<header class="sa-cover"><p>${issue.season} · League annual</p><h2>${pre||history?'The Preseason Almanac':'The Season in Review'}</h2><h3>${history?`The field after ${issue.previousSeason}`:h(headline)}</h3><p>${history?`${h(first.name)} ${tied.length>1?'shared the scoring lead':'led the league'} with ${num(first.points,2)} points last season.`:h(intro)}</p></header>`;
    if(!pre && issue.final)cover+=`<p class="sa-final"><strong>${h(issue.final.winner)} took the title.</strong> Week ${issue.final.week} finished ${num(issue.final.points,2)}–${num(issue.final.against,2)} against ${h(issue.final.loser)}.</p>`;
    if(!pre && !issue.final)cover+='<p>The championship result is unverified.</p>';
    if(issue.archivedOpening)cover+='<p>Win projections and playoff chances come from the original preseason simulation. That edition did not verify championship odds.</p>';
    if(history)cover+='<p>This edition opens with last season’s results. Team win and title projections are unavailable in this edition.</p>';
    if(pre && teams.some(t=>t.picks===null))cover+='<p>The archived outlook has team projections. Player and pick details appear only for matching preseason rosters.</p>';
    const boardTitle=pre?'Projected regular-season wins':history?`${issue.previousSeason} regular-season points`:'Regular-season points';
    const pages=[sheet(pre||history?'GM files':'Season book',cover+`<h3>${boardTitle}</h3><div class="sa-board">${board}</div>`)];
    if(issue.inventory){
      const dated=issue.inventory, files=dated.teams;
      const ranked=files.map((t,i)=>({t,i,firsts:t.picks.filter(p=>p.round===1).length})).sort((a,b)=>b.firsts-a.firsts);
      const lead=ranked[0];
      const angles=[];
      if(lead && files.every(t=>t.picksKnown) && lead.firsts>0 && lead.firsts>ranked[1]?.firsts){
        const starter=lead.t.players.find(p=>p.slot==='QB');
        const flex=lead.t.players.find(p=>p.slot==='SUPERFLEX' && p.position!=='QB');
        angles.push(`<h3>Who controls the next draft?</h3><p>${h(lead.t.name)} held more firsts than anyone else in the league: ${lead.firsts}. ${starter&&flex?`${h(starter.name)} filled the quarterback spot and ${h(flex.name)} lined up at Superflex. The decision was how much of that draft hand to spend on a second quarterback.`:'Any owner looking to buy a first had a reason to call them.'}</p>`);
      }
      pages.push(sheet('Inside the front offices',angles.join('')+`<h3>Open a franchise file</h3><p>Rosters and pick ownership as of ${h(dated.asOf)}.</p><nav class="sa-index">${files.map((t,i)=>`<a href="#sa-inventory-${i}">${h(t.name)}</a>`).join('')}</nav>`));
    }
    if(issue.deals?.length){
      pages.push(sheet('The offseason',`<h3>What the offseason cost</h3>${issue.deals.map(d=>`<article class="sa-dossier"><small>${h(d.date)}</small><h4>${h(d.left)} and ${h(d.right)}</h4>${story(d.story)}<div class="sa-exchange">${[[d.left,d.incoming],[d.right,d.outgoing]].map(([name,assets])=>`<div><b>${h(name)} received</b><ul>${assets.map(asset=>`<li>${h(asset)}</li>`).join('')}</ul></div>`).join('')}</div></article>`).join('')}`));
    }
    if(!pre && !history){
      const peak=teams.reduce((a,b)=>a.best.points>=b.best.points?a:b);
      const close=issue.closest;
      pages.push(sheet('Sundays worth remembering',`<h3>League high</h3><p>${h(peak.name)} put up ${num(peak.best.points,2)} against ${h(peak.best.opponent)} in Week ${peak.best.week}.</p>
        ${story(issue.hardLuck)}${close?`<h3>Down to ${num(close.margin,2)} points</h3><p>${h(close.team)} edged ${h(close.opponent)} ${num(close.points,2)}–${num(close.opposingPoints,2)} in Week ${close.week}. That was the smallest winning margin of the regular season.</p>`:''}`));

    }
    const scale=Math.max(0,...teams.flatMap(t=>t.weekly||[]));
    if(issue.archivedOpening){
      const files=issue.inventory.teams;
      const indexes=new Map(files.map((file,index)=>[file.id,index]));
      teams.forEach((team,index)=>{
        pages.push(sheet('Preseason scouting · '+issue.asOf,team.feature?scoutingPage(team,index):dossier(team,index,true,false,0)));
        const fileIndex=indexes.get(team.id);
        pages.push(gmFile(files[fileIndex],issue.inventory.asOf,fileIndex,Boolean(team.feature)));
      });
      return pages.join('');
    }
    const size=pre&&teams.some(t=>t.players.length)?1:2;
    for(let i=0;i<teams.length;i+=size)pages.push(sheet(pre?'Franchise files':history?`${issue.previousSeason} franchise files`:'Season files',teams.slice(i,i+size).map((t,j)=>dossier(t,i+j,pre,history,scale)).join('')));
    if(issue.inventory)issue.inventory.teams.forEach((t,i)=>pages.push(gmFile(t,issue.inventory.asOf,i)));
    return pages.join('');
  }
  let css;
  function home(kind){
    const panel=reportPanel(),league=state.context?.league_id,season=Number(state.context?.season);
    const active=()=>panel.isConnected&&fsfflReportState.kind===kind&&state.context?.league_id===league&&panel.contains(form);
    panel.innerHTML=reportSwitcher()+`<h2>${titles[kind]}</h2><form class="sa-controls"><label>Season <input type="number" required min="${season-11}" max="${season}" value="${kind==='review'?season-1:season}"></label> <button class="primary-button">Open edition</button></form><div class="sa-output" aria-live="polite"></div>`;
    wireReportSwitcher();
    const form=panel.querySelector('form'),out=panel.querySelector('.sa-output');
    form.onsubmit=async event=>{
      event.preventDefault();
      const year=Number(form.querySelector('input').value), submit=form.querySelector('button');
      submit.disabled=true;out.textContent='Opening the edition…';
      try{
        css??=fetch('/static/season_annual.css').then(r=>{if(!r.ok)throw Error('Unable to load the annual layout.');return r.text()}).catch(e=>{css=null;throw e});
        const [issue,style]=await Promise.all([api(`/api/reports/annual/${kind==='review'?'review':'preseason'}/${year}`,{method:'POST'}),css]);
        if(!active())return;
        out.innerHTML='<button class="secondary-button" data-sa-print>Print / Save PDF</button><div class="sa-edition">'+edition(issue)+'</div>';
        const node=document.createElement('style');node.textContent=style;out.prepend(node);
        out.querySelector('[data-sa-print]').onclick=()=>{
          const tab=window.open('','_blank');if(!tab)return;
          tab.opener=null;tab.document.title=titles[kind]+' '+year;
          tab.document.head.append(node.cloneNode(true));tab.document.body.append(out.querySelector('.sa-edition').cloneNode(true));tab.print();
        };
        out.onclick=e=>{const player=e.target.closest('[data-sa-player]');if(player)window.fsfflPlayerIntelligence?.open(player.dataset.saPlayer)};
      }catch(e){if(active())out.textContent=e.message}finally{submit.disabled=false}
    };
  }
  window.fsfflSeasonAnnual={home,edition};
})();
