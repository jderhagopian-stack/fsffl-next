const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const fixture="<!doctype html><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n<link rel=\"stylesheet\" href=\"app.css\"><link rel=\"stylesheet\" href=\"visual_primitives.css\"><link rel=\"stylesheet\" href=\"analytics_studio.css\"><link rel=\"stylesheet\" href=\"experience.css\"><link rel=\"stylesheet\" href=\"mobile_first.css\"><link rel=\"stylesheet\" href=\"consumer_edition.css\">\n<style>:root{--sport-display:Georgia;--line:#d6e2e2}body{margin:0;font-family:system-ui;background:#ecf0f3}main{margin:8px;max-width:720px} #check{display:none}</style>\n<script>window.fsfflStudioHistory={titles:{}};window.fsfflMobile={esc:v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('\"','&quot;'),fmt:(n,d)=>Number.isFinite(n)?n.toFixed(d):'—'}</script>\n<script src=\"consumer_edition.js\"></script><script src=\"analytics_studio.js\"></script><script src=\"my_team_dashboard.js\"></script>\n<main id=\"out\"></main><pre id=\"check\"></pre>\n<script>\ntry{\nconst raw=[\n ['1','Lamar Jackson','QB',331.2,true],['2','Quinshon Judkins','RB',207.3,true],['3','Rhamondre Stevenson','RB',193,true],\n ['4','Justin Jefferson','WR',224.1,true],['5','CeeDee Lamb','WR',248,true],['6','Drake London','WR',251,true],\n ['7','Kyle Pitts','TE',155,true],['8','DeVonta Smith','WR',223,true],['9','Dak Prescott','QB',318,true],\n ['10','Jonathon Brooks','RB',89,false,'IR'],['11','Tyrone Tracy Jr.','RB',112,false],['12','Elijah Arroyo','TE',null,false,'TAXI'],\n ['13','An unusually long player name with no truncation','WR',78,false]];\nconst players=raw.map(([id,full_name,position,season_fantasy_points_projection,projected_starter,roster_slot])=>({player_id:id,full_name,position,season_fantasy_points_projection,projected_starter,roster_slot,age_years:25,projected_lineup_slot:projected_starter?(id==='9'?'SUPERFLEX':position):null}));\nconst team={team_id:'team-1',display_name:'Sample Franchise',players};\nconst assert=(ok,label)=>{if(!ok)throw Error(label)};\nconst out=document.getElementById('out');\nfor(const lens of ['production','market','intrinsic','career'])for(const group of ['starters','bench','all'])for(const pos of ['','QB','RB','WR','TE']){\n Object.assign(fsfflMyTeamState,{franchiseRosterFilter:group,rosterPosition:pos,rosterLens:lens});\n out.innerHTML=franchiseTalentBoard(team,false);\n const expected=players.filter(p=>(!pos||p.position===pos)&&(group==='all'||p.projected_starter===(group==='starters')));\n assert(out.querySelectorAll('.nx-lineup').length===1 && !out.querySelector('.ed-field-room'),'legacy '+group);\n assert([...out.querySelectorAll('.nx-lineup-grid button')].map(x=>x.dataset.playerIntelligenceId).sort().join()===expected.map(p=>p.player_id).sort().join(),'membership '+group+pos);\n assert(out.scrollWidth<=out.clientWidth,'overflow '+group+pos);\n assert(out.querySelectorAll('button[data-pi-owner-team-id=\"team-1\"]').length===expected.length,'profile ownership');\n if(!expected.length)assert(out.textContent.includes('No players in this group.'),'empty state');\n}\nout.innerHTML='<div class=\"nx-anatomy-layout\">'+window.fsfflFranchiseAnatomy(team,{inFranchise:true})+window.fsfflStudioFranchise(team,{inFranchise:true})+'</div>';\nout.querySelectorAll('.nx-anatomy-evidence details summary').forEach(el=>el.click());\nconst depth=out.querySelector('.nx-depth-ledger'), starter=out.querySelector('.nx-starter-ledger');\nassert(depth.rows.length===5 && starter.rows.length===10,'evidence rows');\nassert([...starter.querySelectorAll('tbody td:last-child')].every(x=>x.textContent.endsWith('%')),'percentage');\nassert(starter.querySelector('tbody button').dataset.playerIntelligenceId==='1','sort by points');\nassert(!out.querySelector('.nx-anatomy-evidence .studio-table'),'nested scroll wrapper');\nfor(const el of [out,depth,starter])assert(el.scrollWidth<=el.clientWidth,'drilldown overflows');\nassert(out.querySelectorAll('.nx-anatomy-evidence details[open]').length===2,'open drilldowns');\nassert(getComputedStyle(starter.querySelector('button')).display==='grid','new contribution CSS');\nassert(getComputedStyle(depth).tableLayout==='fixed','new depth CSS');\ndocument.getElementById('check').textContent='PASSED '+innerWidth;\n}catch(e){document.getElementById('check').textContent='FAILED '+e.stack}\n</script>\n";
(async()=>{
 fs.mkdirSync('experience-captures',{recursive:true});
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
  for(const width of [320,390,430]){
   const page=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2});
   const faults=[];page.on('pageerror',e=>faults.push(e.message));
   await page.route('https://fixture.invalid/**',async route=>{
    const u=new URL(route.request().url()),name=path.basename(u.pathname);
    if(name==='proof.html')return route.fulfill({contentType:'text/html',body:fixture.replace("const team={team_id:", "const team=window.testTeam={team_id:")});
    if(!/^[a-z_]+\.(css|js)$/.test(name))return route.abort();
    await route.fulfill({path:path.join('src/fsffl/product/static',name),contentType:name.endsWith('.css')?'text/css':'application/javascript'});
   });
   await page.goto('https://fixture.invalid/proof.html?experience=2');
   assert.equal(await page.locator('#check').textContent(),'PASSED '+width);
   assert.deepEqual(faults,[]);
   assert(await page.locator('.nx-evidence-table').evaluateAll(tables=>tables.every(t=>{
     const limit=t.closest('.nx-anatomy-evidence').getBoundingClientRect().right;
     return t.getBoundingClientRect().right<=limit&&[...t.querySelectorAll('th,td')].every(c=>c.getBoundingClientRect().right<=limit);
   })),'all evidence cells fit inside the drill-down card');
   await page.evaluate(()=>{Object.assign(fsfflMyTeamState,{franchiseRosterFilter:'bench',rosterPosition:'',rosterLens:'production'});document.querySelector('#out').insertAdjacentHTML('beforeend',franchiseTalentBoard(testTeam,false));});
   for(const [selector,expected] of [['.nx-lineup header h3','rgb(244, 249, 247)'],['.nx-lineup-room h4','rgb(192, 229, 215)']]){
     assert.equal(await page.locator(selector).first().evaluate(e=>getComputedStyle(e).color),expected,'label contrast');
   }

   if(width===390){
    await page.locator('.nx-anatomy-evidence').screenshot({path:'experience-captures/anatomy-drilldowns.png'});
    await page.evaluate(()=>{Object.assign(fsfflMyTeamState,{franchiseRosterFilter:'bench',rosterPosition:'',rosterLens:'production'});document.querySelector('#out').innerHTML=franchiseTalentBoard(testTeam,false)});
    await page.locator('.ed-depth-chart').screenshot({path:'experience-captures/bench-depth.png'});
   }
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
