const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root=(process.env.ATLAS_STATIC||'src/fsffl/product/static');
const build=process.env.ATLAS_BUILD||'revised';
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
  fs.mkdirSync('atlas-review-captures/'+build,{recursive:true});
  for(const width of [390,320,430]){
   const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:width===390?2:1,isMobile:true,hasTouch:true});
   const errors=[];page.on('pageerror',err=>errors.push(err.message));
   await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main class="main-panel" id="generic-screen"><div class="panel"></div></main></body></html>');
   const app=fs.readFileSync(root+'/index.html','utf8');
   const linkedStyles=[...app.matchAll(/<link[^>]*href="\/static\/([^"?]+\.css)(?:\?[^"]*)?"/g)].map(m=>m[1]);
   assert(linkedStyles.includes('mobile_touch_fix.css')&&linkedStyles.length>=20);
   for(const f of [...new Set([...linkedStyles,'league_atlas.css'])])await page.addStyleTag({path:root+'/'+f});
   for(const f of ['mobile_first.js','consumer_edition.js','visual_comparisons.js','studio_library.js','league_comparison.js'])await page.addScriptTag({path:root+'/'+f});
   await page.evaluate(()=>{
    window.fsfflStudioEnabled=true;
    window.state={route:'league_comparison',context:{state_id:'s',team_id:'a',league_id:'l',user_id:'tester',publication_generation_id:'p',league_name:'FSFFL review fixture',season:2027}};
    const views=['Hurts So Good','The Unreasonably Long Franchise Name','Blitzers','Mocha Smev','Hungry Dawgs','Bing Bong','Team 7','Team 8','Team 9','Team 10','Team 11','Team 12'].map((display_name,i)=>({display_name,team_id:String.fromCharCode(97+i)}));
    const teams=views.map((t,i)=>({team_id:t.team_id,expected_wins:12-i*.6,playoff_probability:i===1?.42:i===2?.0008:.95-i*.07,playoff_unavailability_reason:i===1?'fixture_missing':null,bye_probability:.4-i*.025,championship_probability:i===11?0:.24-i*.02}));
    const standings=views.map((t,i)=>({team_id:t.team_id,team_name:t.display_name,rank:i+1,wins:10-i%5,losses:3+i%5,ties:i===1?1:0,points_for:1900-i*25,points_against:1620+i*18,max_points_for:2200-i*18}));
    const seasons=[2027,2028,2029]; const pick_map={seasons,rounds:[1],complete_ownership:true,teams:views.map(t=>({team_id:t.team_id,team_name:t.display_name,owned:seasons.flatMap(season=>t.team_id==='b'&&season===2027?[]:[{season,round:1,owner_team_id:t.team_id,original_team_id:t.team_id},...(season===2027&&t.team_id==='a'?[{season,round:1,owner_team_id:'a',original_team_id:'b'}]:[])])}))};
    const slots=['QB','RB','WR','TE','FLEX','SUPERFLEX'];
    views.forEach((v,i)=>{v.players=[{player_id:'p'+i,full_name:['Lamar Jackson','Josh Allen','Justin Jefferson'][i%3]}];v.utility={roster_resilience:{bench_forecasted_count:Math.max(3,12-i),largest_single_player_lineup_drop:48+i*2.5,largest_single_player_lineup_drop_player_ids:['p'+i]}};});
    const currentPositionDepth={status:'ready',slot_order:slots,strengths:views.flatMap((v,i)=>slots.map((slot,j)=>({team_id:v.team_id,slot,status:'ready',league_rank:1+(i+2*j)%12,team_count:12,strength_index:136-5*((i+2*j)%12)})))};
    teams[3].expected_wins=teams[2].expected_wins;
    teams[4].expected_wins=teams[2].expected_wins-.16;
    Object.assign(fsfflLeagueStructureState,{views,currentPositionDepth,managedTeamId:'a',activeTab:'overview',pickYear:2027,atlas:{league_state_id:'s',publication_generation_id:'p',season:2027,as_of:'2027-01-12',last_completed_week:13,simulation:{status:'ready',teams},standings,pick_map}});
    fsfflLeagueStructureState.valueStatus='ready';
    fsfflLeagueStructureState.valueLenses={status:'ready',broad_market:{status:'ready'},fsffl_intrinsic:{status:'ready'},
      players:views.flatMap((v,i)=>['QB','RB','WR','TE'].map((position,j)=>({owner_team_id:v.team_id,player_id:'vp'+i+'-'+j,full_name:([['Lamar Jackson','Breece Hall','Justin Jefferson','Kyle Pitts'],['Josh Allen','Bijan Robinson','CeeDee Lamb','Brock Bowers'],['Joe Burrow','Jahmyr Gibbs','Ja’Marr Chase','Trey McBride']][i%3])[j],position,broad_market_percentile:.84-((i+j*2)%12)*.061,intrinsic_percentile:.89-((i*2+j)%12)*.067,percentile_gap:.05,fsffl_intrinsic:8200-i*320-j*400})))};
    fsfflLeagueStructureState.valueLenses.players.find(r=>r.player_id==='vp0-1').intrinsic_percentile=null;
    pick_map.rounds=[1,2,3]; for (const [i,team] of pick_map.teams.entries()) for(const year of seasons) for(const round of [2,3]) if((i+year+round)%4!==0) team.owned.push({season:year,round,owner_team_id:team.team_id,original_team_id:team.team_id});
    for(const t of pick_map.teams){t.owned=[];t.traded_away_original_picks=[];}
    const [a,b,c,d]=pick_map.teams;
    for(const origin of pick_map.teams)for(const year of seasons)for(const round of [1,2,3]){
      let owner=origin;
      if(year===2027){
        if(origin===a&&round===3)owner=c;
        if(origin===a&&round===2)owner=d;
        if(origin===d&&round===2)owner=a;
        if(origin===c&&round===3)owner=a;
        if(origin===b)owner=round===1?a:round===2?d:c;
      }
      const row={season:year,round,original_team_id:origin.team_id,original_team_name:origin.team_name,owner_team_id:owner.team_id,owner_team_name:owner.team_name,status:owner===origin?'original':'acquired'};
      owner.owned.push(row);
      if(owner!==origin)origin.traded_away_original_picks.push({...row,status:'traded_away'});
    }
    const retained=a.owned.find(row=>row.season===2027&&row.round===1&&row.original_team_id==='a');
    retained.projected_slot={expected_slot:6.0,median_slot:6,early_probability:.27,mid_probability:.45,late_probability:.28};
    retained.fsffl_intrinsic_pick_value={origin_aware_estimate:{distribution:{mean:123.4}}};
    const outgoing=a.traded_away_original_picks.find(row=>row.season===2027&&row.round===2);
    outgoing.projected_slot={expected_slot:7.2,median_slot:7,early_probability:.18,mid_probability:.52,late_probability:.30};
    outgoing.fsffl_intrinsic_pick_value={origin_aware_estimate:{distribution:{mean:86.2}}};
    for(const t of pick_map.teams){
      t.by_year=seasons.map(season=>{const rows=t.owned.filter(row=>row.season===season);return {season,total_picks:rows.length,round_counts:Object.fromEntries([1,2,3].map(round=>[round,rows.filter(row=>row.round===round).length]))};});
      t.total_owned_picks=t.owned.length;
    }
    const outlook={status:'ready',league_id:'l',league_state_id:'s',managed_team_id:'a',publication_generation_id:'p',as_of:'2027-01-12',teams:views.map((v,i)=>({team_id:v.team_id,current:{label:i<4?'Contender':'Playoff race',berth:teams[i].playoff_probability,title:teams[i].championship_probability,bye:teams[i].bye_probability,trials:50000},dynasty:{label:i<4?'Sustained Contender':'Retooling',provisional:false,years:[]},rights:6,firsts:3}))};
    const realFetch=window.fetch.bind(window);
    window.fetch=(url,...opts)=>String(url).startsWith('/api/franchise-profile?')?Promise.resolve({ok:true,json:()=>Promise.resolve(outlook)}):realFetch(url,...opts);
    renderLeagueComparison();
   });
   await page.addScriptTag({path:root+'/franchise_profile.js'});
   const capture=async name=>{
     await page.evaluate(()=>{document.activeElement?.blur();window.scrollTo({top:0,behavior:'instant'});});
     await page.evaluate(()=>new Promise(requestAnimationFrame));
     await page.locator('#generic-screen .panel').screenshot({path:'atlas-review-captures/'+build+'/'+name+'.png'});
   };
   await page.getByRole('button',{name:'Capital',exact:true}).click();
   const rows=page.locator('.capital-ledger [data-pick-team]');
   assert.equal(await rows.count(),12);
   assert.equal(await page.locator('[data-capital-year]').inputValue(),'2027');
   const noOverflow=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'No viewport overflow at '+width+'px');
   await noOverflow();
   if(width===390)await capture('capital');
   if(build==='current'){
      await rows.first().click();
      assert(await page.locator('.ed-capital-drawer').isVisible());
      if(width===390)await capture('capital-inspect');
   }else{
      const focus=page.locator('.atlas-capital-focus');
      const trail=focus.locator('tbody tr');
      assert.equal(await focus.locator('h3').textContent(),'Hurts So Good');
      assert.match(await focus.locator('.atlas-capital-source').textContent(),/2027-01-12/);
      assert.equal(await trail.count(),4);
      const clipped=await focus.evaluate(root=>[...root.querySelectorAll('th,td')].filter(cell=>cell.getBoundingClientRect().right>root.getBoundingClientRect().right||cell.scrollWidth>cell.clientWidth+1).map(cell=>cell.textContent));
      assert.deepEqual(clipped,[],width+'px ownership table clipping');
      const header=await focus.locator('thead th').allTextContents();
      assert.deepEqual(header,['Rd','Original','Current','Status']);
      assert(await focus.getByRole('columnheader',{name:'Original owner',exact:true}).isVisible());
      assert.equal(await trail.filter({hasText:'Acquired'}).count(),3);
      assert.equal(await trail.filter({hasText:'Retained'}).count(),1);
      assert.match(await trail.filter({hasText:'The Unreasonably Long Franchise Name'}).textContent(),/The Unreasonably Long Franchise Name.*Hurts So Good/);
      assert.equal(await page.locator('.ed-capital-drawer').count(),0);
      assert.equal(await rows.first().getAttribute('aria-pressed'),'true');
      const cue=page.locator('.atlas-capital-outgoing');
      const toggle=cue.locator('summary').first();
      const count=toggle.locator('.atlas-capital-outgoing-count');
      const outgoing=cue.locator('table');
      const estimates=page.locator('.atlas-capital-estimates');
      assert.equal(await cue.count(),1);
      assert.equal(await focus.locator('details').count(),0);
      assert.equal(await toggle.locator('span').first().textContent(),'Traded Away');
      assert.equal(await count.textContent(),'2 traded away');
      const titleBox=await toggle.locator('span').first().boundingBox(),countBox=await count.boundingBox();
      assert(countBox.x>titleBox.x&&countBox.y>=titleBox.y-3&&countBox.y<titleBox.y+titleBox.height,'Count is aligned beside the label');
      assert.equal(await cue.evaluate(e=>e.open),false);
      assert.equal(await outgoing.isVisible(),false);
      assert.equal(await estimates.evaluate(e=>e.open),false);
      if(width===390)await capture('outgoing-closed');
      await toggle.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      await toggle.click();
      assert.equal(await cue.evaluate(e=>e.open),true);
      assert.deepEqual(await outgoing.locator('thead th').allTextContents(),header);
      assert.equal(await outgoing.locator('tbody tr:visible').count(),2);
      assert.deepEqual(await outgoing.locator('tbody tr').nth(0).locator('th,td').allTextContents(),['2','Hurts So Good','Mocha Smev','Traded away']);
      assert.deepEqual(await outgoing.locator('tbody tr').nth(1).locator('th,td').allTextContents(),['3','Hurts So Good','Blitzers','Traded away']);
      assert.doesNotMatch(await cue.textContent(),/Expected slot|3-Year Intrinsic/);
      assert.doesNotMatch(await focus.textContent(),/Expected slot|3-Year Intrinsic/);
      assert.deepEqual(await outgoing.evaluate(t=>[...t.querySelectorAll('th,td')].filter(cell=>cell.getBoundingClientRect().right>t.getBoundingClientRect().right||cell.scrollWidth>cell.clientWidth+1).map(cell=>cell.textContent)),[]);
      await noOverflow();
      if(width===390)await capture('outgoing-open');
      await toggle.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      await toggle.click();
      assert.equal(await cue.evaluate(e=>e.open),false);
      const estToggle=estimates.getByText('Pick Value Estimates',{exact:true});
      await estToggle.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      await estToggle.click();
      assert.equal(await estimates.locator('li:visible').count(),2);
      assert.match(await estimates.locator('li').nth(0).textContent(),/Held.*Expected slot 6.0.*3-Year Intrinsic 123.4/);
      assert.match(await estimates.locator('li').nth(1).textContent(),/Traded away.*Expected slot 7.2.*3-Year Intrinsic 86.2/);
      assert.match(await estimates.textContent(),/not confirmed slots or ownership/);
      if(width===390){
        await capture('capital-estimates-full');
        await estimates.screenshot({path:'atlas-review-captures/'+build+'/capital-estimates.png'});
      }
      await estToggle.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      await estToggle.click();
      assert.equal(await page.locator('.atlas-capital-dock').evaluate(e=>getComputedStyle(e).position),'sticky');
      await page.evaluate(()=>window.scrollTo(0,600));
      let dock=await page.locator('.atlas-capital-dock').boundingBox();
      assert(dock&&dock.y>=0&&dock.y<220,'Sticky on '+width+' => '+JSON.stringify(dock));
      await page.locator('[data-capital-year]').dispatchEvent('pointerdown',{pointerType:'touch'});
      await page.locator('[data-capital-year]').selectOption('2028');
      assert(!(await page.locator('[data-capital-year]').evaluate(el=>el===document.activeElement)),'Touch selection must not refocus the native Capital picker');
      assert.equal(await page.locator('[data-capital-year]').inputValue(),'2028');
      assert.equal(await focus.locator('h3').textContent(),'Hurts So Good');
      assert.equal(await count.count(),0);
      assert.match(await estimates.textContent(),/2028 · Hurts So Good/);
      assert.match(await estimates.textContent(),/No pick value estimates/);
      await rows.nth(1).click();
      assert.equal(await focus.locator('h3').textContent(),'The Unreasonably Long Franchise Name');
      assert.equal(await page.locator('[data-capital-year]').inputValue(),'2028');
      assert.equal(await rows.nth(1).getAttribute('aria-pressed'),'true');
      assert.equal(await page.evaluate(()=>document.activeElement?.id),'atlas-capital-team');
      await noOverflow();
      await page.getByRole('button',{name:'Owners',exact:true}).click();
      await page.getByRole('button',{name:'Capital',exact:true}).click();
      assert.equal(await page.locator('[data-capital-year]').inputValue(),'2028');
      await page.locator('[data-capital-year]').selectOption('2027');
      await rows.nth(1).click();
      assert.match(await focus.textContent(),/No picks shown/);
      assert.equal(await count.textContent(),'3 traded away');
      await page.evaluate(()=>{fsfflLeagueStructureState.atlas.pick_map.complete_ownership=false;renderLeagueComparison()});
      assert.equal(await count.textContent(),'3 outgoing shown');
      await page.evaluate(()=>{
        const team=fsfflLeagueStructureState.atlas.pick_map.teams.find(t=>t.team_id==='b');
        delete team.traded_away_original_picks;renderLeagueComparison();
      });
      assert.equal(await count.count(),0);
      await noOverflow();
   }
   assert.deepEqual(errors,[]);
   console.log(build+' '+width+'px Capital verified');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
