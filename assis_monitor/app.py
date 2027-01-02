"""Assis Monitor: mede o servidor, procura causas e mostra o que fazer."""
import asyncio
import json
import logging
import os
import re
import secrets
import sqlite3
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

from aiohttp import ClientError, ClientSession, ClientTimeout, web

import analise
import idioma
from atualizacoes import Updates, before, time_of
from banco import DEFAULTS, Store
from casa import Fail, House, supervisor_connector
from coleta import Host
from conhecimento import HOST_KEYS, clean, level_of, match, public, signature
from idioma import L, size
from traducao import Translator

HERE = Path(__file__).parent
DATA = Path(os.environ.get("AM_DATA", "/data"))
CONFIG = Path(os.environ.get("AM_CONFIG", "/homeassistant"))
DEV = os.environ.get("AM_DEV") == "1"
VERSION = re.search(r'version: "(.+?)"', (HERE / "config.yaml").read_text())[1]
TICK = float(os.environ.get("AM_TICK", 10))
PLUGINS = ("dns", "audio", "multicast", "observer", "cli")
SLUG = re.compile(r"^[a-z0-9_-]{1,80}$")
LINE = re.compile(r"^(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)?)([+-]\d\d:?\d\d|Z)? \S* ?([\w@.\\/() -]+?)(?:\[\d+\])?: (.*)$")
PREFIX = re.compile(r"^\W*(\d{4}[-/]\d\d[-/]\d\d[ T])?\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?\W*")
CHATTY = 500    # linhas lidas de cada registro por vez; quem enche isso em 10 minutos escreve demais
log = logging.getLogger("monitor")


# ---------- medições ----------
async def tick(app):
    """A cada 10 segundos: lê o kernel, junta em minutos e percebe os picos."""
    now, s = time.time(), app["store"]
    mono = time.monotonic()
    late = min(now - app["tick"][0], mono - app["tick"][1]) if app["tick"] else 0   # acertar o relógio não é travamento
    app["tick"] = (now, mono)
    row = app["host"].sample()
    if 90 < late < 86400:
        s.begin("freeze", now - late, None, {"off": late}, now)
    if not row:
        return
    app["live"] = {**row, "at": now}
    m = app["minute"]
    if m["t"] != int(now) // 60 * 60:
        close_minute(app)
        m["t"] = int(now) // 60 * 60
    m["rows"].append(row)
    app["trail"].append((int(now), round(row["cpu"], 1), row["temp"] and round(row["temp"], 1), round(row["mem"], 1)))
    del app["trail"][:-90]
    for k, n in (("oom", row["oom"]), ("thr", row["thr"]), ("volt", app["host"].low_voltage())):
        if n and now - app["said"].get(k, 0) > 1800:
            app["said"][k] = now
            s.begin(k, now, None, {"row": {x: row[x] for x in ("cpu", "temp", "mem")}}, now)
    begun, ended = app["watch"].feed(now, row, analise.limits(app))
    for e in begun:
        e["id"] = s.begin(e["kind"], e["start"], e["peak"], {"row": e["row"]})
        spawn(app, f"pico{e['id']}", investigate(app, e))
    for e in ended:
        s.finish(e["id"], e["end"], e["peak"], {**(e.get("data") or {}), "row": e["row"]})


def close_minute(app):
    m = app["minute"]
    if m["rows"]:
        avg = lambda k: (lambda v: sum(v) / len(v) if v else None)([r[k] for r in m["rows"] if r[k] is not None])
        r = {k: avg(k) for k in ("cpu", "temp", "mem", "swap", "load", "busy", "rd", "wr", "rx", "tx", "disk")}
        temps = [x["temp"] for x in m["rows"] if x["temp"] is not None]
        r.update(cpux=max(x["cpu"] for x in m["rows"]), tempx=max(temps) if temps else None, lat=app["latency"])
        app["store"].add_minute(m["t"], r)
    m["rows"] = []


async def measure(app, slug, path):
    try:
        r = await app["house"].get(path + "/stats?one_shot=1", timeout=20)
    except Fail:
        app["counters"].pop(slug, None)
        return None
    now, old = time.monotonic(), app["counters"].get(slug)
    cur = {"at": now, "cpu": r.get("cpu_usage") or 0, "sys": r.get("cpu_system_usage") or 0, "rx": r.get("network_rx") or 0, "tx": r.get("network_tx") or 0, "rd": r.get("blk_read") or 0, "wr": r.get("blk_write") or 0}
    app["counters"][slug] = cur
    out = {"mem": r.get("memory_usage") or 0, "cpu": r.get("cpu_percent")}
    if old and cur["cpu"]:
        if cur["cpu"] < old["cpu"]:
            app["restarted"][slug] = time.time()
            app["store"].begin("restart", time.time(), None, {"slug": slug}, time.time())
            return None
        if cur["sys"] > old["sys"]:
            out["cpu"] = 100 * (cur["cpu"] - old["cpu"]) / (cur["sys"] - old["sys"])
    if old:
        dt = max(0.5, now - old["at"])
        out.update({k: max(0, cur[k] - old[k]) / dt for k in ("rx", "tx", "rd", "wr")})
    return out if out["cpu"] is not None else None


