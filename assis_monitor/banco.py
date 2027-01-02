"""Histórico em SQLite. As medições ficam na memória e vão ao disco a cada 5 minutos, para não gastar o SSD ou o cartão."""
import json
import sqlite3
import threading
import time

COLS = ("cpu", "cpux", "temp", "tempx", "mem", "swap", "load", "busy", "rd", "wr", "rx", "tx", "disk", "lat")
PEAK = {"cpux", "tempx"}
APP = ("cpu", "mem", "rx", "tx", "rd", "wr")
MINUTES, APPS, YEAR = 7 * 86400, 3 * 86400, 400 * 86400
DEFAULTS = {"lang": "en", "theme": "grafite", "cpu_max": 85, "temp_max": 0, "mem_max": 90, "disk_max": 85, "notify": "ha", "notify_level": 3, "online": True, "translate": "notes", "entity": False}


class Store:
    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "monitor.db"
        self.lock = threading.RLock()
        self.db = self.open()
        self.minutes, self.apps = [], []
        self.settings = {**DEFAULTS, **{k: v for k, v in (self.get("settings") or {}).items() if k in DEFAULTS}}

    def open(self):
        try:
            return self.connect()
        except sqlite3.DatabaseError:   # queda de energia pode estragar o arquivo: guarda e recomeça
            self.path.replace(self.path.with_suffix(".estragado"))
            for s in ("-wal", "-shm"):
                self.path.with_name(self.path.name + s).unlink(missing_ok=True)
            return self.connect()

    def connect(self):
        db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        db.row_factory = sqlite3.Row
        num = ", ".join(f"{c} REAL" for c in COLS)
        app = ", ".join(f"{c} REAL" for c in APP)
        db.executescript(f"""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA cache_size=-2000; PRAGMA auto_vacuum=INCREMENTAL;
            CREATE TABLE IF NOT EXISTS minuto(t INTEGER PRIMARY KEY, {num});
            CREATE TABLE IF NOT EXISTS hora(t INTEGER PRIMARY KEY, {num});
            CREATE TABLE IF NOT EXISTS app_min(t INTEGER, slug TEXT, {app}, PRIMARY KEY(t, slug)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS app_hora(t INTEGER, slug TEXT, {app}, PRIMARY KEY(t, slug)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS evento(id INTEGER PRIMARY KEY, kind TEXT, start INTEGER, end INTEGER, peak REAL, data TEXT);
            CREATE INDEX IF NOT EXISTS evento_t ON evento(start);
            CREATE TABLE IF NOT EXISTS erro(sig TEXT PRIMARY KEY, source TEXT, module TEXT, level INTEGER, text TEXT, detail TEXT, count INTEGER, first INTEGER, last INTEGER, raw INTEGER, rawfirst REAL, hidden INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS erro_hora(sig TEXT, t INTEGER, n INTEGER, PRIMARY KEY(sig, t)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS traducao(k TEXT PRIMARY KEY, v TEXT, t INTEGER) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, time INTEGER, user TEXT, act TEXT, target TEXT);""")
        db.execute("SELECT count(*) FROM kv").fetchone()
        return db

    def q(self, sql, *a):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, a).fetchall()]

    def run(self, sql, *a):
        with self.lock:
            return self.db.execute(sql, a)

    def get(self, k, default=None):
        r = self.q("SELECT v FROM kv WHERE k=?", k)
        return json.loads(r[0]["v"]) if r else default

    def put(self, k, v):
        self.run("INSERT OR REPLACE INTO kv VALUES(?,?)", k, json.dumps(v, ensure_ascii=False))

    def activity(self, user, act, target=""):
        self.run("INSERT INTO log(time,user,act,target) VALUES(?,?,?,?)", int(time.time()), user, act, target)

    # ---------- medições ----------
    def add_minute(self, t, row):
        with self.lock:
            self.minutes.append((t, *(None if row.get(c) is None else round(row[c], 2) for c in COLS)))

    def add_apps(self, t, rows):
        with self.lock:
            self.apps += [(t, slug, *(round(r.get(c) or 0, 3) for c in APP)) for slug, r in rows.items()]

    def flush(self):
        with self.lock:
            if not self.minutes and not self.apps:
                return
            self.db.execute("BEGIN")
            try:
                self.db.executemany(f"INSERT OR REPLACE INTO minuto VALUES({','.join('?' * (len(COLS) + 1))})", self.minutes)
                self.db.executemany(f"INSERT OR REPLACE INTO app_min VALUES({','.join('?' * (len(APP) + 2))})", self.apps)
                self.db.execute("COMMIT")
            except sqlite3.Error:
                self.db.execute("ROLLBACK")
                raise
            self.minutes, self.apps = [], []

    def tidy(self, now):
        """Resume as horas fechadas e apaga o que passou do prazo."""
        self.flush()
        with self.lock:
            hour = int(now) // 3600 * 3600
            since = max(self.get("resumido", 0), hour - APPS)
            if since < hour:
                agg = ", ".join(f"{'max' if c in PEAK else 'avg'}({c})" for c in COLS)
                self.db.execute(f"INSERT OR REPLACE INTO hora SELECT t/3600*3600, {agg} FROM minuto WHERE t>=? AND t<? GROUP BY t/3600", (since, hour))
                self.db.execute(f"INSERT OR REPLACE INTO app_hora SELECT t/3600*3600, slug, {', '.join(f'avg({c})' for c in APP)} FROM app_min WHERE t>=? AND t<? GROUP BY t/3600, slug", (since, hour))
                self.put("resumido", hour)
            for table, col, keep in (("minuto", "t", MINUTES), ("app_min", "t", APPS), ("hora", "t", YEAR), ("app_hora", "t", YEAR), ("evento", "start", YEAR), ("erro", "last", 45 * 86400), ("erro_hora", "t", 45 * 86400), ("log", "time", YEAR), ("traducao", "t", 120 * 86400)):
                self.db.execute(f"DELETE FROM {table} WHERE {col}<?", (now - keep,))
            self.db.execute("DELETE FROM erro WHERE sig NOT IN (SELECT sig FROM erro ORDER BY last DESC LIMIT 1500)")
            self.db.execute("DELETE FROM erro_hora WHERE sig NOT IN (SELECT sig FROM erro)")
            self.db.execute("PRAGMA incremental_vacuum(500)")

    def series(self, start, end, points=240):
        """Medições do período, já reduzidas ao que cabe na tela."""
        self.flush()
        table = "minuto" if end - start <= MINUTES else "hora"
        step = max(60 if table == "minuto" else 3600, (end - start) // points)
        step = -(-step // 60) * 60 if table == "minuto" else -(-step // 3600) * 3600
        agg = ", ".join(f"{'max' if c in PEAK else 'avg'}({c}) {c}" for c in COLS)
        return {"step": step, "rows": self.q(f"SELECT t/{step}*{step} t, {agg} FROM {table} WHERE t>=? AND t<=? GROUP BY 1 ORDER BY 1", start, end)}

    def by_app(self, start, end):
        self.flush()
        table = "app_min" if time.time() - start <= APPS else "app_hora"
        return self.q(f"SELECT slug, avg(cpu) cpu, max(cpu) cpux, avg(mem) mem, max(mem) memx, avg(rx) rx, avg(tx) tx, avg(rd) rd, avg(wr) wr, count(*) n FROM {table} WHERE t>=? AND t<=? GROUP BY slug ORDER BY cpu DESC", start, end)

    def stats(self, seconds):
        self.flush()
        r = self.q("SELECT count(*) n, avg(cpu) cpu, max(cpux) cpux, avg(temp) temp, max(tempx) tempx, avg(mem) mem, avg(swap) swap, avg(busy) busy, avg(lat) lat FROM minuto WHERE t>=?", time.time() - seconds)
        return r[0]

    # ---------- eventos ----------
    def begin(self, kind, start, peak, data, end=None):
        return self.run("INSERT INTO evento(kind,start,end,peak,data) VALUES(?,?,?,?,?)", kind, int(start), end and int(end), peak, json.dumps(data, ensure_ascii=False)).lastrowid

    def finish(self, id, end, peak, data):
        self.run("UPDATE evento SET end=?, peak=?, data=? WHERE id=?", int(end), peak, json.dumps(data, ensure_ascii=False), id)

    def events(self, since, kinds=None, limit=200):
        rows = self.q("SELECT * FROM evento WHERE start>=? ORDER BY start DESC LIMIT ?", int(since), limit)
        return [{**r, "data": json.loads(r["data"])} for r in rows if not kinds or r["kind"] in kinds]

    # ---------- erros ----------
    def error(self, sig, source, module, level, text, detail, t, n=1, raw=None, rawfirst=None):
        """Soma uma ocorrência. raw é o contador do Home Assistant, que só cresce até ele reiniciar."""
        with self.lock:
            old = self.db.execute("SELECT raw, rawfirst FROM erro WHERE sig=?", (sig,)).fetchone()
            if raw is not None:
                same = old and old["rawfirst"] == rawfirst and old["raw"] is not None and raw >= old["raw"]
                n = raw - old["raw"] if same else raw
                if n <= 0:
                    return
            self.db.execute("""INSERT INTO erro(sig,source,module,level,text,detail,count,first,last,raw,rawfirst) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(sig) DO UPDATE SET count=count+excluded.count, last=max(last,excluded.last), level=max(level,excluded.level), text=excluded.text, detail=CASE WHEN excluded.detail='' THEN detail ELSE excluded.detail END, raw=excluded.raw, rawfirst=excluded.rawfirst""",
                            (sig, source, module, level, text, detail, n, int(rawfirst or t), int(t), raw, rawfirst))
            self.db.execute("INSERT INTO erro_hora VALUES(?,?,?) ON CONFLICT(sig,t) DO UPDATE SET n=n+excluded.n", (sig, int(t) // 3600 * 3600, n))

    def errors(self, since, hidden=False):
        return self.q("SELECT e.*, (SELECT coalesce(sum(n),0) FROM erro_hora h WHERE h.sig=e.sig AND h.t>=?) day FROM erro e WHERE last>=? AND hidden=? ORDER BY level DESC, day DESC, last DESC LIMIT 300", time.time() - 86400, since, int(hidden))
