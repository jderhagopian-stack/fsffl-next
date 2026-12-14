import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
const require=createRequire(import.meta.url);
const {chromium,webkit,devices}=require(path.join(process.env.WEEKLY_PLAYWRIGHT_DIR,'node_modules/playwright'));
const staticDir='src/fsffl/product/static/';
const css=await readFile(staticDir+'season_annual.css','utf8');
const scripts=['reports.js','season_annual.js','weekly_pdf.js','review_pdf.js','vendor/html2canvas-1.4.1.min.js'];
const output=process.env.REVIEW_MAGAZINE_OUTPUT||'review-magazine-artifacts';
await mkdir(output,{recursive:true});
const fixture=JSON.parse(process.env.REVIEW_MAGAZINE_FIXTURE ? await readFile(process.env.REVIEW_MAGAZINE_FIXTURE,'utf8') :
  execFileSync('python3',['tests/browser/make_review_magazine_fixtures.py'],{encoding:'utf8'}));
assert.notEqual(fixture[0].editorial.cover.title,fixture[1].editorial.cover.title);
for(const [engine,browserType,context] of [['chromium',chromium,{viewport:{width:390,height:844}}],['webkit',webkit,devices['iPhone 14']]]){
  if(process.env.REVIEW_ENGINE&&process.env.REVIEW_ENGINE!==engine)continue;
  const browser=await browserType.launch({headless:true,...(engine==='chromium'&&process.env.REVIEW_CHROME?{executablePath:process.env.REVIEW_CHROME}:{})});
  try{
    const page=await browser.newPage(context),errors=[];
    page.on('pageerror',error=>errors.push(String(error)));
    await page.setContent('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><main id="generic-screen"><div class="panel"></div></main>');
    await page.evaluate(css=>{
      window.state={context:{league_id:'review-test',season:2026},route:'reports'};
      window.fixture={};
      window.requests=[];
      window.fetch=(url)=>url==='/static/season_annual.css'?Promise.resolve(new Response(css)):Promise.reject(Error('Unexpected request'));
      window.api=async (url,opts)=>{requests.push([url,opts.method]); return structuredClone(fixture);};
      window.lazyProductScript=async name=>{if(!window[name])throw Error('Missing '+name);};
    },css);
    for(const file of scripts)await page.addScriptTag({content:await readFile(staticDir+file,'utf8')});
    await page.evaluate(()=>{
      const planner=window.fsfflReviewLayout;
      window.fsfflReviewLayout=(article,issue,style)=>{
        const layout=planner(article,issue,style);
        const plan=layout.plan;
        layout.plan=async doc=>{
          try{
            const pages=await plan(doc);
            window.planDigest=pages.map(p=>({text:p.querySelector('main').textContent,counts:[p.querySelectorAll('.yr-teamhead').length,p.querySelectorAll('.yr-trend').length],number:p.querySelector('footer span').textContent, team:p.querySelector('[data-yr-team-page]')?.dataset.yrTeamPage, index:[...p.querySelectorAll('[data-yr-franchise]')].map(a=>[a.dataset.yrFranchise,a.dataset.folio])}));
            return pages;
          }catch(error){window.planError=String(error);throw error;}
        };return layout;
      };
    });
    for(const issue of fixture){
      await page.evaluate(data=>{
        window.fixture=data;window.planError=undefined;window.planDigest=undefined;
        fsfflReportState.kind='review';
        fsfflSeasonAnnual.home('review');
        document.querySelector('.sa-controls input').value=data.season;
        document.querySelector('form.sa-controls').requestSubmit();
      },issue);
      await page.locator('[data-sa-pdf]').waitFor();
      assert.equal(await page.locator('.yr-team').count(),issue.teams.length);
      assert.equal(await page.locator('.yr-desk').count(),issue.teams.length);
      assert.equal(await page.locator('.yr-mast h2').textContent(),issue.editorial.cover.title);
      assert.equal(await page.locator('.yr-mast .yr-index a').count(),issue.teams.length);
      const tags=await page.locator('.yr-series-name').evaluateAll(nodes=>nodes.map(n=>n.lastChild.textContent));
      assert.equal(new Set(tags).size,issue.teams.length);
      assert.ok(tags.every(t=>t.length>=1&&t.length<=4));
      assert.equal(await page.locator('.yr-award-breakout').count(),issue.teams.length);
      assert.equal(await page.locator('.yr-award-bust').count(),issue.teams.length);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
      await page.locator('.yr-mast .yr-index a').nth(1).click();
      assert.ok(page.url().endsWith('#sa-yr-team-1'));
      if(engine==='chromium'){
        await page.locator('.yr-mast').screenshot({path:`${output}/${issue.season}-cover.png`});
        await page.locator('.yr-desk').first().screenshot({path:`${output}/${issue.season}-desk.png`});
      }
      await page.locator('[data-sa-pdf]').click();
      await page.waitForFunction(()=>!!window.planError||!!document.querySelector('.weekly-pdf-status a, .weekly-pdf-status [download]')||document.querySelector('.weekly-pdf-status')?.textContent.includes('didn’t'),null,{timeout:120000});
      const diag=await page.evaluate(()=>({error:window.planError,digest:window.planDigest,text:document.querySelector('.weekly-pdf-status')?.textContent,requests}));
      assert.equal(diag.error,undefined,diag.error);
      const link=page.getByRole('link',{name:'Open PDF',exact:true});
      await link.waitFor({timeout:10000});
      assert.equal(diag.requests.at(-1)[0],'/api/reports/annual/review/'+issue.season+'?edition=magazine');
      assert.equal(diag.requests.length,fixture.indexOf(issue)+1);
      assert.equal(diag.digest.reduce((n,p)=>n+p.counts[1],0),issue.teams.length);
      assert.equal(diag.digest.reduce((n,p)=>n+p.counts[0],0),issue.teams.length);
      assert.ok(diag.digest[0].text.includes(issue.editorial.cover.title));
      assert.ok(diag.digest[0].text.includes(issue.editorial.cover.body));
      const folios=new Map(diag.digest.flatMap((p,i)=>p.team===undefined?[]:[[p.team,String(i+1)]]));
      const indexLinks=diag.digest.flatMap(p=>p.index);
      assert.equal(indexLinks.length,issue.teams.length*2);
      for(const [id,folio] of indexLinks) assert.equal(folio,folios.get(id));
      for(const story of issue.editorial.ledger) assert.ok(diag.digest.some(p=>p.text.includes(story.title)&&p.text.includes(story.detail)));
      for(const f of Object.values(issue.editorial.profiles)){
        assert.ok(diag.digest.some(p=>p.text.includes(f.question)&&p.text.includes(f.questionWhy)));
        for(const award of f.awards) assert.ok(diag.digest.some(p=>p.text.includes(award.label)&&p.text.includes(award.detail)));
        for(const card of f.desk){
          const textParts=card.impact ? [card.title,card.impact,...card.received,...card.sent] : [card.title,card.body];
          assert.ok(diag.digest.some(p=>textParts.every(part=>p.text.includes(part))));
        }
      }
      const encoded=await link.evaluate(a=>new Promise((resolve,reject)=>{
        const request=new XMLHttpRequest(); request.open('GET',a.href); request.responseType='blob';
        request.onload=()=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);
          reader.onerror=reject;reader.readAsDataURL(request.response);};
        request.onerror=reject;request.send();
      }));
      const bytes=Buffer.from(encoded,'base64');
      assert.equal(bytes.subarray(0,5).toString(),'%PDF-');
      assert.equal((bytes.toString('latin1').match(/\/Type \/Page\b/g)||[]).length,diag.digest.length);
      assert.equal(await page.locator('iframe').count(),0);
      await writeFile(`${output}/${issue.season}-${engine}.pdf`,bytes);
      console.log(engine,issue.season,diag.digest.length,'pages',bytes.length,'bytes');
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
}