async def apps(app, save=True):
    """Consumo de cada app. O Supervisor devolve contadores; a diferença entre duas leituras dá o uso real."""
    async with app["measuring"]:
        todo = [("core", "/core"), ("supervisor", "/supervisor"), *((p, "/" + p) for p in PLUGINS)]
        todo += [(a["slug"], "/addons/" + a["slug"]) for a in app["state"].get("addons") or [] if a.get("state") == "started"]
        rows = {}
        for slug, path in todo:   # um por vez, para não criar um pico ao medir
            if r := await measure(app, slug, path):
                rows[slug] = r
        app["apps"] = {"at": time.time(), "rows": rows}
        if save and rows:
            app["store"].add_apps(int(time.time()) // 60 * 60, rows)
        return rows


async def pulse(app):
    """Consumo dos apps e tempo de resposta do Home Assistant."""
    t = time.monotonic()
    try:
        await app["house"].core("GET", "", timeout=20)
        app["latency"] = (time.monotonic() - t) * 1000
        down(app, "core", False)
    except Fail:
        app["latency"] = None
        down(app, "core", True)
    await apps(app)


def down(app, what, bad):
    """Registra quando algo fica fora do ar e quando volta."""
    since, now = app["down"].get(what), time.time()
    if bad and not since:
        app["down"][what] = now
    elif not bad and since:
        app["down"].pop(what)
        if now - since > 60:
            app["store"].begin(what + "_down", since, None, {}, now)


async def investigate(app, e):
    """No começo de um pico: mede os apps com duas leituras próximas e anota o que mais acontecia."""
    since = e["start"] - 120
    await apps(app, save=False)
    await asyncio.sleep(min(8, app["pause"]))
    rows = await apps(app, save=False)
    base = {b["slug"]: b for b in app["store"].by_app(time.time() - 86400, time.time())}
    near, autos = {}, []
    try:
        jobs = [j for j in (await app["house"].get("/jobs/info")).get("jobs") or [] if not j.get("done")]
        near["backup"] = any("backup" in (j.get("name") or "") for j in jobs)
        near["update"] = any(re.search(r"update|install", j.get("name") or "") for j in jobs) or any(j["state"] == "running" for j in app["updates"].installing.values())
    except Fail:
        pass
    near["boot"] = time.time() - app["host"].btime < 900
    near["core_boot"] = time.time() - app["restarted"].get("core", 0) < 600
    try:
        autos = await app["house"].template("{{ states.automation|rejectattr('attributes.last_triggered','undefined')|rejectattr('attributes.last_triggered','none')|selectattr('attributes.last_triggered','gt',as_datetime(%d))|map(attribute='name')|list|to_json }}" % since)
    except (Fail, ValueError):
        pass
    e["data"] = {"row": e["row"], "tops": analise.tops(rows, base), "mems": analise.tops(rows, base, "mem"), "near": near, "autos": autos[:6],
                 "disks": sorted(({"slug": s, "v": r.get("rd", 0) + r.get("wr", 0)} for s, r in rows.items() if r.get("rd", 0) + r.get("wr", 0) > 50_000), key=lambda x: -x["v"])[:4]}
    if e["id"] and "end" not in e:
        app["store"].run("UPDATE evento SET data=? WHERE id=?", json.dumps(e["data"], ensure_ascii=False), e["id"])
    elif e["id"]:
        app["store"].finish(e["id"], e["end"], e["peak"], e["data"])


# ---------- informações do Supervisor e do Home Assistant ----------
async def info(app):
    st, h, lost = app["state"], app["house"], 0
    for k, path in (("addons", "/addons"), ("host", "/host/info"), ("os", "/os/info"), ("core", "/core/info"), ("supervisor", "/supervisor/info"), ("resolution", "/resolution/info"), ("network", "/network/info")):
        try:
            d = await h.get(path)
            st[k] = [{x: a.get(x) for x in ("slug", "name", "state", "version", "version_latest", "update_available", "icon", "description", "url")} for a in d.get("addons") or []] if k == "addons" else d
        except Fail as e:
            log.debug("%s: %s", path, e)
            lost += 1
    if lost == 7:
        raise Fail(L("O Supervisor não respondeu.", "The Supervisor didn’t respond."), 502)
    net = (st.get("network") or {}).get("host_internet")
    if net is not None:
        down(app, "net", not net)
    dbf = CONFIG / "home-assistant_v2.db"
    st["db_size"] = sum(p.stat().st_size for p in (dbf, dbf.with_name(dbf.name + "-wal")) if p.exists())
    summarize(app)


def summarize(app):
    """Médias e tendências usadas nos avisos."""
    s, now = app["store"], time.time()
    app["day"], app["hour"] = s.stats(86400), s.stats(3600)
    app["top_day"] = [a for a in s.by_app(now - 86400, now) if a["cpu"]][:6]
    app["heat"] = analise.heat(s.q("SELECT cpu, temp FROM minuto WHERE t>=?", now - 86400))
    d = s.q("SELECT t, disk FROM hora WHERE t>=? AND disk IS NOT NULL ORDER BY t", now - 10 * 86400)
    app["full_in"] = None
    if len(d) >= 72:
        head, tail = d[:12], d[-12:]
        mean = lambda x: sum(r["disk"] for r in x) / len(x)
        rate = (mean(tail) - mean(head)) / max(1, (tail[0]["t"] - head[0]["t"]) / 86400)
        app["full_in"] = (100 - mean(tail)) / rate if rate > 0.15 else None
    old = {r["slug"]: r["mem"] for r in s.q("SELECT slug, avg(mem) mem FROM app_min WHERE t BETWEEN ? AND ? GROUP BY slug", now - 50 * 3600, now - 46 * 3600)}
    mid = {r["slug"]: r["mem"] for r in s.q("SELECT slug, avg(mem) mem FROM app_min WHERE t BETWEEN ? AND ? GROUP BY slug", now - 26 * 3600, now - 22 * 3600)}
    new = {r["slug"]: r["mem"] for r in s.q("SELECT slug, avg(mem) mem FROM app_min WHERE t>=? GROUP BY slug", now - 3 * 3600)}
    app["growing"] = [{"slug": k, "old": old[k], "new": v} for k, v in new.items() if old.get(k) and mid.get(k) and v > old[k] * 1.5 and v - old[k] > 200e6 and old[k] < mid[k] < v]


async def deep(app):
    """Opções de cada app: mudam pouco, basta de hora em hora."""
    out = {}
    for a in app["state"].get("addons") or []:
        try:
            d = await app["house"].get(f"/addons/{a['slug']}/info")
            out[a["slug"]] = {k: d.get(k) for k in ("boot", "watchdog", "auto_update", "boot_config", "system_managed", "ingress", "protected", "rating")}
        except Fail:
            pass
        await asyncio.sleep(0.05)
    app["state"]["deep"] = out


async def house(app):
    """Erros, reparos e integrações do Home Assistant, numa conexão só."""
    logs, reps, entries, rec = await app["house"].ws({"type": "system_log/list"}, {"type": "repairs/list_issues"}, {"type": "config_entries/get"}, {"type": "recorder/info"})
    st, s = app["state"], app["store"]
    if isinstance(logs, list):
        for e in logs:
            lv = {"CRITICAL": 4, "FATAL": 4, "ERROR": 3, "WARNING": 2}.get(e.get("level"), 0)
            text = clean(" ".join(e["message"]) if isinstance(e.get("message"), list) else e.get("message"))
            if lv and text:
                s.error(signature("core", e.get("name") or "", text), "core", e.get("name") or "", lv, text, clean(e.get("exception"), 3000), e.get("timestamp") or time.time(), raw=int(e.get("count") or 1), rawfirst=e.get("first_occurred"))
    if isinstance(reps, dict):
        st["repairs"] = reps.get("issues") or []
    if isinstance(entries, list):
        st["entries"] = [{k: e.get(k) for k in ("entry_id", "domain", "title", "state", "reason", "disabled_by", "error_reason_translation_key", "error_reason_translation_domain", "error_reason_translation_placeholders")} for e in entries]
    if isinstance(rec, dict):
        st["recorder"] = rec
    if not isinstance(logs, list):
        raise Fail(L("O Home Assistant não respondeu.", "Home Assistant didn’t respond."), 502)
    tr = app["translator"]
    await tr.official({"issues": {r["domain"] for r in analise.repairs(st)}, "exceptions": {e.get("error_reason_translation_domain") or e["domain"] for e in analise.broken(st) if e.get("error_reason_translation_key")}})
    if tr.mode() == "all":
        errs = s.errors(time.time() - 7 * 86400)
        await tr.load([e["text"] for e in sorted(errs, key=lambda e: -e["last"])[:60]] + [e["reason"] for e in analise.broken(st) if e.get("reason")], private=True)


async def backups(app):
    data, conf = await app["house"].ws({"type": "backup/info"}, {"type": "backup/config/info"}, timeout=90)
    if not isinstance(data, dict):
        raise Fail(L("O Home Assistant não informou os backups.", "Home Assistant didn’t report the backups."), 502)
    conf = (conf.get("config") or {}) if isinstance(conf, dict) else {}
    items = []
    for b in data.get("backups") or []:
        ag = b.get("agents") or {}
        items.append({"id": b["backup_id"], "name": b.get("name") or "", "at": time_of(b.get("date")) or 0, "size": max((a.get("size") or 0 for a in ag.values()), default=0), "agents": sorted(ag), "remote": any(a not in ("hassio.local", "backup.local") for a in ag),
                      "protected": all(a.get("protected") for a in ag.values()) if ag else False, "auto": bool(b.get("with_automatic_settings")), "version": b.get("homeassistant_version"), "db": b.get("database_included"),
                      "addons": len(b.get("addons") or []), "complete": bool(b.get("homeassistant_included")) and not (b.get("failed_addons") or b.get("failed_folders")), "failed": [a.get("name") or a.get("slug") for a in b.get("failed_addons") or [] if isinstance(a, dict)] + [str(x) for x in b.get("failed_folders") or []]})
    app["state"]["backup"] = {"items": sorted(items, key=lambda x: -x["at"]), "tried": time_of(data.get("last_attempted_automatic_backup")), "done": time_of(data.get("last_completed_automatic_backup")), "next": time_of(data.get("next_automatic_backup")),
                              "errors": [f"{k}: {v}"[:200] for k, v in (data.get("agent_errors") or {}).items()], "state": data.get("state"), "agents": ((conf.get("create_backup") or {}).get("agent_ids") or []), "at": time.time()}


async def updates(app):
    u = app["updates"]
    await u.refresh()
    app["ups"] = await asyncio.to_thread(u.view)
    await u.background()
    tr = app["translator"]
    if tr.mode() != "off":
        await tr.load(await asyncio.to_thread(u.texts))
    app["ups"] = await asyncio.to_thread(u.view)
    app["cache"] = (0, [], [])


async def read_logs(app):
    """Lê só o que foi escrito desde a última vez e guarda os erros, já agrupados."""
    s = app["store"]
    pos = s.get("logpos") or {}
    todo = [("host", "/host/logs"), ("supervisor", "/supervisor/logs")] + [(a["slug"], f"/addons/{a['slug']}/logs") for a in app["state"].get("addons") or [] if a.get("state") == "started" and a["slug"] != app["self"]]
    for slug, path in todo:
        start = time.time()
        since = max(pos.get(slug, 0), start - 3600)
        try:
            t = await app["house"].text(path + "?verbose&no_colors", {"Range": f"realtime={since:.3f}::0:{CHATTY}"})
        except Fail:   # sistemas mais antigos não aceitam pedir por horário
            try:
                t = await app["house"].text(path + "?verbose&no_colors&lines=100")
            except Fail:
                continue
        lines = t.splitlines()
        await asyncio.to_thread(digest, s, slug, lines, since)
        if len(lines) >= CHATTY and start - since < 1500 and slug != "host":
            app["chatty"][slug] = start
        pos[slug] = start
        await asyncio.sleep(0.2)
    known = {x for x, _ in todo}
    s.put("logpos", {k: v for k, v in pos.items() if k in known})


def digest(s, slug, lines, since):
    found = {}
    for raw in lines:
        m = LINE.match(raw)
        if not m:
            continue
        t = time_of(m[1] + (m[2] or "+00:00"))
        text = clean(PREFIX.sub("", m[4], count=1))
        lv = level_of(text)
        if t is None or t <= since or not text:
            continue
        if slug == "host":
            k = match("", text)
            if k not in HOST_KEYS:
                continue
            lv = 3 if k != "usb" else 2
        elif not lv:
            continue
        g = found.setdefault(signature(slug, "", text), {"lv": lv, "text": text, "t": t, "n": 0, "mod": m[3] if slug == "host" else ""})
        g["n"], g["t"] = g["n"] + 1, max(g["t"], t)
    for sig, g in list(found.items())[:60]:
        s.error(sig, slug, g["mod"], g["lv"], g["text"], "", g["t"], g["n"])


async def notify(app):
    """Avisa uma vez por problema novo; se ele sumir e voltar horas depois, avisa de novo."""
    s, now = app["store"], time.time()
    early = now - app["born"] < 600
    if early and s.get("sent") is not None:   # logo depois de ligar muita coisa ainda está voltando; avisa quando assentar
        return
    items, sent, hidden = analise.findings(app), s.get("sent") or {}, s.get("hidden") or {}
    ids = {f["id"] for f in items}
    sent = {k: v for k, v in sent.items() if k in ids or now - v < 6 * 3600}
    news = [f for f in items if f["level"] >= s.settings["notify_level"] and f["id"] not in sent and f["id"] not in hidden]
    if news and s.settings["notify"] != "off" and not early:   # na instalação, o que já existia aparece só na tela
        body = "\n".join(f"{f['title']}. {f['do']}" for f in news[:4])
        to = s.settings["notify"]
        try:
            if to == "ha":
                await app["house"].core("POST", "services/persistent_notification/create", {"title": "Assis Monitor", "message": body, "notification_id": "assis_monitor"})
            else:
                await app["house"].core("POST", "services/notify/" + to, {"title": "Assis Monitor", "message": body})
        except Fail as e:
            log.warning("Aviso não enviado: %s", e)
            return
    for f in news:
        sent[f["id"]] = now
    s.put("sent", sent)


ENTITY = "sensor.assis_monitor_problemas"


async def publish(app):
    """Se ligado em Ajustes, mostra os problemas em uma entidade, para usar em painéis e automações."""
    s, now = app["store"], time.time()
    if not s.settings["entity"]:
        return
    early, hidden, seen = now - app["born"] < 600, s.get("hidden") or {}, s.get("seen") or {}
    known = set(seen)
    items = [f for f in await asyncio.to_thread(analise.findings, app) if f["level"] >= s.settings["notify_level"] and f["id"] not in hidden]
    if early:   # logo depois de ligar muita coisa ainda está voltando: só o que já era conhecido
        items = [f for f in items if f["id"] in seen]
    for f in items:
        seen[f["id"]] = [seen.get(f["id"], [f["when"] or now])[0], now]
    fresh = {k: v for k, v in seen.items() if now - v[1] < 3600 or early}
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")
    rows = [{"id": f["id"], "nivel": f["level"], "titulo": public(f["title"], 160), "detalhe": public(f["why"]), "fazer": public(f["do"]), "desde": iso(seen[f["id"]][0])} for f in items[:20]]
    while len(json.dumps(rows, ensure_ascii=False).encode()) > 14000:   # o Home Assistant não guarda atributos acima de 16 KB
        rows.pop()
    old = app["entity"]
    if not old or old[1:] != (len(items), rows) or now - old[0] > 900:   # conteúdo igual não gera gravação nova no histórico
        old = (now, len(items), rows)
    if old is not app["entity"] or set(fresh) != known:   # sem mudança, não gasta o disco
        s.put("seen", fresh)
    await app["house"].core("POST", "states/" + ENTITY, {"state": str(len(items)), "attributes": {"friendly_name": L("Assis Monitor: problemas", "Assis Monitor: problems"), "icon": "mdi:monitor-eye", "versao": VERSION, "atualizado_em": iso(old[0]), "problemas": rows}})
    if s.settings["entity"]:
        app["entity"] = old
    else:   # desligada enquanto era enviada
        await unpublish(app)


async def unpublish(app):
    app["entity"] = None
    try:
        await app["house"].core("DELETE", "states/" + ENTITY)
    except Fail as e:
        log.info("Entidade não removida: %s", e)


async def tidy(app):
    await asyncio.to_thread(app["store"].tidy, time.time())


async def save(app):
    app["store"].put("alive", time.time())
    await asyncio.to_thread(app["store"].flush)


# (nome, tarefa, intervalo em segundos, espera inicial)
PLAN = (("info", info, 300, 0), ("pulse", pulse, 120, 5), ("house", house, 300, 10), ("deep", deep, 3600, 20), ("backups", backups, 3600, 30), ("updates", updates, 1800, 40), ("logs", read_logs, 600, 60), ("save", save, 300, 300), ("notify", notify, 300, 200), ("publish", publish, 120, 90), ("tidy", tidy, 3600, 120))


def spawn(app, name, coro):
    """Uma tarefa de cada nome por vez; um erro nela não derruba o resto."""
    if name in app["tasks"]:
        coro.close()
        return app["tasks"][name]

    async def go():
        try:
            await coro
            app["done"][name] = time.time()
        except Fail as e:
            log.info("%s: %s", name, e)
        except Exception:
            log.exception("Falha em %s", name)
        finally:
            app["tasks"].pop(name, None)
            app["cache"] = (0, [], [])   # dados novos: a análise é refeita quando alguém olhar
    app["tasks"][name] = t = asyncio.create_task(go())
    return t


async def clock(app):
    due = {n: time.monotonic() + wait * app["rush"] for n, _, _, wait in PLAN}
    while True:
        start = time.monotonic()
        try:
            await tick(app)
        except Exception:
            log.exception("Falha na medição")
        seen = start - app["viewed"] < 45
        for n, fn, every, _ in PLAN:
            if start >= due[n]:
                due[n] = start + ((15 * app["rush"] if not app["apps"]["rows"] else 30 if seen else every) if n == "pulse" else every)   # a primeira leitura só serve de referência
                spawn(app, n, fn(app))
            elif n == "pulse" and seen:   # com a tela aberta, o consumo dos apps atualiza mais rápido
                due[n] = min(due[n], start + 30)
            elif n == "backups" and analise.unsettled(app["state"].get("backup")):   # backup em andamento: confere de novo logo
                due[n] = min(due[n], start + 600)
        await asyncio.sleep(max(0.5, TICK - (time.monotonic() - start)))


def awake(app):
    """Ao iniciar: o servidor caiu, reiniciou ou só o app ficou parado?"""
    s, now, boot = app["store"], time.time(), app["host"].btime
    was, bye, alive = s.get("boot"), s.get("bye"), s.get("alive")
    s.run("UPDATE evento SET end=start+60 WHERE end IS NULL")
    if was and alive and boot and now > alive:
        if abs(boot - was) > 90:
            clean_exit = bye and bye >= alive - 1
            last = s.q("SELECT cpu, temp FROM minuto ORDER BY t DESC LIMIT 1")
            s.begin("reboot" if clean_exit else "crash", bye if clean_exit else alive, None, {"off": max(0, boot - (bye if clean_exit else alive)), **(last[0] if last and not clean_exit else {})}, max(boot, alive))
        elif now - alive > 1800:
            s.begin("gap", alive, None, {"off": now - alive}, now)
    s.put("boot", boot)
    s.put("alive", now)
    s.put("bye", None)


# ---------- API ----------
r = web.RouteTableDef()


def who(q):
    n = q.headers.get("X-Remote-User-Display-Name") or q.headers.get("X-Remote-User-Name") or ""
    return n.encode("utf-8", "surrogateescape").decode("utf-8", "replace")[:80]


def api(path):
    def deco(fn):
        async def handler(q):
            d = await q.json()
            if not isinstance(d, dict):
                raise Fail(L("Pedido inválido.", "Invalid request."))
            return web.json_response(await fn(q.app, d, q) or {})
        r.post("/api/" + path)(handler)
        return fn
    return deco


@api("state")
async def state(app, d, q):
    return {"version": VERSION, "settings": app["store"].settings, "limits": analise.limits(app)}


@api("overview")
async def overview(app, d, q):
    app["viewed"] = time.monotonic()
    s, now = app["store"], time.time()
    if now - app["cache"][0] > 8 or d.get("fresh"):
        items, hidden = await asyncio.to_thread(analise.findings, app), s.get("hidden") or {}
        app["cache"] = (now, [f for f in items if f["id"] not in hidden], [f for f in items if f["id"] in hidden])
    _, items, hid = app["cache"]
    rows, st = app["apps"]["rows"], app["state"]
    names = lambda key, n: [{"slug": t["slug"], "name": analise.name_of(app, t["slug"]), "v": t["v"]} for t in analise.tops(rows, {}, key, n)]
    b = st.get("backup") or {}
    last = max((x["at"] for x in b.get("items") or [] if x["complete"]), default=None)
    return {"verdict": analise.verdict(items), "items": items, "hidden": hid, "live": app["live"], "limits": analise.limits(app), "trail": app["trail"], "cpu": names("cpu", 5), "mem": names("mem", 5), "apps_at": app["apps"]["at"],
            "latency": app["latency"], "day": app["day"], "uptime": now - app["host"].btime if app["host"].btime else None, "backup": {"last": last, "next": b.get("next")}, "updates": len(app["ups"] or []) if app["ups"] is not None else None,
            "ready": bool(app["live"]) and "addons" in st, "errors": len([e for e in s.errors(now - 86400) if e["level"] >= 3])}


# o que cada tela mostra: sem isto recente, a hora no topo não avança
NEED = {"home": ("info", "pulse", "house"), "perf": ("pulse",), "problems": ("info", "house", "logs"), "updates": ("info", "updates"), "backups": ("backups",), "apps": ("info", "pulse"), "system": ("info", "house"), "logs": ()}
FRESH = {"info": 60, "pulse": 60, "house": 60, "logs": 300, "backups": 600, "updates": 600}


@api("sync")
async def sync(app, d, q):
    """Relê o que a tela mostra. now: a pessoa pediu; look: só diz de quando são os dados."""
    names, start, force = NEED.get(d.get("page")), time.time(), bool(d.get("now"))
    if names is None:
        raise Fail(L("Pedido inválido.", "Invalid request."))
    jobs = {"info": info, "pulse": pulse, "house": house, "logs": read_logs, "backups": backups, "updates": updates}
    todo = [] if d.get("look") else [n for n in names + (("logs", "backups", "updates") if force and d["page"] == "home" else ()) if start - app["done"].get(n, 0) > (3 if force else FRESH[n])]
    if force and d["page"] == "updates":
        await asyncio.gather(app["house"].call("POST", "/store/reload", timeout=60), return_exceptions=True)
    if "info" in todo:   # a lista de apps vem antes de medir e de ler os registros
        await asyncio.wait([spawn(app, "info", info(app))], timeout=30)
    rest = {n: spawn(app, n, jobs[n](app)) for n in todo if n != "info"}
    wait = [t for n, t in rest.items() if n in names or n != "updates"]   # as atualizações dependem do GitHub: a visão geral não espera por elas
    if wait:
        await asyncio.wait(wait, timeout=50)
    at = [app["done"].get(n, 0) for n in names]
    live = (app["live"] or {}).get("at") or 0
    if names and time.time() - live > 25:
        at.append(live)
    return {"at": min(at, default=time.time()), "late": [n for n in todo if n in names and app["done"].get(n, 0) < start]}


@api("history")
async def history(app, d, q):
    app["viewed"] = time.monotonic()
    now = int(time.time())
    end = min(now, int(d.get("end") or now))
    span = max(900, min(400 * 86400, int(d.get("span") or 86400)))
    out = await asyncio.to_thread(app["store"].series, end - span, end)
    users = await asyncio.to_thread(app["store"].by_app, end - span, end)
    ev = [e for e in app["store"].events(end - span) if e["start"] <= end and e["kind"] != "restart"]
    return {**out, "start": end - span, "end": end, "limits": analise.limits(app), "events": [analise.describe(app, e) for e in ev[:80]], "apps": [{**u, "name": analise.name_of(app, u["slug"])} for u in users]}


@api("moment")
async def moment(app, d, q):
    """Quem usava o servidor num ponto do gráfico."""
    t, half = int(d["t"]), max(150, int(d.get("step") or 0))
    rows = await asyncio.to_thread(app["store"].by_app, t - half, t + half)
    return {"t": t, "apps": [{"slug": x["slug"], "name": analise.name_of(app, x["slug"]), "cpu": x["cpu"], "mem": x["mem"]} for x in rows[:6]]}


@api("problems")
async def problems(app, d, q):
    s, now = app["store"], time.time()
    span = {"day": 86400, "week": 7 * 86400, "month": 30 * 86400}.get(d.get("span"), 86400)
    ups = {x["sig"]: {"id": u["id"], "name": u["name"], "latest": u["latest"], "line": x["line"], "sure": x["sure"]} for u in app["ups"] or [] for x in reversed(u["solves"])}
    errs = [{**analise.error_view(app, e), "update": ups.get(e["sig"])} for e in s.errors(now - span, bool(d.get("hidden")))]
    return {"errors": errs, "events": [analise.describe(app, e) for e in s.events(now - span)], "hidden": s.q("SELECT count(*) n FROM erro WHERE hidden=1")[0]["n"]}


@api("trend")
async def trend(app, d, q):
    since = int(time.time()) // 3600 * 3600 - 47 * 3600
    got = {x["t"]: x["n"] for x in app["store"].q("SELECT t, n FROM erro_hora WHERE sig=? AND t>=?", str(d["sig"]), since)}
    return {"hours": [[since + i * 3600, got.get(since + i * 3600, 0)] for i in range(48)]}


@api("updates")
async def updates_(app, d, q):
    u = app["updates"]
    if d.get("refresh"):
        with_store = app["house"].call("POST", "/store/reload", timeout=90)
        await asyncio.gather(with_store, return_exceptions=True)
        await spawn(app, "updates", updates(app))
    if u.items is None:
        await spawn(app, "updates", updates(app))
    app["ups"] = await asyncio.to_thread(u.view)
    cur = {k: {"version": (app["state"].get(k) or {}).get("version"), "latest": (app["state"].get(k) or {}).get("version_latest")} for k in ("core", "os", "supervisor")}
    return {"items": app["ups"], "before": before(app), "at": u.at, "current": cur, "total": len(u.items or []), "online": app["store"].settings["online"]}


@api("notes")
async def notes(app, d, q):
    u = app["updates"]
    it = next((x for x in u.pending() if x["id"] == d.get("id")), None)
    if not it:
        raise Fail(L("Esta atualização não está mais disponível.", "This update is no longer available."), 404)
    await u.load(it, bool(d.get("again")))
    tr = app["translator"]
    whole = tr.mode() == "off" or await tr.load(await asyncio.to_thread(u.texts, it["id"]), force=bool(d.get("again")), seconds=12)
    app["ups"] = await asyncio.to_thread(u.view)
    return {"whole": whole, "translate": tr.mode()} | next(x for x in await asyncio.to_thread(u.view, it["id"]) if x["id"] == it["id"])


@api("translate")
async def translate(app, d, q):
    """Traduz a mensagem de um erro quando a pessoa pede."""
    e = next((e for e in app["store"].errors(0, True) + app["store"].errors(0) if e["sig"] == d.get("sig")), None)
    if not e:
        raise Fail(L("Este erro não está mais na lista.", "This error is no longer on the list."), 404)
    tr = app["translator"]
    if not tr.get(e["text"]):
        await tr.load([e["text"]], private=True, force=True)
    if not tr.get(e["text"]) and tr.refused:
        raise Fail(L("O tradutor não respondeu. Tente mais tarde.", "The translator didn’t respond. Try again later."), 502)
    return {"text": tr.get(e["text"]) or e["text"]}


@api("logs")
async def logs(app, d, q):
    src, lines = str(d.get("src") or "core"), max(50, min(2000, int(d.get("lines") or 300)))
    if not SLUG.match(src):
        raise Fail(L("Pedido inválido.", "Invalid request."))
    base = "/" + src if src in ("core", "supervisor", "host", *PLUGINS) else "/addons/" + src
    boot = f"/boots/{int(d['boot'])}" if d.get("boot") else ""
    t = await app["house"].text(f"{base}/logs{boot}?lines={lines}&no_colors")
    return {"lines": [{"t": x, "l": level_of(PREFIX.sub("", x, count=1)) if src != "host" else 3 if match("", x) in HOST_KEYS else level_of(x)} for x in (clean(y, 2000) for y in t.splitlines()) if x]}


@api("sources")
async def sources(app, d, q):
    return {"items": [{"id": k, "name": L(*analise.OWN[k])} for k in ("core", "supervisor", "host")] + sorted([{"id": a["slug"], "name": a["name"]} for a in app["state"].get("addons") or []], key=lambda x: x["name"].lower()) + [{"id": k, "name": L(*analise.OWN[k])} for k in ("dns", "audio", "multicast", "observer")]}


@api("backups")
async def backups_(app, d, q):
    b = app["state"].get("backup")
    if d.get("refresh") or not b or time.time() - b["at"] > 900:
        await spawn(app, "backups", backups(app))
    b = app["state"].get("backup")
    if not b:
        raise Fail(L("O Home Assistant não informou os backups.", "Home Assistant didn’t report the backups."), 502)
    l = app["live"] or {}
    return {**b, "free": l.get("disk_free"), "total": l.get("disk_total"), "running": app["running"].get("backup")}


@api("apps")
async def apps_(app, d, q):
    app["viewed"] = time.monotonic()
    st, rows = app["state"], app["apps"]["rows"]
    deeps, day = st.get("deep") or {}, {a["slug"]: a for a in await asyncio.to_thread(app["store"].by_app, time.time() - 86400, time.time())}
    mk = lambda slug, extra: {"slug": slug, "name": analise.name_of(app, slug), "cpu": (rows.get(slug) or {}).get("cpu"), "mem": (rows.get(slug) or {}).get("mem"), "day": (day.get(slug) or {}).get("cpu"), **extra}
    return {"items": [mk(k, {"own": True, "state": "started", "version": (st.get(k) or {}).get("version")}) for k in ("core", "supervisor")] + [mk(a["slug"], {"own": False, "self": a["slug"] == app["self"], "state": a["state"], "version": a["version"], "update": a["update_available"], **(deeps.get(a["slug"]) or {})}) for a in st.get("addons") or []]}


@api("server")
async def server(app, d, q):
    st, l = app["state"], app["live"] or {}
    hw, rows = app["host"].hardware(), app["apps"]["rows"]
    pick = lambda k, *f: {x: (st.get(k) or {}).get(x) for x in f}
    return {"hw": hw, "host": pick("host", "operating_system", "kernel", "hostname", "chassis", "disk_life_time", "virtualization", "timezone", "startup_time"), "os": pick("os", "version", "version_latest", "board", "data_disk"), "core": pick("core", "version", "version_latest"),
            "supervisor": pick("supervisor", "version", "version_latest", "channel"), "live": l, "db": st.get("db_size"), "recorder": st.get("recorder") or {}, "own": {**(rows.get(app["self"]) or {}), "data": (DATA / "monitor.db").stat().st_size},
            "nets": [{"name": i.get("interface"), "type": i.get("type"), "on": i.get("connected"), "ip": ((i.get("ipv4") or {}).get("address") or [None])[0]} for i in (st.get("network") or {}).get("interfaces") or []]}


@api("disk")
async def disk(app, d, q):
    d = await app["house"].get("/host/disks/default/usage", timeout=120)
    names = {"system": ("Sistema e apps instalados", "System and installed apps"), "addons_data": ("Dados dos apps", "App data"), "addons_config": ("Configuração dos apps", "App configuration"), "media": ("Mídia", "Media"), "share": ("Pasta compartilhada", "Shared folder"),
             "backup": ("Backups", "Backups"), "ssl": ("Certificados", "Certificates"), "homeassistant": ("Home Assistant", "Home Assistant")}
    kids = [{"id": c["id"], "name": L(*names[c["id"]]) if c["id"] in names else c.get("label") or c["id"], "used": c.get("used_bytes") or 0} for c in d.get("children") or []]
    return {"total": d.get("total_bytes"), "used": d.get("used_bytes"), "items": sorted(kids, key=lambda x: -x["used"])}


def noisy():
    """Entidades que mais gravam no histórico. Olha só as últimas mudanças, para não pesar."""
    p = CONFIG / "home-assistant_v2.db"
    if not p.exists():
        raise Fail(L("O histórico não usa o banco padrão, então não consigo analisá-lo.", "History doesn’t use the default database, so I can’t analyse it."))
    db, stop = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5), time.monotonic() + 25
    db.set_progress_handler(lambda: time.monotonic() > stop, 20000)
    try:
        top = db.execute("SELECT max(state_id) FROM states").fetchone()[0]
        if not top:
            return {"items": [], "hours": 0, "total": 0}
        low = top - 300_000
        first, last = (db.execute(f"SELECT last_updated_ts FROM states WHERE state_id>? ORDER BY state_id {o} LIMIT 1", (low,)).fetchone()[0] for o in ("ASC", "DESC"))
        rows = db.execute("SELECT m.entity_id, x.n FROM (SELECT metadata_id, count(*) n FROM states WHERE state_id>? GROUP BY metadata_id ORDER BY n DESC LIMIT 25) x JOIN states_meta m USING(metadata_id) ORDER BY x.n DESC", (low,)).fetchall()
        total = db.execute("SELECT count(*) FROM states WHERE state_id>?", (low,)).fetchone()[0]
    except sqlite3.Error as e:
        log.warning("Banco do histórico: %s", e)
        raise Fail(L("Não consegui ler o banco agora. Tente de novo em alguns minutos.", "Couldn’t read the database right now. Try again in a few minutes.")) from e
    finally:
        db.close()
    hours = max(0.1, ((last or 0) - (first or 0)) / 3600)
    return {"items": [{"id": a, "n": n, "rate": n / hours, "share": 100 * n / total} for a, n in rows], "hours": hours, "total": total}


