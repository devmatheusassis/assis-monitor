// Testes da tela contra o simulador. Uso: node testes/tela.js pc|celular|ingles|ingles-celular [pasta para os prints]
const {chromium, devices} = require('playwright'), {spawn} = require('child_process'), path = require('path');
const MODO = process.argv[2] || 'pc', EN = /ingles/.test(MODO), CEL = /celular/.test(MODO), PORT = {pc: 8123, celular: 8124, ingles: 8125, 'ingles-celular': 8126}[MODO], URL = `http://localhost:${PORT}/`, OUT = process.argv[3];
let n = 0, erros = [];
const ok = (c, t) => { if (!c) throw Error('Falhou: ' + t); n++ };

(async () => {
  const sim = spawn('python3', [path.join(__dirname, 'simular.py'), PORT], {stdio: ['ignore', 'pipe', 'inherit']});
  await new Promise((res, rej) => { sim.stdout.on('data', d => /http:/.test(d) && res()); sim.on('exit', c => rej(Error('simulador saiu ' + c))) });
  const b = await chromium.launch();
  try {
    const c = await b.newContext({locale: EN ? 'en-US' : 'pt-BR', timezoneId: 'America/Sao_Paulo', deviceScaleFactor: 2, ...CEL ? {...devices['Pixel 7']} : {viewport: {width: 1320, height: 860}}}), p = await c.newPage();
    await c.grantPermissions(['clipboard-read', 'clipboard-write']);
    p.setDefaultTimeout(8000);
    p.on('pageerror', e => erros.push(e.message)); p.on('console', m => { if (m.type() == 'error' && !/status of (4|5)\d\d/.test(m.text())) erros.push(m.text()) });
    const post = (r, d = {}) => c.request.post(URL + 'api/' + r, {headers: {'X-Assis': '1'}, data: d}).then(x => x.json());
    if (!EN) await post('settings', {lang: 'pt'});
    for (let i = 0; i < 40; i++) { const o = await post('overview'); if (o.ready && o.cpu.length && o.updates) break; await p.waitForTimeout(500) }
    await p.waitForTimeout(3500);
    const T = (pt, en) => EN ? en : pt;
    const foto = async nome => { if (OUT) { await p.evaluate(() => document.querySelector('#toast').classList.remove('on')); await p.waitForTimeout(350); await p.screenshot({path: path.join(OUT, (CEL ? 'cel-' : 'pc-') + nome + '.png')}) } };
    // em inglês não pode sobrar português: acentos ou palavras comuns, fora dos nomes e dos registros. Em qualquer idioma, nada vaza para o lado
    const confere = async onde => {
      ok(await p.evaluate(() => { const v = document.querySelector('#v-page'); return v.scrollWidth <= v.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth + 1 }), `tela mais larga que o aparelho (${onde})`);
      const t = await p.evaluate(() => { const c = document.body.cloneNode(true); c.querySelectorAll('.logv,script,pre,.code,.q,select').forEach(e => e.remove()); return [c.textContent, ...[...c.querySelectorAll('[aria-label],[title],[placeholder]')].flatMap(e => [e.getAttribute('aria-label'), e.title, e.placeholder])].filter(Boolean).join(' | ') });
      ok(!/undefined|NaN|\[object|Infinity|null/.test(t), `valor solto na tela (${onde}): ${t.match(/.{0,40}(undefined|NaN|\[object|Infinity|null).{0,20}/)?.[0]}`);
      if (!EN) {   // e em português não pode sobrar inglês
        const r = t.replace(/Traduzido: .*?(?=\n|$)|(Studio Code|Device|Heat|Solar|Home|Mosquitto|Node)[\w -]*(Server|Builder|Pump|Card|Assistant|broker|RED)|Language|painéis|“[^”]*”/g, '').match(/.{0,30}(?<![\w/.-])(the|with|failed|error|update|and|from|your|not|open|check|is|are|this|when)(?![\w/.-]).{0,30}/i);
        return ok(!r, `inglês na tela em português (${onde}): ${r?.[0]}`);
      }
      const m = t.replace(/Matheus Henrique de Assis|Ronda da noite|Antes de mexer no Node-RED|sensor\.[a-z_]+|Impressora|varanda_antiga/g, '').match(/.{0,30}([ãõçáéíóúâêô]|(?<![\w/.-])(de|para|não|com|nenhum|depois|antes|uma?|seu|sua|horas?|dias?|vezes|servidor|backup automático)(?![\w/.-])).{0,30}/i);
      ok(!m, `português na tela em inglês (${onde}): ${m?.[0]}`);
    };
    const ir = async k => {
      if (CEL && !['home', 'perf', 'problems', 'updates'].includes(k)) { await p.tap('.n-more'); await p.waitForSelector('.mi'); await p.tap(`.mi >> text=${{logs: T('Registros', 'Logs'), backups: 'Backups', apps: 'Apps', system: T('Sistema', 'System'), settings: T('Ajustes', 'Settings')}[k]}`) } else await p.click('.n-' + k);
      await p.waitForFunction(() => !document.querySelector('.loading'));
      await p.waitForTimeout(150);
    };
    const todas = async s => { for (const x of await p.$$(s)) await x.click() };

    await p.goto(URL);
    await p.waitForSelector(`text=${T('Pôr na barra lateral?', 'Add to the sidebar?')}`); await confere('convite'); await p.click(`text=${T('Mostrar na barra lateral', 'Show in sidebar')}`); await p.waitForSelector(`#toast >> text=${T('Na barra lateral', 'Added to the sidebar')}`);

    // visão geral
    ok(await p.isVisible('.hero.l2') && await p.locator('.tile').count() == 4 && await p.locator('.use >> text=Frigate').count() == 2, 'visão geral'); await confere('visão geral'); await foto('inicio');
    await p.click(`.todo >> text=${T('Os backups ficam só', 'Backups are only on')}`); ok(await p.isVisible('.todo.open dl'), 'explicação'); await foto('explicacao');
    await todas('.todo:not(.open)>button'); await confere('explicações');
    const total = await p.locator('.todo').count();
    await p.locator('.todo.open [data-a=hide]').first().click(); await p.waitForFunction(t => document.querySelectorAll('.todo').length == t - 1, total);
    await p.click('[data-a=hidden]'); await p.click('.sheet [data-h]'); await p.waitForFunction(t => document.querySelectorAll('.todo').length == t, total); ok(true, 'ocultar e mostrar');

    // hora da leitura no topo
    const hora = () => p.textContent('.sync span');
    await p.waitForFunction(() => /^\d\d:\d\d:\d\d$/.test(document.querySelector('.sync span').textContent) && !document.querySelector('.sync.spin'), null, {timeout: 20000});
    const antes = await hora(); await p.waitForTimeout(3200); await p.click('.sync'); await p.waitForSelector(`#toast.on >> text=${T('Atualizado', 'Refreshed')}`, {timeout: 20000}); ok(await hora() != antes, 'botão atualiza a hora'); await foto('hora');

    // desempenho
    await ir('perf'); ok(await p.locator('.chart svg').count() == 6 && await p.locator('.evb').count() >= 2, 'gráficos'); await confere('desempenho');
    const g = await p.locator('.chart svg').first().boundingBox();
    if (!CEL) { await p.mouse.move(g.x + g.width * .75, g.y + 80); ok(await p.isVisible('.tip') && await p.locator('.cross').count() == 6, 'ponteiro em todos os gráficos'); }
    await foto('desempenho');
    await p.mouse.click(g.x + g.width * .5, g.y + 60); await p.waitForSelector('.sheet .use'); await confere('momento'); await foto('momento'); await p.keyboard.press('Escape');
    await todas('.todo:not(.open)>button'); await confere('picos');
    for (const s of [3600, 604800, 31536000, 86400]) { await p.click(`[data-a=span][data-i="${s}"]`); await p.waitForSelector(`[data-i="${s}"].on`); ok(await p.locator('.chart svg').count() == 6, 'período ' + s); await confere('período ' + s) }
    await p.click('[data-a=table]'); await p.waitForSelector('.sheet .tb'); await confere('números'); await p.keyboard.press('Escape');
    await p.locator('.chart svg').first().focus(); await p.keyboard.press('ArrowLeft'); ok(await p.isVisible('.tip'), 'gráfico pelo teclado');

    // problemas
    await ir('problems'); await confere('problemas'); await p.locator('.todo >> text=/^tuya/').click(); await foto('problemas'); await p.click('.todo.open [data-a=details]'); await p.waitForSelector('.sheet .bars'); await confere('detalhes'); await foto('erro'); await p.keyboard.press('Escape');
    await todas('.todo:not(.open)>button'); await confere('erros abertos'); if (!EN) { await p.locator('.todo:has-text("lg thinq") [data-a=tr]').click(); await p.waitForSelector('.todo:has-text("lg thinq") .code >> text=Traduzido'); ok(true, 'traduz um erro') } else ok(!await p.locator('[data-a=tr]').count(), 'sem tradutor em inglês');
    await p.fill('input[type=search]', 'usb'); await p.waitForFunction(() => document.querySelectorAll('.todo').length == 1); ok(true, 'filtro'); await p.fill('input[type=search]', '');
    await p.click('[data-a=tab][data-i=events]'); await p.selectOption('[data-span]', 'week'); await p.waitForFunction(() => document.querySelectorAll('.todo').length >= 3); await todas('.todo:not(.open)>button'); await confere('picos e quedas'); await foto('picos');
    await p.click('.top [data-a=more]'); await confere('menu'); await p.keyboard.press('Escape');
    await p.click('[data-a=report]'); await p.waitForSelector(`#toast.on >> text=${T('Relatório copiado', 'Report copied')}`); ok(/Assis Monitor/.test(await p.evaluate(() => navigator.clipboard.readText())), 'relatório');
    await p.click('[data-a=tab][data-i=errors]'); await p.locator('.todo:has-text("tuya")').locator('[data-a=goto]').first().click(); await p.waitForSelector('.todo.open >> text=Tuya'); ok(true, 'do erro para a atualização');

    // atualizações
    await confere('atualizações'); await p.waitForTimeout(200); await foto('atualizacoes'); await todas('.todo:not(.open)>button'); await confere('atualizações abertas');
    await p.locator('.todo:has-text("Home Assistant Core") [data-a=notes]').click(); await p.waitForSelector('.sheet .nl'); await confere('novidades'); await foto('novidades'); if (!EN) { ok(/^Corrige/.test(await p.textContent('.sheet .nl li')), 'novidades em português'); await p.click('[data-orig]'); ok(/^Fix/.test(await p.textContent('.sheet .nl li')), 'ver original') } await p.keyboard.press('Escape');
    await p.locator('.todo:has-text("Solar Card") [data-a=do]').click(); await p.waitForSelector('footer'); await confere('confirmar'); await foto('confirmar'); await p.click('footer .pri'); await p.waitForSelector('.todo:has-text("Solar Card")', {state: 'detached', timeout: 40000}).catch(() => {}); await ir('home'); await ir('updates');
    ok(await p.locator('.todo:has-text("Solar Card")').count() == 0, 'atualizou');

    // falha: mostra o motivo e abre a janela do Home Assistant daquele item
    await p.evaluate(() => { const e = document.createElement('home-assistant'); window.abriu = []; e.addEventListener('hass-more-info', x => window.abriu.push(x.detail.entityId)); document.body.append(e) });
    const hp = p.locator('.todo:has-text("Heat Pump")'); if (!await hp.locator('[data-a=do]').isVisible()) await hp.locator('button').first().click();
    await hp.locator('[data-a=do]').click(); await p.click('footer .pri'); await p.waitForFunction(() => window.abriu.length == 1, null, {timeout: 25000});
    ok((await p.evaluate(() => window.abriu[0])) == 'update.heat_pump_update' && /Backup manager busy/.test(await hp.textContent()), 'falhou: motivo e janela do Home Assistant'); await foto('falhou');
    await hp.locator('[data-a=ha]').click(); ok(await p.evaluate(() => window.abriu.length) == 2, 'botão abrir no Home Assistant'); await confere('atualização que falhou');

    // registros
    await ir('logs'); await p.waitForSelector('.logv .l3'); ok(await p.locator('.logv div').count() == 60, 'registro'); await confere('registros'); await foto('registros');
    await p.click('[data-a=bad]'); ok(await p.locator('.logv div').count() == 7, 'só erros'); await p.click('[data-a=bad]'); await p.fill('.flts input', 'token 9'); ok(await p.locator('.logv div').count() == 1, 'filtro do registro'); await p.fill('.flts input', '');
    await p.selectOption('[data-src]', 'ccab4aaf_frigate'); await p.waitForSelector('.logv >> text=ffmpeg'); ok(!/segredo123/.test(await p.textContent('.logv')), 'senha escondida');

    // backups
    await ir('backups'); await confere('backups'); await foto('backups'); await p.locator('.todo>button').first().click(); await p.click('.todo.open .dan'); await p.waitForSelector('footer .dan, footer .pri'); await confere('apagar backup'); await p.keyboard.press('Escape');
    await p.click('.top .pri'); await p.click('footer .pri'); await p.waitForSelector(`text=${T('Backup em andamento', 'Backup in progress')}`); await confere('backup em andamento');

    // apps
    await ir('apps'); await confere('apps'); await foto('apps'); await todas('.todo:not(.open)>button'); await confere('apps abertos');
    const w = p.locator('.todo:has-text("Node-RED") [data-a=watchdog]'); await w.click(); await p.waitForFunction(() => document.querySelector('[data-a=watchdog][data-i=a0d7b954_nodered]').getAttribute('aria-checked') == 'true'); ok(true, 'reiniciar se travar');
    await p.locator('.todo:has-text("Whisper") [data-a=do]').click(); await p.waitForFunction(() => ![...document.querySelectorAll('.todo')].some(x => /Whisper/.test(x.textContent) && x.classList.contains('l1'))); ok(true, 'iniciar app');

    // sistema
    await ir('system'); await confere('sistema'); await foto('sistema'); await p.click('[data-a=disk]'); await p.waitForSelector('.use'); await p.click('[data-a=noisy]'); await p.waitForSelector('.tb input'); await p.locator('.tb input').first().check(); await p.waitForSelector('pre >> text=sensor.tomada_bancada_potencia'); await confere('banco'); await p.locator('.tb').scrollIntoViewIfNeeded(); await foto('banco');
    await p.click(`text=${T('Limpar histórico antigo', 'Clean old history')}`); await p.waitForTimeout(300); await confere('limpar'); await p.keyboard.press('Escape');
    await p.click(`[data-a=do][data-i*=core_check]`); await p.waitForSelector(`#toast >> text=${T('A configuração está certa', 'The configuration is valid')}`); await p.click('[data-a=do][data-i*=host_reboot]'); await p.waitForSelector('footer'); await confere('reiniciar servidor'); await p.keyboard.press('Escape');

    // ajustes
    await ir('settings'); await p.waitForSelector('option[value=mobile_app_celular_ana]', {state: 'attached'}); await confere('ajustes'); await foto('ajustes');
    await p.click('[data-a=log]'); await p.waitForSelector('.sheet .item'); await confere('atividade'); await p.keyboard.press('Escape');
    for (const t of ['claro', 'preto', 'floresta']) { await p.click(`[data-a=theme][data-i=${t}]`); await p.waitForFunction(t => document.documentElement.dataset.theme == t, t); ok(true, 'tema ' + t); if (t == 'claro') { await ir('home'); await foto('claro'); await ir('settings') } }
    await p.click('[data-a=entity]'); await p.waitForSelector('[data-a=entity][aria-checked=true]'); ok((await post('state')).settings.entity === true, 'liga a entidade');
    await p.click('[data-a=entity]'); await p.waitForSelector('[data-a=entity][aria-checked=false]'); ok((await post('state')).settings.entity === false, 'desliga a entidade');
    await p.selectOption('[data-k=cpu_max]', '70'); await p.waitForTimeout(300); ok((await post('state')).settings.cpu_max == 70, 'limite guardado');
    await p.selectOption('[data-lang]', EN ? 'pt' : 'en'); await p.waitForSelector(`h1 >> text=${EN ? 'Ajustes' : 'Settings'}`); ok(await p.evaluate(() => document.documentElement.lang) == (EN ? 'pt-BR' : 'en'), 'troca de idioma');
    if (CEL) ok(await p.evaluate(() => [...document.querySelectorAll('#nav button')].filter(b => b.offsetParent).every(b => b.scrollWidth <= b.clientWidth + 1)), 'nomes cabem na navegação');
    ok(!erros.length, 'erros no navegador: ' + erros.join('; '));
    console.log(`${MODO}: ${n} verificações, tudo certo`);
  } catch (e) { console.error(e.message, erros.join('; ')); process.exitCode = 1; if (OUT) for (const x of b.contexts()) for (const q of x.pages()) await q.screenshot({path: path.join(OUT, `falha-${MODO}.png`)}) }
  finally { await b.close(); sim.removeAllListeners('exit'); sim.kill() }
})();
