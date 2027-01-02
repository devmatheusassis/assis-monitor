"""Do número ao parecer: percebe picos, procura a causa e diz o que fazer."""
import time

from conhecimento import SERIOUS, about, explain, match
from idioma import L, join, num, size, span
from traducao import official, plain

OWN = {"core": ("Home Assistant", "Home Assistant"), "supervisor": ("Supervisor", "Supervisor"), "host": ("Sistema do servidor", "Server system"), "dns": ("DNS interno", "Internal DNS"),
       "audio": ("Áudio", "Audio"), "observer": ("Observer", "Observer"), "multicast": ("Multicast", "Multicast"), "cli": ("CLI", "CLI")}
KINDS = {"cpu": ("Pico de processamento", "CPU spike"), "temp": ("Pico de temperatura", "Temperature spike"), "mem": ("Memória quase cheia", "Memory almost full"), "io": ("Disco sobrecarregado", "Disk overloaded"),
         "oom": ("Faltou memória", "Ran out of memory"), "thr": ("Processador reduziu a velocidade", "CPU slowed itself down"), "volt": ("Energia insuficiente", "Not enough power"), "reboot": ("Servidor reiniciado", "Server restarted"),
         "crash": ("Servidor desligou sem encerrar", "Server went down without shutting down"), "gap": ("Período sem monitoramento", "Time without monitoring"), "freeze": ("O servidor travou por instantes", "The server froze for a moment"),
         "restart": ("App reiniciou", "App restarted"), "core_down": ("Home Assistant sem responder", "Home Assistant not responding"), "net_down": ("Internet fora do ar", "Internet down")}
FALL = {"cpu": 15, "temp": 4, "mem": 4, "io": 25}
HOLD = {"cpu": 30, "temp": 40, "mem": 60, "io": 60}


def limits(app):
    """Limites em uso. A temperatura automática vem do que o próprio processador declara suportar."""
    s, sensor = app["store"].settings, app["host"].sensor or {}
    crit = sensor.get("crit") or 100
    warn = s["temp_max"] or min(85, max(65, crit - 20))
    return {"cpu": s["cpu_max"], "temp": warn, "temp_crit": max(warn + 5, min(95, crit - 8)), "mem": s["mem_max"], "disk": s["disk_max"], "io": 90}


class Watch:
    """Acompanha cada medida. Um pico começa depois de alguns segundos acima do limite e termina quando ela cai de verdade."""

    def __init__(self):
        self.since, self.open, self.calm = {}, {}, {}

    def feed(self, now, row, lim):
        begun, ended = [], []
        values = {"cpu": row["cpu"], "temp": row["temp"], "mem": row["mem"], "io": row["busy"]}
        for k, v in values.items():
            if v is None:
                continue
            if k in self.open:
                ev = self.open[k]
                if v > ev["peak"]:
                    ev["peak"], ev["peak_at"] = v, now
                if v < ev["limit"] - FALL[k]:
                    self.calm.setdefault(k, now)
                    if now - self.calm[k] >= 30:
                        ev["end"] = self.calm.pop(k)
                        ended.append(self.open.pop(k))
                else:
                    self.calm.pop(k, None)
            elif v >= lim[k]:
                s = self.since.setdefault(k, {"at": now, "peak": v, "peak_at": now})
                if v > s["peak"]:
                    s["peak"], s["peak_at"] = v, now
                if now - s["at"] >= HOLD[k]:
                    self.since.pop(k)
                    self.open[k] = {"kind": k, "start": s["at"], "peak": s["peak"], "peak_at": s["peak_at"], "limit": lim[k], "row": {x: row[x] for x in ("cpu", "temp", "mem", "swap", "busy", "wait")}}
                    begun.append(self.open[k])
            else:
                self.since.pop(k, None)
        return begun, ended


def name_of(app, slug):
    if slug in OWN:
        return L(*OWN[slug])
    return next((a["name"] for a in app["state"].get("addons") or [] if a["slug"] == slug), slug)


def tops(rows, base, key="cpu", n=5):
    """Quem mais usava, comparado ao normal de cada um."""
    out = [{"slug": s, "v": round(r.get(key) or 0, 1), "base": round(base[s][key], 1) if s in base and base[s].get(key) is not None else None} for s, r in rows.items() if (r.get(key) or 0) > 0]
    return sorted(out, key=lambda x: -x["v"])[:n]


def happening(names):
    t = []
    if names.get("backup"):
        t.append(L("havia um backup em andamento", "a backup was running"))
    if names.get("update"):
        t.append(L("havia uma atualização em andamento", "an update was being installed"))
    if names.get("boot"):
        t.append(L("o servidor tinha acabado de ligar", "the server had just started"))
    if names.get("core_boot"):
        t.append(L("o Home Assistant tinha acabado de iniciar", "Home Assistant had just started"))
    return t