@api("noisy")
async def noisy_(app, d, q):
    if (app["state"].get("recorder") or {}).get("db_in_default_location") is False:
        raise Fail(L("O histórico não usa o banco padrão, então não consigo analisá-lo.", "History doesn’t use the default database, so I can’t analyse it."))
    out = await asyncio.to_thread(noisy)
    return {**out, "size": app["state"].get("db_size")}


async def do_backup(app):
    run = app["running"]["backup"] = {"at": time.time(), "state": "running"}
    before = {b["id"] for b in (app["state"].get("backup") or {}).get("items") or []}
    try:
        try:
            await app["house"].ws1({"type": "backup/generate_with_automatic_settings"}, timeout=60)
        except Fail:   # sem backup automático configurado: usa o Supervisor
            await app["house"].call("POST", "/backups/new/full", {"name": "Assis Monitor " + datetime.now().strftime("%Y-%m-%d %H:%M"), "background": True}, timeout=60)
        for _ in range(240):   # consultar os destinos na nuvem custa: a cada 30 segundos basta
            await asyncio.sleep(app["pause"] * 6)
            await backups(app)
            b = app["state"].get("backup") or {}
            if {x["id"] for x in b.get("items") or []} - before and b.get("state") in (None, "idle"):
                run["state"] = "done"
                return
            if b.get("state") == "idle" and time.time() - run["at"] > 90 * app["pause"] / 5:
                jobs = (await app["house"].get("/jobs/info")).get("jobs") or []
                if not any("backup" in (j.get("name") or "") and not j.get("done") for j in jobs):
                    break
        run.update(state="failed", error=L("O backup não apareceu na lista. Veja o registro do Supervisor.", "The backup didn’t appear in the list. Check the Supervisor log."))
    except Fail as e:
        run.update(state="failed", error=str(e))


