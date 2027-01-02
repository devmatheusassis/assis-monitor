"""Roda o Assis Monitor sem Home Assistant: kernel, Supervisor, Home Assistant e GitHub de mentira. Uso: python testes/simular.py [porta]"""
import asyncio
import json
import math
import os
import random
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from aiohttp import web

AQUI = Path(__file__).parent
AGORA = time.time()
GB = 1024 ** 3
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
# estado que os testes mudam
E = {"cpu": 41.0, "temp": 68.0, "mem": 58.0, "sidebar": False, "check": True, "chamadas": [], "avisos": [], "core": True, "logs_hora": True, "github": 0, "tradutor": "ok", "traduzidos": [], "job": None, "um_por_vez": 0, "max_juntos": 0, "zerar": set(), "entidades": {}, "backup": {}}
APPS = {
    "core_mosquitto": ("Mosquitto broker", "7.1.3", 0.4, 12e6), "a0d7b954_nodered": ("Node-RED", "20.1.0", 2.1, 210e6), "45df7312_zigbee2mqtt": ("Zigbee2MQTT", "2.7.0-1", 1.6, 160e6), "ccab4aaf_frigate": ("Frigate", "0.17.0", 17.5, 890e6),
    "5c53de3b_esphome": ("ESPHome Device Builder", "2026.12.1", 0.3, 240e6), "a0d7b954_vscode": ("Studio Code Server", "7.2.0", 5.4, 420e6), "assis_monitor": ("Assis Monitor", "1.0.0", 0.2, 38e6), "core_whisper": ("Whisper", "3.10.0", 0, 0)}
PARADO = {"core_whisper"}
UPS = [
    {"id": "update.home_assistant_core_update", "on": True, "name": "Home Assistant Core", "installed": "2026.12.2", "latest": "2026.12.4", "url": "https://www.home-assistant.io/latest-release-notes/", "features": 15},
    {"id": "update.home_assistant_operating_system_update", "on": False, "name": "Home Assistant Operating System", "installed": "18.3", "latest": "18.3", "url": "", "features": 27},
    {"id": "update.home_assistant_supervisor_update", "on": False, "name": "Home Assistant Supervisor", "installed": "2026.12.4", "latest": "2026.12.4", "url": "", "features": 1},
    {"id": "update.frigate_update", "on": True, "name": "Frigate", "installed": "0.17.0", "latest": "0.18.0", "url": None, "features": 29, "picture": "/api/hassio/addons/ccab4aaf_frigate/icon"},
    {"id": "update.solar_card_update", "on": True, "name": "Solar Card", "installed": "v2.1.0", "latest": "v2.1.1", "url": "https://github.com/exemplo/solar-card/releases/tag/v2.1.1", "features": 23},
    {"id": "update.heat_pump_update", "on": True, "name": "Heat Pump", "installed": "v1.4.0", "latest": "v1.4.2", "url": "https://github.com/exemplo/heat_pump/releases/tag/v1.4.2", "features": 23},
]
for u in UPS:
    u.update(busy=False, pct=None, skipped=None, picture=u.get("picture"))
NOTAS = {
    "home-assistant/core": [("2026.12.4", 2, "- Fix Tuya devices unavailable after token refresh timeout ([@ana] - [#160111]) ([tuya docs])\n- Bump aioesphomeapi to 45.1.0 ([@bia] - [#160112]) ([esphome docs])\n- Fix camera stream worker leaking memory ([@caio] - [#160113]) ([stream docs])\n\n[#160111]: https://github.com/x\n[tuya docs]: https://www.home-assistant.io/integrations/tuya/"),
                            ("2026.12.3", 6, "- Fix ONVIF event subscription ([@ana] - [#160001]) ([onvif docs])"), ("2026.12.2", 12, "- Fix old thing ([@x] - [#1]) ([hue docs])"), ("2027.1.0b1", 1, "- Beta only change")],
    "exemplo/solar-card": [("v2.1.1", 9, "## What's Changed\n* Fix rounding of energy totals by @ze in https://github.com/x/pull/3")],
    "exemplo/heat_pump": [("v1.4.2", 4, "## Fixes\n* Fixed KeyError 'compressor' when the pump is in standby"), ("v1.4.1", 8, "* Security: update a dependency with a known vulnerability")],
}
FRIGATE = "## 0.18.0\n### Breaking Changes\n- The detect configuration must be migrated before starting\n### Fixes\n- Fix ffmpeg process restart loop\n"
ERROS = [
    ("homeassistant.components.tuya.coordinator", "ERROR", "Timeout refreshing Tuya token, devices unavailable", 64, 60),
    ("custom_components.heat_pump.sensor", "ERROR", "Error updating heat pump: KeyError 'compressor'", 12, 900),
    ("homeassistant.components.automation.varanda", "WARNING", "Referenced entities light.varanda_antiga are missing or not currently available", 3, 7200),
    ("homeassistant.components.recorder.util", "WARNING", "The database is locked, retrying", 5, 5000),
    ("homeassistant.components.lg_thinq.climate", "ERROR", "Washer 'Lavanderia da Ana' at 192.168.0.77 answered oddly", 1, 3600),
    ("homeassistant.helpers.template", "WARNING", "Template variable warning: 'dict object' has no attribute 'power'", 9, 3000),
]


