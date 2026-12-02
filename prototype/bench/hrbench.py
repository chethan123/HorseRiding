#!/usr/bin/env python3
"""hrbench: measure the race-feel prototype on a Raspberry Pi.

Runs on the Pi. An agent calls it over SSH while following one of the
playbooks in playbooks/ (see README.md), and the human watches the Pi's screen.

It opens Chromium on the Pi's own desktop, talks to the page through the
DevTools protocol over a pipe (nothing listens on the network), and samples
the system while the page runs: CPU, memory, swap, temperature, clock and
throttling. Raw results are saved under ~/hr-bench/results/.

Start each test with `hb begin <test name>`: the runs and notes that follow
are filed under it, and `hb report` writes the test's results file under
~/hr-bench/reports/. `hb handback` puts every test's results in one file.

Commands that open Chromium return at once. Follow them with `hb wait`, which
returns within about a minute; call it again until the run ends.

Standard library only. Python 3.9 or later.
"""

import argparse
import glob
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse

RUNNER_VERSION = "2"
HOME = os.path.expanduser("~")
ROOT = os.path.abspath(os.environ.get("HRBENCH_HOME") or os.path.join(HOME, "hr-bench"))
REPO = os.path.join(ROOT, "repo")
RESULTS = os.path.join(ROOT, "results")
REPORTS = os.path.join(ROOT, "reports")
TEST_NOTES = os.path.join(ROOT, "tests")
PROFILE = os.path.join(ROOT, "profile")
STATE_FILE = os.path.join(ROOT, "state.json")
LOCK_FILE = os.path.join(ROOT, "run.lock")
SETUP_NOTES = os.path.join(ROOT, "setup-notes.json")
PREFLIGHT_FILE = os.path.join(ROOT, "preflight.json")
DEFAULT_PAGE = os.path.join(REPO, "prototype", "race-feel.html")

# One playbook per test, in playbooks/<name>.md. `hb begin <name>` files the
# runs and notes that follow under that test; `hb report` writes its results.
TESTS = {
    "pi-setup-check": ("Pi setup check", "the setup record in #4"),
    "launch-time": ("Launch time", "#4 run 11"),
    "detail-and-resolution": ("Detail and resolution sweep", "#4 runs 1 to 5"),
    "gpu-acceleration": ("GPU acceleration check", "#4 run 6"),
    "crowd-stress": ("Crowd stress test", "#4 run 7"),
    "five-race-soak": ("Five-race soak", "#4 run 8"),
    "sound-check": ("Sound check", "#4 run 9"),
    "keyboard-combos": ("Keyboard combinations", "#4 run 10"),
    "scenery-cost": ("Scenery cost", "#4, if time allows: features one at a time"),
    "screen-720p": ("720p screen", "#4, if time allows: 1280×720 output"),
    "low-end-mode": ("Low-end mode off", "#4, if time allows: --disable-low-end-device-mode"),
    "play-it-yourself": ("Play it yourself", "an optional check of input lag, beyond #4"),
}

# The pass line agreed on issue #4. Raw numbers are always saved, so verdicts
# can be worked out again if the pass line changes.
PASS_LINE = {
    "on_time_ms": 35,         # a frame interval at or under this is on time
    "pass_share": 0.99,       # PASS: at least this share on time...
    "long_frame_ms": 100,     # ...and no interval over this after the first 5 s
    "marginal_share": 0.90,   # MARGINAL: at least this share on time
    "stress_share": 0.95,     # the stress run: at least this share on time
    "soak_heap_growth": 0.10, # the soak: JS heap after the last Race within 10% of the first
}
BENCH_SECONDS = 180      # length of one bench Race
WARM_WINDOW_S = 300      # a run that ended this recently counts as a warm-up
SAMPLE_EVERY_S = 2.0
POLL_EVERY_S = 1.0
FINAL_STATES = ("done", "failed", "stopped")
KEY_COMBOS = ["+".join(sorted((a, b, c)))
              for a, b in (("ArrowUp", "ArrowLeft"), ("ArrowUp", "ArrowRight"),
                           ("ArrowDown", "ArrowLeft"), ("ArrowDown", "ArrowRight"))
              for c in ("KeyZ", "KeyX")]
try:
    CLK_TCK = os.sysconf("SC_CLK_TCK")
    PAGE_KB = os.sysconf("SC_PAGE_SIZE") // 1024
except (AttributeError, ValueError, OSError):
    CLK_TCK, PAGE_KB = 100, 4


class Fail(Exception):
    """A problem to report to the agent in one line."""


# --------------------------------------------------------------------------- files

def read(path, default=None):
    try:
        with open(path, "r", errors="replace") as f:
            return f.read()
    except OSError:
        return default


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def sh(cmd, timeout=10, env=None):
    """Run a command and return its output, or None if it fails or is missing."""
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=timeout, text=True, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def load_state():
    return read_json(STATE_FILE, {}) or {}


def save_state(state):
    os.makedirs(ROOT, exist_ok=True)
    write_json(STATE_FILE, state)


def boot_id():
    return (read("/proc/sys/kernel/random/boot_id", "") or "").strip()[:8] or "noboot"


def session_dir():
    """One results folder per boot of the Pi."""
    state = load_state()
    sessions = state.setdefault("sessions", {})
    path = sessions.get(boot_id())
    if path and os.path.isdir(path):
        return path
    path = os.path.join(RESULTS, time.strftime("%Y%m%d-%H%M") + "-" + boot_id())
    os.makedirs(path, exist_ok=True)
    sessions[boot_id()] = path
    save_state(state)
    return path


def run_dirs():
    """Every run folder, oldest first."""
    return sorted(glob.glob(os.path.join(RESULTS, "*", "[0-9][0-9][0-9]-*")))


def run_parts(path):
    """(test, run name) from a run folder named NNN-<test>--<run>."""
    base = os.path.basename(path)[4:]
    test, sep, name = base.partition("--")
    return (test, name) if sep else (None, base)


def run_name(path):
    return run_parts(path)[1]


def find_run(name=None, test=None):
    dirs = run_dirs()
    if test:
        dirs = [d for d in dirs if run_parts(d)[0] == test]
    if name:
        dirs = [d for d in dirs if run_name(d) == name]
    if not dirs:
        where = f" in the {test} test" if test else ""
        raise Fail(f"no run named {name}{where}" if name else f"no runs yet{where}")
    return dirs[-1]


def current_test(required=True):
    test = load_state().get("currentTest")
    if required and not test:
        raise Fail("no test started: run hb begin <test name> first (the playbook gives the name)")
    return test


# --------------------------------------------------------------------------- the Pi

def meminfo():
    out = {}
    for line in (read("/proc/meminfo", "") or "").splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            out[key] = int(parts[0])  # kB
    return out


def cpu_times():
    out = {}
    for line in (read("/proc/stat", "") or "").splitlines():
        if line.startswith("cpu"):
            parts = line.split()
            vals = [int(v) for v in parts[1:9]]
            out[parts[0]] = [sum(vals), vals[3] + vals[4]]  # total, idle + iowait
    return out


def vm_counters():
    out = {}
    for line in (read("/proc/vmstat", "") or "").splitlines():
        key, _, val = line.partition(" ")
        if key in ("pswpin", "pswpout"):
            out[key] = int(val)
    return out


def temp_c():
    try:
        return round(int(read("/sys/class/thermal/thermal_zone0/temp")) / 1000.0, 1)
    except (TypeError, ValueError):
        return None


def arm_mhz(which="scaling_cur_freq"):
    try:
        return int(read("/sys/devices/system/cpu/cpu0/cpufreq/" + which)) // 1000
    except (TypeError, ValueError):
        return None


def throttled():
    out = sh(["vcgencmd", "get_throttled"], timeout=5)
    m = re.search(r"0x[0-9a-fA-F]+", out or "")
    return int(m.group(0), 16) if m else None


THROTTLE_BITS = {0: "short of power now", 1: "clock capped now", 2: "throttled now",
                 3: "soft temperature limit now", 16: "short of power since boot",
                 17: "clock capped since boot", 18: "throttled since boot",
                 19: "soft temperature limit since boot"}


def throttle_words(value):
    if value is None:
        return "unknown (no vcgencmd)"
    words = [w for bit, w in THROTTLE_BITS.items() if value & (1 << bit)]
    return ", ".join(words) if words else "none"


def zram_bytes():
    total, found = 0, False
    for path in glob.glob("/sys/block/zram*/mm_stat"):
        parts = (read(path, "") or "").split()
        if len(parts) >= 3:
            total += int(parts[2])
            found = True
    return total if found else None


def proc_children():
    children = {}
    for d in glob.glob("/proc/[0-9]*"):
        stat = read(d + "/stat")
        if not stat:
            continue
        fields = stat[stat.rfind(")") + 2:].split()
        children.setdefault(int(fields[1]), []).append(int(d[6:]))
    return children


def proc_tree(root):
    children, out, stack = proc_children(), [], [root]
    while stack:
        pid = stack.pop()
        out.append(pid)
        stack.extend(children.get(pid, []))
    return out


def proc_kind(pid):
    raw = None
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            raw = f.read()
    except OSError:
        return None
    args = [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]
    if len(args) == 1 and " " in args[0]:
        args = args[0].split()  # Chromium rewrites its title into one string
    if not args:
        return None
    ptype = next((a.split("=", 1)[1] for a in args if a.startswith("--type=")), None)
    if ptype is None:
        exe = os.path.basename(args[0]).lower()
        return "browser" if ("chrom" in exe or exe == "chrome") else None
    if ptype == "gpu-process":
        return "gpu"
    if ptype == "utility":
        sub = next((a for a in args if a.startswith("--utility-sub-type=")), "").lower()
        return "audio" if "audio" in sub else "network" if "network" in sub else "utility"
    return ptype  # renderer, zygote, ...


def chromium_procs(root, with_pss):
    """[pid, kind, cpu ticks, RSS kB, PSS kB or None] for each process under root."""
    out = []
    for pid in proc_tree(root):
        kind = proc_kind(pid)
        stat = read(f"/proc/{pid}/stat")
        if not kind or not stat:
            continue
        f = stat[stat.rfind(")") + 2:].split()
        pss = None
        if with_pss:
            m = re.search(r"^Pss:\s+(\d+)", read(f"/proc/{pid}/smaps_rollup", "") or "", re.M)
            pss = int(m.group(1)) if m else None
        out.append([pid, kind, int(f[11]) + int(f[12]), int(f[21]) * PAGE_KB, pss])
    return out


def other_chromium(exclude_root=None):
    mine = set(proc_tree(exclude_root)) if exclude_root else set()
    found = []
    for d in glob.glob("/proc/[0-9]*"):
        pid = int(d[6:])
        if pid in mine or proc_kind(pid) != "browser":
            continue
        found.append(pid)
    return found


def desktop_session():
    uid = os.getuid()
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    socks = sorted(p for p in glob.glob(os.path.join(runtime, "wayland-*")) if not p.endswith(".lock"))
    if socks:
        owner = os.stat(socks[0]).st_uid
        return {"type": "wayland", "runtime": runtime, "socket": os.path.basename(socks[0]),
                "mine": owner == uid}
    if os.path.exists("/tmp/.X11-unix/X0"):
        xauth = os.environ.get("XAUTHORITY") or os.path.join(HOME, ".Xauthority")
        return {"type": "x11", "display": ":0", "xauthority": xauth if os.path.exists(xauth) else None,
                "mine": os.stat("/tmp/.X11-unix/X0").st_uid == uid}
    return {"type": "none"}