@api("action")
async def action(app, d, q):
    """Ações que mudam o servidor. A tela sempre pede confirmação antes."""
    do, id, h, s, user = d.get("do"), str(d.get("id") or ""), app["house"], app["store"], who(q)
    label = analise.name_of(app, id) if id else ""
    known = {a["slug"] for a in app["state"].get("addons") or []}
    if do in ("app_start", "app_stop", "app_restart", "app_watchdog", "app_boot"):
        if id not in known:
            raise Fail(L("App não encontrado.", "App not found."), 404)
        if id == app["self"] and do == "app_stop":
            raise Fail(L("Para parar o Assis Monitor, use a página dele no Home Assistant.", "To stop Assis Monitor, use its page in Home Assistant."))
        if do in ("app_watchdog", "app_boot"):
            on = bool(d.get("on"))
            await h.call("POST", f"/addons/{id}/options", {"watchdog": on} if do == "app_watchdog" else {"boot": "auto" if on else "manual"})
            app["state"].setdefault("deep", {}).setdefault(id, {}).update({"watchdog": on} if do == "app_watchdog" else {"boot": "auto" if on else "manual"})
            s.activity(user, "ligou" if on else "desligou", f"{label}: " + ("watchdog" if do == "app_watchdog" else "boot"))
        else:
            verb = do[4:]
            await h.call("POST", f"/addons/{id}/{verb}", timeout=300)
            s.activity(user, {"start": "iniciou", "stop": "parou", "restart": "reiniciou"}[verb], label)
        await info(app)
    elif do in ("core_check", "core_restart"):
        try:
            await h.call("POST", "/core/check", timeout=300)
        except Fail as e:
            raise Fail(L("A configuração tem erro, e o Home Assistant não voltaria: ", "The configuration has an error, and Home Assistant wouldn’t come back: ") + clean(e, 800)) from e
        if do == "core_restart":
            s.activity(user, "reiniciou", "Home Assistant")
            await h.call("POST", "/core/restart", timeout=900)
    elif do == "host_reboot":
        if (app["running"].get("backup") or {}).get("state") == "running" or any(j["state"] == "running" for j in app["updates"].installing.values()):
            raise Fail(L("Há um backup ou uma atualização em andamento. Espere terminar.", "A backup or update is in progress. Wait for it to finish."))
        s.activity(user, "reiniciou", "servidor")
        await h.call("POST", "/host/reboot", timeout=60)
    elif do == "backup":
        if (app["running"].get("backup") or {}).get("state") == "running":
            raise Fail(L("Já há um backup em andamento.", "A backup is already running."))
        s.activity(user, "fez backup")
        spawn(app, "do_backup", do_backup(app))
    elif do == "backup_delete":
        items = (app["state"].get("backup") or {}).get("items") or []
        b = next((x for x in items if x["id"] == id), None)
        if not b:
            raise Fail(L("Este backup não existe mais.", "This backup no longer exists."), 404)
        if b["complete"] and sum(x["complete"] for x in items) < 2:
            raise Fail(L("Este é o único backup completo. Faça outro antes de apagar.", "This is the only complete backup. Make another one before deleting it."))
        res = await h.ws1({"type": "backup/delete", "backup_id": id}, timeout=120)
        s.activity(user, "apagou o backup", b["name"])
        await backups(app)
        if res and res.get("agent_errors"):
            raise Fail(L("Não foi apagado de todos os destinos.", "It wasn’t deleted from every destination."), 502)
    elif do == "update":
        u = next((x for x in app["updates"].pending() if x["id"] == id), None)
        if not u or not u["features"] & 1:
            raise Fail(L("Esta atualização não está mais disponível.", "This update is no longer available."), 404)
        busy = lambda: any(j["state"] == "running" for j in app["updates"].installing.values())
        now = None if busy() or u["kind"] != "addon" else await app["updates"].installed(u)
        if busy():
            raise Fail(L("Espere a outra atualização terminar.", "Wait for the other update to finish."))
        if now == u["latest"]:
            app["ups"], app["cache"] = await asyncio.to_thread(app["updates"].view), (0, [], [])
            return {"done": True}
        spawn(app, "up:" + id, app["updates"].install(u, user))
        await asyncio.sleep(0)
    elif do == "suggestion":
        if id not in {x["uuid"] for x in (app["state"].get("resolution") or {}).get("suggestions") or []}:
            raise Fail(L("Esta sugestão não vale mais.", "This suggestion no longer applies."), 404)
        await h.call("POST", "/resolution/suggestion/" + id, timeout=600)
        s.activity(user, "aplicou a sugestão do Supervisor")
        await info(app)
    elif do == "reload_entry":
        if id not in {e["entry_id"] for e in app["state"].get("entries") or []}:
            raise Fail(L("Esta integração não existe mais.", "This integration no longer exists."), 404)
        await h.core("POST", "services/homeassistant/reload_config_entry", {"entry_id": id}, timeout=120)
        s.activity(user, "recarregou", next(e["title"] or e["domain"] for e in app["state"]["entries"] if e["entry_id"] == id))
        await asyncio.sleep(min(2, app["pause"]))
        await house(app)
    elif do == "purge":
        days = max(1, min(365, int(d.get("days") or 10)))
        await h.core("POST", "services/recorder/purge", {"keep_days": days, "repack": True}, timeout=60)
        s.activity(user, "limpou o histórico", str(days))
    elif do == "hide":
        hid = s.get("hidden") or {}
        hid.pop(id, None) if d.get("on") is False else hid.update({id: time.time()})
        s.put("hidden", hid)
        spawn(app, "publish", publish(app))
    elif do == "hide_error":
        s.run("UPDATE erro SET hidden=? WHERE sig=?", int(d.get("on") is not False), id)
    elif do == "clear_errors":
        s.run("DELETE FROM erro WHERE hidden=0")
        s.run("DELETE FROM erro_hora WHERE sig NOT IN (SELECT sig FROM erro)")
        s.activity(user, "limpou os erros")
    else:
        raise Fail(L("Pedido inválido.", "Invalid request."))
    app["cache"] = (0, [], [])


