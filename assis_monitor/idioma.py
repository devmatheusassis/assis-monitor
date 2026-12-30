"""Idioma das mensagens: L("texto em português", "text in English"). Vale para todo o app e muda em Ajustes."""
LANGS = ("en", "pt")
now = "en"


def use(lang):
    global now
    now = lang if lang in LANGS else "en"


def L(pt, en):
    return pt if now == "pt" else en


def num(v, casas=0):
    s = f"{v:.{casas}f}"
    return s.replace(".", ",") if now == "pt" else s


def size(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1000 or u == "GB":
            return f"{num(n, 1 if u == 'GB' or (n < 10 and u != 'B') else 0)} {u}"
        n /= 1000


def span(s):
    s = int(s)
    if s < 90:
        return L(f"{s} segundos", f"{s} seconds")
    if s < 5400:
        return L(f"{round(s / 60)} minutos", f"{round(s / 60)} minutes")
    if s < 129600:
        return L(f"{round(s / 3600)} horas", f"{round(s / 3600)} hours")
    return L(f"{round(s / 86400)} dias", f"{round(s / 86400)} days")


def join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + L(" e ", " and ") + items[-1] if items else ""
