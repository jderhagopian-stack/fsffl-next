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
    // A six-team field with two first-round byes, then a settled championship.
    await page.evaluate(()=>{
      const a=fsfflLeagueStructureState.atlas;
      Object.assign(a.bracket_team_names,{e:'Green',f:'Yellow'});
      a.winners_bracket=[
        {week:15,game:11,left:'a',right:'b',left_points:128,right_points:114,winner:'a',loser:'b'},
        {week:15,game:12,left:'e',right:'f',left_points:92,right_points:108,winner:'f',loser:'e'},
        {week:16,game:21,left:'c',right:'a',right_from:11,left_points:131,right_points:132,winner:'a',loser:'c'},
        {week:16,game:22,left:'d',right:'f',right_from:12,left_points:112,right_points:101,winner:'d',loser:'f'},
        {week:17,game:31,left:'a',right:'d',left_from:21,right_from:22,left_points:150,right_points:139,winner:'a',loser:'d'}
      ];
      renderLeagueComparison();
    });
    assert.match(await board.locator('h2').innerText(),/Red <Stars> wins the title/);
    assert.equal(await board.locator('path.lit').count(),2);
    assert.equal(await board.locator('.path-game').count(),5);
    await board.locator('[data-path-team="f"]').first().click();
    assert.match(await board.locator('.path-read').innerText(),/lost to .* in Week 16/);
    assert.equal(await board.locator('.on-route').count(),2);
    assert.equal(await board.locator('path.lit').count(),1);
    assert.ok(await board.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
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
          {target_season:2027,year_index:2,fantasy_points:260,uncertainty:{p25:191,p75:284}},
          {target_season:2028,year_index:3,fantasy_points:211,uncertainty:{p10:85,p25:132,p50:198,p75:275,p90:313}}],
          future_freshness:{status:'current'},
          current_projected_stats:{season:2026,fantasy_points:308.4,stats:{}}}};
      window.api=async path=>path.endsWith('/history')?new Promise(resolve=>{window.done=resolve}):profile;
      window.fsfflNavigateTo=dest=>window.destination=dest;
      window.fsfflPlayerIntelligence.open('wr');
    });
    const lead=page.locator('.pi-lead'),tabs=page.locator('.pi-tabs');
    assert.match(await lead.innerText(),/308\.4/);
    assert.deepEqual(await tabs.locator('[data-pi-tab]').allTextContents(),['Overview','Forecast','Stats']);
    assert.equal(await page.locator('[data-pi-panel=overview] .pi-trajectory-frame').count(),0);
    assert.equal(await page.locator('[data-pi-panel=career] .pi-season-chart').count(),0);
    await lead.locator('summary').first().click();
    assert.match(await lead.innerText(),/244.8 earned/);
    await lead.locator('summary').first().click();
    assert.match(await page.locator('.ed-dossier-values').innerText(),/35.0 points above Broad Market/);
    const preview=lead.locator('.pi-season-chart');
    assert.equal(await preview.locator('.pi-earned-dot').count(),3);
    const actualPath=await preview.locator('.pi-season-earned-line').getAttribute('d');
    assert.equal(actualPath.match(/M/g).length,2,'Gap between week 2 and week 14 stays open');
    assert.equal(await preview.locator('.pi-season-ros-line,.pi-season-prior-line').count(),2);
    await page.locator('[data-pi-jump=career]').click();
    const range=page.locator('.pi-outcomes'),readout=page.locator('.pi-forecast-read');
    assert.match(await readout.innerText(),/260.0/);
    assert.match(await range.innerText(),/191.0–284.0/);
    assert.doesNotMatch(await range.innerText(),/Median|90th/);
    await readout.getByText('2028').click();
    assert.match(await readout.innerText(),/211.0/);
    assert.match(await range.innerText(),/198.0/);
    assert.match(await range.innerText(),/85.0/);
    assert.match(await range.innerText(),/313.0/);
    // History may arrive after selection, changing the index of every projection.
    await page.evaluate(()=>window.done({status:'ready',seasons:[{season:2025,games_played:15,
      stats:{rec_tgt:132,rec:92,rec_yd:1111,rec_td:8},fantasy_points:220}]}));
    await page.waitForSelector('.pi-career-hero [data-pi-point="2"]');
    assert.equal(await tabs.locator('[aria-pressed=true]').getAttribute('data-pi-tab'),'career');
    assert.equal(await page.locator('.pi-bands tbody tr').first().locator('td').nth(1).innerText(),'—');
    assert.match(await range.innerText(),/2028 range/);
    const select=page.locator('.pi-career-hero select');
    assert.equal(await select.inputValue(),'3');
    await select.selectOption('0');
    assert.equal(await range.isVisible(),false);
    assert.match(await readout.innerText(),/220.0/);
    await select.selectOption('1');
    assert.equal(await range.isVisible(),false);
    await page.locator('.pi-career-hero [data-pi-point="2"] .pi-chart-point').first().click();
    assert.match(await range.innerText(),/2027 range/);
    await page.locator('[data-pi-zoom]').click();
    assert.match(await range.innerText(),/2027 range/);
    await page.locator('[data-pi-zoom]').click();
    await page.locator('.pi-forecast-sources > summary').click();
    assert.match(await page.locator('.pi-forecast-sources').innerText(),/Sources and model details/);
    await tabs.locator('[data-pi-tab=stats]').click();
    assert.equal(await page.locator('.pi-weekly svg [data-pi-week]').count(),2);
    assert.equal(await page.locator('.pi-weekly [data-pi-week="14"]').count(),0);
    await page.locator('[data-pi-step="1"]').click();
    assert.match(await page.locator('.pi-week-control').innerText(),/15.0 pts/);
    assert.equal(await page.locator('.pi-stats-hero tbody tr').count(),1);
    await page.locator('[data-pi-history-view=receiving]').click();
    assert.equal(await page.locator('.pi-history-table tbody tr:visible').count(),1);
    assert.match(await page.locator('.pi-history-table:visible').innerText(),/1,111/);
    for(const section of ['stats','career','overview']){
      await tabs.locator('[data-pi-tab='+section+']').click();
      const overflow=await page.evaluate(()=>[...document.querySelectorAll('.bracket-board,.pi-sheet,.pi-tab.active,.pi-history-table-wrap,.pi-history-table,.pi-tabs,.pi-quantiles,.pi-reader-score,.path-game,.pi-weekly,.pi-outcomes,.pi-forecast-sources')]
        .filter(el=>el.offsetWidth&&el.scrollWidth>el.clientWidth+1).map(el=>el.className));
      assert.deepEqual(overflow,[],section+' at '+width);
    }
    await page.locator('[data-pi-compare]').click();
    assert.equal(await page.evaluate(()=>window.destination.playerId),'wr');
    for(const [status,week,points,basis,text] of [
      ['ready',14,81.08,'observed',/no further points/],
      ['ready',14,81.08,'preseason-prior',/preseason estimate/],
      ['ready',18,81.08,'observed',/Final points/i],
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
      if(week===18){
        await tabs.locator('[data-pi-tab=career]').click();
        assert.match(await readout.innerText(),/81.1/);
        assert.match(await readout.innerText(),/pts scored/);
        assert.equal(await range.isVisible(),false);
      }
      await page.keyboard.press('Escape');
    }
    await page.evaluate(()=>{
      window.profile.season_comparison={status:'partial',preseason_points:200,completed_through_week:14};
      window.fsfflPlayerIntelligence.open('wr');
    });
    assert.match(await lead.innerText(),/Outlook unavailable/);
    assert.equal(await preview.count(),0,'A preseason total alone cannot make a progress chart');
    await page.evaluate(()=>{
      const profile=window.profile;
      profile.player.position='QB';
      profile.forecast.future_freshness.status='stale_last_good';
      profile.forecast.rows=[{target_season:2027,year_index:2,fantasy_points:91,uncertainty:{p10:10,p90:101}}];
      profile.season_comparison={status:'partial',season:2026,completed_through_week:3,actual_points:8,
        weekly_actuals:[{week:1,points:-2},{week:2,points:8},{week:3,points:8}]};
      window.api=async path=>path.endsWith('/history')?{status:'ready',seasons:[{season:2025,games_played:17,
        stats:{pass_att:600,pass_cmp:455,pass_yd:5000,pass_td:45,pass_int:12},fantasy_points:380}]}:profile;
      window.fsfflPlayerIntelligence.open('qb');
    });
    await tabs.locator('[data-pi-tab=career]').click();
    assert.equal(await page.locator('[data-pi-year]').count(),0);
    assert.equal(await range.isVisible(),false);
    assert.match(await page.locator('.pi-career-details').innerText(),/earlier forecast/);
    await tabs.locator('[data-pi-tab=stats]').click();
    await page.locator('g[data-pi-week="1"]').click();
    assert.match(await page.locator('.pi-week-control').innerText(),/-2.0 pts/);
    await page.locator('g[data-pi-week="3"]').click();
    assert.match(await page.locator('.pi-week-control').innerText(),/0.0 pts/);
    await page.locator('[data-pi-history-view=passing]').click();
    assert.match(await page.locator('.pi-stats-hero').innerText(),/5,000 passing yards/);
    assert.ok(await page.locator('.pi-stats-hero .pi-history-table-wrap').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    await page.evaluate(()=>{
      window.profile.forecast.future_freshness.status='current';
      window.profile.forecast.rows[0].uncertainty={p10:10,p25:70,p50:63,p75:81,p90:101};
      window.fsfflPlayerIntelligence.open('qb');
    });
    await tabs.locator('[data-pi-tab=career]').click();
    assert.equal(await range.isVisible(),false,'Inverted quantiles cannot support a distribution');
    assert.equal(await page.locator('.pi-career-hero .pi-outer-band').count(),0);
    assert.match(await readout.innerText(),/91.0/);
    await page.evaluate(()=>{
      window.fsfflStudioEnabled=false;
      window.fsfflPlayerIntelligence.open('qb');
    });
    assert.equal(await tabs.locator('[data-pi-tab]').count(),4);
    await tabs.locator('[data-pi-tab=methods]').click();
    assert.match(await page.locator('[data-pi-panel=methods]').innerText(),/Raw Shapley audit/i);
    assert.deepEqual(errors,[]);
    await page.close();
    console.log(width+'px passed');
  }
}finally{await browser.close()}