@api("settings")
async def settings(app, d, q):
    s = app["store"]
    had = s.settings["entity"]
    ranges = {"cpu_max": (50, 100), "temp_max": (0, 110), "mem_max": (50, 99), "disk_max": (50, 98), "notify_level": (2, 3)}
    for k, v in d.items():
        if k not in DEFAULTS:
            continue
        if k in ranges:
            v = max(ranges[k][0], min(ranges[k][1], int(v)))
        elif k == "lang" and v not in idioma.LANGS or k == "theme" and v not in ("auto", "grafite", "preto", "floresta", "claro") or k == "notify" and not re.fullmatch(r"[a-z0-9_]{1,80}", str(v)):
            raise Fail(L("Pedido inválido.", "Invalid request."))
        elif k in ("online", "entity"):
            v = bool(v)
        elif k == "translate" and v not in ("off", "notes", "all"):
            raise Fail(L("Pedido inválido.", "Invalid request."))
        s.settings[k] = v
    s.put("settings", s.settings)
    idioma.use(s.settings["lang"])
    app["cache"] = (0, [], [])
    if s.settings["entity"] and {"entity", "lang", "notify_level"} & set(d):
        spawn(app, "publish", publish(app))
    elif had and not s.settings["entity"]:
        await unpublish(app)
    if {"lang", "translate", "online"} & set(d):
        app["translator"].rest = 0
        spawn(app, "house", house(app))
        if app["updates"].items is not None:
            app["ups"] = await asyncio.to_thread(app["updates"].view)
            spawn(app, "updates", updates(app))
    return s.settings


