'use strict';
const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const local = {get: (k, d) => { try { return JSON.parse(localStorage.getItem('am_' + k)) ?? d } catch { return d } }, set: (k, v) => { try { v == null ? localStorage.removeItem('am_' + k) : localStorage.setItem('am_' + k, JSON.stringify(v)) } catch {} }};
// idioma: L('texto em português', 'text in English')
let LANG = local.get('lang', 'en');
const L = (pt, en) => LANG == 'pt' ? pt : en;
const LOCALE = () => L('pt-BR', /^en/.test(navigator.language) ? navigator.language : 'en-GB');
function setLang(v) {
  LANG = v == 'pt' ? 'pt' : 'en'; local.set('lang', LANG); document.documentElement.lang = L('pt-BR', 'en');
  $('#nav')?.setAttribute('aria-label', L('Seções', 'Sections'));
}
const narrow = matchMedia('(max-width:860px)'), coarse = matchMedia('(pointer:coarse)');

// tamanhos: valem só neste aparelho
const LOOK = {ui: [70, 130, () => narrow.matches ? 90 : 85], text: [80, 140, () => 100]};
const look = k => local.get(k, LOOK[k][2]());
function applyLook() {
  const r = document.documentElement.style;
  r.setProperty('--z', look('ui') / 100); r.setProperty('--t', look('text') / 100);
}

const P = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  cloud: '<path d="M7 19a4.5 4.5 0 0 1-.5-9A6 6 0 0 1 18 9.5 4.8 4.8 0 0 1 17.5 19z"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>',
  gear: '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="3"/><circle cx="8" cy="17" r="3"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  ok: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7"/>',
  bad: '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  alert: '<path d="M12 4 2.5 20h19zM12 10v4M12 17h.01"/>',
  dots: '<path d="M12 5h.01M12 12h.01M12 19h.01" stroke-width="3"/>',
  down: '<path d="M12 4v12M7 11l5 5 5-5M4 20h16"/>',
  lang: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.6 3.8 5.6 3.8 9s-1.2 6.4-3.8 9c-2.6-2.6-3.8-5.6-3.8-9s1.2-6.4 3.8-9Z"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2.5"/><path d="M16 8V5.5A2.5 2.5 0 0 0 13.5 3h-8A2.5 2.5 0 0 0 3 5.5v8A2.5 2.5 0 0 0 5.5 16H8"/>',
  shield: '<path d="M12 3 5 6v5c0 5 3 8.5 7 10 4-1.5 7-5 7-10V6zM9 12l2 2 4-4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  home: '<path d="M3 11 12 4l9 7M6 9.5V20h12V9.5"/>',
  downarrow: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  sync: '<path d="M20 11a8 8 0 0 0-14-4L3 10M3 4v6h6M4 13a8 8 0 0 0 14 4l3-3M21 20v-6h-6"/>',
  link: '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  pulse: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M10 10h4v4h-4zM9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
  temp: '<path d="M14 14.5V5a2 2 0 0 0-4 0v9.5a4 4 0 1 0 4 0z"/><path d="M12 9v7"/>',
  mem: '<rect x="3" y="7" width="18" height="9" rx="1.5"/><path d="M7 10v3M11 10v3M15 10v3M6 16v3M10 16v3M14 16v3M18 16v3"/>',
  disk: '<rect x="3" y="13" width="18" height="7" rx="2"/><path d="M4 13 6.5 5h11L20 13M7 16.5h.01M10.5 16.5h.01"/>',
  net: '<path d="M7 20V5M3.5 8.5 7 5l3.5 3.5M17 4v15M13.5 15.5 17 19l3.5-3.5"/>',
  chart: '<path d="M4 4v16h16M8 15l3.5-5 3 3L19 7"/>',
  update: '<circle cx="12" cy="12" r="9"/><path d="M12 16V8M8.5 11.5 12 8l3.5 3.5"/>',
  logs: '<path d="M5 4h14v16H5zM8.5 9h7M8.5 12.5h7M8.5 16h4"/>',
  server: '<rect x="4" y="4" width="16" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="16" height="6.5" rx="1.5"/><path d="M7.5 7.2h.01M7.5 16.7h.01M11 7.2h5M11 16.7h5"/>',
  grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
  table: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M9 10v9"/>',
  hide: '<path d="M4 4l16 16M9.5 6a9.5 9.5 0 0 1 12 6 14 14 0 0 1-2.6 3.6M6 7.6A14 14 0 0 0 2.5 12s3.5 6.5 9.5 6.5a9 9 0 0 0 4-.9"/>',
};
const ic = (n, s = 20) => `<svg style="width:${s / 16}rem;height:${s / 16}rem" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || P.info}</svg>`;