OFICIAL = {"component.hue.issues.old_bridge.title": ("The {name} bridge is too old", "A ponte {name} é antiga demais"), "component.hue.issues.old_bridge.fix_flow.step.confirm.description": ("Replace the [bridge](https://x.y) with a **new** one.", "Troque a [ponte](https://x.y) por uma **nova**."),
           "component.lg_thinq.exceptions.locked.message": ("The account is locked for {hours} hours", "A conta está bloqueada por {hours} horas")}


PT = {"Fix Tuya devices unavailable after token refresh timeout": "Corrige aparelhos Tuya indisponíveis após falha ao renovar o acesso", "Bump aioesphomeapi to 45.1.0": "Atualiza aioesphomeapi para 45.1.0", "Fix camera stream worker leaking memory": "Corrige vazamento de memória no vídeo das câmeras",
      "Fix ONVIF event subscription": "Corrige a assinatura de eventos ONVIF", "Fixed KeyError 'compressor' when the pump is in standby": "Corrigido KeyError 'compressor' com a bomba em espera"}


def tradutor():
    """Finge o tradutor online: marca cada linha para o teste reconhecer."""
    r = web.RouteTableDef()

    @r.post("/translate_a/single")
    async def t(q):
        if E["tradutor"] != "ok":
            return web.Response(status=302, headers={"Location": "/sorry"})
        ls = (await q.post())["q"].replace("\r", "").split("\n")
        E["traduzidos"] += ls
        d = json.dumps([[[PT.get(x, f"Traduzido: {x}") + ("\n" if i < len(ls) - 1 else ""), x, None] for i, x in enumerate(ls)], None, "en"]).encode()
        w = web.StreamResponse(headers={"Content-Type": "application/json"})   # em pedaços, como o tradutor de verdade
        await w.prepare(q)
        for p in (d[:20], d[20:]):
            await w.write(p)
            await asyncio.sleep(0.05)
        return w
    return r


def escrever(p, t):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(t))


