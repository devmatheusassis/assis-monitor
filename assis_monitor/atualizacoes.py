"""Atualizações: o que muda entre a versão instalada e a nova, e se isso resolve os erros registrados aqui."""
import asyncio
import json
import logging
import re
import time

from aiohttp import ClientError, ClientTimeout

from conhecimento import explain, match
from idioma import L, join

log = logging.getLogger("atualizacoes")
GITHUB = re.compile(r"github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?(?:/|$)")
FIX = re.compile(r"\b(fix(e[sd]|ing)?|bug ?fix(es)?|resolve[sd]?|correct(s|ed)?|prevent(s)?|avoid(s)?|handle(s)?|repair(s|ed)?|crash(es)?|leak|regression|revert(s|ed)?|corrige|corrigido|conserta|correção)\b", re.I)
SECURITY = re.compile(r"\bsecurity\b(?! (camera|system|panel|alarm|card|devices?))|vulnerab|\bCVE-\d|\bGHSA-|\bXSS\b|segurança crítica", re.I)
BREAK = re.compile(r"breaking.?change|\bbreaking\b|backwards?.incompatible|no longer (supports?|works?)|⚠|🚨|migration required|must (be )?(migrate|reconfigur)|minimum (required )?(home assistant|ha) version|mudança incompatível", re.I)
STOP = set("""the and for with from that this when not are was has have been into home assistant error errors failed failure failing update updating updated fix fixes fixed while during after before other some integration
component components custom none true false unexpected exception could cannot unable using used does more than only also over line file data device devices sensor entity entities config configuration setup set get while return value values type int str list bump docs""".split())
CORE_IDS = {"home_assistant_core_update": "core", "home_assistant_operating_system_update": "os", "home_assistant_supervisor_update": "supervisor"}
REPOS = {"core": "home-assistant/core", "os": "home-assistant/operating-system", "supervisor": "home-assistant/supervisor"}
QUERY = """{% set ns=namespace(l=[]) %}{% for s in states.update %}{% set a=s.attributes %}{% set ns.l = ns.l + [{'id':s.entity_id,'on':s.state=='on','name':a.get('title') or a.get('friendly_name') or s.name,
'installed':a.get('installed_version'),'latest':a.get('latest_version'),'url':a.get('release_url'),'busy':a.get('in_progress'),'pct':a.get('update_percentage'),'features':a.get('supported_features',0)|int(0),
'skipped':a.get('skipped_version'),'picture':a.get('entity_picture')}] %}{% endfor %}{{ ns.l|to_json }}"""


def version(v):
    m = re.match(r"^[vV]?(\d+(?:\.\d+)*)(.*)$", str(v or "").strip())
    return (tuple(int(x) for x in m[1].split(".")), m[2]) if m and len(m[1]) < 24 else None


def beta(v):
    p = version(v)
    return bool(p and re.search(r"(a|b|rc|beta|alpha|dev)\d*", p[1], re.I))


def between(v, old, new):
    a, b, c = version(v), version(old), version(new)
    return bool(a and b and c and b[0] < a[0] <= c[0] and (not beta(v) or beta(new)))


def tidy(line):
    line = re.sub(r"<!--.*?-->|<[^>]{1,300}>", "", line)
    line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
    line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
    line = re.sub(r"\s*\(\[?@[\w-]+\]?\s*-\s*\[?#\d+\]?\)|\s*\(\[?#\d+\]?\)|\s*\bby @\S+( in \S+)?|https?://\S+", "", line)
    line = re.sub(r"\[([\w .:#@-]+)\]", r"\1", line)
    return re.sub(r"[*`]{1,3}|(?<!\w)_{1,2}(?=\w)|(?<=\w)_{1,2}(?!\w)", "", line).strip(" -•*+\t").strip()


def brief(line):
    """Sem o "(tuya docs)" do fim, que serve à análise mas não a quem lê."""
    return re.sub(r"(\s*[(\[][\w .&/-]{1,60} docs[)\]],?)+$", "", line)


def lines_of(text):
    out, head = [], ""
    for raw in (text or "").splitlines()[:1500]:
        s = raw.strip()
        if s.startswith("#"):
            head = tidy(s.lstrip("# "))
            continue
        t = tidy(s)
        if len(t) > 3 and not re.fullmatch(r"[-=|: ]+", t) and not re.match(r"^\[[^\]]+\]:", s):
            out.append({"t": t[:300], "h": head[:60]})
    return out[:600]


def words(s):
    return {w for w in re.findall(r"[a-z][a-z_]{3,}", s.lower()) if w not in STOP}