def desktop_env(session):
    env = dict(os.environ)
    if session["type"] == "wayland":
        env["XDG_RUNTIME_DIR"] = session["runtime"]
        env["WAYLAND_DISPLAY"] = session["socket"]
    elif session["type"] == "x11":
        env["DISPLAY"] = session["display"]
        if session.get("xauthority"):
            env["XAUTHORITY"] = session["xauthority"]
    return env


def wlr_outputs():
    """Outputs and modes from wlr-randr (Wayland only)."""
    session = desktop_session()
    if session["type"] != "wayland":
        return None
    out = sh(["wlr-randr"], env=desktop_env(session))
    if out is None:
        return None
    outputs, cur = [], None
    for line in out.splitlines():
        if line and not line[0].isspace():
            cur = {"name": line.split()[0], "enabled": True, "modes": []}
            outputs.append(cur)
        elif cur is not None:
            m = re.match(r"\s+(\d+)x(\d+) px, ([\d.]+) Hz(.*)", line)
            if m:
                cur["modes"].append({"w": int(m.group(1)), "h": int(m.group(2)), "hz": m.group(3),
                                     "current": "current" in m.group(4),
                                     "preferred": "preferred" in m.group(4)})
            elif line.strip().startswith("Enabled:"):
                cur["enabled"] = "yes" in line
    return outputs


def current_display():
    outputs = wlr_outputs()
    if outputs:
        for o in outputs:
            for m in o["modes"]:
                if m["current"] and o["enabled"]:
                    return f"{o['name']} {m['w']}x{m['h']} at {float(m['hz']):.0f} Hz"
    for status in glob.glob("/sys/class/drm/card*-*/status"):
        if (read(status, "") or "").strip() == "connected":
            first_mode = (read(os.path.join(os.path.dirname(status), "modes"), "") or "").split("\n")[0]
            return f"{os.path.basename(os.path.dirname(status))} connected, preferred {first_mode or 'unknown'}"
    return None


def audio_sinks():
    out = sh(["wpctl", "status"])
    if out is None:
        return None
    sinks, in_audio, in_sinks = [], False, False
    for line in out.splitlines():
        bare = line.strip(" \t│├└─")
        if not line.startswith(" ") and line.strip():
            in_audio, in_sinks = line.strip().startswith("Audio"), False
            continue
        if not in_audio:
            continue
        if bare.endswith(":"):
            in_sinks = bare == "Sinks:"
            continue
        if in_sinks:
            m = re.search(r"(\*)?\s*(\d+)\.\s+(.+?)(\s+\[vol:[^\]]*\])?\s*$", line)
            if m:
                sinks.append({"id": int(m.group(2)), "name": m.group(3).strip(), "default": bool(m.group(1))})
            elif not bare:
                in_sinks = False
    return sinks


def keyboards():
    names, block = [], {}
    for line in (read("/proc/bus/input/devices", "") or "").splitlines() + [""]:
        if not line.strip():
            if "kbd" in block.get("H", "") and "sysrq" not in block.get("N", "").lower():
                names.append(block.get("N", "").replace('Name="', "").rstrip('"'))
            block = {}
        elif line[1:2] == ":":
            block[line[0]] = block.get(line[0], "") + line[3:]
    return sorted(set(n for n in names if n))


def find_browser(override=None):
    if override:
        if not os.path.exists(override):
            raise Fail(f"no browser at {override}")
        return override
    for name in ("chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    return None


def browser_binary(path):
    """The real Chromium binary behind a wrapper script."""
    try:
        with open(path, "rb") as f:
            is_script = f.read(2) == b"#!"
    except OSError:
        return path
    if not is_script:
        return path
    for candidate in ("/usr/lib/chromium/chromium", "/usr/lib/chromium-browser/chromium-browser"):
        if os.path.exists(candidate):
            return candidate
    return path


def cached_pct(path):
    """Share of a file already in the page cache (so not a cold start), or None."""
    out = sh(["fincore", "--bytes", "--noheadings", "--output", "RES,SIZE", path])
    parts = (out or "").split()
    if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) > 0:
        return round(100.0 * int(parts[0]) / int(parts[1]), 1)
    return mincore_pct(path)


def mincore_pct(path):
    """The same check without fincore: map the file and ask mincore(2) which
    pages are resident. Reading nothing, so it doesn't warm the cache."""
    try:
        import ctypes
        import ctypes.util
        import mmap
        libc = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6", use_errno=True)
        libc.mmap.restype = ctypes.c_void_p
        libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
        libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_ubyte)]
        libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        size = os.path.getsize(path)
        if not size:
            return None
        fd = os.open(path, os.O_RDONLY)
        try:
            addr = libc.mmap(None, size, mmap.PROT_READ, mmap.MAP_SHARED, fd, 0)
            if addr is None or addr == ctypes.c_void_p(-1).value:
                return None
            try:
                page = os.sysconf("SC_PAGE_SIZE")
                pages = (size + page - 1) // page
                vec = (ctypes.c_ubyte * pages)()
                if libc.mincore(addr, size, vec) != 0:
                    return None
                return round(100.0 * sum(b & 1 for b in bytes(vec)) / pages, 1)
            finally:
                libc.munmap(addr, size)
        finally:
            os.close(fd)
    except Exception:
        return None


def bench_ref():
    commit = (sh(["git", "-C", REPO, "rev-parse", "--short=10", "HEAD"]) or "").strip()
    desc = (sh(["git", "-C", REPO, "describe", "--tags", "--always"]) or "").strip()
    marker = (read(os.path.join(REPO, ".hrbench-ref"), "") or "").strip()
    return {"ref": desc or marker or None, "commit": commit or marker or "unknown"}


def environment(full=False, browser=None):
    """What the report needs to say about the Pi. Never starts Chromium, so a
    later cold launch stays cold."""
    mem = meminfo()
    osr = dict(re.findall(r'^(\w+)="?([^"\n]*)"?', read("/etc/os-release", "") or "", re.M))
    issue = read("/boot/firmware/issue.txt") or read("/boot/issue.txt")
    session = desktop_session()
    env = {
        "model": (read("/proc/device-tree/model", "") or "").strip("\0\n ") or None,
        "memTotalMB": round(mem.get("MemTotal", 0) / 1024),
        "os": osr.get("PRETTY_NAME"),
        "image": issue.strip().splitlines()[0] if issue and issue.strip() else None,
        "kernel": platform.release(),
        "machine": platform.machine(),
        "userland": (sh(["dpkg", "--print-architecture"]) or "").strip() or None,
        "uptimeS": int(float((read("/proc/uptime", "0 0") or "0 0").split()[0])),
        "session": session["type"],
        "display": current_display(),
        "browser": browser,
        "browserPackage": (sh(["dpkg-query", "-W", "-f=${Package} ${Version}\n",
                               "chromium", "chromium-browser"]) or "").strip() or None,
        "armMaxMHz": arm_mhz("cpuinfo_max_freq"),
        "cmaTotalMB": round(mem["CmaTotal"] / 1024) if mem.get("CmaTotal") else None,
        "bench": bench_ref(),
        "runner": RUNNER_VERSION,
        "python": platform.python_version(),
    }
    if full:
        policy = sh(["apt-cache", "policy", "chromium"], timeout=30) or ""
        origin = re.search(r"\*\*\*.*\n\s+\d+\s+(\S+)", policy)
        env["browserOrigin"] = origin.group(1) if origin else None
        flatpak = sh(["flatpak", "list", "--app", "--columns=application"]) or ""
        env["flatpakChromium"] = "chromium" in flatpak.lower()
        env["snapChromium"] = sh(["snap", "list", "chromium"]) is not None
        env["keyboards"] = keyboards()
        env["audioSinks"] = audio_sinks()
        env["zram"] = (sh(["zramctl", "--output", "NAME,DISKSIZE,DATA,COMPR,TOTAL", "--noheadings"]) or "").strip() or None
        env["gpuMem"] = (sh(["vcgencmd", "get_mem", "gpu"]) or "").strip() or None
    return env


def snapshot():
    mem = meminfo()
    out = {"t": round(time.time(), 2), "tempC": temp_c(), "armMHz": arm_mhz(), "throttled": throttled(),
           "memAvailMB": round(mem.get("MemAvailable", 0) / 1024),
           "swapUsedMB": round((mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)) / 1024),
           "load": (read("/proc/loadavg", "") or "").split()[:3]}
    out.update(vm_counters())
    z = zram_bytes()
    if z is not None:
        out["zramMB"] = round(z / 1048576, 1)
    return out


class Sampler(threading.Thread):
    """Samples the system and Chromium's processes every couple of seconds."""

    def __init__(self, path, root_pid):
        super().__init__(daemon=True)
        self.file = open(path, "w")
        self.root = root_pid
        self.stop_event = threading.Event()
        self.latest, self.cpu_now, self.n = {}, None, 0

    def run(self):
        prev = None
        while not self.stop_event.is_set():
            try:
                s = self.sample()
                if prev and "cpu" in prev:
                    (t1, i1), (t2, i2) = prev["cpu"]["cpu"], s["cpu"]["cpu"]
                    if t2 > t1:
                        self.cpu_now = round(100.0 * ((t2 - t1) - (i2 - i1)) / (t2 - t1))
                self.latest, prev = s, s
                self.file.write(json.dumps(s) + "\n")
                self.file.flush()
            except Exception as e:  # sampling must never kill a run
                self.file.write(json.dumps({"t": time.time(), "error": str(e)}) + "\n")
            self.n += 1
            self.stop_event.wait(SAMPLE_EVERY_S)
        self.file.close()

    def sample(self):
        mem = meminfo()
        s = {"t": round(time.time(), 2), "cpu": cpu_times(),
             "memAvailKB": mem.get("MemAvailable"),
             "swapUsedKB": mem.get("SwapTotal", 0) - mem.get("SwapFree", 0),
             "cmaFreeKB": mem.get("CmaFree"), "tempC": temp_c(), "armMHz": arm_mhz(),
             "procs": chromium_procs(self.root, with_pss=self.n % 5 == 1)}
        s.update(vm_counters())
        if self.n % 2 == 0:
            s["throttled"] = throttled()
        z = zram_bytes()
        if z is not None:
            s["zramBytes"] = z
        return s

    def stop(self):
        self.stop_event.set()
        self.join(5)


# --------------------------------------------------------------------------- DevTools over a pipe

class CDPError(Exception):
    pass