class Kernel:
    """Finge /proc e /sys. Cada volta soma contadores conforme o uso pedido em E."""

    def __init__(self, base):
        self.p, self.s = base / "proc", base / "sys"
        self.c = [0] * 8
        self.net, self.disk, self.busy, self.oom = [10 ** 9, 10 ** 8], [10 ** 7, 10 ** 7], 0, 0
        for d, v in {"class/hwmon/hwmon0/name": "coretemp", "class/hwmon/hwmon0/temp1_label": "Package id 0", "class/hwmon/hwmon0/temp1_crit": 105000, "class/hwmon/hwmon1/name": "nvme", "class/hwmon/hwmon1/temp1_label": "Composite", "class/hwmon/hwmon1/temp1_input": 46850,
                     "class/net/enp1s0/device/vendor": "0x8086", "class/net/veth1/mtu": 1500, "class/net/lo/mtu": 1, "devices/system/cpu/cpu0/cpufreq/scaling_cur_freq": 2_400_000}.items():
            escrever(self.s / d, v)
        escrever(self.p / "cpuinfo", "processor : 0\nmodel name : Intel(R) N100\n")
        self.volta(1)

    def volta(self, dt=1.0):
        uso = max(0, min(100, E["cpu"] + random.uniform(-3, 3)))
        t = int(400 * dt)
        self.c[0] += int(t * uso / 100)
        self.c[3] += t - int(t * uso / 100)
        self.net[0] += int(420_000 * dt)
        self.net[1] += int(90_000 * dt)
        self.disk[1] += int(900 * dt)
        self.busy += int(120 * dt)
        cpus = "".join(f"cpu{i} 1 1 1 1 1 1 1 1 0 0\n" for i in range(4))
        escrever(self.p / "stat", "cpu  " + " ".join(map(str, self.c)) + " 0 0\n" + cpus + f"btime {int(AGORA - 9 * 86400)}\n")
        total = 8 * GB // 1024
        escrever(self.p / "meminfo", f"MemTotal: {total} kB\nMemFree: 100 kB\nMemAvailable: {int(total * (1 - E['mem'] / 100))} kB\nSwapTotal: 1000000 kB\nSwapFree: 930000 kB\n")
        escrever(self.p / "loadavg", f"{uso / 25:.2f} 1 1 1/900 1")
        escrever(self.p / "uptime", f"{time.time() - AGORA + 9 * 86400:.2f} 1")
        escrever(self.p / "vmstat", f"nr 1\noom_kill {self.oom}\n")
        escrever(self.p / "net/dev", f"h\nh\n    lo: 9 1 0 0 0 0 0 0 9 1 0 0 0 0 0 0\nenp1s0: {self.net[0]} 1 0 0 0 0 0 0 {self.net[1]} 1 0 0 0 0 0 0\n veth1: 999999999 1 0 0 0 0 0 0 9 1 0 0 0 0 0 0\n")
        escrever(self.p / "diskstats", f"   8 0 sda 1 0 {self.disk[0]} 1 1 0 {self.disk[1]} 1 0 {self.busy} 1 0 0 0 0\n   8 1 sda1 1 0 99999999 1 1 0 9 1 0 9 1\n")
        escrever(self.s / "class/hwmon/hwmon0/temp1_input", int((E["temp"] + random.uniform(-1, 1)) * 1000))