def domain_of(err):
    """Integração de onde veio o erro, ou None."""
    m = re.search(r"(?:homeassistant\.components|custom_components)\.(\w+)", err["module"] or "")
    return m[1] if m else None


def is_custom(err):
    return "custom_components." in (err["module"] or "")


def mentions(line, domain):
    d = re.escape(domain).replace("_", "[ _-]?")
    return bool(re.search(rf"\b{d}\b", line, re.I))


def slugs(u):
    """Nomes pelos quais esta atualização pode ser reconhecida nos erros."""
    repo = GITHUB.search(u.get("url") or "")
    names = {u["id"].split(".", 1)[1], u["name"], repo[1].split("/")[1] if repo else ""}
    norm = lambda s: re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return {re.sub(r"_(update|atualizacao|integration|component)(_\d+)?$|^(ha|hass|homeassistant)_", "", norm(n)) for n in names if n}


def solves(u, notes, errors):
    """Erros daqui que as novidades citam. Só afirma o que uma linha das novidades sustenta."""
    out = []
    for e in errors:
        dom, words_e = domain_of(e), words(e["text"])
        if u["kind"] == "core":
            if not dom or is_custom(e):
                continue
            cand = [n for n in notes if mentions(n["t"], dom)]
        elif u["kind"] == "addon":
            if e["source"] != u.get("slug"):
                continue
            cand = notes
        elif u["kind"] == "custom":
            if not is_custom(e) or not dom or dom not in slugs(u):
                continue
            cand = notes
        elif u["kind"] in ("os", "supervisor"):
            if e["source"] != {"os": "host"}.get(u["kind"], u["kind"]):
                continue
            cand = notes
        else:
            continue
        best = None
        for n in cand:
            if not FIX.search(n["t"]) and not FIX.search(n["h"]):
                continue
            common = (words_e & words(n["t"])) - ({dom} if dom else set())
            score = len(common)
            if u["kind"] != "core" and not score:
                continue
            if best is None or score > best[0]:
                best = (score, n["t"])
        if best:
            out.append({"sig": e["sig"], "error": e["text"][:220], "count": e["day"] or e["count"], "line": best[1], "sure": best[0] >= 2, "domain": dom or e["source"]})
    return sorted(out, key=lambda x: (not x["sure"], -x["count"]))[:12]


def jump(old, new):
    a, b = version(old), version(new)
    if not a or not b:
        return None
    x, y = (a[0] + (0, 0, 0))[:3], (b[0] + (0, 0, 0))[:3]
    return "major" if x[0] != y[0] else "minor" if x[1] != y[1] else "patch"


def review(u, notes, errors, published=None):
    """Parecer: atualizar já, pode atualizar, atualizar com cuidado ou esperar."""
    ls = notes or []
    fixes, sec, brk = [n["t"] for n in ls if FIX.search(n["t"])], [n["t"] for n in ls if SECURITY.search(n["t"])], [n["t"] for n in ls if BREAK.search(n["t"]) or BREAK.search(n["h"])]
    sol, j = solves(u, ls, errors), jump(u["installed"], u["latest"])
    if u["kind"] == "core" and j != "patch":   # no Core o ano muda sem significado; a versão mensal é que traz mudanças
        j = "monthly"
    fresh = published and time.time() - published < 3 * 86400
    sure = [s for s in sol if s["sure"]]
    if beta(u["latest"]):
        verdict, why = "wait", L("É uma versão de teste.", "It’s a test version.")
    elif sec:
        verdict, why = "now", L("Traz correção de segurança.", "Includes a security fix.")
    elif sure and not brk:
        n = len(sure)
        verdict, why = "now", L(f"Parece corrigir {'um erro que acontece' if n == 1 else f'{n} erros que acontecem'} aqui.", f"Seems to fix {'an error' if n == 1 else f'{n} errors'} happening here.")
    elif j == "monthly" and fresh:
        verdict, why = "wait", L("Versão mensal com menos de 3 dias. As primeiras correções costumam sair logo.", "Monthly version less than 3 days old. The first fixes usually come soon after.")
    elif brk or j in ("major", "monthly"):
        verdict, why = "care", L("Traz mudanças que podem exigir ajustes. Leia os avisos antes.", "Has changes that may need adjustments. Read the warnings first.") if brk else L("É uma mudança grande de versão. Leia as novidades antes.", "It’s a big version change. Read the release notes first.")
    elif not ls:
        verdict, why = "ok", L("As novidades não foram publicadas ou não pude ler. Com backup, o risco é baixo.", "The release notes weren’t published or I couldn’t read them. With a backup, the risk is low.")
    else:
        verdict, why = "ok", L("Atualização pequena, sem aviso de mudança importante.", "Small update, with no warning of important changes.")
    return {"verdict": verdict, "why": why, "jump": j, "fixes": len(fixes), "fix_lines": fixes[:60], "security": sec[:10], "breaking": brk[:20], "solves": sol, "read": bool(ls), "published": published}