// ---------- formatos ----------
const size = n => n < 1000 ? n + ' B' : n < 1e6 ? (n / 1e3).toFixed(n < 1e4 ? 1 : 0).replace('.', L(',', '.')) + ' KB' : n < 1e9 ? (n / 1e6).toFixed(n < 1e7 ? 1 : 0).replace('.', L(',', '.')) + ' MB' : (n / 1e9).toFixed(1).replace('.', L(',', '.')) + ' GB';
const num = (v, d = 0) => v == null ? '–' : (+v).toFixed(d).replace('.', L(',', '.'));
const pct = v => num(v, v < 10 && v % 1 >= .05 ? 1 : 0) + '%';
const deg = v => num(v) + ' °C';
const rate = v => size(Math.round(v || 0)) + '/s';
function ago(t) {
  const s = Math.max(0, Date.now() / 1000 - t), f = (n, a, b, c, d) => L(`há ${n} ${n == 1 ? a : b}`, `${n} ${n == 1 ? c : d} ago`);
  return s < 60 ? L('agora', 'just now') : s < 3600 ? f(Math.round(s / 60), 'minuto', 'minutos', 'minute', 'minutes') : s < 129600 ? f(Math.round(s / 3600), 'hora', 'horas', 'hour', 'hours') : f(Math.round(s / 86400), 'dia', 'dias', 'day', 'days');
}
function span(s) {
  const f = (n, a, b, c, d) => `${n} ${n == 1 ? L(a, c) : L(b, d)}`;
  return s < 90 ? f(Math.round(s), 'segundo', 'segundos', 'second', 'seconds') : s < 5400 ? f(Math.round(s / 60), 'minuto', 'minutos', 'minute', 'minutes') : s < 129600 ? f(Math.round(s / 3600), 'hora', 'horas', 'hour', 'hours') : f(Math.round(s / 86400), 'dia', 'dias', 'day', 'days');
}
const hour = t => new Date(t * 1000).toLocaleTimeString(LOCALE(), {hour: '2-digit', minute: '2-digit'});
function when(t) {
  const d = new Date(t * 1000), n = new Date(), k = x => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  const diff = Math.round((k(n) - k(d)) / 864e5);
  return diff == 0 ? L('hoje, ', 'today, ') + hour(t) : diff == 1 ? L('ontem, ', 'yesterday, ') + hour(t) : diff == -1 ? L('amanhã, ', 'tomorrow, ') + hour(t) : d.toLocaleDateString(LOCALE(), {day: '2-digit', month: '2-digit', year: 'numeric'});
}
const plural = (n, a, b) => n + ' ' + (n == 1 ? a : b);

// ---------- servidor ----------
const fault = (msg, body = {}) => Object.assign(new Error(msg), {body, need: body.need});
async function send(method, url, body, json = true) {
  let r;
  try { r = await fetch('api/' + url, {method, headers: {'X-Assis': '1', ...(json ? {'Content-Type': 'application/json'} : {})}, body: json ? JSON.stringify(body || {}) : body}) }
  catch { throw fault(L('Sem conexão com o Home Assistant.', 'No connection to Home Assistant.'), {need: 'offline'}) }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw fault(d?.error || (r.status == 401 || r.status == 403 ? L('O acesso expirou. Abra a página de novo.', 'Your session expired. Open the page again.') : L(`O Assis Monitor não respondeu (erro ${r.status}).`, `Assis Monitor didn’t respond (error ${r.status}).`)), d || {});
  return d;
}
const api = (path, body) => send('POST', path, body);
/** Executa mostrando o erro, se houver. Devolve undefined quando falha. */
async function attempt(fn) { try { return await fn() } catch (e) { if (e.need != 'cancelled') toast(e.message, true); else toast(L('Cancelado', 'Cancelled')) } }

// ---------- folhas, menus, avisos ----------
let toastT;
function toast(t, bad) { const e = $('#toast'); e.textContent = t; e.className = 'on' + (bad ? ' bad' : ''); clearTimeout(toastT); toastT = setTimeout(() => e.classList.remove('on'), bad ? 5000 : 2600) }

