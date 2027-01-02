'use strict';
// Telas. Cada uma desenha em V e devolve, se quiser, uma função para se atualizar sozinha.
const V = $('#v-page'), S = {stamps: {}, syncing: 0, page: 'home', settings: {}, version: '', open: new Set()};
const page = html => { V.innerHTML = `<div class="wrap">${html}</div>` };
const hms = t => t ? new Date(t * 1000).toLocaleTimeString('pt-BR', {hourCycle: 'h23'}) : '--:--:--';
const stampTip = t => L('Atualizar agora. Dados lidos: ', 'Refresh now. Data read: ') + (t ? new Date(t * 1000).toLocaleString(L('pt-BR', 'en')) : '–');
const syncBtn = () => { const t = S.stamps[S.page]; return `<button class="ib t sync ${S.syncing ? 'spin' : ''}" data-a="sync" title="${stampTip(t)}" aria-label="${stampTip(t)}">${ic('sync')}<span>${hms(t)}</span></button>` };
const top_ = (t, extra = '') => `<div class="top"><h1>${t}</h1>${S.page == 'settings' ? '' : syncBtn()}${extra}</div>`;
const loading = t => { V.onclick = null; page(top_(t) + `<div class="loading">${L('Carregando…', 'Loading…')}</div>`) };
const act = map => { V.onclick = e => { const b = e.target.closest('[data-a]'); if (b && V.contains(b)) b.dataset.a == 'sync' ? sync(true) : map[b.dataset.a]?.(b, b.dataset.i) } };
const set = (t, s, c) => `<div class="set"><div class="tx"><b>${t}</b>${s ? `<small>${s}</small>` : ''}</div>${c}</div>`;
const sw = (a, on, l, i = '') => `<button class="sw" role="switch" data-a="${a}" data-i="${esc(i)}" aria-checked="${!!on}" aria-label="${esc(l)}"></button>`;
const LV = {0: 'ok', 1: 'info', 2: 'alert', 3: 'bad'};
const tag = (t, l) => `<span class="tag ${l}">${esc(t)}</span>`;
const safeUrl = u => /^https:\/\//.test(u || '') ? esc(u) : '';
const failed = (t, e, again) => { page(top_(t) + empty('bad', L('Não foi possível carregar', 'Couldn’t load'), e.message, `<button class="b" data-a="again">${L('Tentar de novo', 'Try again')}</button>`)); act({again}) };
const btn = x => x.url ? (safeUrl(x.url) ? `<a class="b" target="_blank" rel="noopener" href="${safeUrl(x.url)}">${ic('link', 16)}${esc(x.t)}</a>` : '') : `<button class="b ${x.pri ? 'pri' : ''} ${x.danger ? 'dan' : ''}" data-a="${x.go ? 'goto' : 'do'}" data-i="${esc(JSON.stringify(x))}">${esc(x.t)}</button>`;

// ---------- ações, sempre com confirmação ----------
const ASK = {
  core_restart: () => [L('Reiniciar o Home Assistant?', 'Restart Home Assistant?'), L('A configuração é conferida antes. Automações e o alarme param por alguns minutos, até ele voltar.', 'The configuration is checked first. Automations and the alarm stop for a few minutes until it’s back.'), L('Reiniciar', 'Restart'), true],
  host_reboot: () => [L('Reiniciar o servidor inteiro?', 'Restart the whole server?'), L('Tudo para por alguns minutos: Home Assistant, câmeras, alarme e todos os apps.', 'Everything stops for a few minutes: Home Assistant, cameras, the alarm and every app.'), L('Reiniciar o servidor', 'Restart the server'), true],
  backup: () => [L('Fazer backup agora?', 'Back up now?'), L('Usa a configuração do backup automático do Home Assistant. O servidor pode ficar mais lento enquanto isso.', 'Uses Home Assistant’s automatic backup settings. The server may be slower meanwhile.'), L('Fazer backup', 'Back up')],
  backup_delete: x => [L('Apagar este backup?', 'Delete this backup?'), `${esc(x.name)}. ${L('Ele será apagado de todos os destinos, inclusive da nuvem. Não dá para desfazer.', 'It will be deleted from every destination, including the cloud. This can’t be undone.')}`, L('Apagar', 'Delete'), true],
  app_stop: x => [L(`Parar ${esc(x.name)}?`, `Stop ${esc(x.name)}?`), L('O que depende dele deixa de funcionar até você iniciar de novo.', 'Anything that depends on it stops working until you start it again.'), L('Parar', 'Stop'), true],
  app_restart: x => [L(`Reiniciar ${esc(x.name)}?`, `Restart ${esc(x.name)}?`), L('Ele fica fora do ar por alguns instantes.', 'It will be offline for a moment.'), L('Reiniciar', 'Restart')],
  update: x => [L(`Atualizar ${esc(x.name)}?`, `Update ${esc(x.name)}?`), `<b>${esc(x.from)} → ${esc(x.to)}</b><br>${x.backup ? L('Um backup é feito antes.', 'A backup is made first.') : L('Esta atualização não faz backup sozinha. Se houver dúvida, faça um antes.', 'This update doesn’t back up by itself. If in doubt, make one first.')} ${x.kind == 'os' ? L('O servidor inteiro reinicia.', 'The whole server restarts.') : x.kind == 'core' ? L('O Home Assistant reinicia, e as automações param por alguns minutos.', 'Home Assistant restarts, and automations stop for a few minutes.') : x.kind == 'custom' ? L('Vale depois de reiniciar o Home Assistant.', 'Takes effect after restarting Home Assistant.') : ''}`, L('Atualizar', 'Update')],
  suggestion: x => [`${esc(x.t)}?`, L('É a correção sugerida pelo Supervisor.', 'This is the fix suggested by the Supervisor.') + (x.danger ? ' ' + L('Pode parar o sistema por alguns minutos ou apagar dados.', 'It may stop the system for a few minutes or delete data.') : ''), esc(x.t), x.danger],
  purge: x => [L('Limpar o histórico antigo?', 'Clean old history?'), L(`Apaga os detalhes com mais de ${x.days} dias e compacta o banco. As estatísticas de longo prazo ficam. O servidor trabalha mais durante a limpeza, e não dá para desfazer.`, `Deletes details older than ${x.days} days and compacts the database. Long-term statistics stay. The server works harder during the cleanup, and it can’t be undone.`), L('Limpar', 'Clean'), true],
  clear_errors: () => [L('Limpar a lista de erros?', 'Clear the error list?'), L('Os que continuarem acontecendo voltam a aparecer.', 'Those still happening will show up again.'), L('Limpar', 'Clear')],
};
const DONE = {app_start: () => L('Iniciado', 'Started'), app_stop: () => L('Parado', 'Stopped'), app_restart: () => L('Reiniciado', 'Restarted'), backup: () => L('Backup iniciado', 'Backup started'), backup_delete: () => L('Backup apagado', 'Backup deleted'), core_check: () => L('A configuração está certa', 'The configuration is valid'), core_restart: () => L('Home Assistant reiniciado', 'Home Assistant restarted'),
  host_reboot: () => L('Reiniciando o servidor', 'Restarting the server'), update: () => L('Atualização iniciada', 'Update started'), suggestion: () => L('Correção aplicada', 'Fix applied'), reload_entry: () => L('Integração recarregada', 'Integration reloaded'), purge: () => L('Limpeza iniciada', 'Cleanup started')};
async function run(x, after) {
  if (ASK[x.do]) { const [t, m, y, d] = ASK[x.do](x); if (!await ask(t, `<p>${m}</p>`, y, d)) return }
  if (['core_restart', 'core_check', 'app_start', 'app_stop', 'app_restart', 'suggestion', 'reload_entry'].includes(x.do)) toast(L('Um momento…', 'One moment…'));
  const r = await attempt(() => api('action', x));
  if (!r) return;
  if (x.do == 'update') (S.asked ||= new Set()).add(x.id);
  if (DONE[x.do]) toast(DONE[x.do]());
  (after || refresh)(true);
}
const goto = x => { if (x.go == 'logs') Object.assign(LOG, {src: x.src || 'core', boot: x.boot || 0, bad: false, q: ''}); if (x.sig) S.open.add('e' + x.sig); if (x.id) S.open.add('u' + x.id); go(x.go, x.sig ? 'e' + x.sig : x.id ? 'u' + x.id : null) };
const COMMON = {goto: (b, i) => goto(JSON.parse(i)), do: (b, i) => run(JSON.parse(i)), open: (b, i) => { const c = b.closest('.todo'), on = !S.open.has(i); on ? S.open.add(i) : S.open.delete(i); c.classList.toggle('open', on); $('.more', c).hidden = !on; b.setAttribute('aria-expanded', on) }};

