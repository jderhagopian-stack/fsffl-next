import assert from 'node:assert/strict';
import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';

const require = createRequire(import.meta.url);
const {chromium, webkit, devices} = require(path.join(process.env.WEEKLY_PLAYWRIGHT_DIR, 'node_modules/playwright'));
process.on('uncaughtException', error => {
  console.error('::error::' + String(error.stack).slice(0,800).replaceAll('\n','%0A'));
  process.exitCode=1;
});
const dir = 'src/fsffl/product/static/';
const output = 'review-pdf-artifacts';
await mkdir(output, {recursive:true});
const scripts = await Promise.all(['reports.js','season_annual.js','weekly_pdf.js','review_pdf.js',
  'vendor/html2canvas-1.4.1.min.js'].map(file => readFile(dir + file, 'utf8')));
const css = await readFile(dir + 'season_annual.css', 'utf8');

function fixture(stress) {
  const names = ['Harbor Lights','Iron City','Fourth & Pine','Golden Gate','Union Eleven','Pacific Rush',
    'Lake Effect','The Aviators','Piedmont Foxes','River Kings','Redwood Athletic','Southside'];
  if (stress) {
    for (let i=12;i<22;i++) names.push('The Extraordinary Metropolitan Football Association of Northumberland ' + i);
    names[3] = 'LongUnbrokenName'.repeat(6);
  }
  // Synthetic round-robin scores. Keep the sample's games, record and board
  // consistent so its copy can be checked against the exported charts.
  const scores=names.map((_,i)=>Array.from({length:14},(_,w)=>
    +(183 - 2*i - (w*17+i*13+w*i*7)%68 + w*.13 + i*.02).toFixed(2)));
  if(stress){
    scores[0]=scores[0].map(v=>v+25);
    scores[1]=[...scores[0]].reverse();
  }
  const rotation=names.map((_,i)=>i);
  const games=names.map(()=>[]);
  for(let w=0;w<14;w++){
    rotation.forEach((i,k)=>{
      const j=rotation[names.length-1-k],points=scores[i][w],opposingPoints=scores[j][w];
      games[i].push({team:names[i],week:w+1,points,opposingPoints,opponent:names[j],
        won:points>opposingPoints,tied:points===opposingPoints,margin:+(points-opposingPoints).toFixed(2)});
    });
    rotation.splice(1,0,rotation.pop());
  }
  const highest=rows=>[...rows].sort((a,b)=>b.points-a.points)[0];
  const teams=names.map((name,i)=>{
    const weekly=scores[i],best=highest(games[i]),loss=highest(games[i].filter(g=>!g.won&&!g.tied));
    const wins=games[i].filter(g=>g.won).length, ties=games[i].filter(g=>g.tied).length;
    const allPlay=weekly.reduce((sum,v,w)=>sum+scores.filter(row=>row[w]<v).length/(names.length-1),0);
    const early=games[i].slice(0,7).filter(g=>g.won).length;
    return {id:String(i),name,record:[wins,14-wins-ties,...(ties?[ties]:[])].join('–'),
      points:+weekly.reduce((a,b)=>a+b,0).toFixed(2),allPlay,weekly,best,loss,
      story:{headline:early<wins-early?'A stronger finish':early>wins-early?'A fast start':'An even split',
        body:name+' won '+early+' of the first seven games and '+(wins-early)+' of the last seven.'}};
  });
  teams.sort((a,b)=>b.points-a.points);
  if (stress) {
    assert.equal(teams[0].points,teams[1].points);
    teams[2].story.body=Array.from({length:55},(_,i)=>'Drive '+i+' started deep in their own territory and ended with a score.').join(' ');
    for (const t of teams.slice(-4)) {t.weekly=[];t.story=null;t.loss=t.best;}
  }
  const unlucky=highest(games.flat().filter(g=>g.margin<0));
  return {kind:'review',season:2025,weeks:14,teams,
    final:stress?null:{winner:'Iron City',loser:'Harbor Lights',week:17,points:156.47,against:151.04},
    hardLuck:stress?null:{headline:'A tough Sunday for '+unlucky.team,
      body:unlucky.team+' scored '+unlucky.points.toFixed(2)+' in Week '+unlucky.week+' and still lost to '+unlucky.opponent+'.'},
    closest:stress?null:games.flat().filter(g=>g.won).sort((a,b)=>a.margin-b.margin)[0]};
}