def cause(app, ev):
    """Texto do que provavelmente causou o evento: {why, do, sure}. sure diz se a medição sustenta a causa."""
    k, d = ev["kind"], ev["data"]
    row, near = d.get("row") or {}, happening(d.get("near") or {})
    use = [t for t in d.get("tops") or [] if t["v"] >= 1]
    first = use[0] if use else None
    who = name_of(app, first["slug"]) if first else ""
    tip = about(first["slug"]) if first else None
    autos = d.get("autos") or []
    extra = L(f" Automações disparadas pouco antes: {join(autos[:4])}.", f" Automations triggered just before: {join(autos[:4])}.") if autos else ""
    if k == "cpu":
        if near:
            return {"why": L(f"No momento, {join(near)}. ", f"At the time, {join(near)}. ") + (L(f"Quem mais usou foi {who}, com {num(first['v'])}%.", f"{who} used the most, at {num(first['v'])}%.") if first else ""),
                    "do": L("É esperado e passa sozinho. Se incomodar, mude o horário para a madrugada.", "This is expected and goes away by itself. If it bothers you, move it to the early hours."), "sure": True}
        if first and first["v"] >= 0.35 * max(1, row.get("cpu") or 1):
            ratio = first["v"] / first["base"] if first["base"] else None
            usual = L(f", {num(ratio, 1)} vezes o normal dele", f", {num(ratio, 1)} times its usual") if ratio and 1.4 <= ratio < 20 else L(", bem acima do normal dele", ", far above its usual") if ratio and ratio >= 20 else L(", perto do que costuma usar", ", close to its usual") if ratio else ""
            return {"why": L(f"{who} usava {num(first['v'])}% de todo o processador{usual}. ", f"{who} was using {num(first['v'])}% of the whole CPU{usual}. ") + (tip["why"] if tip else "") + extra,
                    "do": tip["do"] if tip else L(f"Abra o registro de {who} para ver o que ele fazia. Se repetir sempre, reinicie o app ou veja se há atualização.", f"Open the {who} log to see what it was doing. If it keeps happening, restart the app or check for an update."), "sure": True}
        if use:
            total = sum(t["v"] for t in use)
            return {"why": L(f"Nenhum app sozinho explica: {join([name_of(app, t['slug']) + ' ' + num(t['v']) + '%' for t in use[:3]])}. ", f"No single app explains it: {join([name_of(app, t['slug']) + ' ' + num(t['v']) + '%' for t in use[:3]])}. ")
                    + (L("O resto veio do próprio sistema.", "The rest came from the system itself.") if total < 0.6 * (row.get("cpu") or 0) else L("Foi a soma deles.", "It was all of them together.")) + extra,
                    "do": L("Se repetir, pare ou desinstale apps que você não usa e espalhe tarefas pesadas em horários diferentes.", "If it repeats, stop or uninstall apps you don’t use and spread heavy tasks over different hours."), "sure": False}
        return {"why": L("O pico acabou antes que eu pudesse medir os apps.", "The spike ended before I could measure the apps.") + extra, "do": L("Se foi único, ignore.", "If it was a one-off, ignore it."), "sure": False}
    if k == "temp":
        if (row.get("cpu") or 0) < 35:
            return {"why": L(f"O processador estava com só {num(row.get('cpu') or 0)}% de uso, então o calor não veio do trabalho dele.", f"The CPU was only at {num(row.get('cpu') or 0)}%, so the heat didn’t come from its work."),
                    "do": L("Verifique a refrigeração: poeira, ventoinha parada, pasta térmica velha, local fechado ou sol direto.", "Check the cooling: dust, a stopped fan, old thermal paste, a closed space or direct sunlight."), "sure": True}
        return {"why": L(f"O processador estava com {num(row.get('cpu') or 0)}% de uso", f"The CPU was at {num(row.get('cpu') or 0)}%") + (L(f", e {who} era quem mais trabalhava ({num(first['v'])}%).", f", and {who} was working the most ({num(first['v'])}%).") if first else ".") + extra,
                "do": (tip["do"] + " " if tip else "") + L("Melhorar a ventilação também ajuda.", "Better ventilation also helps."), "sure": bool(first)}
    if k == "mem":
        mem = d.get("mems") or []
        return {"why": L(f"Quem mais usa memória: {join([name_of(app, t['slug']) + ' (' + size(t['v']) + ')' for t in mem[:3]])}.", f"Biggest memory users: {join([name_of(app, t['slug']) + ' (' + size(t['v']) + ')' for t in mem[:3]])}.") if mem else L("Não consegui medir os apps no momento.", "I couldn’t measure the apps at the time."),
                "do": L("Pare apps que você não usa. Se um deles só cresce, reinicie-o e veja se há atualização.", "Stop apps you don’t use. If one of them keeps growing, restart it and check for an update."), "sure": bool(mem)}
    if k == "io":
        w = d.get("disks") or []
        return {"why": (L(f"No momento, {join(near)}.", f"At the time, {join(near)}.") if near else L(f"Quem mais lia e gravava: {join([name_of(app, t['slug']) + ' (' + size(t['v']) + '/s)' for t in w[:3]])}.", f"Reading and writing the most: {join([name_of(app, t['slug']) + ' (' + size(t['v']) + '/s)' for t in w[:3]])}.") if w else L("Não identifiquei o app.", "I couldn’t identify the app.")) + extra,
                "do": L("Durante um backup é normal. Fora dele, analise o banco de dados em Sistema: gravação excessiva do histórico é a causa mais comum.", "It’s normal during a backup. Otherwise, analyse the database in System: too much history writing is the most common cause."), "sure": bool(near or w)}
    if k in ("oom", "volt"):
        e = explain(k)
        return {"why": e["why"], "do": e["do"], "sure": True}
    if k == "thr":
        return {"why": L("O processador passou do limite de calor e baixou a velocidade para se proteger.", "The CPU went past its heat limit and slowed down to protect itself."), "do": L("Limpe a ventilação e reduza a carga. Enquanto isso acontece, tudo fica mais lento.", "Clean the ventilation and reduce the load. While this happens, everything gets slower."), "sure": True}
    if k == "crash":
        return {"why": L(f"O monitoramento parou sem aviso e o servidor ligou de novo {span(d.get('off', 0))} depois. Foi queda de energia, travamento ou alguém desligou da tomada.", f"Monitoring stopped without warning and the server came back {span(d.get('off', 0))} later. It was a power cut, a freeze or someone pulled the plug.")
                + (L(f" Antes de parar: processador em {num(d['cpu'])}%", f" Before it stopped: CPU at {num(d['cpu'])}%") + (L(f" e {num(d['temp'])} °C.", f" and {num(d['temp'])} °C.") if d.get("temp") else ".") if d.get("cpu") is not None else ""),
                "do": L("Se faltou luz, um nobreak evita que o banco de dados se corrompa. Se não faltou, veja o registro do sistema da inicialização anterior em Registros.", "If the power went out, a UPS prevents database corruption. If it didn’t, check the system log from the previous start in Logs."), "sure": False}
    simple = {
        "reboot": (("O servidor foi reiniciado normalmente.", "The server was restarted normally."), ("Nada a fazer.", "Nothing to do.")),
        "gap": (("O Assis Monitor ficou parado, mas o servidor continuou ligado.", "Assis Monitor was stopped, but the server stayed on."), ("Se não foi você nem uma atualização, veja o registro do app.", "If it wasn’t you or an update, check the app’s log.")),
        "freeze": (("Tudo ficou parado por alguns instantes. Costuma ser disco lento, memória cheia ou sobrecarga.", "Everything stopped for a moment. It’s usually a slow disk, full memory or overload."), ("Veja no gráfico o que acontecia nesse horário.", "Check the chart for what was happening at that time.")),
        "core_down": (("O Home Assistant reiniciou, travou ou estava ocupado demais para responder.", "Home Assistant restarted, froze or was too busy to respond."), ("Se você não reiniciou, veja o registro do Home Assistant nesse horário.", "If you didn’t restart it, check the Home Assistant log at that time.")),
        "net_down": (("O servidor perdeu o acesso à internet.", "The server lost internet access."), ("Aparelhos que dependem da nuvem param. Se repetir, reinicie o roteador e fale com o provedor.", "Cloud devices stop working. If it repeats, restart the router and contact your provider.")),
    }
    if k == "restart":
        who = name_of(app, d.get("slug", ""))
        return {"why": L(f"{who} foi iniciado de novo, por você, por uma atualização ou porque parou sozinho.", f"{who} was started again, by you, by an update or because it stopped by itself."), "do": L("Se repetir sem motivo, abra o registro dele.", "If it repeats for no reason, open its log."), "sure": False}
    w, do = simple.get(k, (("Não há detalhes deste acontecimento.", "There are no details for this event."), ("Se repetir, veja em Registros o que acontecia nesse horário.", "If it repeats, check Logs for what was happening at that time.")))
    return {"why": L(*w), "do": L(*do), "sure": False}


def describe(app, ev, live=False):
    c = cause(app, ev)
    unit = {"cpu": "%", "temp": " °C", "mem": "%", "io": "%"}.get(ev["kind"], "")
    title = L(*KINDS.get(ev["kind"], (ev["kind"], ev["kind"])))
    if ev["kind"] == "restart":
        title = L(f"{name_of(app, ev['data'].get('slug', ''))} reiniciou", f"{name_of(app, ev['data'].get('slug', ''))} restarted")
    return {"id": ev.get("id"), "kind": ev["kind"], "start": ev["start"], "end": ev["end"], "peak": f"{num(ev['peak'])}{unit}" if unit and ev["peak"] is not None else "", "title": title, **c,
            "tops": [{**t, "name": name_of(app, t["slug"])} for t in ev["data"].get("tops") or []], "level": 3 if ev["kind"] in ("oom", "crash", "volt", "thr") else 1 if ev["kind"] in ("reboot", "gap", "restart") else 2}