def supervisor():
    r = web.RouteTableDef()
    ok = lambda d=None: web.json_response({"result": "ok", "data": d or {}})
    nao = lambda m, s=400: web.json_response({"result": "error", "message": m}, status=s)
    cont = {}

    def app(slug):
        n, v, _, _ = APPS[slug]
        nova = {"ccab4aaf_frigate": "0.18.0"}.get(slug, v)
        return {"slug": slug, "name": n, "version": v, "version_latest": nova, "update_available": nova != v, "state": "stopped" if slug in PARADO else "started", "icon": True, "description": "", "url": ""}

    def stats(slug, uso, mem, q):
        c = cont.setdefault(slug, {"t": time.time(), "cpu": 10 ** 9, "sys": 10 ** 12})
        if slug in E["zerar"]:
            E["zerar"].discard(slug)
            c["cpu"] = 1000
            return ok({"cpu_usage": 1000, "cpu_system_usage": int(c["sys"]), "cpu_percent": None, "memory_usage": int(mem), "network_rx": 0, "network_tx": 0, "blk_read": 0, "blk_write": 0})
        dt = max(0.001, time.time() - c["t"])
        c["t"] = time.time()
        c["sys"] += dt * 4e9
        c["cpu"] += dt * 4e9 * uso / 100
        return ok({"cpu_usage": int(c["cpu"]), "cpu_system_usage": int(c["sys"]), "cpu_percent": None if "one_shot" in q.query else uso, "memory_usage": int(mem), "network_rx": int(c["sys"] / 1e6), "network_tx": int(c["sys"] / 4e6), "blk_read": 0, "blk_write": int(c["sys"] / 2e5) if slug == "core" else 0})

    @r.get("/addons")
    async def lista(q):
        return ok({"addons": [app(s) for s in APPS]})

    @r.get("/addons/{slug}/info")
    async def um(q):
        s = q.match_info["slug"]
        if s == "self":
            return ok({"slug": "assis_monitor", "ingress_panel": E["sidebar"], "ip_address": "127.0.0.1", "ingress_port": 0})
        return ok({**app(s), "boot": "manual" if s in PARADO else "auto", "watchdog": s != "a0d7b954_nodered", "boot_config": "auto", "rating": 6, "ingress": True})

    @r.get("/{tipo:addons/[^/]+|core|supervisor|dns|audio|multicast|observer|cli}/stats")
    async def uso(q):
        E["um_por_vez"] += 1
        E["max_juntos"] = max(E["max_juntos"], E["um_por_vez"])
        await asyncio.sleep(0.002)
        E["um_por_vez"] -= 1
        s = q.match_info["tipo"].split("/")[-1]
        if s in APPS:
            return stats(s, APPS[s][2] * random.uniform(.9, 1.1), APPS[s][3], q)
        c, m = {"core": (8.6, 780e6), "supervisor": (1.2, 190e6)}.get(s, (0.1, 20e6))
        return stats(s, c, m, q)

    @r.get("/{k:host|os|core|supervisor|resolution|network|jobs}/info")
    async def info(q):
        return ok({"host": {"operating_system": "Home Assistant OS 18.3", "kernel": "6.12.60-haos", "hostname": "homeassistant", "disk_life_time": 7, "dt_synchronized": True, "startup_time": 19.4, "timezone": "America/Sao_Paulo"}, "os": {"version": "18.3", "version_latest": "18.3", "board": "generic-x86-64", "data_disk": "Disco"},
                   "core": {"version": "2026.12.2", "version_latest": "2026.12.4"}, "supervisor": {"version": "2026.12.4", "version_latest": "2026.12.4", "channel": "stable", "healthy": True}, "network": {"host_internet": True, "interfaces": [{"interface": "enp1s0", "type": "ethernet", "connected": True, "ipv4": {"address": ["192.168.0.10/24"]}}]},
                   "resolution": {"issues": [{"uuid": "i1", "type": "mount_failed", "context": "mount", "reference": "nas"}], "suggestions": [{"uuid": "s1", "type": "execute_reload", "context": "mount", "reference": "nas"}], "unhealthy": [], "unsupported": []}, "jobs": {"jobs": [E["job"]] if E["job"] else []}}[q.match_info["k"]])

    @r.get("/{src:.+}/logs{boot:(?:/boots/-?\\d+)?}")
    async def logs(q):
        s, faixa = q.match_info["src"].split("/")[-1], q.headers.get("Range", "")
        if faixa.startswith("realtime=") and not E["logs_hora"]:
            return web.Response(status=400, text="não aceito")
        t = datetime.now(timezone.utc)
        h = t.isoformat(sep=" ", timespec="milliseconds")
        v = lambda ident, m: f"{h} homeassistant {ident}: {m}" if "verbose" in q.query or s == "host" else m
        loc = t.strftime("%Y-%m-%d %H:%M:%S")
        L_ = {"host": [v("kernel", "usb 1-2: USB disconnect, device number 4"), v("kernel", "audit: type=1400 error in nothing"), v("systemd[1]", "Started Session 4 of User root.")],
              "ccab4aaf_frigate": [v("addon_ccab4aaf_frigate[901]", f"{loc} INFO detector iniciado")] + [v("addon_ccab4aaf_frigate[901]", f"[{loc}] ffmpeg.garagem.detect ERROR : rtsp://admin:segredo123@192.168.0.{40 + i}:554/live: Invalid data found when processing input") for i in range(3)],
              "supervisor": [v("hassio_supervisor[700]", f"{loc}.100 INFO (MainThread) [supervisor.api] ok"), v("hassio_supervisor[700]", f"{loc}.200 WARNING (MainThread) [supervisor.mounts.manager] Mount nas failed to connect")],
              "core": [f"{loc}.{i:03} {'ERROR' if i % 9 == 0 else 'INFO'} (MainThread) [homeassistant.components.tuya] {'Timeout refreshing Tuya token' if i % 9 == 0 else ['Received update', 'Setup finished', 'Polling devices', 'State written'][i % 4]} {i}" for i in range(60)]}
        return web.Response(text="\n".join(L_.get(s, [v(s, "tudo certo, 0 errors")])) + "\n")

    @r.get("/host/disks/default/usage")
    async def disco(q):
        return ok({"id": "root", "total_bytes": 238 * GB, "used_bytes": 96 * GB, "children": [{"id": "backup", "used_bytes": 38 * GB}, {"id": "system", "used_bytes": 24 * GB}, {"id": "media", "used_bytes": 17 * GB}, {"id": "addons_data", "used_bytes": 11 * GB}, {"id": "homeassistant", "used_bytes": 5 * GB}, {"id": "ssl", "used_bytes": 9000}]})

    @r.post("/core/check")
    async def check(q):
        return ok() if E["check"] else nao("Invalid config for 'sensor' at configuration.yaml, line 12")

    @r.get("/core/api/")
    async def vivo(q):
        return web.json_response({"message": "API running."}) if E["core"] else web.Response(status=502)

    @r.post("/core/api/template")
    async def modelo(q):
        t = (await q.json())["template"]
        return web.Response(text=json.dumps(UPS if "states.update" in t else ["Ronda da noite"], ensure_ascii=False))

    @r.get("/core/api/services")
    async def servicos(q):
        return web.json_response([{"domain": "notify", "services": {"mobile_app_celular_ana": {}, "notify": {}}}])

    @r.post("/core/api/states/{e}")
    async def entidade(q):
        E["entidades"][q.match_info["e"]] = await q.json()
        return web.json_response({})

    @r.delete("/core/api/states/{e}")
    async def sem_entidade(q):
        return web.json_response({"message": "Entity removed."} if E["entidades"].pop(q.match_info["e"], None) else {"message": "Entity not found."}, status=200)

    @r.post("/core/api/services/{d}/{s}")
    async def servico(q):
        d, s, b = q.match_info["d"], q.match_info["s"], await q.json()
        E["chamadas"].append((f"{d}.{s}", b))
        if d in ("notify", "persistent_notification"):
            E["avisos"].append((s, b))
        if d == "update":
            u = next(x for x in UPS if x["id"] == b["entity_id"])
            if b["entity_id"] in E.get("recusa", ()):
                return web.json_response({"message": "Error creating backup: Backup manager busy: create_backup"}, status=500)
            if E.get("falha"):
                return web.json_response({"message": E["falha"]}, status=500) if isinstance(E["falha"], str) else web.Response(status=500)
            u.update(installed=u["latest"], on=False)
        return web.json_response([])

    @r.get("/core/websocket")
    async def ws(q):
        w = web.WebSocketResponse()
        await w.prepare(q)
        await w.send_json({"type": "auth_required"})
        await w.receive_json()
        await w.send_json({"type": "auth_ok"})
        async for m in w:
            c = json.loads(m.data)
            k, now = c["type"], time.time()
            assert not k.startswith(("supervisor/", "hassio/"))
            local = {"hassio.local": {"size": 4_100_000_000, "protected": True}}
            res = {"system_log/list": lambda: [{"name": n, "message": [t], "level": lv, "source": ["x.py", 1], "timestamp": now - ha, "exception": "Traceback (most recent call last):\n  File \"x.py\"\nKeyError: 'compressor'" if "Key" in t else "", "count": q_, "first_occurred": AGORA - 80000} for n, lv, t, q_, ha in ERROS],
                   "repairs/list_issues": lambda: {"issues": [{"domain": "homeassistant", "issue_domain": "met", "issue_id": "x", "severity": "warning", "ignored": False}, {"domain": "hue", "issue_domain": "hue", "issue_id": "old_bridge", "translation_key": "old_bridge", "translation_placeholders": {"name": "Sala"}, "severity": "warning", "ignored": False, "is_fixable": True}]},
                   "config_entries/get": lambda: [{"entry_id": "e1", "domain": "ipp", "title": "Impressora", "state": "setup_retry", "reason": "Timeout connecting to 192.168.0.44", "disabled_by": None}, {"entry_id": "e2", "domain": "tuya", "title": "Tuya", "state": "loaded", "reason": None, "disabled_by": None},
                                                {"entry_id": "e3", "domain": "lg_thinq", "title": "Lavadora", "state": "setup_error", "reason": "The account is locked", "disabled_by": None, "error_reason_translation_key": "locked", "error_reason_translation_domain": "lg_thinq", "error_reason_translation_placeholders": {"hours": 2}}],
                   "frontend/get_translations": lambda: {"resources": {k: v[c["language"] == "pt-BR"] for k, v in OFICIAL.items() if f".{c['category']}." in k and k.split(".")[1] in c["integration"]}},
                   "recorder/info": lambda: {"backlog": 3, "recording": True, "migration_in_progress": False, "db_in_default_location": True},
                   "backup/info": lambda: {"agent_errors": {}, "last_attempted_automatic_backup": iso(AGORA - 30000), "last_completed_automatic_backup": iso(AGORA - 29000), "next_automatic_backup": iso(AGORA + 56000), "state": "idle", **E["backup"],
                                           "backups": [{"backup_id": f"b{i}", "name": n, "date": iso(AGORA - d), "agents": a, "addons": [{}] * 8, "folders": ["share"], "homeassistant_included": h, "homeassistant_version": "2026.12.2" if h else None, "database_included": h, "failed_addons": [], "failed_folders": [], "with_automatic_settings": au}
                                                       for i, n, d, a, h, au in BACKUPS(local)]},
                   "backup/config/info": lambda: {"config": {"create_backup": {"agent_ids": ["hassio.local"], "password": "nao-pode-vazar"}}},
                   "backup/generate_with_automatic_settings": lambda: (FEITOS.append(1), {"backup_job_id": "j"})[1], "backup/delete": lambda: (APAGADOS.append(c["backup_id"]), {"agent_errors": {}})[1], "update/release_notes": lambda: FRIGATE if "frigate" in c["entity_id"] else "Notas"}.get(k)
            await w.send_json([{"id": c["id"], "type": "result", "success": True, "result": res()}] if res else {"id": c["id"], "type": "result", "success": False, "error": {"message": "desconhecido"}})
        return w

    @r.post("/{resto:.+}")
    async def resto(q):
        b = await q.json() if q.can_read_body else None
        p = "/" + q.match_info["resto"]
        E["chamadas"].append((p, b))
        if p == "/addons/self/options":
            E["sidebar"] = b["ingress_panel"]
        if p.endswith("/start"):
            PARADO.discard(p.split("/")[2])
        if p.endswith("/stop"):
            PARADO.add(p.split("/")[2])
        return ok()
    return r


