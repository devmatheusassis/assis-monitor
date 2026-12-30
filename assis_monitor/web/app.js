'use strict';
// Navegação e início.
const PAGES = {home: [pHome, 10], perf: [pPerf, 60], problems: [pProblems, 60], updates: [pUpdates, 30], logs: [pLogs, 5], backups: [pBackups, 30], apps: [pApps, 30], system: [pSystem, 30], settings: [pSettings, 0]};
const autoTheme = () => matchMedia('(prefers-color-scheme:light)').matches ? 'claro' : 'grafite';
const theme = () => { document.documentElement.dataset.theme = S.settings.theme == 'auto' ? autoTheme() : S.settings.theme || 'grafite' };
const MENU = () => [['home', 'pulse', L('Visão geral', 'Overview')], ['perf', 'chart', L('Desempenho', 'Performance')], ['problems', 'alert', L('Problemas', 'Problems')], ['updates', 'update', L('Atualizar', 'Updates')], ['logs', 'logs', L('Registros', 'Logs')], ['backups', 'shield', 'Backups'], ['apps', 'grid', 'Apps'], ['system', 'server', L('Sistema', 'System')], ['settings', 'gear', L('Ajustes', 'Settings')]];
function drawNav() {
  const m = MENU(), more = m.findIndex(x => x[0] == S.page) > 3;
  $('#nav').innerHTML = `<button class="brand" data-p="home" aria-label="${L('Início do Assis Monitor', 'Assis Monitor home')}"><img src="icon.svg" width="34" height="34" alt=""></button>` + m.map(([k, i, n], j) => `<button data-p="${k}" class="n-${k} ${j > 3 ? 'd' : ''} ${k == S.page ? 'on' : ''}" ${k == S.page ? 'aria-current="page"' : ''}>${ic(i, 21)}<span>${n}</span></button>`).join('') + `<button data-p="more" class="n-more ${more ? 'on' : ''}">${ic('dots', 21)}<span>${L('Mais', 'More')}</span></button>`;
}
$('#nav').onclick = e => {
  const b = e.target.closest('[data-p]'), p = b?.dataset.p;
  if (p == 'more') return menu(MENU().slice(4).map(([k, i, t]) => ({i, t, on: S.page == k, go: () => go(k)})), b, L('Mais', 'More'));
  if (p) go(p);
};
function go(p, focus = null, quiet) {
  if (!quiet && p != S.page) history.pushState({p}, '');
  S.page = p; S.focus = focus; S.resize = null;
  if (p != 'logs') LOG.live = false;
  drawNav(); V.scrollTop = 0;
  S.at = Date.now();
  Promise.resolve(PAGES[p][0](true)).then(() => sync());
}
/** Leva até o item pedido por outra tela. */
function reveal() { if (!S.focus) return; const e = $(`[data-key="${CSS.escape(S.focus)}"]`, V); S.focus = null; e?.scrollIntoView({block: 'start'}) }
const refresh = () => { S.at = Date.now(); return PAGES[S.page][0]() };
/** Mostra no botão do topo de quando são os dados da tela. */
function stamp(p, at) {
  S.stamps[p] = at;
  const b = $('.sync', V);
  if (!b || S.page != p) return;
  $('span', b).textContent = hms(at); b.title = stampTip(at); b.setAttribute('aria-label', b.title); b.classList.toggle('spin', !!S.syncing);
}
// a pessoa está no meio de algo que redesenhar a tela atrapalharia
const engaged = () => $('#layer').children.length || String(getSelection()) || document.activeElement?.closest('#v-page input,#v-page select');
/** Relê no servidor o que a tela mostra e redesenha. now: a pessoa tocou no botão. */
async function sync(now) {
  const p = S.page, id = S.syncing = (S.syncId = (S.syncId || 0) + 1);
  if (p == 'settings') return S.syncing = 0;
  S.at = Date.now();
  try {
    if (!now && !S.stamps[p]) stamp(p, (await api('sync', {page: p, look: true})).at);
    stamp(p, S.stamps[p]);
    const d = await api('sync', {page: p, now: !!now});
    if (S.syncing == id) S.syncing = 0;
    if (S.page != p || !now && engaged()) return S.page == p && stamp(p, S.stamps[p]);
    if (p != 'logs' || now) await refresh();
    stamp(p, d.at);
    if (now) toast(d.late.length ? L('Parte das informações não respondeu a tempo', 'Some information didn’t respond in time') : L('Atualizado', 'Refreshed'));
  } catch (e) { if (now) toast(e.message) }
  finally { if (S.syncing == id) S.syncing = 0; if (S.page == p) stamp(p, S.stamps[p]) }
}
addEventListener('popstate', e => {
  const l = $('#layer').lastElementChild;
  if (l?.close) { history.pushState({p: S.page}, ''); return l.close() }
  go(e.state?.p || 'home', null, true);
});
// atualiza sozinho só com a tela visível, sem folha aberta e sem texto selecionado ou sendo digitado
let working = false;
setInterval(async () => {
  const every = PAGES[S.page][1];
  if (working || document.hidden || !every || S.syncing || S.page == 'logs' && !LOG.live || Date.now() - S.at < every * 1000 || engaged()) return;
  working = true;
  try { await (S.page == 'logs' ? refresh().then(() => stamp('logs', Date.now() / 1000)) : sync()) } finally { working = false }
}, 1000);
document.addEventListener('visibilitychange', () => { if (!document.hidden && !engaged()) sync() });
matchMedia('(prefers-color-scheme:light)').addEventListener('change', theme);
narrow.addEventListener('change', () => { applyLook(); drawNav() });
let rz; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => S.resize?.(), 150) });

(async () => {
  setLang(LANG); applyLook();
  try { const d = await api('state'); Object.assign(S, d) }
  catch (e) {
    document.body.innerHTML = `<div class="empty" style="margin:auto">${ic('bad', 38)}<b>${L('Não foi possível abrir', 'Couldn’t open')}</b>${esc(e.message)}<div><button class="b pri">${L('Tentar de novo', 'Try again')}</button></div></div>`;
    $('button').onclick = () => location.reload();
    return;
  }
  setLang(S.settings.lang); theme();
  const p = local.get('page', 'home'); local.set('page', null);
  history.replaceState({p}, '');
  go(PAGES[p] ? p : 'home', null, true);
  if (!local.get('sidebar_asked', false)) {
    SYS = await api('system').catch(() => ({sidebar: null}));
    local.set('sidebar_asked', true);
    if (SYS.sidebar === false && await ask(L('Pôr na barra lateral?', 'Add to the sidebar?'), `<p>${L('O Assis Monitor pode ficar no menu à esquerda do Home Assistant, para abrir com um toque. Só administradores veem.', 'Assis Monitor can sit in the menu on the left of Home Assistant, one tap away. Only administrators see it.')}</p>`, L('Mostrar na barra lateral', 'Show in sidebar'))) { const r = await attempt(() => api('system', {sidebar: true})); if (r) { SYS = r; toast(L('Na barra lateral', 'Added to the sidebar')) } }
  }
})();