class CDP:
    """Chrome DevTools protocol over --remote-debugging-pipe: JSON messages
    separated by NUL bytes. Chromium reads fd 3 and writes fd 4."""

    def __init__(self, read_fd, write_fd):
        self.read_fd, self.write_fd = read_fd, write_fd
        self.next_id, self.pending, self.lock = 0, {}, threading.Lock()
        self.alive = True
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        buf = bytearray()
        while True:
            try:
                chunk = os.read(self.read_fd, 1 << 16)
            except OSError:
                break
            if not chunk:
                break
            buf.extend(chunk)
            while True:
                end = buf.find(b"\0")
                if end < 0:
                    break
                raw = bytes(buf[:end])
                del buf[:end + 1]
                try:
                    msg = json.loads(raw)
                except ValueError:
                    continue
                if "id" in msg:
                    with self.lock:
                        slot = self.pending.get(msg["id"])
                    if slot:
                        slot[1] = msg
                        slot[0].set()
        self.alive = False
        with self.lock:
            for slot in self.pending.values():
                slot[0].set()

    def send(self, method, params=None, session=None, timeout=30):
        if not self.alive:
            raise CDPError("Chromium has closed")
        with self.lock:
            self.next_id += 1
            msg_id = self.next_id
            slot = [threading.Event(), None]
            self.pending[msg_id] = slot
        msg = {"id": msg_id, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        data = json.dumps(msg).encode() + b"\0"
        try:
            while data:
                data = data[os.write(self.write_fd, data):]
        except OSError:
            raise CDPError("Chromium has closed")
        done = slot[0].wait(timeout)
        with self.lock:
            self.pending.pop(msg_id, None)
        if not done:
            raise CDPError(f"{method} got no answer in {timeout} s")
        reply = slot[1]
        if reply is None:
            raise CDPError("Chromium has closed")
        if "error" in reply:
            raise CDPError(f"{method}: {reply['error'].get('message')}")
        return reply.get("result", {})

    def evaluate(self, expression, session, timeout=10):
        r = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True},
                      session, timeout)
        if "exceptionDetails" in r:
            raise CDPError("page script error: " + str(r["exceptionDetails"].get("text")))
        return r.get("result", {}).get("value")


BASE_FLAGS = [
    "--no-first-run", "--no-default-browser-check", "--password-store=basic",
    "--noerrdialogs", "--disable-session-crashed-bubble", "--hide-crash-restore-bubble",
    "--disable-infobars", "--autoplay-policy=no-user-gesture-required",
    "--enable-precise-memory-info",
]


class Browser:
    def __init__(self, spec, run_dir):
        self.spec, self.run_dir = spec, run_dir
        self.proc, self.cdp, self.session = None, None, None

    def start(self):
        spec = self.spec
        flags = ["--remote-debugging-pipe", "--user-data-dir=" + PROFILE] + BASE_FLAGS
        if spec["headless"]:
            env = dict(os.environ)
            flags += ["--headless=new", "--window-size=1280,720"]
        else:
            session = desktop_session()
            if session["type"] == "none":
                raise Fail("no desktop session on the Pi: log in to the desktop first")
            env = desktop_env(session)
            if session["type"] == "wayland":
                flags.append("--ozone-platform=wayland")
            flags.append("--kiosk")
        if spec.get("gc"):
            flags.append("--js-flags=--expose-gc")
        flags += spec.get("flags", [])
        cmd = [spec["browser"]] + flags + [spec["url"]]
        cmd_r, cmd_w = os.pipe()   # we write commands; Chromium reads them on fd 3
        res_r, res_w = os.pipe()   # Chromium writes answers on fd 4; we read them
        # A shell trampoline puts the pipe ends on fds 3 and 4, then execs Chromium.
        tramp = f'exec 3<&{cmd_r} 4>&{res_w}'
        tramp += "".join(f" {fd}>&-" for fd in (cmd_r, res_w) if fd not in (3, 4))
        tramp += '; exec "$@"'
        self.log = open(os.path.join(self.run_dir, "chromium.log"), "wb")
        self.proc = subprocess.Popen(["/bin/sh", "-c", tramp, "sh"] + cmd, env=env,
                                     stdin=subprocess.DEVNULL, stdout=self.log,
                                     stderr=subprocess.STDOUT, pass_fds=(cmd_r, res_w),
                                     start_new_session=True)
        os.close(cmd_r)
        os.close(res_w)
        self.cdp = CDP(res_r, cmd_w)
        return cmd

    def attach(self, timeout=90):
        deadline = time.time() + timeout
        want = self.spec["url"].split("?")[0]
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise Fail(f"Chromium exited at start (code {self.proc.returncode}): {self.log_tail()}")
            try:
                targets = self.cdp.send("Target.getTargets", timeout=10)["targetInfos"]
            except CDPError:
                targets = []
            for t in targets:
                if t.get("type") == "page" and t.get("url", "").startswith(want):
                    r = self.cdp.send("Target.attachToTarget", {"targetId": t["targetId"], "flatten": True})
                    self.session = r["sessionId"]
                    return self.session
            time.sleep(0.25)
        raise Fail(f"the page didn't open within {timeout} s: {self.log_tail()}")

    def log_tail(self):
        text = read(os.path.join(self.run_dir, "chromium.log"), "") or ""
        lines = [l for l in text.splitlines() if l.strip()]
        fatal = [l for l in lines if ":FATAL:" in l]
        line = (fatal or lines or ["no output"])[0 if fatal else -1]
        return line.split("] ", 1)[-1][:240]

    def close(self):
        if not self.proc:
            return
        if self.proc.poll() is None:
            try:
                self.cdp.send("Browser.close", timeout=5)
            except CDPError:
                pass
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                pass
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(self.proc.pid, sig)  # leftover renderers, if any
            except (ProcessLookupError, PermissionError):
                break
            time.sleep(1)
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            pass


# --------------------------------------------------------------------------- one run (the worker)

POLL_JS = """JSON.stringify((() => {
  const b = window.__bench || null, k = window.__keys || null;
  const t = performance.timing;
  return {
    b: b && {readyAt: b.readyAt || null, startedAt: b.startedAt || null, endedAt: b.endedAt || null,
             progress: b.progress || null, done: !!b.done, error: b.error || null},
    k: k && {held: k.held || [], seen: k.seen || []},
    vis: document.visibilityState, focus: document.hasFocus(),
    win: [innerWidth, innerHeight, screen.width, screen.height, devicePixelRatio],
    loadAt: (t && t.loadEventEnd) || 0
  };
})())"""


def norm_combo(combo):
    return "+".join(sorted(k for k in re.split(r"[+ ,]+", combo) if k))


def combo_seen(seen, combo):
    want = set(norm_combo(combo).split("+"))
    return any(want <= set(s.split("+")) for s in seen)


class Status:
    def __init__(self, run_dir, spec):
        self.path = os.path.join(run_dir, "status.json")
        self.data = read_json(self.path, {}) or {}
        self.data.update({"state": "starting", "name": spec["name"], "kind": spec["kind"],
                          "pid": os.getpid()})
        self.data.setdefault("t0", time.time())
        self.data.setdefault("events", [])
        self.flush()

    def set(self, **kw):
        self.data.update(kw)
        self.flush()

    def event(self, text):
        self.data["events"].append([round(time.time(), 1), text])
        self.flush()

    def flush(self):
        write_json(self.path, self.data)


def worker(run_dir):
    spec = read_json(os.path.join(run_dir, "spec.json"))
    status = Status(run_dir, spec)
    rec = {"name": spec["name"], "kind": spec["kind"], "dir": run_dir, "spec": spec,
           "invalid": [], "warnings": [], "timings": {}}
    browser = sampler = None
    try:
        rec["environment"] = environment(browser=spec["browser"])
        if spec["kind"] == "launch":
            binary = browser_binary(spec["browser"])
            rec["launch"] = {"binary": binary, "cachedPct": cached_pct(binary),
                             "profileExisted": os.path.isdir(PROFILE)}
        others = other_chromium()
        if others:
            rec["invalid"].append("another Chromium was already running")
        rec["before"] = snapshot()
        browser = Browser(spec, run_dir)
        rec["timings"]["launchedAt"] = time.time()
        rec["command"] = browser.start()
        sampler = Sampler(os.path.join(run_dir, "samples.jsonl"), browser.proc.pid)
        sampler.start()
        session = browser.attach()
        if spec.get("cpuThrottle"):
            browser.cdp.send("Emulation.setCPUThrottlingRate", {"rate": spec["cpuThrottle"]}, session)
        status.set(state="running")
        outcome = watch(spec, status, browser, session, sampler, rec)
        collect(spec, browser, session, rec, outcome)
        rec["state"] = outcome
    except (Fail, CDPError) as e:
        rec["state"], rec["error"] = "failed", str(e)
    except Exception as e:  # report anything unexpected rather than dying silently
        rec["state"], rec["error"] = "failed", f"{type(e).__name__}: {e}"
    finally:
        if sampler:
            sampler.stop()
        if browser:
            browser.close()
        rec["timings"]["finishedAt"] = time.time()
        rec["after"] = snapshot()
        finish(rec, status)


def watch(spec, status, browser, session, sampler, rec):
    """Poll the page once a second until the run's end condition."""
    t_launch = rec["timings"]["launchedAt"]
    kind, until = spec["kind"], spec["until"]
    stop_path = os.path.join(rec["dir"], "stop")
    last_phase, last_race, seen, ready_at, failures = None, 0, [], None, 0
    flags = {"hidden": False, "unfocused": False, "notFullscreen": False, "throttleWarned": False}
    while True:
        time.sleep(POLL_EVERY_S)
        elapsed = time.time() - t_launch
        if browser.proc.poll() is not None:
            raise Fail(f"Chromium closed unexpectedly (code {browser.proc.returncode}): {browser.log_tail()}")
        try:
            page = json.loads(browser.cdp.evaluate(POLL_JS, session) or "{}")
            failures = 0
        except (CDPError, ValueError) as e:
            failures += 1
            if failures >= 20:
                raise Fail(f"lost contact with the page: {e}")
            continue
        b, k, win = page.get("b"), page.get("k"), page.get("win") or []
        rec["page"] = {"window": win[:2], "screen": win[2:4], "dpr": win[4] if len(win) > 4 else None}
        if page.get("vis") not in (None, "visible"):
            flags["hidden"] = True
        if not spec["headless"]:
            if page.get("focus") is False and not flags["unfocused"]:
                flags["unfocused"] = True
                status.event("warning: the game window doesn't have keyboard focus")
            if len(win) >= 4 and (abs(win[0] - win[2]) > 4 or abs(win[1] - win[3]) > 4):
                flags["notFullscreen"] = True
        if ready_at is None:
            if b and b.get("readyAt"):
                ready_at = b["readyAt"] / 1000.0
            elif not b and page.get("loadAt") and elapsed > 10 and kind != "bench":
                ready_at = page["loadAt"] / 1000.0
                rec.setdefault("launch", {})["approximate"] = True
            if ready_at:
                rec["timings"]["readyAt"] = ready_at
                status.event(f"ready: the page is up after {ready_at - t_launch:.1f} s")
        progress = (b or {}).get("progress") or {}
        if progress.get("phase") and progress["phase"] != last_phase:
            last_phase = progress["phase"]
            status.event(f"phase: {last_phase}")
        race, total = progress.get("race") or 0, progress.get("races") or 1
        if race and race != last_race and total > 1:
            last_race = race
            status.event(f"race {race} of {total}")
        for combo in (k or {}).get("seen", []):
            combo = norm_combo(combo)
            if combo not in seen:
                seen.append(combo)
                status.event(f"keys: {combo}")
        th = sampler.latest.get("throttled")
        if th is not None and th & 0xF and not flags["throttleWarned"]:
            flags["throttleWarned"] = True
            status.event("warning: the Pi is throttling or short of power right now")
        state = "ready" if (kind == "launch" and ready_at) else "running"
        status.set(state=state, elapsed=round(elapsed), phase=last_phase, race=last_race, races=total,
                   seen=seen, tempC=sampler.latest.get("tempC"), cpuPct=sampler.cpu_now)
        stop = os.path.exists(stop_path)
        rec["flags"], rec["keysSeen"] = flags, seen
        if until == "done":
            if b and b.get("error"):
                raise Fail(f"the bench reported an error: {b['error']}")
            if b and b.get("done"):
                return "done"
            if not b and elapsed > 45:
                raise Fail("the page has no bench interface (window.__bench): is it the bench-v1 page?")
            if stop:
                return "stopped"
            if elapsed > spec["timeout"]:
                raise Fail(f"the run didn't finish within {spec['timeout']} s")
        elif until == "ready":
            if ready_at and "seconds" not in rec.get("launch", {}):
                launch_measured(spec, browser, session, rec, status, ready_at)
            if stop:
                return "done" if ready_at else "stopped"
            if ready_at and time.time() - ready_at > spec["seconds"]:
                return "done"
            if not ready_at and elapsed > spec["timeout"]:
                raise Fail(f"the page didn't come up within {spec['timeout']} s")
        else:  # until == "time"
            if stop:
                return "stopped" if kind == "warmup" else "done"
            if elapsed >= spec["seconds"]:
                return "done"