# Supervisor primeiro, porque instala as outras; personalizadas antes do Core, para já serem compatíveis; o sistema por último, porque reinicia tudo
STEP = {"supervisor": 0, "addon": 1, "custom": 2, "core": 3, "os": 4}


def plan(items):
    """Quando fazer cada uma (agora, pode, depois), por quê, e em que ordem."""
    core = next((u for u in items if u["kind"] == "core" and not u["skipped"]), None)
    for u in items:
        v, fresh = u["verdict"], u["published"] and time.time() - u["published"] < 3 * 86400
        u["when"] = {"now": "now", "ok": "can"}.get(v, "later")
        if u["skipped"]:
            u["when"], u["timing"] = "later", L("Você escolheu pular esta versão. Só atualize se mudar de ideia.", "You chose to skip this version. Only update if you change your mind.")
        elif v == "now":
            u["timing"] = L("Vale a pena agora.", "Worth doing now.") + " " + u["why"] + (L(" Leia antes os avisos de mudança.", " Read the change warnings first.") if u["breaking"] else "")
        elif v == "ok" and u["kind"] == "custom" and core and core["verdict"] == "now":
            u["when"], u["timing"] = "now", L("Vale a pena agora, junto com o Home Assistant: o mesmo reinício serve para os dois.", "Worth doing now, along with Home Assistant: one restart covers both.")
        elif v == "ok":
            u["timing"] = L("Pode ser agora ou depois: o risco é baixo e não há urgência.", "Now or later: the risk is low and there is no rush.")
        elif v == "wait" and beta(u["latest"]):
            u["timing"] = L("Melhor depois: espere a versão final.", "Better later: wait for the final version.")
        elif v == "wait":
            d = time.localtime(u["published"] + 3 * 86400)
            u["timing"] = L(f"Melhor depois de {d.tm_mday:02}/{d.tm_mon:02}, quando as primeiras correções já devem ter saído.", f"Better after {d.tm_year}-{d.tm_mon:02}-{d.tm_mday:02}, when the first fixes should be out.")
        else:
            u["timing"] = L("Melhor depois, em um dia com tempo para ler os avisos, testar e voltar atrás se precisar.", "Better later, on a day with time to read the warnings, test and roll back if needed.") + (L(" A versão tem menos de 3 dias, mais um motivo para esperar.", " The version is less than 3 days old, one more reason to wait.") if fresh else "")
        u["place"] = {"supervisor": L("Vem antes das outras, porque é ele que instala as demais.", "Goes before the others, because it installs the rest."), "addon": L("Os apps são independentes: só o próprio app reinicia.", "Apps are independent: only the app itself restarts."),
                      "custom": L("Vem antes do Home Assistant, para já estar compatível quando ele mudar.", "Goes before Home Assistant, so it’s already compatible when it changes."), "core": L("Vem depois dos apps e das integrações personalizadas. O Home Assistant reinicia.", "Goes after the apps and custom integrations. Home Assistant restarts."),
                      "os": L("Fica por último, porque reinicia o servidor inteiro.", "Goes last, because it restarts the whole server.")}[u["kind"]]
    rank = {"now": 0, "can": 1, "later": 2}
    items.sort(key=lambda u: (bool(u["skipped"]), rank[u["when"]], STEP[u["kind"]], u["name"].lower()))
    for i, u in enumerate(items, 1):
        u["order"] = None if u["skipped"] else i
    return items


def before(app):
    """O que resolver antes de começar a atualizar."""
    st, out, row = app["state"], [], app["live"] or {}
    b = st.get("backup")
    last = max((x["at"] for x in b["items"] if x["complete"]), default=None) if b else None
    if b and (not last or time.time() - last > 86400):
        out.append({"id": "backup", "t": L("Faça um backup completo: o último tem mais de 24 horas.", "Make a full backup: the last one is over 24 hours old.") if last else L("Faça um backup completo: não há nenhum.", "Make a full backup: there is none.")})
    if (row.get("disk") or 0) >= 90:
        out.append({"id": "disk", "t": L("Libere espaço no disco: uma atualização pode falhar com ele quase cheio.", "Free up disk space: an update can fail when it’s almost full.")})
    if "cpu" in app["watch"].open or "temp" in app["watch"].open:
        out.append({"id": "busy", "t": L("Espere o pico de agora passar: atualizar usa bastante processador.", "Wait for the current spike to pass: updating uses a lot of CPU.")})
    return out