def heat(rows):
    """Relação entre uso e temperatura nas últimas 24 h: {slope, rest}. Diz se o calor vem da carga ou da refrigeração."""
    xy = [(r["cpu"], r["temp"]) for r in rows if r["cpu"] is not None and r["temp"] is not None]
    if len(xy) < 60:
        return None
    n = len(xy)
    mx, my = sum(x for x, _ in xy) / n, sum(y for _, y in xy) / n
    sxx, syy, sxy = sum((x - mx) ** 2 for x, _ in xy), sum((y - my) ** 2 for _, y in xy), sum((x - mx) * (y - my) for x, y in xy)
    if sxx / n < 9 or not syy or sxy <= 0 or sxy * sxy / (sxx * syy) < 0.25:   # sem variação ou sem relação clara, não dá para concluir
        return None
    slope = sxy / sxx
    return {"slope": slope, "rest": my + slope * (10 - mx)}


def broken(st):
    return [e for e in st.get("entries") or [] if e.get("state") in ("setup_error", "setup_retry", "migration_error", "failed_unload") and not e.get("disabled_by")]


def repairs(st):
    return [r for r in st.get("repairs") or [] if not r.get("ignored") and r.get("domain") != "hassio"]


def advise(app, e, where, dom, custom):
    """Erro fora da base de conhecimento: a orientação sai do que se sabe da origem, da frequência e das atualizações."""
    st, n = app["state"], e["day"]
    core, bad = e["source"] == "core", next((x for x in broken(st) if dom and x["domain"] == dom), None)
    addon = next((a for a in st.get("addons") or [] if a["slug"] == e["source"]), None)
    title = L(f"{'Erro' if e['level'] >= 3 else 'Aviso'} de {where}", e["text"][:90])
    if core and dom:
        why = L(f"A integração {where} registrou uma falha que não reconheço.", f"The {where} integration logged a failure I don’t recognize.")
    elif core:
        why = L("O próprio Home Assistant registrou uma falha que não reconheço.", "Home Assistant itself logged a failure I don’t recognize.")
    else:
        why = L(f"O app {where} registrou uma falha que não reconheço.", f"The {where} app logged a failure I don’t recognize.")
    why += " " + (L(f"Aconteceu {n} vezes em 24 horas, então não é passageira.", f"It happened {n} times in 24 hours, so it isn’t passing.") if n >= 20 else L(f"Aconteceu {n} vezes em 24 horas.", f"It happened {n} times in 24 hours.") if n > 1 else L("Aconteceu uma vez, o que costuma ser passageiro.", "It happened once, which is usually passing."))
    if bad:
        do = L(f"A integração {where} não está funcionando agora: recarregue-a em Configurações → Dispositivos e serviços e confira se o aparelho está ligado.", f"The {where} integration isn’t working now: reload it in Settings → Devices & services and check that the device is on.")
    elif addon and addon.get("update_available"):
        do = L(f"Há versão nova de {where} ({addon['version_latest']}). Atualize e veja se para.", f"There is a new version of {where} ({addon['version_latest']}). Update it and see if this stops.")
    elif n < 5:
        do = L("Se tudo funciona, não precisa fazer nada, e você pode ocultar.", "If everything works, there is nothing to do, and you can hide it.")
    elif core and custom:
        do = L("Veja em Atualizações se há versão nova dela. Se já estiver em dia, avise o autor na página do projeto: o conserto depende dele.", "Check Updates for a new version of it. If it’s up to date, tell the author on the project’s page: the fix is up to them.")
    elif core:
        do = L("Reinicie o aparelho e recarregue a integração. Se continuar, use Procurar no GitHub para ver se outras pessoas têm o mesmo erro.", "Restart the device and reload the integration. If it persists, use Search on GitHub to see if others have the same error.") if dom else L("Reinicie o Home Assistant. Se continuar, use Procurar no GitHub para ver se outras pessoas têm o mesmo erro.", "Restart Home Assistant. If it persists, use Search on GitHub to see if others have the same error.")
    else:
        do = L(f"Reinicie {where} em Apps. Se continuar, abra o registro dele e veja as linhas logo antes desta.", f"Restart {where} in Apps. If it persists, open its log and read the lines just before this one.")
    return {"title": title, "why": why, "do": do}


def error_view(app, e):
    from atualizacoes import domain_of, is_custom
    key, dom, custom = match(e["module"], e["text"], e["detail"] or ""), domain_of(e), is_custom(e)
    where = name_of(app, e["source"])
    if e["source"] == "core":
        where = dom.replace("_", " ") if dom else "Home Assistant"
    x = explain(key) or advise(app, e, where, dom, custom)
    q = " ".join(w for w in e["text"].split() if w.isascii() and w.isalpha())[:80]
    search = None
    if e["source"] == "core":
        search = f"https://github.com/home-assistant/core/issues?q=is%3Aissue+{dom or ''}+" if not custom else None
    tr = app["translator"]
    pt = tr.get(e["text"]) if tr.mode() != "off" else None
    return {"sig": e["sig"], "source": e["source"], "where": where, "level": 3 if e["level"] >= 3 else 2, "serious": key in SERIOUS, "text": e["text"], "pt": pt, "detail": e["detail"], "module": e["module"], "count": e["count"], "day": e["day"], "first": e["first"], "last": e["last"],
            "title": x["title"], "known": bool(key), "why": x["why"], "do": x["do"], "search": search and search + "+".join(q.split()[:6]), "custom": custom}


def finding(id, level, area, title, why, do, actions=(), when=None):
    return {"id": id, "level": level, "area": area, "title": title, "why": why, "do": do, "actions": list(actions), "when": when}