function setup() {
  window.state={context:{league_id:'sample',season:2026},route:'reports'};
  window.calls=[];
  window.api=async(url,options)=>{calls.push([url,options.method]);return structuredClone(sample);};
  window.lazyProductScript=async name=>{if(!window[name]) throw Error('Missing '+name);};
  window.openIssue=async(issue,kind='review')=>{
    window.sample=issue;
    fsfflReportState.kind=kind;
    fsfflSeasonAnnual.home(kind);
    document.querySelector('form.sa-controls').requestSubmit();
  };
  window.print=()=>{throw Error('Unexpected print');};
  window.digest=[];
  window.revoked=[];
  const revoke=URL.revokeObjectURL.bind(URL);
  URL.revokeObjectURL=url=>{revoked.push(url);revoke(url);};
  const draw=window.html2canvas;
  window.html2canvas=async(section,options)=>{
    if (window.fail) throw Error('Test renderer failure');
    const all=(root,selector)=>[...root.querySelectorAll(selector)];
    const texts=(root,selector)=>all(root,selector).map(n=>n.textContent);
    const footer=section.querySelector('footer').innerText;
    const main=section.querySelector('main');
    const rect=section.getBoundingClientRect();
    if (main.getBoundingClientRect().bottom>section.querySelector('footer').getBoundingClientRect().top+.1 ||
        section.scrollWidth>640 || section.scrollHeight>960 || rect.width!==640 || rect.height!==960)
      throw Error('Unsafe review page');
    digest.push({footer,section:section.querySelector('header span').textContent,
      cover:texts(main,'.sa-cover>*:not(.field),.sa-cover+p'),
      rows:all(main,'.sa-row').map(n=>[n.dataset.row,n.textContent,n.querySelector('em').style.width]),
      moments:texts(main,'.sunday>*'),
      profiles:all(main,'.profile').map(n=>({index:Number(n.dataset.team),team:n.querySelector('h3').textContent,
        metrics:texts(n,'.sa-metrics'),copy:texts(n,'.copy>*'),scores:texts(n,'.values b'),
        bars:all(n,'.bars i').map(b=>b.style.height)}))});
    const [number,total] = section.querySelector('footer span').textContent.split('/').map(Number);
    if(window.pause && number===total) {
      window.pause=false;
      await new Promise(resolve=>window.resume=resolve);
    }
    return draw(section,options);
  };
}

function verify(source, pages, issue) {
  assert.deepEqual(pages[0].cover,source.cover);
  assert.equal(pages[0].rows.length,0);
  assert.deepEqual(pages.flatMap(p=>p.rows),source.rows);
  assert.deepEqual(pages.flatMap(p=>p.moments),source.moments);
  const profiles=pages.flatMap(p=>p.profiles);
  assert.deepEqual(profiles.filter(p=>p.metrics.length).map(p=>p.team),issue.teams.map(t=>t.name));
  assert.deepEqual(profiles.map(p=>p.index),profiles.map(p=>p.index).sort((a,b)=>a-b));
  issue.teams.forEach((team,i)=>{
    const parts=profiles.filter(p=>p.index===i);
    assert.ok(parts.every(p=>p.team===team.name));
    assert.deepEqual(parts.flatMap(p=>p.metrics),source.profiles[i].metrics);
    assert.equal(parts.flatMap(p=>p.copy).join(' '),source.profiles[i].copy.join(' '));
    assert.deepEqual(parts.flatMap(p=>p.bars),source.profiles[i].bars);
    assert.deepEqual(parts.flatMap(p=>p.scores),team.weekly.map((v,w)=>'W'+(w+1)+v.toFixed(2)));
  });
  pages.forEach((p,i)=>{
    assert.ok(p.footer.replace(/\s/g,'').endsWith((i+1)+'/'+pages.length));
    assert.ok(p.cover.length+p.rows.length+p.moments.length+p.profiles.length);
  });
  if(!issue.final){
    assert.ok(pages[0].cover.includes('The championship result is unverified.'));
    assert.ok(pages[0].cover.includes('A tie for the scoring crown'));
    assert.ok(pages.filter(p=>p.rows.length).length>1);
    assert.ok(profiles.filter(p=>p.index===2).length>1);
    assert.ok(pages.some(p=>p.profiles.length===2));
  }
}

