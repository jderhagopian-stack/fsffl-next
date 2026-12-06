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
      return preloadRecordBook(document.querySelector('[data-nx-record-preview]'),form);
    });
    assert.deepEqual(await page.evaluate(()=>calls),[['/api/reports/record-book/championship?state_id=s','GET']]);
    assert(await page.getByText('2025 Championship',{exact:true}).isVisible());
    await capture('03-record-book');
    assert.deepEqual(faults,[]);
    console.log('390px rendered three real component views. Six exact impact bars; all nine starters; saved-archive GET and no POST on entry.');
  } finally { await browser.close(); }
})().catch(e=>{ console.error(e); process.exitCode=1; });