@api("phones")
async def phones(app, d, q):
    d = await app["house"].core("GET", "services")
    n = next((x["services"] for x in d if x.get("domain") == "notify"), {})
    return {"items": sorted(k for k in n if k.startswith("mobile_app_"))}


@api("system")
async def system(app, d, q):
    """Se o app aparece na barra lateral do Home Assistant (None quando não dá para saber)."""
    if isinstance(d.get("sidebar"), bool):
        await app["house"].call("POST", "/addons/self/options", {"ingress_panel": d["sidebar"]})
    try:
        return {"sidebar": (await app["house"].get("/addons/self/info")).get("ingress_panel")}
    except Fail:
        return {"sidebar": None}


ACTS = {"atualizou": "updated", "ligou": "turned on", "desligou": "turned off", "iniciou": "started", "parou": "stopped", "reiniciou": "restarted", "fez backup": "made a backup", "apagou o backup": "deleted the backup", "aplicou a sugestão do Supervisor": "applied the Supervisor suggestion",
        "recarregou": "reloaded", "limpou o histórico": "cleaned the history, keeping days:", "limpou os erros": "cleared the errors"}


@api("activity")
async def activity(app, d, q):
    return {"items": [{**x, "act": L(x["act"], ACTS.get(x["act"], x["act"])), "target": L("servidor", "the server") if x["target"] == "servidor" else x["target"]} for x in app["store"].q("SELECT * FROM log ORDER BY id DESC LIMIT 200")]}