/** Linha que abre com a explicação. */
const fold = (key, level, title, sub, body) => `<article class="todo l${level} ${S.open.has(key) ? 'open' : ''}" data-key="${esc(key)}"><button data-a="open" data-i="${esc(key)}" aria-expanded="${S.open.has(key)}">${ic(LV[level])}<span class="tx"><b>${title}</b>${sub ? `<small>${sub}</small>` : ''}</span>${ic('downarrow', 18)}</button><div class="more" ${S.open.has(key) ? '' : 'hidden'}>${body}</div></article>`;
const whydo = (why, what) => `<dl>${why ? `<dt>${L('Por que acontece', 'Why it happens')}</dt><dd>${esc(why)}</dd>` : ''}${what ? `<dt>${L('O que fazer', 'What to do')}</dt><dd>${esc(what)}</dd>` : ''}</dl>`;

// ---------- visão geral ----------
async function pHome(first) {
  let d;
  try { d = await api('overview') } catch (e) { return first ? failed(L('Visão geral', 'Overview'), e, () => pHome(true)) : 0 }
  if (S.page != 'home') return;
  if (!d.ready) {
    page(top_(L('Visão geral', 'Overview')) + empty('pulse', L('Preparando a primeira análise', 'Preparing the first analysis'), L('Leva cerca de um minuto.', 'Takes about a minute.')));
    return;
  }
  const l = d.live, lim = d.limits, tr = d.trail, lv = (v, m, c) => v == null ? '' : v >= (c || 101) ? 'l3' : v >= m ? 'l2' : '';
  const tile = (i, k, v, cls, mid, sub, go) => `<button class="tile" data-a="goto" data-i='{"go":"${go}"}'><span class="k">${ic(i, 16)}${k}</span><span class="v ${cls}">${v}</span>${mid}<small>${sub}</small></button>`;
  const use = (t, i, list, f, max) => `<section class="box"><h3>${ic(i, 16)}${t}</h3>${list.length ? list.map(x => `<div class="use"><span>${esc(x.name)}</span><b>${f(x.v)}</b><i><u style="width:${Math.max(1, Math.min(100, x.v / max * 100))}%"></u></i></div>`).join('') : `<p class="note">${L('Medindo…', 'Measuring…')}</p>`}</section>`;
  const y = V.scrollTop, focus = document.activeElement?.closest?.('.todo')?.dataset.key;
  page(top_(L('Visão geral', 'Overview')) + `<div class="hero l${d.verdict.level}">${ic(LV[d.verdict.level], 34)}<div class="tx"><b>${esc(d.verdict.title)}</b><span>${esc(d.verdict.text)}</span></div></div>
    <div class="tiles">
      ${tile('cpu', L('Processador', 'CPU'), pct(l.cpu), lv(l.cpu, lim.cpu), spark(tr.map(x => x[1])), d.day?.cpu != null ? L(`média de 24 h: ${pct(Math.round(d.day.cpu))}`, `24 h average: ${pct(Math.round(d.day.cpu))}`) : L('últimos minutos', 'last few minutes'), 'perf')}
      ${tile('temp', L('Temperatura', 'Temperature'), l.temp == null ? '–' : deg(l.temp), lv(l.temp, lim.temp, lim.temp_crit), spark(tr.map(x => x[2])), l.temp == null ? L('sem sensor neste equipamento', 'no sensor on this machine') : d.day?.tempx != null ? L(`máxima de 24 h: ${deg(d.day.tempx)}`, `24 h peak: ${deg(d.day.tempx)}`) : '', 'perf')}
      ${tile('mem', L('Memória', 'Memory'), pct(Math.round(l.mem)), lv(l.mem, lim.mem), `<i class="meter ${lv(l.mem, lim.mem)}"><u style="width:${l.mem}%"></u></i>`, L(`${size(l.mem_free)} livres de ${size(l.mem_total)}`, `${size(l.mem_free)} free of ${size(l.mem_total)}`), 'perf')}
      ${tile('disk', L('Disco', 'Disk'), pct(Math.round(l.disk)), lv(l.disk, lim.disk, 93), `<i class="meter ${lv(l.disk, lim.disk, 93)}"><u style="width:${l.disk}%"></u></i>`, L(`${size(l.disk_free)} livres de ${size(l.disk_total)}`, `${size(l.disk_free)} free of ${size(l.disk_total)}`), 'system')}
    </div>
    <h2 class="sec">${L('O que fazer agora', 'What to do now')}</h2>
    <div class="list">${d.items.length ? d.items.map(f => fold('f' + f.id, f.level, esc(f.title), [f.when && ago(f.when), esc(f.do)].filter(Boolean).join(' · '), whydo(f.why) + `<div class="acts">${f.actions.map((a, i) => btn({...a, pri: !i})).join('')}<button class="b" data-a="hide" data-i="${esc(f.id)}">${ic('hide', 16)}${L('Ocultar', 'Hide')}</button></div>`)).join('') : `<div class="item">${ic('ok')}<span class="tx"><b>${L('Nada a fazer', 'Nothing to do')}</b><small>${L('Se algo mudar, aparece aqui.', 'If something changes, it shows up here.')}</small></span></div>`}</div>
    ${d.hidden.length ? `<button class="b s" style="margin-top:.625rem" data-a="hidden">${L(`Ver ${plural(d.hidden.length, 'item oculto', 'itens ocultos')}`, `View ${plural(d.hidden.length, 'hidden item', 'hidden items')}`)}</button>` : ''}
    <h2 class="sec">${L('Quem usa o servidor agora', 'Who is using the server now')}</h2>
    <div class="two">${use(L('Processador', 'CPU'), 'cpu', d.cpu, pct, 100)}${use(L('Memória', 'Memory'), 'mem', d.mem, size, l.mem_total)}</div>
    <h2 class="sec">${L('Resumo', 'Summary')}</h2>
    <div class="two">
      <button class="item" data-a="goto" data-i='{"go":"backups"}'>${ic('shield')}<span class="tx"><b>${L('Último backup', 'Last backup')}</b><small>${d.backup.last ? ago(d.backup.last) + (d.backup.next ? L(', próximo ', ', next ') + when(d.backup.next) : '') : L('nenhum', 'none')}</small></span>${ic('right', 18)}</button>
      <button class="item" data-a="goto" data-i='{"go":"updates"}'>${ic('update')}<span class="tx"><b>${L('Atualizações', 'Updates')}</b><small>${d.updates == null ? L('verificando…', 'checking…') : d.updates ? L(`${d.updates} para analisar`, `${d.updates} to review`) : L('tudo em dia', 'all up to date')}</small></span>${ic('right', 18)}</button>
      <button class="item" data-a="goto" data-i='{"go":"problems"}'>${ic('alert')}<span class="tx"><b>${L('Erros em 24 horas', 'Errors in 24 hours')}</b><small>${d.errors ? plural(d.errors, L('tipo diferente', 'different kind'), L('tipos diferentes', 'different kinds')) : L('nenhum', 'none')}</small></span>${ic('right', 18)}</button>
      <div class="item">${ic('clock')}<span class="tx"><b>${L('Servidor ligado há', 'Server up for')} ${span(d.uptime || 0)}</b><small>${d.latency == null ? L('Home Assistant sem responder', 'Home Assistant not responding') : L(`Home Assistant responde em ${Math.round(d.latency)} ms`, `Home Assistant responds in ${Math.round(d.latency)} ms`)}</small></span></div>
    </div>`);
  V.scrollTop = y;
  if (focus) $(`[data-key="${CSS.escape(focus)}"]>button`, V)?.focus({preventScroll: true});
  act({...COMMON, hide: async (b, i) => { if (await attempt(() => api('action', {do: 'hide', id: i}))) { toast(L('Oculto', 'Hidden')); pHome() } },
    hidden: () => { const s = sheet(L('Itens ocultos', 'Hidden items'), `<div class="list">${d.hidden.map(f => `<div class="item l${f.level}">${ic(LV[f.level])}<span class="tx"><b class="wr">${esc(f.title)}</b></span><button class="b s" data-h="${esc(f.id)}">${L('Mostrar', 'Show')}</button></div>`).join('')}</div>`); $$('[data-h]', s).forEach(b => b.onclick = async () => { if (await attempt(() => api('action', {do: 'hide', id: b.dataset.h, on: false}))) { s.close(); pHome() } }) }});
}