def launch_measured(spec, browser, session, rec, status, ready_at):
    launch = rec.setdefault("launch", {})
    launch["seconds"] = round(ready_at - rec["timings"]["launchedAt"], 2)
    pct = launch.get("cachedPct")
    launch["cold"] = None if pct is None else pct < 20
    shot = screenshot(browser, session, rec["dir"])
    if shot:
        rec["screenshot"] = shot
    rec["say"] = say_launch(launch)
    status.set(state="ready", readyText=describe_launch(rec))


def screenshot(browser, session, run_dir):
    try:
        import base64
        data = browser.cdp.send("Page.captureScreenshot", {"format": "png"}, session, timeout=30)["data"]
        path = os.path.join(run_dir, "screenshot.png")
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))
        return path
    except (CDPError, KeyError, ValueError, OSError):
        return None


def collect(spec, browser, session, rec, outcome):
    """Read the bench's result and Chromium's GPU state before closing."""
    try:
        rec["browserVersion"] = browser.cdp.send("Browser.getVersion", timeout=10).get("product")
    except CDPError:
        pass
    try:
        info = browser.cdp.send("SystemInfo.getInfo", timeout=30).get("gpu", {})
        aux = info.get("auxAttributes", {})
        rec["gpu"] = {"featureStatus": info.get("featureStatus", {}),
                      "glRenderer": aux.get("glRenderer"), "glVersion": aux.get("glVersion"),
                      "displayType": aux.get("displayType")}
    except CDPError:
        pass
    if spec["kind"] in ("bench", "play") and outcome == "done":
        raw = browser.cdp.evaluate(
            "JSON.stringify({r: (window.__bench && window.__bench.result) || null,"
            " s: window.__bench && window.__bench.startedAt, e: window.__bench && window.__bench.endedAt})",
            session, timeout=30)
        got = json.loads(raw or "{}")
        rec["result"] = got.get("r")
        if got.get("s"):
            rec["timings"]["startedAt"] = got["s"] / 1000.0
        if got.get("e"):
            rec["timings"]["endedAt"] = got["e"] / 1000.0
    if spec.get("screenshot") and spec["kind"] != "launch":
        shot = screenshot(browser, session, rec["dir"])
        if shot:
            rec["screenshot"] = shot


def finish(rec, status):
    run_dir = rec["dir"]
    samples = [s for s in (json.loads(l) for l in (read(os.path.join(run_dir, "samples.jsonl"), "") or "").splitlines() if l.strip()) if "cpu" in s]
    t = rec["timings"]
    rec["system"] = summarize_samples(samples, t.get("startedAt"), t.get("endedAt"))
    if rec["kind"] == "bench" and rec.get("result"):
        races = rec["result"].get("races") or []
        rec["system"]["chromiumMBAfterRace"] = [chromium_mb_near(samples, r.get("endedAt", 0) / 1000.0) for r in races]
    judge(rec)
    rec.pop("dir", None)
    write_json(os.path.join(run_dir, "run.json"), rec)
    status.set(state=rec["state"], say=rec.get("say"), error=rec.get("error"))
    status.event(rec["state"])
    state = load_state()
    if rec["state"] != "failed" or rec["kind"] == "warmup":
        state["lastRunEnd"] = time.time()
    save_state(state)
    lock = read_json(LOCK_FILE, {}) or {}
    if lock.get("run") == run_dir:
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass


def chromium_mb_near(samples, when):
    """Chromium's proportional memory (PSS) in the sample nearest a moment."""
    with_pss = [s for s in samples if len(s.get("procs", [])) >= 3 and all(p[4] for p in s["procs"])]
    if not with_pss or not when:
        return None
    s = min(with_pss, key=lambda x: abs(x["t"] - when))
    return round(sum(p[4] for p in s["procs"]) / 1024)


def summarize_samples(samples, t_from=None, t_to=None):
    window = [s for s in samples if (not t_from or s["t"] >= t_from - 1) and (not t_to or s["t"] <= t_to + 1)]
    if len(window) < 2:
        window = samples
    if len(window) < 2:
        return {}
    out, busy, core_max = {"samples": len(window), "seconds": round(window[-1]["t"] - window[0]["t"])}, [], 0.0
    for a, b in zip(window, window[1:]):
        for name, (t2, i2) in b["cpu"].items():
            if name not in a["cpu"]:
                continue
            t1, i1 = a["cpu"][name]
            if t2 > t1:
                pct = 100.0 * ((t2 - t1) - (i2 - i1)) / (t2 - t1)
                if name == "cpu":
                    busy.append(pct)
                else:
                    core_max = max(core_max, pct)
    if busy:
        out["cpuAvgPct"] = round(sum(busy) / len(busy))
        out["cpuMaxPct"] = round(max(busy))
        out["coreMaxPct"] = round(core_max)
    # Each process from its own first sample to its last: Chromium starts its
    # helpers after the first sample is taken.
    first_seen, last_seen = {}, {}
    for s in window:
        for p in s.get("procs", []):
            first_seen.setdefault(p[0], (s["t"], p))
            last_seen[p[0]] = (s["t"], p)
    by_kind = {}
    for pid, (t1, p1) in first_seen.items():
        t2, p2 = last_seen[pid]
        if t2 - t1 >= SAMPLE_EVERY_S * 1.5:
            by_kind[p1[1]] = by_kind.get(p1[1], 0.0) + 100.0 * (p2[2] - p1[2]) / CLK_TCK / (t2 - t1)
    out["chromiumCpuPctOfCore"] = {k: round(v) for k, v in sorted(by_kind.items())}
    avail = [s["memAvailKB"] for s in window if s.get("memAvailKB") is not None]
    if avail:
        out["memAvailMinMB"] = round(min(avail) / 1024)
    out["swapUsedMaxMB"] = round(max(s.get("swapUsedKB", 0) for s in window) / 1024)
    out["swapInPages"] = window[-1].get("pswpin", 0) - window[0].get("pswpin", 0)
    out["swapOutPages"] = window[-1].get("pswpout", 0) - window[0].get("pswpout", 0)
    zram = [s["zramBytes"] for s in window if s.get("zramBytes") is not None]
    if zram:
        out["zramMaxMB"] = round(max(zram) / 1048576, 1)
    rss = [sum(p[3] for p in s.get("procs", [])) for s in window if s.get("procs")]
    if rss:
        out["chromiumRssMaxMB"] = round(max(rss) / 1024)
    pss = [sum(p[4] for p in s["procs"]) for s in window
           if len(s.get("procs", [])) >= 3 and all(p[4] for p in s["procs"])]
    if pss:
        out["chromiumPssMaxMB"] = round(max(pss) / 1024)
    cma = [s["cmaFreeKB"] for s in window if s.get("cmaFreeKB") is not None]
    if cma:
        out["cmaFreeMinMB"] = round(min(cma) / 1024)
    temps = [s["tempC"] for s in window if s.get("tempC") is not None]
    if temps:
        out["tempStartC"], out["tempMaxC"] = temps[0], max(temps)
    mhz = [s["armMHz"] for s in window if s.get("armMHz")]
    if mhz:
        out["armMinMHz"], out["armMaxMHz"] = min(mhz), max(mhz)
    th = [s["throttled"] for s in window if s.get("throttled") is not None]
    if th:
        any_now = 0
        for v in th:
            any_now |= v & 0xF
        out["throttledDuring"] = hex(any_now)
    return out


# --------------------------------------------------------------------------- verdicts and words

def frames_of(result):
    return (result or {}).get("frames") or {}


def judge(rec):
    """Validity, verdict and the line for the agent to say."""
    spec, system = rec["spec"], rec.get("system", {})
    flags = rec.get("flags", {})
    if spec["headless"]:
        rec["invalid"].append("a dry run in headless Chromium, not the Pi's screen")
    before, after = rec.get("before", {}).get("throttled"), rec.get("after", {}).get("throttled")
    during = int(system.get("throttledDuring", "0x0"), 16)
    if during:
        rec["invalid"].append(f"throttled or short of power during the run ({throttle_words(during)})")
    elif before is not None and after is not None and (after & ~before) & 0xF0000:
        rec["invalid"].append(f"throttled or short of power during the run ({throttle_words(after & ~before)})")
    if flags.get("hidden"):
        rec["invalid"].append("the page was hidden during the run")
    if flags.get("unfocused") and spec["kind"] in ("keys", "play"):
        rec["invalid"].append("the game window didn't have keyboard focus")
    elif flags.get("unfocused"):
        rec["warnings"].append("the game window didn't have keyboard focus")
    if flags.get("notFullscreen"):
        rec["warnings"].append("the window wasn't full screen")
    result = rec.get("result") or {}
    audio = result.get("audio") or {}
    if spec["kind"] == "bench" and audio and audio.get("state") != "running":
        rec["warnings"].append(f"sound wasn't playing (audio state {audio.get('state')}), so its cost isn't in the numbers")
    if (result.get("heap") or {}).get("looksBucketed"):
        rec["warnings"].append("JS heap figures look rounded: was --enable-precise-memory-info dropped?")
    rec["valid"] = not rec["invalid"] and rec["state"] != "failed"
    if spec["kind"] in ("bench", "play") and rec["state"] == "done":
        verdict(rec)
    if spec["kind"] == "keys":
        seen = rec.get("keysSeen", [])
        rec["keys"] = {"seen": seen, "missing": [c for c in KEY_COMBOS if not combo_seen(seen, c)]}
    rec["say"] = say(rec)


def verdict(rec):
    f, system, criterion = frames_of(rec.get("result")), rec.get("system", {}), rec["spec"].get("criterion", "normal")
    if f.get("shareOver35") is None:
        rec["verdict"], rec["reasons"] = None, ["the bench didn't report frame times"]
        return
    on_time = 1.0 - f["shareOver35"]
    long_frames = f.get("over100After5s")
    swap_io = system.get("swapInPages", 0) + system.get("swapOutPages", 0)
    rec["onTimePct"] = round(100 * on_time, 1)
    reasons = []
    if on_time >= PASS_LINE["pass_share"] and long_frames == 0:
        v = "PASS"
    elif on_time >= PASS_LINE["marginal_share"]:
        v = "MARGINAL"
    else:
        v = "FAIL"
    if long_frames is None:
        reasons.append("the bench didn't report long frames")
        v = "MARGINAL" if v == "PASS" else v
    elif long_frames:
        reasons.append(f"{long_frames} frame(s) over {PASS_LINE['long_frame_ms']} ms after the first 5 s")
    if swap_io:
        reasons.append(f"swapping during the run ({swap_io} pages)")
        v = "MARGINAL" if v == "PASS" else v
    rec["frameVerdict"], rec["frameReasons"] = v, list(reasons)
    if criterion == "stress":
        v = "PASS" if on_time >= PASS_LINE["stress_share"] else "FAIL"
        reasons = [f"stress needs {PASS_LINE['stress_share']:.0%} on time"] if v == "FAIL" else []
    elif criterion == "soak":
        heaps = [r.get("heapBytes") for r in (rec["result"].get("races") or []) if r.get("heapBytes")]
        growth = (heaps[-1] - heaps[0]) / heaps[0] if len(heaps) >= 2 else None
        rec["heapGrowthPct"] = None if growth is None else round(100 * growth, 1)
        reasons = []
        if growth is None:
            reasons.append("the bench didn't report the heap after each Race")
        elif growth > PASS_LINE["soak_heap_growth"]:
            reasons.append(f"JS heap grew {growth:.0%} from the first Race to the last")
        if swap_io:
            reasons.append(f"swapping during the Races ({swap_io} pages)")
        v = "FAIL" if reasons else "PASS"
    rec["verdict"], rec["reasons"] = v, reasons


