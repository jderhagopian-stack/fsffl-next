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
    if (!fits(page) || !page.querySelector('main').childElementCount ||
        [...page.querySelectorAll('*')].some(node => {
          const rect = node.getBoundingClientRect();
          return rect.left < box.left + 39 || rect.right > box.right - 39 ||
            (node.clientWidth && node.scrollWidth > node.clientWidth + 1);
        })) throw Error('Review page exceeds its safe area');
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

  window.fsfflReviewLayout = (article, issue) => {
    if (!/^\d{4}$/.test(String(issue.season))) throw Error('Invalid review season');
    return {title:'FSFFL NEXT - Year in Review ' + issue.season, styles, validate,
      async plan(doc) {
        const source = doc.importNode(article, true);
        doc.body.append(source);
        await Promise.all([...source.querySelectorAll('img')].map(img => img.decode()));
        await doc.fonts.ready;
        return planReview(source, issue, doc);
      }};
  };
})();
