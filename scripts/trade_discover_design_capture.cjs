const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

const away = {team_id:'away', display_name:'Harbor Hawks', assets:[
  {asset_ref:'player:lane',player_id:'lane',age_years:24,asset_kind:'player',detail:'WR',label:'Morgan Lane'},
  {asset_ref:'player:north',player_id:'north',age_years:29,asset_kind:'player',detail:'WR',label:'Casey North'},
  {asset_ref:'pick:2028-2',pick_id:'2028-2',asset_kind:'pick',label:'2028 Second'}]};
const fixture={state_id:'state',focal_team:{team_id:'home',assets:[
  {asset_ref:'player:west',player_id:'west',asset_kind:'player',detail:'QB',label:'Avery West'},
  {asset_ref:'player:rivers',player_id:'rivers',asset_kind:'player',detail:'RB',label:'Cal Rivers'},
  {asset_ref:'player:eli',player_id:'eli',asset_kind:'player',detail:'WR',label:'Eli Sanders'}
]},counterparties:[away]};
const contribution=(a,b)=>({roster_adjusted:{side_a:{team_id:'home',status:'complete',roster_adjusted_intrinsic_delta:a},
  side_b:{team_id:'away',status:'complete',cut_player_ids:['north'],roster_adjusted_intrinsic_delta:b}}});
const screened={point_id:'first',evaluation_kind:'screened',evidence_status:'pre_simulation_screened',focal_team_id:'home',counterparty_team_id:'away',
  send:fixture.focal_team.assets.slice(0,2),receive:[away.assets[0]],display_context:{group:'preliminary_fit'},shortlist_quality:{status:'shortlist',rank:1},
  preliminary_decision_screen:{current_points_basis:'remaining_regular_season_weekly_mean',focal:{starter_points_delta:1.9},counterparty:{starter_points_delta:0.4}},
  roster_adjusted_market_net:{side_b:{required_cut_count:1,status:'complete',roster_adjusted_market_delta:-4}},
  horizon_asset_economics:{three_year:contribution(-33,17),career:contribution(-58,37)},trade_center_request:{search_instructions:null}};
const discoverResponse={league_state_id:'state',focal_team_id:'home',publication_generation_id:'pub',
  candidate_packages:[screened],
  search_progress:{total_screened:8,shortlisted_choice_count:1,stop_reason:'shortlist_ready'}};