GO = lambda page, pt, en, **k: {"go": page, "t": L(pt, en), **k}
DO = lambda do, id, pt, en, **k: {"do": do, "id": id, "t": L(pt, en), **k}
ISSUES = {   # avisos do próprio Supervisor
    "no_current_backup": ("Não há backup recente", "No recent backup"), "free_space": ("Pouco espaço livre", "Low free space"), "reboot_required": ("O servidor precisa reiniciar", "The server needs a restart"),
    "corrupt_docker": ("Imagem de app corrompida", "Corrupt app image"), "corrupt_repository": ("Repositório de apps corrompido", "Corrupt app repository"), "corrupt_filesystem": ("Sistema de arquivos corrompido", "Corrupt file system"),
    "disk_lifetime": ("O disco está no fim da vida útil", "The disk is near the end of its life"), "dns_server_failed": ("O servidor DNS falhou", "The DNS server failed"), "dns_server_ipv6_error": ("O DNS falha em IPv6", "DNS fails over IPv6"),
    "ipv4_connection_problem": ("Problema na conexão IPv4", "IPv4 connection problem"), "missing_image": ("Falta a imagem de um app", "An app image is missing"), "mount_failed": ("Uma pasta de rede não conectou", "A network folder didn’t connect"),
    "multiple_data_disks": ("Há mais de um disco de dados", "There is more than one data disk"), "ntp_sync_failed": ("A hora não sincroniza", "Time isn’t syncing"), "pwned": ("Uma senha usada em um app já vazou na internet", "A password used in an app has leaked online"),
    "security": ("Aviso de segurança", "Security warning"), "update_failed": ("Uma atualização falhou", "An update failed"), "update_rollback": ("Uma atualização foi desfeita", "An update was rolled back"), "boot_fail": ("Um app não iniciou com o servidor", "An app didn’t start with the server"),
    "docker_ratelimit": ("O Docker limitou os downloads", "Docker is limiting downloads"), "watchdog_restart_failed": ("Um app parou e não voltou", "An app stopped and didn’t come back"), "systemd_unit_failed": ("Um serviço do sistema falhou", "A system service failed"),
    "app_port_conflict": ("Dois apps disputam a mesma porta", "Two apps want the same port"), "device_access_missing": ("Um app perdeu acesso a um aparelho", "An app lost access to a device"), "detached_addon_missing": ("Um app saiu do repositório", "An app left its repository"),
    "detached_addon_removed": ("Um app foi descontinuado", "An app was discontinued"), "deprecated_addon": ("Um app está obsoleto", "An app is deprecated"), "deprecated_arch_addon": ("Um app não terá mais versão para este equipamento", "An app will no longer support this machine"),
}
ISSUES |= {
    "deprecated_app": ISSUES["deprecated_addon"], "deprecated_arch_app": ISSUES["deprecated_arch_addon"], "detached_app_missing": ISSUES["detached_addon_missing"], "detached_app_removed": ISSUES["detached_addon_removed"],
    "deprecated_tcp_api_request": ("Um app acessa o Home Assistant de um jeito antigo", "An app accesses Home Assistant in an old way"), "disabled_data_disk": ("Um disco de dados está desativado", "A data disk is disabled"), "dns_loop": ("O DNS aponta para ele mesmo", "DNS points to itself"),
    "duplicate_os_installation": ("Há dois sistemas instalados", "Two systems are installed"), "docker_config": ("Um app precisa ser recriado", "An app needs to be rebuilt"), "fatal_error": ("Falha grave no Supervisor", "Serious Supervisor failure"), "rpi_firmware_update_blocked": ("A atualização de firmware da placa está bloqueada", "The board’s firmware update is blocked"),
}
ISSUE_DO = {   # o que fazer quando o Supervisor não oferece um botão
    "free_space": ("Apague backups antigos e apps que não usa.", "Delete old backups and apps you don’t use."), "reboot_required": ("Reinicie o servidor quando puder.", "Restart the server when you can."), "corrupt_docker": ("Reinstale o app citado.", "Reinstall the app named."),
    "corrupt_repository": ("Remova o repositório da loja de apps e adicione de novo.", "Remove the repository from the app store and add it again."), "corrupt_filesystem": ("Faça um backup agora, guarde fora do servidor e troque o disco se o aviso voltar.", "Make a backup now, keep it off the server and replace the disk if the warning returns."),
    "disk_lifetime": ("Faça um backup fora do servidor e programe a troca do disco.", "Make a backup off the server and plan to replace the disk."), "dns_server_failed": ("Troque o DNS em Configurações → Sistema → Rede, por exemplo para 1.1.1.1.", "Change the DNS in Settings → System → Network, for example to 1.1.1.1."),
    "dns_server_ipv6_error": ("Se a sua internet não usa IPv6, desative-o em Configurações → Sistema → Rede.", "If your internet doesn’t use IPv6, turn it off in Settings → System → Network."), "ipv4_connection_problem": ("Confira o roteador e as opções de IPv4 em Configurações → Sistema → Rede.", "Check the router and the IPv4 options in Settings → System → Network."),
    "missing_image": ("Reinstale o app citado.", "Reinstall the app named."), "mount_failed": ("Confira se o NAS ou computador está ligado e se a senha dele mudou.", "Check that the NAS or computer is on and whether its password changed."), "ntp_sync_failed": ("Confira a internet e o servidor de hora na rede.", "Check the internet and the network’s time server."),
    "pwned": ("Troque a senha nas opções do app citado.", "Change the password in the options of the app named."), "update_failed": ("Veja o registro do Supervisor e tente de novo.", "Check the Supervisor log and try again."), "update_rollback": ("A versão nova não iniciou. Espere a próxima.", "The new version didn’t start. Wait for the next one."),
    "boot_fail": ("Abra o registro do app citado e inicie-o de novo.", "Open the log of the app named and start it again."), "watchdog_restart_failed": ("Abra o registro do app citado e inicie-o de novo.", "Open the log of the app named and start it again."), "docker_ratelimit": ("Espere algumas horas e tente de novo.", "Wait a few hours and try again."),
    "app_port_conflict": ("Mude a porta de um dos dois na aba Configuração.", "Change the port of one of them in the Configuration tab."), "device_access_missing": ("Confira se o aparelho USB está conectado e reinicie o app.", "Check that the USB device is connected and restart the app."),
    "detached_addon_missing": ("Adicione de novo o repositório dele ou procure um substituto.", "Add its repository again or look for a replacement."), "detached_addon_removed": ("Procure um substituto e desinstale-o.", "Look for a replacement and uninstall it."),
    "deprecated_addon": ("Procure um substituto: ele não receberá mais correções.", "Look for a replacement: it won’t get any more fixes."), "deprecated_arch_addon": ("Planeje trocar de app ou de equipamento.", "Plan to change the app or the machine."),
}
ISSUE_DO |= {n: ISSUE_DO[o] for n, o in (("deprecated_app", "deprecated_addon"), ("deprecated_arch_app", "deprecated_arch_addon"), ("detached_app_missing", "detached_addon_missing"), ("detached_app_removed", "detached_addon_removed"))}
REASONS = {   # por que o Supervisor se diz com defeito ou fora do padrão
    "data_filesystem_check_error": ("erro no disco de dados", "data disk error"), "os_filesystem_check_error": ("erro no disco do sistema", "system disk error"), "oserror_bad_message": ("arquivos corrompidos no disco", "corrupt files on disk"), "docker": ("o Docker não funciona direito", "Docker isn’t working properly"),
    "docker_gateway_unprotected": ("a rede interna dos apps está sem proteção", "the apps’ internal network is unprotected"), "duplicate_os_installation": ("há dois sistemas instalados", "two systems are installed"), "privileged": ("o Supervisor está sem as permissões necessárias", "the Supervisor lacks the permissions it needs"),
    "setup": ("o Supervisor não terminou de iniciar", "the Supervisor didn’t finish starting"), "supervisor": ("a atualização do Supervisor falhou", "the Supervisor update failed"), "untrusted": ("há um programa não reconhecido no sistema", "there is unrecognized software on the system"),
    "apparmor": ("a proteção AppArmor está desligada", "AppArmor protection is off"), "cgroup_version": ("versão de controle de recursos (cgroup) incompatível", "incompatible cgroup version"), "connectivity_check": ("o teste de internet está desligado", "the internet check is off"), "content_trust": ("a verificação de origem está desligada", "content trust is off"), "custom_update_source": ("as atualizações vêm de outra origem", "updates come from another source"),
    "dbus": ("a comunicação interna do sistema (D-Bus) falhou", "the system’s internal communication (D-Bus) failed"), "dns_server": ("o DNS interno foi trocado", "the internal DNS was replaced"), "docker_configuration": ("configuração do Docker fora do padrão", "non-standard Docker configuration"), "docker_version": ("versão do Docker incompatível", "incompatible Docker version"),
    "home_assistant_core_custom_image": ("o Home Assistant usa uma imagem modificada", "Home Assistant uses a modified image"), "home_assistant_core_version": ("versão do Home Assistant antiga demais", "Home Assistant version too old"), "job_conditions": ("proteções do Supervisor foram desligadas", "Supervisor safeguards were turned off"), "lxc": ("o sistema roda dentro de LXC", "the system runs inside LXC"),
    "network_manager": ("o NetworkManager não está disponível", "NetworkManager isn’t available"), "os": ("sistema operacional não suportado", "unsupported operating system"), "os_agent": ("falta o OS Agent", "OS Agent is missing"), "os_version": ("versão do sistema antiga demais", "system version too old"), "restart_policy": ("um contêiner reinicia fora das regras", "a container restarts outside the rules"),
    "software": ("há outros programas instalados no servidor", "other software is installed on the server"), "source_mods": ("o código do Supervisor foi modificado", "the Supervisor code was modified"), "supervisor_version": ("versão do Supervisor antiga demais", "Supervisor version too old"), "systemd": ("o systemd não está disponível", "systemd isn’t available"),
    "systemd_journal": ("o registro do sistema não está disponível", "the system journal isn’t available"), "systemd_resolved": ("o serviço de nomes do sistema não está disponível", "the system’s name service isn’t available"), "virtualization_image": ("a imagem não é a de máquina virtual", "the image isn’t the virtual machine one"), "system_architecture": ("este tipo de equipamento não é mais suportado", "this type of machine is no longer supported"),
}
reason = lambda k: L(*REASONS[k]) if k in REASONS else str(k).replace("_", " ")
SUGGEST = {
    "adopt_data_disk": ("Usar este disco", "Use this disk"), "rename_data_disk": ("Renomear o disco", "Rename the disk"), "move_local_data": ("Mover os dados", "Move the data"), "registry_login": ("Entrar no registro de imagens", "Sign in to the image registry"),
    "clear_full_backup": ("Apagar backups antigos", "Delete old backups"), "create_full_backup": ("Criar backup completo", "Create full backup"), "execute_reboot": ("Reiniciar o servidor", "Restart the server"), "execute_rebuild": ("Refazer", "Rebuild"),
    "execute_reload": ("Recarregar", "Reload"), "execute_remove": ("Remover", "Remove"), "execute_repair": ("Reparar", "Repair"), "execute_reset": ("Restaurar", "Reset"), "execute_restart": ("Reiniciar", "Restart"), "execute_start": ("Iniciar", "Start"),
    "execute_stop": ("Parar", "Stop"), "execute_update": ("Atualizar", "Update"), "enable_ntp": ("Ativar o ajuste de hora", "Turn on time sync"), "disable_boot": ("Não iniciar com o servidor", "Don’t start on boot"), "clear_port_config": ("Limpar a porta", "Clear the port"),
}