// ---------- desempenho ----------
const PF = {span: local.get('span', 86400), sort: 'cpu'};
async function pPerf(first) {
  if (first) loading(L('Desempenho', 'Performance'));
  let d;
  try { d = await api('history', {span: PF.span}) } catch (e) { return first ? failed(L('Desempenho', 'Performance'), e, () => pPerf(true)) : 0 }
  if (S.page != 'perf') return;
  const lim = d.limits, last = d.rows.at(-1) || {}, max = k => Math.max(...d.rows.map(r => r[k] ?? 0));
  const list = [
    {id: 'cpu', title: L('Processador', 'CPU'), wide: true, series: [{k: 'cpu', max: 'cpux', n: L('Média', 'Average')}], fmt: v => pct(Math.round(v)), top: 100, limit: {v: lim.cpu, n: L('Limite', 'Limit')}, events: ['cpu'], note: L(`pico de ${pct(Math.round(max('cpux')))}`, `peak ${pct(Math.round(max('cpux')))}`)},
    {id: 'temp', title: L('Temperatura', 'Temperature'), wide: true, series: [{k: 'temp', max: 'tempx', n: L('Média', 'Average')}], fmt: deg, floor: true, limit: {v: lim.temp, n: L('Limite', 'Limit')}, events: ['temp', 'thr'], note: max('tempx') ? L(`pico de ${deg(max('tempx'))}`, `peak ${deg(max('tempx'))}`) : ''},
    {id: 'mem', title: L('Memória', 'Memory'), series: [{k: 'mem', n: L('Em uso', 'In use')}], fmt: v => pct(Math.round(v)), top: 100, limit: {v: lim.mem, n: L('Limite', 'Limit')}, events: ['mem', 'oom'], note: last.swap > 1 ? L(`troca em disco: ${pct(Math.round(last.swap))}`, `swap: ${pct(Math.round(last.swap))}`) : ''},
    {id: 'busy', title: L('Disco ocupado', 'Disk busy'), series: [{k: 'busy', n: L('Tempo ocupado', 'Busy time')}], fmt: v => pct(Math.round(v)), top: 100, events: ['io'], note: ''},
    {id: 'net', title: L('Rede', 'Network'), series: [{k: 'rx', n: L('Recebido', 'Received')}, {k: 'tx', n: L('Enviado', 'Sent')}], fmt: rate, note: ''},
    {id: 'lat', title: L('Resposta do Home Assistant', 'Home Assistant response'), series: [{k: 'lat', n: L('Tempo', 'Time')}], fmt: v => Math.round(v) + ' ms', events: ['core_down'], note: ''},
  ];
  const y = V.scrollTop;
  page(top_(L('Desempenho', 'Performance'), `<button class="ib" data-a="table" aria-label="${L('Ver os números', 'View the numbers')}" title="${L('Ver os números', 'View the numbers')}">${ic('table')}</button>`) + `<div class="seg r">${[[3600, L('1 hora', '1 hour')], [21600, L('6 horas', '6 hours')], [86400, L('24 horas', '24 hours')], [604800, L('7 dias', '7 days')], [2592000, L('30 dias', '30 days')], [31536000, L('1 ano', '1 year')]].map(([v, t]) => `<button data-a="span" data-i="${v}" class="${PF.span == v ? 'on' : ''}" aria-pressed="${PF.span == v}">${t}</button>`).join('')}</div>
    ${d.rows.length < 2 ? empty('chart', L('Ainda sem histórico', 'No history yet'), L('Os gráficos aparecem depois de alguns minutos.', 'Charts appear after a few minutes.')) : `<div class="charts">${list.map(chartHTML).join('')}</div><p class="note">${L('Toque em um ponto para ver quem usava o servidor naquela hora. As faixas vermelhas marcam os picos.', 'Tap a point to see who was using the server at that time. Red bands mark the spikes.')}</p>`}
    ${d.events.length ? `<h2 class="sec">${L('O que aconteceu', 'What happened')}</h2><div class="list">${d.events.slice(0, 12).map(evHTML).join('')}</div>` : ''}
    <h2 class="sec">${L('Consumo por app no período', 'Usage per app in this period')}</h2><div class="box scr">${d.apps.length ? `<table class="tb"><thead><tr><th>App</th><th>${L('CPU média', 'Avg CPU')}</th><th>${L('CPU pico', 'Peak CPU')}</th><th>${L('Memória', 'Memory')}</th><th>${L('Rede', 'Network')}</th><th>${L('Disco', 'Disk')}</th></tr></thead><tbody>${d.apps.map(a => `<tr><td>${esc(a.name)}</td><td>${num(a.cpu, 1)}%</td><td>${num(a.cpux, 1)}%</td><td>${size(a.mem)}</td><td>${rate(a.rx + a.tx)}</td><td>${rate(a.rd + a.wr)}</td></tr>`).join('')}</tbody></table>` : `<p class="note">${L('Medindo…', 'Measuring…')}</p>`}</div>`);
  V.scrollTop = y;
  if (d.rows.length > 1) {
    list.forEach(c => { $(`[data-c="${c.id}"] header small`, V).textContent = c.note });
    const draw = () => charts($('.charts', V), list, d, t => moment(t, d.step));
    draw(); S.resize = draw;
  }
  act({...COMMON, span: (b, i) => { PF.span = +i; local.set('span', PF.span); pPerf() }, table: () => sheet(L('Números do período', 'Numbers for this period'), `<div class="scr"><table class="tb"><thead><tr><th>${L('Hora', 'Time')}</th><th>CPU</th><th>${L('Pico', 'Peak')}</th><th>°C</th><th>${L('Mem.', 'Mem.')}</th><th>${L('Disco', 'Disk')}</th></tr></thead><tbody>${[...d.rows].reverse().map(r => `<tr><td>${fullTime(r.t)}</td><td>${num(r.cpu)}%</td><td>${num(r.cpux)}%</td><td>${num(r.temp)}</td><td>${num(r.mem)}%</td><td>${num(r.busy)}%</td></tr>`).join('')}</tbody></table></div>`)});
}
async function moment(t, step) {
  const d = await attempt(() => api('moment', {t, step}));
  if (d) sheet(fullTime(t), d.apps.length ? `<p class="note">${L('Quem usava o servidor', 'Who was using the server')}</p>${d.apps.map(a => `<div class="use"><span>${esc(a.name)}</span><b>${num(a.cpu, 1)}% · ${size(a.mem)}</b><i><u style="width:${Math.max(1, Math.min(100, a.cpu))}%"></u></i></div>`).join('')}` : empty('clock', L('Sem medição dos apps nessa hora', 'No app measurements at that time'), L('Ela é feita a cada 2 minutos e guardada por 3 dias; depois, por hora.', 'They’re taken every 2 minutes and kept for 3 days; after that, hourly.')));
}
const evHTML = e => fold('v' + (e.id ?? e.kind), e.level, esc(e.title) + (e.peak ? `: ${e.peak}` : ''), when(e.start) + (e.end && e.end - e.start >= 20 && e.kind != 'reboot' ? L(', durou ', ', lasted ') + span(e.end - e.start) : !e.end ? L(', acontecendo agora', ', happening now') : ''),
  whydo(e.why, e.do) + (e.sure ? '' : `<p class="note">${L('A causa é uma suposição: as medições não bastam para ter certeza.', 'The cause is a guess: the measurements aren’t enough to be certain.')}</p>`) + (e.tops.length ? `<p class="note">${e.tops.slice(0, 4).map(t => `${esc(t.name)} ${pct(t.v)}${t.base != null ? L(` (normal ${pct(t.base)})`, ` (usual ${pct(t.base)})`) : ''}`).join(' · ')}</p>` : ''));