function sheet(title, body, foot = '', o = {}) {
  const back = document.createElement('div'), before = document.activeElement;
  back.className = 'back';
  back.innerHTML = `<div class="sheet ${o.cls || ''}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><header><h2>${esc(title)}</h2><button class="ib" data-x aria-label="${L('Fechar', 'Close')}">${ic('x')}</button></header><div class="body">${body}</div>${foot && `<footer>${foot}</footer>`}</div>`;
  const close = () => { if (!back.isConnected) return; back.remove(); removeEventListener('keydown', key, true); o.onclose?.(); if (!coarse.matches) before?.focus?.() };
  const key = e => {
    if ($('#layer').lastElementChild != back) return;
    if (e.key == 'Escape') { e.stopPropagation(); close() }
    if (e.key == 'Tab') {
      const f = $$('button:not(:disabled),input,textarea,select,[tabindex="0"]', back).filter(x => x.offsetParent), i = f.indexOf(document.activeElement);
      if (e.shiftKey ? i <= 0 : i == f.length - 1) { e.preventDefault(); f.at(e.shiftKey ? -1 : 0)?.focus() }
    }
  };
  back.addEventListener('pointerdown', e => { if (e.target == back) { e.preventDefault(); close() } });
  $('[data-x]', back).onclick = close;
  addEventListener('keydown', key, true);
  $('#layer').append(back);
  (o.focus ? $(o.focus, back) : $('[data-x]', back))?.focus({preventScroll: true});
  back.close = close;
  return back;
}
/** Pergunta com vários caminhos. buttons: [[valor, texto, classe]]. Devolve o valor ou null. */
function choose(title, html, buttons) {
  return new Promise(res => {
    let v = null;
    const s = sheet(title, html, buttons.map(([k, t, c], i) => `<button class="b grow ${c || ''}" data-i="${i}">${esc(t)}</button>`).join(''), {onclose: () => res(v), focus: `[data-i="${buttons.length - 1}"]`});
    $$('footer button', s).forEach(b => b.onclick = () => { v = buttons[b.dataset.i][0]; s.close() });
  });
}
const ask = (title, html, yes, danger) => choose(title, html, [[null, L('Cancelar', 'Cancel')], [true, yes, danger ? 'dan' : 'pri']]);

/** Menu de ações: folha no celular, caixa ao lado do ponteiro no computador. items: [{i, t, s, go, dan, on} | null] */
function menu(items, at, title = '') {
  items = items.filter((x, i, a) => x !== undefined && x !== false && !(x === null && (!i || a[i - 1] === null)));
  const html = items.map((x, i) => x ? `<button role="menuitem" class="mi ${x.dan ? 'dan' : ''}" data-i="${i}">${ic(x.i)}<span>${esc(x.t)}${x.s ? `<small>${esc(x.s)}</small>` : ''}</span>${x.on ? ic('check', 18) : ''}</button>` : '<hr>').join('');
  if (narrow.matches) {
    const s = sheet(title || L('Opções', 'Options'), `<div class="menu" role="menu">${html}</div>`, '', {cls: 'ms'});
    $$('.mi', s).forEach(b => b.onclick = () => { s.close(); items[b.dataset.i].go() });
    return;
  }
  const m = document.createElement('div'), before = document.activeElement;
  m.className = 'menu pop'; m.setAttribute('role', 'menu'); m.innerHTML = html;
  $('#layer').append(m);
  const r = at.getBoundingClientRect ? at.getBoundingClientRect() : {left: at.x, right: at.x, bottom: at.y, top: at.y};
  const x = at.getBoundingClientRect && r.left + m.offsetWidth > innerWidth - 8 ? r.right - m.offsetWidth : r.left;
  m.style.left = Math.max(8, Math.min(x, innerWidth - m.offsetWidth - 8)) + 'px';
  m.style.top = (r.bottom + 4 + m.offsetHeight > innerHeight - 8 ? Math.max(8, r.top - m.offsetHeight - 4) : r.bottom + 4) + 'px';
  const off = () => { m.remove(); removeEventListener('pointerdown', out, true); removeEventListener('keydown', key, true); removeEventListener('blur', off) };
  const out = e => { if (!m.contains(e.target)) off() };
  const key = e => {
    const f = $$('.mi', m), i = f.indexOf(document.activeElement);
    if (e.key == 'Escape' || e.key == 'Tab') { e.preventDefault(); e.stopPropagation(); off(); before?.focus?.() }
    if (e.key == 'ArrowDown' || e.key == 'ArrowUp') { e.preventDefault(); e.stopPropagation(); f.at((i + (e.key == 'ArrowDown' ? 1 : -1)) % f.length)?.focus() }
  };
  addEventListener('pointerdown', out, true); addEventListener('keydown', key, true); addEventListener('blur', off);
  $$('.mi', m).forEach(b => b.onclick = () => { off(); items[b.dataset.i].go() });
  $('.mi', m)?.focus({preventScroll: true});
}
async function copyText(t, msg = L('Copiado', 'Copied')) {
  try { await navigator.clipboard.writeText(t) }
  catch {
    const a = document.createElement('textarea'), f = document.activeElement;
    a.value = t; a.style.cssText = 'position:fixed;opacity:0;top:0'; ($('#layer').lastElementChild || document.body).append(a); a.select();
    const ok = document.execCommand('copy'); a.remove(); f?.focus?.({preventScroll: true});
    if (!ok) return toast(L('O navegador não deixou copiar', 'The browser blocked copying'), true);
  }
  toast(msg);
}
const empty = (i, t, s = '', b = '') => `<div class="empty">${ic(i, 38)}<b>${esc(t)}</b>${esc(s)}${b && `<div>${b}</div>`}</div>`;