def pct_words(p):
    return f"{p:.1f}" if 89 <= p < 99.95 else f"{p:.0f}"


def say_launch(launch):
    secs = launch["seconds"]
    when = {True: "from a cold start", False: "with Chromium already in memory"}.get(launch.get("cold"), "")
    amount = f"{secs:.1f}" if secs < 10 else f"{secs:.0f}"
    return f"The title screen took about {amount} seconds{(' ' + when) if when else ''}."


def say(rec):
    kind, state = rec["kind"], rec["state"]
    if state == "failed":
        return f"That run failed: {rec.get('error', 'unknown error').rstrip('.?! ')}."
    if kind == "warmup":
        return "Warm-up done." if state == "done" else "Warm-up stopped."
    if kind == "launch" and rec.get("launch", {}).get("seconds") is not None:
        return say_launch(rec["launch"])
    if kind == "keys":
        n = len(KEY_COMBOS) - len(rec["keys"]["missing"])
        return f"I saw {n} of the {len(KEY_COMBOS)} key combinations."
    if state == "stopped":
        return "Stopped."
    if rec["invalid"]:
        return f"This run doesn't count: {rec['invalid'][0]}."
    if rec.get("onTimePct") is None:
        return "Done, but the bench reported no frame times."
    lead = f"{pct_words(rec['onTimePct'])} percent of frames on time"
    if kind == "play":
        return lead + " while you played."
    words = {"normal": {"PASS": "That passes.", "MARGINAL": "That's marginal.", "FAIL": "That fails."},
             "stress": {"PASS": "It held up under stress.", "FAIL": "It didn't hold up under stress."},
             "soak": {"PASS": "No memory growth and no swapping.", "FAIL": "The soak failed: " + "; ".join(rec.get("reasons", [])) + "."}}
    return f"{lead}. {words[rec['spec'].get('criterion', 'normal')].get(rec.get('verdict'), '')}".strip()


def mb(v):
    return "?" if v is None else f"{v / 1048576:.1f} MB"


def describe_launch(rec):
    launch = rec.get("launch", {})
    cold = {True: "cold", False: "warm"}.get(launch.get("cold"), "cold or warm unknown")
    cached = launch.get("cachedPct")
    lines = [f"ready: {rec['name']}: title screen after {launch.get('seconds')} s ({cold}"
             + (f", Chromium {cached}% cached beforehand" if cached is not None else "") + ")"]
    if launch.get("approximate"):
        lines.append("  approximate: the page has no bench interface, so this is page load, not first frame")
    lines.append("  the window stays open: ask your questions, then run hb stop")
    lines.append(f'  say: "{rec.get("say")}"')
    return "\n".join(lines)


def describe(rec, path):
    """The text an agent reads after a run."""
    spec, system = rec["spec"], rec.get("system", {})
    head = f"{rec['state']}: {rec['name']}"
    if spec.get("query"):
        head += f"  ({spec['query']}{' ' + ' '.join(spec['flags']) if spec.get('flags') else ''})"
    lines = [head]
    if rec.get("error"):
        lines.append(f"  error: {rec['error']}")
    if rec.get("verdict") or rec.get("invalid"):
        v = "INVALID" if rec["invalid"] else rec.get("verdict")
        detail = "; ".join(rec["invalid"] or rec.get("reasons") or [])
        lines.append(f"  verdict: {v}" + (f" ({detail})" if detail else ""))
        if rec.get("frameVerdict") and (rec["invalid"] or rec["spec"].get("criterion", "normal") != "normal"):
            lines.append(f"  frame timing alone: {rec['frameVerdict']}"
                         + (f" ({'; '.join(rec.get('frameReasons', []))})" if rec.get("frameReasons") else ""))
    f = frames_of(rec.get("result"))
    if f:
        lines.append(f"  frames: {rec.get('onTimePct')}% on time; p50 {f.get('p50Ms')} ms, p95 {f.get('p95Ms')},"
                     f" p99 {f.get('p99Ms')}, max {f.get('maxMs')}; long frames {f.get('over100After5s')}")
        phases = (rec["result"].get("phases") or {})
        if phases:
            lines.append("  by phase: " + ", ".join(
                f"{k} {100 * (1 - v.get('shareOver35', 0)):.1f}%" for k, v in phases.items() if isinstance(v, dict)))
        sm = rec["result"].get("scriptMs") or {}
        if sm:
            lines.append(f"  script time: p50 {sm.get('p50')} ms, p95 {sm.get('p95')} ms")
    if system.get("cpuAvgPct") is not None:
        kinds = ", ".join(f"{k} {v}%" for k, v in system.get("chromiumCpuPctOfCore", {}).items() if v)
        lines.append(f"  cpu: average {system['cpuAvgPct']}% of all {os.cpu_count()} cores, busiest core {system.get('coreMaxPct')}%"
                     + (f"; Chromium per process (share of one core): {kinds}" if kinds else ""))
    if system.get("memAvailMinMB") is not None:
        chromium = system.get("chromiumPssMaxMB") or system.get("chromiumRssMaxMB")
        lines.append(f"  memory: lowest free {system['memAvailMinMB']} MB; Chromium up to {chromium} MB;"
                     f" swap used {system.get('swapUsedMaxMB')} MB; swap in/out {system.get('swapInPages')}/{system.get('swapOutPages')} pages")
    heap = (rec.get("result") or {}).get("heap") or {}
    if heap:
        lines.append(f"  JS heap: {mb(heap.get('startBytes'))} -> {mb(heap.get('endBytes'))}")
    if rec.get("heapGrowthPct") is not None:
        lines.append(f"  heap growth first to last Race: {rec['heapGrowthPct']}%;"
                     f" Chromium memory after each Race: {system.get('chromiumMBAfterRace')} MB")
    if system.get("tempMaxC") is not None:
        lines.append(f"  heat: {system.get('tempStartC')} -> {system['tempMaxC']} C; clock {system.get('armMinMHz')}-{system.get('armMaxMHz')} MHz;"
                     f" throttling: {throttle_words(int(system.get('throttledDuring', '0x0'), 16)) if 'throttledDuring' in system else 'unknown'}")
    gpu = rec.get("gpu") or {}
    if gpu.get("featureStatus"):
        fs = gpu["featureStatus"]
        lines.append("  GPU: " + ", ".join(f"{k} {fs[k]}" for k in ("2d_canvas", "gpu_compositing", "webgl", "rasterization") if k in fs)
                     + (f" (renderer: {gpu.get('glRenderer')})" if gpu.get("glRenderer") else ""))
    if rec["kind"] == "launch" and rec.get("launch"):
        lines.append("  " + describe_launch(rec).splitlines()[0][len("ready: "):])
    if rec["kind"] == "keys":
        lines.append(f"  key combinations seen: {', '.join(rec['keys']['seen']) or 'none'}")
        lines.append(f"  missing: {', '.join(rec['keys']['missing']) or 'none'}")
    for w in rec.get("warnings", []):
        lines.append(f"  warning: {w}")
    if rec.get("say"):
        lines.append(f'  say: "{rec["say"]}"')
    lines.append(f"  saved: {path}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- commands

def active_run():
    lock = read_json(LOCK_FILE)
    if not lock:
        return None
    try:
        os.kill(lock["pid"], 0)
        alive = True
    except (ProcessLookupError, KeyError, TypeError):
        alive = False
    except PermissionError:
        alive = True
    st = read_json(os.path.join(lock.get("run", ""), "status.json"), {}) or {}
    if alive and st.get("state") not in FINAL_STATES:
        return lock
    if st and st.get("state") not in FINAL_STATES:
        st["state"], st["error"] = "failed", "the runner stopped unexpectedly"
        st.setdefault("events", []).append([round(time.time(), 1), "failed"])
        write_json(os.path.join(lock["run"], "status.json"), st)
    try:
        os.remove(LOCK_FILE)
    except OSError:
        pass
    return None


def best_config():
    commit = bench_ref()["commit"]
    best = load_state().get("best", {}).get(commit)
    if not best:
        raise Fail("no best configuration yet: run the detail-and-resolution test first, which ends with hb best --set <run>")
    return best


def merge_query(*parts):
    merged = {}
    for part in parts:
        for key, val in urllib.parse.parse_qsl(part or "", keep_blank_values=True):
            merged[key] = val
    return urllib.parse.urlencode(merged)


def start(args, kind, until, query, **extra):
    os.makedirs(ROOT, exist_ok=True)
    test = current_test()
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,40}$", args.name) or "--" in args.name:
        raise Fail("run names use letters, digits, dots and single dashes or underscores")
    lock = active_run()
    if lock:
        raise Fail(f"a run is already going: {lock.get('name')}. Wait for it (hb wait) or stop it (hb stop)")
    browser = find_browser(args.browser)
    if not browser:
        raise Fail("Chromium isn't installed on the Pi")
    page = os.path.abspath(args.page or DEFAULT_PAGE)
    if not os.path.exists(page):
        raise Fail(f"no bench page at {page}: run the pi-setup-check playbook first")
    flags = list(dict.fromkeys(extra.pop("flags", None) or []))  # no duplicates, order kept
    for flag in flags:
        if not flag.startswith("--"):
            raise Fail(f"Chromium flags start with --, got {flag}")
    spec = {"name": args.name, "test": test, "kind": kind, "until": until, "query": query, "flags": flags,
            "headless": bool(args.headless), "browser": browser, "page": page,
            "url": "file://" + urllib.parse.quote(page) + ("?" + query if query else ""),
            "cpuThrottle": args.cpu_throttle, "screenshot": bool(getattr(args, "screenshot", False))}
    spec.update(extra)
    sess = session_dir()
    seq = len(glob.glob(os.path.join(sess, "[0-9][0-9][0-9]-*"))) + 1
    run_dir = os.path.join(sess, f"{seq:03d}-{test}--{args.name}")
    os.makedirs(run_dir)
    write_json(os.path.join(run_dir, "spec.json"), spec)
    write_json(os.path.join(run_dir, "status.json"),
               {"state": "starting", "name": args.name, "kind": kind, "t0": time.time(), "events": []})
    log = open(os.path.join(run_dir, "worker.log"), "w")
    proc = subprocess.Popen([sys.executable, os.path.realpath(__file__), "_worker", run_dir],
                            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True, close_fds=True)
    write_json(LOCK_FILE, {"pid": proc.pid, "run": run_dir, "name": args.name, "t0": time.time()})
    print(f"started: {args.name} in the {test} test ({kind}{', ' + query if query else ''}{' ' + ' '.join(flags) if flags else ''})")
    if args.foreground:
        while True:
            code = wait_for(run_dir, 3600, None)
            if code != 3:
                return code
    print("next: hb wait  (returns within a minute; repeat until it says done, failed or stopped)")
    return 0


