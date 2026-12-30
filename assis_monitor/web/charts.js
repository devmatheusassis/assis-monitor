'use strict';
// Gráficos em SVG, sem biblioteca. Todos os da mesma tela mostram o mesmo instante ao passar o ponteiro.

const nice = m => { if (!(m > 0)) return 1; const p = 10 ** Math.floor(Math.log10(m)); return [1, 2, 2.5, 5, 10].map(x => x * p).find(x => x >= m) };
const tickTime = (t, span) => new Date(t * 1000).toLocaleString(LOCALE(), span <= 172800 ? {hour: '2-digit', minute: '2-digit'} : {day: '2-digit', month: '2-digit'});
/** Horas redondas (ou meia-noite, em períodos longos), no fuso deste aparelho. */
function tickAt(a, b, n) {
  const s = [600, 900, 1800, 3600, 7200, 10800, 14400, 21600, 43200, 86400, 172800, 432000, 604800, 1209600, 2592000, 5184000, 7776000].find(x => (b - a) / x <= n + .5) || 7776000, z = new Date(b * 1000).getTimezoneOffset() * 60, out = [];
  for (let t = Math.ceil((a - z) / s) * s + z; t <= b; t += s) if (t - a > (b - a) * .04 && b - t > (b - a) * .04) out.push(t);
  return out;
}
const fullTime = t => new Date(t * 1000).toLocaleString(LOCALE(), {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'});

function spark(points) {
  const v = points.filter(x => x != null);
  if (v.length < 3) return '<svg class="spark" aria-hidden="true"></svg>';
  const lo = Math.min(...v), hi = Math.max(...v), r = Math.max(hi - lo, 8), mid = (hi + lo) / 2, y = p => 28 - ((p - mid) / r + .5) * 26;
  const d = v.map((p, i) => `${i ? 'L' : 'M'}${(i / (v.length - 1) * 100).toFixed(2)} ${y(p).toFixed(1)}`).join('');
  return `<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path class="a" d="${d}L100 30L0 30Z"/><path d="${d}"/></svg>`;
}

/** c: {id, title, wide, series: [{k, max, n}], fmt, top (máximo fixo), floor, limit: {v, n}} */
function chartHTML(c) {
  return `<section class="chart ${c.wide ? 'w' : ''}" data-c="${c.id}"><header><b>${esc(c.title)}</b>${c.series.length > 1 ? c.series.map((s, i) => `<span class="lg s${i + 1}">${esc(s.n)}</span>`).join('') : ''}<small></small></header><div class="pl"></div></section>`;
}

function drawChart(box, c, d, on) {
  const pl = $('.pl', box), W = Math.max(260, pl.clientWidth), H = c.wide && !narrow.matches ? 190 : 150, A = {l: 4, r: c.fmt == rate ? 62 : 44, t: 8, b: 20};
  const rows = d.rows, x0 = d.start, x1 = d.end, X = t => A.l + (t - x0) / (x1 - x0) * (W - A.l - A.r);
  const vals = rows.flatMap(r => c.series.flatMap(s => [r[s.k], s.max ? r[s.max] : null])).filter(v => v != null);
  if (!vals.length) { pl.innerHTML = `<p class="note ct" style="margin:2.5rem 0">${L('Sem dados neste período', 'No data for this period')}</p>`; return }
  const low = c.floor ? Math.floor((Math.min(...vals) - 4) / 10) * 10 : 0;
  const top = c.top || (c.floor ? Math.ceil((Math.max(...vals, c.limit?.v || 0) + 2) / 10) * 10 : nice(Math.max(...vals) * 1.05));
  const Y = v => A.t + (1 - (v - low) / (top - low)) * (H - A.t - A.b), base = H - A.b;
  // um buraco nos dados aparece como buraco, não como linha reta
  const runs = k => { const out = []; let cur = null, prev = 0; for (const r of rows) { if (r[k] == null) { cur = null; continue } if (!cur || r.t - prev > d.step * 2.5) out.push(cur = []); cur.push(r); prev = r.t } return out };
  const path = (run, k) => run.map((r, i) => `${i ? 'L' : 'M'}${X(r.t).toFixed(1)} ${Y(r[k]).toFixed(1)}`).join('') + (run.length == 1 ? 'h.1' : '');
  const steps = [0, .5, 1].map(p => low + p * (top - low));
  const n = W < 420 ? 3 : 5, ticks = tickAt(x0, x1, n);
  let g = steps.map(v => `<line class="gl" x1="${A.l}" x2="${W - A.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${W - A.r + 6}" y="${Y(v) + 4}">${c.axis ? c.axis(v) : c.fmt(v)}</text>`).join('')
    + ticks.map(t => `<text x="${X(t)}" y="${H - 5}" text-anchor="middle">${tickTime(t, x1 - x0)}</text>`).join('');
  for (const e of d.events.filter(e => c.events?.includes(e.kind))) { const a = Math.max(A.l, X(e.start)), b = Math.min(W - A.r, X(e.end || x1)); if (b >= a) g += `<rect class="evb" x="${a}" width="${Math.max(2, b - a)}" y="${A.t}" height="${base - A.t}"/>` }
  c.series.forEach((s, i) => {
    let p = '';
    for (const run of runs(s.k)) {
      if (s.max) p += `<path class="mx" d="${path(run, s.max)}${[...run].reverse().map(r => `L${X(r.t).toFixed(1)} ${Y(r[s.k]).toFixed(1)}`).join('')}Z"/>`;
      else if (c.series.length == 1) p += `<path class="ar1" d="${path(run, s.k)}L${X(run.at(-1).t)} ${base}L${X(run[0].t)} ${base}Z"/>`;
      p += `<path class="ln1" d="${path(run, s.k)}"/>`;
    }
    g += `<g class="s${i + 1}">${p}</g>`;
  });
  if (c.limit && c.limit.v <= top && c.limit.v >= low) g += `<line class="lim" x1="${A.l}" x2="${W - A.r}" y1="${Y(c.limit.v)}" y2="${Y(c.limit.v)}"/><text x="${A.l + 4}" y="${Y(c.limit.v) - 5}">${esc(c.limit.n)} ${c.fmt(c.limit.v)}</text>`;
  pl.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" tabindex="0" aria-label="${esc(c.title)}. ${L('Use as setas para percorrer.', 'Use the arrow keys to move.')}">${g}<g class="hv"></g></svg>`;
  const svg = $('svg', pl);
  const nearest = px => { const t = x0 + (px / svg.clientWidth * W - A.l) / (W - A.l - A.r) * (x1 - x0); let b = 0; rows.forEach((r, i) => { if (Math.abs(r.t - t) < Math.abs(rows[b].t - t)) b = i }); return b };
  const at = e => nearest(e.clientX - svg.getBoundingClientRect().left);
  svg.onpointermove = e => on.move(at(e), svg);
  svg.onpointerleave = () => on.move(null);
  svg.onclick = e => on.pick(at(e));
  svg.onkeydown = e => { if (['ArrowLeft', 'ArrowRight'].includes(e.key)) { e.preventDefault(); on.key(e.key == 'ArrowLeft' ? -1 : 1, svg) } if (e.key == 'Enter') on.pick(null) };
  svg.onblur = () => on.move(null);
  box.mark = i => {
    const r = rows[i];
    $('.hv', svg).innerHTML = !r ? '' : `<line class="cross" x1="${X(r.t)}" x2="${X(r.t)}" y1="${A.t}" y2="${base}"/>` + c.series.map((s, k) => r[s.k] == null ? '' : `<circle class="dot s${k + 1}" r="4.5" cx="${X(r.t)}" cy="${Y(r[s.k])}"/>`).join('');
    return r && {x: svg.getBoundingClientRect().left + X(r.t) / W * svg.clientWidth, y: svg.getBoundingClientRect().top};
  };
}

/** Desenha um grupo de gráficos com o ponteiro sincronizado. pick recebe o instante tocado. */
function charts(root, list, d, pick) {
  $('.tip')?.remove();
  const tip = document.createElement('div'); tip.className = 'tip'; tip.hidden = true; tip.setAttribute('role', 'status'); root.append(tip);
  const boxes = list.map(c => $(`[data-c="${c.id}"]`, root));
  let cur = null;
  const move = (i, svg) => {
    cur = i ?? cur;
    let pos;
    boxes.forEach((b, k) => { const p = b.mark?.(i ?? -1); if (svg && b.contains(svg)) pos = [p, list[k]] });
    tip.hidden = i == null || !pos?.[0];
    if (tip.hidden) return;
    const r = d.rows[i], c = pos[1];
    tip.innerHTML = `<b>${fullTime(r.t)}</b>` + c.series.map((s, k) => `<span>${c.series.length > 1 ? `<em class="lg s${k + 1}"></em>` : ''}${esc(s.n)}<i>${r[s.k] == null ? '–' : c.fmt(r[s.k])}</i></span>${s.max && r[s.max] != null ? `<span>${L('Pico', 'Peak')}<i>${c.fmt(r[s.max])}</i></span>` : ''}`).join('') + (c.limit ? `<span>${esc(c.limit.n)}<i>${c.fmt(c.limit.v)}</i></span>` : '');
    tip.style.left = Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, pos[0].x + 12 + tip.offsetWidth > innerWidth ? pos[0].x - tip.offsetWidth - 12 : pos[0].x + 12)) + 'px';
    tip.style.top = Math.max(8, pos[0].y + 4) + 'px';
  };
  const on = {move, pick: i => { const r = d.rows[i ?? cur]; if (r) pick(r.t) }, key: (s, svg) => move(Math.max(0, Math.min(d.rows.length - 1, (cur ?? d.rows.length) + s)), svg)};
  list.forEach((c, k) => drawChart(boxes[k], c, d, on));
}
