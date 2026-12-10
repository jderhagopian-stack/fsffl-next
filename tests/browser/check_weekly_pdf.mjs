import assert from 'node:assert/strict';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium, webkit, devices } = require(path.join(process.env.WEEKLY_PLAYWRIGHT_DIR, 'node_modules/playwright'));
const staticDir = 'src/fsffl/product/static/';
const [weekly, exporter, renderer, fixture] = await Promise.all([
  staticDir + 'weekly_report.js',
  staticDir + 'weekly_pdf.js',
  staticDir + 'vendor/html2canvas-1.4.1.min.js',
  'tests/browser/weekly_print_fixture.js',
].map(p => readFile(p, 'utf8')));
const generated = fixture.slice(0, fixture.indexOf('window.print='));
assert.ok(generated.includes('weeklyReportMarkup(issue)'));
const bootstrap = `
  window.print = () => { throw new Error('Native print must not be invoked'); };
  const button = document.querySelector('[data-print-weekly]');
  button.onclick = () => window.fsfflSaveWeeklyPdf(document.querySelector('.weekly-edition'), button);
`;
await mkdir('weekly-pdf-artifacts', {recursive:true});
const html = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><body>' +
  [weekly, exporter, renderer, generated, bootstrap].map(s => '<script>' + s + '</script>').join('');
for (const [name, engine, options] of [
  ['chromium', chromium, { viewport: {width:390,height:844}, deviceScaleFactor:3 }],
  ['webkit', webkit, devices['iPhone 14']],
]) {
  const browser = await engine.launch({headless:true});
  try {
    const page = await browser.newPage(options);
    await page.setContent(html);
    await page.getByRole('button',{name:'Save PDF'}).click();
    const link = page.getByRole('link',{name:'Open PDF'});
    await link.waitFor({timeout:60000});
    const data = await page.evaluate(async () => {
      const a = document.querySelector('a.weekly-print');
      const answer = await fetch(a.href);
      return {type:answer.headers.get('content-type'),bytes:Array.from(new Uint8Array(await answer.arrayBuffer()))};
    });
    assert.equal(data.type,'application/pdf');
    const pdf=Buffer.from(data.bytes);
    assert.ok(pdf.length > 100000, 'non-empty charts and text rendered');
    assert.equal(pdf.subarray(0,8).toString(),'%PDF-1.4');
    assert.equal((pdf.toString('latin1').match(/\/Type \/Page\b/g)||[]).length,11);
    assert.equal(await page.locator('iframe[title="Weekly PDF layout"]').count(),0);
    await writeFile('weekly-pdf-artifacts/'+name+'.pdf',pdf);
    console.log(name + ': 11 fixed pages from the Save PDF control');
  } finally {
    await browser.close();
  }
}


const reports = await readFile(staticDir+'reports.js','utf8');
const annualFixture = `
  const state={context:{league_id:'fixture',season:2025},route:'reports'};
  const issue={league:'FSFFL PDF fixture',season:2025,cutoff:'2025-12-09T14:00Z',counts:{player:72,pick:36},
    faab_dollars:0,participating:12,
    ledger:Array.from({length:36},(_,i)=>{
      const n=String(i+1).padStart(2,'0');
      return {date:'2025-'+String(1+Math.floor(i/4)).padStart(2,'0')+'-'+String(1+i%4).padStart(2,'0'),
        theme:'Ordinary deal',headline:'Trade '+n,one_liner:'Both franchises swapped assets.',argument:'Reasoning for trade '+n+'.',
        sides:[{team:'Franchise '+(1+i%12),received:['Player '+n,'2027 round 2 (own)'],season:['NICE',
        'BODY-MARKER-'+n+' A roster change with two sides. '.repeat(4)],dynasty:['FAIR','Future scoring expected to hold.'],onward:[]},
        {team:'Franchise '+(1+(i+1)%12),received:['Return '+n],season:['FAIR','Season comparison for the other side.'],
          dynasty:['NICE','Second forecast compared with original holding.'],onward:[]}]};
    })
  };
  const api=async(path,options)=>{
    if(path!=='/api/reports/trade-season'||options?.method!=='POST')throw new Error('unexpected request');
    return issue;
  };
  const lazyProductScript=async(name,path)=>{if(name!=='fsfflSaveTradePdf'||path!=='/static/weekly_pdf.js'||
      !window[name])throw new Error('exporter not available');};
  window.print=()=>{throw new Error('Native print must not be used for Save PDF');};
  window._annualDigest=[];
  const draw=window.html2canvas;
  window.html2canvas=async(section,options)=>{
    const doc=section.ownerDocument;
    const body=section.querySelector('.pdf-body').getBoundingClientRect();
    const footer=section.querySelector('.pdf-footer').getBoundingClientRect();
    if(footer.top+0.5<body.bottom||footer.bottom>934.5)throw new Error('content clips');
    if(options.height!==960||options.width!==640)throw new Error('uneven raster page size');
    const tables=[...section.querySelectorAll('table.ranking')];
    if(tables.some(table=>table.getBoundingClientRect().height<30))throw new Error('hidden scorecard');
    window._annualDigest.push({
      boards:tables.map(table=>table.getAttribute('aria-label')),
      ids:[...section.querySelectorAll('.deal[data-deal-index]')].map(node=>node.dataset.dealIndex),
      bodies:section.innerText.match(/BODY-MARKER-\\d{2}/g)||[],
      closing:section.innerText.includes('Everybody thinks they cooked.'),
      controls:section.querySelectorAll('.annual-export-controls,.ledger-filter,.scorecard-switch').length,
    });
    return draw(section,options);
  };
  fsfflReportState.kind='trades';
  generateTradeEdition();
`;
const annualHtml = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">' +
  '<body><main id="generic-screen"><div class="panel"></div></main>' +
  [reports, exporter, renderer, annualFixture].map(script=>'<script>'+script+'</script>').join('');
