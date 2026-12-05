// Each frame has one observational unit and one evidence boundary. Independently
// scaled axes may differ in units, but must describe the same frame and cutoff.
window.fsfflStudioLibrary = (() => {
  const subjects={franchise:'Franchises',player:'Players',owner:'Owners',trade:'Transactions',draft:'Draft selections',season:'Franchise seasons'};
  function metrics(basis,fields){
    return Object.fromEntries(fields.map(([id,label,unit,definition])=>[id,{label,unit,basis,definition,window:basis}]));
  }
  const catalog={
    player:metrics('Published player valuation',[
      ['market','Broad Market percentile','%','Published market percentile on its own reference distribution.'],
      ['intrinsic','3-Year Intrinsic percentile','%','Independent Intrinsic percentile on its own reference distribution.'],
      ['gap','Intrinsic minus market percentile','pp','Difference between the two published percentile positions, in percentage points.'],
      ['age','Player age','years','Published age at the State cutoff.'],
      ['forecast','Season points projection','pts','Published full-season Forecast mean.'],
      ['spread','Season projection uncertainty','pts (SD)','Published full-season Forecast standard deviation.'],
      ['marketIndex','Broad Market index','index','Published Broad Market reference scale.'],
      ['intrinsicIndex','3-Year Intrinsic index','index','Published three-year Intrinsic reference scale.'],
      ['threeYearContribution','3-Year marginal contribution','marginal pts','Published Y1–Y3 marginal contribution from the matched Career components. Read on the three-year scale.'],
      ['careerContribution','Career marginal contribution','marginal pts','Published forward Career reference including the terminal component. Read on the Career scale.'],
      ['careerIndex','Career Intrinsic index','index','Published career-horizon reference scale.']]),
    owner:metrics('Completed season receipts',[
      ['deals','Completed trades','deals','Distinct completed trades on receipts attributed to this owner.'],
      ['tradeChange','Trading activity change','deals','Current season trade count minus the preceding season for the same identified owner. Requires both finished seasons.'],
      ['partnerChange','Change in trading partners','owners','Difference in distinct identified partners for the same owner in adjacent finished seasons.'],
      ['partners','Trading partners','owners','Distinct identified counterparties on shared receipts.'],
      ['assets','Received package entries','entries','Recorded incoming entries, including players, picks and budget entries.'],
      ['activeMonths','Active months','months','Distinct calendar months with a completed trade.']]),
    trade:metrics('Completed season receipts',[
      ['sides','Participating franchises','franchises','Number of sides on the completed receipt.'],
      ['size','Received package entries','entries','Total entries received across all sides.'],
      ['draftRights','Draft rights exchanged','rights','Count of received, identified draft rights across all sides of the receipt.'],
      ['acquiredStarts','Starts by acquired players','starts','Regular-season starts while acquired players remained on the receiving roster. Requires complete observed weeks for every acquired player.'],
      ['acquiredPoints','Starter points from acquired players','pts','Regular-season points in those verified starts, across both sides or all sides of a multi-team deal.'],
      ['biggest','Largest single-side return','entries','Most incoming entries on any single side.']]),
    draft:metrics('Verified exercised draft rights',[
      ['round','Draft round','round','Round on the verified rookie draft board.'],
      ['slot','Slot within round','slot','Observed position within the round.'],
      ['overall','Overall selection','pick','Overall selection on the verified complete linear board.']]),
    season:metrics('Finalized season scorecards',[
      ['points','Season scoring','pts','Verified regular-season fantasy points under that season’s rules.'],
      ['rank','Scoring rank','rank','Rank within that season. First is highest scoring.'],
      ['winsRank','Win rank','rank','Within-season rank by head-to-head wins. Ties share rank.'],
      ['allPlayRank','All-play rank','rank','Within-season rank by all-play win rate. Ties share rank.'],
      ['deals','Completed trades','deals','Observable trades on the archived league feed.'],
      ['firstsIn','First-round rights acquired','rights','Firsts acquired in completed archived trades.'],
      ['firstsOut','First-round rights sent','rights','Firsts sent in completed archived trades.'],
      ['ppg','Scoring average','pts/game','Season points per verified regular-season week.'],
      ['wins','Head-to-head wins','wins','Observed wins in regular-season matchups.'],
      ['allPlay','All-play win rate','%','Average fraction of league opponents outscored, with half credit for ties.'],
      ['winPct','Winning percentage','%','Verified regular-season record with half credit for ties.'],
      ['peak','Highest weekly score','pts','Best complete regular-season week.'],
      ['floor','Lowest weekly score','pts','Lowest complete regular-season week.'],
      ['marginRank','Scoring margin rank','rank','Within-season rank by average scoring margin.'],
      ['activityRank','Trade activity rank','rank','Within-season rank by completed transaction count in the verified feed.'],
      ['against','Points against','pts','Points scored by scheduled opponents.'],
      ['margin','Average scoring margin','pts/game','Average points scored less points conceded per matchup.']])
  };
  const finite=Number.isFinite;
  const pct=n=>finite(n)?100*n:null;
  const difference=(a,b)=>finite(a)&&finite(b)?a-b:null;
  function resumeSelections(payload,year,asOf){
    const byPick=new Map(),conflicts=new Set();
    for(const p of payload.profiles||[]){
      const r=p.franchise_resume;
      if(!r||r.owner_id!==p.owner_id||r.league_family_id!==payload.league_family_id||!(Date.parse(r.evidence_as_of)<=Date.parse(asOf)))continue;
      for(const pick of r.draft_selections||[]){
        if(pick.season!==year||!pick.source_sha256||!pick.draft_id||!pick.player_id||!Number.isInteger(pick.pick_no))continue;
        const id=JSON.stringify([pick.draft_id,pick.pick_no]);
        if(byPick.has(id)){conflicts.add(id);continue;}
        byPick.set(id,{right:id,name:pick.player_name,selection:'pick '+pick.pick_no,round:pick.round,overall:pick.pick_no,
          kind:pick.draft_kind,player:pick.player_id,owner:p.owner_id});
      }
    }
    return [...byPick].filter(([id])=>!conflicts.has(id)).map(([,pick])=>pick);
  }
  function frame(subject,input){
    if(!input)return [];
    if(subject==='player')return (input.players||[]).map(p=>{
      const market=pct(p.broad_market_percentile),intrinsic=pct(p.intrinsic_percentile);
      return {id:p.player_id,name:p.full_name,group:p.position,team:p.owner_team_id,values:{market,intrinsic,gap:difference(intrinsic,market),age:p.age_years,forecast:p.season_fantasy_points_projection,spread:p.season_forecast_stddev,
        threeYearContribution:p.three_year_source==='career_current_y1_y3_components'&&p.intrinsic_status==='ready'?p.three_year_raw_intrinsic_value:null,
        careerContribution:p.career_status==='ready'?p.raw_career_forward_reference:null,
        marketIndex:p.broad_market_value_index,intrinsicIndex:p.intrinsic_value_index,careerIndex:p.career_intrinsic_index}};
    });
    if(subject==='season')return (input.panels||[]).flatMap(panel=>panel.teams.map(t=>({
      id:JSON.stringify([panel.league,t.slot]),name:t.name+' · '+panel.year,group:String(panel.year),
      values:{...t.values,points:t.points,rank:t.rank,winsRank:t.ranks?.wins,allPlayRank:t.ranks?.allPlay,marginRank:t.ranks?.margin,activityRank:t.ranks?.deals,ppg:panel.weeks>0&&finite(t.points)?t.points/panel.weeks:t.values?.ppg}
    })));
    if(subject==='draft')return (input.selections||[]).map(p=>({id:p.right,name:p.name+' · '+p.selection,group:p.kind||'Round '+p.round,values:p}));
    const trades=input.trades||[];
    if(subject==='trade')return trades.map(t=>{
      const sides=t.sides,typed=sides.every(s=>Array.isArray(s.players)),players=typed?sides.flatMap(s=>s.players):[];
      const observed=players.length>0&&players.every(p=>Number.isInteger(p.checked)&&p.checked>0&&p.missing===0&&
        Number.isInteger(p.starts)&&p.starts>=0&&p.starts<=p.checked&&finite(p.points));
      return {id:t.id,name:t.completed.slice(0,10)+' · '+sides.map(s=>s.franchise).join(' / '),
        group:t.completed.slice(0,7),receipt:t,values:{sides:sides.length,size:sides.reduce((n,s)=>n+s.incoming.length,0),
          biggest:Math.max(...sides.map(s=>s.incoming.length)),draftRights:sides.every(s=>Array.isArray(s.rights))?
            sides.reduce((n,s)=>n+s.rights.length,0):null,acquiredStarts:observed?players.reduce((n,p)=>n+p.starts,0):null,
          acquiredPoints:observed?players.reduce((n,p)=>n+p.points,0):null}};
    });
    const owners=new Map();
    function remember(s){
      if(!s.owner)return;
      if(!owners.has(s.owner))owners.set(s.owner,{id:s.owner,name:s.franchise,partners:new Set(),months:new Set(),trades:new Set(),assets:0,known:true});
      return owners.get(s.owner);
    }
    (input.participants||[]).forEach(remember);
    for(const t of trades)for(const s of t.sides){
      const owner=remember(s);if(!owner)continue;
      owner.trades.add(t.id);owner.months.add(t.completed.slice(0,7));owner.assets+=s.incoming.length;
      t.sides.filter(p=>p!==s).forEach(p=>{if(!p.owner)owner.known=false;else if(p.owner!==s.owner)owner.partners.add(p.owner);});
    }
    return [...owners.values()].map(o=>({id:o.id,name:o.name,values:{deals:o.trades.size,partners:o.known?o.partners.size:null,activeMonths:o.months.size,assets:o.assets}}));
  }
  function ownerComparison(current,previous){
    const baseline=new Map(frame('owner',previous).map(row=>[row.id,row]));
    return frame('owner',current).map(row=>{
      const prior=baseline.get(row.id)?.values;
      return {...row,values:{...row.values,tradeChange:difference(row.values.deals,prior?.deals),
        partnerChange:difference(row.values.partners,prior?.partners)}};
    });
  }
  // Compare closed fields on three separately observed dimensions. A match is
  // descriptive: it has no predictive score or causal interpretation.
  function historicalPeer(current,prior,slot){
    if(!current||!prior||current.year!==prior.year+1||!current.previous||String(current.previous)!==String(prior.league)||
       current.teams.length<8||current.teams.length!==prior.teams.length)return null;
    const keys=['points','wins','deals'];
    const covered=t=>keys.every(k=>Number.isInteger(t.ranks?.[k])&&t.ranks[k]>=1&&t.ranks[k]<=current.teams.length);
    if(!current.teams.every(covered)||!prior.teams.every(covered))return null;
    const team=current.teams.find(t=>t.slot===slot);
    if(!team||!keys.some(k=>team.ranks[k]<=2||team.ranks[k]>=current.teams.length-1))return null;
    const matches=prior.teams.filter(t=>t.slot!==slot&&keys.every(k=>Math.abs(team.ranks[k]-t.ranks[k])<=1));
    if(matches.length!==1)return null;
    return {team,peer:matches[0],year:current.year,priorYear:prior.year,size:current.teams.length,keys};
  }
  function ownerShift(current,previous){
    if(!current||!previous||current.season!==previous.season+1||
       !current.participants?.length||!previous.participants?.length)return null;
    const complete=p=>p.participants.every(t=>t.owner)&&new Set(p.participants.map(t=>t.owner)).size===p.participants.length&&
      p.trades.every(t=>t.sides.every(s=>p.participants.some(r=>r.owner===s.owner)));
    if(!complete(current)||!complete(previous))return null;
    const field=ownerComparison(current,previous).filter(r=>finite(r.values.tradeChange));
    if(field.length<6||current.trades.length<12||previous.trades.length<12)return null;
    field.sort((a,b)=>Math.abs(b.values.tradeChange)-Math.abs(a.values.tradeChange));
    const distance=Math.abs(field[0].values.tradeChange),middle=Math.floor(field.length/2);
    const median=(Math.abs(field[middle].values.tradeChange)+Math.abs(field[Math.floor((field.length-1)/2)].values.tradeChange))/2;
    if(distance<4||distance-median<3||Math.abs(field[1].values.tradeChange)===distance)return null;
    return {row:field[0],count:field.length,median,year:current.season,priorYear:previous.season};
  }
  function discoveries(data,read,week){
    // Editorial thresholds are in football units. Each rule nominates at most
    // one outlier; ties or incomplete league comparisons produce no headline.
    const rules=[
      {key:'ageGap',min:2,spread:1,id:'age',title:'Older starters carry a younger roster',unit:'years'},
      {key:'share',min:20,spread:4,id:'exposure',title:'One starter carries an outsized share',unit:'%'},
      {key:'winsSpread',min:0,spread:.5,id:'outlook',title:'The widest range of simulated wins',unit:'wins (SD)'},
      {key:'scheduleGap',min:1.5,spread:1,id:'standings',title:'The record and scoring tell different stories',unit:'wins',signed:true}
    ];
    const found=[];
    for(const rule of rules){
      if(rule.signed&&(data.weeks.filter(w=>w<=week).length<6||data.missingWeeks.some(w=>w<=week)))continue;
      const rows=data.teams.map(t=>({team:t,n:read(t,rule.key,data,week)}));
      if(rows.length<6||rows.some(r=>!finite(r.n)))continue;
      rows.forEach(r=>{r.strength=rule.signed?Math.abs(r.n):r.n;});
      rows.sort((a,b)=>b.strength-a.strength);
      const first=rows[0],mid=Math.floor(rows.length/2),median=(rows[mid].strength+rows[Math.floor((rows.length-1)/2)].strength)/2;
      if(first.strength<rule.min||first.strength-median<rule.spread||first.strength===rows[1].strength)continue;
      found.push({...rule,team:first.team,amount:first.n,median,count:rows.length,priority:(first.strength-median)/rule.spread});
    }
    return found.sort((a,b)=>b.priority-a.priority);
  }
  return {subjects,catalog,frame,ownerComparison,historicalPeer,ownerShift,discoveries,resumeSelections};
})();