@api("report")
async def report(app, d, q):
    """Resumo em texto para pedir ajuda: sem nomes de rede, endereços nem senhas."""
    st, l, day = app["state"], app["live"] or {}, app["day"]
    hw = app["host"].hardware()
    out = ["# Assis Monitor " + VERSION, "", f"- Home Assistant {(st.get('core') or {}).get('version')}, OS {(st.get('os') or {}).get('version')}, Supervisor {(st.get('supervisor') or {}).get('version')}", f"- {hw['cpu']}, {hw['cores']} CPU, {size(l.get('mem_total'))} RAM"]
    out += [f"- CPU {l['cpu']:.0f}%, {L('memória', 'memory')} {l['mem']:.0f}%, {L('disco', 'disk')} {l['disk']:.0f}%" + (f", {l['temp']:.0f} °C" if l.get("temp") else "")] if l else []
    out += [f"- 24 h: CPU {day['cpu']:.0f}%" + (f", {day['temp']:.0f} °C (max {day['tempx']:.0f} °C)" if day["temp"] else "")] if day.get("n") else []
    out += ["", "## " + L("Pontos de atenção", "Findings"), *[f"- [{f['level']}] {f['title']}: {f['why']}" for f in analise.findings(app)]]
    out += ["", "## " + L("Erros, últimas 24 horas", "Errors, last 24 hours"), *[f"- {e['day']}x {e['source']} {e['module']}: {e['text'][:240]}" for e in app["store"].errors(time.time() - 86400)[:25]]]
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "x.x.x.x", "\n".join(out))
    return {"text": re.sub(r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|[\w.+-]+@[\w-]+\.[\w.]+", "***", text)}


# ---------- servidor ----------
INDEX = (HERE / "web" / "index.html").read_text().replace("__V__", VERSION + ("-" + secrets.token_hex(3) if DEV else "")) if (HERE / "web" / "index.html").exists() else ""
CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"


@r.get("/")
async def index(q):
    return web.Response(text=INDEX, content_type="text/html", headers={"Cache-Control": "no-store", "Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer"})


@web.middleware
async def guard(q, handler):
    # Só o ingress do Home Assistant fala com o app; ele já exige login.
    if not DEV and q.remote != "172.30.32.2":
        return web.json_response({"error": L("Abra pelo Home Assistant.", "Open it from Home Assistant.")}, status=403)
    if q.method != "GET" and q.headers.get("X-Assis") != "1":
        return web.json_response({"error": L("Pedido inválido.", "Invalid request.")}, status=403)
    try:
        return await handler(q)
    except Fail as e:
        return web.json_response({"error": str(e)}, status=e.status)
    except (json.JSONDecodeError, TypeError, ValueError, KeyError) as e:
        log.warning("Pedido inválido em %s: %s", q.path[:40], type(e).__name__, exc_info=DEV)
        return web.json_response({"error": L("Pedido inválido.", "Invalid request.")}, status=400)


async def supervisor_session(app):
    app["sup"] = ClientSession(connector=supervisor_connector(), timeout=ClientTimeout(total=60))
    yield
    await app["sup"].close()


async def life(app):
    app["http"] = ClientSession(timeout=ClientTimeout(total=60))
    app["house"] = House(app["sup"])
    try:
        app["self"] = (await app["house"].get("/addons/self/info")).get("slug") or ""
    except Fail:
        pass
    awake(app)
    task = asyncio.create_task(clock(app))
    yield
    task.cancel()
    for t in list(app["tasks"].values()):
        t.cancel()
    close_minute(app)
    s = app["store"]
    s.flush()
    now = time.time()
    s.put("alive", now)
    s.put("bye", now)
    await app["http"].close()


def make():
    warnings.filterwarnings("ignore", "Changing state of started", DeprecationWarning)   # um processo só, um app só: o estado muda à vontade
    app = web.Application(middlewares=[guard], client_max_size=200_000)
    app["store"], app["host"], app["watch"], app["updates"] = Store(DATA), Host(str(DATA)), analise.Watch(), Updates(app)
    app["translator"], app["tradutor"] = Translator(app), os.environ.get("AM_TRADUTOR", "https://translate.googleapis.com")
    app.update(done={}, entity=None, state={}, live=None, trail=[], minute={"t": 0, "rows": []}, apps={"at": 0, "rows": {}}, counters={}, restarted={}, said={}, down={}, chatty={}, tasks={}, running={}, ups=None, latency=None, viewed=-1e9, tick=None, born=time.time(), cache=(0, [], []),
               self="", growing=[], heat=None, full_in=None, top_day=[], measuring=asyncio.Lock(), pause=float(os.environ.get("AM_PAUSE", 5)), rush=float(os.environ.get("AM_RUSH", 1)), github=os.environ.get("AM_GITHUB", "https://api.github.com"))
    idioma.use(app["store"].settings["lang"])
    app["day"], app["hour"] = app["store"].stats(86400), app["store"].stats(3600)
    app.add_routes(r)
    app.router.add_static("/", HERE / "web")
    app.cleanup_ctx.extend((supervisor_session, life))
    return app


async def address():
    """Na rede do servidor o app só escuta no endereço interno do Home Assistant, invisível para a rede de casa."""
    from casa import SUPERVISOR, TOKEN
    async with ClientSession(connector=supervisor_connector()) as http:
        for _ in range(30):
            try:
                async with http.get(SUPERVISOR + "/addons/self/info", headers={"Authorization": f"Bearer {TOKEN}"}, timeout=ClientTimeout(total=10)) as a:
                    d = (await a.json())["data"]
                    return d.get("ip_address") or "172.30.32.1", int(d["ingress_port"])
            except (ClientError, OSError, asyncio.TimeoutError, ValueError, KeyError, TypeError):
                await asyncio.sleep(2)
    raise SystemExit("O Supervisor não informou a porta do app.")


async def main():
    ip, port = await address()
    run = web.AppRunner(make(), access_log=None)
    await run.setup()
    await web.TCPSite(run, ip, port).start()
    log.info("Assis Monitor %s em funcionamento", VERSION)
    stop = asyncio.Event()
    import signal
    for x in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(x, stop.set)
    await stop.wait()
    await run.cleanup()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    asyncio.run(main())
