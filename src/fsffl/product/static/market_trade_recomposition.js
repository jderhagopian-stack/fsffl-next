/* North Star Market + Trade Center recomposition.
 * Presentation/workflow only. Existing Search, Decision, Value, Simulation and
 * Behavioral outputs remain authoritative. No browser-side analytical truth is created.
 */
(function(){
  let queued=false,tradeInstalled=false,tradeAnalysis=null,tradeSimulation=null,tradeFrontier=null,marketEvalOriginal=null,fullTradeRunning=false,counterRunning=false;
  const esc=value=>String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#039;');
  const words=value=>String(value||'').replaceAll('_',' ');
  const finite=value=>typeof value==='number'&&Number.isFinite(value);
  const signed=(value,digits=1,suffix='')=>finite(value)?`${value>0?'+':''}${value.toFixed(digits)}${suffix}`:'—';
  const pp=value=>window.fsfflMobile?.formatProbabilityDelta?.(value)??(finite(value)?signed(value*100,1,' pp'):'—');

  function marketState(){try{return typeof fsfflOpportunityState!=='undefined'?fsfflOpportunityState:null}catch(_){return null}}
  function marketRows(){try{return typeof oppTradeRows==='function'?oppTradeRows():marketState()?.payload?.trade_discovery?.candidates||[]}catch(_){return[]}}
  function marketKey(row){try{return typeof oppTradeKey==='function'?oppTradeKey(row):''}catch(_){return''}}
  function selectedMarketRow(){const s=marketState(),key=s?.nsSelectedTradeKey;if(!key)return null;return marketRows().find(row=>marketKey(row)===key)||null}

  function simplifyMarketModes(){
    const s=marketState(),nav=document.querySelector('.ns-market-mode-nav');if(!s||!nav)return;
    nav.querySelector('[data-ns-mode="players"]')?.remove();
    const waiver=nav.querySelector('[data-ns-mode="waivers"]');if(waiver){waiver.querySelector('strong').textContent='Waiver / Add-Drop';const small=waiver.querySelector('small');if(small)small.textContent='Find an add and evaluate the roster move'}
    if(s.nsMode==='players'){s.nsMode='waivers';s.tab='free_agents';setTimeout(()=>{if(typeof renderOpportunityWorkspace==='function')renderOpportunityWorkspace()},0)}
  }

  function upgradeMarketFocus(){
    const control=document.querySelector('#opp-posture-control'),select=control?.querySelector('#opp-posture-select');if(!control||!select)return;
    const signature=[...select.options].map(option=>`${option.value}:${option.textContent}`).join('|');if(control.dataset.touchSignature===signature&&control.querySelector('.ns-focus-choice-grid'))return;
    control.dataset.touchSignature=signature;control.querySelector('.ns-focus-choice-grid')?.remove();
    const grid=document.createElement('div');grid.className='ns-focus-choice-grid';
    let group='';[...select.children].forEach(node=>{if(node.tagName==='OPTGROUP'){group=node.label;const heading=document.createElement('p');heading.className='ns-focus-group-label';heading.textContent=group;grid.appendChild(heading);[...node.children].forEach(option=>grid.appendChild(focusButton(option,select)))}else if(node.tagName==='OPTION')grid.appendChild(focusButton(node,select))});
    select.closest('label')?.classList.add('ns-focus-native-hidden');control.querySelector('label')?.insertAdjacentElement('afterend',grid);
  }
  function focusButton(option,select){const button=document.createElement('button');button.type='button';button.className='ns-focus-choice';button.dataset.focusValue=option.value;button.textContent=option.textContent;button.classList.toggle('active',option.selected);button.addEventListener('click',()=>{select.value=option.value;select.dispatchEvent(new Event('change',{bubbles:true}));setTimeout(schedule,0)});return button}

  function installMarketEvaluationBoundary(){
    if(marketEvalOriginal)return;
    const original=typeof window.runTradeEvaluation==='function'?window.runTradeEvaluation:(typeof runTradeEvaluation==='function'?runTradeEvaluation:null);if(!original)return;
    marketEvalOriginal=original;
    const suppressed=function(){return Promise.resolve(null)};
    window.runTradeEvaluation=suppressed;try{runTradeEvaluation=suppressed}catch(_){ }
  }

  function marketKnownImpact(){
    const host=document.querySelector('.ns-market-opportunity-detail.nsod'),row=selectedMarketRow();if(!host||!row)return;
    const impact=host.querySelector('.nsod-impact');if(!impact)return;
    const s=marketState(),result=s?.tradeEvaluationKey===marketKey(row)?s.tradeEvaluation:null;if(result)return;
    const position=row.target_position||'roster need',rank=row.focal_position_strength_rank,gap=finite(row.market_gap_ratio)?`${(row.market_gap_ratio*100).toFixed(1)}%`:'—',shape=words(row.package_shape||((row.send||[]).length>1?'consolidation':'trade'));
    const body=impact.querySelector('.nsod-unavailable');if(body)body.innerHTML=`<strong>What Search already knows</strong><div class="ns-market-known-grid"><span><small>Need addressed</small><b>${esc(position)}${rank?` · #${rank}`:''}</b></span><span><small>Current value gap</small><b>${esc(gap)}</b></span><span><small>Package shape</small><b>${esc(shape)}</b></span></div><p>Season wins and playoff impact belong in Trade Center, where the exact changed roster is evaluated once.</p>`;
    const next=host.querySelector('[data-nsod-next]');if(next){next.dataset.kind='trade-center';next.textContent='Evaluate in Trade Center';const section=next.closest('.nsod-next');section?.querySelector('h4')&&(section.querySelector('h4').textContent='Evaluate in Trade Center');section?.querySelector('p')&&(section.querySelector('p').textContent='Market is for discovery. Trade Center runs the full roster, lineup and season-impact evaluation for this exact package.')}
  }

  function focalAdjusted(result){const id=result?.focal_team_id;return[result?.roster_adjusted_market_net?.side_a,result?.roster_adjusted_market_net?.side_b].find(side=>side?.team_id===id)||null}
  function focalDelta(result){return(result?.team_deltas||[]).find(row=>row.team_id===result?.focal_team_id)||null}
  function disposition(result){return result?.disposition?.action||result?.disposition?.disposition||result?.disposition?.shape||''}
  function actionTitle(action,result){const recommendation=window.fsfflTradeEvidenceStatus?.(result)?.recommendation;if(recommendation)return recommendation;const labels={accept:'Pursue this trade',support:'Pursue this trade',reject:'Pass on this trade',decline:'Pass on this trade',counter:'Build a counter',counter_or_review:'Build a counter',hold:'Hold',review:'Review before acting',no_clear_advantage:'No clear edge',insufficient_evidence:'Decision incomplete'};return labels[action]||words(action)||'Trade evaluation'}
  function selectedLabels(side){try{const team=side==='focal'?tradeUiState.browser?.focal_team:(tradeUiState.browser?.counterparties||[]).find(item=>item.team_id===tradeUiState.counterpartyTeamId),refs=side==='focal'?tradeUiState.focalSelected:tradeUiState.counterpartySelected;return[...(refs||[])].map(ref=>(team?.assets||[]).find(item=>item.asset_ref===ref)?.label||ref).filter(Boolean)}catch(_){return[]}}
  function tradePackage(){return `<div class="ns2-trade-package"><div><small>You give</small><strong>${esc(selectedLabels('focal').join(' + ')||'—')}</strong></div><i>⇄</i><div><small>You get</small><strong>${esc(selectedLabels('counterparty').join(' + ')||'—')}</strong></div></div>`}
  function positionRows(result){const rows=result?.position_strength?.positions||[];return rows.filter(row=>finite(row.expected_points_delta)).sort((a,b)=>Math.abs(b.expected_points_delta)-Math.abs(a.expected_points_delta))}
  function positionMarkup(result){const rows=positionRows(result);if(!rows.length)return'<p class="ns2-muted">Projected starter changes by position are unavailable for this package.</p>';return `<div class="ns2-position-list">${rows.map(row=>`<div><b>${esc(row.position)}</b><span>${finite(row.before_expected_points)?row.before_expected_points.toFixed(1):'—'}</span><i>→</i><span>${finite(row.after_expected_points)?row.after_expected_points.toFixed(1):'—'}</span><strong data-tone="${row.expected_points_delta>0?'good':row.expected_points_delta<0?'risk':'neutral'}">${signed(row.expected_points_delta,1)}</strong></div>`).join('')}</div>`}
  function seasonMarkup(result){const delta=focalDelta(result)?.competitive||{};return `<div class="ns2-season-grid"><div><small>Expected wins</small><strong data-tone="${delta.expected_wins>0?'good':delta.expected_wins<0?'risk':'neutral'}">${signed(delta.expected_wins,2)}</strong></div><div><small>Playoff odds</small><strong data-tone="${delta.playoff_probability>0?'good':delta.playoff_probability<0?'risk':'neutral'}">${pp(delta.playoff_probability)}</strong></div><div><small>First-place odds</small><strong data-tone="${delta.first_place_probability>0?'good':delta.first_place_probability<0?'risk':'neutral'}">${pp(delta.first_place_probability)}</strong></div></div>`}
  function drivers(result){const evidence=result?.disposition?.evidence||{};return{gain:(evidence.material_gains||[])[0],loss:(evidence.material_losses||[])[0]}}
  function counterPoints(){const rank={improves_terms:0,alternative:1,tradeoff:2};return(tradeFrontier?.points||[]).filter(point=>!point.is_seed&&Object.hasOwn(rank,point.counter_review?.status)).sort((a,b)=>rank[a.counter_review.status]-rank[b.counter_review.status]).slice(0,3)}
  function counterMarkup(){const points=counterPoints();if(!tradeFrontier)return'';if(!points.length){const missing=(tradeFrontier.points||[]).some(p=>p.counter_review?.status==='incomplete');return `<div class="ns2-counter-result"><strong>${missing?'Counteroffer comparison needs current and long-term evidence.':'No clearer counteroffer found in this search.'}</strong><p>${missing?'The available results have not established a clearer counteroffer.':'Try changing a player or pick, or search more packages.'}</p></div>`;}const names={current:(tradeFrontier.points||[]).find(p=>p.is_seed)?.counter_review?.effects?.basis==='remaining_regular_season_weekly_mean'?'weekly lineup (pts/week)':'lineup (total pts)',three_year:'3-Year value',career:'Career value'};return `<div class="ns2-counter-result"><small>Counteroffers to consider · Preliminary</small>${points.map((point,index)=>{const review=point.counter_review,benefits=(review.improved||[]).map(r=>`${r.team_id===tradeFrontier.focal_team_id?'Your':'Their'} ${names[r.metric]} cost ${r.resolved?'is removed':'is reduced'} (${signed(r.before)} → ${signed(r.after)})`);return `<article><strong>${esc(review.status==='improves_terms'?'Better terms for the original sticking point':review.status==='tradeoff'?'A different tradeoff':'Another option')}</strong><span>You give <b>${esc((point.focal_assets||[]).map(x=>x.label).join(' + ')||'—')}</b></span><span>You get <b>${esc((point.counterparty_assets||[]).map(x=>x.label).join(' + ')||'—')}</b></span>${benefits.length?`<p>${benefits.map(esc).join('. ')}.</p>`:''}${review.status==='tradeoff'?`<p>${[...(review.worsened||[]),...(review.new_losses||[])].map(r=>`${r.team_id===tradeFrontier.focal_team_id?'Your':'Their'} ${names[r.metric]} falls (${signed(r.before)} → ${signed(r.after)})`).map(esc).join('. ')}.</p>`:''}<button type="button" class="secondary-button" data-ns2-load-counter="${index}">Review this counter</button></article>`}).join('')}</div>`}

  function ensureTradeRoot(){const panel=document.querySelector('#trade-analysis-empty');if(!panel)return null;let root=panel.querySelector(':scope > div');if(!root){root=document.createElement('div');root.style.width='100%';panel.innerHTML='';panel.appendChild(root)}return root}
  function renderTradeLoading(title,copy){const root=ensureTradeRoot();if(!root)return;root.querySelector('#ns2-trade-room')?.remove();const section=document.createElement('section');section.id='ns2-trade-room';section.className='ns2-trade-room loading';section.innerHTML=`${tradePackage()}<div class="ns2-loading"><i></i><div><strong>${esc(title)}</strong><span>${esc(copy)}</span></div></div>`;root.prepend(section)}
  function teamLabel(result,id){try{return id===result.focal_team_id?'You':(tradeUiState.browser?.counterparties||[]).find(t=>t.team_id===id)?.display_name||'Other team'}catch(_){return 'Other team'}}
  function nativeDelta(result,horizon,id){const h=result?.horizon_asset_economics, row=h?.[horizon],side=[row?.roster_adjusted?.side_a,row?.roster_adjusted?.side_b].find(s=>s?.team_id===id);return side?.status==='complete'&&finite(side.roster_adjusted_intrinsic_delta)?side.roster_adjusted_intrinsic_delta:null}
  function comparisonMarkup(result){const ids=[result.focal_team_id,result.counterparty_team_id];const metrics=[['Expected wins',id=>(result.team_deltas||[]).find(r=>r.team_id===id)?.competitive?.expected_wins,v=>signed(v,2)],['Playoff chances',id=>(result.team_deltas||[]).find(r=>r.team_id===id)?.competitive?.playoff_probability,pp],['3-Year value',id=>nativeDelta(result,'three_year',id),v=>signed(v,1)],['Career value',id=>nativeDelta(result,'career',id),v=>signed(v,1)]];const chart=window.fsfflStudioEnabled?window.fsfflVisuals.bilateral('Who gains from the deal?',metrics.map(([label,read,format])=>({label,values:ids.map(read),format})),ids.map(id=>teamLabel(result,id))):'';return `<section class="tc-comparison">${chart||'<h3>What changes for each team</h3>'}${chart?'<details><summary>Compare all four measures</summary>':''}<table><thead><tr><th scope="col">After the trade</th>${ids.map(id=>`<th scope="col">${esc(teamLabel(result,id))}</th>`).join('')}</tr></thead><tbody>${metrics.map(([label,read,format])=>`<tr><th scope="row">${label}</th>${ids.map(id=>{const value=read(id);return `<td data-tone="${finite(value)&&value>0?'good':finite(value)&&value<0?'risk':'neutral'}">${esc(format(value))}</td>`}).join('')}</tr>`).join('')}</tbody></table>${chart?'</details>':''}<p>3-Year and Career show player and pick contribution after cuts. These periods overlap; don’t add them together. Playoff changes are percentage points.</p></section>`}
  function storyPlayerName(id){try{for(const team of [tradeUiState.browser?.focal_team,...(tradeUiState.browser?.counterparties||[])]){const a=(team?.assets||[]).find(a=>(a.player_id||a.pick_id)===id||a.asset_ref==='player:'+id||a.asset_ref==='pick:'+id);if(a)return a.label}}catch(_){}return null}
  function resultCopy(result){const status=window.fsfflTradeEvidenceStatus?.(result);if(status?.incomplete)return status.detail;return window.fsfflTradeFootballStory?.(result,result.focal_team_id,storyPlayerName)?.summary||'Open the roster and season details to see what changes for each team.'}

  function editionNegotiation(section,result){
    const host=section.querySelector('[data-ed-deal-terms]');
    if(!host)return;
    const scope=tradeScopeKey();
    const panel=host.querySelector('[data-ed-offers]');
    const buttons=[...host.querySelectorAll('[data-ed-price-side]')];
    const current=()=>host.isConnected&&scope===tradeScopeKey();
    const offerRows=new Map();
    function show(data){
      offerRows.clear();
      const plan=data.negotiating_terms||{};
      const choices=[['opening',plan.conditional_opening?'Conditional opener':'Opening offer'],['fallback','Fallback offer']];
      const cards=choices.flatMap(([key,title])=>{
        const point=(data.points||[]).find(p=>p.point_id===plan[key]);
        if(!point)return [];
        offerRows.set(key,point);
        const terms=side=>(point[side]||[]).map(t=>t.label).filter(Boolean).join(' + ');
        const effects=point.counter_review?.effects;
        const comparison=[['current','Weekly points'],['three_year','3-Year'],['career','Career']].map(([key,name])=>{
          if(key==='current'&&effects?.basis!=='remaining_regular_season_weekly_mean')return '';
          const a=effects?.teams?.[result.focal_team_id]?.[key],b=effects?.teams?.[result.counterparty_team_id]?.[key];
          if(!finite(a)||!finite(b))return '';
          return '<tr><th>'+name+'</th><td>'+signed(a,2)+'</td><td>'+signed(b,2)+'</td></tr>';
        }).join('');
        const chart=comparison?'<table class="ed-terms-comparison"><caption>Screened change by franchise</caption><thead><tr><th>Measure</th><th>Managed</th><th>Partner</th></tr></thead><tbody>'+comparison+'</tbody></table>':'';
        return ['<article><small>'+title+'</small><h4>'+esc(terms('counterparty_assets'))+'</h4><p>Send '+esc(terms('focal_assets'))+
          '</p>'+chart+'<button type="button" class="secondary-button" data-ed-load-offer="'+key+'">Load '+title.toLowerCase()+'</button></article>'];
      });
      panel.innerHTML=cards.length?'<p>'+Number(plan.eligible_count)+' eligible terms in this search.</p><div class="ed-offer-grid">'+cards.join('')+'</div>':
        '<p>No supported opening offer emerged from these evaluated terms. Adjust the package to explore another exchange.</p>';
      panel.querySelectorAll('[data-ed-load-offer]').forEach(button=>button.onclick=()=>{
        if(!current())return;
        window.fsfflLoadCounterPackage?.(offerRows.get(button.dataset.edLoadOffer),data);
      });
    }
    buttons.forEach(button=>button.onclick=async()=>{
      if(!current()||buttons.some(b=>b.disabled))return;
      const side=button.dataset.edPriceSide;
      buttons.forEach(b=>{b.disabled=true;b.setAttribute('aria-pressed',String(b===button))});
      panel.textContent='Comparing terms for the selected assets…';
      try{
        const data=await readTradeFrontier(side);
        if(!current())return;
        if(data.focal_team_id!==result.focal_team_id||data.counterparty_team_id!==result.counterparty_team_id)
          throw new Error('The selected franchises changed.');
        show(data);
      }catch(error){if(current())panel.textContent='Terms unavailable. '+error.message}
      finally{if(current())buttons.forEach(b=>{b.disabled=false})}
    });
  }

  const footballName=(result,id)=>result.trade_cut_names?.[id]||storyPlayerName(id);
  const odds=value=>window.fsfflMobile?.formatOdds?.(value)??'—';
  const valueText=value=>finite(value)?value.toLocaleString(undefined,{maximumFractionDigits:1}):'—';
  const pointDelta=(value,digits=1)=>finite(value)?`${value>0?'+':''}${Number(value.toFixed(digits)).toLocaleString()}`:'—';
  const changeTone=value=>finite(value)&&value!==0?(value>0?'good':'risk'):'neutral';
  const displayTeam=(result,id)=> (id===result.focal_team_id?tradeUiState.browser?.focal_team?.display_name:null)||teamLabel(result,id);
  function evaluatePackage(){
    const leg=(label,side)=>`<div><small>${label}</small><ul>${(selectedLabels(side).length?selectedLabels(side):['No assets selected']).map(name=>`<li>${esc(name)}</li>`).join('')}</ul></div>`;
    return `<section class="nt-eval-package"><header><h3>Active package</h3><button type="button" data-ns2-adjust class="text-button">Edit package</button></header><div class="nt-package-terms">${leg('You send','focal')}${leg('You receive','counterparty')}</div></section>`;
  }
  function seasonMovement(result,id,key){
    const pair=result?.competitive_snapshots_by_team?.[id],a=pair?.baseline?.[key],b=pair?.scenario?.[key];
    const reason=key==='expected_wins'?'expected_wins_unavailability_reason':key.replace('_probability','_unavailability_reason');
    const get=(v,row)=>finite(v)&&!row?.[reason]&&(key==='expected_wins'||v>=0&&v<=1)?v:null;
    const before=get(a,pair?.baseline),after=get(b,pair?.scenario);
    return {before,after,delta:before===null||after===null?null:after-before};
  }
  function horizonMovement(result,id,key){
    const horizon=result.horizon_asset_economics?.[key];
    const row=[horizon?.roster_adjusted?.side_a,horizon?.roster_adjusted?.side_b].find(side=>side?.team_id===id);
    const legality=(result.roster_legality||[]).find(r=>r.team_id===id);
    const expected=(legality?.cuts||[]).map(c=>c.player_id).sort();
    const applied=[...(row?.cut_player_ids||[])].sort();
    if(!legality||!['resolved','not_required'].includes(legality.status)||!Array.isArray(legality.cuts)||
        legality.required_cut_count!==expected.length||JSON.stringify(expected)!==JSON.stringify(applied))return null;
    return nativeDelta(result,key,id);
  }
  function tradeRead(result,{final,ready,status}){
    let title=final?'Trade evaluation':'Checking both rosters';
    if(ready){
      const id=result.focal_team_id;
      const now=seasonMovement(result,id,'championship_probability').delta;
      const career=horizonMovement(result,id,'career'),three=horizonMovement(result,id,'three_year');
      // These cutoffs control headline wording only, not evaluation or the charts.
      const minTitleChange=.005,minSeasonPoints=5,minIntrinsic=1;
      const titleMove=finite(now)?Math.round(now*1e6)/1e6:null;
      const up=finite(titleMove)&&titleMove>=minTitleChange,down=finite(titleMove)&&titleMove<=-minTitleChange;
      const annual=(result.trade_annual_lineups?.[id]||[]).filter(r=>Number.isInteger(r?.year)&&finite(r.delta)&&!r.reason);
      const yearsFor=sign=>[...new Set(annual.filter(r=>sign*r.delta>=minSeasonPoints).map(r=>r.year))].sort((a,b)=>a-b);
      const gains=yearsFor(1),losses=yearsFor(-1);
      const values=[['3-Year',three],['Career',career]].filter(([,delta])=>finite(delta)&&Math.abs(delta)>=minIntrinsic);
      const valueLosses=values.filter(([,delta])=>delta<0).map(([label])=>label);
      if((up||down)&&gains.length&&losses.length)title=`${up?'Better':'Lower'} title odds now. Mixed future lineup impact.`;
      else if(up&&losses.length)title=`Better title odds now. Fewer starter points in ${losses.join(' and ')}.`;
      else if(down&&gains.length)title=`Lower title odds now. More starter points in ${gains.join(' and ')}.`;
      else if(up&&valueLosses.length)title=valueLosses.length<values.length?'Better title odds now. Mixed Intrinsic value changes.':`Better title odds now. Less ${valueLosses.join(' and ')} Intrinsic value.`;
      else title=window.fsfflTradeFootballStory?.(result,id,pid=>footballName(result,pid))?.headline||actionTitle(disposition(result),result);
    }else if(final)title='Trade evaluation incomplete';
    const caseRows=final?[result.focal_team_id,result.counterparty_team_id].map(id=>{
      const story=window.fsfflTradeFootballStory?.(result,id,pid=>footballName(result,pid));
      const summary=story?.summary?.replace(/The trade (?:raises|lowers) [^.]*?playoff chances by [\d.]+ percentage points\.\s*/g,'').trim();
      const notes=(story?.details||[]).filter(note=>!note.includes('rounds to zero'));
      return `<section><h4>${esc(displayTeam(result,id))}</h4><p>${esc(summary||'No additional evidence on the football tradeoff for this team.')}</p>${notes.length?`<ul>${notes.map(note=>`<li>${esc(note)}</li>`).join('')}</ul>`:''}</section>`;
    }).join(''):'';
    return `<section class="nt-trade-read"><small>The Trade Read</small><h2>${esc(title)}</h2>${!final||status?.incomplete?`<p>${esc(final?(status?.detail||'Some evidence is still unavailable.'):'Checking the package and calculating the season impact.')}</p>`:''}${caseRows?`<details data-trade-read><summary><span class="nt-more">See More</span><span class="nt-less">See Less</span></summary><div class="nt-case">${caseRows}<p>These are football consequences, not a prediction of either owner’s decision.</p>${negotiationNote()}</div></details>`:''}</section>`;
  }
  function requiredCuts(result,id){
    const row=(result.roster_legality||[]).find(r=>r.team_id===id);
    if(!row)return '';
    if(!Number.isInteger(row.required_cut_count)||row.required_cut_count<1)return '';
    const cuts=(row.cuts||[]).map(c=>footballName(result,c.player_id)||'Name unavailable').join(', ');
    const a=row.active_roster_before_resolution, limit=row.roster_limit;
    return `<div class="nt-required-cut"><strong>${row.required_cut_count===1?'Required cut':'Required cuts'}</strong> <span>${esc(cuts||'Not available')}</span>${Number.isInteger(a)&&Number.isInteger(limit)?`<small>${a} / ${limit} → ${a-row.required_cut_count} / ${limit}</small>`:''}</div>`;
  }
  function coverageNotes(lines){
    // Combine matching explanations across horizons, keeping each side separate.
    const groups=new Map();
    for(const [year,note] of lines){
      if(note)groups.set(note,[...(groups.get(note)||[]),year]);
    }
    return [...groups].map(([note,labels])=>'<p class="nt-impact-note"><b>'+esc(labels.join(' & '))+'</b> · '+esc(note)+'</p>').join('');
  }
  function annualGaps(rows){
    return coverageNotes((rows||[]).filter(r=>!finite(r.delta)&&r.reason).map(r=>{
      if(r.reason==='forecast_unavailable')return [r.year,'No matching annual forecast for this comparison.'];
      const groups=new Map();
      for(const gap of r.missing_forecasts||[]){
        const phase=gap.before && gap.after?'before and after':gap.before?'before the trade':'after the trade';
        groups.set(phase,[...(groups.get(phase)||[]),gap.name||'Unnamed player']);
      }
      const gaps=[...groups].map(([phase,names])=>names.join(', ')+' ('+phase+')');
      return [r.year,gaps.length?'Starter comparison withheld. Missing forecasts for '+gaps.join(' and ')+'.':
        'A complete legal lineup could not be compared.'];
    }));
  }
  function intrinsicGaps(result,id){
    const e=result.horizon_asset_economics;
    if(!result.state_id_before||e?.source?.league_state_id!==result.state_id_before)return '';
    const side=e.side_a_team_id===id?'side_a':e.side_b_team_id===id?'side_b':null;
    if(!side)return '';
    const cuts=(result.roster_legality||[]).find(r=>r.team_id===id)?.cuts||[];
    const names=ids=>[...new Set(ids)].map(pid=>footballName(result,pid)||'Unnamed asset').join(', ');
    return coverageNotes([['3-Year','three_year'],['Career','career']].map(([label,key])=>{
      const h=e[key],adjusted=h?.roster_adjusted?.[side];
      if(finite(horizonMovement(result,id,key)))return [label,''];
      const assets=(h?.missing_evidence?.[side]||[]).filter(r=>r.concept==='intrinsic_value').map(r=>r.asset_id);
      const unpriced=adjusted?.team_id===id?(adjusted.missing_cut_player_ids||[]).filter(pid=>cuts.some(c=>c.player_id===pid)):[];
      const notes=[];
      if(assets.length)notes.push('Missing Intrinsic for '+names(assets)+'.');
      if(unpriced.length)notes.push('No Intrinsic cost for the required cut of '+names(unpriced)+'.');
      return [label,notes.join(' ')];
    }));
  }
  function evaluationImpact(result){
    const ids=[result.focal_team_id,result.counterparty_team_id];
    const row=(name,m,format,delta)=>`<div class="nt-impact-row"><dt>${name}</dt><dd>${m.before===null||m.after===null?'Unavailable':esc(format(m.before)+' → '+format(m.after))}</dd><dd data-tone="${changeTone(m.delta)}">${esc(delta(m.delta))}</dd></div>`;
    const titleScale=Math.min(1,Math.max(.25,Math.ceil(Math.max(0,...ids.flatMap(id=>{const m=seasonMovement(result,id,'championship_probability');return [m.before??0,m.after??0]}))*20)/20));
    const teams=ids.map((id,i)=>{
      const title=seasonMovement(result,id,'championship_probability');
      const playoffs=seasonMovement(result,id,'playoff_probability');
      const wins=seasonMovement(result,id,'expected_wins');
      const annual=result.trade_annual_lineups?.[id];
      const years=annual?.length?annual.map(r=>row(`${esc(r.year)} starter points`,r,valueText,n=>finite(n)?pointDelta(n)+' pts':'—')).join(''):
        row('Future starter points',{before:null,after:null,delta:null},valueText,pointDelta);
      const bars=title.before!==null&&title.after!==null?`<div class="nt-title-bars" aria-hidden="true"><i><b style="width:${100*title.before/titleScale}%"></b></i><i><b style="width:${100*title.after/titleScale}%"></b></i></div>`:'';
      const intrinsic=[['3-Year','three_year'],['Career','career']].map(([label,h])=>{
        const delta=horizonMovement(result,id,h);
        return `<div><dt>${label}</dt><dd data-tone="${changeTone(delta)}">${finite(delta)?esc(pointDelta(delta)):'Unavailable'}</dd></div>`;
      }).join('');
      return `<article class="nt-impact-team"><header><h4>${esc(displayTeam(result,id))}</h4><small>${i?'Partner':'Your team'}</small></header><div class="nt-title-odds"><small>Title odds</small><div><strong>${title.before!==null&&title.after!==null?esc(odds(title.before)+' → '+odds(title.after)):'Unavailable'}</strong><span data-tone="${changeTone(title.delta)}">${esc(pp(title.delta))}</span></div>${bars}</div><dl class="nt-season-metrics">${row('Playoff odds',playoffs,odds,pp)}${row('Expected wins',wins,valueText,pointDelta)}${years}</dl>${annualGaps(annual)}<section class="nt-intrinsic"><h5>Intrinsic change <small>After cuts</small></h5><dl>${intrinsic}</dl>${intrinsicGaps(result,id)}</section>${requiredCuts(result,id)}</article>`;
    }).join('');
    return `<section class="nt-impact"><header><h3>Before / After</h3><p>Compared with keeping both rosters</p></header><div class="nt-impact-grid">${teams}</div>${result.trade_annual_source?.label?'<p class="nt-impact-note">'+esc(result.trade_annual_source.label)+'</p>':''}<p class="nt-impact-note">Title bars: 0–${esc(odds(titleScale))} on both cards. pp = percentage points. Future points require forecasts for every eligible active player, including the bench. Fantasy IR and taxi players sit out this comparison.</p></section>`;
  }

  function editionDecision(result){
    const participants=[result.focal_team_id,result.counterparty_team_id];
    const evidence=result.horizon_asset_economics;
    const number=v=>finite(v)?v.toLocaleString(undefined,{maximumFractionDigits:1}):'Unavailable';
    const ledgers=id=>[['three_year','3-Year'],['career','Career']].map(([key,label])=>{
      const side=evidence?.side_a_team_id===id?'side_a':evidence?.side_b_team_id===id?'side_b':null;
      const horizon=evidence?.[key],ledger=side&&horizon?.[side],adjusted=side&&horizon?.roster_adjusted?.[side];
      if(ledger?.status!=='complete')return '<section><h5>'+label+'</h5><p>Published terms incomplete.</p></section>';
      const matched=adjusted?.team_id===id&&ledger.scale?.scale_id&&adjusted.scale?.scale_id===ledger.scale.scale_id&&adjusted.scale.version===ledger.scale.version;
      const net=matched?nativeDelta(result,key,id):null;
      const cost=matched?adjusted.mandatory_cut_intrinsic_cost:null;
      const gross=matched?adjusted.raw_trade_intrinsic_delta:ledger.mean_delta;
      const cuts=matched?(adjusted.cut_player_ids||[]):[];
      const legs=[['Received',ledger.received_mean],['Sent',finite(ledger.sent_mean)?-ledger.sent_mean:null],['Before cuts',gross],['Mandatory cut cost',finite(cost)?-cost:null],['After cuts',net]];
      // Waterfall endpoints stay on the native horizon scale, including a net loss.
      const intervals=[[0,ledger.received_mean],[ledger.received_mean,gross],[0,gross],[gross,net],[0,net]];
      const values=intervals.flat().filter(finite),lo=Math.min(0,...values),span=Math.max(0,...values)-lo||1;
      const x=n=>100*(n-lo)/span;
      const chart=legs.map(([name,v],i)=>{
        const [from,to]=intervals[i];
        const bar=finite(v)&&finite(from)&&finite(to)?'<em class="'+(v<0?'negative':'positive')+
          '" style="left:'+x(Math.min(from,to))+'%;width:'+100*Math.abs(to-from)/span+'%"></em>':'';
        return '<div><dt>'+name+'</dt><dd><i class="ed-delta-axis ed-step" aria-hidden="true" style="--zero:'+x(0)+'%">'+bar+'</i>'+signed(v,2)+'</dd></div>';
      }).join('');
      return '<section class="ed-waterfall"><header><h5>'+label+'</h5><strong>'+signed(net,2)+'</strong></header><dl>'+chart+'</dl>'+
        (cuts.length?'<small>Required cuts · '+cuts.map(pid=>esc(footballName(result,pid)||"Name unavailable")).join(', ')+'</small>':'')+'</section>';
    }).join('');
    function objectiveReading(teamId){
      const assessment=result.objective_assessment;
      const side=[assessment?.side_a,assessment?.side_b].find(row=>row?.context?.team_id===teamId);
      if(!side)return '';
      function list(key,label){
        const objectives=[...new Set((side[key]||[]).map(row=>row.objective).filter(Boolean))];
        return objectives.length?'<p><b>'+label+'</b> '+objectives.map(value=>esc(words(value))).join(', ')+'</p>':'';
      }
      const directions=list('gains','Supports')+list('sacrifices','Costs');
      return directions?'<div class="ed-objective-reading"><small>Directional objective fit</small>'+directions+'</div>':'';
    }
    const sides=participants.map((id,index)=>{
      const label=(id===result.focal_team_id?tradeUiState.browser?.focal_team?.display_name:null)||teamLabel(result,id);
      const terms=selectedLabels(index?'counterparty':'focal');
      return '<article class="ed-deal-side"><header><small>'+(index?'Counterparty':'Managed franchise')+'</small><h3>'+
        esc(label)+'</h3><p>Would send <b>'+esc(terms.join(' + ')||'No assets selected')+'</b></p></header>'+
        '<div class="ed-ledger"><h4>Dynasty contribution after required cuts</h4>'+
        ledgers(id)+'<small>Raw Shapley contribution in each horizon</small></div>'+objectiveReading(id)+'</article>';
    }).join('');
    const proofs=result.simulation_counterfactual_deltas||[];
    const paired=proofs.length===2&&proofs.every(p=>p.regular_season_common_worlds&&p.postseason_common_worlds);
    const count=result.scenario_simulation_count;
    const feasibility=result.negotiation?.shape;
    const detail=feasibility&&feasibility!=='incomplete'
      ?'Bilateral feasibility · '+String(feasibility).replaceAll('_',' ')
      :'Bilateral feasibility is unresolved for this package.';
    return '<section class="ed-deal-report"><header><small>Transaction review</small><h2>Both sides of the deal</h2><p>'+
      (finite(count)?number(count)+' simulated seasons · ':'')+(paired?'Paired regular season and postseason':'See simulation evidence for the comparison method')+
      '</p></header>'+'<div class="ed-deal-sides">'+sides+'</div><p class="ed-price-note">'+esc(detail)+
      ' Counterparty results describe the football consequences. Acceptance requires the owner’s decision.</p></section>'+
      '<details class="ed-paired-detail"><summary>Compare gains and costs across franchises</summary>'+comparisonMarkup(result)+'</details>'+
      '<section class="ed-terms-desk" data-ed-deal-terms><h3>Negotiate this package</h3><div class="ed-choice-set">'+
      '<button type="button" data-ed-price-side="buy" aria-pressed="false">Compare prices to buy</button>'+
      '<button type="button" data-ed-price-side="sell" aria-pressed="false">Compare returns to sell</button></div>'+
      '<div aria-live="polite" data-ed-offers></div></section>';
  }

  function negotiationNote(){
    const h=window.fsfflTradeWorkflowHandoff;
    if(!h?.negotiationNote||h.contextKey!==tradeContextKey()||h.counterpartyTeamId!==tradeUiState.counterpartyTeamId)return '';
    if(h.publicationId!==(state.context?.capability_readiness?.publication?.generation_id||state.context?.publication_generation_id))return '';
    const matches=(refs,selected)=>refs.length===selected.size&&refs.every(ref=>selected.has(ref));
    return matches(h.focalAssetRefs,tradeUiState.focalSelected)&&matches(h.counterpartyAssetRefs,tradeUiState.counterpartySelected)
      ?`<p>${esc(h.negotiationNote)}</p>`:'';
  }
  function renderTradeRoom(unavailableReason){
    const root=ensureTradeRoot(),analysis=tradeAnalysis,sim=tradeSimulation;if(!root||!analysis)return;const wasReading=root.querySelector('[data-trade-read]')?.open===true;root.querySelector('#ns2-trade-room')?.remove();const final=Boolean(sim),status=window.fsfflTradeEvidenceStatus?.(sim),ready=final&&!status?.incomplete,action=disposition(sim),counterAction=['counter','counter_or_review','review','no_clear_advantage'].includes(action);const football=ready?window.fsfflTradeFootballStory?.(sim,sim.focal_team_id,storyPlayerName):null;const section=document.createElement('section');section.id='ns2-trade-room';section.className='ns2-trade-room tc-compact';
    const actions=`<section class="ns2-next"><button type="button" class="secondary-button" data-ns2-adjust>Adjust package</button>${final&&counterAction?'<button type="button" class="primary-button" data-ns2-counter>Find a counteroffer</button>':''}</section><div id="ns2-counter-zone">${counterMarkup()}</div><details class="ns2-methods"><summary>Definitions</summary><p>Starter points are projected lineup scoring. Intrinsic measures asset value, including required cuts. The 3-Year and Career horizons overlap. Broad Market is separate.</p>${(analysis.warnings||[]).length?`<ul>${analysis.warnings.map(item=>`<li>${esc(item)}</li>`).join('')}</ul>`:''}</details>`;
    const legacy=`<header><div><p class="eyebrow">${esc(ready?actionTitle(action,sim):'Your trade')}</p><h2>${esc(final?(status?.incomplete?'Decision incomplete':(action==='review'&&football?.headline?football.headline:actionTitle(action,sim))):'Finishing the trade evaluation')}</h2><p>${esc(final?resultCopy(sim):'Checking how the trade changes your season.')}</p>${negotiationNote()}</div><span class="ns2-status" data-ready="${ready?'true':'false'}">${final?(ready?'Evaluation complete':'Simulation complete · decision incomplete'):'Preliminary'}</span></header>${tradePackage()}${final?(window.fsfflStudioEnabled?editionDecision(sim):comparisonMarkup(sim)):'<p class="ns2-muted" role="status">Calculating wins and playoff chances…</p>'}${actions}`;
    if(window.fsfflStudioEnabled){
      section.classList.add("nt-evaluate");
      const read=unavailableReason
        ? `<section class="nt-trade-read" role="status"><h2>Season impact unavailable</h2><p>${esc(unavailableReason)}</p></section>`
        : tradeRead(sim,{final,ready,status});
      section.innerHTML=evaluatePackage()+read+
        (final?evaluationImpact(sim)+editionDecision(sim):'')+actions;
      section.querySelector("[data-trade-read]")?.toggleAttribute("open",wasReading);
    }else{section.innerHTML=legacy;}
    root.prepend(section);
    if(window.fsfflStudioEnabled){
      if(final)editionNegotiation(section,sim);
    }
    section.querySelectorAll('[data-ns2-adjust]').forEach(button=>button.addEventListener('click',()=>openTradeBuilder()));section.querySelector('[data-ns2-counter]')?.addEventListener('click',runCounterSearch);section.querySelectorAll('[data-ns2-load-counter]').forEach(button=>button.addEventListener('click',()=>{const point=counterPoints()[Number(button.dataset.ns2LoadCounter)];if(point)window.fsfflLoadCounterPackage?.(point,tradeFrontier)}))
  }

  async function runFullTradeEvaluation(event){
    if(fullTradeRunning)return;
    if(event){event.preventDefault();event.stopImmediatePropagation()}
    const analyze=window.analyzeTradeDraft??(typeof analyzeTradeDraft==='function'?analyzeTradeDraft:null);
    const simulate=window.simulateTradeDraft??(typeof simulateTradeDraft==='function'?simulateTradeDraft:null);
    if(typeof analyze!=='function'||typeof simulate!=='function')return;
    fullTradeRunning=true;
    tradeAnalysis=null;
    tradeSimulation=null;
    tradeFrontier=null;
    renderTradeLoading('Analyzing roster and package','Checking roster legality, value after cuts and projected lineup changes.');
    try{
      await analyze();
      if(!tradeAnalysis)return;
      renderTradeLoading('Running season impact','Adding expected wins, playoff odds and first-place odds for the changed roster.');
      const outcome=await simulate();
      if(window.fsfflStudioEnabled&&outcome?.unavailableReason)renderTradeRoom(outcome.unavailableReason);
    }finally{
      fullTradeRunning=false;
      const button=document.querySelector('#analyze-trade');
      if(button){
        button.textContent='Analyze Trade';
        button.disabled=!(tradeUiState?.counterpartyTeamId&&tradeUiState?.focalSelected?.size&&tradeUiState?.counterpartySelected?.size);
      }
    }
  }
  async function runCounterSearch(){if(counterRunning)return;if(tradeFrontier)return renderTradeRoom();const runner=typeof window.exploreTradeFrontier==='function'?window.exploreTradeFrontier:(typeof exploreTradeFrontier==='function'?exploreTradeFrontier:null);if(!runner)return;const zone=document.querySelector('#ns2-counter-zone'),button=document.querySelector('[data-ns2-counter]'),scope=typeof tradeScopeKey==='function'?tradeScopeKey():null;counterRunning=true;if(button)button.disabled=true;if(zone)zone.innerHTML='<div class="ns2-loading compact"><i></i><div><strong>Searching nearby counter packages…</strong><span>Looking for better terms for both teams.</span></div></div>';try{await runner()}catch(error){if(zone?.isConnected&&(scope===null||scope===tradeScopeKey()))zone.innerHTML=`<div class="ns2-counter-result" role="alert">Counteroffer search couldn’t finish: ${esc(error.message||'Please try again.')}</div>`}finally{counterRunning=false;if(button?.isConnected)button.disabled=false}}


  function ensureTradeBuilder(){const screen=document.querySelector('#trade-center-screen'),grid=screen?.querySelector('.trade-builder-grid'),partner=screen?.querySelector('.trade-counterparty-row');if(!grid||!partner)return null;let builder=screen.querySelector('.tc-builder');if(!builder){builder=document.createElement('details');builder.className='tc-builder';builder.open=true;const summary=document.createElement('summary');summary.textContent='Choose players & picks';builder.appendChild(summary);partner.before(builder);builder.append(partner,grid)}return builder}
  function openTradeBuilder(){const builder=ensureTradeBuilder();if(builder){const screen=builder.closest('#trade-center-screen');if(screen)selectTradeStage(screen,'build');builder.open=true;builder.scrollIntoView({behavior:'smooth',block:'start'})}}
  function collapseTradeBuilder(){const builder=ensureTradeBuilder();if(builder){builder.open=false;builder.querySelector('summary').textContent='Edit players & picks'}}
  function installTrade(){
    if(tradeInstalled||typeof window.renderTradeAnalysis!=='function'||typeof window.renderTradeSimulationResult!=='function')return;tradeInstalled=true;
    window.addEventListener('fsffl:trade-draft-invalidated',()=>{
      tradeAnalysis=tradeSimulation=tradeFrontier=null;
      document.querySelector('#ns2-trade-room')?.remove();
    });
    const oldAnalysis=window.renderTradeAnalysis;window.renderTradeAnalysis=function(result){tradeAnalysis=result;tradeSimulation=null;tradeFrontier=null;const out=oldAnalysis.apply(this,arguments);collapseTradeBuilder();renderTradeRoom();return out};try{renderTradeAnalysis=window.renderTradeAnalysis}catch(_){ }
    const oldSimulation=window.renderTradeSimulationResult;window.renderTradeSimulationResult=function(result){tradeSimulation=result;if(!tradeAnalysis)tradeAnalysis=result;const out=oldSimulation.apply(this,arguments);renderTradeRoom();return out};try{renderTradeSimulationResult=window.renderTradeSimulationResult}catch(_){ }
    if(typeof window.renderTradeFrontierResult==='function'){const oldFrontier=window.renderTradeFrontierResult;window.renderTradeFrontierResult=function(result){tradeFrontier=result;const out=oldFrontier.apply(this,arguments);renderTradeRoom();return out};try{renderTradeFrontierResult=window.renderTradeFrontierResult}catch(_){ }}
    document.querySelector('#clear-trade')?.addEventListener('click',openTradeBuilder);
    document.addEventListener('click',event=>{const button=event.target?.closest?.('#analyze-trade');if(button)void runFullTradeEvaluation(event)},true)
  }

  function tradeTargets(screen){
    const room=screen?.querySelector('#ns2-trade-room');
    return {
      room,
      evaluate:room||screen?.querySelector('#analyze-trade:not(:disabled)'),
      negotiate:room?.querySelector('#ns2-counter-zone:not(:empty),[data-ed-deal-terms],[data-ns2-counter]')
    };
  }
  function syncTradeNavigation(nav,active,targets){
    if(!nav)return;
    for(const stage of ['discover','build','evaluate','negotiate']){
      const button=nav.querySelector('[data-mf-'+stage+']');
      if(!button)continue;
      const pressed=String(stage===active);
      if(button.getAttribute('aria-pressed')!==pressed)button.setAttribute('aria-pressed',pressed);
      if(stage==='evaluate'&&button.disabled===Boolean(targets.evaluate))button.disabled=!targets.evaluate;
      if(stage==='negotiate'&&button.hidden===Boolean(targets.negotiate))button.hidden=!targets.negotiate;
    }
  }
  function selectTradeStage(screen,stage){
    screen.dataset.dealStage=stage;
    syncTradeNavigation(screen.querySelector('[data-trade-workspace-nav]'),stage,tradeTargets(screen));
  }
  function revealTradeTarget(screen,stage,fromDiscovery=false){
    const targets=tradeTargets(screen),target=targets[stage];
    if(!target)return;
    if(fromDiscovery)window.setRoute('trade_center');
    if(targets.room||stage==='negotiate')selectTradeStage(screen,stage);
    if(!target.matches('button'))target.tabIndex=-1;
    target.scrollIntoView({block:'center'});
    target.focus({preventScroll:true});
  }
  window.fsfflTradeNavigation={
    availability(){
      const targets=tradeTargets(document.querySelector('#trade-center-screen'));
      return {evaluate:Boolean(targets.evaluate),negotiate:Boolean(targets.negotiate)};
    },
    visit(stage){const screen=document.querySelector('#trade-center-screen');if(screen&&['evaluate','negotiate'].includes(stage))revealTradeTarget(screen,stage,true);}
  };
  function markStage(screen){
    const targets=tradeTargets(screen),room=targets.room;
    const automatic=room?(targets.negotiate&&room.querySelector('.ns2-counter-result')?'negotiate':'evaluate'):'build';
    if(screen.dataset.dealStageAutomatic!==automatic){
      screen.dataset.dealStageAutomatic=automatic;
      selectTradeStage(screen,automatic);
      if(room&&state.route==='trade_center')room.scrollIntoView({block:'start',behavior:'auto'});
    }else{
      const selection=screen.dataset.dealStage;
      selectTradeStage(screen,selection==='negotiate'&&!targets.negotiate||selection==='evaluate'&&!targets.evaluate?automatic:selection);
    }
    syncTradeNavigation(document.querySelector('#generic-screen [data-trade-workspace-nav]'),'discover',targets);
  }
  function cleanTradeShell(){const screen=document.querySelector('#trade-center-screen');if(!screen)return;screen.classList.add('ns2-trade-center');ensureTradeBuilder();
    if(window.fsfflStudioEnabled&&!screen.querySelector('.mf-trade-intro')){
      const builder=screen.querySelector('.tc-builder');
      const grid=builder?.querySelector('.trade-builder-grid');
      if(grid){
        const switcher=document.createElement('div');switcher.className='deal-sides';
        switcher.innerHTML='<button type="button" data-deal-side="counterparty">Receive</button><button type="button" data-deal-side="focal">Send</button>';
        grid.before(switcher);
        function side(which){
          grid.dataset.side=which;
          for(const b of switcher.children)b.setAttribute('aria-pressed',String(b.dataset.dealSide===which));
        }
        side('counterparty');
        switcher.onclick=e=>{const b=e.target.closest('[data-deal-side]');if(b)side(b.dataset.dealSide);};
        screen.addEventListener('click',e=>{
          const edit=e.target.closest('[data-deal-edit]'),remove=e.target.closest('[data-deal-remove]');
          if(edit){
            if(edit.dataset.dealEdit==='counterparty'&&!currentCounterparty()){
              const picker=screen.querySelector('#counterparty-select');
              picker?.scrollIntoView({block:'nearest'});
              picker?.focus({preventScroll:true});
              return;
            }
            side(edit.dataset.dealEdit);openTradeBuilder();const filter=grid.querySelector('#'+edit.dataset.dealEdit+'-asset-filter');filter?.focus({preventScroll:true});
          }
          if(remove){toggleTradeAsset(remove.dataset.side,remove.dataset.dealRemove);screen.querySelector('[data-deal-edit="'+remove.dataset.side+'"]')?.focus({preventScroll:true});}
        });
      }
      const intro=document.createElement('section');intro.className='mf-trade-intro';
      const banner=window.fsfflEdition.masthead({section:'Transaction desk',title:'Trade workspace',context:state?.context?.league_name||'Discover, build, and evaluate trades.'});
      intro.innerHTML=banner+window.fsfflEdition.tradeNavigation('build')+
        '<div class="deal-heading"></div>'+'<div id="mf-active-package"></div>';
      screen.prepend(intro);
      const actions=screen.querySelector('.trade-hero .hero-actions');
      if(actions){actions.classList.add('mf-package-actions');intro.after(actions);}
      intro.querySelector('[data-mf-discover]').onclick=()=>{window.fsfflSetDeepLinkIntent?.({route:'opportunities',marketTab:'for_you'});window.setRoute('opportunities');};
      intro.querySelector('[data-mf-build]').onclick=openTradeBuilder;
      const picker=screen.querySelector('#counterparty-select');
      if(picker){
        const label=picker.closest('label');
        if(label){
          label.classList.add('deal-partner');
          intro.querySelector('.deal-heading').append(label);
          const placeholder=picker.querySelector('option[value=""]');
          if(placeholder)placeholder.textContent=tradePartnerPrompt(picker);
        }
      }
      intro.querySelector('[data-mf-evaluate]').onclick=()=>revealTradeTarget(screen,'evaluate');
      intro.querySelector('[data-mf-negotiate]').onclick=()=>revealTradeTarget(screen,'negotiate');
      refreshMobilePackage();
    }
    if(window.fsfflStudioEnabled)markStage(screen);
    const hero=screen.querySelector('.trade-hero');if(hero){const h=hero.querySelector('h1'),p=hero.querySelector('.lead');if(h&&h.textContent!=='See what the trade changes.')h.textContent='See what the trade changes.';if(p&&p.textContent!=='Compare both teams, this season and beyond.')p.textContent='Compare both teams, this season and beyond.'}const button=screen.querySelector('#analyze-trade');if(button&&button.textContent!=='Analyze Trade')button.textContent='Analyze Trade';}

  function enhance(){queued=false;simplifyMarketModes();upgradeMarketFocus();installMarketEvaluationBoundary();marketKnownImpact();installTrade();cleanTradeShell()}
  function schedule(){if(queued)return;queued=true;requestAnimationFrame(enhance)}
  const observer=new MutationObserver(schedule);observer.observe(document.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled']});
  document.addEventListener('DOMContentLoaded',schedule);window.addEventListener('fsffl:market-rendered',schedule);window.addEventListener('fsffl:market-intent-changed',schedule);window.addEventListener('fsffl:product-context-updated',schedule);schedule();
})();