FEITOS, APAGADOS = [], []


def BACKUPS(local):
    b = [(1, "Automatic backup 2026.12.2", 30000, local, True, True), (2, "Automatic backup 2026.12.2", 116000, local, True, True), (3, "Antes de mexer no Node-RED", 400000, local, False, False)]
    return [(9, "Automatic backup 2026.12.2", 0, local, True, True)] * bool(FEITOS) + [x for x in b if f"b{x[0]}" not in APAGADOS]


def github():
    r = web.RouteTableDef()

    @r.get("/repos/{a}/{b}/releases")
    async def rel(q):
        E["github"] += 1
        n = NOTAS.get(f"{q.match_info['a']}/{q.match_info['b']}")
        return web.json_response([{"tag_name": t, "body": b, "published_at": iso(AGORA - d * 86400), "draft": False} for t, d, b in n] if n else {"message": "Not Found"}, status=200 if n else 404)
    return r


def passado(pasta):
    """Nove dias de histórico, com dois picos."""
    from banco import APP, COLS, Store
    s, rnd, now = Store(pasta), random.Random(7), int(time.time()) // 60 * 60
    picos = [(now - 5 * 3600, 14, "ccab4aaf_frigate"), (now - 15 * 3600, 9, "5c53de3b_esphome")]
    linha = {}
    for i in range(6 * 1440 + 700, 0, -1):
        t = now - i * 60
        h = (t % 86400) / 86400
        dia = 34 + 12 * math.sin((h - .3) * 2 * math.pi) + rnd.gauss(0, 2)
        for ini, dur, _ in picos:
            if ini <= t < ini + dur * 60:
                dia = 93 + rnd.gauss(0, 2)
        linha["temp"] = linha.get("temp", 60) * .8 + (45 + .42 * dia) * .2
        r = {"cpu": min(100, max(4, dia)), "cpux": min(100, dia + abs(rnd.gauss(8, 5))), "temp": linha["temp"], "tempx": linha["temp"] + 2, "mem": 57 + 2 * math.sin(i / 300), "swap": 7, "load": dia / 25, "busy": 8 + abs(rnd.gauss(0, 4)), "rd": 2e4, "wr": 4e5 + 1e5 * rnd.random(), "rx": 3e5 + 2e5 * rnd.random() + 1e5 * math.sin(i / 200), "tx": 9e4 + 3e4 * rnd.random(), "disk": 41 - i / 9000, "lat": 18 + abs(rnd.gauss(0, 6))}
        s.minutes.append((t, *(r[c] for c in COLS)))
        if i % 2 == 0 and i < 3 * 1440:
            for slug, (_, _, c, m) in {**APPS, "core": (0, 0, 8.6, 780e6), "supervisor": (0, 0, 1.2, 190e6)}.items():
                alto = next((68 for ini, dur, q in picos if q == slug and ini <= t < ini + dur * 60), None)
                if m:
                    s.apps.append((t, slug, *({"cpu": alto or c * rnd.uniform(.8, 1.2), "mem": m, "rx": 4e4 if "frigate" in slug else 900, "tx": 700, "rd": 0, "wr": 2e5 if slug == "core" else 800}[x] for x in APP)))
    s.tidy(time.time())
    s.begin("cpu", picos[0][0], 97, {"row": {"cpu": 95, "temp": 84}, "tops": [{"slug": "ccab4aaf_frigate", "v": 68.2, "base": 17.5}, {"slug": "core", "v": 9.1, "base": 8.6}], "near": {}, "autos": ["Ronda da noite"]}, picos[0][0] + 840)
    s.begin("cpu", picos[1][0], 96, {"row": {"cpu": 94, "temp": 82}, "tops": [{"slug": "5c53de3b_esphome", "v": 71.0, "base": .3}, {"slug": "ccab4aaf_frigate", "v": 17.9, "base": 17.5}], "near": {}, "autos": []}, picos[1][0] + 540)
    s.begin("crash", now - 2.2 * 86400, None, {"off": 1500, "cpu": 38, "temp": 61}, now - 2.2 * 86400 + 1500)
    s.db.close()


