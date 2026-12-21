// Run with Playwright on NODE_PATH. All teams and player evidence are fixtures.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
const {chromium}=createRequire(import.meta.url)('playwright');
const root='src/fsffl/product/static/';
const index=await readFile(root+'index.html','utf8');
const css=[...index.matchAll(/href="\/static\/([\w-]+\.css)/g)].map(match=>match[1]);
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_BIN});
try {
  for(const width of [320,390,430,1280]){
    const page=await browser.newPage({viewport:{width,height:844},isMobile:width<600,hasTouch:width<600});
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    page.setDefaultTimeout(3000);
    await page.setContent('<!doctype html><html class="fsffl-experience"><meta name="viewport" content="width=device-width,initial-scale=1">'+
      '<body><main id="generic-screen"><div class="panel"></div></main></body></html>');
    for(const file of [...css,'league_atlas.css'])await page.addStyleTag({path:root+file});
    await page.evaluate(()=>{
      window.fsfflStudioEnabled=true;
      window.state={route:'league_comparison',context:{team_id:'a',state_id:'snapshot',league_id:'example'}};
    });
    for(const file of ['mobile_first','consumer_edition','studio_library','league_comparison','player_intelligence']){
      await page.addScriptTag({path:root+file+'.js'});
    }
    await page.evaluate(()=>{
      const f=fsfflLeagueStructureState;
      f.atlas={managed_team_id:'a',playoff_path_verified:true,
        bracket_team_names:{a:'Red <Stars>',b:'Deep Blue',c:'First Round Bye',d:'A long franchise name with two trophies 🏆🏆'},
        winners_bracket:[
          {week:14,game:39,left:'a',right:'b'},
          {week:14,game:25,left:'c',right:'d'},
          {week:15,game:64,left_from:25,right_from:39},
        ]};
      renderLeagueComparison();
    });
    const board=page.locator('.bracket-board');
    assert.equal(await board.locator('.path-game').count(),3);
    assert.equal(await board.locator('[data-path-game]').first().getAttribute('data-path-game'),'25');
    assert.match(await board.locator('.path-read').innerText(),/Red <Stars> faces Deep Blue/);
    assert.equal(await board.locator('path.lit').count(),1);
    await board.locator('[data-path-team=d]').click();
    assert.equal(await board.locator('[data-path-game="25"].on-route').count(),1);
    assert.equal(await board.locator('[data-path-game="39"].on-route').count(),0);
    await page.evaluate(()=>{
      const a=fsfflLeagueStructureState.atlas;
      a.winners_bracket=[
        {week:15,game:20,left:'a',right:'b',left_points:0,right_points:141.05,winner:'b',loser:'a'},
        {week:16,game:44,left:'c',right:'b',right_from:20}];
      renderLeagueComparison();
    });
    assert.match(await board.innerText(),/0\.00/);
    assert.match(await board.locator('.path-read').innerText(),/lost to Deep Blue/);
    assert.equal(await board.locator('.on-route').count(),1);
    await board.locator('[data-path-team="b"]').first().click();
    assert.match(await board.locator('.path-read').innerText(),/faces First Round Bye in Week 16/);
    await page.evaluate(()=>{fsfflLeagueStructureState.atlas.playoff_path_verified=false;renderLeagueComparison();});
    assert.equal(await board.locator('button,.won,svg path').count(),0);
    assert.match(await board.innerText(),/unconfirmed/);

    await page.evaluate(()=>{
      const profile=window.profile={player:{full_name:'Sample Receiver',position:'WR'},
        season_comparison:{status:'ready',season:2026,completed_through_week:14,preseason_points:214.1,
          actual_points:244.8,ros_points:63.6,outlook_points:308.4,change_from_preseason:94.3,
          weekly_actuals:[{week:1,points:20},{week:2,points:35},{week:14,points:244.8}]},
        value:{intrinsic_value_index:8100,intrinsic_percentile:.85,broad_market_value_index:5000,broad_market_percentile:.5},
        forecast:{rows:[{target_season:2026,year_index:1,fantasy_points:308.4},
          {target_season:2027,year_index:2,fantasy_points:260,uncertainty:{p25:191,p75:284}}],
          future_freshness:{status:'current'},
          current_projected_stats:{season:2026,fantasy_points:308.4,stats:{}}}};
      window.api=async path=>path.endsWith('/history')?new Promise(resolve=>{window.done=resolve}):profile;
      window.fsfflNavigateTo=dest=>window.destination=dest;
      window.fsfflPlayerIntelligence.open('wr');
    });
    const lead=page.locator('.pi-lead'),tabs=page.locator('.pi-tabs');
    assert.match(await lead.innerText(),/308\.4/);
    assert.match(await page.locator('.preview .ed-season-readout').innerText(),/2026 outlook/);
    assert.match(await page.locator('.ed-dossier-values h3').innerText(),/3-Year Intrinsic ranks higher/);
    const preview=lead.locator('.pi-season-chart');
    assert.equal(await preview.locator('.pi-earned-dot').count(),3);
    const actualPath=await preview.locator('.pi-season-earned-line').getAttribute('d');
    assert.equal(actualPath.match(/M/g).length,2,'Gap between week 2 and week 14 stays open');
    assert.equal(await preview.locator('.pi-season-ros-line,.pi-season-prior-line').count(),2);
    await lead.locator('button').click();
    // The overview has a shorter plotting area. Compare observations on each chart's axis.
    const observations=chart=>chart.evaluate(svg=>{
      const grid=svg.querySelectorAll('.pi-grid-line');
      const bottom=grid[0].y1.baseVal.value,top=grid[grid.length-1].y1.baseVal.value;
      return [...svg.querySelectorAll('.pi-earned-dot')].map(dot=>[
        dot.querySelector('title').textContent,dot.cx.baseVal.value,
        ((bottom-dot.cy.baseVal.value)/(bottom-top)).toFixed(5)
      ]);
    });
    assert.deepEqual(await observations(page.locator('.pi-season-outlook .pi-season-chart')),await observations(preview));

    await page.evaluate(()=>window.done({status:'ready',seasons:[{season:2025,games_played:15,
      stats:{rec_tgt:132,rec:92,rec_yd:1111,rec_td:8},fantasy_points:220}]}));
    await page.waitForSelector('.pi-career-hero [data-pi-point="2"]');
    assert.equal(await tabs.locator('[aria-pressed=true]').getAttribute('data-pi-tab'),'career');
    assert.equal(await page.locator('.pi-bands tbody tr').first().locator('td').nth(1).innerText(),'—');
    await page.locator('.pi-career-hero select').selectOption('2');
    await tabs.locator('[data-pi-tab=overview]').click();
    assert.match(await page.locator('.preview .ed-season-readout').innerText(),/2027 forecast/);
    await tabs.locator('[data-pi-tab=stats]').click();
    await page.locator('[data-pi-history-view=receiving]').click();
    assert.equal(await page.locator('.pi-history-table tbody tr:visible').count(),1);
    assert.match(await page.locator('.pi-history-table:visible').innerText(),/1,111/);
    for(const section of ['stats','career','methods','overview']){
      await tabs.locator('[data-pi-tab='+section+']').click();
      const overflow=await page.evaluate(()=>[...document.querySelectorAll('.bracket-board,.pi-sheet,.pi-tab.active,.pi-history-table-wrap,.pi-history-table,.pi-tabs,.path-game')]
        .filter(el=>el.offsetWidth&&el.scrollWidth>el.clientWidth+1).map(el=>el.className));
      assert.deepEqual(overflow,[],section+' at '+width);
    }
    await page.locator('[data-pi-compare]').click();
    assert.equal(await page.evaluate(()=>window.destination.playerId),'wr');
    for(const [status,week,points,basis,text] of [
      ['ready',14,81.08,'observed',/no further points/],
      ['ready',14,81.08,'preseason-prior',/preseason estimate/],
      ['ready',18,81.08,'observed',/Final points/],
      ['partial',14,null,null,/Outlook unavailable/]
    ]){
      await page.evaluate(({status,week,points,basis})=>{
        window.profile.season_comparison={season:2026,status,completed_through_week:week,
          actual_points:81.08,ros_points:points===null?null:0,outlook_points:points,ros_basis:basis,
          weekly_actuals:[{week,points:81.08}]};
        window.profile.forecast.rows=points===null?[]:[{target_season:2026,year_index:1,fantasy_points:points}];
        window.fsfflPlayerIntelligence.open('wr');
      },{status,week,points,basis});
      assert.match(await lead.innerText(),text);
      assert.equal(await preview.locator('.pi-season-ros-line').count(),week===18||points===null?0:1);
      assert.ok(await preview.locator('.pi-earned-dot').count()>=1);
      if(points==null)assert.doesNotMatch(await lead.innerText(),/0\.0/);
      if(week===18)assert.match(await page.locator('.preview .ed-season-readout').innerText(),/2026 actual/);
      await page.keyboard.press('Escape');
    }
    await page.evaluate(()=>{
      window.profile.season_comparison={status:'partial',preseason_points:200,completed_through_week:14};
      window.fsfflPlayerIntelligence.open('wr');
    });
    assert.match(await lead.innerText(),/Outlook unavailable/);
    assert.equal(await preview.count(),0,'A preseason total alone cannot make a progress chart');
    assert.deepEqual(errors,[]);
    await page.close();
    console.log(width+'px passed');
  }
}finally{await browser.close()}