// ---------- problemas ----------
const PB = {span: 'day', tab: 'errors', q: '', hidden: false};
const canTr = () => LANG == 'pt' && S.settings.online && S.settings.translate != 'off';
async function pProblems(first) {
  if (first) loading(L('Problemas', 'Problems'));
  let d;
  try { d = await api('problems', {span: PB.span, hidden: PB.hidden}) } catch (e) { return first ? failed(L('Problemas', 'Problems'), e, () => pProblems(true)) : 0 }
  if (S.page != 'problems') return;
  if (S.focus?.startsWith('e')) PB.tab = 'errors';
  const y = V.scrollTop, q = PB.q.toLowerCase(), errs = d.errors.filter(e => !q || `${e.title} ${e.text} ${e.pt || ''} ${e.where} ${e.module}`.toLowerCase().includes(q));
  page(top_(L('Problemas', 'Problems'), `<button class="ib" data-a="report" aria-label="${L('Copiar relatório', 'Copy report')}" title="${L('Copiar relatório para pedir ajuda', 'Copy a report to ask for help')}">${ic('copy')}</button><button class="ib" data-a="more" aria-label="${L('Mais opções', 'More options')}">${ic('dots')}</button>`) + `
    <div class="seg r"><button data-a="tab" data-i="errors" class="${PB.tab == 'errors' ? 'on' : ''}" aria-pressed="${PB.tab == 'errors'}">${L('Erros', 'Errors')} (${d.errors.length})</button><button data-a="tab" data-i="events" class="${PB.tab == 'events' ? 'on' : ''}" aria-pressed="${PB.tab == 'events'}">${L('Picos e quedas', 'Spikes and outages')} (${d.events.length})</button></div>
    <div class="flts" style="margin-bottom:.75rem"><select data-span aria-label="${L('Período', 'Period')}">${[['day', L('Últimas 24 horas', 'Last 24 hours')], ['week', L('Últimos 7 dias', 'Last 7 days')], ['month', L('Últimos 30 dias', 'Last 30 days')]].map(([k, t]) => `<option value="${k}" ${PB.span == k ? 'selected' : ''}>${t}</option>`).join('')}</select>${PB.tab == 'errors' ? `<input type="search" value="${esc(PB.q)}" placeholder="${L('Filtrar', 'Filter')}" aria-label="${L('Filtrar', 'Filter')}">` : ''}</div>
    ${PB.hidden ? `<div class="wb info">${ic('hide')}<div>${L('Mostrando os erros ocultos', 'Showing hidden errors')}</div><button class="b s" data-a="shown">${L('Voltar', 'Back')}</button></div>` : ''}
    <div class="list">${PB.tab == 'events' ? d.events.map(evHTML).join('') || empty('ok', L('Nenhum pico ou queda', 'No spikes or outages')) : errs.map(e => fold('e' + e.sig, e.level, esc(e.title), `${esc(e.where)} · ${L(`${e.day || e.count} ${(e.day || e.count) == 1 ? 'vez' : 'vezes'}`, `${e.day || e.count} ${(e.day || e.count) == 1 ? 'time' : 'times'}`)}${e.day ? L(' em 24 h', ' in 24 h') : ''} · ${ago(e.last)}${e.update ? ' ' + tag(e.update.sure ? L('Atualização pode resolver', 'An update may fix it') : L('Atualização mexe nisso', 'An update touches this'), e.update.sure ? 'g' : 'l1') : ''}`,
      `<div class="code" title="${esc(e.text)}">${esc(e.pt || e.text)}</div>${whydo(e.why, e.do)}${e.update ? `<div class="q ${e.update.sure ? 'g' : 'l1'}"><b>${esc(e.update.name)} ${esc(e.update.latest)}</b><small>“${esc(e.update.line)}”</small>${e.update.sure ? '' : `<small>${L('Mexe na mesma integração, mas pode não ser este erro.', 'It touches the same integration, but may not be this error.')}</small>`}</div>` : ''}
      <div class="acts">${e.update ? btn({go: 'updates', id: e.update.id, t: L('Ver atualização', 'View update'), pri: true}) : ''}${canTr() && !e.pt ? `<button class="b" data-a="tr" data-i="${esc(e.sig)}">${ic('lang', 16)}Traduzir mensagem</button>` : ''}<button class="b" data-a="details" data-i="${esc(e.sig)}">${L('Detalhes', 'Details')}</button>${btn({go: 'logs', src: e.source, t: L('Ver registro', 'View log')})}${e.search ? btn({url: e.search, t: L('Procurar no GitHub', 'Search on GitHub')}) : ''}<button class="b" data-a="hide" data-i="${esc(e.sig)}">${ic(PB.hidden ? 'eye' : 'hide', 16)}${PB.hidden ? L('Mostrar de novo', 'Show again') : L('Ocultar', 'Hide')}</button></div>`)).join('') || empty('ok', q ? L('Nada encontrado', 'Nothing found') : L('Nenhum erro neste período', 'No errors in this period'))}</div>`);
  V.scrollTop = y; reveal();
  $('[data-span]', V).onchange = e => { PB.span = e.target.value; pProblems() };
  const inp = $('input[type=search]', V);
  if (inp) inp.oninput = () => { PB.q = inp.value; const a = inp.selectionStart; clearTimeout(PB.t); PB.t = setTimeout(async () => { await pProblems(); const i = $('input[type=search]', V); i?.focus(); i?.setSelectionRange(a, a) }, 250) };
  act({...COMMON, tab: (b, i) => { PB.tab = i; pProblems() }, shown: () => { PB.hidden = false; pProblems() }, report, hide: async (b, i) => { if (await attempt(() => api('action', {do: 'hide_error', id: i, on: !PB.hidden}))) { toast(PB.hidden ? L('Visível de novo', 'Visible again') : L('Oculto', 'Hidden')); pProblems() } },
    more: b => menu([{i: 'hide', t: L('Ver erros ocultos', 'View hidden errors'), s: String(d.hidden), go: () => { PB.hidden = true; PB.tab = 'errors'; pProblems() }}, {i: 'copy', t: L('Copiar relatório', 'Copy report'), s: L('Para pedir ajuda, sem endereços nem senhas', 'To ask for help, with no addresses or passwords'), go: report}, null, {i: 'trash', t: L('Limpar a lista', 'Clear the list'), dan: true, go: () => run({do: 'clear_errors'})}], b),
    tr: async (b, i) => { b.disabled = true; const e = d.errors.find(x => x.sig == i), r = await attempt(() => api('translate', {sig: i})); b.disabled = false; if (!r) return; if (r.text == e.text) toast('Esta mensagem não pôde ser traduzida'); else pProblems() },
    details: async (b, i) => {
      const e = d.errors.find(x => x.sig == i), h = (await api('trend', {sig: i}).catch(() => ({hours: []}))).hours, m = Math.max(1, ...h.map(x => x[1]));
      const s = sheet(e.title, `<p class="note">${L('Vezes por hora, nas últimas 48 horas', 'Times per hour, last 48 hours')}</p><div class="bars" role="img" aria-label="${L(`Máximo de ${m} por hora`, `Up to ${m} per hour`)}">${h.map(x => `<u class="${x[1] ? '' : 'z'}" style="height:${x[1] / m * 100}%" title="${fullTime(x[0])}: ${x[1]}"></u>`).join('')}</div>
        <div class="kv"><div><span>${L('Origem', 'Source')}</span><b>${esc(e.module || e.where)}</b></div><div><span>${L('Primeira vez', 'First seen')}</span><b>${when(e.first)}</b></div><div><span>${L('Última vez', 'Last seen')}</span><b>${when(e.last)}</b></div><div><span>${L('Total', 'Total')}</span><b>${e.count}</b></div></div>${e.pt ? `<p>${esc(e.pt)}</p><p class="note">Tradução automática. Mensagem original:</p>` : ''}<pre class="code">${esc(e.text + (e.detail ? '\n\n' + e.detail : ''))}</pre>`, `<button class="b grow" data-cp>${ic('copy', 18)}${L('Copiar', 'Copy')}</button>`);
      $('[data-cp]', s).onclick = () => copyText(`${e.module || e.where}\n${e.text}\n${e.detail || ''}`);
    }});
}
async function report() { const d = await attempt(() => api('report')); if (d) copyText(d.text, L('Relatório copiado', 'Report copied')) }