def cmd_run(args):
    best = best_config() if args.best else {}
    query = merge_query("bench=1", best.get("query"), args.query)
    races = int(dict(urllib.parse.parse_qsl(query)).get("races", "1") or 1)
    per_race = float(dict(urllib.parse.parse_qsl(query)).get("dur", BENCH_SECONDS))
    timeout = args.timeout or int(races * per_race * 1.5 + 150)  # slow frames can stretch a run
    return start(args, "bench", "done", query, flags=best.get("flags", []) + (args.flag or []),
                 criterion=args.criterion, gc=args.gc, timeout=timeout, races=races,
                 bestFrom=best.get("name"))


def cmd_warmup(args):
    since = time.time() - load_state().get("lastRunEnd", 0)
    if since < WARM_WINDOW_S and not args.force:
        print(f"already warm: the last run ended {since:.0f} s ago, so no warm-up is needed")
        return 0
    query = merge_query("bench=1&loop=1", args.query)
    return start(args, "warmup", "time", query, flags=args.flag, seconds=int(args.minutes * 60),
                 timeout=int(args.minutes * 60) + 120)


def cmd_launch(args):
    browser = find_browser(args.browser)
    pct = cached_pct(browser_binary(browser)) if browser else None
    if pct is not None and pct >= 50 and not args.allow_warm:
        print(f"warm: Chromium is already in memory ({pct}% cached), so this wouldn't be a cold launch."
              " Ask the human to restart the Pi, or use --allow-warm to measure a warm launch.")
        return 4
    best = best_config() if args.best else {}
    return start(args, "launch", "ready", merge_query(best.get("query"), args.query),
                 flags=best.get("flags", []) + (args.flag or []), seconds=args.seconds, timeout=180)


def cmd_play(args):
    best = best_config() if args.best else {}
    return start(args, "play", "done", merge_query(best.get("query"), args.query),
                 flags=best.get("flags", []) + (args.flag or []), timeout=args.timeout or 900)


def cmd_keys(args):
    return start(args, "keys", "time", merge_query("keys=1", args.query), flags=args.flag,
                 seconds=args.seconds, timeout=args.seconds + 60)


def wait_for(run_dir, max_s, expect, final_only=False):
    cursor_path = os.path.join(run_dir, ".wait-cursor")
    try:
        cursor = int(read(cursor_path, "0") or 0)
    except ValueError:
        cursor = 0
    deadline = time.time() + max_s
    while True:
        active_run()  # marks a crashed run as failed
        st = read_json(os.path.join(run_dir, "status.json"), {}) or {}
        events = st.get("events", [])
        for ts, text in events[cursor:]:
            secs = int(ts - st.get("t0", ts))
            print(f"[{secs // 60}:{secs % 60:02d}] {text}")
        cursor = len(events)
        with open(cursor_path, "w") as f:
            f.write(str(cursor))
        state = st.get("state")
        if state in FINAL_STATES:
            rec = read_json(os.path.join(run_dir, "run.json"))
            if rec:
                print(describe(rec, os.path.join(run_dir, "run.json")))
            else:
                print(f"{state}: {st.get('name')}" + (f": {st['error']}" if st.get("error") else ""))
            return 1 if state == "failed" else 0
        if state == "ready" and st.get("kind") == "launch" and not expect and not final_only:
            print(st.get("readyText") or "ready")
            return 0
        if expect and combo_seen(st.get("seen", []), expect):
            print(f"seen: {norm_combo(expect)}")
            return 0
        if time.time() >= deadline:
            secs = st.get("elapsed", 0)
            parts = [f"running: {st.get('name')} {secs // 60}:{secs % 60:02d}"]
            if st.get("phase"):
                parts.append(f"phase {st['phase']}")
            if (st.get("races") or 1) > 1:
                parts.append(f"race {st.get('race')} of {st.get('races')}")
            if st.get("tempC") is not None:
                parts.append(f"{st['tempC']} C")
            if st.get("cpuPct") is not None:
                parts.append(f"cpu {st['cpuPct']}%")
            print(", ".join(parts))
            if expect:
                print(f"not seen yet: {norm_combo(expect)}")
            print("still running: call hb wait again")
            return 3
        time.sleep(1)


def cmd_wait(args):
    lock = active_run()
    if args.run:
        run_dir = find_run(args.run, test=current_test(False))
    else:
        run_dir = lock["run"] if lock else find_run()
    return wait_for(run_dir, args.max, args.expect)


def cmd_stop(args):
    lock = active_run()
    if not lock:
        print("nothing is running")
        return 0
    open(os.path.join(lock["run"], "stop"), "w").close()
    return wait_for(lock["run"], 40, None, final_only=True)


def cmd_status(args):
    test = current_test(False)
    print(f"test: {test}: {TESTS[test][0]}" if test in TESTS else "test: none started")
    lock = active_run()
    if lock:
        st = read_json(os.path.join(lock["run"], "status.json"), {}) or {}
        print(f"running: {lock.get('name')} ({st.get('kind')}), {st.get('elapsed', 0)} s in, state {st.get('state')}")
    else:
        print("nothing is running")
    dirs = run_dirs()
    if dirs:
        rec = read_json(os.path.join(dirs[-1], "run.json"))
        if rec:
            print(f"last run: {rec['name']}: {rec['state']}, verdict {('INVALID' if rec.get('invalid') else rec.get('verdict')) or '-'}")
    th = throttled()
    print(f"now: {temp_c()} C, clock {arm_mhz()} MHz, throttling: {throttle_words(th)}")
    return 0


def cmd_begin(args):
    if args.test not in TESTS:
        raise Fail(f"no test named {args.test}. The tests are: {', '.join(TESTS)}")
    state = load_state()
    state["currentTest"] = args.test
    save_state(state)
    title, covers = TESTS[args.test]
    print(f"test: {args.test}: {title} (covers {covers})")
    print("runs and notes are filed under this test until the next hb begin")
    earlier = [d for d in run_dirs() if run_parts(d)[0] == args.test]
    if earlier:
        print(f"earlier runs of this test: {len(earlier)}; hb report keeps the latest attempt of each run")
    try:
        best = best_config()
        print(f"best configuration: {best['name']} ({best['query'] or 'defaults'})")
    except Fail:
        pass
    return 0


def test_notes_path(test):
    return os.path.join(TEST_NOTES, f"{test}.json")


def cmd_tests(args):
    current = current_test(False)
    for name, (title, covers) in TESTS.items():
        runs = select_runs(name)
        if runs:
            last = max(r.get("timings", {}).get("finishedAt") or 0 for r in runs)
            status = f"{len(runs)} run(s), last on {fmt_time(last)}"
        elif read_json(test_notes_path(name), []) or (name == "pi-setup-check" and read_json(PREFLIGHT_FILE)):
            status = "done, no runs"
        else:
            status = "not run yet"
        print(f"{name}: {title} (covers {covers}): {status}{'   <- current' if name == current else ''}")
    return 0


