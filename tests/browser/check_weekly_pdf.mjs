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
