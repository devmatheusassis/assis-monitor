"""Medições do servidor, lidas direto do kernel (/proc e /sys). Cada leitura custa menos de um milissegundo."""
import os
import re
import time
from pathlib import Path

PROC = Path(os.environ.get("AM_PROC", "/proc"))
SYS = Path(os.environ.get("AM_SYS", "/sys"))
SECTOR = 512
# quanto menor, mais o sensor representa o processador
CPU_SENSORS = (r"x86_pkg_temp|package id", r"tctl|tdie|k10temp|zenpower", r"cpu.?thermal|soc.?thermal|cpu", r"coretemp|core \d", r"acpitz|thermal|temp")
DISKS = re.compile(r"^(sd[a-z]+|nvme\d+n\d+|mmcblk\d+|vd[a-z]+|xvd[a-z]+)$")
VIRTUAL = re.compile(r"^(lo|veth|docker|hassio|br-|virbr|tun|tap|wg|tailscale|dummy|zt)")


def read(p, default=""):
    try:
        return Path(p).read_text(errors="replace").strip()
    except OSError:
        return default


def integer(p, default=None):
    try:
        return int(read(p))
    except ValueError:
        return default


def sensors():
    """Todos os sensores de temperatura: [{name, temp, crit, rank}], o do processador primeiro."""
    out = []
    for h in sorted(SYS.glob("class/hwmon/hwmon*")):
        chip = read(h / "name")
        for f in sorted(h.glob("temp*_input")):
            v = integer(f)
            if v is None or not -20000 < v < 150000:
                continue
            stem = str(f)[:-6]
            crit = integer(stem + "_crit")
            out.append({"name": " ".join(x for x in (chip, read(stem + "_label")) if x), "temp": v / 1000, "crit": crit / 1000 if crit and 60000 <= crit <= 125000 else None, "path": str(f)})
    seen = {s["name"].lower() for s in out}
    for z in sorted(SYS.glob("class/thermal/thermal_zone*")):
        kind, v = read(z / "type"), integer(z / "temp")
        if v is None or not -20000 < v < 150000 or kind.lower() in seen or kind.lower() in {s.split(" ")[0] for s in seen}:
            continue
        crit = next((t / 1000 for f in z.glob("trip_point_*_type") if read(f) == "critical" and (t := integer(str(f)[:-5] + "_temp")) and 60000 <= t <= 125000), None)
        out.append({"name": kind or z.name, "temp": v / 1000, "crit": crit, "path": str(z / "temp")})
    for s in out:
        s["rank"] = next((i for i, r in enumerate(CPU_SENSORS) if re.search(r, s["name"], re.I)), 9)
    return sorted(out, key=lambda s: s["rank"])


def interfaces():
    try:
        names = [n for n in os.listdir(SYS / "class/net") if not VIRTUAL.match(n)]
    except OSError:
        return []
    real = [n for n in names if (SYS / "class/net" / n / "device").exists()]
    return sorted(real or names)


