import assert from 'node:assert/strict';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';
const require=createRequire(import.meta.url);
const {chromium,webkit,devices}=require(path.join(process.env.WEEKLY_PLAYWRIGHT_DIR,'node_modules/playwright'));
const root='src/fsffl/product/static/';
const assets=await Promise.all(['reports.js','weekly_report.js','weekly_pdf.js','vendor/html2canvas-1.4.1.min.js'].map(name=>readFile(root+name,'utf8')));
const issue=JSON.parse(await readFile(process.argv[2],'utf8'));
const final=Boolean(issue.playoff.final);
const playoffOnly=issue.ranking_phase==='playoffs';
// Capture the approved complete semifinal issue without keying it to a year or league.
const fullSemifinal=playoffOnly && issue.playoff.round_label==='Semifinals'
  && issue.teams.length===12 && issue.recap.length===2 && issue.draft_board?.rows.length===12;
const semifinalPages=['The recap','The bracket','The Weekly Hardware','The draft board',
  'Next on the clock','Offseason notebook'];
const verifiedSlots=issue.draft_board.rows.filter(row=>Number.isInteger(row.slot)&&['official','settled'].includes(row.status)).length;
const out=process.argv[3];
await mkdir(out,{recursive:true});
let ran=0;
for(const [name,engine,profile] of [
  ['chromium',chromium,{viewport:{width:390,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true}],
  ['webkit',webkit,devices['iPhone 14']],
]){
  if(process.env.WEEKLY_ONLY_BROWSER && name!==process.env.WEEKLY_ONLY_BROWSER)continue;
  const browser=await engine.launch(name==='chromium'&&process.env.WEEKLY_CHROMIUM_BIN?
    {headless:true,executablePath:process.env.WEEKLY_CHROMIUM_BIN,args:['--no-sandbox']}:{headless:true});
  try {
    for(const width of [320,390,430]){
      const page=await browser.newPage({...profile,viewport:{width,height:844}});
      await page.setContent('<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><body></body>');
      for(const content of assets) await page.addScriptTag({content});
      page.on('pageerror',e=>console.error(e));
      page.on('console',msg=>{if(msg.type()==='warning')console.warn(msg.text());});
      await page.evaluate(async issue=>{
        document.body.innerHTML='<div id="generic-screen"><div class="panel"></div></div>';
        window.state={route:'reports',context:{league_id:'sample'}};
        window.fsfflStudioEnabled=true;
        window.fsfflMobile={link:()=>''};
        window.fsfflWeeklyCover=()=>{};
        window.lazyProductScript=async key=>{if(!window[key])throw Error(key);};
        window.api=async (url,opts)=>{
          if(url!=='/api/reports/weekly'||opts.method!=='POST')throw Error(url);
          return issue;
        };
        chooseReportKind('library');
        document.querySelector('[data-report-kind="weekly"]').click();
      },issue);
      await page.waitForSelector('.weekly-edition',{timeout:4000});
      await page.evaluate(issue=>{
        const article=document.querySelector('.weekly-edition');
        window.exportedWeekly=[];
        // Real playoff copy includes longer cover and recap lines plus lineup watch.
        // Exercise layout pressure without committing a private league publication.
        if (issue.ranking_phase==='final') {
          const deck=article.querySelector('.weekly-cover-deck');
          deck.textContent+=' The top two seeds are watching to see who earns the trip.';
          for (const copy of article.querySelectorAll('.weekly-game-recap .weekly-recap-take')) {
            copy.textContent+=' The final score mattered for seeding as well as the standings.';
          }
          for (const row of article.querySelectorAll('.weekly-postseason-matchups .weekly-game-list .weekly-card')) {
            if (!row.querySelector('.weekly-matchup-note')) {
              const watch=document.createElement('p');
              watch.className='weekly-matchup-note';
              watch.textContent='Lineup watch · The starting quarterback and lead receiver vs. the projected starters on the other side.';
              row.querySelector('.weekly-matchup-detail').before(watch);
            }
          }
        }
        const draw=window.html2canvas;
        window.html2canvas=(section,options)=>{
          const footer=section.querySelector('.weekly-running-foot');
          const body=section.querySelector('section');
          window.exportedWeekly.push({width:section.scrollWidth, gap:footer.getBoundingClientRect().top-body.getBoundingClientRect().bottom,
            heading:section.querySelector('section')?.dataset.weeklySection,
            height:options.height, draftCells:section.querySelectorAll('.weekly-draft-wide td').length});
          return draw(section,options);
        };

      },issue);
      if(final && width===320){
        const stories=await page.evaluate(issue=>{
          const copy=structuredClone(issue), game=copy.matchups[0];
          const field=[game.a,game.b].map(id=>copy.teams.find(t=>t.id===id));
          const root=document.createElement('div');
          const cover=()=>{
            root.innerHTML=weeklyReportMarkup(copy);
            return root.querySelector('.weekly-cover h3').textContent;
          };
          copy.playoff.final.meetings=[{week:1,scores:[110,100]},{week:5,scores:[120,100]}];
          field[0].points_per_game=110;
          field[1].points_per_game=100;
          const sweep=cover();
          copy.playoff.final.meetings[1].scores.reverse();
          const split=cover();
          copy.playoff.final.meetings=[];
          const fresh=cover();
          const finalists=field.map(t=>t.name);
          const board={season:2028,rows:finalists.map(origin=>({
            origin,status:'projected',slot:null,owners:['Owner','Owner','Owner']
          }))};
          const draft=()=>weeklyDraftBoard(board,reportEsc,'',finalists);
          const same=draft();
          board.rows[0].owners[0]=null;
          const unknown=draft();
          board.rows[0].owners[0]='Other';
          return {sweep,split,fresh,same,unknown,different:draft()};
        },issue);
        assert.equal(new Set([stories.sweep,stories.split,stories.fresh]).size,3);
        assert.match(stories.same,/owns both finalists/);
        assert.doesNotMatch(stories.unknown+stories.different,/owns both finalists/);
        const variants=await page.evaluate(issue=>{
          const copy=JSON.parse(JSON.stringify(issue));
          copy.playoff.final.starters=null;
          copy.playoff.title_race.provisional=true;
          copy.matchups[0].a_scoring=copy.matchups[0].b_scoring=null;
          const root=document.createElement('div');
          root.innerHTML=weeklyReportMarkup(copy);
          const provisional=root.querySelector('.wf-match').textContent;
          copy.playoff.title_race=null;
          root.innerHTML=weeklyReportMarkup(copy);
          return [provisional,root.querySelector('.wf-match').textContent];
        },issue);
        assert.match(variants[0],/Provisional · limited bench coverage/);
        assert.match(variants[1],/Title odds unavailable/);
        assert.match(variants[1],/No qualified single-game forecast/);
        assert.doesNotMatch(variants[1],/title chance|Projected legal starters/);
      }
      if(!final)assert.equal(await page.locator('.weekly-bracket-cover span').count(),issue.matchups.length+issue.playoff.byes.length);
      assert.equal(await page.getByRole('heading',{name:'The rest of the field',exact:true}).count(),playoffOnly?0:1);
      assert.equal(await page.getByRole('heading',{name:'The chase',exact:true}).count(),0);
      if(final){
        const sections=await page.locator('.weekly-edition > section').evaluateAll(rows=>rows.map(row=>row.dataset.weeklySection));
        assert.deepEqual(sections,['Championship edition','The week that was','The final','Finalist profile',
          'Finalist profile','The draft board','Next on the clock','Offseason notebook']);
        assert.equal(await page.locator('.wf-bar').count(),Object.keys(issue.playoff.final.starters?.slots||{}).length);
        assert.equal(await page.locator('.wf-players').count(),Object.keys(issue.playoff.final.starters?.slots||{}).length);
        assert.equal(await page.locator('.weekly-exits .weekly-card').count(),2);
        assert.equal(await page.locator('.weekly-briefs .weekly-card').count(),8);
        assert.deepEqual(issue.offseason.map(r=>r.team_id).sort(),[...issue.playoff.eliminated].sort());
        assert.equal(await page.locator('.weekly-order,.weekly-profile,.weekly-movement').count(),0);
      }else if (playoffOnly) {
        const sections=await page.locator('.weekly-edition > section').evaluateAll(rows=>rows.map(row=>row.dataset.weeklySection));
        if (fullSemifinal) {
          assert.deepEqual(sections,semifinalPages);
          assert.equal(await page.locator('.weekly-exits .weekly-card').count(),2);
          assert.equal(await page.locator('.weekly-briefs .weekly-card').count(),6);
          const losers=issue.recap.map(g=>g.a_points>g.b_points?g.b:g.a);
          assert.deepEqual(issue.offseason.filter(r=>r.newly_out).map(r=>r.team_id).sort(),losers.sort());
        }
        assert.deepEqual(sections.slice(0,2),['The recap','The bracket']);
        assert.equal(await page.locator('.weekly-hardware .weekly-run').count(),issue.recap.length);
        const recap=await page.locator('.weekly-game-recap').innerText();
        assert.doesNotMatch(recap,/points (above|below) its regular-season average|chip away/i);
        if (issue.playoff.champion) {
          assert.match(recap,/wins the \d+ championship/);
          assert.equal(await page.locator('.weekly-title-race').count(),0);
        }
        if (issue.playoff.round_label==='Semifinals') {
          assert.match(await page.locator('.weekly-stakes').innerText(),/meet in Week \d+ for the championship/);
        }
        assert.equal(await page.locator('.weekly-last-meeting').count(),
          issue.matchups.filter(g=>g.last_meeting).length);
        assert.equal(await page.locator('.weekly-path-scores .weekly-bracket-winner').count(),
          issue.playoff.rounds.flatMap(round=>round.games).filter(g=>g.winner).length);
        assert.equal(await page.locator('.weekly-offseason .weekly-card').count(),issue.offseason.length);
        if (issue.playoff.round_label==='Semifinals') {
          assert.deepEqual(issue.offseason.map(r=>r.team_id).sort(),[...issue.playoff.eliminated].sort());
          const names=async selector=>page.locator(selector+' .weekly-card h4').allTextContents();
          assert.deepEqual(await names('.weekly-exits'),issue.offseason.filter(r=>r.newly_out).map(r=>r.team));
          assert.deepEqual(await names('.weekly-briefs'),issue.offseason.filter(r=>!r.newly_out).map(r=>r.team));
          assert.equal(await page.locator('.weekly-exits .weekly-splits').count(),issue.offseason.filter(r=>r.records).length);
          assert.deepEqual(sections.slice(-2),['Next on the clock','Offseason notebook']);
        } else {
          assert.ok(issue.offseason.length<=4);
        }
        const unprojected=issue.matchups.filter(g=>!g.a_scoring||!g.b_scoring);
        assert.equal(await page.locator('.weekly-form-card').count(),unprojected.length);
        assert.equal(await page.locator('.weekly-title-key b').count(),
          issue.playoff.title_race ? issue.matchups.length*2 : 0);
        if (unprojected.length) {
          assert.doesNotMatch(await page.locator('.weekly-form-card').first().innerText(), /On the schedule|chip away|—/i);
          assert.equal(await page.locator('.weekly-form-card .weekly-week-strip').count(),
            issue.missing_weeks.length?0:unprojected.length);
        }
        if (issue.league === 'Playoff Weekly | Sample league' && issue.preview_week) {
          assert.equal(await page.locator('.weekly-title-key b').count(),issue.matchups.length*2);
          assert.equal(await page.locator('.weekly-draft-hand').count(),issue.offseason.length);
          assert.equal(await page.locator('.weekly-postseason-matchups .weekly-distribution img').count(),
            issue.matchups.length-unprojected.length);
        }
        assert.equal(await page.locator('.weekly-order, .weekly-profile, .weekly-movement, .weekly-landscape').count(),0);
        assert.doesNotMatch(await page.locator('.weekly-edition').innerText(),/power rankings|power points|Power \/ 100|#\d+ ·/i);
      } else {
        assert.equal(await page.getByText('Final power rankings',{exact:true}).count(),3);
        assert.equal(await page.locator('.weekly-game-recap .weekly-card').count(),6);
        assert.equal(await page.locator('.weekly-offseason .weekly-card').count(),issue.playoff.eliminated.length);
        assert.equal(await page.locator('.weekly-postseason-matchups .weekly-distribution img').count(),2);
      }
      const grid=page.locator('.weekly-draft-mobile td:visible');
      assert.equal(await grid.count(),36);
      assert.equal(await page.locator('.weekly-draft-wide td:visible').count(),0);
      assert.equal(await page.locator('.weekly-draft-mobile [data-pick-slot]:visible').count(),verifiedSlots*3);
      if (issue.league === 'Playoff Weekly | Sample league') {
        assert.equal(verifiedSlots,({14:6,15:8,16:10,17:12})[issue.recap_week]);
      }
      if(final){
        const owners=await page.locator('.weekly-draft-mobile table:visible').evaluateAll(tables=>
          tables.flatMap(t=>Array.from(t.rows[0].cells).slice(1).map((cell,i)=>[cell.textContent,
            Array.from(t.rows).slice(1).map(r=>r.cells[i+1].querySelector('strong').textContent)])));
        assert.deepEqual(Object.fromEntries(owners),Object.fromEntries(issue.draft_board.rows.map(r=>[r.origin,r.owners])));
      }
      for (const row of issue.draft_board.rows.filter(r=>[7,8].includes(r.slot))) {
        for (const [round,owner] of row.owners.entries()) {
          const mark=(round+1)+'.0'+row.slot;
          const cell=page.locator('.weekly-draft-mobile td:visible').filter({hasText:mark});
          assert.equal(await cell.count(),1);
          assert.equal(await cell.locator('strong').textContent(),owner);
        }
      }
      assert.equal(await page.locator('.weekly-draft-mobile table[data-locked=false] [data-pick-slot]').count(),0);
      assert.equal(await page.locator('.weekly-profile .weekly-posture').count(),playoffOnly?0:12);
      if (!playoffOnly && issue.league === "Playoff Weekly | Sample league") {
        assert.equal(await page.locator('.weekly-profile-rank .weekly-movement').count(),12);
        assert.equal(await page.locator('.weekly-profile-rank .weekly-movement.up').count(),1);
        assert.equal(await page.locator('.weekly-profile-rank .weekly-movement.down').count(),1);
        assert.equal(await page.locator('.weekly-profile-rank .weekly-movement').filter({hasText:'No change'}).count(),10);
        assert.equal(await page.locator('.weekly-profile-detail').count(),12);
        assert.match(await page.locator('.weekly-profile-detail').first().innerText(),/pass Out of Office for No\. 1\. Last week’s projections favored Out of Office;.*fantasy points/);
        for (const line of await page.locator('.weekly-profile-detail').allInnerTexts()) {
          assert.doesNotMatch(line,/power points|power-score|strongest ranking input/i);
        }

      }
      assert.equal(await page.locator('.weekly-draft-mobile [data-pick-slot]').filter({hasText:'2.02'}).count(),
        Number(issue.draft_board.rows.some(row=>row.slot===2)));
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      if(final && width===430){
        // Stress long franchise names on the two most constrained spreads.
        await page.evaluate(()=>{
          for(const node of document.querySelectorAll('.weekly-draft-grid strong,.weekly-final strong')){
            node.append(' Football Club');
          }
        });
        await page.getByRole('button',{name:'Save PDF'}).click();
        await page.getByRole('link',{name:'Open PDF'}).waitFor({timeout:90000});
        const sizes=await page.evaluate(()=>window.exportedWeekly.map(p=>[p.width,p.height]));
        assert.deepEqual(sizes,Array.from({length:8},()=>[640,960]));
      }
      if(width===390){
        if (issue.playoff.round_label==='Semifinals' && playoffOnly) {
          for(const kind of ['exits','briefs']) {
            await page.locator('.weekly-'+kind).screenshot({path:out+'/'+name+'-'+kind+'.png'});
          }
        }
        if (playoffOnly&&!final) {
          await page.locator('[data-weekly-section="The bracket"]').screenshot({path:out+'/'+name+'-bracket.png'});
        }
        await page.locator('.weekly-draft').screenshot({path:out+'/'+name+'-draft-board.png'});
        await page.getByRole('button',{name:'Save PDF'}).click();
        const link=page.getByRole('link',{name:'Open PDF'});
        await link.waitFor({timeout:90000});
        const blocks=await page.locator('.weekly-edition > section').count(); // cover shares page one
        if(final){
          const href=await link.getAttribute('href');
          assert.match(href,/^blob:/);
          assert.equal(await link.getAttribute('target'),'_blank');
        }
        if (fullSemifinal) {
          assert.deepEqual(await page.evaluate(()=>window.exportedWeekly.map(x=>x.heading)),semifinalPages);
        }
        if(final) {
          const metrics=await page.evaluate(()=>window.exportedWeekly);
          console.log(name+' final sheet metrics',JSON.stringify(metrics));
          assert.ok(metrics.every(m=>m.width===640&&m.gap>=-0.5),'content must fit between the rails');
        }
        const draft=(await page.evaluate(()=>window.exportedWeekly)).filter(row=>row.heading==='The draft board');
        assert.deepEqual(draft.map(row=>row.draftCells),[36]);
        assert.ok(draft[0].height<=961,'three-round draft board fits at native print size: '+draft[0].height);
        const heights=(await page.evaluate(()=>window.exportedWeekly)).map(x=>x.height);
        assert.ok(heights.every(height=>height<=961),'pages must not be shrunk: '+heights.join('/'));
        console.log(name+' page heights: '+JSON.stringify(heights));
        const encoded=await page.evaluate(async href=>{
          const reader=new FileReader();
          const done=new Promise((resolve,reject)=>{reader.onload=()=>resolve(reader.result);reader.onerror=reject;});
          reader.readAsDataURL(await (await fetch(href)).blob());
          return done;
        },await link.getAttribute('href'));
        const pdf=Buffer.from(encoded.split(',')[1],'base64');
        assert.equal(pdf.subarray(0,8).toString(),'%PDF-1.4');
        assert.equal((pdf.toString('latin1').match(/\/Type \/Page\b/g)||[]).length,blocks);
        assert.equal((pdf.toString('latin1').match(/\/Width 1280 \/Height 1920 \/Filter \/DCTDecode/g)||[]).length,blocks,
          'every embedded page is rendered at the same native aspect ratio');
        assert.equal(await page.locator('iframe[title="Weekly PDF layout"]').count(),0);
        await writeFile(out+'/'+name+'-playoff-weekly.pdf',pdf);
        console.log(name+': '+blocks+' fixed pages with one draft board and no mobile overflow');
      }
      await page.close();
    }
    ran++;
  } finally {
    await browser.close();
  }
}
assert.ok(ran);
