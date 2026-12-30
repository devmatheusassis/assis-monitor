"""Conversa com o Supervisor e com o Home Assistant."""
import asyncio
import json
import logging
import os

from aiohttp import ClientError, ClientTimeout, UnixConnector, WSMsgType

from conhecimento import clean
from idioma import L

TOKEN = os.environ.get("SUPERVISOR_TOKEN", "")
SUPERVISOR = os.environ.get("AM_SUPERVISOR", "http://supervisor")
SOCKET = "" if "AM_SUPERVISOR" in os.environ else os.environ.get("SUPERVISOR_SOCKET", "")
log = logging.getLogger("casa")


def supervisor_connector():
    """Caminho até o Supervisor: o socket do app ou, em versões antigas, a rede."""
    return UnixConnector(path=SOCKET) if SOCKET and os.path.exists(SOCKET) else None


class Fail(Exception):
    def __init__(self, msg, status=400):
        super().__init__(msg)
        self.status = status


class House:
    def __init__(self, http):
        self.http = http
        self.head = {"Authorization": f"Bearer {TOKEN}"}

    async def call(self, method, path, body=None, timeout=30):
        """Supervisor: devolve só os dados, ou lança Fail com a mensagem dele."""
        try:
            async with self.http.request(method, SUPERVISOR + path, json=body, headers=self.head, timeout=ClientTimeout(total=timeout)) as a:
                d = await a.json(content_type=None)
        except (ClientError, OSError, asyncio.TimeoutError, ValueError) as e:
            raise Fail(L("O Supervisor não respondeu.", "The Supervisor didn’t respond."), 502) from e
        if a.status >= 400 or not isinstance(d, dict) or d.get("result") == "error":
            raise Fail((d or {}).get("message") if isinstance(d, dict) and d.get("message") else L(f"O Supervisor recusou o pedido ({a.status}).", f"The Supervisor refused the request ({a.status})."), 502)
        return d.get("data") if "data" in d else d

    async def get(self, path, **k):
        return await self.call("GET", path, **k)

    async def text(self, path, headers=None, limit=3_000_000, timeout=40):
        try:
            async with self.http.get(SUPERVISOR + path, headers={**self.head, **(headers or {})}, timeout=ClientTimeout(total=timeout)) as a:
                if a.status >= 400:
                    raise Fail(L(f"Não consegui ler o registro ({a.status}).", f"Couldn’t read the log ({a.status})."), 502)
                buf = bytearray()
                async for c in a.content.iter_chunked(65536):
                    buf += c
                    if len(buf) > limit:
                        break
                return buf.decode("utf-8", "replace")
        except (ClientError, OSError, asyncio.TimeoutError) as e:
            raise Fail(L("O Supervisor não respondeu.", "The Supervisor didn’t respond."), 502) from e

    async def core(self, method, path, body=None, timeout=30, raw=False):
        """API do Home Assistant."""
        try:
            async with self.http.request(method, f"{SUPERVISOR}/core/api/{path}", json=body, headers=self.head, timeout=ClientTimeout(total=timeout)) as a:
                t = await a.text()
        except (ClientError, OSError, asyncio.TimeoutError) as e:
            raise Fail(L("O Home Assistant não respondeu.", "Home Assistant didn’t respond."), 502) from e
        if a.status >= 400:
            try:   # o motivo vem no corpo da resposta
                said = clean(json.loads(t)["message"], 400)
            except (ValueError, KeyError, TypeError):
                said = ""
            e = Fail(L(f"O Home Assistant recusou o pedido ({a.status}).", f"Home Assistant refused the request ({a.status}).") + (f" {said}" if said else ""), 502)
            e.said = said
            raise e
        return t if raw else json.loads(t or "null")

    async def template(self, t):
        return json.loads(await self.core("POST", "template", {"template": t}, raw=True))

    async def ws(self, *commands, timeout=40):
        """Vários comandos numa conexão só. Devolve uma lista; o que falhou vem como Fail."""
        out = [Fail(L("O Home Assistant não respondeu.", "Home Assistant didn’t respond."), 502) for _ in commands]
        try:
            async with asyncio.timeout(timeout):
                async with self.http.ws_connect(SUPERVISOR + "/core/websocket", headers=self.head, max_msg_size=32_000_000) as s:
                    hello = await s.receive_json()
                    if hello.get("type") == "auth_required":
                        await s.send_json({"type": "auth", "access_token": TOKEN})
                        hello = await s.receive_json()
                    if hello.get("type") != "auth_ok":
                        raise Fail(L("O Home Assistant recusou o acesso.", "Home Assistant refused access."), 502)
                    for i, c in enumerate(commands, 1):
                        await s.send_json({"id": i, **c})
                    left = len(commands)
                    while left:
                        m = await s.receive()
                        if m.type != WSMsgType.TEXT:
                            break
                        # o Home Assistant pode juntar várias respostas numa lista
                        d = json.loads(m.data)
                        for r in d if isinstance(d, list) else [d]:
                            if r.get("type") == "result" and 0 < (r.get("id") or 0) <= len(commands):
                                out[r["id"] - 1] = r.get("result") if r.get("success") else Fail((r.get("error") or {}).get("message") or "?", 502)
                                left -= 1
        except (ClientError, OSError, asyncio.TimeoutError, ValueError, TypeError) as e:
            log.debug("websocket: %s", e)
        return out

    async def ws1(self, command, timeout=40):
        r = (await self.ws(command, timeout=timeout))[0]
        if isinstance(r, Fail):
            raise r
        return r
