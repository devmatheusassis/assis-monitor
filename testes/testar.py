"""Testes do servidor, contra o simulador. Uso: python testes/testar.py"""
import asyncio
import json
import tempfile
import time

from aiohttp import ClientSession

import simular
from simular import E

N = 0


def ok(cond, nome):
    global N
    assert cond, nome
    N += 1


async def ate(f, nome, s=15):
    for _ in range(int(s * 10)):
        if f():
            return ok(True, nome)
        await asyncio.sleep(0.1)
    ok(False, nome)


async def main():
    with tempfile.TemporaryDirectory() as t:
        mod, run, k = await simular.ligar(t)
        app = run.app
        import analise
        import atualizacoes as at
        import conhecimento as con
        url = f"http://127.0.0.1:{run.addresses[0][1]}"
        async with ClientSession(headers={"X-Assis": "1", "X-Remote-User-Display-Name": "Ana"}) as http:
            async def api(rota, status=200, /, **d):
                async with http.post(f"{url}/api/{rota}", json=d) as r:
                    j = await r.json()
                    assert r.status == status, (rota, d, r.status, j)
                    return j

            # acesso
            async with http.post(f"{url}/api/state", json={}, headers={"X-Assis": "0"}) as r:
                ok(r.status == 403, "sem cabeçalho não entra")
            async with http.get(f"{url}/") as r:
                ok("script-src 'self'" in r.headers["Content-Security-Policy"] and "__V__" not in await r.text(), "página")
            async with http.get(f"{url}/../app.py") as r:
                ok(r.status == 404, "fora da pasta web")
            st = await api("state")
            ok(st["settings"]["lang"] == "en" and st["limits"]["temp"] == 85, "inglês de fábrica e limite do processador")
            await api("settings", 400, lang="xx")
            ok((await api("settings", lang="pt"))["lang"] == "pt", "só idiomas que existem")
            ok((await api("settings", cpu_max=5000))["cpu_max"] == 100, "limite inválido")
            await api("settings", cpu_max=85)

            # primeira análise
            await ate(lambda: app["ups"] is not None and app["state"].get("backup") and app["state"].get("deep") and len(app["apps"]["rows"]) > 8, "tarefas do começo")
            await ate(lambda: "logs" not in app["tasks"] and "updates" not in app["tasks"], "tarefas terminam")
            await mod.updates(app)
            app["cache"] = (0, [], [])
            o = await api("overview")
            ids = {f["id"].split("_")[0] for f in o["items"]}
            ok(o["ready"] and {"crash", "sup", "backup", "entry", "repairs", "err", "up", "watchdog"} <= ids, f"achados {ids}")
            ok(o["verdict"]["level"] == 2 and 30 < o["live"]["cpu"] < 50 and 60 < o["live"]["temp"] < 75, "medidas ao vivo")
            ok(abs(o["live"]["mem"] - 58) < 1 and 300_000 < o["live"]["rx"] < 700_000, "memória e só a rede física")
            ok(o["cpu"][0]["name"] == "Frigate" and 10 < o["cpu"][0]["v"] < 25, "uso real dos apps pelos contadores")
            ok(E["max_juntos"] == 1, "mede um app por vez")
            ok("nao-pode-vazar" not in json.dumps(app["state"]), "senha do backup não é guardada")
            f = o["items"][0]
            await api("action", do="hide", id=f["id"])
            o = await api("overview")
            ok(f["id"] not in [x["id"] for x in o["items"]] and [x["id"] for x in o["hidden"]] == [f["id"]], "ocultar")
            await api("action", do="hide", id=f["id"], on=False)

            # reler ao abrir e pelo botão
            velho = {n: 1000 for n in mod.FRESH}
            app["done"].update(velho)
            ok((await api("sync", page="home", look=True))["at"] == 1000, "hora real da leitura, sem reler")
            r = await api("sync", page="home")
            ok(time.time() - r["at"] < 5 and not r["late"] and app["done"]["backups"] == 1000, "abrir relê o que a tela mostra")
            v = dict(app["done"])
            await api("sync", page="home")
            ok(app["done"] == v, "dado recente não é relido")
            for tela in mod.NEED:
                app["done"].update(velho)
                ok(time.time() - (await api("sync", page=tela, now=True))["at"] < 10, f"botão relê {tela}")
            app["done"]["pulse"] = 1000
            E["core"] = False
            r = await api("sync", page="home", now=True)
            ok(time.time() - r["at"] < 10, "Home Assistant fora do ar também é leitura")
            E["core"] = True
            await mod.pulse(app)
            await api("sync", 400, page="x")
            await ate(lambda: not app["tasks"], "tarefas do botão terminam")

            # histórico
            for span in (3600, 86400, 604800, 31536000):
                h = await api("history", span=span)
                ok(2 < len(h["rows"]) <= 400 and h["start"] < h["rows"][-1]["t"] <= h["end"], f"histórico de {span}")
            h = await api("history", span=86400)
            ok(max(r["cpux"] for r in h["rows"]) > 90 and len([e for e in h["events"] if e["kind"] == "cpu"]) == 2, "picos no gráfico")
            ok("Frigate" in next(e for e in h["events"] if "Ronda" in e["why"])["why"], "causa do pico")
            m = await api("moment", t=int(time.time()) - 5 * 3600 + 300, step=300)
            ok(m["apps"][0]["name"] == "Frigate" and m["apps"][0]["cpu"] > 50, "quem usava naquela hora")

            # erros
            p = await api("problems", span="week")
            e = {x["text"][:20]: x for x in p["errors"]}
            tuya = next(x for x in p["errors"] if x["where"] == "tuya")
            ok(tuya["update"]["sure"] and tuya["update"]["latest"] == "2026.12.4" and tuya["count"] == 64, "erro ligado à atualização que o corrige")
            ok("segredo123" not in json.dumps(p) and "segredo123" not in json.dumps(await api("logs", src="ccab4aaf_frigate")), "senha não aparece")
            ok(sum(x["where"] == "Frigate" for x in p["errors"]) == 1, "câmeras diferentes, mesmo erro")
            ok(any("USB" in x["text"] for x in p["errors"]) and not any("audit" in x["text"] for x in e.values()), "kernel sem ruído")
            simular.ERROS[0] = (*simular.ERROS[0][:3], 70, 1)
            await mod.house(app)
            ok(next(x for x in (await api("problems", span="week"))["errors"] if x["where"] == "tuya")["count"] == 70, "soma só a diferença")
            simular.ERROS[0] = (*simular.ERROS[0][:3], 2, 1)
            await mod.house(app)
            ok(next(x for x in (await api("problems", span="week"))["errors"] if x["where"] == "tuya")["count"] in (70, 72), "contador zerado não soma tudo de novo")
            ok(len((await api("trend", sig=tuya["sig"]))["hours"]) == 48, "tendência")
            await api("action", do="hide_error", id=tuya["sig"])
            ok(tuya["sig"] not in [x["sig"] for x in (await api("problems", span="week"))["errors"]], "ocultar erro")
            await api("action", do="hide_error", id=tuya["sig"], on=False)
            E["logs_hora"] = False
            await mod.read_logs(app)
            ok(True, "sistema antigo sem filtro de hora")
            E["logs_hora"] = True

            # atualizações
            u = {x["name"]: x for x in (await api("updates"))["items"]}
            ok({n: x["verdict"] for n, x in u.items()} == {"Home Assistant Core": "now", "Heat Pump": "now", "Solar Card": "ok", "Frigate": "care"}, "pareceres")
            ok(u["Home Assistant Core"]["fixes"] >= 2 and u["Heat Pump"]["security"] and u["Frigate"]["breaking"], "leitura das novidades")
            lista = (await api("updates"))["items"]
            ok([(x["name"], x["when"]) for x in lista] == [("Heat Pump", "now"), ("Solar Card", "now"), ("Home Assistant Core", "now"), ("Frigate", "later")] and [x["order"] for x in lista] == [1, 2, 3, 4], f"agora ou depois, em ordem {[(x['name'], x['when']) for x in lista]}")
            base = {"skipped": None, "published": None, "breaking": [], "why": "x", "latest": "2.0"}
            pl = at.plan([{**base, "name": n, "kind": k, "verdict": v, **m} for n, k, v, m in (("so", "os", "ok", {}), ("core", "core", "ok", {}), ("card", "custom", "ok", {}), ("sup", "supervisor", "ok", {}), ("pulada", "addon", "now", {"skipped": "2.0"}), ("mensal", "core", "wait", {"published": time.time() - 3600}), ("beta", "addon", "wait", {"latest": "2.0b1"}), ("app", "addon", "ok", {}))])
            ok([x["name"] for x in pl] == ["sup", "app", "card", "core", "so", "beta", "mensal", "pulada"] and pl[-1]["order"] is None and all(x["timing"] and x["place"] for x in pl), f"ordem recomendada {[x['name'] for x in pl]}")
            n = await api("notes", id="update.home_assistant_core_update")
            txt = " ".join(x["o"] for x in n["notes"])
            ok("ONVIF" in txt and "old thing" not in txt and "Beta only" not in txt and "https://" not in txt, "só as versões do intervalo")
            v = E["github"]
            await mod.updates(app)
            ok(E["github"] == v, "novidades ficam guardadas")
            velho = simular.APPS["ccab4aaf_frigate"]
            simular.APPS["ccab4aaf_frigate"] = (velho[0], "0.18.0", *velho[2:])
            antes = len(E["chamadas"])
            r = await api("action", do="update", id="update.frigate_update")
            ok(r["done"] and len(E["chamadas"]) == antes and "Frigate" not in [x["name"] for x in (await api("updates"))["items"]], "app já atualizado sai da lista, mesmo com o Home Assistant atrasado")
            simular.APPS["ccab4aaf_frigate"] = velho
            await mod.info(app)
            await api("settings", online=False)
            ok(not (await api("updates"))["online"], "GitHub desligado")
            await api("settings", online=True)
            ok(at.jump("1.2.3", "1.2.4") == "patch" and at.jump("v1.2", "2.0") == "major", "tamanho do salto")

            # tradução
            t = {f["id"]: f for f in (await api("overview", fresh=True))["items"]}
            ok(t["repair_hue_old_bridge"]["title"] == "A ponte Sala é antiga demais" and t["repair_hue_old_bridge"]["why"] == "Troque a ponte por uma nova.", "reparo com o texto oficial")
            ok("bloqueada por 2 horas" in t["entry_e3"]["why"] and "repairs" in t, "motivo oficial da integração")
            ok(n["notes"][0]["t"].startswith("Corrige") and "docs" not in n["notes"][0]["o"] and n["notes"][0]["o"].startswith("Fix Tuya") and n["whole"], "novidades traduzidas, com o original junto")
            ok(all(x.startswith("Traduzido: ") for x in u["Frigate"]["breaking"] + u["Heat Pump"]["security"]), "destaques traduzidos")
            ok(not any("Lavanderia" in x or "Washer" in x for x in E["traduzidos"]), "erros não saem do servidor sem a pessoa pedir")
            errs = (await api("problems", span="week"))["errors"]
            ok(all(len(x["why"]) > 20 and len(x["do"]) > 20 and x["title"] for x in errs), "todo erro tem causa e o que fazer")
            odd = next(x for x in errs if "Washer" in x["text"])
            ok(odd["title"] == "Erro de lg thinq" and "recarregue" in odd["do"] and odd["pt"] is None, "erro desconhecido em português e com orientação")
            ok((await api("translate", sig=odd["sig"]))["text"] == "Traduzido: Washer 'Lavanderia da Ana' at 192.168.0.77 answered oddly", "traduz um erro a pedido")
            ok(E["traduzidos"][-1] == "Washer {1} at {2} answered oddly", "sem mandar nomes nem endereços")
            ok(all(f["why"] and f["do"] for f in t.values()), "todo achado tem causa e o que fazer")
            v = len(E["traduzidos"])
            await mod.updates(app)
            ok(len(E["traduzidos"]) == v, "traduz cada frase uma vez")
            E["tradutor"] = "recusa"
            app["store"].run("DELETE FROM traducao")
            n2 = await api("notes", id="update.home_assistant_core_update", again=True)
            ok(not n2["whole"] and n2["notes"][0]["t"].startswith("Fix Tuya"), "sem tradutor, mostra o original")
            await api("translate", 502, sig=odd["sig"])
            E["tradutor"] = "ok"
            await api("settings", translate="all")
            await ate(lambda: any("Washer {1}" in x for x in E["traduzidos"][v:]), "traduz os erros quando ligado")
            await api("settings", translate="off")
            ok((await api("notes", id="update.home_assistant_core_update"))["notes"][0]["t"].startswith("Fix Tuya"), "tradução desligada")
            await api("settings", 400, translate="x")
            await api("settings", translate="notes")
            await ate(lambda: "updates" not in app["tasks"] and "house" not in app["tasks"], "tarefas da tradução terminam")

            # registros
            l = (await api("logs", src="core"))["lines"]
            ok(len(l) == 60 and l[0]["l"] == 3 and l[1]["l"] == 0, "registro com níveis")
            await api("logs", 400, src="../../etc")
            ok({"core", "host", "ccab4aaf_frigate"} <= {x["id"] for x in (await api("sources"))["items"]}, "origens")

            # backups
            b = await api("backups")
            ok(len(b["items"]) == 3 and b["items"][0]["complete"] and not b["items"][2]["complete"], "backups")
            await api("action", do="backup")
            await api("action", 400, do="backup")
            await ate(lambda: app["running"]["backup"]["state"] == "done", "backup termina")
            for i in ("b1", "b9"):
                await api("action", do="backup_delete", id=i)
            simular.FEITOS.clear()
            await mod.backups(app)
            r = await api("action", 400, do="backup_delete", id="b2")
            ok("único" in r["error"] and simular.APAGADOS == ["b1", "b9"], "não apaga o último backup completo")
            await api("action", 404, do="backup_delete", id="zz")

            # ações
            feitas = lambda: [c[0] for c in E["chamadas"]]
            await api("action", do="app_start", id="core_whisper")
            await api("action", do="app_restart", id="a0d7b954_nodered")
            await api("action", do="app_watchdog", id="a0d7b954_nodered", on=True)
            ok({"/addons/core_whisper/start", "/addons/a0d7b954_nodered/restart", "/addons/a0d7b954_nodered/options"} <= set(feitas()), "controle dos apps")
            await api("action", 400, do="app_stop", id="assis_monitor")
            await api("action", 404, do="app_stop", id="../host")
            E["check"] = False
            r = await api("action", 400, do="core_restart")
            ok("line 12" in r["error"] and "/core/restart" not in feitas(), "não reinicia com erro na configuração")
            E["check"] = True
            await api("action", do="core_restart")
            await api("action", do="suggestion", id="s1")
            await api("action", 404, do="suggestion", id="s2")
            await api("action", do="reload_entry", id="e1")
            await api("action", do="purge", days=5)
            ok({"/core/restart", "/resolution/suggestion/s1", "homeassistant.reload_config_entry", "recorder.purge"} <= set(feitas()), "demais ações")
            await api("action", 400, do="nada")
            await api("action", do="update", id="update.solar_card_update")
            await api("action", 400, do="update", id="update.frigate_update")
            await ate(lambda: app["updates"].installing["update.solar_card_update"]["state"] != "running", "atualização termina", 30)
            ok(app["updates"].installing["update.solar_card_update"]["state"] == "done" and ("update.install", {"entity_id": "update.solar_card_update"}) in E["chamadas"], "instala sem pedir backup a quem não faz")
            E["falha"] = "Error creating backup: Backup manager busy: create_backup"
            await api("action", do="update", id="update.heat_pump_update")
            await ate(lambda: app["updates"].installing["update.heat_pump_update"]["state"] == "failed", "falha da atualização aparece", 30)
            ok("Backup manager busy" in app["updates"].installing["update.heat_pump_update"]["error"] and "Backups" in app["updates"].installing["update.heat_pump_update"]["error"], "motivo da falha e o que fazer")
            E["falha"] = False
            a = (await api("activity"))["items"]
            ok(any(x["user"] == "Ana" for x in a) and len(a) > 6, "atividade com o nome de quem fez")
            ok((await api("system", sidebar=True))["sidebar"], "barra lateral")

            # sistema
            s = await api("server")
            ok(s["hw"]["cpu"] == "Intel(R) N100" and s["hw"]["cores"] == 4 and len(s["hw"]["sensors"]) == 2, "equipamento")
            ok((await api("disk"))["items"][0]["name"] == "Backups", "o que ocupa o disco")
            x = await api("noisy")
            ok(x["items"][0]["id"] == "sensor.tomada_bancada_potencia" and 1500 < sum(i["rate"] for i in x["items"]) < 2500, "entidades que mais gravam")
            ok((await api("phones"))["items"] == ["mobile_app_celular_ana"], "celulares")
            rel = (await api("report"))["text"]
            ok("segredo123" not in rel and "192.168.0." not in rel and "2026.12" in rel, "relatório sem endereços nem senhas")

            # avisos: uma vez por problema novo
            app["born"] -= 3600
            E["avisos"].clear()
            await api("settings", notify="mobile_app_celular_ana", notify_level=3)
            await mod.notify(app)
            E["avisos"].clear()
            E["disk"] = 95
            await asyncio.sleep(2.5)
            app["cache"] = (0, [], [])
            await mod.notify(app)
            await mod.notify(app)
            ok(len(E["avisos"]) == 1 and E["avisos"][0][0] == "mobile_app_celular_ana", f"um aviso só {E['avisos']}")
            E["disk"] = 40

            # backup em andamento não é falha; falha de verdade avisa
            agora, ids = time.time(), lambda: {f["id"] for f in analise.findings(app)}
            E["backup"] = {"last_attempted_automatic_backup": simular.iso(agora - 500), "last_completed_automatic_backup": simular.iso(agora - 86400), "state": "create_backup"}
            await mod.backups(app)
            ok("backup_failed" not in ids() and analise.unsettled(app["state"]["backup"]), "backup em andamento não é falha")
            app["state"]["backup"]["tried"] -= 7200
            ok("backup_failed" not in ids(), "nem quando demora")
            E["backup"]["state"] = "idle"
            await mod.backups(app)
            ok("backup_failed" not in ids(), "recém-começado espera a próxima leitura")
            E["backup"]["last_attempted_automatic_backup"] = simular.iso(agora - 1000)
            await mod.backups(app)
            ok("backup_failed" in ids() and not analise.unsettled(app["state"]["backup"]), "falha de verdade aparece")

            # problemas em uma entidade
            nome = mod.ENTITY
            await mod.publish(app)
            ok(nome not in E["entidades"], "entidade vem desligada")
            await api("settings", entity=True, notify_level=2)
            await ate(lambda: nome in E["entidades"], "entidade criada")
            at_ = E["entidades"][nome]["attributes"]
            itens = {x["id"]: x for x in at_["problemas"]}
            ok(int(E["entidades"][nome]["state"]) >= len(itens) > 1 and itens["backup_failed"]["nivel"] == 3 and set(itens["backup_failed"]) == {"id", "nivel", "titulo", "detalhe", "fazer", "desde"} and at_["versao"] == mod.VERSION, "formato da entidade")
            ok("192.168." not in json.dumps(at_) and len(json.dumps(at_, ensure_ascii=False).encode()) < 16000, "entidade sem endereços e dentro do limite")
            await mod.publish(app)
            ok(E["entidades"][nome]["attributes"] == at_, "sem mudança, o conteúdo é idêntico")
            E["entidades"].clear()
            await mod.publish(app)
            ok(E["entidades"][nome]["attributes"]["problemas"] == at_["problemas"], "volta depois de o Home Assistant reiniciar")
            await api("action", do="hide", id="backup_failed")
            await ate(lambda: "backup_failed" not in json.dumps(E["entidades"][nome]), "oculto sai da entidade")
            await api("action", do="hide", id="backup_failed", on=False)
            await ate(lambda: "publish" not in app["tasks"], "publicado")
            await api("settings", notify_level=3)
            await ate(lambda: all(x["nivel"] == 3 for x in E["entidades"][nome]["attributes"]["problemas"]), "segue o nível dos avisos")
            app["store"].put("seen", {})
            app["born"] += 3600
            await mod.publish(app)
            ok(E["entidades"][nome]["state"] == "0" and E["entidades"][nome]["attributes"]["problemas"] == [], "ao iniciar, só o que já conhecia; lista vazia também é publicada")
            app["born"] -= 3600
            E["core"] = False
            try:
                await mod.publish(app)
            except mod.Fail:
                pass
            E["core"] = True
            await api("settings", entity=False)
            ok(nome not in E["entidades"], "desligar remove a entidade")
            E["backup"] = {}
            await mod.backups(app)
            ok("backup_failed" not in ids(), "backup concluído limpa o aviso")
            p = con.public("ana@x.com em http://casa.local:8123/a, 10.0.0.1, fe80::1ff:fe23:4567:890a, aa:bb:cc:dd:ee:ff, minha.duckdns.org token=abc às 12:30:45 na 2026.12.4, sensor.sala")
            ok(p.count("***") == 7 and "12:30:45 na 2026.12.4, sensor.sala" in p, "texto público " + p)

            # app que reiniciou, travada e pico
            E["zerar"].add("a0d7b954_nodered")
            await mod.apps(app)
            ok(any(e["kind"] == "restart" for e in app["store"].events(time.time() - 60)), "contador zerado é app reiniciado")
            app["tick"] = (time.time() - 600, app["tick"][1])
            await mod.tick(app)
            ok(not any(e["kind"] == "freeze" for e in app["store"].events(time.time() - 3600)), "acertar o relógio não é travamento")
            app["tick"] = (time.time() - 600, app["tick"][1] - 600)
            await mod.tick(app)
            ok(any(e["kind"] == "freeze" for e in app["store"].events(time.time() - 3600)), "travamento")
            w, lim = analise.Watch(), analise.limits(app)
            row = lambda c: {"cpu": c, "temp": 60, "mem": 50, "busy": 1, "swap": 0, "wait": 0}
            seq = [w.feed(i * 10, row(c), lim) for i, c in enumerate([20, 99, 20, 95, 97, 99, 96, 95, 80, 60, 60, 60, 60, 60, 60])]
            ok(sum(len(b) for b, _ in seq) == 1 and [e["start"] for _, x in seq for e in x] == [30] and seq[-1][1] == [] and not w.open, "pico só depois de sustentado")

            # Home Assistant fora do ar não derruba o app
            E["core"] = False
            await mod.pulse(app)
            app["cache"] = (0, [], [])
            ok((await api("overview"))["verdict"]["level"] == 3 or app["down"].get("core"), "Home Assistant fora do ar")
            E["core"] = True
            await mod.pulse(app)
            ok("core" not in app["down"], "voltou")

            # Supervisor pelo socket do app; sem ele, pela rede
            import casa
            from aiohttp import web
            ok(casa.supervisor_connector() is None, "sem socket, usa a rede")
            with tempfile.TemporaryDirectory() as tmp:
                srv = web.Application()
                srv.router.add_get("/addons/self/info", lambda q: web.json_response({"result": "ok", "data": {"slug": "pelo-socket"}}))
                rs = web.AppRunner(srv)
                await rs.setup()
                await web.UnixSite(rs, tmp + "/s.sock").start()
                antes, casa.SOCKET, casa.SUPERVISOR = (casa.SOCKET, casa.SUPERVISOR), tmp + "/s.sock", "http://supervisor"
                async with ClientSession(connector=casa.supervisor_connector()) as sup:
                    ok((await casa.House(sup).get("/addons/self/info"))["slug"] == "pelo-socket", "fala com o Supervisor pelo socket")
                casa.SOCKET, casa.SUPERVISOR = antes
                await rs.cleanup()

            # conhecimento
            ok("***" in con.clean("mqtt://u:abc@h password=xyz token: qwe") and "abc" not in con.clean("mqtt://u:abc@h") and "xyz" not in con.clean("password=xyz"), "senhas mascaradas")
            ok(con.signature("a", "m", "erro 12 em 10.0.0.1") == con.signature("a", "m", "erro 99 em 10.0.0.7"), "mesmo erro com números diferentes")
            await api("settings", lang="en")
            en = json.dumps(await api("overview"), ensure_ascii=False)
            await api("settings", lang="pt")
            ok("Update" in en, "análise em inglês")
            pares = [("We found a custom integration hacs which has not been tested by Home Assistant", "custom"), ("Login attempt or request with invalid authentication from x", "login"), ("Socket error on client <unknown>, disconnecting.", "mqtt"), ("Failed to serve quic stream", "tunel"),
                     ("Setup failed for custom integration 'x': No setup function defined.", "preparar"), ("Platform tuya does not generate unique IDs", "id_repetido"), ("A quick brown fox", None), ("500 Internal Server Error", "servico"), ("out of memory: killed process", "oom")]
            ok(all(con.match("", a) == b for a, b in pares), f"base de conhecimento {[(a, con.match('', a)) for a, b in pares if con.match('', a) != b]}")
        await run.cleanup()

        # religar: o histórico fica, e parar pelo Supervisor não é queda de energia
        run2 = __import__("aiohttp").web.AppRunner(mod.make(), access_log=None)
        await run2.setup()
        ok(run2.app["store"].settings["lang"] == "pt" and len([e for e in run2.app["store"].events(0) if e["kind"] == "crash"]) == 1, "religado sem falsa queda")
        await run2.cleanup()
    print(f"{N} verificações, tudo certo")


asyncio.run(main())