def unsettled(b):
    """Backup em andamento na última leitura, ou começado há pouco: ainda não dá para dizer se falhou."""
    return bool(b) and (b.get("state") not in (None, "idle") or bool(b.get("tried")) and b["tried"] > (b.get("done") or 0) and b["at"] - b["tried"] < 900)


def findings(app):
    """Tudo o que merece atenção agora, do mais grave ao mais leve."""
    st, s, now, lim, out = app["state"], app["store"], time.time(), limits(app), []
    add = lambda *a, **k: out.append(finding(*a, **k))
    row, host, sup = app["live"] or {}, st.get("host") or {}, st.get("supervisor") or {}
    day, hour = app["day"], app["hour"]
    label = lambda slug: name_of(app, slug)
    ev = [e for e in s.events(now - 7 * 86400, limit=400)]
    recent = lambda k, t: [e for e in ev if e["kind"] == k and e["start"] > now - t]

    # ---------- agora ----------
    for k, e in app["watch"].open.items():
        d = describe(app, {**e, "end": None, "data": {**(e.get("data") or {}), "row": e["row"]}})
        crit = k == "temp" and e["peak"] >= lim["temp_crit"]
        add("now_" + k, 3 if crit or k == "mem" else 2, "now", L(f"{d['title']} agora: {d['peak']}", f"{d['title']} now: {d['peak']}"), d["why"], d["do"], [GO("perf", "Ver no gráfico", "View in chart")], when=e["start"])
    if app["down"].get("core") and now - app["down"]["core"] > 180:
        add("core_down", 3, "now", L("O Home Assistant não está respondendo", "Home Assistant isn’t responding"), L(f"Sem resposta há {span(now - app['down']['core'])}.", f"No response for {span(now - app['down']['core'])}."),
            L("Veja o registro. Se não voltar em alguns minutos, reinicie o Home Assistant.", "Check the log. If it doesn’t return in a few minutes, restart Home Assistant."), [GO("logs", "Ver registro", "View log", src="core"), DO("core_restart", "", "Reiniciar o Home Assistant", "Restart Home Assistant")])
    if app["down"].get("net"):
        add("net_down", 2, "now", L("O servidor está sem internet", "The server has no internet"), L(f"Desde {span(now - app['down']['net'])} atrás.", f"For {span(now - app['down']['net'])}."), L("Confira o roteador e o cabo de rede.", "Check the router and the network cable."))

    # ---------- capacidade ----------
    disk = row.get("disk")
    if disk is not None and disk >= lim["disk"]:
        add("disk", 3 if disk >= 93 else 2, "disk", L(f"Disco com {num(disk)}% ocupado", f"Disk {num(disk)}% full"), L(f"Restam {size(row['disk_free'])}. Se encher, o histórico para de ser gravado e os backups falham.", f"{size(row['disk_free'])} left. If it fills up, history stops being saved and backups fail."),
            L("Veja o que ocupa espaço, apague backups antigos e apps que não usa.", "See what uses space, and delete old backups and apps you don’t use."), [GO("system", "Ver o que ocupa", "See what uses space"), GO("backups", "Backups", "Backups")])
    elif app.get("full_in") and app["full_in"] < 45:
        add("disk_trend", 2, "disk", L(f"O disco deve encher em {span(app['full_in'] * 86400)}", f"The disk should fill up in {span(app['full_in'] * 86400)}"), L("Calculado pelo crescimento dos últimos dias.", "Based on growth over the last few days."), L("Descubra o que está crescendo antes que falte espaço.", "Find out what is growing before space runs out."), [GO("system", "Ver o que ocupa", "See what uses space")])
    life = host.get("disk_life_time")
    if life and life >= 80:
        add("disk_life", 3 if life >= 95 else 2, "disk", L(f"O disco já gastou {num(life)}% da vida útil", f"The disk has used {num(life)}% of its lifetime"), L("Informado pelo próprio disco.", "Reported by the disk itself."), L("Mantenha backup fora do servidor e planeje a troca do disco.", "Keep a backup off the server and plan to replace the disk."), [GO("backups", "Backups", "Backups")])
    if hour["n"] and (hour["mem"] or 0) >= lim["mem"] and "mem" not in app["watch"].open:
        add("mem", 2, "mem", L(f"Memória em {num(hour['mem'])}% na última hora", f"Memory at {num(hour['mem'])}% over the last hour"), L("Com pouca folga, qualquer tarefa extra deixa tudo lento.", "With so little room, any extra task slows everything down."), L("Pare apps que não usa. Veja quem mais ocupa em Desempenho.", "Stop apps you don’t use. See the biggest ones in Performance."), [GO("perf", "Ver quem usa mais", "See the biggest users")])
    if hour["n"] and (hour["swap"] or 0) >= 60 and (hour["mem"] or 0) >= 75:
        add("swap", 2, "mem", L("O servidor está usando o disco como memória", "The server is using the disk as memory"), L("Isso é muito mais lento que a memória e desgasta o disco.", "This is much slower than memory and wears out the disk."), L("Libere memória ou aumente a do equipamento.", "Free up memory or add more to the machine."), [GO("perf", "Ver quem usa mais", "See the biggest users")])
    big = app["top_day"]
    if day["n"] >= 360 and (day["cpu"] or 0) >= 50:
        names = join([f"{label(a['slug'])} {num(a['cpu'])}%" for a in big[:3] if a["cpu"] >= 1])
        tip = about(big[0]["slug"]) if big else None
        add("cpu_day", 3 if day["cpu"] >= 80 else 2, "cpu", L(f"O processador trabalha demais: média de {num(day['cpu'])}% em 24 horas", f"The CPU works too hard: {num(day['cpu'])}% average over 24 hours"),
            (L(f"Um servidor residencial costuma ficar abaixo de 30%. Quem mais usa: {names}. ", f"A home server is usually below 30%. Biggest users: {names}. ") if names else "") + (tip["why"] if tip else ""),
            tip["do"] if tip else L("Pare o que você não usa e procure atualização dos apps que mais pesam.", "Stop what you don’t use and look for updates to the heaviest apps."), [GO("perf", "Ver consumo por app", "See usage per app"), *([GO("system", "Analisar o banco", "Analyse database")] if big and big[0]["slug"] == "core" else [])])
    if day["n"] >= 360 and day["temp"] and day["temp"] >= lim["temp"] - 10:
        h = app["heat"]
        if h and h["rest"] >= lim["temp"] - 15:
            why, do = L(f"Mesmo quase parado ele ficaria perto de {num(h['rest'])} °C: a refrigeração não dá conta.", f"Even almost idle it would be near {num(h['rest'])} °C: the cooling can’t cope."), L("Limpe a poeira, confira a ventoinha, troque a pasta térmica e deixe espaço em volta do equipamento.", "Clean the dust, check the fan, replace the thermal paste and leave room around the machine.")
        elif h:
            why, do = L(f"O calor acompanha o processamento: cada 10% de uso acrescenta cerca de {num(h['slope'] * 10)} °C. Com 10% de uso ele ficaria perto de {num(h['rest'])} °C.", f"Heat follows the load: every 10% of use adds about {num(h['slope'] * 10)} °C. At 10% use it would be near {num(h['rest'])} °C."), L("Reduzir a carga é o que mais resolve. Limpar a ventilação ajuda.", "Reducing the load helps the most. Cleaning the ventilation also helps.")
        else:
            why, do = L("Ainda não há variação suficiente para dizer se vem da carga ou da refrigeração.", "There isn’t enough variation yet to tell if it comes from load or cooling."), L("Confira poeira, ventoinha e espaço em volta do equipamento.", "Check for dust, the fan and space around the machine.")
        add("temp_day", 3 if day["temp"] >= lim["temp"] else 2, "temp", L(f"Temperatura alta: média de {num(day['temp'])} °C e pico de {num(day['tempx'])} °C em 24 horas", f"High temperature: {num(day['temp'])} °C average and {num(day['tempx'])} °C peak over 24 hours"), why, do, [GO("perf", "Ver gráficos", "View charts")])
    for k, pt, en in (("volt", "A energia do servidor está insuficiente", "The server isn’t getting enough power"), ("oom", "Faltou memória nas últimas 24 horas", "Memory ran out in the last 24 hours"), ("thr", "O processador reduziu a velocidade por calor", "The CPU slowed down because of heat")):
        if e := recent(k, 86400):
            c = cause(app, e[0])
            add(k, 3, "hw", L(pt, en), c["why"], c["do"], [GO("problems", "Ver eventos", "View events")], when=e[0]["start"])
    if e := recent("crash", 7 * 86400):
        c = cause(app, e[0])
        add("crash", 3 if len(e) > 1 or e[0]["start"] > now - 86400 else 2, "hw", L("O servidor desligou sem encerrar", "The server went down without shutting down") + (L(f" ({len(e)} vezes em 7 dias)", f" ({len(e)} times in 7 days)") if len(e) > 1 else ""), c["why"], c["do"], [GO("logs", "Ver registro anterior", "View previous log", src="host", boot=-1)], when=e[0]["start"])

    # ---------- apps ----------
    addons = st.get("addons") or []
    for a in addons:
        if a.get("state") == "error":
            add("app_error_" + a["slug"], 3, "apps", L(f"{a['name']} está com erro", f"{a['name']} has an error"), L("O app parou sozinho ou não conseguiu iniciar.", "The app stopped by itself or couldn’t start."), L("Leia o fim do registro dele e inicie de novo.", "Read the end of its log and start it again."), [GO("logs", "Ver registro", "View log", src=a["slug"]), DO("app_start", a["slug"], "Iniciar", "Start")])
        elif a.get("state") == "stopped" and (st.get("deep") or {}).get(a["slug"], {}).get("boot") == "auto":
            add("app_off_" + a["slug"], 2, "apps", L(f"{a['name']} está parado", f"{a['name']} is stopped"), L("Ele deveria iniciar com o servidor.", "It should start with the server."), L("Inicie de novo ou desligue o início automático se não usa mais.", "Start it again, or turn off start on boot if you no longer use it."), [DO("app_start", a["slug"], "Iniciar", "Start"), GO("logs", "Ver registro", "View log", src=a["slug"])])
    loops = {}
    for e in recent("restart", 6 * 3600):
        loops[e["data"].get("slug")] = loops.get(e["data"].get("slug"), 0) + 1
    for slug, n in loops.items():
        if n >= 3:
            add("loop_" + str(slug), 3, "apps", L(f"{label(slug)} reiniciou {n} vezes em 6 horas", f"{label(slug)} restarted {n} times in 6 hours"), L("Ele não consegue se manter em funcionamento.", "It can’t stay up."), L("Leia o fim do registro e procure atualização.", "Read the end of its log and look for an update."), [GO("logs", "Ver registro", "View log", src=slug)])
    for g in app["growing"]:
        add("leak_" + g["slug"], 2, "apps", L(f"A memória de {label(g['slug'])} não para de crescer", f"{label(g['slug'])} memory keeps growing"), L(f"Passou de {size(g['old'])} para {size(g['new'])} em dois dias.", f"It went from {size(g['old'])} to {size(g['new'])} in two days."), L("Reiniciar resolve por um tempo. A solução costuma vir em uma atualização.", "A restart helps for a while. The real fix usually comes in an update."), [GO("apps", "Abrir Apps", "Open Apps"), GO("updates", "Ver atualizações", "View updates")])
    chat = [(k, v) for k, v in app["chatty"].items() if v > now - 3600]
    if chat:
        n = join([label(k) for k, _ in chat[:4]])
        add("chatty", 1, "apps", L(f"Registro em excesso: {n}", f"Too much logging: {n}"), L("Escrever sem parar no registro gasta processador e disco.", "Writing to the log non-stop uses CPU and disk."), L("Nas opções do app, mude o nível de registro para aviso (warning).", "In the app’s options, change the log level to warning."), [GO("logs", "Ver registro", "View log", src=chat[0][0])])

    # ---------- Supervisor ----------
    res = st.get("resolution") or {}
    sugg = res.get("suggestions") or []
    skip = {"free_space"} if disk is not None and disk >= lim["disk"] else set()
    for i in res.get("issues") or []:
        k, ref = i.get("type"), i.get("reference")
        if k in skip or k == "no_current_backup":
            continue
        mine = [x for x in sugg if x.get("context") == i.get("context") and x.get("reference") == ref]
        add("sup_" + str(i.get("uuid")), 3 if k in ("corrupt_filesystem", "disk_lifetime", "pwned", "security") else 2, "system", (L(*ISSUES[k]) if k in ISSUES else L("Aviso do Supervisor: ", "Supervisor warning: ") + str(k).replace("_", " ")) + (f": {label(ref)}" if ref else ""),
            L("Encontrado pela verificação do próprio Home Assistant.", "Found by Home Assistant’s own check."), L("Use o botão abaixo para aplicar a correção sugerida.", "Use the button below to apply the suggested fix.") if mine else L(*ISSUE_DO[k]) if k in ISSUE_DO else L("Abra Configurações → Sistema → Reparos no Home Assistant.", "Open Settings → System → Repairs in Home Assistant."),
            [DO("suggestion", x["uuid"], *SUGGEST.get(x["type"], (x["type"].replace("_", " "),) * 2), danger=x["type"] in ("execute_reboot", "clear_full_backup", "execute_remove", "execute_reset")) for x in mine[:3]])
    if res.get("unhealthy"):
        add("unhealthy", 3, "system", L("O Supervisor se declara com defeito", "The Supervisor says it’s unhealthy"), L(f"Motivo: {join(map(reason, res['unhealthy']))}. Enquanto isso, ele recusa atualizações e instalações.", f"Reason: {join(map(reason, res['unhealthy']))}. Meanwhile, it refuses updates and installs."), L("Reinicie o servidor. Se continuar, consulte a página de ajuda.", "Restart the server. If it persists, see the help page."), [{"url": "https://www.home-assistant.io/more-info/unhealthy/" + res["unhealthy"][0], "t": L("Ajuda", "Help")}])
    if res.get("unsupported"):
        add("unsupported", 1, "system", L("Instalação fora do padrão suportado", "Installation outside the supported standard"), L(f"Motivo: {join(map(reason, res['unsupported']))}.", f"Reason: {join(map(reason, res['unsupported']))}."), L("Funciona, mas sem garantia da equipe do Home Assistant.", "It works, but with no guarantee from the Home Assistant team."), [{"url": "https://www.home-assistant.io/more-info/unsupported/" + res["unsupported"][0], "t": L("Ajuda", "Help")}])
    if host.get("dt_synchronized") is False:
        add("ntp", 2, "system", L("A hora do servidor não está sincronizada", "The server’s time isn’t synced"), L("Hora errada atrapalha automações, certificados e logins.", "The wrong time breaks automations, certificates and logins."), L("Confira a internet e o servidor de hora em Configurações → Sistema → Rede.", "Check the internet and the time server in Settings → System → Network."))
    if sup.get("healthy") is False and not res.get("unhealthy"):
        add("unhealthy", 3, "system", L("O Supervisor se declara com defeito", "The Supervisor says it’s unhealthy"), L("Ele não informou o motivo. Enquanto isso, pode recusar atualizações e instalações.", "It didn’t give a reason. Meanwhile, it may refuse updates and installs."), L("Reinicie o servidor e veja o registro do Supervisor.", "Restart the server and check the Supervisor log."), [GO("logs", "Ver registro", "View log", src="supervisor")])

    # ---------- backup ----------
    b = st.get("backup")
    if b:
        good, act = [x for x in b["items"] if x["complete"]], [DO("backup", "", "Fazer backup agora", "Back up now"), GO("backups", "Abrir Backups", "Open Backups")]
        last = max((x["at"] for x in good), default=None)
        if not last:
            add("backup_none", 3, "backup", L("Não há nenhum backup", "There is no backup"), L("Se o disco falhar, você perde toda a configuração.", "If the disk fails, you lose your whole setup."), L("Faça um agora e ative o backup automático no Home Assistant.", "Make one now and turn on automatic backups in Home Assistant."), act)
        elif now - last > 8 * 86400:
            add("backup_old", 3 if now - last > 30 * 86400 else 2, "backup", L(f"O último backup foi há {span(now - last)}", f"The last backup was {span(now - last)} ago"), L("O que mudou depois dele se perde em caso de falha.", "Anything changed since then is lost if something fails."), L("Faça um agora e confira o agendamento.", "Make one now and check the schedule."), act)
        if not unsettled(b) and b["tried"] and b["tried"] > (b["done"] or 0) + 6 * 3600 and now - b["tried"] < 10 * 86400:
            add("backup_failed", 3, "backup", L("O último backup automático falhou", "The last automatic backup failed"), L("Falta de espaço ou falha no envio para a nuvem são as causas comuns.", "Lack of space or a failed cloud upload are the common causes."), L("Veja o registro do Supervisor e tente de novo.", "Check the Supervisor log and try again."), [*act, GO("logs", "Ver registro", "View log", src="supervisor")])
        if last and not any(x["remote"] for x in good):
            add("backup_local", 2, "backup", L("Os backups ficam só no próprio servidor", "Backups are only on the server itself"), L("Se o disco falhar ou o equipamento for roubado, os backups vão junto.", "If the disk fails or the machine is stolen, the backups go with it."), L("Adicione um segundo destino, como Google Drive, NAS ou Home Assistant Cloud.", "Add a second destination, such as Google Drive, a NAS or Home Assistant Cloud."), [GO("backups", "Abrir Backups", "Open Backups")])
        if b["errors"]:
            add("backup_agent", 2, "backup", L("Um destino de backup não responde", "A backup destination isn’t responding"), L("O destino recusou a conexão ou está fora do ar. Mensagem: ", "The destination refused the connection or is down. Message: ") + join(b["errors"][:3]), L("Entre de novo na conta em Configurações → Dispositivos e serviços.", "Sign in again in Settings → Devices & services."), [GO("backups", "Abrir Backups", "Open Backups")])
        if not b["next"] and last:
            add("backup_plan", 2, "backup", L("O backup automático está desligado", "Automatic backup is off"), L("Você depende de lembrar de fazer.", "You depend on remembering to do it."), L("Ative em Configurações → Sistema → Backups.", "Turn it on in Settings → System → Backups."), [GO("backups", "Abrir Backups", "Open Backups")])

    # ---------- Home Assistant ----------
    for e in broken(st)[:8]:
        raw = (e.get("reason") or "")[:300]
        x = explain(match("", raw)) if raw else None
        said = official(st, "exceptions", e.get("error_reason_translation_domain") or e["domain"], e.get("error_reason_translation_key"), "message", e.get("error_reason_translation_placeholders")) if e.get("error_reason_translation_key") else None
        said = plain(said, 300) if said else app["translator"].show(raw)
        why = (x["why"] if x else L("O Home Assistant não conseguiu iniciá-la.", "Home Assistant couldn’t start it.")) + (L(f" Mensagem: “{said}”", f" Message: “{said}”") if said else "")
        do = {"migration_error": L("A configuração dela é de outra versão. Atualize a integração ou remova e adicione de novo.", "Its settings are from another version. Update the integration, or remove and add it again.")}.get(e["state"]) or (x["do"] if x else L("Confira se o aparelho está ligado e na rede. Depois, recarregue a integração.", "Check that the device is on and connected. Then reload the integration."))
        add("entry_" + e["entry_id"], 2, "ha", L(f"A integração {e['title'] or e['domain']} não está funcionando", f"The {e['title'] or e['domain']} integration isn’t working"), why, do,
            [DO("reload_entry", e["entry_id"], "Recarregar", "Reload"), {"url": f"https://my.home-assistant.io/redirect/integration/?domain={e['domain']}", "t": L("Abrir integração", "Open integration")}])
    more, link = [], {"url": "https://my.home-assistant.io/redirect/repairs/", "t": L("Abrir reparos", "Open repairs")}
    for r in repairs(st):
        key, holes, who = r.get("translation_key") or r["issue_id"], r.get("translation_placeholders"), str(r.get("issue_domain") or r["domain"]).replace("_", " ")
        title = official(st, "issues", r["domain"], key, "title", holes)
        if not title or len(more) + sum(f["id"].startswith("repair_") for f in out) >= 8:
            more.append((r, who))
            continue
        text = official(st, "issues", r["domain"], key, "description", holes) or next((t for step in ("confirm", "init") if (t := official(st, "issues", r["domain"], key, f"fix_flow.step.{step}.description", holes))), None)
        add(f"repair_{r['domain']}_{r['issue_id']}", 3 if r.get("severity") == "critical" else 2, "ha", plain(title, 140), plain(text) if text else L(f"Aviso de {who}, na página de reparos do Home Assistant.", f"Notice from {who}, on the Home Assistant repairs page."),
            L("Abra os reparos e use o botão de correção deste item.", "Open repairs and use this item’s fix button.") if r.get("is_fixable") else L("Siga o que o texto pede. Depois de resolvido, o aviso some sozinho.", "Follow what the text asks. Once solved, the notice goes away by itself."), [link])
    if more:
        n = len(more)
        add("repairs", 3 if any(r.get("severity") == "critical" for r, _ in more) else 2, "ha", L(f"O Home Assistant tem {'mais ' if n < len(repairs(st)) else ''}{n} {'reparo pendente' if n == 1 else 'reparos pendentes'}", f"Home Assistant has {n} {'more ' if n < len(repairs(st)) else ''}pending {'repair' if n == 1 else 'repairs'}"), L("De: ", "From: ") + join(sorted({w for _, w in more})[:6]) + ".", L("Abra a página de reparos: cada item explica o que fazer.", "Open the repairs page: each item explains what to do."), [link])
    rec = st.get("recorder") or {}
    if rec and rec.get("recording") is False and not rec.get("migration_in_progress"):
        add("rec_off", 3, "ha", L("O histórico não está sendo gravado", "History isn’t being saved"), L("O gravador do Home Assistant parou.", "Home Assistant’s recorder stopped."), L("Veja se há erro de banco em Problemas e reinicie o Home Assistant.", "Look for database errors in Problems and restart Home Assistant."), [GO("problems", "Ver problemas", "View problems"), DO("core_restart", "", "Reiniciar o Home Assistant", "Restart Home Assistant")])
    elif (rec.get("backlog") or 0) > 3000:
        add("rec_slow", 2, "ha", L("O histórico está atrasado", "History is falling behind"), L(f"{rec['backlog']} mudanças esperam para ser gravadas.", f"{rec['backlog']} changes are waiting to be saved."), L("Analise o banco e tire do histórico o que muda sem parar.", "Analyse the database and leave out of history what changes non-stop."), [GO("system", "Analisar o banco", "Analyse database")])
    dbs = st.get("db_size") or 0
    if dbs > 4e9:
        add("db_big", 2, "ha", L(f"O banco do histórico tem {size(dbs)}", f"The history database is {size(dbs)}"), L("Um banco grande deixa gráficos lentos e backups demorados.", "A big database makes charts slow and backups long."), L("Analise o banco para ver o que mais grava e guarde menos dias.", "Analyse the database to see what writes the most and keep fewer days."), [GO("system", "Analisar o banco", "Analyse database")])

    # ---------- erros e atualizações ----------
    errs = [error_view(app, e) for e in s.errors(now - 86400)]
    for e in [e for e in errs if e["serious"]][:4]:
        add("err_" + e["sig"], 3, "errors", f"{e['title']}: {e['where']}" if e["source"] != "host" else e["title"], e["why"], e["do"], [GO("problems", "Ver mensagem", "View message", sig=e["sig"])], when=e["last"])
    many = sorted([e for e in errs if not e["serious"] and e["day"] >= 50], key=lambda e: -e["day"])[:3]
    for e in many:
        add("err_" + e["sig"], 2, "errors", L(f"{e['where']}: mesmo erro {e['day']} vezes em 24 horas", f"{e['where']}: same error {e['day']} times in 24 hours"), f"{e['title']}. {e['why']}" if e["known"] else e["why"], e["do"], [GO("problems", "Ver detalhes", "View details", sig=e["sig"])], when=e["last"])
    ups = app["ups"] or []
    for u in [u for u in ups if u["verdict"] == "now" and not u["skipped"]][:4]:
        add("up_" + u["id"], 2, "updates", L(f"Atualize {u['name']} para {u['latest']}", f"Update {u['name']} to {u['latest']}"), u["why"] + (f" “{(u['security'] or [u['solves'][0]['line'] if u['solves'] else ''])[0]}”" if u["security"] or u["solves"] else ""), L("O backup é feito antes, quando disponível.", "A backup is made first, when available.") if u["backup"] else L("Faça um backup antes.", "Make a backup first."), [GO("updates", "Ver análise", "View analysis", id=u["id"])])
    rest = [u for u in ups if u["verdict"] in ("ok", "care") and not u["skipped"]]
    if rest:
        from atualizacoes import summary
        add("ups", 1, "updates", L(f"{len(rest)} {'atualização disponível' if len(rest) == 1 else 'atualizações disponíveis'}", f"{len(rest)} {'update' if len(rest) == 1 else 'updates'} available"), summary(rest) + ".", L("Nenhuma é urgente. Siga a ordem recomendada em Atualizações.", "None is urgent. Follow the recommended order in Updates."), [GO("updates", "Ver atualizações", "View updates")])
    deep = st.get("deep") or {}
    nodog = [a for a in addons if a.get("state") == "started" and deep.get(a["slug"], {}).get("watchdog") is False and deep[a["slug"]].get("boot") == "auto"]
    if nodog:
        add("watchdog", 1, "apps", L(f"{len(nodog)} {'app não volta sozinho' if len(nodog) == 1 else 'apps não voltam sozinhos'} se {'travar' if len(nodog) == 1 else 'travarem'}", f"{len(nodog)} {'app doesn’t' if len(nodog) == 1 else 'apps don’t'} come back if {'it crashes' if len(nodog) == 1 else 'they crash'}"), join([a["name"] for a in nodog[:5]] + ([L(f"mais {len(nodog) - 5}", f"{len(nodog) - 5} more")] if len(nodog) > 5 else [])) + ".",
            L("Ligue a opção Reiniciar se travar nos que são importantes.", "Turn on Restart if it crashes for the important ones."), [GO("apps", "Abrir Apps", "Open Apps")])
    seen, final = set(), []
    for f in sorted(out, key=lambda f: -f["level"]):
        if f["id"] not in seen:
            seen.add(f["id"])
            final.append(f)
    return final


def verdict(items):
    """Resumo em uma frase para o topo da tela."""
    crit, warn = sum(f["level"] == 3 for f in items), sum(f["level"] == 2 for f in items)
    if crit:
        return {"level": 3, "title": L("Precisa de ação", "Needs action"), "text": L(f"{crit} {'problema importante' if crit == 1 else 'problemas importantes'}" + (f" e {warn} {'ponto' if warn == 1 else 'pontos'} de atenção" if warn else "") + ".", f"{crit} important {'problem' if crit == 1 else 'problems'}" + (f" and {warn} {'thing' if warn == 1 else 'things'} to watch" if warn else "") + ".")}
    if warn:
        return {"level": 2, "title": L("Pede atenção", "Needs attention"), "text": L(f"Funcionando, com {warn} {'ponto' if warn == 1 else 'pontos'} de atenção.", f"Working, with {warn} {'thing' if warn == 1 else 'things'} to watch.")}
    return {"level": 0, "title": L("Tudo em ordem", "All good"), "text": L("Nenhum problema encontrado agora.", "No problems found right now.")}