class Host:
    """Guarda a leitura anterior e devolve as taxas entre uma leitura e outra."""

    def __init__(self, data="/data"):
        self.data, self.prev, self.sensor, self.nets, self.slow = data, None, None, [], 0
        self.cores = max(1, len(re.findall(r"^cpu\d", read(PROC / "stat"), re.M)))
        self.btime = int((re.search(r"^btime (\d+)", read(PROC / "stat"), re.M) or [0, 0])[1])

    def refresh(self):
        """Sensores e placas podem mudar com um aparelho USB: confere de vez em quando."""
        ss = sensors()
        self.sensor = ss[0] if ss and ss[0]["rank"] < 9 else None
        self.nets = interfaces()
        self.slow = time.monotonic()

    def temp(self):
        v = integer(self.sensor["path"]) if self.sensor else None
        return v / 1000 if v is not None else None

    def counters(self):
        stat = read(PROC / "stat")
        c = [int(x) for x in stat.split("\n", 1)[0].split()[1:9]]
        rd = wr = busy = 0
        for line in read(PROC / "diskstats").splitlines():
            f = line.split()
            if len(f) > 12 and DISKS.match(f[2]):
                rd, wr, busy = rd + int(f[5]) * SECTOR, wr + int(f[9]) * SECTOR, max(busy, int(f[12]))
        rx = tx = 0
        for line in read(PROC / "net/dev").splitlines()[2:]:
            name, _, rest = line.partition(":")
            if name.strip() in self.nets:
                f = rest.split()
                rx, tx = rx + int(f[0]), tx + int(f[8])
        vm = re.search(r"^oom_kill (\d+)", read(PROC / "vmstat"), re.M)
        thr = integer(SYS / "devices/system/cpu/cpu0/thermal_throttle/package_throttle_count") or integer(SYS / "devices/system/cpu/cpu0/thermal_throttle/core_throttle_count") or 0
        return {"at": time.monotonic(), "all": sum(c), "idle": c[3] + c[4], "wait": c[4], "rd": rd, "wr": wr, "busy": busy, "rx": rx, "tx": tx, "oom": int(vm[1]) if vm else 0, "thr": thr}

    def low_voltage(self):
        return any(read(h / "name") == "rpi_volt" and read(h / "in0_lcrit_alarm") == "1" for h in SYS.glob("class/hwmon/hwmon*"))

    def sample(self):
        if not self.slow or time.monotonic() - self.slow > 600:
            self.refresh()
        now, old = self.counters(), self.prev
        self.prev = now
        if not old or now["all"] <= old["all"]:
            return None
        dt, total = max(0.1, now["at"] - old["at"]), now["all"] - old["all"]
        mem = {k: int(v) * 1024 for k, v in re.findall(r"^(\w+):\s+(\d+) kB", read(PROC / "meminfo"), re.M)}
        rate = lambda k: max(0, now[k] - old[k]) / dt
        swap = mem.get("SwapTotal", 0)
        st = os.statvfs(self.data)
        disk_total, disk_free = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize
        used = (st.f_blocks - st.f_bfree) * st.f_frsize
        return {
            "cpu": max(0.0, min(100.0, 100 * (1 - (now["idle"] - old["idle"]) / total))), "wait": max(0.0, 100 * (now["wait"] - old["wait"]) / total), "temp": self.temp(),
            "mem": 100 * (1 - mem.get("MemAvailable", 0) / max(1, mem.get("MemTotal", 1))), "swap": 100 * (1 - mem.get("SwapFree", 0) / swap) if swap else 0.0,
            "load": float((read(PROC / "loadavg") or "0").split()[0]), "busy": min(100.0, rate("busy") / 10), "rd": rate("rd"), "wr": rate("wr"), "rx": rate("rx"), "tx": rate("tx"),
            "disk": 100 * used / max(1, used + disk_free), "oom": max(0, now["oom"] - old["oom"]), "thr": max(0, now["thr"] - old["thr"]),
            "mem_total": mem.get("MemTotal", 0), "mem_free": mem.get("MemAvailable", 0), "disk_total": disk_total, "disk_free": disk_free,
        }

    def hardware(self):
        info = read(PROC / "cpuinfo")
        model = re.search(r"^(?:model name|Model)\s*:\s*(.+)$", info, re.M)
        freq = integer(SYS / "devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
        return {"cpu": model[1] if model else read(SYS / "firmware/devicetree/base/model").strip("\0"), "cores": self.cores, "mhz": round(freq / 1000) if freq else None,
                "uptime": float((read(PROC / "uptime") or "0").split()[0]), "sensors": [{k: s[k] for k in ("name", "temp", "crit")} for s in sensors()], "nets": self.nets, "governor": read(SYS / "devices/system/cpu/cpu0/cpufreq/scaling_governor")}
