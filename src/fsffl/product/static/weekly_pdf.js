/* Build a fixed-size, image-based PDF from the already-rendered private issue.
 * The browser's print engine never lays out this file. All work stays on-device.
 */
(function () {
  'use strict';
  const width = 480, height = 720, stageWidth = 640;
  const paper = '#f6f2e8';
  let rendererPromise;

  function loadRenderer() {
    if (typeof window.html2canvas === 'function') return Promise.resolve(window.html2canvas);
    if (!rendererPromise) {
      rendererPromise = new Promise((resolve, reject) => {
        const script = document.createElement('script');
        const fail = () => {
          script.remove();
          reject(new Error('The PDF renderer could not load.'));
        };
        script.src = '/static/vendor/html2canvas-1.4.1.min.js';
        script.onload = () => typeof window.html2canvas === 'function' ? resolve(window.html2canvas) : fail();
        script.onerror = fail;
        document.head.append(script);
      }).catch(error => {
        rendererPromise = null;
        throw error;
      });
    }
    return rendererPromise;
  }

  function makePdf(pages, title) {
    if (!pages.length) throw new Error('No report pages to export.');
    const bytes = new TextEncoder(), chunks = [], offsets = [0];
    let cursor = 0;
    const put = part => {
      const data = typeof part === 'string' ? bytes.encode(part) : part;
      chunks.push(data);
      cursor += data.byteLength;
    };
    const object = (number, write) => {
      offsets[number] = cursor;
      put(number + ' 0 obj\n');
      write();
      put('\nendobj\n');
    };
    const stream = (dict, data) => {
      put('<< ' + dict + ' /Length ' + data.byteLength + ' >>\nstream\n');
      put(data);
      put('\nendstream');
    };
    put('%PDF-1.4\n');
    put(new Uint8Array([37, 226, 227, 207, 211, 10]));
    object(1, () => put('<< /Type /Catalog /Pages 2 0 R >>'));
    object(2, () => put('<< /Type /Pages /Count ' + pages.length + ' /Kids [' +
      pages.map((_, i) => (3 + i * 3) + ' 0 R').join(' ') + '] >>'));
    pages.forEach((page, i) => {
      const id = 3 + i * 3;
      const fit = Math.min(width / page.width, height / page.height);
      const w = page.width * fit, h = page.height * fit;
      object(id, () => put('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + width + ' ' + height +
        '] /Resources << /XObject << /Issue ' + (id + 1) + ' 0 R >> >> /Contents ' + (id + 2) + ' 0 R >>'));
      object(id + 1, () => stream('/Type /XObject /Subtype /Image /ColorSpace /DeviceRGB /BitsPerComponent 8' +
        ' /Width ' + page.width + ' /Height ' + page.height + ' /Filter /DCTDecode', page.jpeg));
      const ops = 'q\n0.965 0.949 0.91 rg\n0 0 480 720 re f\n' +
        [w, 0, 0, h, (width - w) / 2, height - h].map(x => x.toFixed(3)).join(' ') +
        ' cm\n/Issue Do\nQ\n';
      object(id + 2, () => stream('', bytes.encode(ops)));
    });
    // The review title is a fixed ASCII prefix plus a validated four-digit year.
    const info = offsets.length;
    if (title) object(info, () => put('<< /Title (' + title + ') >>'));
    const xref = cursor;
    put('xref\n0 ' + offsets.length + '\n0000000000 65535 f \n');
    offsets.slice(1).forEach(value => put(String(value).padStart(10, '0') + ' 00000 n \n'));
    put('trailer\n<< /Size ' + offsets.length + ' /Root 1 0 R' + (title ? ' /Info ' + info + ' 0 R' : '') + ' >>\nstartxref\n' + xref + '\n%%EOF\n');
    return new Blob(chunks, {type:'application/pdf'});
  }

  function jpegBytes(canvas) {
    return new Promise((resolve, reject) => {
      canvas.toBlob(blob => {
        if (!blob || blob.type !== 'image/jpeg') {
          reject(new Error('A report page could not be exported.'));
          return;
        }
        blob.arrayBuffer().then(buffer => resolve(new Uint8Array(buffer)), reject);
      }, 'image/jpeg', 0.91);
    });
  }

  async function buildPdf(article, onProgress) {
    const draw = await loadRenderer();
    const frame = document.createElement('iframe');
    frame.title = 'Weekly PDF layout';
    frame.setAttribute('aria-hidden', 'true');
    frame.tabIndex = -1;
    frame.style.cssText = 'position:fixed;left:-10000px;top:0;width:640px;height:960px;border:none;';
    document.body.append(frame);
    try {
      const doc = frame.contentDocument;
      const css = doc.createElement('style');
      css.textContent = window.fsfflWeeklyPdfStyles() +
        'html,body{padding:0;margin:0;background:' + paper + '}' +
        '.weekly-print-sheet{width:640px;max-width:none}' +
        '.weekly-print-sheet .weekly-page{min-height:960px;display:flex;flex-direction:column}' +
        '.weekly-print-sheet .weekly-running-foot{margin-top:auto}';
      doc.head.append(css);
      const sheet = window.fsfflStageWeeklyPrint(article, doc);
      const edition = sheet.querySelector('.weekly-edition');
      const sections = [...edition.children];
      if (!sections.length || sections.length > 64) throw new Error('The report has an unsupported page count.');
      edition.replaceChildren();
      doc.body.append(sheet);
      const pages = [];
      for (const section of sections) {
        onProgress(pages.length + 1, sections.length);
        edition.replaceChildren(section);
        if (doc.fonts) await doc.fonts.ready;
        await Promise.all([...section.querySelectorAll('img')].map(img => img.decode()));
        // Reflow only the affected championship sheet. The generic fit step
        // must never mask oversized copy by shrinking the entire raster.
        const special = edition.classList.contains('wf-edition');
        if (special && section.getBoundingClientRect().height > 960)
          section.classList.add('wf-compact');
        // Keep the normal cell gutters when compact copy already fits.
        if (special && section.querySelector('.weekly-draft') && section.getBoundingClientRect().height > 960)
          section.classList.add('wf-tight-grid');
        const bounds = section.getBoundingClientRect();
        if (special && (bounds.height > 960 || section.scrollWidth > stageWidth))
          throw new Error('Championship page '+(pages.length+1)+' exceeds its native sheet ('+
            section.scrollWidth+' × '+bounds.height+').');
        if (Math.abs(bounds.width - stageWidth) > 2 || bounds.height < 1 || bounds.height > 1600)
          throw new Error('A report page could not be fitted cleanly.');
        const canvas = await draw(section, {
          backgroundColor:paper, logging:false, scale:2, width:stageWidth,
          height:Math.ceil(bounds.height), windowWidth:stageWidth, windowHeight:Math.ceil(bounds.height),
          allowTaint:false, foreignObjectRendering:false,
        });
        try {
          pages.push({width:canvas.width,height:canvas.height,jpeg:await jpegBytes(canvas)});
        } finally {
          canvas.width = canvas.height = 1;
        }
      }
      return makePdf(pages);
    } finally {
      frame.remove();
    }
  }


  // Trade Annual has an unbounded ledger, not pre-paginated Weekly sections.
  // Pack real measured blocks before rasterization; never scale a long ledger.
  const annualPdfCss = `
    html,body{padding:0;margin:0;background:${paper}}
    .annual.annual-pdf{width:640px;height:960px;border:0;border-radius:0;overflow:visible;
      background:#fff;padding:26px;font-size:14px;display:flex;flex-direction:column;box-sizing:border-box}
    .annual-pdf .spread{padding:10px 0 0;border:0}
    .annual-pdf .annual-cover{padding:34px 28px}
    .annual-pdf .mast{font-size:84px}
    .annual-pdf .grid{grid-template-columns:repeat(2,minmax(0,1fr))}
    .annual-pdf .legs{grid-template-columns:repeat(2,minmax(0,1fr))}
    .annual-pdf .deal{margin:0 0 10px}
    .annual-pdf .deal summary{list-style:none}
    .annual-pdf .deal summary::-webkit-details-marker{display:none}
    .annual-pdf .ranking{min-width:0}
    .annual-pdf .pdf-block,.annual-pdf .pdf-body{display:flow-root;overflow-wrap:anywhere}
    .annual-pdf .pdf-body,.annual-pdf .pdf-header,.annual-pdf .pdf-footer{flex-shrink:0}
    .annual-pdf .pdf-block{margin-bottom:10px}
    .annual-pdf .pdf-header,.annual-pdf .pdf-footer{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#495666}
    .annual-pdf .pdf-header{border-bottom:1px solid #dce2e6;margin-bottom:12px;padding-bottom:8px}
    .annual-pdf .pdf-footer{margin-top:auto;border-top:1px solid #dce2e6;padding-top:8px}
    .annual-pdf .pdf-continuation{padding:8px 10px;margin:0 0 8px;background:#f1f4f6;font-weight:700}
  `;

  function annualGroups(article, doc) {
    const copy = doc.importNode(article, true);
    copy.querySelectorAll('details').forEach(node => {node.hidden = false; node.open = true;});
    copy.querySelectorAll('button,.annual-export-controls,.ledger-filter,.franchise-compare,.scorecard-switch,[data-feature-link]').forEach(node => node.remove());
    return [...copy.children].map(section => {
      const heading = section.querySelector(':scope > .kicker');
      const title = heading?.textContent.trim() || 'Trade Annual';
      const atoms = [];
      if (section.matches('.ledger,.scorecard,.features')) {
        const direct = [...section.children];
        const prefix = section.cloneNode(false);
        for (const child of direct) {
          if (child.matches('.deal')) {
            atoms.push(child);
          } else if (child.matches('.scorecard-panels')) {
            for (const panel of child.children) atoms.push(...panel.children);
          } else if (section.matches('.features') && child.matches('.grid')) {
            atoms.push(...child.children);
          } else if (child.matches('.latest')) {
            atoms.push(child);
          } else {
            prefix.append(child);
          }
        }
        if (section.matches('.ledger') && !atoms.length) {
          const empty = doc.createElement('p');
          empty.textContent = 'No completed trades this season.';
          prefix.append(empty);
        }
        if (section.matches('.features') && !atoms.length) {
          const empty = doc.createElement('p');
          empty.textContent = 'The first story starts with the first trade.';
          prefix.append(empty);
        }
        if (prefix.childNodes.length) atoms.unshift(prefix);
      } else {
        atoms.push(section);
      }
      return {title, atoms};
    });
  }

  function packAnnualPages(article, doc) {
    const pages = [];
    const make = (title, continuation = false) => {
      const page = doc.createElement('article');
      page.className = 'annual annual-pdf';
      const header = doc.createElement('div'), body = doc.createElement('div'), footer = doc.createElement('div');
      header.className = 'pdf-header';
      header.textContent = 'Trade Annual · ' + title + (continuation ? ' · Continued' : '');
      footer.className = 'pdf-footer';
      footer.textContent = 'FSFFL NEXT · ' + (pages.length + 1);
      body.className = 'pdf-body';
      page.append(header, body, footer);
      doc.body.replaceChildren(page);
      pages.push(page);
      return {body, footer};
    };
    const add = (page, atom) => {
      const block = doc.createElement('div');
      block.className = 'pdf-block';
      block.append(atom);
      page.body.append(block);
      if (page.body.getBoundingClientRect().bottom <= page.footer.getBoundingClientRect().top + 0.5 &&
          page.footer.getBoundingClientRect().bottom <= 934.5) return true;
      block.remove();
      return false;
    };
    for (const {title, atoms} of annualGroups(article, doc)) {
      if (!atoms.length) continue;
      let page = make(title);
      for (const atom of atoms) {
        if (add(page, atom)) continue;
        if (page.body.childNodes.length) page = make(title, true);
        if (add(page, atom)) continue;
        // An unusually long deal may continue at a content boundary, never
        // through a clipped screenshot. Repeat only its deal identifier.
        if (!atom.matches('.deal')) throw new Error('A Trade Annual section is too long; use Print instead.');
        const label = atom.querySelector('.deal-heading')?.textContent.trim() || 'Deal';
        const segments = [...atom.children].flatMap(part => part.matches('.legs') ? [...part.children] : [part]);
        for (const [index, segment] of segments.entries()) {
          const part = doc.createElement('div');
          if (index) {
            const identifier = doc.createElement('p');
            identifier.className = 'pdf-continuation';
            identifier.textContent = label + ' · Continued';
            part.append(identifier);
          }
          part.append(segment);
          if (add(page, part)) continue;
          if (page.body.childNodes.length) page = make(title, true);
          if (!add(page, part)) throw new Error('An individual trade entry is too long; use Print instead.');
        }
      }
    }
    return pages;
  }

  async function buildFixedPdf({styles, plan, validate, title}, onProgress) {
    const draw = await loadRenderer();
    const frame = document.createElement('iframe');
    frame.title = (title || 'Trade Annual') + ' PDF layout';
    frame.setAttribute('aria-hidden', 'true');
    frame.tabIndex = -1;
    frame.style.cssText = 'position:fixed;left:-10000px;top:0;width:640px;height:960px;border:none;';
    document.body.append(frame);
    try {
      const doc = frame.contentDocument;
      const css = doc.createElement('style');
      css.textContent = styles;
      doc.head.append(css);
      if (doc.fonts) await doc.fonts.ready;
      const sections = await plan(doc);
      if (!sections.length || sections.length > 128) throw new Error('The report has an unsupported page count.');
      const pages = [];
      for (const section of sections) {
        onProgress(pages.length + 1, sections.length);
        doc.body.replaceChildren(section);
        validate?.(section);
        const canvas = await draw(section, {backgroundColor:'#fff',logging:false,scale:2,width:640,height:960,
          windowWidth:640,windowHeight:960,allowTaint:false,foreignObjectRendering:false});
        try {
          if (canvas.width !== 1280 || canvas.height !== 1920) throw Error('Unexpected page size');
          pages.push({width:canvas.width,height:canvas.height,jpeg:await jpegBytes(canvas)});
        } finally {
          canvas.width = canvas.height = 1;
        }
      }
      return makePdf(pages, title);
    } finally {
      frame.remove();
    }
  }

  // Each mounted edition owns its own URL. Removing a report cancels its
  // pending capture at the next page boundary, never another report's link.
  async function savePdf(button, build, labelForLog, active = () => true, filename = '') {
    if (button.disabled || !button.isConnected || !active()) return;
    button.disabled = true;
    const label = button.textContent;
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    status.className = filename ? 'sa-pdf-status weekly-pdf-status' : 'weekly-date weekly-pdf-status';
    status.style.textAlign = 'left';
    status.textContent = 'Preparing your PDF…';
    if (button.nextElementSibling?.matches('.weekly-pdf-status')) button.nextElementSibling.remove();
    button.after(status);
    let href, link, cancelled = false;
    const current = () => !cancelled && status.isConnected && (link || button).isConnected && active();
    const cleanup = () => {
      cancelled = true;
      observer.disconnect();
      if (href) URL.revokeObjectURL(href);
      if (link?.isConnected) link.replaceWith(button);
      status.remove();
    };
    const guard = event => {
      if (current()) return;
      event.preventDefault();
      cleanup();
    };
    const observer = new MutationObserver(() => { if (!current()) cleanup(); });
    observer.observe(document.body, {childList:true, subtree:true, attributes:true, attributeFilter:['hidden']});
    try {
      const blob = await build((page, count) => {
        if (!current()) throw Error('Edition closed');
        button.textContent = 'Preparing PDF · ' + page + '/' + count;
      });
      if (!current()) return cleanup();
      href = URL.createObjectURL(filename ? new File([blob], filename, {type:'application/pdf'}) : blob);
      link = document.createElement('a');
      link.className = button.className;
      link.href = href;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = 'Open PDF';
      link.addEventListener('click', guard);
      button.replaceWith(link);
      status.textContent = 'PDF ready. Open it to save or print.';
      if (filename) {
        status.textContent = 'On iPhone, open the PDF and choose Share → Save to Files. ';
        const download = document.createElement('a');
        download.href = href;
        download.addEventListener('click', guard);
        download.download = filename;
        download.textContent = 'Download ' + filename;
        status.append(download);
      }
    } catch (error) {
      observer.disconnect();
      if (!current()) return cleanup();
      console.warn(labelForLog + ' PDF export could not finish.', error);
      status.textContent = 'PDF export didn’t finish. Tap Save PDF to retry' + (labelForLog === 'Weekly' ? '.' : ' or use Print.');
    } finally {
      button.textContent = label;
      button.disabled = false;
    }
  }

  window.fsfflSaveWeeklyPdf = (article, button, active) =>
    savePdf(button, progress => buildPdf(article, progress), 'Weekly', active);
  window.fsfflSaveTradePdf = (article, button, styles, active) =>
    savePdf(button, progress => buildFixedPdf({styles:styles + annualPdfCss,
      plan:doc => packAnnualPages(article, doc)}, progress), 'Trade Annual', active);
  window.fsfflSaveReviewPdf = (button, active, layout) =>
    savePdf(button, progress => buildFixedPdf(layout, progress), 'Year in Review', active, layout.title + '.pdf');
})();
