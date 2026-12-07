const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root='src/fsffl/product/static';
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
  fs.mkdirSync('atlas-review-captures',{recursive:true});
  for(const width of [320,390,430]){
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
    const standings=views.map((t,i)=>({team_id:t.team_id,team_name:t.display_name,rank:i+1,wins:10-i%5,losses:3+i%5,ties:i===1?1:0,points_for:1900-i*25}));
    const seasons=[2027,2028,2029]; const pick_map={seasons,rounds:[1],complete_ownership:true,teams:views.map(t=>({team_id:t.team_id,team_name:t.display_name,owned:seasons.flatMap(season=>t.team_id==='b'&&season===2027?[]:[{season,round:1,owner_team_id:t.team_id,original_team_id:t.team_id},...(season===2027&&t.team_id==='a'?[{season,round:1,owner_team_id:'a',original_team_id:'b'}]:[])])}))};
    Object.assign(fsfflLeagueStructureState,{views,managedTeamId:'a',activeTab:'overview',pickYear:2027,atlas:{league_state_id:'s',publication_generation_id:'p',season:2027,as_of:'2027-01-12',last_completed_week:13,simulation:{status:'ready',teams},standings,pick_map}});
    renderLeagueComparison();
   });
   const rows=page.locator('.ed-race-standings tbody tr');
   assert.equal(await rows.count(),12);
   assert.deepEqual(await rows.nth(1).locator('td').allTextContents(),['2','9-4-1','—','22%']);
   assert.equal(await rows.nth(2).locator('td').nth(2).textContent(),'<0.1%');
   assert(await page.locator('.ed-race-standings').evaluate(t=>[...t.querySelectorAll('th,td')].every(c=>c.scrollWidth<=c.clientWidth+1&&c.getBoundingClientRect().right<=innerWidth)));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(width===390)await page.locator('#generic-screen .panel').screenshot({path:'atlas-review-captures/race.png'});
   await rows.nth(1).getByRole('button').click();
   assert.equal(await page.locator('.atlas-season-focus h3').textContent(),'The Unreasonably Long Franchise Name');
   await page.getByRole('button',{name:'Scoring',exact:true}).click();
   assert.equal(await page.locator('.ed-race-line').count(),12);
   await page.getByRole('button',{name:'Standings',exact:true}).click();
   assert.equal(await rows.count(),12);
   await page.getByRole('button',{name:'Map',exact:true}).click();
   assert(await page.getByText('2027 / 2028 / 2029',{exact:true}).isVisible());
   assert.equal(await page.locator('[data-map-mode] option:checked').textContent(),'First-Round Picks');
   assert.equal(await page.locator('.club-plot text').last().textContent(),'First-Round Picks');
   assert.equal(await page.locator('.club-map dt').filter({hasText:/^First-Round Picks$/}).count(),1);
   assert.match(await page.locator('.club-map').textContent(),/Counts picks each franchise owns, regardless of projected slot/);
   assert.doesNotMatch(await page.locator('.club-map').textContent(),/confirmed first-round rights/i);
   assert.equal(await page.evaluate(()=>laLandscapeRows('capital').measures.find(row=>row.id==='a').x),4);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(width===390)await page.locator('#generic-screen .panel').screenshot({path:'atlas-review-captures/map.png'});
   await page.getByRole('button',{name:'Capital',exact:true}).click();
   assert.equal(await page.locator('.capital-ledger [data-pick-team="a"] strong').textContent(),'2');
   assert.deepEqual(errors,[]);
   console.log('Passed',width,'px');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