const plans=new Map();
for (const [name,engine,options] of [
  ['chromium',chromium,{viewport:{width:1440,height:1000}}],
  ['webkit',webkit,devices['iPhone 14']]
]) {
  if(process.env.REVIEW_ENGINE && process.env.REVIEW_ENGINE!==name)continue;
  const browser=await engine.launch({headless:true,...(name==='chromium' && process.env.REVIEW_CHROME ?
    {executablePath:process.env.REVIEW_CHROME}:{})});
  try {
    const page=await browser.newPage(options);
    const requests=[];
    page.on('pageerror',e=>console.error(e));
    page.on('console',m=>{if(m.type()==='warning')console.log(m.text());});
    // WebKit routes blob: reads through a catch-all request interceptor.
    // Observe network traffic passively so the actual PDF link stays readable.
    page.on('request',r=>{if(!r.url().startsWith('blob:'))requests.push(r.method()+' '+r.url());});
    await page.setContent('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><body><main id="generic-screen"><div class="panel"></div></main>');
    await page.evaluate(style=>{
      const read=window.fetch.bind(window);
      window.fetch=(url,...args)=>url==='/static/season_annual.css' ?
        Promise.resolve(new Response(style)) : read(url,...args);
    },css);
    for(const content of scripts)await page.addScriptTag({content});
    await page.evaluate(setup);
    const save=page.locator('[data-sa-pdf]'), link=page.getByRole('link',{name:'Open PDF',exact:true});
    async function open(issue) {
      await page.evaluate(data=>openIssue(data),issue);
      await save.waitFor();
      await page.fill('.sa-controls input','2024');
      await page.evaluate(()=>window.digest=[]);
    }
    async function ready(){
      await page.waitForFunction(()=>document.querySelector('.weekly-pdf-status')?.textContent.match(/didn’t|On iPhone/),null,{timeout:90000});
      assert.equal(await link.count(),1);
    }
    let opened;
    for (const variant of ['sample','stress','repeat']) {
      if(variant==='repeat')await page.setViewportSize(name==='chromium' ? {width:390,height:844} : {width:1440,height:1000});
      const issue=fixture(variant!=='sample');
      await open(issue);
      const source=await page.evaluate(()=>{
        const root=document.querySelector('.sa-edition');
        const texts=(n,sel)=>[...n.querySelectorAll(sel)].map(e=>e.textContent);
        return {cover:texts(root,'.sa-cover>*,.sa-cover+p'),
          rows:[...root.querySelectorAll('.sa-row')].map((n,i)=>[String(i),n.textContent,n.querySelector('em').style.width]),
          moments:texts(root.children[1],'h3,h4,p:not(.sa-label)'),
          profiles:[...root.querySelectorAll('.sa-dossier')].map(n=>({metrics:texts(n,'.sa-metrics'),copy:texts(n,'h4,p'),
            bars:[...n.querySelectorAll('.sa-trend i')].map(b=>b.style.height)}))};
      });
      const before=requests.length, start=Date.now();
      await save.evaluate(b=>{b.click();b.click();});
      await ready();
      const elapsed=Date.now()-start;
      assert.equal(requests.length,before);
      assert.equal(await page.evaluate(()=>calls.length),['sample','stress','repeat'].indexOf(variant)+1);
      assert.equal(await link.getAttribute('target'),'_blank');
      assert.equal(await page.locator('a[download]').getAttribute('download'),'FSFFL NEXT - Year in Review 2025.pdf');
      if(name==='chromium' && variant==='sample'){
        const download=page.waitForEvent('download');
        await page.locator('a[download]').click();
        assert.equal((await download).suggestedFilename(),'FSFFL NEXT - Year in Review 2025.pdf');
        if(process.env.REVIEW_CHROME){
          // Headful-capable desktop Chrome has an inline viewer. Playwright's
          // default headless shell may instead download the PDF.
          const popup=page.context().waitForEvent('page');
          await link.click();
          opened=await popup;
          await opened.waitForLoadState();
          await page.bringToFront();
          assert.equal(await opened.evaluate(()=>document.contentType),'application/pdf');
        }
      }
      if(opened && variant==='stress'){
        assert.equal(opened.isClosed(),false);
        assert.equal(await opened.evaluate(()=>document.contentType),'application/pdf');
        await opened.close();
      }
      const pages=await page.evaluate(()=>digest);
      verify(source,pages,issue);
      const key=variant==='sample'?'sample':'stress';
      const plan=pages.map(p=>[p.section,p.rows.map(row=>row[0]),p.profiles.map(t=>[t.index,t.metrics.length,t.copy.length,t.scores.length])]);
      if(plans.has(key)) assert.deepEqual(plan,plans.get(key));
      plans.set(key,plan);
      const pdf=Buffer.from(await link.evaluate(async a=>{
        const blob=await (await fetch(a.href)).blob();
        return new Promise(resolve=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.readAsDataURL(blob);});
      }),'base64');
      const raw=pdf.toString('latin1');
      assert.equal((raw.match(/\/Type \/Page\b/g)||[]).length,pages.length);
      assert.equal((raw.match(/\/MediaBox \[0 0 480 720\]/g)||[]).length,pages.length);
      assert.equal((raw.match(/\/Subtype \/Image .*?\/Width 1280 \/Height 1920/g)||[]).length,pages.length);
      assert.equal(await page.locator('iframe').count(),0);
      const report={name,variant,bytes:pdf.length,ms:elapsed,pages};
      console.log('::notice::',name,variant,pdf.length,'bytes',elapsed,'ms',pages.length,'pages');
      await writeFile(output+'/'+name+'-'+variant+'.json',JSON.stringify(report,null,2));
      if (variant!=='repeat') await writeFile(output+'/'+name+'-'+variant+'.pdf',pdf);
    }
    const short=fixture(false);
    short.teams=short.teams.slice(0,2);
    await open(short);
    await page.evaluate(()=>window.pause=true);
    await save.click();
    await page.waitForFunction(()=>!!window.resume);
    await page.evaluate(()=>state.context.league_id='second');
    await open({...short,season:2024});
    await save.click();
    await ready();
    const newer=await link.getAttribute('href');
    const message=await page.locator('[role=status]').innerText();
    await page.evaluate(()=>resume());
    await page.waitForFunction(()=>!document.querySelector('iframe'));
    assert.equal(await link.getAttribute('href'),newer);
    assert.equal(await page.locator('[role=status]').innerText(),message);
    assert.equal(await page.evaluate(h=>revoked.includes(h),newer),false);
    assert.match(message,/2024/);
    await open(short);
    assert.ok(await page.evaluate(h=>revoked.includes(h),newer));
    // An unsplittable masthead cannot publish a partial PDF.
    await page.evaluate(()=>document.querySelector('.sa-cover h3').textContent='Impossible '.repeat(300));
    await save.click();
    await page.waitForFunction(()=>document.querySelector('[role=status]').textContent.includes('retry'));
    assert.equal(await link.count(),0);
    assert.equal(await page.evaluate(()=>digest.length),0);
    await open(short);
    await page.evaluate(()=>window.fail=true);
    await save.click();
    await page.waitForFunction(()=>document.querySelector('[role=status]').textContent.includes('retry'));
    assert.equal(await link.count(),0);
    await page.evaluate(()=>window.fail=false);
    await save.click();
    await ready();
    await open(short);
    await save.click();
    await page.evaluate(()=>{state.route='other';document.querySelector('.panel').replaceChildren();});
    await page.waitForFunction(()=>!document.querySelector('iframe'));
    assert.equal(await link.count(),0);
    await page.evaluate(data=>{
      state.route='reports';
      window.printed=[];
      window.open=()=>{const doc=document.implementation.createHTMLDocument();return {document:doc,print:()=>printed.push(doc.title)};};
      openIssue(data);
    },short);
    await page.click('[data-sa-print]');
    await page.evaluate(()=>openIssue({kind:'preseason',season:2026,teams:[{name:'Sample',wins:7,players:[]}]},'almanac'));
    await page.click('[data-sa-print]');
    assert.equal(await save.count(),0);
    assert.deepEqual(await page.evaluate(()=>printed),['Year in Review 2025','Preseason Preview 2026']);
    console.log(name,'race, navigation, retry and print handlers passed');
  } finally { await browser.close(); }
}
