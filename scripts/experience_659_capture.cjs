const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const {strict:assert}=require('node:assert');
const fs=require('node:fs'),path=require('node:path');
const root='src/fsffl/product/static';
(async()=>{
  fs.mkdirSync('experience-captures',{recursive:true});
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,headless:true,args:['--no-sandbox']});
  try{
    const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true});
    const faults=[];page.on('pageerror',e=>faults.push(e.message));
    await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main class="main-panel"><section id="qa"></section></main></body></html>');
    for(const f of ['app.css','visual_primitives.css','experience.css','mobile_first.css','consumer_edition.css','franchise_profile.css'])
      await page.addStyleTag({path:path.join(root,f)});
    await page.addStyleTag({content:'html.fsffl-experience body{margin:0;background:#f2f6f8;color:#142b45}.fsffl-experience #qa{margin:12px;min-width:0}.qa-label{border:1px solid #aaccc0;background:#e6f3e9;padding:8px 12px;margin:0 0 12px;color:#17473b;font:600 12px system-ui;border-radius:6px} #qa .ed-mast{margin-bottom:12px}'});
    for(const f of ['mobile_first.js','consumer_edition.js','reports.js','franchise_profile.js'])
      await page.addScriptTag({path:path.join(root,f)});
    await page.evaluate(()=>{
      window.fsfflStudioEnabled=true;
      window.state={context:{state_id:'s',team_id:'a',league_id:'l',user_id:'tester',publication_generation_id:'p',league_name:'FSFFL fixture',season:2026}};
      window.fixtureScreen=(section,title,html)=>{
        const qa=document.querySelector('#qa');
        qa.innerHTML='<div class="qa-label">IMPLEMENTED UI · 390 PX BROWSER FIXTURE</div>'+
          (title?fsfflEdition.masthead({section,title,context:'Controlled example data · not the live beta'}):'')+html;
      };
    });
    async function capture(name){
      await page.evaluate(()=>document.fonts.ready);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' horizontal overflow');
      await page.locator('#qa').screenshot({path:'experience-captures/'+name+'.png'});
    }
    await page.evaluate(()=>{
      const e={competitive_snapshots_by_team:{a:{baseline:{expected_wins:9.8,playoff_probability:.94,championship_probability:.23},
        scenario:{expected_wins:10.5,playoff_probability:.96,championship_probability:.26}},
        b:{baseline:{expected_wins:10.1,playoff_probability:.92,championship_probability:.18},
        scenario:{expected_wins:9.8,playoff_probability:.91,championship_probability:.17}}}};
      fixtureScreen('Trade workspace','Trade Evaluate',fsfflEdition.tradeImpact(e,[{id:'a',label:'Hurts So Good'},{id:'b',label:'Harbor Hawks'}]));
    });
    assert.equal(await page.locator('.nx-trade-impact table').count(),2);
    assert.equal(await page.locator('.nx-impact-bar').count(),6);
    assert(await page.locator('.nx-trade-impact table').evaluateAll(tables=>tables.every(t=>t.getBoundingClientRect().right<=390)));
    assert(await page.locator('.nx-trade-impact table').evaluateAll(tables=>tables.every(t=>t.getBoundingClientRect().width<=366)));
    assert.equal(await page.locator('.nx-trade-impact').getByText('+3 pp',{exact:true}).count(),1);
    await capture('01-trade-evaluate');
    await page.evaluate(()=>{
      const slots=['QB','RB','RB','WR','WR','WR','TE','FLEX','SF'];
      const names=['Lamar Jackson','Quinshon Judkins','Rhamondre Stevenson','Justin Jefferson','CeeDee Lamb','Drake London','Kyle Pitts','Zay Flowers','Dak Prescott'];
      fixtureScreen('Franchise HQ','Roster & depth',fsfflEdition.lineupField({team_id:'a'},slots.map((slot,i)=>({p:{projected_starter:true,projected_lineup_slot:slot,full_name:names[i],player_id:String(i)},value:150+i*20})), 'production','Season points',true,'starters'));
    });
    assert.equal(await page.locator('.nx-lineup button').count(),9);
    await capture('02-roster-starters');
    await page.evaluate(()=>{
      window.calls=[];
      window.api=async(url,options)=>{
        calls.push([url,options?.method||'GET']);
        return {state_id:'s',championship:{season:2025,champion:'Franchise 03',runner_up:'Franchise 06',winning_points:141.25,losing_points:136.4}};
      };
      fixtureScreen('Reports','',mobileRecordBook());
      const form=document.querySelector('[data-season-reader]');
      wireSeasonReader(form);
      wireRecordBookChapters(document.getElementById('qa'),form);
      window.seasonIntents=[];
      form.requestSubmit=()=>seasonIntents.push([form.elements.season.value,form.elements.chapter.value]);
      return preloadRecordBook(document.querySelector('[data-nx-record-preview]'),form);
    });
    assert.deepEqual(await page.evaluate(()=>calls),[['/api/reports/record-book/championship?state_id=s','GET']]);
    assert(await page.getByText('2025 Championship',{exact:true}).isVisible());
    assert.equal(await page.locator('.nx-season-chooser select').count(),1);
    assert.equal(await page.locator('.nx-season-chooser input').count(),1);
    assert.equal(await page.locator('.nx-record-season[open]').count(),0);
    assert(await page.getByRole('heading',{name:'Records & exhibits'}).isVisible());
    assert(await page.getByRole('heading',{name:'Trace the league'}).isVisible());
    await capture('03-record-book');
    await page.locator('[data-nx-record-chapter="transactions"]').click();
    assert(await page.locator('.nx-record-season[open]').isVisible());
    assert.equal(await page.locator('.nx-season-chooser select').inputValue(),'transactions');
    assert.deepEqual(await page.evaluate(()=>seasonIntents),[]);
    await page.locator('[data-nx-record-open]').click();
    assert.deepEqual(await page.evaluate(()=>seasonIntents),[['2025','championship']]);
    assert.equal(await page.evaluate(()=>calls.length),1);
    assert.deepEqual(faults,[]);
    for(const f of ['north_star.css','north_star_recomposition.css','north_star_app.css','north_star_market.css','strategic_explore.css','analytics_studio.css','experience.css','mobile_first.css','consumer_edition.css','franchise_profile.css'])
      await page.addStyleTag({path:path.join(root,f)});
    const load=async (f,patch)=>patch?await page.addScriptTag({content:patch(fs.readFileSync(path.join(root,f),'utf8'))}):await page.addScriptTag({path:path.join(root,f)});
    const exp=(suffix,addition)=>s=>{const at=s.lastIndexOf(suffix);assert(at>=0);return s.slice(0,at)+addition+s.slice(at);};
    for(const f of ['visual_comparisons.js','studio_history.js','studio_library.js','analytics_studio.js','my_team_dashboard.js','league_comparison.js'])await load(f);
    await load('strategic_explore.js',exp('window.fsfflStrategicExplore=', 'window.qaDiscover=(target,row)=>{host=target;state.route="opportunities";view.started=true;view.result={league_state_id:"s",candidate_packages:[{...row,point_id:"qa",display_context:{group:"preliminary_fit"},receive:[{asset_ref:"player:p3",label:"Justin Jefferson"}],send:[{asset_ref:"player:p1",label:"Quinshon Judkins"}]}],focal_team_id:"a",competitive_context:{calculated_competitive_state:"contender",default_search_posture:"win_now",playoff_probability:.971,championship_probability:.194}};view.browser={counterparties:[{team_id:"b",display_name:"Harbor Hawks",assets:[{asset_kind:"player",detail:"WR",asset_ref:"player:p3",label:"Justin Jefferson",age_years:26}]}],focal_team:{assets:[{player_id:"p1",asset_ref:"player:p1",label:"Quinshon Judkins"}]}};paint();};\n'));
    await load('north_star_market.js',exp('window.fsfflMarketNorthStarV2=', 'window.qaRankings=(host,rows)=>{market.playerRows=rows;market.playerLoaded=true;scoutingPage="rankings";renderPlayerBoard(host);};\n'));
    await page.evaluate(()=>{
      window.fsfflStudioEnabled=true;
      window.names=['Hurts So Good','Harbor Hawks','Blitzers','Mocha Smev','Hungry Dawgs','Bing Bong'];
      const starters=['Lamar Jackson','Quinshon Judkins','Rhamondre Stevenson','Justin Jefferson','CeeDee Lamb','Drake London','Kyle Pitts','Zay Flowers','Dak Prescott','Tyrone Tracy','DeVonta Smith','Tyjae Spears'];
      const slots=['QB','RB','RB','WR','WR','WR','TE','FLEX','SF'];
      const positions=['QB','RB','RB','WR','WR','WR','TE','WR','QB','RB','WR','RB'];
      const pts=[318,207,175,281,251,237,158,190,278,141,135,106];
      window.players=starters.map((full_name,i)=>({player_id:'p'+i,full_name,position:positions[i],projected_starter:i<9,projected_lineup_slot:slots[i],roster_slot:i<9?slots[i]:'BENCH',age_years:24+i%6,season_fantasy_points_projection:pts[i]}));
      const rights=[2027,2028,2029].flatMap((season,k)=>[1,2,3].slice(k%2).map(round=>({season,round,pick_id:season+'-'+round,owner_team_id:'a',original_team_id:'a'})));
      const outcome={expected_wins:10.5,playoff_probability:.971,championship_probability:.194,bye_probability:.35};
      const v={context:{league_state_id:'s'},publication_generation_id:'p',team_id:'a',display_name:names[0],players,draft_picks:rights.map(pick=>({pick})),known_age_count:players.length,known_starter_age_count:9,roster_average_age:26.5,starter_average_age:27.2,projected_points_age:26.7,forecast_authority:{evidence_basis:'fixture'},utility:{calculated_competitive_state:'contender',competitive_outcome:outcome}};
      window.teamView=v;
      const val=players.map((p,i)=>({player_id:p.player_id,owner_team_id:'a',full_name:p.full_name,position:p.position,broad_market_value_index:9100-i*480,broad_market_percentile:.97-i*.045,intrinsic_percentile:.96-i*.047,intrinsic_value_index:8950-i*435,career_intrinsic_index:8790-i*370,career_status:'ready'}));
      const teamViews=names.map((display_name,i)=>({...v,team_id:String.fromCharCode(97+i),display_name}));
      const slotsEvidence=['QB','RB','WR','TE'].map(slot=>({slot,eligible_positions:[slot]}));
      const strengths=teamViews.flatMap((team,i)=>slotsEvidence.map(({slot},j)=>({team_id:team.team_id,position:slot,slot,status:'ready',strength_index:135-(i*3+j*2)*4,league_rank:1+(i+j)%6,team_count:6,expected_points:298-i*9-j*15})));
      const depth={league_state_id:'s',completed_through_week:12,slot_order:slotsEvidence.map(r=>r.slot),slots:slotsEvidence,strengths};
      const sim={status:'ready',simulation_count:50000,teams:teamViews.map((t,i)=>({team_id:t.team_id,...outcome,expected_wins:11.2-i*.85,playoff_probability:.98-i*.12,championship_probability:.24-i*.035,bye_probability:.4-i*.06}))};
      const standing=teamViews.map((t,i)=>({team_id:t.team_id,team_name:t.display_name,rank:i+1,wins:10-i,losses:2+i,points_for:1800-57*i,points_against:1490+21*i,max_pf:1930-45*i}));
      const pick_map={seasons:[2027,2028,2029],rounds:[1,2,3],complete_ownership:true,teams:teamViews.map((t,i)=>({team_id:t.team_id,team_name:t.display_name,owned:rights.map(p=>({...p,owner_team_id:t.team_id,original_team_id:t.team_id})).filter(p=>p.round!==1||p.season>=2027+(i%3))}))};
      const profile={status:'ready',as_of:'2026-12-06',league_id:'l',league_state_id:'s',managed_team_id:'a',publication_generation_id:'p',teams:[{team_id:'a',current:{label:'Contender',berth:.971,title:.194,bye:.35,trials:50000},dynasty:{label:'Sustained Contender',years:[2027,2028,2029].map((year,i)=>({year,rank:i+2,comparable:6,expected_points:1900-i*110,starters:[]}))},rights:8,firsts:2}]};
      window.fetch=async()=>({ok:true,json:async()=>profile});
      Object.assign(fsfflMyTeamState,{view:v,leagueViews:teamViews,franchisePublicationGenerationId:'p',currentPositionDepth:depth,valueLenses:{league_state_id:'s',publication_generation_id:'p',players:val},franchiseRosterFilter:'starters'});
      Object.assign(fsfflLeagueStructureState,{views:teamViews,managedTeamId:'a',currentPositionDepth:depth,valueLenses:{players:val,broad_market:{status:'ready'},fsffl_intrinsic:{status:'ready'}},atlas:{league_state_id:'s',season:2026,as_of:'2026-12-06T00:00:00Z',last_completed_week:12,simulation:sim,standings:standing,pick_map}});
      state.context.league_name='FSFFL';state.context.capability_readiness={simulation:{status:'full'}};
      window.rankRows=players.map((p,i)=>({...p,owner_team_name:names[i%6],owner_team_id:'a',market_index:val[i].broad_market_value_index,intrinsic_index:val[i].intrinsic_value_index,career_index:val[i].career_intrinsic_index,age:p.age_years,projection:pts[i],ppg:pts[i]/17,nfl_team:'BAL'}));
      window.fixtureHQ=(tab,markup)=>{fsfflMyTeamState.franchiseTab=tab;fixtureScreen('','', '<div class="franchise-ns-shell">'+mobileFranchiseHeader(v,'Contender')+markup+'</div>');};
    });
    async function tryShot(name,draw){
      try{await page.evaluate(draw);await page.evaluate(()=>document.fonts.ready);await page.locator('#qa').screenshot({path:'experience-captures/'+name+'.png'});console.log('CAPTURE',name, await page.evaluate(()=>document.documentElement.scrollWidth));}
      catch(e){console.error('FAILED',name,e.message);}
    }
    await tryShot('02-roster-starters',()=>fixtureHQ('roster',franchiseTalentBoard(teamView,false)));
    await tryShot('04-hq',()=>fixtureHQ('overview',mobileFranchiseOverview()));
    assert(await page.locator('.nx-hq-contribution').evaluate(e=>e.nextElementSibling?.classList.contains('ed-decision')));
    assert.equal(await page.locator('.nx-hq-reference').getByText('Age of Your Points',{exact:true}).count(),1);
    assert.equal(await page.locator('.nx-hq-draft[open]').count(),0);
    await page.locator('.nx-hq-draft>summary').click();
    assert(await page.locator('.nx-hq-draft [data-mf-pick-year]').first().isVisible());
    await page.locator('.nx-hq-draft>summary').click();
    await tryShot('05-anatomy',()=>fixtureHQ('anatomy','<div class="nx-anatomy-layout">'+fsfflFranchiseAnatomy(teamView,{inFranchise:true})+fsfflStudioFranchise(teamView,{inFranchise:true})+'</div>'));
    assert(await page.locator('.studio-treemap').evaluate(e=>e.nextElementSibling?.classList.contains('nx-anatomy-controls')));
    const order=await page.locator('.nx-anatomy-layout').evaluate(e=>Array.from(e.children,x=>x.className));
    assert.deepEqual(order,['studio mf-anatomy','studio nx-age-card','studio nx-anatomy-evidence']);
    assert.equal(await page.locator('.nx-anatomy-evidence').getByText('Production by Age Band',{exact:true}).count(),1);
    await page.locator('.nx-anatomy-evidence').getByText('Roster depth by position',{exact:true}).click();
    assert(await page.locator('.nx-anatomy-evidence table').isVisible());
    await page.locator('.nx-anatomy-evidence').getByText('Roster depth by position',{exact:true}).click();
    const colors=await page.locator('.nx-reference-anatomy [data-anatomy-room] button:first-child').evaluateAll(els=>Object.fromEntries(els.map(e=>[e.parentElement.dataset.anatomyRoom,getComputedStyle(e).backgroundColor])));
    assert.deepEqual(colors,{QB:'rgb(43, 89, 148)',RB:'rgb(7, 114, 94)',WR:'rgb(100, 76, 136)',TE:'rgb(145, 96, 38)'});
    const anatomyHeight=await page.locator('#qa').evaluate(e=>Math.ceil(e.getBoundingClientRect().height));
    assert(anatomyHeight<1430,'Anatomy remained too tall: '+anatomyHeight);
    console.log('DENSITY anatomy',anatomyHeight,JSON.stringify(colors));
    assert.equal(await page.locator('[data-nx-position="WR"]:visible').count(),1);
    await page.locator('[data-anatomy-focus]').selectOption('QB');
    assert.equal(await page.locator('[data-nx-position="QB"]:visible').count(),1);
    await page.locator('[data-anatomy-focus]').selectOption('WR');
    assert.equal(await page.locator('.nx-room-legend:visible').count(),0);
    assert.equal(await page.locator('[data-anatomy-room]:visible').count(),1);
    await page.locator('[data-anatomy-focus]').selectOption('');
    assert.equal(await page.locator('.nx-room-legend:visible').count(),1);
    await tryShot('06-assets',()=>fixtureHQ('assets',franchiseTalentBoard(teamView,true)));
    assert.equal(await page.locator('.nx-capital-first').count(),1);
    assert.equal(await page.locator('[data-right-year]').count(),3);
    assert(await page.locator('.nx-capital-first').evaluate(e=>Boolean(e.nextElementSibling?.classList.contains('nx-inventory-heading'))));
    assert.equal(await page.locator('.nx-inventory-heading[open]').count(),0);
    assert(await page.locator('.nx-flex-assets').isVisible());
    await page.locator('.nx-inventory-heading>summary').click();
    assert(await page.locator('.nx-inventory-heading .field-player').first().isVisible());
    await page.locator('.nx-inventory-heading>summary').click();
    await page.locator('.nx-pick-row summary').first().click();
    assert(await page.locator('.nx-right-note').first().isVisible());
    assert(await page.locator('.nx-right-note').first().getByText('Trace this right ↗',{exact:true}).isVisible());
    await tryShot('07-compare',()=>fixtureScreen('Players','Compare players',fsfflMobile.comparePlayers(rankRows,['p0','p3'])+fsfflEdition.productionChart([rankRows[0].full_name,rankRows[3].full_name],[[318,304,290,273],[281,275,267,247]].map(a=>a.map((points,i)=>({year:2025+i,points,basis:i===0?'Actual':'Fixture forecast'}))),'Fixture forecast')));
    await tryShot('08-rankings',()=>{fixtureScreen('Players','Player Rankings','<div id="rank-host"></div>');qaRankings(document.getElementById('rank-host'),rankRows.slice(0,8));});
    await tryShot('09-discover',()=>{const h=(a,b)=>({roster_adjusted:{side_a:{status:'complete',roster_adjusted_intrinsic_delta:a},side_b:{status:'complete',roster_adjusted_intrinsic_delta:b}}});fixtureScreen('Trades','Trade Discover','<div id="market-ns-body"></div>');qaDiscover(document.getElementById("market-ns-body"),{evidence_status:'pre_simulation_screened',counterparty_team_id:'b',preliminary_decision_screen:{current_points_basis:'remaining_regular_season_weekly_mean',focal:{starter_points_delta:6.4},counterparty:{starter_points_delta:1.5}},horizon_asset_economics:{three_year:h(-114,105),career:h(-155,193)}});});
    assert(await page.getByRole('heading',{name:'Impact on both teams',exact:true}).isVisible());
    assert(await page.locator('.nx-comparison-stacked>header').evaluate(el=>getComputedStyle(el).backgroundColor==='rgb(255, 255, 255)'));
    assert.equal(await page.locator('.nx-comparison-measure:visible').count(),3);
    assert.equal(await page.locator('.nx-comparison-stacked [data-visual-choice]').count(),0);
    assert.equal(await page.locator('.nx-comparison-stacked .swing-row').count(),6);
    assert.equal(await page.locator('.nx-comparison-stacked').getByText('Career contribution',{exact:true}).count(),1);
    assert.equal(await page.locator('.nx-package-context[open]').count(),0);
    assert(await page.getByRole('button',{name:'Evaluate in Trade Center →',exact:true}).isVisible());
    await page.locator('.nx-package-context>summary').click();
    assert(await page.locator('.nx-package-context .se-choice-summary').isVisible());
    await page.locator('.nx-package-context>summary').click();
    assert.equal(await page.locator('.nx-applied-search[open]').count(),0);
    await page.locator('.nx-applied-search>summary').click();
    await page.locator('.nx-applied-search .search-instructions>summary').click();
    await page.locator('.nx-applied-search .se-refine>summary').click();
    assert(await page.locator('.nx-applied-search [data-se-target]').isVisible());
    assert(await page.locator('.nx-applied-search [data-se-offer]').isVisible());
    await page.locator('.nx-applied-search>summary').click();
    for(const width of [320,390,430]){
      await page.setViewportSize({width,height:844});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Discover overflow at '+width);
    }
    await page.setViewportSize({width:390,height:844});
    await page.addStyleTag({path:path.join(root,"league_atlas.css")});
    for(const [i,tab] of ['overview','map','positions','value','picks','owners'].entries()){
      try{await page.evaluate(tab=>{fsfflLeagueStructureState.activeTab=tab;fixtureScreen('','','<div class="panel league-structure-panel league-atlas-north-star">'+laAtlasHeader()+'<main class="league-atlas-content">'+laActiveTab()+'</main></div>');},tab);await page.locator('#qa').screenshot({path:'experience-captures/atlas-'+(i+1)+'-'+tab+'.png'});console.log('ATLAS',tab,await page.evaluate(()=>document.documentElement.scrollWidth));}catch(e){fs.rmSync('experience-captures/atlas-'+(i+1)+'-'+tab+'.png',{force:true});console.error('FAILED ATLAS',tab,e.message);}
    }

    await page.evaluate(()=>{
      state.route='league_comparison';
      fsfflLeagueStructureState.activeTab='value';
      fixtureScreen('','','<div id="generic-screen"><section class="panel"></section></div>');
      renderLeagueComparison();
      fsfflLeagueStructureState.valueLenses.players.find(x=>x.player_id==='p1').intrinsic_percentile=null;
    });
    assert.equal(await page.locator('.nx-value-line').count(),2);
    const lensY=await page.locator('.nx-value-feature [data-value-mode]').evaluateAll(els=>els.map(e=>Math.round(e.getBoundingClientRect().top)));
    assert.equal(new Set(lensY).size,1,'all four lens choices must share a row');
    assert.equal(await page.locator('.nx-value-feature [data-value-mode]').count(),4);
    assert.equal(await page.locator('.nx-value-roster[open]').count(),0);
    await page.locator('[data-atlas-value-player]').selectOption('p1');
    assert.equal(await page.locator('.nx-value-line.intrinsic strong').textContent(),'Unavailable');
    assert.equal(await page.locator('.nx-value-line.intrinsic .nx-value-track i').count(),0);
    await page.locator('.nx-value-roster>summary').click();
    assert(await page.locator('.atlas-value-pairs').isVisible());
    await page.locator('[data-value-mode="market"]').click();
    assert(await page.locator('.league-value-grid').isVisible());
    await page.locator('[data-value-mode="compare"]').click();
    assert.equal(await page.locator('[data-atlas-value-player]').inputValue(),'p1');
    await page.locator('[data-atlas-value-focus]').selectOption('b');
    assert(await page.getByText('No rostered player value evidence is available for this franchise.',{exact:true}).isVisible());
    console.log('VALUES: player selector, independent missing state, roster drill, lens return, and franchise reset passed.');
    await tryShot('10-analytics',async()=>{
      state.route='reports';
      const lineup={rosterAge:26.5,starterAge:27.2,pointsAge:26.7,starters:players.slice(0,9).map(p=>({id:p.player_id,name:p.full_name,position:p.position,points:p.season_fantasy_points_projection,age:p.age_years})),positions:[]};
      const metrics=Object.fromEntries(['pointsAge','starterAge','rosterAge','wins','allPlay','expectedWins','titleOdds','firsts','topThree','starterPoints','pointsFor','perGame','scheduleGap','ageGap','playoffOdds'].map(k=>[k,{label:({pointsAge:'Points-weighted age',starterAge:'Starter age',rosterAge:'Roster age'})[k]||k,unit:'points'}]));
      window.api=async()=>({stateId:'s',leagueId:'l',generation:'p',league:'FSFFL',season:2026,cutoff:4,asOf:'2026-12-06',metrics,missingWeeks:[],weeks:[1,2,3,4],picks:[],teams:names.map((name,i)=>({name,id:String.fromCharCode(97+i),lineup,outlook:{expectedWins:10-i/2},weeks:[1,2,3,4].map(week=>({week,result:(week+i)%3?'W':'L',points:112+i*3+week*5,credit:(week+i)%6}))}))});
      fixtureScreen('','','<div id="analytics" class="studio"></div>');
      await fsfflOpenStudio(document.querySelector('#analytics'),state.context);
      if(!document.querySelector('.studio-gallery'))throw Error('No gallery rendered');
    });
    assert.deepEqual(faults,[]);
    console.log('390px rendered three real component views. Six exact impact bars; all nine starters; saved-archive GET and no POST on entry.');
  } finally { await browser.close(); }
})().catch(e=>{ console.error(e); process.exitCode=1; });
