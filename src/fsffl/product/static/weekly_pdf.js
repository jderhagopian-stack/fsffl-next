/* Build a fixed-size, image-based PDF from the already-rendered private issue.
 * The browser's print engine never lays out this file. All work stays on-device.
 */
(function () {
  'use strict';
  const width = 480, height = 720, stageWidth = 640;
  const paper = '#f6f2e8';
  let rendererPromise, lastDownload;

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

  function makePdf(pages) {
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
    const xref = cursor;
    put('xref\n0 ' + offsets.length + '\n0000000000 65535 f \n');
    offsets.slice(1).forEach(value => put(String(value).padStart(10, '0') + ' 00000 n \n'));
    put('trailer\n<< /Size ' + offsets.length + ' /Root 1 0 R >>\nstartxref\n' + xref + '\n%%EOF\n');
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
        const bounds = section.getBoundingClientRect();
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

  window.fsfflSaveWeeklyPdf = async (article, button) => {
    if (button.disabled) return;
    button.disabled = true;
    const label = button.textContent;
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    status.className = 'weekly-date weekly-pdf-status';
    status.style.textAlign = 'left';
    status.textContent = 'Preparing your PDF…';
    button.after(status);
    try {
      const file = await buildPdf(article, (page, count) => {
        button.textContent = 'Preparing PDF · ' + page + '/' + count;
      });
      const href = URL.createObjectURL(file);
      if (lastDownload && lastDownload.isConnected) {
        lastDownload.replaceWith(lastDownload.originalButton);
      }
      if (lastDownload) URL.revokeObjectURL(lastDownload.href);
      const link = document.createElement('a');
      link.className = 'weekly-print';
      link.href = href;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = 'Open PDF';
      link.originalButton = button;
      button.replaceWith(link);
      lastDownload = link;
      status.textContent = 'PDF ready. Open it to save or print.';
    } catch (error) {
      console.warn('Weekly PDF export could not finish.', error);
      status.textContent = 'PDF export didn’t finish. Tap Save PDF to retry.';
    } finally {
      button.textContent = label;
      button.disabled = false;
      if (button.isConnected) button.addEventListener('click', () => status.remove(), {once:true, capture:true});
    }
  };
})();
