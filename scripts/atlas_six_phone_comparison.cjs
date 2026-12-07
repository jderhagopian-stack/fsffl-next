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
   for(const f of ['app.css','visual_primitives.css','experience.css','mobile_first.css','consumer_edition.css','franchise_profile.css','league_atlas.css'])await page.addStyleTag({path:root+'/'+f});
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
   const rows=page.locator('.ed-race-standings tbody tr');
   assert.equal(await rows.count(),12);
   assert.deepEqual(await rows.nth(1).locator('td').allTextContents(),['2','9-4-1','—','22%']);
   assert.equal(await rows.nth(2).locator('td').nth(2).textContent(),'<0.1%');
   const brokenCells=await page.locator('.ed-race-standings').evaluate(t=>[...t.querySelectorAll('th,td')].filter(c=>c.scrollWidth>c.clientWidth+1||c.getBoundingClientRect().right>innerWidth).map(c=>[c.textContent,c.scrollWidth,c.clientWidth,c.getBoundingClientRect().right]));
   assert.deepEqual(brokenCells,[],width+'px compact standings '+JSON.stringify(brokenCells));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(width===390)await capture('race');
   await rows.nth(1).getByRole('button').click();
   assert.equal(await page.locator('.atlas-season-focus h3').textContent(),'The Unreasonably Long Franchise Name');
   await page.locator('[data-race-view]').selectOption('points_for');
   assert.equal(await page.locator('.ed-race-line').count(),12);
   await page.locator('[data-race-view]').selectOption('standings');
   assert.equal(await rows.count(),12);
   await page.getByText('Standings & evidence',{exact:true}).click();
   await page.getByText('Full standings and season metrics',{exact:true}).click();
   assert.equal(await page.locator('.atlas-expanded-standings article:visible').count(),12);
   const overflow=await page.evaluate(()=>[document.documentElement,...document.querySelectorAll('.atlas-race-evidence,.atlas-race-evidence details[open],.atlas-expanded-standings,.atlas-expanded-standings article')].map(e=>[e.className,e.scrollWidth,e.clientWidth]).filter(([,scroll,client])=>scroll>client+1));
   assert.deepEqual(overflow,[],width+'px expanded standings '+JSON.stringify(overflow));
   assert(await page.locator('.atlas-expanded-standings article').evaluateAll(nodes=>nodes.every(n=>n.getBoundingClientRect().right<=innerWidth)));
   if(width===390)await capture('expanded-standings');
   await page.getByRole('button',{name:'Map',exact:true}).click();
   assert(await page.getByText('2027 / 2028 / 2029',{exact:true}).isVisible());
   assert.equal(await page.locator('[data-map-mode] option:checked').textContent(),'First-Round Picks');
   assert.equal(await page.locator('.club-plot text').filter({hasText:/^First-Round Picks$/}).textContent(),'First-Round Picks');
   assert.equal(await page.locator('.club-map > .mf-stats dt, .atlas-map-focus > .mf-stats dt').filter({hasText:/^First-Round Picks$/}).count(),1);
   const field=await page.locator('.atlas-map-field').boundingBox();
   const plot=await page.locator('.club-plot').boundingBox();
   assert(field.width>=width*.76 && field.height>=width*.57 && plot.x>=0 && plot.x+plot.width<=width,JSON.stringify({width,field,plot}));
   assert.match(await page.locator('.league-evidence-detail').textContent(),/Picks the team owns in the displayed draft classes/);
   assert.doesNotMatch(await page.locator('.club-map').textContent(),/confirmed first-round rights/i);
   assert.equal(await page.evaluate(()=>laLandscapeRows('capital').measures.find(row=>row.id==='a').x),4);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.locator('.atlas-map-focus fsffl-franchise-profile:not([hidden])').waitFor();
   if(build==='revised')assert.match(await page.locator('.atlas-map-focus').textContent(),/This seasonContenderDynasty outlookSustained Contender/);
   if(width===390)await capture('map');
   await page.locator('[data-map-group="c"] circle.hit').evaluate(e=>{
     const svg=e.ownerSVGElement,p=svg.createSVGPoint();
     p.x=Number(e.getAttribute('cx'));p.y=Number(e.getAttribute('cy'));
     const at=p.matrixTransform(svg.getScreenCTM());
     e.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:at.x,clientY:at.y}));
   });
   assert.equal(await page.locator('.atlas-map-group-chooser button').count(),2);
   await page.locator('.atlas-map-group-chooser [data-map-team="d"]').click();
   assert.equal(await page.locator('.atlas-map-focus h4').textContent(),'Mocha Smev');
   await page.locator('[data-map-club]').selectOption('e');
   assert.equal(await page.locator('.atlas-map-focus h4').textContent(),'Hungry Dawgs');
   await page.locator('[data-map-club]').selectOption('c');
   assert.equal(await page.locator('.atlas-map-focus h4').textContent(),'Blitzers');
   await page.locator('[data-map-wins]').selectOption('actual');
   await page.locator('[data-map-mode]').selectOption('maxpf');
   assert.equal(await page.locator('.club-map > .mf-stats dt, .atlas-map-focus > .mf-stats dt').filter({hasText:/^Max PF$/}).count(),1);
   if(width===390)await capture('map-wins-maxpf');
   await page.evaluate(()=>{
     const teams=fsfflLeagueStructureState.atlas.simulation.teams;
     for(const k of ['playoff_probability','bye_probability','championship_probability']){
       teams[2][k]=.0002; teams[3][k]=.9998; teams[4][k]=1; teams[5][k]=0;
     }
   });
   for(const mode of ['playoffs','bye','title']){
     await page.locator('[data-map-mode]').selectOption(mode);
     assert.deepEqual(await page.locator('.club-plot text[y="249"]').allTextContents(),['0%','50%','100%']);
     const data=page.locator('.atlas-plot-table tbody tr');
     for(const [name,odds] of [['Blitzers','<0.1%'],['Mocha Smev','>99.9%'],['Hungry Dawgs','100%'],['Bing Bong','0%']])
       assert.equal(await data.filter({hasText:name}).locator('td').last().textContent(),odds);
     assert.equal(await page.locator('.club-map > .mf-stats dt, .atlas-map-focus > .mf-stats dt').filter({hasText:/^Playoffs$/}).count(),mode==='playoffs'?0:1);
     assert.equal(await page.locator('.club-map > .mf-stats dd, .atlas-map-focus > .mf-stats dd').nth(1).textContent(),'<0.1%');
     const px=async id=>Number(await page.locator('[data-map-team="'+id+'"] circle').first().getAttribute('cx'));
     assert(await px('c')>await px('f')&&await px('d')<await px('e'));
   }
   assert.match(await page.locator('.league-evidence-detail').textContent(),/bench and taxi players count/);
   await page.getByRole('button',{name:'Positions',exact:true}).click();
   assert.equal(await page.locator('.league-edge-map button').count(),72);
   assert.equal(await page.locator('.atlas-depth-team').count(),12);
   assert.equal(await page.locator('.atlas-heat-key li').count(),5);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(build==='revised'){
     const heat=await page.locator('.league-edge-map').evaluate(e=>({width:e.clientWidth,span:e.scrollWidth}));
     assert(heat.span<=heat.width+2,JSON.stringify({width,heat}));
   }
   if(width===390)await capture('positions');
   await page.getByRole('button',{name:'Values',exact:true}).click();
   assert(await page.getByText('Lamar Jackson',{exact:false}).count()>0);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(build==='revised')assert.notEqual(await page.locator('[data-atlas-value-player]').inputValue(),'vp0-1');
   if(width===390)await capture('values');
   await page.getByRole('button',{name:'Capital',exact:true}).click();
   assert.equal(await page.locator('.capital-ledger [data-pick-team="a"] strong').textContent(),'4');
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(width===390)await capture('capital');
   if(build==='revised'){
     await page.locator('[data-capital-year]').selectOption('2029');
     await page.locator('.capital-ledger [data-pick-team="a"]').click();
     assert.match(await page.locator('.ed-right-season[open] summary').textContent(),/^2029 draft/);
     await page.locator('[data-atlas-close]').click();
   }
   await page.getByRole('button',{name:'Owners',exact:true}).click();
   assert(await page.getByText('Hurts So Good',{exact:false}).count()>0);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(width===390)await capture('owners');
   assert.deepEqual(errors,[]);
   console.log('Passed',width,'px');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
