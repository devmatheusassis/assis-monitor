"""Textos que nascem em inglês. Primeiro o texto oficial do próprio Home Assistant; para o resto, tradutor online, com cada frase guardada."""
import asyncio
import hashlib
import json
import logging
import re
import time

from aiohttp import ClientError, ClientTimeout

import idioma

log = logging.getLogger("monitor")
PART, LINES = 3000, 40   # tamanho de cada pedido ao tradutor
# o que identifica a casa nunca sai do servidor: vira {1}, {2}... e volta depois
PRIVATE = re.compile(r"""\w+://[^\s"'<>]+|[\w.+-]+@[\w-]+\.[\w.]+|(?:[0-9a-f]{2}[:-]){3,}[0-9a-f:-]+|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b|(?<!\w)["'“‘`][^"'”’`]{1,200}["'”’`](?!\w)|<[^<>]{1,200}>|\[[^\[\]]{1,200}\]|(?<![\w.])/[\w./-]{2,}|\b\w*[a-z_]\w*(?:\.\w+)+\b|\b\w*_\w+\b|\b[0-9a-f]{8,}\b|\b\d{5,}\b|\*{3}""", re.I)
FIXES = [(re.compile(rx, re.I), sub) for rx, sub in ((r"assistente (doméstico|residencial|dom[ée]stica)", "Home Assistant"), (r"\{\s*(\d+)\s*\}", r"{\1}"))]


def sha(text):
    return hashlib.sha1(text.encode()).hexdigest()


def mask(text):
    kept = []

    def swap(m):
        kept.append(m[0])
        return "{%d}" % len(kept)
    return PRIVATE.sub(swap, text), kept


def unmask(text, kept):
    """None se o tradutor perdeu ou repetiu alguma parte guardada."""
    if sorted(re.findall(r"\{(\d+)\}", text)) != sorted(str(i + 1) for i in range(len(kept))):
        return None
    return re.sub(r"\{(\d+)\}", lambda m: kept[int(m[1]) - 1], text)


def plain(text, limit=700):
    """Markdown dos textos oficiais em texto corrido."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", str(text or ""))
    text = re.sub(r"<[^>]{1,200}>|[*`]{1,3}|^#+\s*", "", text, flags=re.M)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


class Translator:
    def __init__(self, app):
        self.app, self.rest, self.lock, self.refused = app, 0, asyncio.Lock(), False

    def mode(self):
        s = self.app["store"].settings
        return s["translate"] if idioma.now == "pt" and s["online"] else "off"

    def get(self, text):
        """Tradução já guardada, ou None."""
        if idioma.now != "pt" or not text:
            return None
        r = self.app["store"].q("SELECT v FROM traducao WHERE k=?", sha(text))
        return r[0]["v"] if r and r[0]["v"] != text else None

    def show(self, text):
        return (self.get(text) if self.mode() != "off" else None) or text

    def keep(self, text, new):
        self.app["store"].run("INSERT OR REPLACE INTO traducao VALUES(?,?,?)", sha(text), new, int(time.time()))

    async def ask(self, lines):
        """Uma chamada. Devolve uma linha para cada linha enviada, ou None."""
        a = self.app
        try:
            async with a["http"].post(a["tradutor"] + "/translate_a/single?client=gtx&sl=auto&tl=pt-BR&dt=t", data={"q": "\n".join(lines)}, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=False, timeout=ClientTimeout(total=15)) as r:
                if r.status != 200:
                    raise ValueError(f"resposta {r.status}")
                buf = bytearray()
                async for c in r.content.iter_chunked(65536):   # a resposta chega em pedaços
                    buf += c
                    if len(buf) > 2_000_000:
                        raise ValueError("resposta grande demais")
                d = json.loads(buf)
                out = "".join(x[0] or "" for x in d[0] if x).split("\n")
                self.refused = False
                return [x.strip() for x in out] if len(out) == len(lines) else []
        except (ClientError, OSError, asyncio.TimeoutError, ValueError, TypeError, IndexError, KeyError) as e:
            log.info("Tradutor indisponível: %s", e or type(e).__name__)
            self.rest, self.refused = time.monotonic() + 3 * 3600, True   # recusou ou caiu: não insiste
            return None

    async def part(self, items):
        """items: [(original, enviado, guardados)]"""
        got = await self.ask([x[1] for x in items])
        if got is None:
            return False
        if not got:
            if len(items) == 1:
                self.keep(items[0][0], items[0][0])   # não dá para traduzir: fica o original
                return True
            half = len(items) // 2
            return await self.part(items[:half]) and await self.part(items[half:])
        for (text, _, kept), new in zip(items, got):
            for rx, sub in FIXES:
                new = rx.sub(sub, new)
            new = unmask(new, kept) if kept else new
            self.keep(text, new or text)
        return True

    async def load(self, texts, private=False, force=False, seconds=20):
        """Traduz o que ainda não foi guardado. private: esconde antes o que identifica a casa."""
        if force:
            self.rest = 0
        if idioma.now != "pt" or time.monotonic() < self.rest:
            return False
        async with self.lock:
            s, todo, seen = self.app["store"], [], set()
            for t in texts:
                if t and t not in seen and re.search(r"[A-Za-z]{3}", t) and not s.q("SELECT 1 FROM traducao WHERE k=?", sha(t)):
                    seen.add(t)
                    one = re.sub(r"\s*\n\s*", " ", t)
                    todo.append((t, *(mask(one) if private else (one, []))))
            end, i = time.monotonic() + seconds, 0
            while i < len(todo) and time.monotonic() < end:
                j, n = i, 0
                while j < len(todo) and j - i < LINES and (j == i or n + len(todo[j][1]) < PART):
                    n += len(todo[j][1]) + 1
                    j += 1
                if not await self.part(todo[i:j]):
                    return False
                i = j
            return i >= len(todo)

    # ---------- textos oficiais ----------
    async def official(self, wanted):
        """wanted: {"issues": {domínios}, "exceptions": {domínios}}. Vêm do próprio Home Assistant, sem internet."""
        st, lang = self.app["state"], "pt-BR" if idioma.now == "pt" else "en"
        old = st.get("official") or {}
        cmds = []
        for cat, doms in wanted.items():
            have = old.get(cat) or {}
            if doms and (have.get("lang") != lang or not doms <= set(have["doms"]) or time.time() - have["at"] > 86400):
                cmds.append((cat, set(doms)))
        if not cmds:
            return
        got = await self.app["house"].ws(*({"type": "frontend/get_translations", "language": lang, "category": c, "integration": sorted(d)} for c, d in cmds))
        for (cat, doms), r in zip(cmds, got):
            if isinstance(r, dict):
                old[cat] = {"lang": lang, "doms": sorted(doms), "at": time.time(), "texts": r.get("resources") or {}}
        st["official"] = old


def official(st, cat, domain, key, sub, holes=None):
    """Texto oficial já preenchido, ou None."""
    t = ((st.get("official") or {}).get(cat) or {}).get("texts", {}).get(f"component.{domain}.{cat}.{key}.{sub}")
    if not t:
        return None
    return re.sub(r"\{(\w+)\}", lambda m: str((holes or {}).get(m[1], m[0])), t)
