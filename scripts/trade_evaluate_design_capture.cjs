const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const root=process.env.REVIEW_STATIC||'src/fsffl/product/static';
const capture=process.env.REVIEW_OUT||'trade-design-captures';
const league={a:{label:'Hurts So Good',base:[.182,.825,9.8,1652,1365],after:[.203,.837,10.1,1634,1354]},b:{label:'Harbor Hawks',base:[.096,.534,7.6,1428,1260],after:[.1,.541,7.7,1442,1277]}};
const keys=['championship_probability','playoff_probability','expected_wins'];
const assets={a:[{label:'Avery West · QB',player_id:'p1',asset_ref:'player:p1'},{label:'Cal Rivers · RB',player_id:'p3',asset_ref:'player:p3'}],b:[{label:'Morgan Lane · WR',player_id:'p2',asset_ref:'player:p2'},{label:'Casey North · WR',player_id:'p4',asset_ref:'player:p4'}]};
const ledger=(id,received,sent,net,cut)=>({ledger:{status:'complete',received_mean:received,sent_mean:sent,mean_delta:received-sent,scale:{scale_id:'fixture',version:1}},adj:{team_id:id,status:'complete',roster_adjusted_intrinsic_delta:net,mandatory_cut_intrinsic_cost:cut,raw_trade_intrinsic_delta:received-sent,cut_player_ids:cut?['p4']:[],scale:{scale_id:'fixture',version:1}}});
const horizon=(a,b)=>({side_a:a.ledger,side_b:b.ledger,roster_adjusted:{side_a:a.adj,side_b:b.adj}});
const result={
 focal_team_id:'a',counterparty_team_id:'b',state_id_before:'s',state_id_after:'legal',
 disposition:{action:'review'},scenario_simulation_count:50000,negotiation:{shape:'review'},
 scenario_computation:{authoritative:true},availability:{competitive_outcomes:true},
 simulation_counterfactual_deltas:[1,2].map(()=>({regular_season_common_worlds:true,postseason_common_worlds:true})),
 competitive_snapshots_by_team:Object.fromEntries(Object.entries(league).map(([id,t])=>[id,{baseline:Object.fromEntries(keys.map((k,i)=>[k,t.base[i]])),scenario:Object.fromEntries(keys.map((k,i)=>[k,t.after[i]]))}])),
 trade_annual_lineups:Object.fromEntries(Object.entries(league).map(([id,t])=>[id,[3,4].map((j,i)=>({year:2027+i,before:t.base[j],after:t.after[j],delta:t.after[j]-t.base[j]}))])),
 horizon_asset_economics:{source:{league_state_id:'s'},side_a_team_id:'a',side_b_team_id:'b',three_year:horizon(ledger('a',192,225,-33,0),ledger('b',225,192,17,16)),career:horizon(ledger('a',403,461,-58,0),ledger('b',461,403,37,21))},
 roster_legality:[{team_id:'a',status:'not_required',required_cut_count:0,cuts:[],roster_limit:18,active_roster_before_resolution:17},{team_id:'b',status:'resolved',required_cut_count:1,cuts:[{player_id:'p4'}],roster_limit:18,active_roster_before_resolution:19}],
 trade_cut_names:{p4:'Casey North'},
 positional_context:[
  {team_id:'a',source_state_id:'s',after_state_id:'legal',status:'complete',positions:[{position:'WR',expected_points_delta:12,incoming_player_ids:['p2'],after_starter_ids:['p2']},{position:'QB',expected_points_delta:-7,outgoing_starter_ids:['p1']}]},
  {team_id:'b',source_state_id:'s',after_state_id:'legal',status:'complete',positions:[{position:'QB',expected_points_delta:7,incoming_player_ids:['p1'],after_starter_ids:['p1']},{position:'WR',expected_points_delta:-12,outgoing_starter_ids:['p2']}]}
 ]
};
(async()=>{
 fs.mkdirSync(capture,{recursive:true});
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,headless:true,args:['--no-sandbox']});
 try {
  for(const width of [320,390,1280]){
   const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:2,isMobile:width<600,hasTouch:width<600});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><main id="trade-center-screen" class="ns2-trade-center"><div class="mf-trade-intro"><div class="proof">REVIEW BUILD · SAMPLE TRADE</div></div><div class="trade-analysis-panel"><div id="trade-analysis-empty"><div></div></div></div></main></body></html>');
   for(const f of ['app.css','visual_primitives.css','north_star_market.css','market_trade_recomposition.css','experience.css','mobile_first.css','consumer_edition.css'])await page.addStyleTag({path:path.join(root,f)});
   await page.addStyleTag({content:'html.fsffl-experience body{margin:0;background:#eef2f3}.fsffl-experience #trade-center-screen{width:min(calc(100% - 24px),1180px);margin:auto;padding-bottom:22px}.proof{color:#426575;font:700 11px system-ui;letter-spacing:.1em;padding:8px 0}.trade-analysis-panel{margin:0}'});
   for(const f of ['mobile_first.js','consumer_edition.js','trade_football_story.js'])await page.addScriptTag({path:path.join(root,f)});
   await page.evaluate(({assets,league})=>{
    window.fsfflStudioEnabled=true;
    window.state={context:{league_name:'FSFFL Dynasty'},route:'trade_center'};
    window.tradeScopeKey=()=> 'fixture';window.renderTradeAnalysis=()=>{};window.renderTradeSimulationResult=()=>{};
    window.tradeUiState={counterpartyTeamId:'b',focalSelected:new Set(assets.a.map(a=>a.asset_ref)),counterpartySelected:new Set([assets.b[0].asset_ref]),browser:{focal_team:{team_id:'a',display_name:league.a.label,assets:assets.a},counterparties:[{team_id:'b',display_name:league.b.label,assets:assets.b}]}};
    window.fsfflVisuals={bilateral:()=>''};
    const ed=fsfflEdition;document.querySelector('.mf-trade-intro').insertAdjacentHTML('beforeend',ed.masthead({section:'Transaction desk',title:'Trade workspace',context:'FSFFL Dynasty'})+ed.tradeNavigation('evaluate',{evaluate:true,negotiate:true}));
   },{assets,league});
   await page.addScriptTag({path:path.join(root,'market_trade_recomposition.js')});
   await page.waitForFunction(()=>String(window.renderTradeAnalysis).includes('collapseTradeBuilder'));
   await page.evaluate(data=>{renderTradeAnalysis(data);renderTradeSimulationResult(data);},result);
   const room=page.locator('.nt-evaluate');
   await room.waitFor({state:'visible'});
   const order=await room.locator(':scope > section').evaluateAll(els=>els.slice(0,3).map(e=>e.className));
   assert.deepEqual(order,['nt-eval-package','nt-trade-read','nt-impact']);
   assert.equal(await page.locator('.nt-impact-team').count(),2);
   assert(await page.locator('.nt-season-metrics').first().innerText().then(t=>t.includes('9.8 → 10.1')));
   assert.equal(await page.locator('.ed-waterfall').count(),4);
   assert.equal(await page.getByText(/Casey North/).count()>0,true);
   assert(await page.locator('.nt-intrinsic').last().innerText().then(t=>t.includes('+17')&&t.includes('+37')));
   assert(await page.locator('.nt-impact').innerText().then(t=>t.includes('1,652 → 1,634')));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),String(width));
   const measures=await page.evaluate(()=>{const rect=s=>document.querySelector(s).getBoundingClientRect();return {
     titleTop:Math.round(rect('.nt-title-odds').top),titleBottom:Math.round(rect('.nt-title-odds').bottom),
     packageHeight:Math.round(rect('.nt-eval-package').height),readHeight:Math.round(rect('.nt-trade-read').height),
     editHeight:Math.round(rect('.nt-eval-package button').height),readControlHeight:Math.round(rect('.nt-trade-read summary').height)
   }});
   assert(measures.editHeight>0 && measures.readControlHeight>0);
   if(process.env.REVIEW_DENSE==='1'&&width<=600)assert(measures.editHeight>=44 && measures.readControlHeight>=44, JSON.stringify(measures));
   fs.writeFileSync(capture+'/Evaluate-'+width+'.json',JSON.stringify(measures));
   if(width===390||width===1280)await page.locator('#trade-center-screen').screenshot({path:capture+'/Evaluate-'+width+'.png'});
   await page.getByText('See More',{exact:true}).click();
   assert(await page.getByText('See Less',{exact:true}).isVisible());
   assert.equal(await page.locator('.nt-case section').count(),2);
   if(width===390)await page.locator('#trade-center-screen').screenshot({path:capture+'/Evaluate-expanded-390.png'});
   await page.evaluate(data=>{data.trade_annual_lineups=null;data.roster_legality[1].cuts=[];renderTradeSimulationResult(data);},structuredClone(result));
   assert(await page.locator('.nt-season-metrics').first().innerText().then(t=>/Future starter points\s+Unavailable/.test(t)));
   assert(await page.locator('.nt-intrinsic').last().innerText().then(t=>!t.includes('+17')));
   assert.deepEqual(errors,[]);
   await page.close();
  }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
