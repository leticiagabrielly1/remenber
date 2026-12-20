/* Painel: confirmações e gráficos em SVG (sem bibliotecas externas). */
(() => {
  'use strict';
  document.addEventListener('submit', e => { const f = e.target.closest('form[data-confirm]'); if (f && !window.confirm(f.dataset.confirm)) e.preventDefault(); });
  document.querySelectorAll('time[data-local]').forEach(t => {      // horários no fuso de quem vê (o banco guarda UTC)
    const d = new Date(t.getAttribute('datetime')); if (Number.isNaN(d.getTime())) return;
    t.textContent = t.dataset.local === 'date' ? d.toLocaleDateString('pt-BR') : d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
    t.title = d.toISOString();
  });
  const dataEl = document.getElementById('chartData'); if (!dataEl) return;
  const data = JSON.parse(dataEl.textContent), NS = 'http://www.w3.org/2000/svg', BLUE = '#3d8bff', PURPLE = '#8a5cff', GRID = 'rgba(160,180,220,.18)', TXT = '#9fb0cc';
  const el = (n, a = {}, t) => { const x = document.createElementNS(NS, n); Object.entries(a).forEach(([k, v]) => x.setAttribute(k, v)); if (t != null) x.textContent = t; return x; };
  document.querySelectorAll('.chart').forEach(box => {
    const d = data[box.dataset.key], kind = box.dataset.chart, W = 420, H = kind === 'hbars' ? Math.max(110, d.labels.length * 30 + 16) : 200, svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': box.previousElementSibling?.textContent || 'gráfico' });
    const max = Math.max(1, ...d.values);
    if (!d.values.length || !d.values.some(v => v > 0) && kind !== 'line') { box.append(Object.assign(document.createElement('p'), { textContent: 'Sem dados ainda.', className: 'hint' })); return; }
    if (kind === 'hbars') {
      d.labels.forEach((l, i) => { const y = 8 + i * 30, w = (W - 190) * d.values[i] / max; svg.append(el('text', { x: 0, y: y + 15, fill: TXT, 'font-size': 13 }, l.length > 17 ? l.slice(0, 16) + '…' : l), el('rect', { x: 128, y, width: Math.max(2, w), height: 20, rx: 4, fill: i % 2 ? PURPLE : BLUE }), el('text', { x: 134 + w, y: y + 15, fill: '#fff', 'font-size': 13 }, d.values[i])); });
    } else {
      const L = 28, B = 26, T = 10, iw = W - L - 8, ih = H - B - T, n = d.values.length, x = i => L + (n === 1 ? iw / 2 : i * iw / (n - 1)), y = v => T + ih - ih * v / max;
      [0, .5, 1].forEach(f => { svg.append(el('line', { x1: L, x2: W - 8, y1: T + ih * (1 - f), y2: T + ih * (1 - f), stroke: GRID }), el('text', { x: 0, y: T + ih * (1 - f) + 4, fill: TXT, 'font-size': 13 }, Math.round(max * f))); });
      if (kind === 'line') {
        svg.append(el('polygon', { points: `${x(0)},${T + ih} ${d.values.map((v, i) => `${x(i)},${y(v)}`).join(' ')} ${x(n - 1)},${T + ih}`, fill: 'rgba(61,139,255,.18)' }), el('polyline', { points: d.values.map((v, i) => `${x(i)},${y(v)}`).join(' '), fill: 'none', stroke: BLUE, 'stroke-width': 2.5 }));
      } else {
        const bw = Math.max(3, iw / n - 4); d.values.forEach((v, i) => svg.append(el('rect', { x: x(i) - bw / 2, y: y(v), width: bw, height: T + ih - y(v), rx: 2, fill: PURPLE })));
      }
      const fmt = l => /^\d\d-\d\d$/.test(l) ? `${l.slice(3)}/${l.slice(0, 2)}` : l;      // 12-05 -> 05/12
      [[0, 'start'], [Math.floor(n / 2), 'middle'], [n - 1, 'end']].forEach(([i, anchor]) => svg.append(el('text', { x: i === 0 ? L : i === n - 1 ? W - 8 : x(i), y: H - 6, fill: TXT, 'font-size': 13, 'text-anchor': anchor }, fmt(d.labels[i]))));
    }
    const title = el('title', {}, d.labels.map((l, i) => `${l}: ${d.values[i]}`).join('; ')); svg.prepend(title); box.append(svg);
  });
})();