def historico(p):
    """Banco do Home Assistant com entidades mais e menos agitadas."""
    db = sqlite3.connect(p)
    db.executescript("PRAGMA journal_mode=WAL; CREATE TABLE states_meta(metadata_id INTEGER PRIMARY KEY, entity_id TEXT); CREATE TABLE states(state_id INTEGER PRIMARY KEY, metadata_id INTEGER, last_updated_ts REAL);")
    ent = [("sensor.tomada_bancada_potencia", 40), ("sensor.inversor_potencia_instantanea", 28), ("sensor.garagem_movimento_fps", 12), ("sensor.sala_temperatura", 2), ("light.varanda", 1)]
    db.executemany("INSERT INTO states_meta VALUES(?,?)", [(i, n) for i, (n, _) in enumerate(ent, 1)])
    ids = [i for i, (_, w) in enumerate(ent, 1) for _ in range(w)]
    rnd = random.Random(3)
    db.executemany("INSERT INTO states(metadata_id,last_updated_ts) VALUES(?,?)", [(rnd.choice(ids), AGORA - 36000 + i * 1.8) for i in range(20000)])
    db.commit()
    db.close()


async def servir(rotas, porta=0):
    app = web.Application()
    app.add_routes(rotas)
    run = web.AppRunner(app)
    await run.setup()
    await web.TCPSite(run, "127.0.0.1", porta).start()
    return run, run.addresses[0][1]


