const {chromium,devices}=require('/tmp/atlas-browser/node_modules/playwright');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const staticDir=path.resolve('src/fsffl/product/static');
const style=[...fs.readFileSync(path.join(staticDir,'index.html'),'utf8').matchAll(/<link[^>]+href="(\/static\/[^"]+\.css[^"]*)"[^>]*>/g)].map(m=>'<link rel="stylesheet" href="'+m[1]+'">').join('');
const scripts=['mobile_first.js','consumer_edition.js','visual_comparisons.js','studio_library.js','studio_history.js','analytics_studio.js','franchise_profile.js','league_comparison.js'];
const league='sleeper:42',teamIds=Array.from({length:12},(_,i)=>league+':team:'+(i+1)),t0=teamIds[0];
const names=['Harbor Hawks','Comets','Iron Horses','Wolves','Union','Sentinels','Gold Rush','Bluebirds','Grizzlies','Bisons','Rockets','Pioneers'];
const title=[.194,.308,.139,.122,.082,.08,.074,.002,0,0,0,0];
const teams=teamIds.map((team_id,i)=>({team_id,team_name:names[i],display_name:names[i],rank:i+1,wins:Math.max(1,9-Math.floor(i*.5)),losses:3+Math.floor(i*.5),ties:0,points_for:1610-i*43,points_against:1406+i*9,max_points_for:1960-i*33}));
const outcomes=teams.map((x,i)=>({team_id:x.team_id,expected_wins:10.4-i*.53,expected_finish:i+1.2,playoff_probability:Math.max(.012,.971-i*.087),bye_probability:Math.max(0,.232-i*.023),championship_probability:title[i],first_place_probability:Math.max(0,.25-i*.03)}));
const seasons=[2027,2028,2029],rounds=[1,2,3],slots=['QB','RB','WR','TE','FLEX','SUPERFLEX'];
const rights=teams.map((t,i)=>({...t,owned:[],first_round_count:0,total_owned_picks:0,by_year:[],traded_away_original_picks:[]}));
for(const [y,season] of seasons.entries())for(const [i,t] of teams.entries())for(const round of rounds){
 const target=round===1&&i%4===3?i-1:round===1&&y===1&&i%5===1?i-1:i;
 rights[target].owned.push({season,round,original_team_id:t.team_id,owner_team_id:teams[target].team_id,original_team_name:t.team_name,owner_team_name:teams[target].team_name,status:target===i?'original':'acquired'});
}
for(const q of rights){q.first_round_count=q.owned.filter(a=>a.round===1).length;q.total_owned_picks=q.owned.length;q.by_year=seasons.map(season=>({season,total_picks:q.owned.filter(p=>p.season===season).length,round_counts:Object.fromEntries(rounds.map(r=>[r,q.owned.filter(p=>p.season===season&&p.round===r).length]))}));}
const seed={
 context:{state_id:'fixture-state',publication_generation_id:'fixture-publication',league_id:league,team_id:t0,user_id:'demo-owner',season:2026,league_name:'FSFFL · Demo League'},
 atlas:{season:2026,league_state_id:'fixture-state',publication_generation_id:'fixture-publication',as_of:'2026-12-04T02:40:00+00:00',last_completed_week:12,standings:teams,simulation:{status:'ready',simulation_count:50000,teams:outcomes},pick_map:{seasons,rounds,teams:rights,complete_ownership:true}},
 views:teams.map((t,i)=>({...t,players:[{player_id:'p-'+i,full_name:'Demo Player '+(i+1),position:slots[i%4]}],known_age_count:1,roster_average_age:24.1+i*.28})),
 depths:{slot_order:slots,slots:slots.map(slot=>({slot,eligible_positions:[slot],status:'ready'})),completed_through_week:12,evidence_basis:'current_rest_of_season',strengths:teams.flatMap((t,i)=>slots.map((slot,j)=>({team_id:t.team_id,slot,status:'ready',league_rank:1+(i+3*j)%12,strength_index:125-(i+3*j)%12*4,expected_points:300-i*8})))},
 value:{status:'ready',broad_market:{status:'ready'},fsffl_intrinsic:{status:'ready'},publication_generation_id:'fixture-publication',players:teams.flatMap((t,i)=>slots.slice(0,4).map((position,j)=>({player_id:'v-'+i+'-'+j,owner_team_id:t.team_id,full_name:['Avery West','Jordan Lewis','Cameron Gray','Riley Grant'][j]+' '+(i+1),position,broad_market_percentile:(90-i-j*5)/100,intrinsic_percentile:(96-i*2-j*7)/100,percentile_gap:(6-i-j*2)/100,broad_market_value_index:9000-220*i-540*j,intrinsic_value_index:9600-245*i-600*j})))},
 profile:{status:'ready',league_id:league,league_state_id:'fixture-state',publication_generation_id:'fixture-publication',managed_team_id:t0,as_of:'2026-12-04T02:40:00+00:00',teams:outcomes.map((s,i)=>({team_id:s.team_id,current:{label:i<4?'Contender':'Playoff Challenger',berth:s.playoff_probability,title:s.championship_probability,bye:s.bye_probability,trials:50000},dynasty:{label:i===0?'Sustained Contender':'Stable',provisional:false,years:[{year:2027,rank:i+1,comparable:12,expected_points:1706-i*30,forecasts_missing:0,starters:[]},{year:2028,rank:i+1,comparable:12,expected_points:1431-i*25,forecasts_missing:0,starters:[]}]},rights:rights[i].owned.length,firsts:rights[i].first_round_count}))},
 archive:{season:2026,participants:teams.map((t,i)=>({owner:'owner-'+i,roster:i+1,franchise:t.team_name})),trades:[[0,1],[0,1],[0,4],[1,3],[2,3],[2,6],[5,6],[4,7],[0,9],[10,11],[3,11],[1,11],[3,4],[2,4],[2,5],[5,9],[7,8],[1,6]].map(([a,b],i)=>({id:'deal-'+i,completed:'2026-'+String(9+i%4).padStart(2,'0')+'-'+String(1+i).padStart(2,'0')+'T12:00:00Z',sides:[a,b].map((j,k)=>({owner:'owner-'+j,franchise:names[j],roster:j+1,outgoing:[k?'2027 Round 2':'Demo Receiver'],incoming:[k?'Demo Receiver':'2027 Round 2']}))}))}
};
const html='<!doctype html><html class="fsffl-experience"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+style+'<link rel="stylesheet" href="/static/league_atlas.css"><style>.capture-shell{max-width:100%;padding:12px;background:#f4f7f9}.capture-brand{background:#0e233e;color:white;padding:11px 13px;font-weight:750;display:flex;justify-content:space-between}.capture-brand small{font-size:10px;color:#c9e0ea}.capture-shell #generic-screen{display:block}.capture-shell #generic-screen>.panel{padding:0;border:0;background:transparent;box-shadow:none}.capture-shell .league-atlas-content{margin-top:10px} body{margin:0;overflow-x:hidden}</style></head><body><header class="capture-brand">FSFFL NEXT <small>PR #658 · DEMO DATA</small></header><div class="capture-shell"><section id="generic-screen"><div class="panel"></div></section></div><script>const fixture='+JSON.stringify(seed)+';const state={route:"league_comparison",context:fixture.context};async function api(url){if(url.includes("/api/behavioral/trade-results/"))return fixture.archive;throw Error("Unexpected API "+url)}function setRoute(){}<'+ '/script>'+scripts.map(f=>'<script src="/static/'+f+'"><'+'/script>').join('')+'<script>Object.assign(fsfflLeagueStructureState,{views:fixture.views,atlas:fixture.atlas,managedTeamId:fixture.context.team_id,currentPositionDepth:fixture.depths,valueLenses:fixture.value,valueStatus:"ready"});renderLeagueComparison();<'+ '/script></body></html>';
(async()=>{
 const executablePath=process.env.CHROME_BIN;
 const b=await chromium.launch({executablePath,headless:true,args:['--no-sandbox']});
 const p=await b.newPage({...devices['iPhone 13'],defaultBrowserType:'chromium',viewport:{width:390,height:1050},deviceScaleFactor:2});
 const errors=[];p.on('pageerror',e=>{errors.push(e.message);console.error(e.stack)});
 await p.route('http://atlas-replay.test/**', async route=>{
 const url=new URL(route.request().url());
 if(url.pathname==='/')return route.fulfill({contentType:'text/html; charset=utf-8',body:html});
 if(url.pathname==='/api/franchise-profile')return route.fulfill({json:seed.profile});
 const f=path.join(staticDir,path.basename(url.pathname));
 if(url.pathname.startsWith('/static/')&&fs.existsSync(f))return route.fulfill({path:f});
 return route.fulfill({status:404,body:''});
 });
 await p.goto('http://atlas-replay.test/?experience=2');await p.getByRole('heading',{name:'The league race'}).waitFor();
 const out='atlas-captures';fs.mkdirSync(out,{recursive:true});
 async function take(id,fullPage=true){await p.evaluate(()=>window.scrollTo(0,0));await p.screenshot({path:out+'/'+id+'.png',fullPage});}
 await p.locator('[data-ed-race-lens="championship_probability"]').click();
 assert.equal(await p.locator('fsffl-franchise-profile').count(),0);
 assert.ok((await p.locator('.atlas-season-focus').boundingBox()).height<170);
 await take('01-Race');
 await p.locator('[data-atlas-tab="map"]').click();await p.getByText('Sustained Contender',{exact:true}).waitFor();assert.ok(await p.locator('.atlas-map-outlook').evaluate(el=>el.compareDocumentPosition(document.querySelector('.atlas-plot-table'))&Node.DOCUMENT_POSITION_FOLLOWING));await take('02-Map',true);
 await p.locator('[data-atlas-tab="positions"]').click();await p.locator('.league-edge-cell').first().waitFor();const grid=await p.locator('.league-edge-map').evaluate(map=>{
    const row=map.querySelector('.league-edge-row.header');
    return {display:getComputedStyle(row).display,bg:getComputedStyle(map).backgroundColor,
      width:map.clientWidth,contentWidth:map.scrollWidth,heights:[...row.children].map(e=>Math.round(e.getBoundingClientRect().top)),
      labelColor:getComputedStyle(row.firstElementChild).color,sticky:getComputedStyle(row.firstElementChild).position,
      rankColor:getComputedStyle(map.querySelector('.league-edge-cell b')).color};
  });
  assert.equal(grid.display,'grid');assert.equal(grid.bg,'rgb(255, 255, 255)');assert.equal(grid.labelColor,'rgb(20, 47, 67)');
  assert.equal(grid.rankColor,'rgb(20, 47, 67)');assert.equal(grid.sticky,'sticky');assert.equal(new Set(grid.heights).size,1);
  assert.ok(grid.contentWidth>grid.width,'heatmap should scroll its own columns on mobile');
  await take('03-Positions');
 await p.locator('[data-atlas-tab="value"]').click();await p.locator('.atlas-value-pairs').waitFor();
 assert.ok(await p.locator('.atlas-value-pair-point.market').count()===4);
 assert.ok(await p.locator('.atlas-value-pair-point.intrinsic').count()===4);
 const valueFit=await p.locator('.atlas-value-pairs').evaluate(t=>({right:t.getBoundingClientRect().right,max:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
 assert.ok(valueFit.right<=valueFit.max+1&&valueFit.scroll<=valueFit.max+1,JSON.stringify(valueFit));
 await take('04-Values');
 await p.locator('[data-value-mode="difference"]').click();const chart=await p.locator('.league-value-section').evaluate(root=>{
    const dot=root.querySelector('.league-value-dot'),strip=root.querySelector('.league-value-strip');
    return {bg:getComputedStyle(root.querySelector('.league-value-row:not(.selected)')).backgroundColor,
      label:getComputedStyle(root.querySelector('.league-value-team strong')).color,
      dot:getComputedStyle(dot).position,relative:getComputedStyle(strip).position};
  });
  assert.equal(chart.bg,'rgb(255, 255, 255)');assert.equal(chart.label,'rgb(20, 47, 67)');
  assert.equal(chart.dot,'absolute');assert.equal(chart.relative,'relative');
 await p.locator('[data-atlas-tab="picks"]').click();await p.getByRole('heading',{name:'Who owns the draft?'}).waitFor();await take('05-Capital');
 await p.locator('[data-atlas-tab="owners"]').click();
 await p.getByRole('heading',{name:'League directory'}).waitFor();
 assert.equal(await p.locator('[data-atlas-open-trades]').count(),0);
 await take('06-Owners directory');
 await p.locator('[data-atlas-owners-view=network]').click();
 assert.equal(await p.getByRole('heading',{name:'League directory'}).count(),0);
 await p.getByRole('button',{name:'Show trade network'}).click();
 await p.locator('.studio-network').waitFor();await take('07-Owners network');
 const edge=p.locator('.partner-routes button[data-studio-evidence]').first();await edge.click();
 assert.equal(await p.locator('details[id^="studio-deals-"][open]').count(),1);
 if(errors.length)throw Error(errors.join('; '));await b.close();
})().catch(e=>{console.error(e);process.exitCode=1;});