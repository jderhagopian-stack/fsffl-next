const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root=process.env.STATIC_ROOT||'src/fsffl/product/static', build=process.env.AUDIT_BUILD||'revised';
const css=[...fs.readFileSync(root+'/index.html','utf8').matchAll(/href="\/static\/([^"?]+\.css)[^"]*"/g)].map(m=>m[1]);
const shared=async nav=>{const q=await nav.evaluate(n=>{const s=getComputedStyle(n),a=[...n.querySelectorAll('button:is(.active,[aria-selected=true],[aria-pressed=true])')],c=a[0]&&getComputedStyle(a[0]);return [n.previousElementSibling?.matches('.ed-mast'),s.borderTopWidth,s.borderTopLeftRadius,a.length,c?.backgroundColor,c?.color,c?.borderBottomColor,c?.boxShadow?.includes('rgb(24, 116, 173)'),n.scrollWidth<=n.clientWidth+1,[...n.querySelectorAll('button:not([hidden])')].every(b=>b.getBoundingClientRect().height>=44)]});assert.deepEqual(q,[true,'1px','8px',1,'rgb(230, 242, 237)','rgb(7, 88, 68)','rgb(17, 115, 90)',true,true,true]);};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try {
 fs.mkdirSync('interface-audit/'+build,{recursive:true});
 for(const width of [320,390,1280]){
  const page=await browser.newPage({viewport:{width,height:844},isMobile:width<620,hasTouch:width<620,deviceScaleFactor:2});
  page.setDefaultTimeout(7000);
  const faults=[];page.on('pageerror',e=>faults.push(e.message));
  await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main id="generic-screen" class="main-panel"><article class="panel"></article></main></body></html>');
  for(const f of [...css,'league_atlas.css'])await page.addStyleTag({path:root+'/'+f});
  await page.evaluate(()=>{
   window.fsfflStudioEnabled=true;
   window.state={route:'opportunities',context:{season:2026,league_name:'Sample league',league_id:'l',team_id:'a',state_id:'s',user_id:'u',publication_generation_id:'g'}};
   const raw=['Avery West','Morgan Lane','Casey Quarterback','Drew Tight End','Five Free Agent'].map((full_name,i)=>({player_id:'p'+i,full_name,position:['QB','QB','QB','TE','WR'][i],nfl_team:'BUF',age_years:24+i,owner_team_id:i===4?null:(i%2?'b':'a'),owner_team_name:i===4?null:(i%2?'The Unreasonably Long Franchise Name with Trophies 🏆🏆':'Home Team'),roster_status:i===4?'available':'rostered',season_fantasy_points_projection:190+i*20,broad_market_value_index:5300+i*300,intrinsic_value_index:5800+i*400,broad_market_percentile:.75+i*.03,intrinsic_percentile:.69+i*.04}));
   window.api=async path=>{
    if(path.startsWith('/api/league/value-lenses'))return{league_state_id:'s',publication_generation_id:'g',status:'ready',players:raw};
    if(path==='/api/league/team-views')return{league_state_id:'s',publication_generation_id:'g',team_views:[]};
    const person=path.match(/^\/api\/player-intelligence\/(p\d)(\/history)?$/);
    if(person){const player=raw.find(v=>v.player_id===person[1]);if(person[2])return {status:'ready',league_state_id:'s',publication_generation_id:'g',player_id:player.player_id,seasons:(person[1]==='p0'?[197,231,256]:[156,183,187]).map((fantasy_points,i)=>({season:2023+i,fantasy_points}))};
      return {league_state_id:'s',publication_generation_id:'g',player,forecast:{future_freshness:{status:'current'},rows:(person[1]==='p0'?[259,268,244]:[199,211,219]).map((fantasy_points,i)=>({target_season:2026+i,year_index:i+1,fantasy_points,uncertainty:{p10:fantasy_points-80,p25:fantasy_points-53,p50:i===2?null:fantasy_points+10,p75:fantasy_points+57,p90:fantasy_points+78}}))}};
    }
    if(path==='/api/trade-center/browser')return {state_id:'s',focal_team:{team_id:'a',assets:[{asset_ref:'player:p0',label:raw[0].full_name,type:'player'}]},counterparties:[{team_id:'b',display_name:raw[1].owner_team_name,assets:[{asset_ref:'player:p1',label:raw[1].full_name,type:'player'}]}]};
    throw Error('Fixture has no '+path);
   };
  });
  for(const f of ['mobile_first.js','consumer_edition.js','visual_comparisons.js','studio_library.js','north_star_market.js','strategic_explore.js'])await page.addScriptTag({path:root+'/'+f});
  const cap=async (n,loc)=>{if(width!==390)return;await loc.screenshot({path:'interface-audit/'+build+'/'+n+'.png'});};
  const viewport=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1);
  const fit=async loc=>loc.evaluate(e=>{const q=e.getBoundingClientRect();return {w:q.width,scroll:e.scrollWidth,client:e.clientWidth,right:q.right,in:innerWidth};});
  const contained=async loc=>{const d=await fit(loc);assert(d.right<=d.in+1&&d.scroll<=d.client+1,JSON.stringify({width,d}));};
  await page.addScriptTag({path:root+'/player_intelligence.js'});
  await page.evaluate(()=>window.fsfflMarketNorthStar.bootReadOnly('player_board'));
  await page.getByRole('button',{name:'Compare',exact:true}).click();
  await page.locator('[data-mf-compare="0"]').selectOption('p0');
  await page.locator('[data-mf-compare="1"]').selectOption('p1');
  await page.getByRole('button',{name:'Compare annual points'}).click();
  const production=page.locator('.ed-production');
  await production.locator('svg').waitFor();
  const mode=production.locator('.ed-line-choice select').first();
  assert.equal(await mode.inputValue(),'Forecast median');
  assert.equal(await production.locator('[data-ed-year] option[value="2028"]').count(),0);
  assert(!(await production.locator('[data-ed-year] option').allTextContents()).includes('2028'));
  await production.locator('[data-ed-year]').selectOption('2027');
  assert.match(await production.locator('.ed-pair-season').textContent(),/278\.0 pts/);
  await mode.selectOption('Forecast expected');
  assert((await production.locator('[data-ed-year] option').allTextContents()).includes('2028'));
  await production.locator('[data-ed-year]').selectOption('2027');
  assert.match(await production.textContent(),/268/);
  const compareStroke=await production.locator('path.future').first().evaluate(el=>getComputedStyle(el).strokeDasharray);
  assert.notEqual(compareStroke,'none');
  await cap('01-Players Compare',production);
  await page.evaluate(()=>window.fsfflPlayerIntelligence.open('p0'));
  const profile=page.locator('.pi-trajectory-section:visible').first();
  await profile.locator('.pi-actual-line').waitFor();
  await profile.locator('.pi-expected-line').waitFor();
  await profile.locator('.pi-inspect-season select').selectOption({label:'2027 · Forecast · 268.0 pts'});
  async function verifyProfile(view){
    const style=async sel=>view.locator(sel).first().evaluate(el=>getComputedStyle(el).strokeDasharray);
    assert.equal(await style('.pi-actual-line'),'none');
    assert.equal(await style('.pi-expected-line'),compareStroke);
    assert.notEqual(await style('.pi-median-line'),compareStroke);
    assert.notEqual(await style('.pi-median-line'),'none');
    assert.equal(await view.locator('.pi-iqr-band').count(),1);
    assert.equal(await view.locator('.pi-outer-band').count(),1);
    await view.locator('.pi-inspect-season select').selectOption({label:'2027 · Forecast · 268.0 pts'});
    assert.match(await view.locator('.ed-season-readout').textContent(),/Expected 268\.0 pts · Median 278\.0 pts · Middle 50% 215\.0–325\.0 pts · P10–P90 188\.0–346\.0 pts/);
    for(const k of ['expected','median'])assert.match(await view.locator('.pi-chart-key i.'+k+'-line').evaluate(el=>getComputedStyle(el).backgroundImage),/repeating-linear-gradient/);
  }
  await verifyProfile(profile);
  await cap('02-Player Profile revised',profile);
  await page.locator('[data-pi-tab="career"]').click();
  await verifyProfile(page.locator('.pi-career-hero:visible'));

  assert.deepEqual(faults,[]);
  console.log('Current rendering checked',width);
  await page.close();
 }
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