async def ligar(pasta, porta=0, antes=True, ritmo=True):
    base = Path(pasta)
    k = Kernel(base)
    (base / "ha").mkdir()
    historico(base / "ha/home-assistant_v2.db")
    _, sup = await servir(supervisor())
    _, git = await servir(github())
    _, trad = await servir(tradutor())
    os.environ.update(AM_DEV="1", AM_DATA=str(base / "data"), AM_CONFIG=str(base / "ha"), AM_PROC=str(base / "proc"), AM_SYS=str(base / "sys"), AM_SUPERVISOR=f"http://127.0.0.1:{sup}", AM_GITHUB=f"http://127.0.0.1:{git}", AM_TRADUTOR=f"http://127.0.0.1:{trad}", AM_TICK="1", AM_PAUSE="0.05", AM_RUSH="0.02", SUPERVISOR_TOKEN="teste")
    sys.path.insert(0, str(AQUI.parent / "assis_monitor"))
    if antes:
        passado(base / "data")
    import app
    import coleta
    from types import SimpleNamespace
    livre = lambda _: SimpleNamespace(f_blocks=238 * 262144, f_bfree=int(238 * 262144 * (1 - E.get("disk", 40) / 100)), f_bavail=int(238 * 262144 * (1 - E.get("disk", 40) / 100)), f_frsize=4096)
    coleta.os = SimpleNamespace(**{k: getattr(os, k) for k in dir(os)} | {"statvfs": livre})

    async def girar():
        while True:
            k.volta(1)
            await asyncio.sleep(1)
    if ritmo:
        asyncio.get_running_loop().girar = asyncio.create_task(girar())
    run = web.AppRunner(app.make(), access_log=None)
    await run.setup()
    await web.TCPSite(run, "127.0.0.1", porta).start()
    return app, run, k


async def main():
    with tempfile.TemporaryDirectory() as t:
        porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8099
        await ligar(t, porta)
        print(f"http://localhost:{porta}", flush=True)
        await asyncio.Event().wait()


if __name__ == "__main__":
    E["recusa"] = {"update.heat_pump_update"}
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