async function captureDiscover(page,{staticRoot,outdir='.',width=390,writeImages=true}={}) {
  const errors=[];
  const requests=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.setViewportSize({width,height:844});
  await page.route('https://fsffl-review.invalid/**',async route=>{
    const url=new URL(route.request().url());
    if(url.pathname==='/api/trade-center/browser')return route.fulfill({json:fixture});
    if(url.pathname==='/api/opportunities/strategic-discover'){requests.push(route.request().postDataJSON());return route.fulfill({json:discoverResponse});}
    if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:`<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body class="fsffl-experience"><main id="generic-screen" style="margin:0 auto;padding:12px;max-width:1180px">
      <div id="review-mast"></div><div id="market-ns-body" style="margin-top:10px"></div></main></body></html>`});
    return route.fallback();
  });
  await page.goto('https://fsffl-review.invalid/');
  const styles=Array.from(fs.readFileSync(path.join(staticRoot,'index.html'),'utf8').matchAll(/\/static\/([^?"\s]+\.css)/g),m=>m[1]);
  for(const f of [...new Set(styles)]){
    const filename=path.join(staticRoot,f);
    if(fs.existsSync(filename))await page.addStyleTag({path:filename});
  }
  await page.evaluate(()=>{
    window.state={route:'opportunities',context:{league_id:'league',team_id:'home',state_id:'state',publication_generation_id:'pub'}};
    window.fsfflStudioEnabled=true;
    window.fsfflMarketNorthStar={activeTab:()=> 'for_you'};
    window.api=async (u,options)=>{const res=await fetch(u,options);if(!res.ok)throw new Error(res.statusText);return res.json();};
    window.fsfflOpenOpportunityInTradeCenter=p=>{window.reviewHandoff=p;};
  });
  for(const f of ['mobile_first.js','consumer_edition.js','strategic_explore.js'])
    await page.addScriptTag({path:path.join(staticRoot,f)});
  await page.evaluate(()=>{
    document.getElementById('review-mast').innerHTML=window.fsfflEdition.masthead({section:'Transaction Desk',title:'Trade workspace',context:'FSFFL Dynasty · Sample review'})+window.fsfflEdition.tradeNavigation('discover');
    window.fsfflStrategicExplore.render(document.getElementById('market-ns-body'),{});
  });
  await page.locator('[data-ed-partner] option[value="away"]').waitFor({state:'attached'});
  await page.getByRole('button',{name:'Refine search'}).click();
  await page.getByText('26 & under',{exact:true}).click();
  await page.getByLabel('Player position').selectOption('WR');
  if(writeImages)await page.screenshot({path:path.join(outdir,'discover-filter-sheet.png')});
  await page.getByRole('button',{name:'Apply filters'}).click();
  await page.getByText('Active: WR · 26 & under').waitFor();
  await page.getByRole('button',{name:'Find opportunities'}).click();
  await page.getByRole('button',{name:'Review in Build'}).waitFor();
  const impact=page.locator('.nx-discover-impact');
  await page.getByRole('heading',{name:'Harbor Hawks',exact:true}).waitFor({state:'visible'});
  assert.match(await impact.innerText(),/3-Year Intrinsic/);
  assert.match(await impact.innerText(),/Career Intrinsic/);
  assert.match(await impact.innerText(),/\+17\.0/);
  await page.getByText('Harbor Hawks: 1 required cut · Casey North.').waitFor();
  const excess=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
  assert.ok(excess<=0,'Discover overflow '+excess+'px at '+width+'px');
  assert.deepEqual(requests.at(-1),{max_candidates:80,evaluation_budget:8,target_position:'WR',target_asset_kinds:['player'],target_player_max_age:26});
  const measures=await page.evaluate(()=>{const rect=s=>document.querySelector(s).getBoundingClientRect();return {
    firstOfferTop:Math.round(rect('.nx-discover-card').top),firstOfferBottom:Math.round(rect('.nx-discover-card').bottom),
    effectsTop:Math.round(rect('.nx-discover-impact').top),searchHeight:Math.round(rect('.nx-discover-search').height),
    searchButtonHeight:Math.round(rect('[data-se-run]').height),refineHeight:Math.round(rect('[data-nx-refine]').height),
    reviewButtonHeight:Math.round(rect('[data-se-evaluate]').height)
  }});
  if(process.env.REVIEW_DENSE==='1')assert(measures.searchButtonHeight>=44 && measures.refineHeight>=44 && measures.reviewButtonHeight>=44, JSON.stringify(measures));
  fs.writeFileSync(path.join(outdir,'Discover-'+width+'.json'),JSON.stringify(measures));
  if(writeImages)await page.screenshot({path:path.join(outdir,'discover-results.png'),fullPage:true});
  await page.getByRole('button',{name:'Review in Build'}).click();
  assert.equal(await page.evaluate(()=>window.reviewHandoff?.counterparty_name),'Harbor Hawks');
  assert.deepEqual(errors,[]);
}
module.exports={captureDiscover};

if(require.main===module)(async()=>{
  const {chromium}=require('/tmp/next-browser/node_modules/playwright');
  const [staticRoot,outdir='.']=process.argv.slice(2);
  if(!staticRoot)throw Error('Usage: node capture-discover.cjs <src/fsffl/product/static> [outdir]');
  fs.mkdirSync(outdir,{recursive:true});
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,headless:true,args:['--no-sandbox']});
  try{for(const width of [320,390,430]){const page=await browser.newPage({isMobile:true,hasTouch:true,deviceScaleFactor:2});await captureDiscover(page,{staticRoot,outdir,width,writeImages:width===390});await page.close();}}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
