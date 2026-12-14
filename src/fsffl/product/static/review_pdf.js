/* Year in Review only. All layout happens in the fixed-size capture document.
 * Copy the edition's published prose and formatting; never re-run the report. */
(() => {
  'use strict';
  const styles = `
    html,body{margin:0;padding:0;-webkit-text-size-adjust:none}
    .yr,.yr *{box-sizing:border-box;margin:0;min-width:0;overflow-wrap:anywhere}
    .yr{width:640px;height:960px;padding:32px 40px;background:#f7f3e8;color:#123d33;
      font:17px/24px Arial,sans-serif;display:flex;flex-direction:column}
    .yr>header,.yr>footer,.yr .key,.yr .sa-label,.yr .sa-cover>p:first-child{
      font:700 12px/18px Arial,sans-serif;letter-spacing:1.6px;text-transform:uppercase}
    .yr>header,.yr>footer{display:flex;justify-content:space-between;flex:none}
    .yr>header{border-bottom:3px solid #b88c3d;padding-bottom:10px}
    .yr>footer{margin-top:auto;padding-top:10px;border-top:1px solid #b88c3d}
    .yr main{flex:none;padding:24px 0;display:flow-root}
    .yr h2,.yr h3,.yr h4,.yr .sa-final strong{font-family:Georgia,serif}
    .yr h2{font-size:44px;line-height:49px;margin-bottom:18px}
    .yr h3{font-size:34px;line-height:38px;margin-bottom:12px}
    .yr h4{font-size:23px;line-height:27px;margin-bottom:5px}
    .yr.cover{background:#103c32;color:#fff8df}
    .yr.cover main{padding-top:40px}
    .yr .sa-cover>p:first-child{color:#f1cb80;font-size:17px;letter-spacing:3px}
    .yr .sa-cover h2{font-size:84px;line-height:85px;letter-spacing:-3px;margin:22px 0}
    .yr .sa-cover h3{color:#f1cb80;font-size:36px;line-height:40px}
    .yr .sa-cover>p:last-child{font-size:20px;line-height:28px}
    .yr .sa-cover+p{margin-top:32px;padding:22px;background:#f7f3e8;color:#103c32}
    .yr .sa-final strong{display:block;font-size:26px;line-height:31px;margin-bottom:6px}
    .yr .field{display:flex;border-block:2px solid #caa45c;height:66px;margin:26px 0 32px}
    .yr .field span{flex:1;border-left:1px solid #739382;text-align:center;font:700 13px/62px Arial}
    .yr .field span:last-child{border-right:1px solid #739382}
    .yr .key{color:#815c22;margin-bottom:12px}
    .yr .sa-row{display:flex;align-items:center;color:inherit;text-decoration:none;
      border-top:1px solid #ccc8b9;padding:12px 0;font:bold 16px/21px Arial}
    .yr .sa-row span{width:232px;padding-right:12px}
    .yr .sa-row i{width:238px;background:#dedfd1;height:14px}
    .yr .sa-row em{height:100%;display:block;background:#25634e}
    .yr .sa-row b{width:90px;text-align:right}
    .yr .sunday{border-top:2px solid #bd954a;padding:23px 0}
    .yr .sunday h4,.yr .sunday h3{font-size:30px;line-height:35px}
    .yr .sunday p{font:21px/29px Georgia,serif}
    .yr .profile+.profile{border-top:3px solid #b88c3d;margin-top:24px;padding-top:22px}
    .yr .sa-metrics{display:flex;padding:15px 18px;background:#123d33;color:#fff9e8}
    .yr .sa-metrics div{flex:1}
    .yr .sa-metrics div:last-child{flex:1.35}
    .yr .sa-metrics b{font:700 27px/32px Georgia,serif;display:block}
    .yr .sa-metrics small{font:14px/18px Arial;color:#f7d991}
    .yr .copy{padding-top:18px}
    .yr .sa-trend{margin-top:22px;padding:17px;background:#e6e8d9}
    .yr figcaption{font:700 20px/24px Georgia,serif}
    .yr .scale{font:14px/20px Arial;margin:4px 0 12px}
    .yr .bars{display:flex;align-items:flex-end;height:116px;border-bottom:1px solid #123d33}
    .yr .bars i{display:block;flex:1;margin:0 4px;background:#26604c}
    .yr .bars i.peak{background:#ac7627}
    .yr .ticks{display:flex;font:12px/21px Arial;text-align:center}
    .yr .ticks span{flex:1}
    .yr .values{display:flex;flex-wrap:wrap;margin-top:10px;font:700 15px/21px Arial}
    .yr .values b{width:14.285%;text-align:center;padding:4px 0}
    .yr .values small{font:12px/16px Arial;display:block;color:#476254}
  `;

  function fits(page) {
    const body = page.querySelector('main'), foot = page.querySelector('footer');
    const box = page.getBoundingClientRect();
    return body.getBoundingClientRect().bottom <= foot.getBoundingClientRect().top + .1 &&
      foot.getBoundingClientRect().bottom <= box.bottom - 31.9 &&
      page.scrollWidth <= 640 && page.scrollHeight <= 960;
  }

  function validate(page) {
    const box = page.getBoundingClientRect();
    const unsafe = [...page.querySelectorAll('*')].find(node => {
      const rect = node.getBoundingClientRect();
      // SVG <title> and hidden optional copy have no rendered box.
      if (!rect.width && !rect.height) return false;
      return rect.left < box.left + 39 || rect.right > box.right - 39 ||
        (!node.ownerSVGElement && node.clientWidth && node.scrollWidth > node.clientWidth + 1);
    });
    if (!fits(page) || !page.querySelector('main').childElementCount || unsafe)
      throw Error('Review page exceeds its safe area' +
        (unsafe ? ': ' + unsafe.tagName + ' ' + (typeof unsafe.className === 'string' ? unsafe.className : '') : ''));

  }

  function planReview(source, issue, doc) {
    const pages = [];
    const el = (tag, cls, text) => {
      const node = doc.createElement(tag);
      node.className = cls;
      if (text != null) node.textContent = text;
      return node;
    };
    const copy = node => doc.importNode(node, true);
    function page(section, cls = '') {
      const sheet = el('article', 'yr ' + cls);
      const header = el('header', '', 'FSFFL NEXT');
      header.append(el('span', '', section));
      const body = el('main', '');
      sheet.append(header, body, el('footer', '', issue.season + '  /  Year in Review'));
      doc.body.replaceChildren(sheet);
      pages.push(sheet);
      return body;
    }
    function append(parent, node) {
      parent.append(node);
      if (fits(parent.closest('.yr'))) return true;
      node.remove();
      return false;
    }
    function requireFit(parent, node) {
      if (!append(parent, node)) throw Error('Review block does not fit');
    }

    const [opening, sundays, ...files] = source.children;
    const cover = page('League annual', 'cover');
    const mast = copy(opening.querySelector('.sa-cover'));
    const field = el('div', 'field');
    for (const yard of [10,20,30,40,50,40,30,20,10]) field.append(el('span', '', yard));
    mast.querySelector('h2').after(field);
    cover.append(mast, copy(opening.querySelector('.sa-cover + p')));

    const rows = opening.querySelectorAll('.sa-row');
    if (rows.length !== issue.teams.length) throw Error('Incomplete scoring board');
    function boardPage(continued) {
      const body = page('The scoring board' + (continued ? '  /  Continued' : ''));
      body.append(el('h2', '', opening.querySelector('h4').textContent),
        el('div', 'key', 'Franchise   /   0 to ' + reportNum(Math.max(1, ...issue.teams.map(t => t.points)), 2) + ' points'));
      return body;
    }
    let board = boardPage(false);
    rows.forEach((row, i) => {
      const item = copy(row);
      item.removeAttribute('href');
      item.dataset.row = i;
      if (!append(board, item)) {
        if (!board.querySelector('.sa-row')) throw Error('Review row too large');
        board = boardPage(true);
        requireFit(board, item);
      }
    });

    // Headings and paragraphs travel together. For exceptional copy, find
    // the longest word boundary that fits, leaving a readable tail.
    function prose(parent, heading, paragraph, cls, next) {
      let words = paragraph.textContent.split(/\s+/);
      const group = el('section', cls);
      const p = copy(paragraph);
      group.append(copy(heading), p);
      if (append(parent, group)) return parent;
      while (words.length) {
        parent.append(group);
        let low = 0, high = words.length;
        while (low < high) {
          const n = Math.ceil((low + high) / 2);
          p.textContent = words.slice(0, n).join(' ');
          if (fits(parent.closest('.yr'))) low = n;
          else high = n - 1;
        }
        if (low === words.length) return parent;
        let count = Math.min(low, words.length - 8);
        // Prefer a complete sentence over filling the very last line.
        for (let end = count; end >= Math.max(8, count - 25); end--) {
          if (/[.!?]$/.test(words[end - 1])) { count = end; break; }
        }
        if (count < 8) {
          group.remove();
          if (!parent.querySelector('section, .sa-metrics')) throw Error('Review copy cannot be split');
        } else {
          p.textContent = words.splice(0, count).join(' ');
          // Keep the original heading on its first page only.
          group.replaceWith(group.cloneNode(true));
          group.replaceChildren(p);
        }
        parent = next();
      }
      return parent;
    }

    function sundayPage(continued) {
      const body = page('The games' + (continued ? '  /  Continued' : ''));
      body.append(el('h2', '', sundays.querySelector('.sa-label').textContent));
      return body;
    }
    let moments = sundayPage(false);
    for (const heading of sundays.querySelectorAll('h3,h4')) {
      moments = prose(moments, heading, heading.nextElementSibling, 'sunday', () => sundayPage(true));
    }

    const scale = Math.max(0, ...issue.teams.flatMap(team => team.weekly || []));
    function chart(figure, weekly) {
      const trend = el('figure', 'sa-trend');
      const bars = el('div', 'bars'), ticks = el('div', 'ticks'), values = el('div', 'values');
      const marks = figure.querySelectorAll('i');
      if (marks.length !== weekly.length) throw Error('Incomplete weekly chart');
      marks.forEach((mark, index) => {
        const bar = copy(mark), week = 'W' + (index + 1);
        bar.removeAttribute('title');
        if (weekly[index] === Math.max(...weekly)) bar.className = 'peak';
        bars.append(bar);
        ticks.append(el('span', '', week));
        const value = el('b', '', reportNum(weekly[index], 2));
        value.prepend(el('small', '', week));
        values.append(value);
      });
      trend.append(copy(figure.querySelector('figcaption')),
        el('div', 'scale', 'League scale   0 – ' + reportNum(scale, 2) + ' pts   /   Gold marks the team high'),
        bars, ticks, values);
      return trend;
    }

    const profiles = files.flatMap(file => [...file.querySelectorAll('.sa-dossier')]);
    if (profiles.length !== issue.teams.length) throw Error('Incomplete season files');
    let single;
    profiles.forEach((article, index) => {
      const team = issue.teams[index];
      const title = article.querySelector('h3');
      if (title.textContent !== team.name) throw Error('Review order changed');
      function profile(continued) {
        const block = el('div', 'profile');
        block.dataset.team = index;
        block.append(el('div', 'key', 'Franchise file   /   ' + String(index + 1).padStart(2, '0') +
          (continued ? '   /   Continued' : '')), copy(title));
        if (!continued) block.append(copy(article.querySelector('.sa-metrics')));
        return block;
      }
      const block = profile(false);
      const headings = article.querySelectorAll('h4');
      for (const h of headings) {
        const section = el('section', 'copy');
        section.append(copy(h), copy(h.nextElementSibling));
        block.append(section);
      }
      const figure = article.querySelector('figure');
      const trend = figure && chart(figure, team.weekly);
      if (trend) block.append(trend);
      if (single && append(single, block)) {
        single = null;
        return;
      }
      const body = page('Season files');
      if (append(body, block)) {
        single = body;
        return;
      }
      single = null;
      let part = profile(false);
      requireFit(body, part);
      const next = () => {
        const continued = profile(true);
        requireFit(page('Season files'), continued);
        return continued;
      };
      for (const h of headings) part = prose(part, h, h.nextElementSibling, 'copy', next);
      if (trend && !append(part, trend)) requireFit(next(), trend);
    });
    pages.forEach((sheet, index) => {
      sheet.querySelector('footer').append(el('span', '', (index + 1) + '  /  ' + pages.length));
      doc.body.replaceChildren(sheet);
      validate(sheet);
    });
    return pages;
  }

  function planMagazine(source, issue, doc) {
    const pages = [];
    const el = (tag, cls='', text=null) => {
      const node=doc.createElement(tag);
      if(cls) node.className=cls;
      if(text != null) node.textContent=text;
      return node;
    };
    const copy = n => doc.importNode(n,true);
    const newPage = (section, kind) => {
      const p=el('article','yr yr-mag-paper'+(kind==='mast'?' yr-dark':''));
      const header=el('header','','FSFFL NEXT');
      header.append(el('span','',section));
      const main=el('main','yr-section yr-'+kind);
      if(['magazine-v3','magazine-v4','magazine-v5'].includes(issue.editorial.version)) main.classList.add('yr-editorial');
      if(['magazine-v4','magazine-v5'].includes(issue.editorial.version)) main.dataset.yrCurrent='true';
      if(issue.editorial.version==='magazine-v5') main.dataset.yrPress='true';
      p.append(header,main,el('footer','',issue.season+'  /  Year in Review'));
      doc.body.replaceChildren(p);
      pages.push(p);
      return main;
    };
    const add = (parent,node) => {
      const present=parent.closest('.yr');
      parent.append(node);
      if(fits(present)) return true;
      node.remove();
      return false;
    };
    const must = (parent,node) => {
      if(!add(parent,node)) throw Error('Magazine block exceeds fixed page');
    };
    const sections = [...source.querySelectorAll(':scope > [data-yr-section]')];
    if(sections.filter(s=>s.dataset.yrSection==='team').length!==issue.teams.length ||
       sections.filter(s=>s.dataset.yrSection==='desk').length!==issue.teams.length)
      throw Error('Incomplete magazine franchise files');
    let teamPage;
    for(const section of sections) {
      const kind=section.dataset.yrSection;
      const topic=section.querySelector('.yr-kicker').textContent;
      const nodes=[...section.children].filter(n=>!n.matches('.yr-kicker'));
      let body=newPage(topic,kind);
      const next=()=>{
        body=newPage(topic+' / Continued',kind);
        if(kind==='desk'||kind==='team') {
          const name=section.querySelector('.yr-desk-name,.yr-teamhead > p').textContent;
          must(body,el('h3','',name));
        }
      };
      for(const src of nodes) {
        if(src.matches('.yr-tally,.yr-index')) {
          const rows=[...src.children];
          const table=src.matches('.yr-tally');
          const rowSet=()=>{
            const group=el(src.tagName.toLowerCase(),src.className);
            if(table) group.append(copy(rows[0]));
            must(body,group);
            return group;
          };
          let group=rowSet(), count=0;
          for(const row of rows.slice(table?1:0)){
            const item=copy(row);
            if (issue.editorial.version==='magazine-v5' && item.hasAttribute('data-yr-franchise')) {
              if(kind==='mast') item.querySelector('span').textContent='P. 00';
              else item.querySelector('b').append(el('sup','yr-nav-folio','P. 00'));
            }
            for(const a of [item,...item.querySelectorAll('a')]) a.removeAttribute('href');
            if(!add(group,item)) {
              if(!count) throw Error('A magazine row does not fit');
              next();group=rowSet();count=0;must(group,item);
            }
            count++;
          }
        } else {
          const item=copy(src);
          for(const id of [item,...item.querySelectorAll('[id]')]) id.removeAttribute('id');
          if(item.matches('.yr-trend')){
            const values = item.querySelector('details ol');
            if(values) item.append(values);
            item.querySelector('details')?.remove();
          }
          if(!add(body,item)){
            if(kind==='team' && ['magazine-v4','magazine-v5'].includes(issue.editorial.version)){
              body.classList.add('yr-season-compact');
              if(add(body,item)) continue;
              body.classList.remove('yr-season-compact');
            }
            // A short next-season note must not create a mostly empty third
            // franchise page if either facing page can carry it.
            if(kind==='desk' && item.matches('.yr-tone-question') && ['magazine-v3','magazine-v4','magazine-v5'].includes(issue.editorial.version)){
              body.classList.add('yr-desk-compact');
              if(add(body,item)) continue;
              body.classList.remove('yr-desk-compact');
              if(teamPage){
                const deskSheet=body.closest('.yr');
                doc.body.replaceChildren(teamPage.closest('.yr'));
                const wasCompact=teamPage.classList.contains('yr-season-compact');
                teamPage.classList.add('yr-season-compact');
                const added=add(teamPage,item);
                if(!added&&!wasCompact) teamPage.classList.remove('yr-season-compact');
                doc.body.replaceChildren(deskSheet);
                if(added) continue;
              }
            }
            next();must(body,item);
          }
        }
      }
      teamPage=kind==='team'?body:undefined;
    }
    if (issue.editorial.version==='magazine-v5') {
      const folios=new Map();
      pages.forEach((p,i)=>{
        const team=p.querySelector('[data-yr-team-page]');
        if(team) folios.set(team.dataset.yrTeamPage, i+1);
      });
      for(const p of pages) for(const entry of p.querySelectorAll('[data-yr-franchise]')) {
        const folio=folios.get(entry.dataset.yrFranchise);
        if(!folio) throw Error('Missing franchise folio');
        entry.dataset.folio=String(folio);
        if(entry.closest('.yr-mast')) entry.querySelector('span').textContent='P. '+folio;
        else entry.querySelector('.yr-nav-folio').textContent='P. '+folio;
      }
    }
    pages.forEach((p,i)=>{
      p.querySelector('footer').append(el('span','',(i+1)+'  /  '+pages.length));
      doc.body.replaceChildren(p);
      validate(p);
    });
    return pages;
  }

  window.fsfflReviewLayout = (article, issue, annualStyles='') => {
    const isMagazine = ['magazine-v1','magazine-v2','magazine-v3','magazine-v4','magazine-v5'].includes(issue.editorial?.version);
    const magazinePrint = `
      .yr-mag-paper .yr-section{border:0;padding:17px 0 0;background:transparent;color:inherit}
      .yr-mag-paper.yr-dark{background:#142f28;color:#fff8e7}
      .yr-mag-paper .yr-section h2{font-size:64px;line-height:1.02;letter-spacing:-2px}
      .yr-mag-paper .yr-section h3{font-size:34px;margin-bottom:10px}
      .yr-mag-paper .yr-section h4{font-size:22px;margin-bottom:6px}
      .yr-mag-paper .yr-index{grid-template-columns:repeat(3,minmax(0,1fr))}
      .yr-mag-paper .yr-index a{font-size:14px;line-height:19px;padding:6px}
      .yr-mag-paper .yr-index a span{font-size:12px}
      .yr-mag-paper .yr-standing{font-size:15px}
      .yr-mag-paper .yr-case p{font-size:17px;line-height:22px}
      .yr-mag-paper .yr-trend svg{max-height:174px}
      .yr-mag-paper .yr-race svg{max-height:142px}
      .yr-mag-paper .yr-trend ol{display:grid;grid-template-columns:repeat(5,1fr);list-style:none;font:12px/18px Arial}
      .yr-mag-paper .yr-trend ol li{text-align:center}
      .yr-mag-paper .yr-editorial.yr-team .yr-teamhead,.yr-mag-paper .yr-editorial.yr-desk .yr-deskhead{padding:24px 22px}
      .yr-mag-paper .yr-editorial.yr-team h3,.yr-mag-paper .yr-editorial.yr-desk h3{font-size:42px;line-height:1.03;max-width:19ch}
      .yr-mag-paper .yr-editorial .yr-trend svg{max-height:none}
      .yr-mag-paper .yr-editorial .yr-trend{padding:16px 12px 12px}
      .yr-mag-paper .yr-editorial .yr-trend ol{font-size:13px;line-height:20px;margin-top:6px}
      .yr-mag-paper .yr-editorial .yr-metrics div{padding:12px 10px}
      .yr-mag-paper .yr-editorial .yr-metrics b{font-size:27px}
      .yr-mag-paper .yr-editorial.yr-desk .yr-deskhead{padding:14px 20px}
      .yr-mag-paper .yr-editorial.yr-desk h3{font-size:36px}
      .yr-mag-paper .yr-editorial.yr-desk .yr-case{padding:9px 12px;margin:6px 0}
      .yr-mag-paper .yr-editorial.yr-desk .yr-case h4{margin-bottom:4px}
      .yr-mag-paper .yr-editorial.yr-desk .yr-case p{font:17px/21px Georgia,serif}
      .yr-mag-paper .yr-editorial.yr-desk .yr-case h4{font-size:23px}
      .yr-mag-paper .yr-editorial .yr-tone-question h4{font-size:21px;margin:0}
      .yr-mag-paper .yr-editorial .yr-mvp b{font-size:25px}
      .yr-mag-paper .yr-editorial .yr-mvp small{font-size:11px}
      .yr-mag-paper .yr-package{margin:8px 0 10px}
      .yr-mag-paper .yr-package dt{font-size:11px}
      .yr-mag-paper .yr-package dd{font-size:14px}
      .yr-mag-paper .yr-package div{padding:3px 0}
      .yr-mag-paper .yr-editorial .yr-halves b{font-size:22px}
      .yr-mag-paper .yr-editorial.yr-desk-compact .yr-case{padding-block:7px;margin-block:4px}
      .yr-mag-paper .yr-editorial.yr-desk-compact .yr-deskhead{padding-block:11px;margin-bottom:8px}
      .yr-mag-paper .yr-editorial.yr-season-compact .yr-teamhead{padding-block:16px}
      .yr-mag-paper .yr-editorial.yr-season-compact .yr-halves{margin-block:7px;padding-block:6px}
      .yr-mag-paper .yr-editorial.yr-season-compact .yr-trend{padding-block:10px;margin-block:8px}
      .yr-mag-paper .yr-editorial.yr-season-compact .yr-tone-question{padding-block:8px}
      .yr-mag-paper .yr-editorial .yr-tone-question h4{max-width:none}
      .yr-mag-paper [data-yr-current].yr-team .yr-teamhead{padding:12px 18px;margin-bottom:6px}
      .yr-mag-paper [data-yr-current].yr-team h3{font-size:34px;max-width:none}
      .yr-mag-paper [data-yr-current].yr-team .yr-trend{margin:8px 0;padding:10px 12px 6px}
      .yr-mag-paper [data-yr-current].yr-team .yr-trend ol{font-size:12px;line-height:17px}
      .yr-mag-paper [data-yr-current].yr-team .yr-halves{margin:5px 0;padding:5px 0}
      .yr-mag-paper [data-yr-current].yr-team .yr-metrics{margin-bottom:4px}
      .yr-mag-paper [data-yr-current].yr-team .yr-metrics div{padding:8px}
      .yr-mag-paper [data-yr-current].yr-team .yr-hardware{margin:6px 0;padding-block:5px 3px}
      .yr-mag-paper [data-yr-current].yr-team .yr-hardware h4{font:750 13px/17px Arial,sans-serif;letter-spacing:.07em}
      .yr-mag-paper [data-yr-current].yr-team .yr-hardware dd{font:14px/17px Georgia,serif}
      .yr-mag-paper [data-yr-current].yr-team .yr-hardware dt{font-size:11px}
      .yr-mag-paper [data-yr-current].yr-team .yr-award{padding:3px 0}
      .yr-mag-paper [data-yr-current].yr-team .yr-case{padding-block:7px;margin:4px 0}
      .yr-mag-paper [data-yr-current].yr-mast .yr-race svg{max-height:275px}
      .yr-mag-paper [data-yr-current].yr-mast .yr-race{margin-block:14px}
      .yr-mag-paper [data-yr-current].yr-mast .yr-index a{padding:5px 6px}
      .yr-mag-paper [data-yr-current] .yr-tone-question p{font:16px/20px Georgia,serif;margin-top:5px}
      .yr-mag-paper [data-yr-current].yr-season-compact .yr-hardware{margin:4px 0}
      .yr-mag-paper [data-yr-current].yr-season-compact .yr-trend ol{line-height:15px}
      .yr-mag-paper [data-yr-current].yr-season-compact .yr-trend svg{max-height:125px}
      .yr-mag-paper [data-yr-current].yr-season-compact .yr-teamhead{padding-block:9px}
      .yr-mag-paper [data-yr-current].yr-season-compact .yr-tone-question h4{font-size:18px;line-height:1.05}
      .yr-mag-paper [data-yr-current].yr-season-compact .yr-tone-question p{font-size:15px;line-height:1.2;margin-top:4px}
      .yr-mag-paper [data-yr-current].yr-desk-compact .yr-tone-question h4{font-size:19px;line-height:1.04}
      .yr-mag-paper [data-yr-current].yr-desk-compact .yr-package dd{line-height:1.23}
      .yr-mag-paper [data-yr-current].yr-desk-compact .yr-case p{line-height:20px}

      .yr-mag-paper [data-yr-press].yr-mast h2{font-size:62px;max-width:17ch;letter-spacing:-2px;margin-bottom:10px}
      .yr-mag-paper [data-yr-press].yr-mast .yr-deck{font:21px/27px Georgia,serif;max-width:49ch}
      .yr-mag-paper [data-yr-press].yr-mast .yr-race{margin-block:15px;padding:12px 13px}
      .yr-mag-paper [data-yr-press].yr-mast .yr-cover-brand{margin-bottom:14px}
      .yr-mag-paper [data-yr-press] .yr-spotlight div{padding:10px 12px}
      .yr-mag-paper [data-yr-press] .yr-spotlight b{font-size:32px}
      .yr-mag-paper [data-yr-press] .yr-spotlight small{font-size:11px}
      .yr-mag-paper [data-yr-press] .yr-spotlight span,.yr-mag-paper [data-yr-press] .yr-spotlight i{font-size:12px}
      .yr-mag-paper [data-yr-press] .yr-standing{padding-block:6px}
      .yr-mag-paper [data-yr-press].yr-mast .yr-index{grid-template-columns:repeat(4,minmax(0,1fr))}
      .yr-mag-paper [data-yr-press].yr-mast .yr-index a{font-size:12px;line-height:15px;padding:5px 6px}
      .yr-mag-paper [data-yr-press].yr-mast .yr-index span{font-size:10px;line-height:13px}
      .yr-mag-paper [data-yr-press].yr-stories>.yr-timeline-case{padding-block:13px;margin-block:12px}
      .yr-mag-paper [data-yr-press] .yr-ledger{margin-top:24px;padding:17px 21px}
      .yr-mag-paper [data-yr-press] .yr-ledger h4{font-size:29px;margin-bottom:10px}
      .yr-mag-paper [data-yr-press] .yr-ledger p:not(.yr-ledger-kicker){font:16px/21px Georgia,serif}
      .yr-mag-paper [data-yr-press] .yr-team-name span,.yr-mag-paper [data-yr-press] .yr-desk-name span{font-size:10px}
      .yr-mag-paper [data-yr-press].yr-desk .yr-tone-question{margin-top:13px}
      .yr-mag-paper [data-yr-press].yr-desk-compact .yr-tone-question{margin-top:5px}

    `;

    if (!/^\d{4}$/.test(String(issue.season))) throw Error('Invalid review season');
    return {title:'FSFFL NEXT - Year in Review ' + issue.season, styles: isMagazine ? annualStyles + styles + magazinePrint : styles, validate,
      async plan(doc) {
        const source = doc.importNode(article, true);
        doc.body.append(source);
        await Promise.all([...source.querySelectorAll('img')].map(img => img.decode()));
        await doc.fonts.ready;
        return isMagazine ? planMagazine(source, issue, doc) : planReview(source, issue, doc);
      }};
  };
})();