def append_note(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    notes = read_json(path, []) or []
    notes.append({"t": round(time.time()), "text": text})
    write_json(path, notes)


def cmd_note(args):
    text = " ".join(args.text).strip()
    if not text:
        raise Fail("nothing to note")
    if args.env:
        append_note(SETUP_NOTES, text)
        print(f"noted for the Pi's setup: {text}")
        return 0
    test = current_test()
    if args.agent:
        append_note(test_notes_path(test), text)
        print(f"noted for the {test} test, from you: {text}")
        return 0
    run_dir = find_run(args.run, test=test)
    append_note(os.path.join(run_dir, "notes.json"), text)
    print(f"noted on {run_name(run_dir)}: {text}")
    return 0


def cmd_best(args):
    state = load_state()
    commit = bench_ref()["commit"]
    if args.set:
        rec = read_json(os.path.join(find_run(args.set, test=current_test(False)), "run.json"))
        if not rec or rec["kind"] != "bench":
            raise Fail(f"{args.set} isn't a finished bench run")
        query = merge_query(*[f"{k}={v}" for k, v in urllib.parse.parse_qsl(rec["spec"]["query"])
                              if k not in ("bench", "dur")])
        state.setdefault("best", {})[commit] = {"name": rec["name"], "test": rec["spec"].get("test"),
                                                "query": query, "flags": rec["spec"].get("flags", []),
                                                "setAt": time.time()}
        save_state(state)
    best = best_config()
    flags = " " + " ".join(best["flags"]) if best["flags"] else ""
    print(f"best configuration: {best['name']} ({best['query'] or 'defaults'}{flags})")
    return 0


def select_runs(test):
    """The latest attempt of each run in a test, for the installed bench version."""
    commit = bench_ref()["commit"]
    latest = {}
    for d in run_dirs():
        if run_parts(d)[0] != test:
            continue
        rec = read_json(os.path.join(d, "run.json"))
        if not rec or rec["kind"] == "warmup":
            continue
        if commit != "unknown" and (rec.get("environment") or {}).get("bench", {}).get("commit") not in (commit, "unknown"):
            continue
        rec["_dir"] = d
        rec["_notes"] = read_json(os.path.join(d, "notes.json"), []) or []
        latest[rec["name"]] = rec
    return list(latest.values())


def cmd_results(args):
    test = args.test or current_test()
    runs = select_runs(test)
    if not runs:
        print(f"no runs yet in the {test} test")
    for rec in runs:
        print(f"{rec['name']}: {summary_line(rec)}  ({settings_text(rec)})"
              + (f"  notes: {rec['_notes'][-1]['text']}" if rec["_notes"] else ""))
    return 0


def fmt_time(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "?"


def settings_text(rec):
    query = (rec["spec"].get("query") or "").replace("bench=1&", "").replace("bench=1", "")
    return (query or "defaults") + "".join(" " + f for f in rec["spec"].get("flags", []))


def summary_line(rec):
    kind, state = rec["kind"], rec["state"]
    if state == "failed":
        return f"failed: {rec.get('error')}"
    if state == "stopped":
        return "stopped before the end"
    if kind == "launch":
        launch = rec.get("launch", {})
        cold = {True: "cold", False: "warm"}.get(launch.get("cold"), "cold or warm unknown")
        text = f"{launch.get('seconds')} s to the Title screen ({cold} start)"
    elif kind == "keys":
        missing = rec.get("keys", {}).get("missing", [])
        text = f"didn't register: {', '.join(missing)}" if missing else f"all {len(KEY_COMBOS)} combinations registered"
    else:
        text = f"{rec.get('verdict') or 'no verdict'}, {rec.get('onTimePct')}% of frames on time"
        if rec.get("reasons"):
            text += f" ({'; '.join(rec['reasons'])})"
        if rec.get("heapGrowthPct") is not None:
            text += f"; JS heap grew {rec['heapGrowthPct']}% from the first Race to the last"
    if rec.get("invalid"):
        text = f"INVALID ({'; '.join(rec['invalid'])}). Otherwise: {text}"
    return text


def short_verdict(rec):
    if rec["state"] in ("failed", "stopped"):
        return rec["state"]
    if rec.get("invalid"):
        return "INVALID"
    if rec["kind"] == "launch":
        return f"{rec.get('launch', {}).get('seconds')} s"
    if rec["kind"] == "keys":
        return f"{len(KEY_COMBOS) - len(rec.get('keys', {}).get('missing', []))}/{len(KEY_COMBOS)} keys"
    return rec.get("verdict") or "-"


def runs_table(runs):
    def cell(value, unit=""):
        return "–" if value is None else f"{value}{unit}"

    rows = ["| Run | Settings | Verdict | On time | p95 / p99 / max ms | Long | CPU avg / busiest core | Lowest free | Chromium | Swap in/out | JS heap MB | Max temp | 2D canvas |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        f, s = frames_of(r.get("result")), r.get("system", {})
        heap = (r.get("result") or {}).get("heap") or {}
        v = r.get("verdict") or r["state"]
        if r.get("invalid"):
            v = "INVALID" + (f" (frames {r['frameVerdict']})" if r.get("frameVerdict") else "")
        heap_text = "–"
        if heap.get("startBytes") and heap.get("endBytes"):
            heap_text = f"{heap['startBytes'] / 1048576:.1f} → {heap['endBytes'] / 1048576:.1f}"
        rows.append("| " + " | ".join(str(x) for x in [
            r["name"], f"`{settings_text(r)}`", v, cell(r.get("onTimePct"), "%"),
            f"{cell(f.get('p95Ms'))} / {cell(f.get('p99Ms'))} / {cell(f.get('maxMs'))}", cell(f.get("over100After5s")),
            f"{cell(s.get('cpuAvgPct'), '%')} / {cell(s.get('coreMaxPct'), '%')}", cell(s.get("memAvailMinMB"), " MB"),
            cell(s.get("chromiumPssMaxMB") or s.get("chromiumRssMaxMB"), " MB"),
            f"{cell(s.get('swapInPages'))}/{cell(s.get('swapOutPages'))}", heap_text,
            cell(s.get("tempMaxC"), " C"), cell(((r.get("gpu") or {}).get("featureStatus") or {}).get("2d_canvas"))]) + " |")
    return rows


def build_report(test, include_json=True):
    """One test's results: everything needed to read them without the Pi."""
    title, covers = TESTS.get(test, (test, ""))
    runs = select_runs(test)
    agent_notes = read_json(test_notes_path(test), []) or []
    setup_notes = read_json(SETUP_NOTES, []) or []
    pre = read_json(PREFLIGHT_FILE) or {}
    env = (runs[0].get("environment") if runs else None) or pre.get("environment") or environment(full=True)
    bench = env.get("bench") or {}
    out = [f"[agent #4] **Pi test results: {title}** (`{test}`)", ""]
    out.append(f"- Covers: {covers}")
    starts = [r["timings"]["launchedAt"] for r in runs if r.get("timings", {}).get("launchedAt")]
    ends = [r["timings"]["finishedAt"] for r in runs if r.get("timings", {}).get("finishedAt")]
    if starts:
        out.append(f"- When: {fmt_time(min(starts))} to {fmt_time(max(ends or starts))}, Pi time")
    out.append(f"- Pi: {env.get('model')}, {env.get('memTotalMB')} MB; {env.get('os')}; image {env.get('image')};"
               f" {env.get('userland')} userland; kernel {env.get('kernel')}")
    version = next((r.get("browserVersion") for r in runs if r.get("browserVersion")), None)
    out.append(f"- Chromium: {version or 'not started in this test'} (package {env.get('browserPackage')});"
               f" desktop {env.get('session')}; display {env.get('display')}")
    out.append(f"- Bench: {bench.get('ref')} ({bench.get('commit')}); runner {RUNNER_VERSION}")
    try:
        best = best_config()
        out.append(f"- Best configuration: {best['name']} (`{best['query'] or 'defaults'}"
                   f"{' ' + ' '.join(best['flags']) if best['flags'] else ''}`), chosen in {best.get('test') or 'detail-and-resolution'}")
    except Fail:
        pass
    out.append(f"- Pass line from #4: PASS needs at least {PASS_LINE['pass_share']:.0%} of frames within {PASS_LINE['on_time_ms']} ms,"
               f" none over {PASS_LINE['long_frame_ms']} ms after the first 5 s, and no swapping. MARGINAL from"
               f" {PASS_LINE['marginal_share']:.0%}. The stress run needs {PASS_LINE['stress_share']:.0%}, and the soak allows"
               f" {PASS_LINE['soak_heap_growth']:.0%} heap growth.")
    out += ["", "#### Summary", ""]
    out += [f"- **{r['name']}**: {summary_line(r)}" for r in runs] or ["- No runs in this test."]
    bench_runs = [r for r in runs if r["kind"] in ("bench", "play")]
    if bench_runs:
        out += ["", "#### Runs", ""] + runs_table(bench_runs)
        cpu = [f"- {r['name']}: " + ", ".join(f"{k} {v}%" for k, v in r.get("system", {}).get("chromiumCpuPctOfCore", {}).items() if v)
               for r in bench_runs if r.get("system", {}).get("chromiumCpuPctOfCore")]
        if cpu:
            out += ["", "Chromium's CPU by process, as a share of one core:", ""] + cpu
    human = [(r["name"], n) for r in runs for n in r["_notes"]]
    if human:
        out += ["", "#### What the human said", ""] + [f"- {name}: {n['text']}" for name, n in human]
    if agent_notes:
        out += ["", "#### What the agent noticed", ""] + [f"- {fmt_time(n['t'])}: {n['text']}" for n in agent_notes]
    problems = []
    for r in runs:
        problems += [f"- {r['name']} doesn't count: {w}" for w in r.get("invalid", [])]
        problems += [f"- {r['name']}: {w}" for w in r.get("warnings", [])]
        if r["state"] == "failed":
            problems.append(f"- {r['name']} failed: {r.get('error')}")
    if problems:
        out += ["", "#### Problems and warnings", ""] + problems
    out += ["", "#### The Pi's setup", ""]
    out += [f"- {n['text']}" for n in setup_notes] or ["- No setup notes yet: run the pi-setup-check playbook."]
    if pre:
        out.append(f"- Last setup check, {fmt_time(pre.get('t'))}: ready {'yes' if pre.get('ready') else 'no'};"
                   f" problems: {'; '.join(pre.get('problems', [])) or 'none'}; warnings: {'; '.join(pre.get('warnings', [])) or 'none'}")
    if test == "pi-setup-check" and pre.get("environment"):
        e, snap = pre["environment"], pre.get("snapshot", {})
        out += [f"- Chromium origin: {e.get('browserOrigin')}; Flatpak copy: {e.get('flatpakChromium')}; Snap copy: {e.get('snapChromium')}",
                f"- CPU clock up to {e.get('armMaxMHz')} MHz; GPU memory {e.get('gpuMem')}; CMA {e.get('cmaTotalMB')} MB; zram {e.get('zram')}",
                f"- Keyboards: {', '.join(e.get('keyboards') or []) or 'none found'}",
                "- Audio outputs: " + (", ".join(f"{a['id']} {a['name']}{' (default)' if a['default'] else ''}" for a in e.get("audioSinks") or []) or "unknown"),
                f"- At the check: {snap.get('tempC')} C, {snap.get('memAvailMB')} MB free, {snap.get('swapUsedMB')} MB swap used,"
                f" load {' '.join(snap.get('load', []))}; up {e.get('uptimeS', 0) // 60} min"]
    if include_json and runs:
        out += ["", "<details><summary>Raw results (JSON)</summary>", ""]
        budget = 45000
        for r in runs:
            slim = {k: r.get(k) for k in ("name", "kind", "state", "spec", "verdict", "frameVerdict", "reasons", "invalid",
                                          "warnings", "onTimePct", "heapGrowthPct", "launch", "keys", "system", "gpu",
                                          "browserVersion", "page", "result", "timings")}
            slim["spec"] = {k: v for k, v in (slim["spec"] or {}).items() if k not in ("url", "browser", "page")}
            text = json.dumps(slim, indent=1)
            if len(text) > budget:
                out.append(f"{r['name']}: too long to include; it's in {r['_dir']}/run.json on the Pi")
                continue
            budget -= len(text)
            out += [f"`{r['name']}`", "```json", text, "```"]
        out += ["", "</details>"]
    return "\n".join(out) + "\n"


def save_report(name, text):
    os.makedirs(REPORTS, exist_ok=True)
    path = os.path.join(REPORTS, f"{time.strftime('%Y%m%d-%H%M')}-{name}.md")
    with open(path, "w") as f:
        f.write(text)
    return path


def copy_hint(path):
    rel = os.path.relpath(path, HOME) if path.startswith(HOME + os.sep) else path
    return f"copy it with: mkdir -p hr-pi-results && scp <pi>:{rel} hr-pi-results/"


def cmd_report(args):
    test = args.test or current_test()
    if test not in TESTS:
        raise Fail(f"no test named {test}. The tests are: {', '.join(TESTS)}")
    path = save_report(test, build_report(test, include_json=True))
    print(build_report(test, include_json=False))
    print(f"saved on the Pi, with the raw JSON: {path}")
    print(copy_hint(path))
    return 0


def cmd_handback(args):
    tests = [t for t in TESTS if select_runs(t) or read_json(test_notes_path(t), [])]
    if "pi-setup-check" not in tests and (read_json(SETUP_NOTES, []) or read_json(PREFLIGHT_FILE)):
        tests.insert(0, "pi-setup-check")
    if not tests:
        raise Fail("no results yet")
    head = [f"# HorseRiding Pi results: every test so far ({time.strftime('%Y-%m-%d %H:%M')})", "",
            "The latest attempt of each run, one section per test. Give this file to the planning agent.", ""]
    for t in tests:
        runs = select_runs(t)
        head.append(f"- {TESTS[t][0]} (`{t}`): " + ("; ".join(f"{r['name']} {short_verdict(r)}" for r in runs) or "no runs"))
    parts = list(head)
    for t in tests:
        parts += ["", "---", "", build_report(t, include_json=True)]
    path = save_report("all-tests", "\n".join(parts))
    print("\n".join(head))
    print(f"saved on the Pi: {path}")
    print(copy_hint(path))
    return 0


def cmd_preflight(args):
    os.makedirs(ROOT, exist_ok=True)
    browser = None
    problems, warnings = [], []
    try:
        browser = find_browser(args.browser)
    except Fail as e:
        problems.append((str(e), "check the --browser path"))
    env = environment(full=True, browser=browser)
    session = desktop_session()
    if not browser:
        problems.append(("Chromium isn't installed", "a human installs Raspberry Pi OS's Chromium: sudo apt install chromium"))
    if env.get("flatpakChromium") or env.get("snapChromium"):
        warnings.append("a Flatpak or Snap Chromium is installed too: the runner uses the apt one")
    if not args.headless:
        if session["type"] == "none":
            problems.append(("no desktop session", "log in to the Pi's desktop (it normally logs in by itself after boot)"))
        elif not session.get("mine"):
            problems.append(("the desktop belongs to another user", "SSH in as the user who is logged in to the desktop"))
    page = os.path.abspath(args.page or DEFAULT_PAGE)
    if not os.path.exists(page):
        problems.append((f"no bench page at {page}", "run the pi-setup-check playbook, which installs it"))
    th = throttled()
    if th is not None and th & 0xF:
        problems.append((f"the Pi is {throttle_words(th & 0xF)}", "use the official power supply and let the Pi cool down"))
    elif th is not None and th & 0xF0000:
        warnings.append(f"since it started, the Pi has been: {throttle_words(th & 0xF0000)}. Runs that throttle won't count;"
                        " check the power supply and cooling")
    others = other_chromium()
    if others:
        problems.append(("Chromium is already running", "close the other Chromium window on the Pi"))
    snap = snapshot()
    if snap["memAvailMB"] < 400:
        warnings.append(f"only {snap['memAvailMB']} MB free: close other apps on the Pi")
    if snap["swapUsedMB"] > 50:
        warnings.append(f"{snap['swapUsedMB']} MB already in swap: a restart gives cleaner numbers")
    if env["uptimeS"] > 7200:
        warnings.append("not a fresh boot: fine, except for the launch-time test, which needs one")
    if args.headless:
        warnings.append("headless: a dry run, not a measurement")
    print(f"Pi: {env.get('model')}, {env.get('memTotalMB')} MB memory")
    print(f"OS: {env.get('os')}; image {env.get('image')}; {env.get('userland')} userland; kernel {env.get('kernel')}")
    print(f"Chromium: {env.get('browserPackage') or 'not found'}" + (f", from {env['browserOrigin']}" if env.get("browserOrigin") else ""))
    print(f"Desktop: {session['type']}" + (f" ({session.get('socket')})" if session.get("socket") else "") + f"; display: {env.get('display')}")
    print(f"Bench: {env['bench'].get('ref')} ({env['bench'].get('commit')}); page {'found' if os.path.exists(page) else 'missing'}")
    print(f"Now: {snap['tempC']} C, clock {snap['armMHz']} of {env.get('armMaxMHz')} MHz, throttling: {throttle_words(th)},"
          f" load {' '.join(snap['load'])}, {snap['memAvailMB']} MB free, {snap['swapUsedMB']} MB swap used, up {env['uptimeS'] // 60} min")
    print(f"Keyboards: {', '.join(env.get('keyboards') or []) or 'none found'}")
    sinks = env.get("audioSinks")
    print("Audio outputs: " + (", ".join(f"{s['id']} {s['name']}{' (default)' if s['default'] else ''}" for s in sinks) if sinks else "unknown (no wpctl)"))
    print("Remember: screen blanking must be off, or the screen sleeps during long runs.")
    for p, fix in problems:
        print(f"problem: {p}\n  fix: {fix}")
    for w in warnings:
        print(f"warning: {w}")
    print(f"ready: {'no' if problems else 'yes'}")
    env["preflight"] = {"problems": [p for p, _ in problems], "warnings": warnings, "snapshot": snap}
    write_json(os.path.join(session_dir(), "environment.json"), env)
    write_json(PREFLIGHT_FILE, {"t": time.time(), "ready": not problems, "problems": [p for p, _ in problems],
                                "warnings": warnings, "snapshot": snap, "environment": env})
    return 1 if problems else 0


def cmd_audio(args):
    sinks = audio_sinks()
    if sinks is None:
        raise Fail("can't see the audio outputs (wpctl is missing)")
    state = load_state()
    if args.action == "list":
        for s in sinks:
            print(f"{s['id']}: {s['name']}{'  (default)' if s['default'] else ''}")
        return 0
    if args.action == "restore":
        sink_id = state.pop("audioRestore", None)
        if sink_id is None:
            print("nothing to restore")
            return 0
        target = {"id": sink_id, "name": "the original output"}
    elif args.action == "set":
        target = next((s for s in sinks if s["id"] == args.id), None)
        if not target:
            raise Fail(f"no audio output with id {args.id}")
    else:
        if args.action == "hdmi":
            found = [s for s in sinks if "hdmi" in s["name"].lower()]
        else:
            found = [s for s in sinks if "hdmi" not in s["name"].lower()
                     and re.search(r"headphone|analog|built-in|bcm2835|stereo", s["name"], re.I)]
        if len(found) != 1:
            for s in sinks:
                print(f"{s['id']}: {s['name']}{'  (default)' if s['default'] else ''}")
            raise Fail(f"can't tell which output is the {args.action}: pick one with hb audio set <id>")
        target = found[0]
    if "audioRestore" not in state and args.action != "restore":
        current = next((s["id"] for s in sinks if s["default"]), None)
        if current is not None:
            state["audioRestore"] = current
    if sh(["wpctl", "set-default", str(target["id"])]) is None:
        raise Fail("wpctl couldn't switch the output")
    save_state(state)
    print(f"audio output: {target['name']} ({target['id']})")
    return 0


def cmd_display(args):
    outputs = wlr_outputs()
    if not outputs:
        raise Fail("can't change the screen mode here (needs a Wayland desktop and wlr-randr)")
    out = next((o for o in outputs if o["enabled"] and any(m["current"] for m in o["modes"])), None)
    if not out:
        raise Fail("no active screen found")
    cur = next(m for m in out["modes"] if m["current"])
    state = load_state()
    if args.action == "list":
        for m in out["modes"]:
            print(f"{out['name']} {m['w']}x{m['h']} at {float(m['hz']):.2f} Hz{'  (current)' if m['current'] else ''}{'  (preferred)' if m['preferred'] else ''}")
        return 0
    if args.action == "restore":
        mode = state.pop("displayRestore", None)
        if not mode:
            print("nothing to restore")
            return 0
    else:
        w, h = (int(v) for v in args.mode.lower().split("x"))
        match = [m for m in out["modes"] if m["w"] == w and m["h"] == h]
        if not match:
            raise Fail(f"the screen doesn't offer {args.mode}")
        best = min(match, key=lambda m: abs(float(m["hz"]) - 60))
        mode = f"{w}x{h}@{best['hz']}Hz"
        state.setdefault("displayRestore", f"{cur['w']}x{cur['h']}@{cur['hz']}Hz")
    if sh(["wlr-randr", "--output", out["name"], "--mode", mode], env=desktop_env(desktop_session())) is None:
        raise Fail(f"wlr-randr couldn't set {mode}")
    save_state(state)
    print(f"screen mode: {out['name']} {mode}")
    return 0


def cmd_version(args):
    ref = bench_ref()
    print(f"hrbench {RUNNER_VERSION}; bench {ref['ref']} ({ref['commit']}); Python {platform.python_version()}; home {ROOT}")
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="hb", description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def chromium_opts(sp, name=True):
        if name:
            sp.add_argument("name", help="run name, such as lite-400")
        sp.add_argument("--query", default="", help="extra page settings, such as 'lite=1&w=400'")
        sp.add_argument("--flag", action="append", help="extra Chromium flag; write it as --flag=--disable-gpu")
        sp.add_argument("--headless", action="store_true", help="dry run without a screen (not a measurement)")
        sp.add_argument("--browser", help="Chromium binary (default: chromium on PATH)")
        sp.add_argument("--page", help="bench page (default: the installed race-feel.html)")
        sp.add_argument("--cpu-throttle", type=float, help="slow the page's CPU by this factor (dry runs only)")
        sp.add_argument("--foreground", action="store_true", help="wait here until the run ends")

    sp = sub.add_parser("preflight", help="check the Pi is ready to measure")
    sp.add_argument("--headless", action="store_true")
    sp.add_argument("--browser")
    sp.add_argument("--page")
    sp.set_defaults(func=cmd_preflight)

    sp = sub.add_parser("run", help="run the bench once (about 3 minutes per Race)")
    chromium_opts(sp)
    sp.add_argument("--best", action="store_true", help="start from the best configuration (chosen in the detail-and-resolution test)")
    sp.add_argument("--criterion", choices=["normal", "stress", "soak"], default="normal")
    sp.add_argument("--gc", action="store_true", help="let the page force garbage collection (for the soak)")
    sp.add_argument("--timeout", type=int)
    sp.add_argument("--screenshot", action="store_true", help="save a screenshot when the run ends")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("warmup", help="run the bench unmeasured to warm the Pi up")
    chromium_opts(sp, name=False)
    sp.add_argument("--minutes", type=float, default=10)
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_warmup, name="warmup")

    sp = sub.add_parser("launch", help="time Chromium's start to the Title screen, then keep it open")
    chromium_opts(sp)
    sp.add_argument("--allow-warm", action="store_true")
    sp.add_argument("--best", action="store_true")
    sp.add_argument("--seconds", type=int, default=600, help="close by itself after this long")
    sp.set_defaults(func=cmd_launch)

    sp = sub.add_parser("play", help="open the game for the human to play one Race")
    chromium_opts(sp)
    sp.add_argument("--best", action="store_true")
    sp.add_argument("--timeout", type=int)
    sp.set_defaults(func=cmd_play)

    sp = sub.add_parser("keys", help="open the key test page")
    chromium_opts(sp)
    sp.add_argument("--seconds", type=int, default=300)
    sp.set_defaults(func=cmd_keys)

    sp = sub.add_parser("wait", help="wait up to --max seconds for the current run, printing what happened")
    sp.add_argument("--max", type=int, default=60)
    sp.add_argument("--expect", help="key test: return as soon as this combination shows, such as ArrowUp+ArrowLeft+KeyZ")
    sp.add_argument("--run", help="a finished run's name, to print its result again")
    sp.set_defaults(func=cmd_wait)

    sub.add_parser("stop", help="end the current run (closes only the runner's Chromium)").set_defaults(func=cmd_stop)
    sub.add_parser("status", help="what's running, and the Pi's temperature").set_defaults(func=cmd_status)

    sp = sub.add_parser("begin", help="start a test: the runs and notes that follow are filed under it")
    sp.add_argument("test", help="the test name at the top of the playbook, such as detail-and-resolution")
    sp.set_defaults(func=cmd_begin)

    sub.add_parser("tests", help="list the tests, and which have results").set_defaults(func=cmd_tests)

    sp = sub.add_parser("note", help="record what the human said about the latest run")
    sp.add_argument("text", nargs="+")
    sp.add_argument("--run", help="a run in this test other than the latest")
    kind = sp.add_mutually_exclusive_group()
    kind.add_argument("--env", action="store_true", help="a note about the Pi's setup, not a run")
    kind.add_argument("--agent", action="store_true", help="something you noticed, for this test as a whole")
    sp.set_defaults(func=cmd_note)

    sp = sub.add_parser("best", help="show the best configuration, or set it from a run")
    sp.add_argument("--set", metavar="RUN")
    sp.set_defaults(func=cmd_best)

    sp = sub.add_parser("results", help="list a test's runs and verdicts (default: the current test)")
    sp.add_argument("test", nargs="?")
    sp.set_defaults(func=cmd_results)

    sp = sub.add_parser("report", help="save a test's results file on the Pi and print it (default: the current test)")
    sp.add_argument("test", nargs="?")
    sp.set_defaults(func=cmd_report)

    sub.add_parser("handback", help="save one file with every test's results").set_defaults(func=cmd_handback)

    sp = sub.add_parser("audio", help="list or switch the default audio output")
    sp.add_argument("action", choices=["list", "hdmi", "jack", "set", "restore"])
    sp.add_argument("id", nargs="?", type=int)
    sp.set_defaults(func=cmd_audio)

    sp = sub.add_parser("display", help="list or switch the screen mode")
    sp.add_argument("action", choices=["list", "set", "restore"])
    sp.add_argument("mode", nargs="?", help="such as 1280x720")
    sp.set_defaults(func=cmd_display)

    sub.add_parser("version", help="runner and bench versions").set_defaults(func=cmd_version)
    worker_parser = sub.add_parser("_worker")
    worker_parser.add_argument("run_dir")
    return p


def main(argv=None):
    p = build_parser()
    args = p.parse_args(argv)
    if args.cmd == "_worker":
        worker(args.run_dir)
        return 0
    if args.cmd == "audio" and args.action == "set" and args.id is None:
        p.error("hb audio set needs an output id (see hb audio list)")
    if args.cmd == "display" and args.action == "set" and not args.mode:
        p.error("hb display set needs a mode, such as 1280x720")
    try:
        return args.func(args)
    except Fail as e:
        print(f"error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
