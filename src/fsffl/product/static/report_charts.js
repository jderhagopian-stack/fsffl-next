/* Shared, dependency-free charts for screen and printed editions. */
(() => {
  const esc = value => String(value ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;')
    .replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
  const allowedTones = ['dark','light','tie'];
  const tone = value => allowedTones.includes(value) ? value : 'dark';
  const number = value => Number.isFinite(value) ? value.toLocaleString('en-US',{
    maximumFractionDigits:2,
  }) : '—';

  function legend(series) {
    return `<div class="rc-legend">${series.map(item=>`<span><i class="rc-${tone(item.tone)}"></i>${esc(item.label)}</span>`).join('')}</div>`;
  }

  function stackedBars({title, rows, series, maximum, unit}) {
    return `<figure class="rc-figure rc-stacked"><figcaption>${esc(title)}</figcaption>
      ${legend(series)}
      <div class="rc-stack-scale" aria-hidden="true"><span>0</span><span>${number(maximum)} ${esc(unit)}</span></div>
      <ul>${rows.map(row=>`<li>
        <div class="rc-stack-label"><span><b>${esc(row.label)}</b> ${esc(row.detail)}</span><span>${esc(row.note)}</span></div>
        <div class="rc-track" role="img" aria-label="${esc(series.map(item=>`${item.label}: ${row.values[item.key] ?? 0}`).join(', '))}">
        ${series.map(item=>{
          const value = row.values[item.key] ?? 0;
          return value>0 ? `<span class="rc-${tone(item.tone)}" data-size="${value}" style="--size:${value/maximum*100}%"></span>` : '';
        }).join('')}</div></li>`).join('')}</ul></figure>`;
  }

  function lineChart({title, series, rows}) {
    const values = rows.flatMap(row=>series.map(item=>row.values[item.key])).filter(Number.isFinite);
    if (rows.length<2 || !values.length) return '';
    const step = 10 ** Math.floor(Math.log10(Math.max(...values.map(Math.abs), 1)));
    const bottom = Math.floor(Math.min(0,...values)/step)*step;
    const top = Math.max(bottom+step,Math.ceil(Math.max(...values)/step)*step);
    const ticks = [top, (top+bottom)/2, bottom];
    const x = index => 4+92*index/(rows.length-1);
    const y = value => 100-100*(value-bottom)/(top-bottom);
    const ticksAt = new Set([0, Math.floor(rows.length/3), Math.floor(rows.length*2/3), rows.length-1]);
    const marks = series.map(item=>rows.map((row,index)=>{
      const value = row.values[item.key], previous = rows[index-1]?.values[item.key];
      if (!Number.isFinite(value)) return '';
      const at = x(index), height = y(value);
      const before = x(index-1), prior = y(previous);
      const segment = Number.isFinite(previous) ? `<i class="rc-segment rc-${tone(item.tone)}"
        style="clip-path:polygon(${before}% ${prior-1}%,${at}% ${height-1}%,${at}% ${height+1}%,${before}% ${prior+1}%)"></i>` : '';
      return segment+`<i class="rc-dot rc-${tone(item.tone)}" style="--x:${at}%;--y:${height}%"></i>`;
    }).join('')).join('');
    return `<figure class="rc-figure rc-line"><figcaption>${esc(title)}</figcaption>${legend(series)}
      <div class="rc-line-layout">
        <div class="rc-axis" aria-hidden="true">${ticks.map(value=>`<span style="--y:${y(value)}%">${number(value)}</span>`).join('')}</div>
        <div class="rc-plot" role="img" aria-label="${esc(rows.map(row=>`${row.label}: ${series.map(item=>`${item.label} ${number(row.values[item.key])}`).join(', ')}`).join('; '))}">
          ${ticks.map(value=>`<i class="rc-gridline" style="--y:${y(value)}%"></i>`).join('')}${marks}
        </div>
        <div class="rc-line-labels">${rows.map((row,index)=>ticksAt.has(index)?
          `<span style="--x:${x(index)}%">${esc(row.shortLabel ?? row.label)}</span>`:'').join('')}</div>
      </div></figure>`;
  }

  function heatmap({title, rowHeading, columns, rows, totals, key}) {
    const max = Math.max(1,...rows.flatMap(row=>row.values.filter(Number.isFinite).map(Math.abs)));
    return `<figure class="rc-figure"><figcaption>${esc(title)}</figcaption>
      <table class="rc-heatmap"><thead><tr><th scope="col">${esc(rowHeading)}</th>${columns.map(label=>`<th scope="col">${esc(label)}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(row=>`<tr><th scope="row">${row.link ?? esc(row.label)}</th>${row.values.map(value=>{
        if (!Number.isFinite(value)) return '<td data-missing>—</td>';
        const band = Math.min(4,Math.floor(Math.abs(value)/max*5));
        return `<td class="rc-heat-${band}${value<0?' rc-heat-negative':''}" data-value="${value}">${number(value)}</td>`;
      }).join('')}</tr>`).join('')}</tbody>
      ${totals?`<tfoot><tr><th scope="row">Combined</th>${totals.map(value=>`<td>${number(value)}</td>`).join('')}</tr></tfoot>`:''}
      </table><p class="rc-key">${esc(key)}</p></figure>`;
  }

  function groupedBars({title, series, rows}) {
    const max = Math.max(1,...rows.flatMap(row=>series.map(item=>row.values[item.key])).filter(Number.isFinite));
    return `<figure class="rc-figure rc-grouped"><figcaption>${esc(title)}</figcaption>${legend(series)}
      <ul>${rows.map(row=>`<li><b>${esc(row.label)}</b><div>
       ${series.map(item=>{
         const value = row.values[item.key];
         return `<div class="rc-group" aria-label="${esc(item.label)}: ${number(value)}">
         <div class="rc-track"><span class="rc-${tone(item.tone)}" style="--size:${Number.isFinite(value)?value/max*100:0}%"></span></div>
         <span>${number(value)}</span></div>`;
       }).join('')}</div></li>`).join('')}</ul></figure>`;
  }

  function mirroredBars({title, leftLabel, rightLabel, rows}) {
    const max = Math.max(1,...rows.flatMap(row=>[row.left,row.right]).filter(Number.isFinite));
    const bar = (value, side) => `<div class="rc-mirror-${side}">
      <b>${number(value)}</b><span><i style="--size:${Number.isFinite(value)?value/max*100:0}%"></i></span></div>`;
    return `<figure class="rc-figure rc-mirrored"><figcaption>${esc(title)}</figcaption>
      <div class="rc-mirror-heading"><span>${esc(leftLabel)}</span><span>${esc(rightLabel)}</span></div>
      <ul>${rows.map(row=>`<li aria-label="${esc(row.label)}. ${esc(leftLabel)}: ${number(row.left)}. ${esc(rightLabel)}: ${number(row.right)}.">
      ${bar(row.left,'left')}<strong>${esc(row.label)}</strong>${bar(row.right,'right')}</li>`).join('')}</ul></figure>`;
  }

  function sequence({title, nodes}) {
    return `<figure class="rc-figure"><figcaption>${esc(title)}</figcaption><ol class="rc-sequence">
      ${nodes.map(node=>`<li><small>${esc(node.kicker)}</small><strong>${node.link ?? esc(node.title)}</strong>
      ${node.detail?`<span>${esc(node.detail)}</span>`:""}</li>`).join('')}</ol></figure>`;
  }

  window.fsfflReportCharts = {stackedBars,lineChart,heatmap,groupedBars,mirroredBars,sequence};
})();