await mkdir('trade-annual-pdf-artifacts',{recursive:true});
for (const [name, engine, options] of [
  ['chromium',chromium,{viewport:{width:390,height:844}}],
  ['webkit',webkit,devices['iPhone 14']],
]) {
  const browser=await engine.launch({headless:true});
  try {
    const page=await browser.newPage(options);
    await page.setContent(annualHtml);
    const annual=page.locator('article.annual');
    await annual.locator('#annual-franchise').selectOption('Franchise 1');
    await annual.locator('[data-score-view="dynasty"]').click();
    assert.ok(await annual.locator('.deal[hidden]').count()>0);
    assert.equal(await annual.locator('.deal[open]').count(),0);
    await annual.getByRole('button',{name:'Save PDF'}).click();
    const link=annual.getByRole('link',{name:'Open PDF'});
    await link.waitFor({timeout:90000});
    assert.match(await link.getAttribute('href'),/^blob:/);
    assert.equal(await link.getAttribute('target'),'_blank');
    const {data,type,digest}=await page.evaluate(async()=>{
      const url=document.querySelector('a.cover-action').href, result=await fetch(url);
      return {data:Array.from(new Uint8Array(await result.arrayBuffer())),
        type:result.headers.get('content-type'),digest:window._annualDigest};
    });
    assert.equal(type,'application/pdf');
    const pdf=Buffer.from(data);
    assert.ok(pdf.length>100000);
    assert.equal(pdf.subarray(0,8).toString(),'%PDF-1.4');
    assert.equal((pdf.toString('latin1').match(/\/Type \/Page\b/g)||[]).length,digest.length);
    assert.deepEqual(digest.flatMap(p=>p.ids),Array.from({length:36},(_,i)=>String(i)));
    assert.equal(new Set(digest.flatMap(p=>p.bodies)).size,36);
    assert.equal(digest.flatMap(p=>p.bodies).length,36);
    assert.deepEqual(digest.flatMap(p=>p.boards),['2025 fantasy lineup','Dynasty outlook']);
    assert.equal(digest.at(-1).closing,true);
    assert.equal(digest.reduce((n,p)=>n+p.controls,0),0);
    assert.equal(await page.locator('iframe[title="Trade Annual PDF layout"]').count(),0);
    assert.ok(await annual.locator('.deal[hidden]').count()>0);
    assert.equal(await annual.locator('.deal[open]').count(),0);
    assert.equal(await annual.locator('.scorecard').getAttribute('data-view'),'dynasty');
    assert.equal(await annual.getByRole('button',{name:'Print',exact:true}).count(),1);
    await writeFile('trade-annual-pdf-artifacts/'+name+'.pdf',pdf);
    console.log(name+': '+digest.length+' Trade Annual pages, both scorecards and all 36 deal bodies exactly once');
  } finally {
    await browser.close();
  }
}