def refusal(e):
    """Por que a instalação falhou: o motivo do Home Assistant e, quando reconheço, o que fazer."""
    said = getattr(e, "said", "")
    if not said:
        return L("O Home Assistant não conseguiu instalar e não disse o motivo. Veja em Registros → Home Assistant.", "Home Assistant couldn’t install it and gave no reason. See Logs → Home Assistant.")
    if re.search(r"backup", said, re.I):
        tip = L("O backup feito antes da atualização falhou, e por isso nada foi instalado. Confira a tela Backups.", "The backup made before the update failed, so nothing was installed. Check the Backups screen.")
    else:
        tip = (explain(match("", said)) or {}).get("do", "")
    return L("Motivo informado pelo Home Assistant: ", "Reason given by Home Assistant: ") + f"“{said}” {tip}".strip()


class Updates:
    def __init__(self, app):
        self.app, self.items, self.at, self.installing = app, None, 0, {}

    async def refresh(self):
        h = self.app["house"]
        rows = await h.template(QUERY)
        addons = {a["slug"]: a for a in self.app["state"].get("addons") or []}
        for u in rows:
            obj = u["id"].split(".", 1)[1]
            pic = re.search(r"/addons/([\w-]+)/", u.pop("picture") or "")
            u["kind"] = next((k for i, k in CORE_IDS.items() if obj == i), None)
            if not u["kind"] and pic:
                u["kind"], u["slug"] = "addon", pic[1]
            if not u["kind"]:
                same = [a for a in addons.values() if a.get("version") == u["installed"] and a.get("name") == u["name"]]
                u["kind"], u["slug"] = ("addon", same[0]["slug"]) if same else ("custom", None)
            u["name"] = re.sub(r"\s+(update|atualização)$", "", u["name"], flags=re.I)
        self.items, self.at = rows, time.time()

    def pending(self):
        # o Home Assistant demora a notar um app já atualizado; quem sabe a versão instalada é o Supervisor
        real = {a["slug"]: a.get("version") for a in self.app["state"].get("addons") or []}
        return [u for u in self.items or [] if u["on"] and not (u["kind"] == "addon" and real.get(u["slug"]) == u["latest"])]

    async def installed(self, u):
        """Versão instalada agora de um app, segundo o Supervisor, também guardada para a lista."""
        v = (await self.app["house"].get(f"/addons/{u['slug']}/info")).get("version")
        for a in self.app["state"].get("addons") or []:
            if a["slug"] == u["slug"]:
                a["version"] = v
        return v

    async def github(self, repo):
        """Versões publicadas de um repositório. Uma consulta por versão nova: o limite do GitHub é de 60 por hora."""
        try:
            async with self.app["http"].get(f"{self.app['github']}/repos/{repo}/releases?per_page=40", headers={"Accept": "application/vnd.github+json", "User-Agent": "assis-monitor"}, timeout=ClientTimeout(total=40)) as a:
                if a.status != 200:
                    return None
                raw = await a.content.read(8_000_000)
                while len(raw) < 8_000_000 and (more := await a.content.read(8_000_000)):
                    raw += more
                d = await asyncio.to_thread(json.loads, raw)
                return [{"tag": r.get("tag_name") or "", "body": r.get("body") or "", "at": r.get("published_at") or ""} for r in d if not r.get("draft")]
        except (ClientError, OSError, asyncio.TimeoutError, ValueError) as e:
            log.info("GitHub: %s", type(e).__name__)
            return None

    async def fetch(self, u):
        """Novidades de uma atualização: {lines, published}. None quando não deu para ler agora."""
        repo = REPOS.get(u["kind"]) or ((m := GITHUB.search(u.get("url") or "")) and m[1])
        ws = u["features"] & 16 and u["kind"] not in ("os", "core", "supervisor")
        text, at, tried = "", None, False
        if u["kind"] != "addon" and repo and version(u["installed"]) and self.app["store"].settings["online"]:
            rs = await self.github(repo)
            tried = rs is None
            mine = [r for r in rs or [] if between(r["tag"], u["installed"], u["latest"])]
            text = "\n".join(f"# {r['tag']}\n{r['body']}" for r in mine)
            if mine:
                at = time_of(max(r["at"] for r in mine))
        if not text and ws:
            r = (await self.app["house"].ws({"type": "update/release_notes", "entity_id": u["id"]}))[0]
            text = r if isinstance(r, str) else ""
        if not text and tried:
            return None
        return {"lines": await asyncio.to_thread(lines_of, text), "published": at}

    def key(self, u):
        return f"notes:{u['id']}:{u['installed']}:{u['latest']}"

    async def load(self, u, force=False):
        s = self.app["store"]
        old = s.get(self.key(u))
        if old and not force:
            return old
        new = await self.fetch(u)
        if new:
            s.put(self.key(u), new)
        return new or old

    async def background(self, limit=6):
        s = self.app["store"]
        for u in [u for u in self.pending() if not s.get(self.key(u))][:limit]:
            await self.load(u)
        keep = {self.key(u) for u in self.pending()}
        for r in s.q("SELECT k FROM kv WHERE k LIKE 'notes:%'"):
            if self.items and r["k"] not in keep:
                s.run("DELETE FROM kv WHERE k=?", r["k"])

    def texts(self, id=None):
        """O que a tela mostra das novidades: só os destaques, ou tudo de uma atualização."""
        s, out = self.app["store"], []
        errors = s.errors(time.time() - 7 * 86400)
        for u in self.pending():
            n = s.get(self.key(u))
            if n and id == u["id"]:
                return [t for x in n["lines"] for t in (x["h"], brief(x["t"]))]
            if n and not id:
                r = review(u, n["lines"], errors, n["published"])
                out += map(brief, [x["line"] for x in r["solves"]] + r["security"] + r["breaking"][:6] + r["fix_lines"][:3])
        return out

    def view(self, full=None):
        """Lista para a tela. O texto das novidades só vai quando pedido."""
        s, out = self.app["store"], []
        errors = s.errors(time.time() - 7 * 86400)
        texts = {e["sig"]: e["text"] for e in errors}
        for u in self.pending():
            n = s.get(self.key(u))
            r = review(u, n["lines"] if n else [], errors, n and n["published"])
            job = self.installing.get(u["id"])
            u2 = {**{k: u.get(k) for k in ("id", "name", "kind", "slug", "installed", "latest", "url", "busy", "pct", "skipped")}, "backup": bool(u["features"] & 8), "can": bool(u["features"] & 1), **r, "job": job}
            u2["fix_lines"] = u2["fix_lines"][:3]
            tr = self.app["translator"].show
            show = lambda t: tr(brief(t))
            for k in ("fix_lines", "security", "breaking"):
                u2[k] = [show(t) for t in u2[k]]
            u2["solves"] = [{**x, "line": show(x["line"]), "error": tr(texts.get(x["sig"], x["error"]))[:220]} for x in u2["solves"]]
            if full == u["id"]:
                u2["notes"] = [{"t": show(x["t"]), "h": tr(x["h"]), "o": brief(x["t"])} for x in n["lines"]] if n else []
            out.append(u2)
        return plan(out)

    async def install(self, u, user):
        """Instala pela própria ação do Home Assistant, com backup quando ela oferece."""
        body = {"entity_id": u["id"], **({"backup": True} if u["features"] & 8 else {})}
        job = self.installing[u["id"]] = {"state": "running", "at": int(time.time())}
        self.app["store"].activity(user, "atualizou", f"{u['name']} {u['installed']} → {u['latest']}")
        try:
            await self.app["house"].core("POST", "services/update/install", body, timeout=3600)
        except Exception as e:   # ao atualizar o Core a conexão cai no meio: quem decide é a versão instalada
            job["error"] = refusal(e)
        for i in range(480):   # uns 5 minutos, ou até 40 enquanto o Home Assistant disser que está instalando
            now = None
            try:
                rows = await self.app["house"].template(QUERY)
                now = next((x for x in rows if x["id"] == u["id"]), None)
                if now and now["installed"] == u["latest"] or u["kind"] == "addon" and await self.installed(u) == u["latest"]:
                    job.pop("error", None)
                    job["state"] = "done"
                    break
                if now and not now["busy"] and job.get("error") and u["kind"] not in ("core", "os", "supervisor"):
                    break
            except Exception:
                pass
            if i >= 60 and not (now and now["busy"]):
                break
            await asyncio.sleep(self.app["pause"])
        if job["state"] != "done":
            job["state"] = "failed"
            job.setdefault("error", L("A versão não mudou. Veja o registro do Supervisor.", "The version didn’t change. Check the Supervisor log."))
        try:
            await self.refresh()
        except Exception:
            pass


def time_of(iso):
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def summary(items):
    return join([u["name"] for u in items[:3]] + ([L(f"mais {len(items) - 3}", f"{len(items) - 3} more")] if len(items) > 3 else []))