// ---------- atualizações ----------
const VERD = {now: ['g', () => L('Atualize', 'Update now')], ok: ['g', () => L('Tranquila', 'Safe')], care: ['l2', () => L('Com cuidado', 'With care')], wait: ['l1', () => L('Espere', 'Wait')]};
const KIND = {core: () => 'Home Assistant', os: () => L('Sistema', 'System'), supervisor: () => 'Supervisor', addon: () => 'App', custom: () => L('Personalizada', 'Custom')};
/** Abre, por cima do Assis Monitor, a janela de atualização do próprio Home Assistant para este item. */
function openHA(id) {
  try {
    const el = parent.document.querySelector('home-assistant');
    if (el) return el.dispatchEvent(new parent.CustomEvent('hass-more-info', {detail: {entityId: id}, bubbles: true, composed: true}));
  } catch {}
  open('https://my.home-assistant.io/redirect/updates/', '_blank', 'noopener');
}
async function pUpdates(first) {
  if (first) loading(L('Atualizações', 'Updates'));
  let d;
  try { d = await api('updates', {refresh: first == 'again'}) } catch (e) { return first ? failed(L('Atualizações', 'Updates'), e, () => pUpdates(true)) : 0 }
  if (S.page != 'updates') return;
  const y = V.scrollTop, count = k => d.items.filter(u => u.verdict == k).length;
  const row = u => {
    const [c, t] = VERD[u.verdict], j = u.job, busy = j?.state == 'running' || u.busy;
    const body = `${busy ? `<div class="wb info">${ic('sync')}<div><b>${L('Atualizando', 'Updating')}${typeof u.pct == 'number' ? ' ' + pct(u.pct) : '…'}</b> ${L('Você pode sair desta tela.', 'You can leave this screen.')}</div></div>` : j?.state == 'failed' ? `<div class="wb danger">${ic('bad')}<div><b>${L('Não atualizou', 'Didn’t update')}</b> ${esc(j.error)}</div></div>` : ''}
      <dl><dt>${L('Parecer', 'Advice')}</dt><dd>${esc(u.why)}</dd>${u.order ? `<dt>${L(`Ordem: ${u.order}ª`, `Order: ${u.order}`)}</dt><dd>${esc(u.place)}</dd>` : ''}</dl>
      ${u.solves.length ? `<p><b>${L('Erros daqui que ela pode resolver', 'Errors here it may fix')}</b></p>${u.solves.slice(0, 5).map(s => `<div class="q ${s.sure ? 'g' : 'l1'}">“${esc(s.line)}”<small>${s.sure ? L('Parece ser este erro: ', 'Looks like this error: ') : L('Mesma integração, talvez não o mesmo erro: ', 'Same integration, maybe not the same error: ')}${esc(s.error)}</small></div>`).join('')}` : u.read ? `<p class="note">${L('Nenhum dos erros registrados aqui é citado nas novidades.', 'None of the errors recorded here is mentioned in the release notes.')}</p>` : ''}
      ${u.breaking.length ? `<p><b>${L('Leia antes', 'Read first')}</b></p><ul class="nl">${u.breaking.slice(0, 6).map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      ${u.security.length ? `<p><b>${L('Segurança', 'Security')}</b></p><ul class="nl">${u.security.slice(0, 5).map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
      <div class="acts">${u.can && !busy ? btn({do: 'update', id: u.id, name: u.name, from: u.installed, to: u.latest, backup: u.backup, kind: u.kind, t: L('Atualizar', 'Update'), pri: u.verdict != 'wait' && j?.state != 'failed'}) : ''}<button class="b ${j?.state == 'failed' ? 'pri' : ''}" data-a="ha" data-i="${esc(u.id)}">${ic('link', 16)}${L('Abrir no Home Assistant', 'Open in Home Assistant')}</button><button class="b" data-a="notes" data-i="${esc(u.id)}">${L('Novidades', 'Release notes')}${u.fixes ? ` (${plural(u.fixes, L('correção', 'fix'), L('correções', 'fixes'))})` : ''}</button>${u.url ? btn({url: u.url, t: L('Página oficial', 'Official page')}) : ''}</div>`;
    return fold('u' + u.id, u.breaking.length || u.verdict == 'care' ? 2 : u.verdict == 'wait' ? 1 : 0, `${u.order ? `<i class="ord" title="${L('Ordem recomendada', 'Recommended order')}">${u.order}</i>` : ''}${esc(u.name)}`, `${tag(t(), c)}${esc(u.installed)} → ${esc(u.latest)} · ${KIND[u.kind]()}${u.published ? ' · ' + L('publicada ', 'released ') + ago(u.published) : ''}<br>${esc(u.timing)}`, body);
  };
  const cur = (n, k) => `<div class="item">${ic(d.current[k].latest && d.current[k].latest != d.current[k].version ? 'update' : 'ok')}<span class="tx"><b>${n}</b><small>${esc(d.current[k].version || '–')}${d.current[k].latest && d.current[k].latest != d.current[k].version ? ' → ' + esc(d.current[k].latest) : L(', em dia', ', up to date')}</small></span></div>`;
  page(top_(L('Atualizações', 'Updates')) + `<div class="tiles" style="grid-template-columns:repeat(auto-fit,minmax(13rem,1fr))">${cur('Home Assistant', 'core')}${cur(L('Sistema operacional', 'Operating system'), 'os')}${cur('Supervisor', 'supervisor')}</div>
    <h2 class="sec">${d.items.length ? L(`${d.items.length} disponíveis de ${d.total} itens instalados`, `${d.items.length} available out of ${d.total} installed items`) : ''}</h2>
    ${!d.online ? `<div class="wb info">${ic('info')}<div>${L('A leitura das novidades no GitHub está desligada em Ajustes, e a análise fica menos precisa.', 'Reading release notes from GitHub is off in Settings, so the analysis is less precise.')}</div></div>` : ''}
    ${d.items.length && d.before.length ? `<div class="wb info">${ic('info')}<div><b>${L('Antes de começar', 'Before you start')}</b> ${d.before.map(b => esc(b.t)).join(' ')}</div>${d.before.some(b => b.id == 'backup') ? btn({go: 'backups', t: L('Abrir Backups', 'Open Backups')}) : ''}</div>` : ''}
    ${d.items.length > 1 ? `<p class="note">${L('Os números mostram a ordem recomendada. Faça uma de cada vez e confira se tudo funciona antes da próxima.', 'The numbers show the recommended order. Do one at a time and check that everything works before the next.')}</p>` : ''}
    <div class="list">${[['now', L('Agora', 'Now')], ['can', L('Agora ou depois, sem pressa', 'Now or later, no rush')], ['later', L('Melhor depois', 'Better later')]].map(([k, t]) => { const l = d.items.filter(u => u.when == k); return l.length ? `<h2 class="sec">${t}</h2>${l.map(row).join('')}` : '' }).join('') || empty('ok', L('Tudo atualizado', 'Everything is up to date'), d.at ? L('Conferido ', 'Checked ') + ago(d.at) : '')}</div>
    ${d.items.length ? `<p class="note">${L('O parecer vem das novidades publicadas e dos erros registrados neste servidor. Ele ajuda a decidir, mas não garante o resultado.', 'The advice comes from the published release notes and the errors recorded on this server. It helps you decide but doesn’t guarantee the result.')}</p>` : ''}`);
  V.scrollTop = y; reveal();
  clearTimeout(S.poll);
  if (d.items.some(u => u.job?.state == 'running')) S.poll = setTimeout(() => S.page == 'updates' && !S.syncing && !engaged() && refresh(), 4000);
  const bad = d.items.find(u => u.job?.state == 'failed' && S.asked?.has(u.id));
  if (bad) { S.asked.delete(bad.id); toast(L('Não deu por aqui. Abrindo no Home Assistant…', 'It didn’t work here. Opening in Home Assistant…'), true); openHA(bad.id) }
  act({...COMMON, ha: (b, i) => openHA(i), notes: async (b, i) => {
    b.disabled = true; const u = await attempt(() => api('notes', {id: i})); b.disabled = false;
    if (!u) return;
    const list = k => { let h = '', html = ''; for (const n of u.notes || []) { if (n.h != h) { html += `${h || html ? '</ul>' : ''}<p><b>${esc(n.h)}</b></p><ul class="nl">`; h = n.h } else if (!html) html = '<ul class="nl">'; html += `<li>${esc(n[k])}</li>` } return html && html + '</ul>' };
    const html = list('t'), tr = (u.notes || []).some(n => n.t != n.o), url = u.url && safeUrl(u.url);
    const say = tr ? `<p class="note"><span>Tradução automática${u.whole ? '' : ', ainda incompleta: abra de novo para continuar'}.</span> <button class="b s" data-orig>Ver original</button></p>` : LANG == 'pt' && html && !u.whole ? '<p class="note">O tradutor não respondeu agora. Mostrando o texto original.</p>' : '';
    const s = sheet(`${u.name} ${u.latest}`, html ? `${say}<div data-notes>${html}</div>` : empty('info', L('Novidades não encontradas', 'Release notes not found'), L('O autor não publicou ou não houve conexão.', 'The author didn’t publish them or there was no connection.')), url ? `<a class="b grow" target="_blank" rel="noopener" href="${url}">${ic('link', 18)}${L('Página oficial', 'Official page')}</a>${LANG == 'pt' ? `<a class="b grow" target="_blank" rel="noopener" href="https://translate.google.com/translate?sl=auto&tl=pt-BR&u=${encodeURIComponent(u.url)}">${ic('lang', 18)}Página traduzida</a>` : ''}` : '');
    let orig = false; const o = $('[data-orig]', s);
    if (o) o.onclick = () => { orig = !orig; $('[data-notes]', s).innerHTML = list(orig ? 'o' : 't'); o.textContent = orig ? 'Ver tradução' : 'Ver original' };
  }});
}

// ---------- registros ----------
const LOG = {src: 'core', boot: 0, bad: false, q: '', lines: 300, live: false};
async function pLogs(first) {
  const t = L('Registros', 'Logs');
  if (first) { loading(t); try { LOG.items = (await api('sources')).items } catch (e) { return failed(t, e, () => pLogs(true)) } }
  let d;
  try { d = await api('logs', {src: LOG.src, boot: LOG.boot, lines: LOG.lines}) } catch (e) { d = {lines: [], err: e.message} }
  if (S.page != 'logs') return;
  LOG.data = d;
  if (first || !$('.logv', V)) {
    page(top_(t, `<button class="ib" data-a="copy" aria-label="${L('Copiar', 'Copy')}">${ic('copy')}</button>`) + `<div class="flts"><select data-src aria-label="${L('Origem', 'Source')}">${LOG.items.map(x => `<option value="${esc(x.id)}" ${LOG.src == x.id ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select><select data-boot aria-label="${L('Inicialização', 'Start')}"><option value="0">${L('Desde que ligou', 'Since it started')}</option><option value="-1" ${LOG.boot == -1 ? 'selected' : ''}>${L('Antes do último reinício', 'Before the last restart')}</option><option value="-2" ${LOG.boot == -2 ? 'selected' : ''}>${L('Dois reinícios atrás', 'Two restarts ago')}</option></select><input type="search" value="${esc(LOG.q)}" placeholder="${L('Filtrar', 'Filter')}" aria-label="${L('Filtrar', 'Filter')}">
      <button class="chip ${LOG.bad ? 'on' : ''}" data-a="bad" aria-pressed="${LOG.bad}">${L('Só erros e avisos', 'Errors and warnings only')}</button><button class="chip ${LOG.live ? 'on' : ''}" data-a="live" aria-pressed="${LOG.live}">${L('Acompanhar', 'Follow')}</button></div><div class="logv"></div><button class="b wide" data-a="more">${L('Carregar mais', 'Load more')}</button>`);
    $('[data-src]', V).onchange = e => { LOG.src = e.target.value; LOG.lines = 300; pLogs() };
    $('[data-boot]', V).onchange = e => { LOG.boot = +e.target.value; pLogs() };
    $('input', V).oninput = e => { LOG.q = e.target.value; showLog() };
    const flip = (k, b) => { LOG[k] = !LOG[k]; b.classList.toggle('on', LOG[k]); b.setAttribute('aria-pressed', LOG[k]) };
    act({bad: b => { flip('bad', b); showLog() }, live: b => { flip('live', b); pLogs() }, copy: () => copyText($$('.logv div', V).map(x => x.textContent).join('\n')), more: () => { LOG.lines = Math.min(2000, LOG.lines * 3); pLogs() }});
  }
  showLog();
}
function showLog() {
  const box = $('.logv', V), d = LOG.data, q = LOG.q.toLowerCase(), l = d.lines.filter(x => (!LOG.bad || x.l) && (!q || x.t.toLowerCase().includes(q)));
  box.innerHTML = d.err ? esc(d.err) : l.map(x => `<div class="${x.l ? 'l' + x.l : ''}">${esc(x.t)}</div>`).join('') || L('Nada encontrado.', 'Nothing found.');
  $('[data-a=more]', V).hidden = LOG.lines >= 2000 || d.lines.length < LOG.lines;
  if (LOG.live) V.scrollTop = V.scrollHeight;
}

// ---------- backups ----------
async function pBackups(first) {
  const t = 'Backups';
  if (first) loading(t);
  let d;
  try { d = await api('backups', {refresh: first == 'again'}) } catch (e) { return first ? failed(t, e, () => pBackups('again')) : 0 }
  if (S.page != 'backups') return;
  const y = V.scrollTop, r = d.running, mine = d.items.filter(b => b.agents.includes('hassio.local')).reduce((a, b) => a + b.size, 0), last = d.items.find(b => b.complete);
  const place = a => a == 'hassio.local' ? L('neste servidor', 'on this server') : a.replace(/^cloud\.cloud$/, 'Home Assistant Cloud').replace(/^hassio\./, '').replace(/[._]/g, ' ').replace(/ [0-9a-z]{20,}$/i, '');
  page(top_(t, `<button class="b pri" data-a="do" data-i='{"do":"backup"}' ${r?.state == 'running' ? 'disabled' : ''}>${ic('shield', 18)}${L('Fazer agora', 'Back up now')}</button>`) + `
    ${r?.state == 'running' ? `<div class="wb info">${ic('sync')}<div><b>${L('Backup em andamento', 'Backup in progress')}</b> ${L('Pode levar vários minutos. Você pode sair desta tela.', 'It may take several minutes. You can leave this screen.')}</div></div>` : r?.state == 'failed' ? `<div class="wb danger">${ic('bad')}<div><b>${L('O backup não terminou', 'The backup didn’t finish')}</b> ${esc(r.error)}</div></div>` : r?.state == 'done' ? `<div class="wb good">${ic('ok')}<div><b>${L('Backup concluído', 'Backup complete')}</b></div></div>` : ''}
    ${d.errors.map(e => `<div class="wb danger">${ic('alert')}<div><b>${L('Destino com problema', 'Destination problem')}</b> ${esc(e)}</div></div>`).join('')}
    <div class="tiles"><div class="tile"><span class="k">${ic('clock', 16)}${L('Último completo', 'Last complete')}</span><span class="v">${last ? ago(last.at) : '–'}</span><small>${last ? size(last.size) : ''}</small></div><div class="tile"><span class="k">${ic('sync', 16)}${L('Próximo automático', 'Next automatic')}</span><span class="v">${d.next ? when(d.next) : L('desligado', 'off')}</span><small>${d.agents.length ? L('para ', 'to ') + esc(d.agents.map(place).join(', ')) : ''}</small></div><div class="tile"><span class="k">${ic('disk', 16)}${L('Ocupam aqui', 'Used here')}</span><span class="v">${size(mine)}</span><small>${d.free != null ? L(`${size(d.free)} livres no disco`, `${size(d.free)} free on disk`) : ''}</small></div><div class="tile"><span class="k">${ic('cloud', 16)}${L('Cópia fora do servidor', 'Copy off the server')}</span><span class="v ${d.items.some(b => b.remote) ? '' : 'l2'}">${d.items.some(b => b.remote) ? L('Sim', 'Yes') : L('Não', 'No')}</span><small>${L('protege se o disco falhar', 'protects you if the disk fails')}</small></div></div>
    <h2 class="sec">${plural(d.items.length, 'backup', 'backups')}</h2>
    <div class="list">${d.items.map(b => fold('b' + b.id, b.failed.length ? 2 : 0, esc(LANG == 'pt' ? b.name.replace(/^Automatic backup/i, 'Backup automático').replace(/^(Custom|Manual) backup/i, 'Backup manual') : b.name), `${when(b.at)} · ${size(b.size)} · ${esc(b.agents.map(place).join(', '))}`, `<div class="kv"><div><span>${L('Conteúdo', 'Contents')}</span><b>${[b.complete || b.version ? 'Home Assistant ' + esc(b.version || '') : '', b.db ? L('histórico', 'history') : '', plural(b.addons, 'app', 'apps')].filter(Boolean).join(', ')}</b></div><div><span>${L('Tipo', 'Type')}</span><b>${b.auto ? L('automático', 'automatic') : 'manual'}</b></div><div><span>${L('Protegido por senha', 'Password protected')}</span><b>${b.protected ? L('sim', 'yes') : L('não', 'no')}</b></div>${b.failed.length ? `<div><span>${L('Faltou', 'Missing')}</span><b>${esc(b.failed.join(', '))}</b></div>` : ''}</div><div class="acts" style="margin-top:.5rem">${btn({do: 'backup_delete', id: b.id, name: b.name, t: L('Apagar', 'Delete'), danger: true})}</div>`)).join('') || empty('shield', L('Nenhum backup', 'No backups'), L('Sem backup, uma falha no disco apaga toda a sua configuração.', 'Without a backup, a disk failure wipes your whole setup.'))}</div>
    <p class="note">${L('Para restaurar ou baixar, use a ', 'To restore or download, use the ')}<a target="_blank" rel="noopener" href="https://my.home-assistant.io/redirect/backup/">${L('página de backups do Home Assistant', 'Home Assistant backups page')}</a>.</p>`);
  V.scrollTop = y;
  act({...COMMON, do: (b, i) => run(JSON.parse(i), () => pBackups())});
}

// ---------- apps ----------
async function pApps(first) {
  if (first) loading('Apps');
  let d;
  try { d = await api('apps') } catch (e) { return first ? failed('Apps', e, () => pApps(true)) : 0 }
  if (S.page != 'apps') return;
  const y = V.scrollTop, on = d.items.filter(a => a.state == 'started').sort((a, b) => (b.cpu || 0) - (a.cpu || 0)), off = d.items.filter(a => a.state != 'started');
  const row = a => fold('a' + a.slug, a.state == 'error' ? 3 : a.state == 'started' ? 0 : 1, esc(a.name), a.state == 'started' ? `${a.cpu == null ? L('medindo', 'measuring') : `CPU ${num(a.cpu, 1)}% · ${size(a.mem)}`}${a.day != null ? ' · ' + L(`média de 24 h: ${num(a.day, 1)}%`, `24 h average: ${num(a.day, 1)}%`) : ''}${a.update ? ' ' + tag(L('Atualização', 'Update'), 'l1') : ''}` : a.state == 'error' ? L('com erro', 'error') : L('parado', 'stopped'),
    `<div class="kv"><div><span>${L('Versão', 'Version')}</span><b>${esc(a.version || '–')}</b></div>${a.rating ? `<div><span>${L('Nota de segurança', 'Security rating')}</span><b>${a.rating} ${L('de', 'of')} 8</b></div>` : ''}${!a.own && a.watchdog != null ? `<div style="align-items:center"><span style="flex:1">${L('Reiniciar se travar', 'Restart if it crashes')}</span>${sw('watchdog', a.watchdog, L('Reiniciar se travar', 'Restart if it crashes'), a.slug)}</div>` : ''}${!a.own && a.boot ? `<div style="align-items:center"><span style="flex:1">${L('Iniciar com o servidor', 'Start with the server')}</span>${a.boot_config == 'manual_only' ? `<b>${L('não permitido', 'not allowed')}</b>` : sw('boot', a.boot == 'auto', L('Iniciar com o servidor', 'Start with the server'), a.slug)}</div>` : ''}</div>
     <div class="acts" style="margin-top:.5rem">${a.slug == 'core' ? btn({do: 'core_restart', t: L('Reiniciar', 'Restart')}) : a.own || a.self ? '' : a.state == 'started' ? btn({do: 'app_restart', id: a.slug, name: a.name, t: L('Reiniciar', 'Restart')}) + btn({do: 'app_stop', id: a.slug, name: a.name, t: L('Parar', 'Stop'), danger: true}) : btn({do: 'app_start', id: a.slug, t: L('Iniciar', 'Start'), pri: true})}${btn({go: 'logs', src: a.slug, t: L('Ver registro', 'View log')})}${a.own ? '' : btn({url: `https://my.home-assistant.io/redirect/supervisor_addon/?addon=${a.slug}`, t: L('Abrir no Home Assistant', 'Open in Home Assistant')})}</div>`);
  page(top_('Apps') + `<h2 class="sec" style="margin-top:0">${L('Em funcionamento', 'Running') + ` (${on.length})`}</h2><div class="list">${on.map(row).join('')}</div>${off.length ? `<h2 class="sec">${L('Parados', 'Stopped') + ` (${off.length})`}</h2><div class="list">${off.map(row).join('')}</div>` : ''}`);
  V.scrollTop = y;
  const flip = k => async (b, i) => { const v = b.getAttribute('aria-checked') != 'true'; if (await attempt(() => api('action', {do: k, id: i, on: v}))) b.setAttribute('aria-checked', v) };
  act({...COMMON, watchdog: flip('app_watchdog'), boot: flip('app_boot')});
}

// ---------- sistema ----------
const SY = {};
async function pSystem(first) {
  const t = L('Sistema', 'System');
  if (first) loading(t);
  let d;
  try { d = await api('server') } catch (e) { return first ? failed(t, e, () => pSystem(true)) : 0 }
  if (S.page != 'system') return;
  const y = V.scrollTop, kv = l => `<div class="box kv">${l.filter(x => x && x[1] != null && x[1] !== '').map(([k, v]) => `<div><span>${k}</span><b>${esc(v)}</b></div>`).join('')}</div>`, l = d.live;
  const yaml = SY.noisy?.items.length ? `recorder:\n  exclude:\n    entities:\n${SY.noisy.items.filter(x => SY.pick?.has(x.id)).map(x => '      - ' + x.id).join('\n')}` : '';
  page(top_(t) + `
    <div class="two">${kv([[L('Processador', 'CPU'), d.hw.cpu], [L('Núcleos', 'Cores'), d.hw.cores + (d.hw.mhz ? `, ${num(d.hw.mhz / 1000, 1)} GHz` : '')], [L('Memória', 'Memory'), l.mem_total && size(l.mem_total)], [L('Disco', 'Disk'), l.disk_total && size(l.disk_total) + (d.host.disk_life_time != null ? L(`, ${num(d.host.disk_life_time)}% da vida útil gasta`, `, ${num(d.host.disk_life_time)}% of its lifetime used`) : '')], [L('Placa', 'Board'), d.os.board], [L('Ligado há', 'Up for'), span(d.hw.uptime)], [L('Última inicialização', 'Last start took'), d.host.startup_time && span(d.host.startup_time)]])}
    ${kv([['Home Assistant', d.core.version], ['Supervisor', d.supervisor.version], [L('Sistema', 'System'), d.host.operating_system || d.os.version], ['Kernel', d.host.kernel], ...d.nets.map(n => [L('Rede', 'Network') + ' ' + n.name, n.on ? n.ip || L('conectada', 'connected') : L('desconectada', 'disconnected')])])}</div>
    ${d.hw.sensors.length ? `<h2 class="sec">${L('Sensores de temperatura', 'Temperature sensors')}</h2>${kv(d.hw.sensors.map(s => [esc(s.name), deg(s.temp) + (s.crit ? L(`, suporta até ${deg(s.crit)}`, `, rated up to ${deg(s.crit)}`) : '')]))}` : ''}
    <h2 class="sec">${L('O que ocupa o disco', 'What uses the disk')}</h2><div class="box">${SY.disk ? SY.disk.items.map(x => `<div class="use"><span>${esc(x.name)}</span><b>${size(x.used)}</b><i><u style="width:${Math.max(.5, x.used / SY.disk.used * 100)}%"></u></i></div>`).join('') : `<p class="note" style="margin-top:0">${L('Percorre o disco inteiro, por isso só é feito quando você pede.', 'It scans the whole disk, so it only runs when you ask.')}</p><button class="b s" data-a="disk">${L('Calcular', 'Calculate')}</button>`}</div>
    <h2 class="sec">${L('Banco do histórico', 'History database')}</h2><div class="box">
      <p style="margin-top:0">${d.db ? L(`Tem ${size(d.db)}.`, `It’s ${size(d.db)}.`) : L('O tamanho não está disponível.', 'The size isn’t available.')} ${L('Entidades que mudam sem parar gastam processador e disco.', 'Entities that change non-stop use CPU and disk.')}</p>
      ${SY.noisy ? `<p class="note">${L(`As que mais gravaram nas últimas ${num(SY.noisy.hours)} horas. Marque as que não precisam de histórico:`, `The ones that wrote the most in the last ${num(SY.noisy.hours)} hours. Tick those that don’t need history:`)}</p><div class="scr"><table class="tb"><thead><tr><th>${L('Entidade', 'Entity')}</th><th>${L('por hora', 'per hour')}</th><th>${L('do total', 'of total')}</th></tr></thead><tbody>${SY.noisy.items.map(x => `<tr><td><label style="display:flex;gap:.625rem;align-items:center;cursor:pointer"><input type="checkbox" value="${esc(x.id)}" ${SY.pick?.has(x.id) ? 'checked' : ''}><code>${esc(x.id)}</code></label></td><td>${num(x.rate)}</td><td>${num(x.share, 1)}%</td></tr>`).join('')}</tbody></table></div>${SY.pick?.size ? `<p style="margin:.875rem 0 .5rem">${L('Cole no configuration.yaml e reinicie o Home Assistant. Se já houver uma seção recorder, junte as listas.', 'Paste into configuration.yaml and restart Home Assistant. If there is already a recorder section, merge the lists.')}</p><pre class="code">${esc(yaml)}</pre>` : ''}` : ''}
      <div class="acts" style="margin-top:.75rem">${SY.pick?.size ? `<button class="b pri" data-a="yaml">${ic('copy', 16)}${L('Copiar', 'Copy')}</button>` : ''}<button class="b" data-a="noisy">${SY.noisy ? L('Analisar de novo', 'Analyse again') : L('Analisar o banco', 'Analyse database')}</button><button class="b" data-a="purge">${L('Limpar histórico antigo', 'Clean old history')}</button></div></div>
    <h2 class="sec">${L('Controle', 'Control')}</h2><div>${set(L('Verificar a configuração', 'Check configuration'), L('Confere os arquivos antes de reiniciar', 'Checks the files before a restart'), `<button class="b s" data-a="do" data-i='{"do":"core_check"}'>${L('Verificar', 'Check')}</button>`)}${set(L('Reiniciar o Home Assistant', 'Restart Home Assistant'), L('Os outros apps continuam', 'Other apps keep running'), `<button class="b s dan" data-a="do" data-i='{"do":"core_restart"}'>${L('Reiniciar', 'Restart')}</button>`)}${set(L('Reiniciar o servidor', 'Restart the server'), L('Para tudo por alguns minutos', 'Stops everything for a few minutes'), `<button class="b s dan" data-a="do" data-i='{"do":"host_reboot"}'>${L('Reiniciar', 'Restart')}</button>`)}</div>
    <p class="note ct">${d.own.cpu != null ? L(`O Assis Monitor usa ${num(d.own.cpu, 1)}% do processador, ${size(d.own.mem)} de memória e ${size(d.own.data)} de disco.`, `Assis Monitor uses ${num(d.own.cpu, 1)}% CPU, ${size(d.own.mem)} of memory and ${size(d.own.data)} of disk.`) : ''}</p>`);
  V.scrollTop = y;
  $$('input[type=checkbox]', V).forEach(c => c.onchange = () => { SY.pick ||= new Set(); c.checked ? SY.pick.add(c.value) : SY.pick.delete(c.value); pSystem() });
  const wait = async (b, f) => { b.disabled = true; b.textContent = L('Calculando…', 'Calculating…'); await attempt(f); pSystem() };
  act({...COMMON, disk: b => wait(b, async () => { SY.disk = await api('disk') }), noisy: b => wait(b, async () => { SY.noisy = await api('noisy'); SY.pick = new Set() }), yaml: () => copyText(yaml),
    purge: async () => { const v = await choose(L('Quantos dias guardar?', 'How many days to keep?'), `<p>${L('O padrão do Home Assistant é 10 dias.', 'Home Assistant’s default is 10 days.')}</p>`, [[5, L('5 dias', '5 days')], [10, L('10 dias', '10 days')], [30, L('30 dias', '30 days')]]); if (v) run({do: 'purge', days: v}) }});
}

// ---------- ajustes ----------
let SYS = null, PHONES = null;
async function pSettings() {
  const s = S.settings, sel = (k, l, o) => `<select data-k="${k}" aria-label="${esc(l)}">${o.map(([v, t]) => `<option value="${v}" ${s[k] == v ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>`, range = (a, b, st, f) => Array.from({length: (b - a) / st + 1}, (_, i) => [a + i * st, f(a + i * st)]);
  const step = (k, t, sub, v) => set(t, sub, `<button class="ib" data-a="step" data-i="${k} -1" aria-label="${L('Diminuir', 'Smaller')}">−</button><span class="val">${v}</span><button class="ib" data-a="step" data-i="${k} 1" aria-label="${L('Aumentar', 'Larger')}">+</button>`);
  const nice = k => k.replace(/^mobile_app_/, '').replace(/_/g, ' ');
  const ph = [...new Set([...(PHONES || []), ...(s.notify.startsWith('mobile_app_') ? [s.notify] : [])])];
  page(top_(L('Ajustes', 'Settings')) + `
    <div>${set(L('Idioma', 'Language'), 'Language · Idioma', `<select data-lang aria-label="Language">${[['en', 'English'], ['pt', 'Português (Brasil)']].map(([v, t]) => `<option value="${v}" ${LANG == v ? 'selected' : ''}>${t}</option>`).join('')}</select>`)}${set(L('Mostrar na barra lateral', 'Show in sidebar'), L('Assis Monitor no menu à esquerda do Home Assistant', 'Assis Monitor in the menu on the left of Home Assistant'), SYS?.sidebar == null ? `<small>${L('indisponível', 'unavailable')}</small>` : sw('side', SYS.sidebar, L('Mostrar na barra lateral', 'Show in sidebar')))}</div>
    <h2 class="sec">${L('Avisos', 'Alerts')}</h2><div>${set(L('Avisar por', 'Send alerts to'), L('Uma vez para cada problema novo', 'Once for each new problem'), sel('notify', L('Avisar por', 'Send alerts to'), [['ha', L('Notificações do Home Assistant', 'Home Assistant notifications')], ...ph.map(k => [k, nice(k)]), ['off', L('Não avisar', 'Don’t alert')]]))}${set(L('Avisar quando', 'Alert when'), '', sel('notify_level', L('Avisar quando', 'Alert when'), [[3, L('Só problemas importantes', 'Important problems only')], [2, L('Tudo que pede atenção', 'Anything needing attention')]]))}${set(L('Mostrar em uma entidade', 'Show in an entity'), L('Para painéis e automações: sensor.assis_monitor_problemas. Qualquer usuário do Home Assistant pode ler.', 'For dashboards and automations: sensor.assis_monitor_problemas. Any Home Assistant user can read it.'), sw('entity', s.entity, L('Mostrar em uma entidade', 'Show in an entity')))}</div>
    <h2 class="sec">${L('Limites', 'Limits')}</h2><div>${set(L('Processador acima de', 'CPU above'), L('Por mais de 30 segundos', 'For more than 30 seconds'), sel('cpu_max', L('Processador acima de', 'CPU above'), range(60, 95, 5, v => v + '%')))}${set(L('Temperatura acima de', 'Temperature above'), L(`No automático, usa ${S.limits.temp} °C, conforme o seu processador`, `Automatic uses ${S.limits.temp} °C, based on your CPU`), sel('temp_max', L('Temperatura acima de', 'Temperature above'), [[0, L('Automático', 'Automatic')], ...range(60, 100, 5, v => v + ' °C')]))}${set(L('Memória acima de', 'Memory above'), '', sel('mem_max', L('Memória acima de', 'Memory above'), range(70, 95, 5, v => v + '%')))}${set(L('Disco acima de', 'Disk above'), '', sel('disk_max', L('Disco acima de', 'Disk above'), range(70, 95, 5, v => v + '%')))}</div>
    <h2 class="sec">${L('Privacidade', 'Privacy')}</h2><div>${set(L('Ler novidades no GitHub', 'Read release notes from GitHub'), L('Baixa as novidades públicas das versões para analisar. Nenhum dado seu é enviado.', 'Downloads public release notes to analyse them. None of your data is sent.'), sw('online', s.online, L('Ler novidades no GitHub', 'Read release notes from GitHub')))}${LANG == 'pt' && s.online ? set('Traduzir para o português', 'Pelo Google Tradutor. As novidades são textos públicos. Das mensagens de erro, senhas, endereços, nomes de entidades e o que está entre aspas são trocados por números antes do envio.', sel('translate', 'Traduzir para o português', [['notes', 'Novidades'], ['all', 'Novidades e erros'], ['off', 'Não traduzir']])) : ''}</div>
    <h2 class="sec">${L('Aparência', 'Appearance')}</h2><div class="themes">${[['auto', L('Automático', 'Automatic')], ['grafite', L('Grafite', 'Graphite')], ['preto', L('Preto', 'Black')], ['floresta', L('Floresta', 'Forest')], ['claro', L('Claro', 'Light')]].map(([k, n]) => `<button data-a="theme" data-i="${k}" data-theme="${k == 'auto' ? autoTheme() : k}" class="${s.theme == k ? 'on' : ''}" aria-pressed="${s.theme == k}">${spark([30, 34, 31, 60, 42, 38, 50, 36])}<b>${n}</b></button>`).join('')}</div>
    <h2 class="sec">${L('Tamanho, só neste aparelho', 'Size, only on this device')}</h2><div>${step('ui', L('Tela toda', 'Whole screen'), L('Letras, botões, ícones e espaços', 'Text, buttons, icons and spacing'), look('ui') + '%')}${step('text', L('Letras', 'Text'), L('Só os textos da tela', 'Only the text on screen'), look('text') + '%')}${set(L('Voltar ao tamanho padrão', 'Back to default size'), '', `<button class="b s" data-a="reset">${L('Restaurar', 'Reset')}</button>`)}</div>
    <h2 class="sec">${L('Mais', 'More')}</h2><div>${set(L('Atividade', 'Activity'), L('O que foi feito por aqui, e por quem', 'What was done here, and by whom'), `<button class="b s" data-a="log">${L('Ver', 'View')}</button>`)}${set(L('Relatório', 'Report'), L('Resumo para pedir ajuda, sem endereços nem senhas', 'Summary to ask for help, with no addresses or passwords'), `<button class="b s" data-a="report">${L('Copiar', 'Copy')}</button>`)}</div>
    <p class="note ct">Assis Monitor ${esc(S.version)} · <a target="_blank" rel="noopener" href="https://github.com/devmatheusassis/assis-monitor">GitHub</a><br>${L('Desenvolvido por ', 'Developed by ')}<a target="_blank" rel="noopener" href="https://www.linkedin.com/in/matheusdeassis">Matheus Henrique de Assis</a></p>`);
  const again = () => { const y = V.scrollTop; pSettings(); V.scrollTop = y };
  const put = async o => { const r = await attempt(() => api('settings', o)); if (r) { S.settings = r; S.limits = (await api('state').catch(() => S)).limits } again() };
  $$('select[data-k]', V).forEach(e => e.onchange = () => put({[e.dataset.k]: ['notify', 'translate'].includes(e.dataset.k) ? e.value : +e.value}));
  $('[data-lang]', V).onchange = async e => { if (!await attempt(() => api('settings', {lang: e.target.value}))) return again(); local.set('lang', e.target.value); local.set('page', 'settings'); location.reload() };
  act({side: async () => { const r = await attempt(() => api('system', {sidebar: !SYS.sidebar})); if (r) { SYS = r; toast(r.sidebar ? L('Na barra lateral', 'Added to the sidebar') : L('Fora da barra lateral', 'Removed from the sidebar')) } again() }, online: () => put({online: !s.online}), entity: () => put({entity: !s.entity}), theme: async (b, i) => { await put({theme: i}); theme() }, report,
    step: (b, i) => { const [k, d] = i.split(' '), [min, max] = LOOK[k]; local.set(k, Math.min(max, Math.max(min, look(k) + 5 * d))); applyLook(); again(); $(`[data-i="${i}"]`, V).focus({preventScroll: true}) }, reset: () => { local.set('ui', null); local.set('text', null); applyLook(); again(); toast(L('Tamanho padrão', 'Default size')) },
    log: async () => { const d = await attempt(() => api('activity')); if (d) sheet(L('Atividade', 'Activity'), d.items.length ? `<div class="list">${d.items.map(x => `<div class="item"><span class="tx"><b class="wr">${esc(x.user || L('Alguém', 'Someone'))} ${esc(x.act)}</b><small class="wr">${esc(x.target)}${x.target ? ' · ' : ''}${when(x.time)}</small></span></div>`).join('')}</div>` : empty('clock', L('Nada por aqui ainda', 'Nothing here yet'))) }});
  if (!SYS || !PHONES) { [SYS, PHONES] = await Promise.all([api('system').catch(() => ({sidebar: null})), api('phones').then(x => x.items).catch(() => [])]); if (S.page == 'settings') again() }
}
