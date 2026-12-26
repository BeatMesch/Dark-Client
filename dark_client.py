# -*- coding: utf-8 -*-
"""
DARK CLIENT  -  darmowy launcher Minecraft w Pythonie
Uruchom:  python dark_client.py
(brakujące biblioteki zainstalują się same przy pierwszym starcie)
"""
import sys, os, subprocess, importlib

for _pkg, _mod in [("customtkinter", "customtkinter"),
                   ("minecraft-launcher-lib", "minecraft_launcher_lib"),
                   ("requests", "requests"),
                   ("pillow", "PIL")]:
    try:
        importlib.import_module(_mod)
    except ImportError:
        print(f"Instaluję {_pkg} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", _pkg])

import json, re, io, time, uuid, hashlib, shutil, threading, random, colorsys, zipfile, tempfile, webbrowser, ctypes, base64, zlib, platform, struct, gzip, math
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk, messagebox, filedialog
import tkinter as tk
import requests
import customtkinter as ctk
import minecraft_launcher_lib as mll
from PIL import Image, ImageDraw, ImageTk

# ---------------------------------------------------------------- stałe
APP_NAME = "Dark Client"
APP_VER = "2.1"
BASE = Path.home() / ".dark_client"
_OLD = Path.home() / ".nexus_launcher"
if _OLD.exists() and not BASE.exists():
    try:
        shutil.move(str(_OLD), str(BASE))
    except Exception:
        pass
MC_DIR = BASE / "minecraft"
INST_DIR = BASE / "instances"
BACKUP_DIR = BASE / "backups"
SKINS_DIR = BASE / "skins"
CFG_FILE = BASE / "config.json"
for d in (BASE, MC_DIR, INST_DIR, BACKUP_DIR, SKINS_DIR):
    d.mkdir(parents=True, exist_ok=True)

MR_API = "https://api.modrinth.com/v2"
HEADERS = {"User-Agent": f"DarkClient/{APP_VER} (darmowy launcher python)"}

BG, SIDE, CARD, CARD2, BORDER = "#090c13", "#0e121b", "#141a27", "#1c2435", "#232d44"
TEXT, MUTED = "#e8eef7", "#7f8ca3"
ACCENTS = {"Zielony": "#22c55e", "Niebieski": "#3b82f6", "Fioletowy": "#a855f7", "Pomarańczowy": "#f97316",
           "Różowy": "#ec4899", "Cyjan": "#06b6d4", "Czerwony": "#ef4444", "Złoty": "#eab308"}
TYPE_MAP = {"Stabilne": "release", "Snapshoty": "snapshot", "Beta": "old_beta", "Alfa": "old_alpha"}
TYPE_PL = {"release": "Stabilna", "snapshot": "Snapshot", "old_beta": "Beta", "old_alpha": "Alfa"}
LOADERS = ["vanilla", "fabric", "forge", "quilt", "neoforge"]
MOD_LOADERS = ("fabric", "forge", "quilt", "neoforge")
MR_TYPES = {"Mody": "mod", "Paczki modów": "modpack", "Paczki zasobów": "resourcepack", "Shadery": "shader"}
MR_SORT = {"Trafność": "relevance", "Pobrania": "downloads", "Obserwujący": "follows",
           "Najnowsze": "newest", "Ostatnio zaktualizowane": "updated"}
JVM_PRESETS = {
    "Domyślny": "",
    "Wydajny (G1GC)": "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 "
                      "-XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC -XX:G1NewSizePercent=30 "
                      "-XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M -XX:G1ReservePercent=20 "
                      "-XX:InitiatingHeapOccupancyPercent=15 -XX:+PerfDisableSharedMem",
    "Mały RAM": "-XX:+UseSerialGC -Xss1M",
}
SKIN_PACK = "DarkClientSkin.zip"
CSL_SLUG = "customskinloader"
LAST_LOG = BASE / "last_game.log"
DISCORD_URL = "https://discord.gg/MVqdFVqa35"
# źródła skinów po nicku (pierwsze = mineskin.eu, reszta to zapasowe)
SKIN_SOURCES = ["https://mineskin.eu/skin/{n}", "https://minotar.net/skin/{n}", "https://mc-heads.net/skin/{n}"]
POPULAR_NICKS = ["Eiki", "Simozzy", "Storm_AE_75", "Starjon", "Scoptixxx", "SpeedDenis", "EyeOfS4uron", "_Tenku_",
                 "ueberschaetzt", "castawayy", "Notch", "jeb_", "Dinnerbone", "Grumm", "Technoblade", "Dream",
                 "GeorgeNotFound", "Sapnap", "TommyInnit", "Tubbo_", "Ph1LzA", "Skeppy", "BadBoyHalo", "Grian",
                 "MumboJumbo", "Quackity", "Ranboo", "xisumavoid", "Etho", "Mojang"]
JOB_FILE = BASE / "launch_job.json"
WATCHER_FILE = BASE / "watcher.py"
SNAP_DIR = BASE / "snapshots"
# mody-biblioteki zostają włączone podczas szukania winowajcy
LIB_HINTS = ("customskinloader", "fabricapi", "architectury", "clothconfig", "geckolib", "kotlin", "forgeconfigapiport", "balm",
             "bookshelf", "collective", "playeranimator", "puzzleslib", "owolib", "midnightlib", "resourcefulconfig",
             "resourcefullib", "yetanotherconfiglib", "yacl", "modmenu", "mixinextras", "cardinalcomponents")

# Mały proces-opiekun (tylko stdlib): uruchamia grę, czeka aż się zakończy,
# zapisuje czas gry i ponownie otwiera Dark Client. Dzięki temu launcher nie zjada zasobów podczas gry.
WATCHER_SRC = r'''
import sys, os, json, time, subprocess
job = json.load(open(sys.argv[1], encoding="utf-8"))
NOWIN = 0x08000000 if os.name == "nt" else 0
t0 = time.time()
code = -1
try:
    with open(job["log"], "wb") as lf:
        lf.write(("=== Start: %s ===\n" % job["title"]).encode("utf-8"))
        lf.flush()
        p = subprocess.Popen(job["cmd"], cwd=job["cwd"], stdin=subprocess.DEVNULL, stdout=lf,
                             stderr=subprocess.STDOUT, creationflags=NOWIN)
        if job.get("break_sec"):
            import threading
            def _remind():
                while p.poll() is None:
                    for _ in range(int(job["break_sec"])):
                        if p.poll() is not None:
                            return
                        time.sleep(1)
                    mins = int((time.time() - t0) / 60)
                    src = ("import tkinter as tk\nfrom tkinter import messagebox\nr = tk.Tk()\nr.withdraw()\n"
                           "r.attributes('-topmost', True)\nmessagebox.showinfo('Dark Client', "
                           "'Grasz juz %d minut. Zrob przerwe - wstan, napij sie wody, rozprostuj kosci!')\n" % mins)
                    try:
                        subprocess.Popen([sys.executable, "-c", src], creationflags=NOWIN)
                    except Exception:
                        pass
            threading.Thread(target=_remind, daemon=True).start()
        code = p.wait()
        lf.write(("\n=== Gra zakonczona (kod %s) ===\n" % code).encode("utf-8"))
except Exception as e:
    try:
        open(job["log"], "ab").write(("BLAD: %s\n" % e).encode("utf-8"))
    except Exception:
        pass
dur = time.time() - t0
try:
    cfg = json.load(open(job["cfg"], encoding="utf-8"))
    inst = job["inst"]
    cfg.setdefault("playtime", {})[inst] = cfg.get("playtime", {}).get(inst, 0) + dur
    cfg.setdefault("sessions", []).append([time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t0)), round(dur), inst])
    json.dump(cfg, open(job["cfg"], "w", encoding="utf-8"), indent=2, ensure_ascii=False)
except Exception:
    pass
try:
    subprocess.Popen(job["relaunch"] + ["--after-game", str(code), job["inst"]], creationflags=NOWIN,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
except Exception:
    pass
'''


def bg_python():
    exe = sys.executable
    if os.name == "nt":
        pw = Path(exe).with_name("pythonw.exe")
        if pw.exists():
            return str(pw)
    return exe

DEFAULT_CFG = {
    "username": "Gracz", "ram": 4096, "java": "", "jvm_args": "",
    "res_w": 0, "res_h": 0, "minimize_on_launch": True, "show_console": False,
    "on_launch": "close", "vanilla_skin_pack": False, "break_min": 0, "check_updates": True, "accent_hex": "", "auto_sets_default": True, "skin_favs": [], "mineskin_key": "",
    "auto_csl": True, "auto_backup": False,
    "accent": "Fioletowy", "last_instance": "", "server": "",
    "instances": {}, "playtime": {}, "sessions": [], "launches": 0, "mr_installs": 0,
    "first_run": "", "skin_map": {}, "skin_slim": {}, "servers": [],
}


def load_cfg():
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    try:
        cfg.update(json.loads(CFG_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    if not cfg["first_run"]:
        cfg["first_run"] = datetime.now().isoformat(timespec="seconds")
    return cfg


# ==== HELPERS-BEGIN ===========================================================
def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(x))) for x in c)


def lighten(h, a):
    return rgb_hex([x + (255 - x) * a for x in hex_rgb(h)])


def contrast(h):
    r, g, b = hex_rgb(h)
    return "#06100a" if (0.299 * r + 0.587 * g + 0.114 * b) > 140 else "#ffffff"


def name_color(name):
    hue = int(hashlib.md5(name.encode()).hexdigest()[:4], 16) % 360 / 360
    r, g, b = colorsys.hsv_to_rgb(hue, .55, .85)
    return rgb_hex((r * 255, g * 255, b * 255))


def fmt_num(n):
    return f"{int(n):,}".replace(",", " ")


def fmt_dur(s):
    s = int(s)
    h, m = s // 3600, s % 3600 // 60
    return f"{h} h {m} min" if h else f"{m} min"


def fmt_dist(cm):
    m = cm / 100
    return f"{m / 1000:.1f} km" if m >= 1000 else f"{int(m)} m"


def fmt_size(b):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024:
            return f"{int(b)} B" if u == "B" else f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} PB"


def pretty(name):
    return str(name).split(":")[-1].replace("_", " ").title()


def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def total_ram_mb():
    try:
        if os.name == "nt":
            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return int(m.ullTotalPhys / 1048576)
        if sys.platform.startswith("linux"):
            for line in open("/proc/meminfo"):
                if line.startswith("MemTotal"):
                    return int(line.split()[1]) // 1024
        if sys.platform == "darwin":
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])) // 1048576
    except Exception:
        pass
    return 16384


def open_folder(path):
    path = str(path)
    Path(path).mkdir(parents=True, exist_ok=True)
    open_path(path)


def open_path(path):
    path = str(path)
    if os.name == "nt":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def offline_uuid(name):
    return str(uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + name).encode()).digest(), version=3))


# ---- skiny -------------------------------------------------------------------
DEFAULT_SKIN_NAMES = ["steve", "alex", "ari", "efe", "kai", "makena", "noor", "sunny", "zuri"]


def validate_skin(path):
    img = Image.open(path).convert("RGBA")
    if img.size not in ((64, 64), (64, 32)):
        raise ValueError("Skin musi mieć rozmiar 64x64 lub 64x32 px.")
    return img


def _mirror_limb(src, dst, so, do):
    faces = {"top": (4, 0, 8, 4), "bottom": (8, 0, 12, 4), "right": (0, 4, 4, 16),
             "front": (4, 4, 8, 16), "left": (8, 4, 12, 16), "back": (12, 4, 16, 16)}
    swap = {"right": "left", "left": "right"}
    for name, box in faces.items():
        sb = faces[swap.get(name, name)]
        part = src.crop((so[0] + sb[0], so[1] + sb[1], so[0] + sb[2], so[1] + sb[3])).transpose(Image.FLIP_LEFT_RIGHT)
        dst.paste(part, (do[0] + box[0], do[1] + box[1]))


def normalize_skin(img):
    """Zamienia stary skin 64x32 na 64x64."""
    if img.size == (64, 64):
        return img
    new = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    new.paste(img, (0, 0))
    _mirror_limb(img, new, (0, 16), (16, 48))   # noga
    _mirror_limb(img, new, (40, 16), (32, 48))  # ręka
    return new


def render_skin_front(img, slim=False, scale=10):
    img = normalize_skin(img)
    aw = 3 if slim else 4
    c = Image.new("RGBA", (16, 32), (0, 0, 0, 0))

    def put(box, pos):
        c.alpha_composite(img.crop(box), pos)
    put((8, 8, 16, 16), (4, 0))
    put((20, 20, 28, 32), (4, 8))
    put((44, 20, 44 + aw, 32), (4 - aw, 8))
    put((36, 52, 36 + aw, 64), (12, 8))
    put((4, 20, 8, 32), (4, 20))
    put((20, 52, 24, 64), (8, 20))
    put((20, 36, 28, 48), (4, 8))
    put((44, 36, 44 + aw, 48), (4 - aw, 8))
    put((52, 52, 52 + aw, 64), (12, 8))
    put((4, 36, 8, 48), (4, 20))
    put((4, 52, 8, 64), (8, 20))
    put((40, 8, 48, 16), (4, 0))
    return c.resize((16 * scale, 32 * scale), Image.NEAREST)


def render_head(img, scale=10):
    img = normalize_skin(img)
    h = img.crop((8, 8, 16, 16)).copy()
    h.alpha_composite(img.crop((40, 8, 48, 16)))
    return h.resize((8 * scale, 8 * scale), Image.NEAREST)


def mc_minor(mc):
    m = re.match(r"^1\.(\d+)", mc or "")
    return int(m.group(1)) if m else None


def pack_format_for(mc):
    m = re.match(r"^1\.(\d+)(?:\.(\d+))?", mc or "")
    if not m:
        return 99
    mi, pa = int(m.group(1)), int(m.group(2) or 0)
    table = [(21, 0, 34), (20, 5, 32), (20, 3, 22), (20, 2, 18), (20, 0, 15), (19, 4, 13), (19, 3, 12),
             (19, 0, 9), (18, 0, 8), (17, 0, 7), (16, 2, 6), (15, 0, 5), (13, 0, 4), (11, 0, 3), (9, 0, 2)]
    for a, b, f in table:
        if (mi, pa) >= (a, b):
            return f
    return 1


def build_skin_pack(skin_path, dest_zip, mc):
    img = normalize_skin(validate_skin(skin_path))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    png = buf.getvalue()
    meta = {"pack": {"pack_format": pack_format_for(mc), "description": "Dark Client - skin",
                     "supported_formats": {"min_inclusive": 1, "max_inclusive": 999}}}
    Path(dest_zip).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("pack.mcmeta", json.dumps(meta))
        base = "assets/minecraft/textures/entity/"
        for n in ("steve", "alex"):
            z.writestr(f"{base}{n}.png", png)
        for n in DEFAULT_SKIN_NAMES:
            for kind in ("wide", "slim"):
                z.writestr(f"{base}player/{kind}/{n}.png", png)


def set_pack_in_options(idir, pack_file, mc, enabled):
    opt = Path(idir) / "options.txt"
    lines = opt.read_text(encoding="utf-8", errors="replace").splitlines() if opt.exists() else []
    mi = mc_minor(mc)
    entry = pack_file if (mi is not None and mi < 13) else "file/" + pack_file
    found = False
    for i, l in enumerate(lines):
        if l.startswith("resourcePacks:"):
            found = True
            try:
                arr = json.loads(l.split(":", 1)[1])
            except Exception:
                arr = []
            if enabled and entry not in arr:
                arr.append(entry)
            if not enabled:
                arr = [x for x in arr if x != entry]
            lines[i] = "resourcePacks:" + json.dumps(arr, separators=(",", ":"))
    if not found and enabled:
        arr = ([entry] if (mi is not None and mi < 13) else ["vanilla", entry])
        lines.append("resourcePacks:" + json.dumps(arr, separators=(",", ":")))
    if lines:
        opt.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_csl(idir, nick, skin_path):
    base = Path(idir) / "CustomSkinLoader"
    (base / "LocalSkin" / "skins").mkdir(parents=True, exist_ok=True)
    img = normalize_skin(validate_skin(skin_path))
    img.save(base / "LocalSkin" / "skins" / f"{nick}.png", "PNG")
    cfgf = base / "CustomSkinLoader.json"
    local = {"name": "LocalSkin", "type": "Local", "checkPNG": False, "skin": "LocalSkin/skins/{USERNAME}.png",
             "model": "auto", "cape": "LocalSkin/capes/{USERNAME}.png", "elytra": "LocalSkin/elytras/{USERNAME}.png"}
    conf = None
    if cfgf.exists():
        try:
            conf = json.loads(cfgf.read_text(encoding="utf-8"))
        except Exception:
            conf = None
    if not isinstance(conf, dict):
        conf = {"enable": True, "loadlist": [{"name": "Mojang", "type": "MojangAPI"}], "enableDynamicSkull": True,
                "enableTransparentSkin": True, "ignoreHttpsCertificate": False, "forceIdle": False,
                "cacheExpiry": 30, "enableUpdateSkull": False}
    ll = conf.get("loadlist", [])
    if not ll or ll[0].get("type") != "Local":
        ll = [x for x in ll if x.get("type") != "Local"]
        ll.insert(0, local)
    conf["loadlist"] = ll
    cfgf.write_text(json.dumps(conf, indent=2), encoding="utf-8")


# ---- statystyki --------------------------------------------------------------
LEGACY_CUSTOM = {"playOneMinute": "play_one_minute", "walkOneCm": "walk_one_cm", "sprintOneCm": "sprint_one_cm",
                 "swimOneCm": "swim_one_cm", "flyOneCm": "fly_one_cm", "deaths": "deaths", "jump": "jump",
                 "mobKills": "mob_kills", "damageDealt": "damage_dealt", "damageTaken": "damage_taken",
                 "playerKills": "player_kills", "fishCaught": "fish_caught", "animalsBred": "animals_bred"}
DIST_KEYS = ["walk", "sprint", "crouch", "swim", "fly", "aviate", "boat", "horse", "minecart", "climb", "fall",
             "walk_on_water", "walk_under_water", "pig", "strider"]


def read_stats(root, inst=None):
    agg = defaultdict(lambda: defaultdict(int))
    files = 0
    base = Path(root) / inst if inst else Path(root)
    for f in base.glob("saves/*/stats/*.json" if inst else "*/saves/*/stats/*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        files += 1
        stats = data.get("stats") if isinstance(data, dict) else None
        if isinstance(stats, dict):
            for cat, d in stats.items():
                if isinstance(d, dict):
                    for k, v in d.items():
                        if isinstance(v, (int, float)):
                            agg[cat][k] += v
        elif isinstance(data, dict):
            for k, v in data.items():
                if not isinstance(v, (int, float)) or not k.startswith("stat."):
                    continue
                key = k[5:]
                if key in LEGACY_CUSTOM:
                    agg["minecraft:custom"]["minecraft:" + LEGACY_CUSTOM[key]] += v
                elif key.startswith("mineBlock."):
                    agg["minecraft:mined"][key[10:].replace(".", ":", 1)] += v
                elif key.startswith("craftItem."):
                    agg["minecraft:crafted"][key[10:].replace(".", ":", 1)] += v
                elif key.startswith("killEntity."):
                    agg["minecraft:killed"][key[11:]] += v
    return agg, files


def summarize_game(agg):
    c = agg.get("minecraft:custom", {})

    def g(k):
        return c.get("minecraft:" + k, 0)
    play_ticks = g("play_time") + g("play_one_minute")
    dist = sum(g(k + "_one_cm") for k in DIST_KEYS)
    s = lambda cat: sum(agg.get(cat, {}).values())
    return [
        ("⏱", "Czas w świecie", fmt_dur(play_ticks / 20)),
        ("🚶", "Przebyty dystans", fmt_dist(dist)),
        ("⛏", "Wykopane bloki", fmt_num(s("minecraft:mined"))),
        ("🛠", "Wytworzone przedmioty", fmt_num(s("minecraft:crafted"))),
        ("⚔", "Zabite moby", fmt_num(g("mob_kills"))),
        ("💀", "Śmierci", fmt_num(g("deaths"))),
        ("🦘", "Skoki", fmt_num(g("jump"))),
        ("🗡", "Zadane obrażenia", fmt_num(g("damage_dealt") / 10)),
        ("🛡", "Otrzymane obrażenia", fmt_num(g("damage_taken") / 10)),
        ("🎒", "Podniesione przedmioty", fmt_num(s("minecraft:picked_up"))),
        ("🔨", "Zniszczone narzędzia", fmt_num(s("minecraft:broken"))),
        ("🧱", "Użyte przedmioty", fmt_num(s("minecraft:used"))),
        ("🎣", "Złowione ryby", fmt_num(g("fish_caught"))),
        ("🐄", "Rozmnożone zwierzęta", fmt_num(g("animals_bred"))),
        ("🤝", "Rozmowy z wieśniakami", fmt_num(g("talk_to_villager") + g("traded_with_villager"))),
        ("🛏", "Przespane noce", fmt_num(g("sleep_in_bed"))),
    ]


def top_items(d, n=8):
    return sorted(d.items(), key=lambda kv: kv[1], reverse=True)[:n]
# ---- doktor crashy, kody, auto-RAM, osiągnięcia ---------------------------------
JAVA_BY_CLASS = {52: 8, 53: 9, 54: 10, 55: 11, 56: 12, 57: 13, 58: 14, 59: 15, 60: 16, 61: 17, 62: 18,
                 63: 19, 64: 20, 65: 21, 66: 22, 67: 23, 68: 24, 69: 25}
SKIP_DEPS = {"minecraft", "java", "fabricloader", "fabric-loader", "forge", "neoforge", "fml", "javafml", "customskinloader"}


def _is_skinmod(line):
    return "customskinloader" in line.lower().replace("-", "").replace("_", "").replace(" ", "")


def diagnose_log(text):
    # mod od skinów (CustomSkinLoader) jest całkowicie pomijany przy analizie
    t = "\n".join(l for l in (text or "").splitlines() if not _is_skinmod(l))
    out = []

    def add(title, body, fix=None, label=""):
        out.append({"title": title, "text": body, "fix": fix, "fix_label": label})
    if re.search(r"Invalid maximum heap size|Could not reserve enough space", t):
        add("Za duży przydział RAM", "Java nie mogła zarezerwować tyle pamięci. Zmniejsz RAM tej instancji albo zamknij inne programy.",
            ("ram", -1024), "Zmniejsz RAM o 1 GB")
    elif re.search(r"OutOfMemoryError|GC overhead limit exceeded", t):
        add("Skończyła się pamięć RAM", "Gra wyczerpała przydzielony RAM (typowe przy dużej liczbie modów lub shaderów).",
            ("ram", 2048), "Zwiększ RAM o 2 GB")
    m = re.search(r"class file version (\d+)\.\d+", t)
    if m and re.search(r"UnsupportedClassVersionError|compiled by a more recent version of the Java Runtime", t):
        need = JAVA_BY_CLASS.get(int(m.group(1)), "nowsza")
        add("Za stara wersja Javy", f"Mod lub gra wymaga Javy {need}. Najłatwiej użyć automatycznej Javy dobranej do wersji Minecrafta.",
            ("java", None), "Użyj automatycznej Javy")
    deps = []
    for rx in (r"requires (?:any version|version [^\n]*?) of (?:mod )?'?([A-Za-z0-9_\-]+)'?[^\n]*?missing",
               r"Install ([A-Za-z0-9_\-]+), (?:any version|version)",
               r"Mod ID: '([A-Za-z0-9_\-]+)', Requested by"):
        for g in re.findall(rx, t):
            g = {"fabric": "fabric-api"}.get(g, g)
            if g.lower() not in SKIP_DEPS and g not in deps:
                deps.append(g)
    for g in deps[:4]:
        add(f"Brakuje moda: {g}", f"Któryś mod wymaga „{g}”, którego nie ma w instancji. Spróbuję zainstalować go z Modrinth.",
            ("install", g), f"Zainstaluj {g}")
    m = re.search(r"requires (?:version )?([^\n]*?) of (?:mod )?'?minecraft'?", t)
    if m:
        add("Mod dla innej wersji Minecrafta", f"Któryś mod wymaga Minecrafta {m.group(1).strip()[:40]}. Usuń go albo zaktualizuj mody.",
            ("mods", None), "Otwórz listę modów")
    if re.search(r"[Dd]uplicate mod(?:s| id)|[Ff]ound a duplicate mod|duplicate mods? found", t):
        add("Ten sam mod zainstalowany dwa razy", "W folderze modów są dwie kopie (lub wersje) tego samego moda. Usuń nadmiarową.",
            ("mods", None), "Otwórz listę modów")
    m = re.search(r"Could not execute entrypoint stage '[^']+' due to errors, provided by '([^']+)'", t)
    if m:
        add(f"Mod „{m.group(1)}” nie uruchomił się", "Ten mod zgłosił błąd przy starcie (zwykle zła wersja lub konflikt z innym modem).",
            ("bisect", None), "Znajdź winowajcę (kreator)")
    if re.search(r"Mixin apply (?:for mod|failed)|InvalidMixinException|MixinApplyError|MixinTransformerError|Mixin transformation of", t):
        add("Konflikt modów (Mixin)", "Któryś mod nie pasuje do wersji gry lub gryzie się z innym modem.",
            ("bisect", None), "Znajdź winowajcę (kreator)")
    m = re.search(r"(?:NoClassDefFoundError|ClassNotFoundException): ([\w/.$]+)", t)
    if m:
        add("Brakująca biblioteka lub niezgodny mod", f"Nie znaleziono klasy {m.group(1)[:70]}. Zwykle mod jest dla innej wersji gry lub brakuje jego biblioteki.",
            ("bisect", None), "Znajdź winowajcę (kreator)")
    if re.search(r"GLFW error 65542|The driver does not appear to support OpenGL|WGL: The driver", t):
        add("Problem ze sterownikami grafiki", "Gra nie może uruchomić OpenGL. Zaktualizuj sterowniki karty graficznej (NVIDIA/AMD/Intel).")
    return [d for d in out if not _is_skinmod(d["title"] + " " + d["text"])]


def pack_code(data):
    raw = zlib.compress(json.dumps(data, separators=(",", ":")).encode("utf-8"), 9)
    return "DC1:" + base64.urlsafe_b64encode(raw).decode("ascii")


def unpack_code(code):
    code = (code or "").strip()
    if not code.startswith("DC1:"):
        raise ValueError("to nie jest kod Dark Client")
    data = json.loads(zlib.decompress(base64.urlsafe_b64decode(code[4:])).decode("utf-8"))
    if not isinstance(data, dict) or "mc" not in data or "l" not in data:
        raise ValueError("uszkodzony kod")
    return data


def recommend_ram(mc, loader, mods, max_ram):
    mi = mc_minor(mc) or 21
    base = 2048 if mi < 17 else 3072
    if loader != "vanilla":
        base = max(base, 4096)
    ram = base + 40 * mods + (2048 if mods > 150 else 0)
    ram = int(round(ram / 512) * 512)
    return max(2048, min(ram, max_ram, 16384))


def build_achievements(sessions, instances, mods, backups, has_skin, mr_installs):
    days, night, longest, total = set(), 0, 0, 0
    for sx in sessions:
        total += sx[1]
        longest = max(longest, sx[1])
        try:
            dt = datetime.fromisoformat(sx[0])
        except Exception:
            continue
        days.add(dt.date())
        if dt.hour < 5:
            night += 1
    streak = best = 0
    prev = None
    for d in sorted(days):
        streak = streak + 1 if prev and (d - prev).days == 1 else 1
        best = max(best, streak)
        prev = d
    h = total / 3600
    return [("⏱", "Rozgrzewka", "Zagraj łącznie 1 godzinę", h, 1), ("🔥", "Zawodnik", "Zagraj łącznie 10 godzin", h, 10),
            ("👑", "Legenda", "Zagraj łącznie 100 godzin", h, 100), ("🚀", "Stały bywalec", "Zagraj 20 sesji", len(sessions), 20),
            ("📅", "Seria", "Graj 3 dni z rzędu", best, 3), ("🌙", "Nocny marek", "Zagraj po północy (0:00–5:00)", night, 1),
            ("⌛", "Maraton", "Jedna sesja trwająca 3 godziny", longest / 3600, 3), ("▣", "Kolekcjoner", "Miej 3 instancje", instances, 3),
            ("🧩", "Modder", "Zainstaluj 10 modów", mods, 10), ("⚙", "Mod-maniak", "Zainstaluj 50 modów", mods, 50),
            ("✚", "Łowca modów", "5 instalacji z Modrinth", mr_installs, 5), ("🛟", "Ostrożny", "Zrób kopię zapasową światów", backups, 1),
            ("☺", "Stylista", "Ustaw własny skin", 1 if has_skin else 0, 1)]


def heat_color(v, vmax, accent, base="#1c2435"):
    if v <= 0:
        return base
    t = 0.3 + 0.7 * min(v / max(vmax, 1), 1)
    b, a = hex_rgb(base), hex_rgb(accent)
    return rgb_hex([b[i] + (a[i] - b[i]) * t for i in range(3)])
# ---- opcje gry, NBT (informacje o świecie), nazwy modów --------------------------
def parse_options(text):
    d = {}
    for line in (text or "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            d[k] = v
    return d


def update_options(text, changes):
    lines = (text or "").splitlines()
    seen = set()
    for i, l in enumerate(lines):
        if ":" in l:
            k = l.split(":", 1)[0]
            if k in changes:
                lines[i] = f"{k}:{changes[k]}"
                seen.add(k)
    for k, v in changes.items():
        if k not in seen:
            lines.append(f"{k}:{v}")
    return "\n".join(lines) + "\n"


def read_nbt_file(path):
    raw = gzip.open(path, "rb").read()
    pos = [0]

    def rd(n):
        b = raw[pos[0]:pos[0] + n]
        pos[0] += n
        return b

    def string():
        n = struct.unpack(">H", rd(2))[0]
        return rd(n).decode("utf-8", "replace")

    def payload(t):
        if t == 1:
            return struct.unpack(">b", rd(1))[0]
        if t == 2:
            return struct.unpack(">h", rd(2))[0]
        if t == 3:
            return struct.unpack(">i", rd(4))[0]
        if t == 4:
            return struct.unpack(">q", rd(8))[0]
        if t == 5:
            return struct.unpack(">f", rd(4))[0]
        if t == 6:
            return struct.unpack(">d", rd(8))[0]
        if t == 7:
            rd(struct.unpack(">i", rd(4))[0])
            return None
        if t == 8:
            return string()
        if t == 9:
            it = rd(1)[0]
            n = struct.unpack(">i", rd(4))[0]
            return [payload(it) for _ in range(n)]
        if t == 10:
            d = {}
            while True:
                tt = rd(1)[0]
                if tt == 0:
                    return d
                k = string()
                d[k] = payload(tt)
        if t == 11:
            rd(4 * struct.unpack(">i", rd(4))[0])
            return None
        if t == 12:
            rd(8 * struct.unpack(">i", rd(4))[0])
            return None
        raise ValueError("nbt")
    t = rd(1)[0]
    string()
    return payload(t)


def world_info(level_dat):
    nbt = read_nbt_file(level_dat)
    d = nbt.get("Data", nbt) if isinstance(nbt, dict) else {}
    gen = d.get("WorldGenSettings") if isinstance(d.get("WorldGenSettings"), dict) else {}
    seed = gen.get("seed", d.get("RandomSeed"))
    gt = d.get("GameType")
    modes = {0: "Przetrwanie", 1: "Kreatywny", 2: "Przygodowy", 3: "Obserwator"}
    ver = d.get("Version", {}).get("Name") if isinstance(d.get("Version"), dict) else None
    dt = d.get("DayTime", d.get("Time", 0)) or 0
    return {"name": d.get("LevelName"), "seed": seed, "mode": modes.get(gt, str(gt) if gt is not None else None),
            "hardcore": bool(d.get("hardcore")), "version": ver, "days": int(dt // 24000),
            "spawn": (d.get("SpawnX"), d.get("SpawnY"), d.get("SpawnZ"))}


def mod_base(name):
    stem = re.sub(r"\.jar(\.disabled)?$", "", name, flags=re.I)
    stem = re.sub(r"[-_+ ]?v?\d[\w.+\-]*$", "", stem)
    return stem.lower() or name.lower()
# ---- podgląd 3D skina (render programowy) ------------------------------------------
def _box_faces(cx, cy, cz, w, h, d, u, v, uw, uh, ud):
    x0, x1, y0, y1, z0, z1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, cz - d / 2, cz + d / 2
    return [
        ((0, 0, 1), (x0, y1, z1), (x1, y1, z1), (x0, y0, z1), (u + ud, v + ud, uw, uh)),
        ((0, 0, -1), (x1, y1, z0), (x0, y1, z0), (x1, y0, z0), (u + 2 * ud + uw, v + ud, uw, uh)),
        ((1, 0, 0), (x1, y1, z1), (x1, y1, z0), (x1, y0, z1), (u + ud + uw, v + ud, ud, uh)),
        ((-1, 0, 0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z0), (u, v + ud, ud, uh)),
        ((0, 1, 0), (x0, y1, z0), (x1, y1, z0), (x0, y1, z1), (u + ud, v, uw, ud)),
        ((0, -1, 0), (x0, y0, z1), (x1, y0, z1), (x0, y0, z0), (u + ud + uw, v, uw, ud)),
    ]


def _parts(slim):
    aw = 3 if slim else 4
    return [
        (0, 28, 0, 8, 8, 8, 0, 0, 0.0, 0), (0, 18, 0, 8, 12, 4, 16, 16, 0.0, 0),
        (-(4 + aw / 2), 18, 0, aw, 12, 4, 40, 16, 0.0, 0), (4 + aw / 2, 18, 0, aw, 12, 4, 32, 48, 0.0, 0),
        (-2, 6, 0, 4, 12, 4, 0, 16, 0.0, 0), (2, 6, 0, 4, 12, 4, 16, 48, 0.0, 0),
        (0, 28, 0, 8, 8, 8, 32, 0, 0.5, 1), (0, 18, 0, 8, 12, 4, 16, 32, 0.25, 1),
        (-(4 + aw / 2), 18, 0, aw, 12, 4, 40, 32, 0.25, 1), (4 + aw / 2, 18, 0, aw, 12, 4, 48, 48, 0.25, 1),
        (-2, 6, 0, 4, 12, 4, 0, 32, 0.25, 1), (2, 6, 0, 4, 12, 4, 0, 48, 0.25, 1),
    ]


def render_skin_3d(img, yaw=0.55, pitch=0.18, slim=False, size=(360, 420)):
    img = normalize_skin(img.convert("RGBA"))
    W, H = size
    scale = min(W / 30.0, H / 40.0)
    cx, cy = W / 2, H / 2 + scale * 0.5
    cyaw, syaw, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)

    def rot(x, y, z):
        x1 = x * cyaw + z * syaw
        z1 = -x * syaw + z * cyaw
        return x1, y * cp - z1 * sp, y * sp + z1 * cp

    def proj(p):
        x, y, z = rot(p[0], p[1] - 16, p[2])
        return (cx + x * scale, cy - y * scale), z
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    (fx, fy), _ = proj((0, 0, 0))
    ImageDraw.Draw(sh).ellipse((fx - 9 * scale, fy - 1.6 * scale, fx + 9 * scale, fy + 2.2 * scale), fill=(0, 0, 0, 70))
    canvas.alpha_composite(sh)
    todo = []
    for (px, py, pz, w, h, d, u, v, inf, layer) in _parts(slim):
        for n, tl, tr, bl, rect in _box_faces(px, py, pz, w + 2 * inf, h + 2 * inf, d + 2 * inf, u, v, w, h, d):
            if rot(*n)[2] <= 1e-6:
                continue
            (a, za), (b, zb), (c, zc) = proj(tl), proj(tr), proj(bl)
            todo.append(((zb + zc) / 2 + layer * 0.01, a, b, c, rect))
    todo.sort(key=lambda t: t[0])
    for _, a, b, c, (rx, ry, rw, rh) in todo:
        crop = img.crop((rx, ry, rx + rw, ry + rh))
        e1 = ((b[0] - a[0]) / rw, (b[1] - a[1]) / rw)
        e2 = ((c[0] - a[0]) / rh, (c[1] - a[1]) / rh)
        det = e1[0] * e2[1] - e2[0] * e1[1]
        if abs(det) < 1e-9:
            continue
        ia, ib = e2[1] / det, -e2[0] / det
        id_, ie = -e1[1] / det, e1[0] / det
        dpt = (b[0] + c[0] - a[0], b[1] + c[1] - a[1])
        xs, ys = (a[0], b[0], c[0], dpt[0]), (a[1], b[1], c[1], dpt[1])
        bx, by = int(math.floor(min(xs))) - 1, int(math.floor(min(ys))) - 1
        ow, oh = int(math.ceil(max(xs))) - bx + 2, int(math.ceil(max(ys))) - by + 2
        c0 = -(ia * a[0] + ib * a[1])
        f0 = -(id_ * a[0] + ie * a[1])
        coeffs = (ia, ib, ia * bx + ib * by + c0, id_, ie, id_ * bx + ie * by + f0)
        ft = crop.transform((ow, oh), Image.AFFINE, coeffs, resample=Image.NEAREST)
        canvas.paste(ft, (bx, by), ft)
    return canvas
# ==== HELPERS-END =============================================================


def F(size=13, bold=False):
    return ctk.CTkFont(family="Segoe UI", size=size, weight="bold" if bold else "normal")


def mr_get(path, params=None):
    r = requests.get(MR_API + path, params=params, headers=HEADERS, timeout=25)
    r.raise_for_status()
    return r.json()


def download(url, dest: Path, progress=None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers=HEADERS, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(65536):
                f.write(chunk)
                done += len(chunk)
                if progress and total:
                    progress(done / total)


def _png_to_skin(content):
    if content[:4] != b"\x89PNG":
        raise ValueError("odpowiedź nie jest obrazem PNG")
    img = Image.open(io.BytesIO(content)).convert("RGBA")
    if img.size not in ((64, 64), (64, 32)):
        raise ValueError("nieobsługiwany rozmiar skina")
    return img


def fetch_skin_by_nick(nick):
    """Pobiera skin gracza: najpierw mineskin.eu, potem usługi zapasowe."""
    last = None
    for tpl in SKIN_SOURCES:
        try:
            r = requests.get(tpl.format(n=nick), headers=HEADERS, timeout=12)
            if r.ok:
                return _png_to_skin(r.content), tpl.split("/")[2]
            last = f"HTTP {getattr(r, 'status_code', '?')}"
        except Exception as e:
            last = e
    raise RuntimeError(f"nie udało się pobrać skina „{nick}” ({last})")


def fetch_skin_url(url):
    r = requests.get(url, headers=HEADERS, timeout=15)
    r.raise_for_status()
    return _png_to_skin(r.content), url.split("/")[2]


def gallery_page(page, key="", size=None):
    """Publiczna lista skinów z MineSkin.org (galeria). Zwraca [(nazwa, url_tekstury)]."""
    h = dict(HEADERS)
    if key:
        h["Authorization"] = f"Bearer {key}"
    r = requests.get(f"https://api.mineskin.org/get/list/{page}", headers=h, timeout=20,
                     params={"size": size} if size else None)
    r.raise_for_status()
    data = r.json()
    items = data.get("skins") if isinstance(data, dict) else data
    out = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        url = it.get("url") or (((it.get("texture") or {}).get("url") or {}).get("skin"))
        if not url:
            continue
        label = (str(it.get("name") or "").strip() or f"MineSkin {str(it.get('id') or it.get('uuid') or '')[:6]}")[:22]
        out.append((label, str(url).replace("http://", "https://")))
    if not out:
        raise RuntimeError("galeria zwróciła pustą listę")
    return out


def gallery_window(vpage, key="", per=20, state=None):
    """Zwraca dokładnie `per` skinów dla strony vpage — niezależnie od tego, ile skinów na stronę daje API (np. 16)."""
    st = state if state is not None else {}
    cache = st.setdefault("pages", {})

    def api(pg):
        if pg not in cache:
            cache[pg] = gallery_page(pg, key, size=per)
        return cache[pg]
    if "S" not in st:
        st["S"] = max(1, len(api(1)))
    S = st["S"]
    start, end = (vpage - 1) * per, vpage * per
    p0, p1 = start // S + 1, (end - 1) // S + 1
    items = []
    for pg in range(p0, p1 + 1):
        items += api(pg)
    off = start - (p0 - 1) * S
    out = items[off:off + per]
    if not out:
        raise RuntimeError("galeria zwróciła pustą listę")
    return out


def installed_ids():
    try:
        return {v["id"] for v in mll.utils.get_installed_versions(str(MC_DIR))}
    except Exception:
        return set()


def install_version(mc, loader, callback):
    """Instaluje wersję vanilla (+ loader). Zwraca id wersji do uruchomienia."""
    before = installed_ids()
    mll.install.install_minecraft_version(mc, str(MC_DIR), callback=callback)
    if loader == "vanilla":
        return mc
    ml = mll.mod_loader.get_mod_loader(loader)
    if not ml.is_minecraft_version_supported(mc):
        raise RuntimeError(f"{loader} nie obsługuje Minecrafta {mc}")
    ml.install(mc, str(MC_DIR), callback=callback)
    after = installed_ids()
    new = [i for i in after - before if i != mc]
    if new:
        return sorted(new)[-1]
    cand = [i for i in after if loader in i.lower() and (mc in i or loader == "neoforge")]
    if cand:
        return sorted(cand)[-1]
    raise RuntimeError("Nie udało się ustalić zainstalowanej wersji loadera.")


def make_banner(w, h, accent, seed=7):
    rnd = random.Random(seed)
    ar, ag, ab = hex_rgb(accent)
    img = Image.new("RGB", (w, h))
    dr = ImageDraw.Draw(img)
    for x in range(w):
        t = (x / w) ** 1.3
        col = (12 + (ar * .5 - 12) * t, 14 + (ag * .5 - 14) * t, 24 + (ab * .5 - 24) * t)
        dr.line((x, 0, x, h), fill=tuple(int(v) for v in col))
    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    for _ in range(70):
        s = rnd.choice([10, 14, 20, 28, 40])
        x, y = rnd.randrange(w // 3, w), rnd.randrange(0, h)
        od.rectangle((x, y, x + s, y + s), fill=(ar, ag, ab, rnd.randint(8, 40)))
    for y in range(h):  # przyciemnienie dołu
        a = int(200 * (y / h) ** 2)
        od.line((0, y, w, y), fill=(9, 12, 19, a))
    return Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")


# ================================================================ okna dialogowe
class NewInstance(ctk.CTkToplevel):
    def __init__(self, app, mc=None):
        super().__init__(app)
        self.app = app
        self.title("Nowa instancja")
        self.geometry("480x480")
        self.configure(fg_color=CARD)
        self.transient(app)
        self.after(200, self.grab_set)
        a = app.accent
        ctk.CTkLabel(self, text="Nowa instancja", font=F(22, True)).pack(pady=(22, 12))
        self.name = ctk.CTkEntry(self, placeholder_text="Nazwa instancji", width=380, height=38, fg_color=CARD2, border_width=0)
        self.name.pack(pady=6)
        self.tfilter = ctk.CTkOptionMenu(self, values=list(TYPE_MAP) + ["Wszystkie"], width=380, height=36,
                                         fg_color=CARD2, button_color=a, command=lambda _: self.fill())
        self.tfilter.set("Stabilne")
        self.tfilter.pack(pady=6)
        self.ver = ctk.CTkComboBox(self, values=[], width=380, height=36, fg_color=CARD2, border_width=0, button_color=a)
        self.ver.pack(pady=6)
        self.loader = ctk.CTkOptionMenu(self, values=LOADERS, width=380, height=36, fg_color=CARD2, button_color=a)
        self.loader.pack(pady=6)
        ctk.CTkLabel(self, text="vanilla = czysta gra  •  fabric/forge/quilt/neoforge = mody",
                     text_color=MUTED, font=F(12)).pack(pady=(0, 10))
        app.btn(self, "Utwórz i zainstaluj", self.create, "accent", w=380, h=44, size=15).pack(pady=10)
        self.fill(mc)

    def fill(self, pick=None):
        t = self.tfilter.get()
        vs = [v["id"] for v in self.app.versions if t == "Wszystkie" or v["type"] == TYPE_MAP[t]]
        if pick and pick not in vs:
            vs.insert(0, pick)
        self.ver.configure(values=vs[:2500])
        self.ver.set(pick or (vs[0] if vs else ""))

    def create(self):
        name = self.name.get().strip()
        mc = self.ver.get().strip()
        if not re.match(r"^[\w .\-]{1,40}$", name):
            return messagebox.showerror("Błąd", "Podaj poprawną nazwę (litery, cyfry, spacja, - _ .)", parent=self)
        if name in self.app.cfg["instances"]:
            return messagebox.showerror("Błąd", "Instancja o tej nazwie już istnieje.", parent=self)
        if not mc:
            return messagebox.showerror("Błąd", "Wybierz wersję Minecrafta.", parent=self)
        self.app.create_instance(name, mc, self.loader.get())
        self.destroy()


class EditInstance(ctk.CTkToplevel):
    def __init__(self, app, name):
        super().__init__(app)
        self.app, self.name = app, name
        self.title(f"Edytuj — {name}")
        self.geometry("460x400")
        self.configure(fg_color=CARD)
        self.transient(app)
        self.after(200, self.grab_set)
        d = app.cfg["instances"][name]
        ctk.CTkLabel(self, text=name, font=F(20, True)).pack(pady=(20, 10))
        self.ram = ctk.CTkEntry(self, width=380, height=38, fg_color=CARD2, border_width=0,
                                placeholder_text="RAM dla tej instancji w MB (puste = globalne)")
        self.ram.pack(pady=5)
        if d.get("ram"):
            self.ram.insert(0, str(d["ram"]))
        self.jvm = ctk.CTkEntry(self, width=380, height=38, fg_color=CARD2, border_width=0,
                                placeholder_text="Dodatkowe argumenty JVM tej instancji")
        self.jvm.pack(pady=5)
        self.jvm.insert(0, d.get("jvm", ""))
        self.note = ctk.CTkEntry(self, width=380, height=38, fg_color=CARD2, border_width=0,
                                 placeholder_text="Notatka (widoczna na karcie)")
        self.note.pack(pady=5)
        self.note.insert(0, d.get("note", ""))
        app.btn(self, "Zapisz", self.ok, "accent", w=380, h=42, size=14).pack(pady=18)

    def ok(self):
        d = self.app.cfg["instances"][self.name]
        t = self.ram.get().strip()
        if t and not t.isdigit():
            return messagebox.showerror("Błąd", "RAM podaj liczbą w MB.", parent=self)
        d["ram"] = int(t) if t else 0
        d["jvm"], d["note"] = self.jvm.get().strip(), self.note.get().strip()
        self.app.refresh_instances()
        self.app.load_inst_fields()
        self.destroy()


class ModsWindow(ctk.CTkToplevel):
    def __init__(self, app, name):
        super().__init__(app)
        self.app, self.name = app, name
        self.title(f"Mody — {name}")
        self.geometry("660x600")
        self.configure(fg_color=BG)
        self.transient(app)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(top, text="Zainstalowane mody", font=F(18, True)).pack(side="left")
        app.btn(top, "Folder", lambda: open_folder(self.dir), w=70).pack(side="right")
        app.btn(top, "Dodaj .jar", self.add, "accent", w=90).pack(side="right", padx=6)
        app.btn(top, "⟳ Aktualizuj", lambda: app.update_mods(name, self.refresh), w=110).pack(side="right")
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG)
        self.scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.refresh()

    @property
    def dir(self):
        return INST_DIR / self.name / "mods"

    def refresh(self):
        try:
            for w in self.scroll.winfo_children():
                w.destroy()
        except Exception:
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        files = sorted([f for f in self.dir.iterdir() if f.name.endswith((".jar", ".jar.disabled"))
                        and "customskinloader" not in f.name.lower().replace("-", "").replace("_", "")])
        if not files:
            ctk.CTkLabel(self.scroll, text="Brak modów. Zainstaluj je z zakładki Modrinth!", text_color=MUTED).pack(pady=30)
        for f in files:
            row = ctk.CTkFrame(self.scroll, fg_color=CARD, corner_radius=10, border_width=1, border_color=BORDER)
            row.pack(fill="x", pady=3, padx=4)
            sw = ctk.CTkSwitch(row, text=f.name.replace(".disabled", ""), progress_color=self.app.accent,
                               command=lambda f=f: self.toggle(f))
            if not f.name.endswith(".disabled"):
                sw.select()
            sw.pack(side="left", padx=12, pady=10)
            self.app.btn(row, "Usuń", lambda f=f: self.remove(f), "danger", w=60, h=30).pack(side="right", padx=10)

    def toggle(self, f):
        new = f.with_name(f.name[:-9]) if f.name.endswith(".disabled") else f.with_name(f.name + ".disabled")
        f.rename(new)
        self.refresh()

    def remove(self, f):
        if messagebox.askyesno("Usuń", f"Usunąć {f.name}?", parent=self):
            f.unlink(missing_ok=True)
            self.refresh()

    def add(self):
        for p in filedialog.askopenfilenames(parent=self, filetypes=[("Mody", "*.jar")]):
            shutil.copy(p, self.dir)
        self.refresh()


class CrashDoctor(ctk.CTkToplevel):
    def __init__(self, app, name, diags):
        super().__init__(app)
        self.app, self.name = app, name
        self.title("Doktor crashy")
        self.geometry("640x580")
        self.configure(fg_color=BG)
        self.transient(app)
        ctk.CTkLabel(self, text="🩺 Doktor crashy", font=F(24, True), anchor="w").pack(fill="x", padx=24, pady=(20, 0))
        ctk.CTkLabel(self, text=f"Instancja: {name}  •  analiza logów i raportu ostatniej gry", text_color=MUTED,
                     anchor="w").pack(fill="x", padx=24, pady=(0, 10))
        sc = ctk.CTkScrollableFrame(self, fg_color=BG)
        sc.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        if not diags:
            c = app.card(sc)
            c.pack(fill="x", pady=6, padx=6)
            ctk.CTkLabel(c, text="Nie rozpoznałem znanej przyczyny", font=F(15, True), anchor="w").pack(fill="x", padx=16, pady=(14, 2))
            ctk.CTkLabel(c, text="W logach nie ma typowego błędu. Jeśli to mody — kreator sam znajdzie winowajcę metodą połowienia.",
                         text_color=MUTED, anchor="w", justify="left", wraplength=540).pack(fill="x", padx=16)
            app.btn(c, "Znajdź winowajcę (kreator)", lambda: ModBisect(app, name), "accent", w=240).pack(anchor="w", padx=16, pady=14)
        for dg in diags:
            c = app.card(sc)
            c.pack(fill="x", pady=6, padx=6)
            ctk.CTkLabel(c, text=dg["title"], font=F(15, True), text_color=app.accent, anchor="w").pack(fill="x", padx=16, pady=(14, 2))
            ctk.CTkLabel(c, text=dg["text"], text_color=TEXT, anchor="w", justify="left", wraplength=540).pack(fill="x", padx=16)
            if dg["fix"]:
                app.btn(c, dg["fix_label"], lambda f=dg["fix"]: app.apply_fix(name, f), "accent", w=260).pack(anchor="w", padx=16, pady=14)
            else:
                ctk.CTkFrame(c, height=12, fg_color="transparent").pack()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 16))
        app.btn(row, "Ostatni crash-report", app.open_crash).pack(side="left")
        app.btn(row, "Zamknij", self.destroy).pack(side="right")


class ModBisect(ctk.CTkToplevel):
    def __init__(self, app, name):
        super().__init__(app)
        self.app, self.name = app, name
        self.title(f"Znajdź winowajcę — {name}")
        self.geometry("560x520")
        self.configure(fg_color=CARD)
        self.transient(app)
        self.mdir = INST_DIR / name / "mods"
        files = sorted(f.name for f in self.mdir.glob("*.jar")) if self.mdir.exists() else []
        norm = lambda n: n.lower().replace("-", "").replace("_", "")
        self.all = files
        self.libs = [n for n in files if any(h in norm(n) for h in LIB_HINTS)]
        self.sus = [n for n in files if n not in self.libs]
        self.S, self.A, self.phase, self.finished = list(self.sus), [], "baseline", False
        ctk.CTkLabel(self, text="🔍 Znajdź winowajcę", font=F(22, True)).pack(pady=(20, 4))
        self.info = ctk.CTkLabel(self, text="", wraplength=480, justify="left", anchor="w")
        self.info.pack(fill="x", padx=30, pady=8)
        self.prog = ctk.CTkLabel(self, text="", text_color=app.accent, font=F(13, True))
        self.prog.pack()
        self.b_run = app.btn(self, "▶ Uruchom grę do testu", self.run, "accent", w=320, h=44, size=14)
        self.b_ok = app.btn(self, "✔ Gra się uruchomiła", lambda: self.answer(False), w=320, h=40)
        self.b_bad = app.btn(self, "✖ Gra się wywaliła", lambda: self.answer(True), "danger", w=320, h=40)
        self.b_run.pack(pady=(14, 6))
        self.b_ok.pack(pady=4)
        self.b_bad.pack(pady=4)
        self.b_end = app.btn(self, "Przywróć wszystko i zamknij", self.close, w=320, h=36)
        self.b_end.pack(pady=(14, 6))
        self.protocol("WM_DELETE_WINDOW", self.close)
        if len(self.sus) == 0:
            self.finish("none")
        else:
            self.apply()
            self.refresh_text()

    def set_state(self, enabled):
        for n in self.all:
            f, fd = self.mdir / n, self.mdir / (n + ".disabled")
            if n in enabled and fd.exists() and not f.exists():
                fd.rename(f)
            elif n not in enabled and f.exists():
                f.rename(fd)

    def apply(self):
        if self.phase == "baseline":
            en = set(self.libs)
        else:
            self.A = self.S[:max(1, len(self.S) // 2)]
            en = set(self.libs) | (set(self.sus) - set(self.S)) | set(self.A)
        self.set_state(en)

    def refresh_text(self):
        if self.phase == "baseline":
            self.info.configure(text="Krok 0: wyłączyłem wszystkie zwykłe mody (biblioteki zostają). Uruchom grę i zaznacz wynik. "
                                     "Jeśli gra działa, problem jest w którymś modzie i zaczniemy go zawężać.")
            self.prog.configure(text=f"Podejrzanych modów: {len(self.sus)}")
        else:
            import math
            self.info.configure(text=f"Włączyłem {len(self.A)} z {len(self.S)} podejrzanych modów. Uruchom grę i zaznacz wynik.")
            self.prog.configure(text=f"Podejrzanych: {len(self.S)}  •  zostało ok. {math.ceil(math.log2(len(self.S)))} kroków")

    def run(self):
        self.app.play(self.name, stay=True)

    def answer(self, crashed):
        if self.finished:
            return
        if self.phase == "baseline":
            if crashed:
                return self.finish("baseline")
            self.phase = "search"
        elif crashed:
            self.S = list(self.A)
        else:
            self.S = [n for n in self.S if n not in self.A]
        if len(self.S) <= 1:
            return self.finish("found" if self.S else "none")
        self.apply()
        self.refresh_text()

    def restore(self, disable=None):
        en = set(self.all)
        if disable:
            en.discard(disable)
        self.set_state(en)

    def finish(self, kind):
        self.finished = True
        for b in (self.b_run, self.b_ok, self.b_bad):
            b.pack_forget()
        if kind == "found":
            culprit = self.S[0]
            self.restore()
            self.prog.configure(text="")
            self.info.configure(text=f"Prawdopodobny winowajca:\n\n{culprit}\n\nWszystkie mody przywrócone. Co zrobić z tym modem?")
            self.app.btn(self, "Wyłącz tego moda", lambda: (self.restore(culprit), self.app.info("Gotowe", "Mod wyłączony."), self.destroy()),
                         "accent", w=320, h=40).pack(pady=4, before=self.b_end)
            self.app.btn(self, "Usuń tego moda", lambda: (self.restore(), (self.mdir / culprit).unlink(missing_ok=True),
                                                         self.app.info("Gotowe", "Mod usunięty."), self.destroy()),
                         "danger", w=320, h=40).pack(pady=4, before=self.b_end)
        elif kind == "baseline":
            self.restore()
            self.prog.configure(text="")
            self.info.configure(text="Gra crashuje nawet bez zwykłych modów — problem leży gdzie indziej (Java, RAM, biblioteka lub loader). "
                                     "Wszystko przywróciłem. Użyj „Doktor crashy”.")
        else:
            self.restore()
            self.prog.configure(text="")
            self.info.configure(text="Nie udało się wskazać pojedynczego moda (albo ta instancja nie ma modów). Wszystko przywrócone.")

    def close(self):
        if not self.finished:
            self.restore()
        self.destroy()


class Snapshots(ctk.CTkToplevel):
    def __init__(self, app, name):
        super().__init__(app)
        self.app, self.name = app, name
        self.title(f"Punkty przywracania — {name}")
        self.geometry("620x540")
        self.configure(fg_color=BG)
        self.transient(app)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 4))
        ctk.CTkLabel(top, text="🛟 Punkty przywracania", font=F(20, True)).pack(side="left")
        app.btn(top, "＋ Utwórz punkt teraz", self.create, "accent", w=170).pack(side="right")
        ctk.CTkLabel(self, text="Zapisują mody, konfigurację i ustawienia gry (bez światów). Przed aktualizacją modów punkt tworzy się sam.",
                     text_color=MUTED, wraplength=560, justify="left", anchor="w").pack(fill="x", padx=20, pady=(0, 8))
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG)
        self.scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.refresh()

    def refresh(self):
        try:
            for w in self.scroll.winfo_children():
                w.destroy()
        except Exception:
            return
        zs = sorted((SNAP_DIR / self.name).glob("*.zip"), reverse=True) if (SNAP_DIR / self.name).exists() else []
        if not zs:
            ctk.CTkLabel(self.scroll, text="Brak punktów przywracania.", text_color=MUTED).pack(pady=40)
        for z in zs:
            ts, _, label = z.stem.partition("__")
            try:
                when = datetime.strptime(ts, "%Y%m%d-%H%M%S").strftime("%d.%m.%Y %H:%M")
            except Exception:
                when = ts
            c = self.app.card(self.scroll)
            c.pack(fill="x", pady=4, padx=6)
            ctk.CTkLabel(c, text=when, font=F(14, True)).pack(side="left", padx=(16, 8), pady=14)
            ctk.CTkLabel(c, text=f"{label}  •  {fmt_size(z.stat().st_size)}", text_color=MUTED).pack(side="left")
            self.app.btn(c, "Usuń", lambda z=z: self.delete(z), "danger", w=60, h=30).pack(side="right", padx=10)
            self.app.btn(c, "Przywróć", lambda z=z: self.restore(z), "accent", w=84, h=30).pack(side="right")

    def create(self):
        def job():
            try:
                self.app.busy_start("Tworzenie punktu przywracania...")
                self.app.snap_create(self.name, "reczny")
                self.app.busy_end("Gotowe")
                self.app.ui(self.refresh)
            except Exception as e:
                self.app.busy_end("Błąd")
                self.app.err(e)
        threading.Thread(target=job, daemon=True).start()

    def restore(self, z):
        if not messagebox.askyesno("Przywróć", "Przywrócić mody i konfigurację z tego punktu?\n"
                                               "Obecny stan zapiszę jako osobny punkt.", parent=self):
            return

        def job():
            try:
                self.app.busy_start("Przywracanie...")
                self.app.snap_restore(self.name, z)
                self.app.busy_end("Gotowe")
                self.app.info("Przywracanie", "Gotowe — mody i konfiguracja przywrócone.")
                self.app.ui(self.refresh)
            except Exception as e:
                self.app.busy_end("Błąd")
                self.app.err(e)
        threading.Thread(target=job, daemon=True).start()

    def delete(self, z):
        z.unlink(missing_ok=True)
        self.refresh()


class Palette(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Szukaj")
        self.geometry("560x440")
        self.configure(fg_color=CARD)
        self.transient(app)
        self.entry = ctk.CTkEntry(self, placeholder_text="Wpisz akcję, zakładkę lub nazwę instancji...", height=46,
                                  font=F(15), fg_color=CARD2, border_width=0)
        self.entry.pack(fill="x", padx=16, pady=16)
        self.list = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self.items = app.palette_items()
        self.entry.bind("<KeyRelease>", lambda e: self.render())
        self.entry.bind("<Return>", lambda e: self.first())
        self.entry.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Escape>", lambda e: self.destroy())
        self.render()
        self.lift()
        self.after(150, self.entry.focus_force)

    def matches(self):
        q = self.entry.get().strip().lower()
        return [(l, f) for l, f in self.items if q in l.lower()][:14]

    def render(self):
        for w in self.list.winfo_children():
            w.destroy()
        for l, f in self.matches():
            ctk.CTkButton(self.list, text=l, anchor="w", height=36, fg_color="transparent", hover_color=CARD2,
                          text_color=TEXT, command=lambda f=f: self.run(f)).pack(fill="x", pady=1)

    def first(self):
        m = self.matches()
        if m:
            self.run(m[0][1])

    def run(self, fn):
        self.destroy()
        self.app.after(60, fn)


class SkinViewer(ctk.CTkFrame):
    """Podgląd 3D skina — wbudowany w okno aplikacji (bez osobnego okna)."""
    VW, VH = 460, 540

    def __init__(self, parent, app, name, img, nick=None, on_back=None):
        super().__init__(parent, fg_color="transparent")
        self.app, self.name, self.nick, self.on_back = app, name, nick, on_back
        self.img = normalize_skin(img.convert("RGBA"))
        self.yaw, self.pitch, self.slim, self.auto = 0.55, 0.18, False, True
        self._cur = self._prev = self._drag = None
        self._last = 0.0
        a = app.accent
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(10, 6))
        app.btn(top, "← Wróć do listy", self.back, w=150, h=38).pack(side="left")
        ctk.CTkLabel(top, text=name, font=F(22, True)).pack(side="left", padx=16)
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=6)
        left = app.card(body)
        left.pack(side="left", padx=(0, 14), anchor="n")
        self.view = ctk.CTkLabel(left, text="", width=self.VW, height=self.VH, fg_color=CARD2, corner_radius=16)
        self.view.pack(padx=14, pady=14)
        self.view.bind("<ButtonPress-1>", self.on_press)
        self.view.bind("<B1-Motion>", self.on_drag)
        self.view.bind("<ButtonRelease-1>", self.on_release)
        right = app.card(body)
        right.pack(side="left", fill="both", expand=True, anchor="n")
        ctk.CTkLabel(right, text="Podgląd 3D", font=F(20, True), anchor="w").pack(fill="x", padx=24, pady=(22, 0))
        ctk.CTkLabel(right, text="Przeciągnij myszką po postaci, aby ją obrócić.", text_color=MUTED, anchor="w",
                     justify="left", wraplength=340).pack(fill="x", padx=24, pady=(0, 14))
        self.sw_auto = ctk.CTkSwitch(right, text="Automatyczny obrót", progress_color=a, command=self.toggle_auto)
        self.sw_auto.select()
        self.sw_auto.pack(anchor="w", padx=24, pady=6)
        self.sw_slim = ctk.CTkSwitch(right, text="Wąskie ręce (slim)", progress_color=a, command=self.toggle_slim)
        self.sw_slim.pack(anchor="w", padx=24, pady=6)
        app.btn(right, "⬇  Pobierz do biblioteki", lambda: self.download(False), "accent", h=46, size=15).pack(fill="x", padx=24, pady=(22, 6))
        app.btn(right, "⬇  Pobierz i ustaw jako mój skin", lambda: self.download(True), h=40).pack(fill="x", padx=24, pady=4)
        self.msg = ctk.CTkLabel(right, text="", text_color=a, wraplength=340, justify="left", font=F(12))
        self.msg.pack(anchor="w", padx=24, pady=12)
        self.render()
        self.after(80, self.tick)

    def back(self):
        if self.on_back:
            self.on_back()

    def render(self):
        im = render_skin_3d(self.img, self.yaw, self.pitch, self.slim, (self.VW, self.VH))
        ci = ctk.CTkImage(im, size=(self.VW, self.VH))
        self.view.configure(image=ci, text="")
        self._prev, self._cur = self._cur, ci

    def tick(self):
        try:
            if not self.winfo_exists():
                return
            if self.auto and self._drag is None and self.winfo_ismapped():
                self.yaw += 0.06
                self.render()
            self.after(80, self.tick)
        except Exception:
            pass

    def on_press(self, e):
        self._drag = (e.x, e.y)

    def on_drag(self, e):
        if self._drag is None:
            return
        dx, dy = e.x - self._drag[0], e.y - self._drag[1]
        self._drag = (e.x, e.y)
        self.yaw += dx * 0.012
        self.pitch = max(-0.7, min(1.0, self.pitch + dy * 0.008))
        if time.time() - self._last > 0.03:
            self._last = time.time()
            self.render()

    def on_release(self, e):
        self._drag = None

    def toggle_auto(self):
        self.auto = bool(self.sw_auto.get())

    def toggle_slim(self):
        self.slim = bool(self.sw_slim.get())
        self.render()

    def download(self, activate):
        saved, was = self.app.add_skin_from_image(self.img, self.name)
        self.msg.configure(text="Ten skin już masz w bibliotece." if was else
                           f"✔ Pobrano do biblioteki jako „{saved}”. Znajdziesz go w zakładce Skiny.")
        if activate:
            self.app.skin_sel = saved
            self.app.skin_apply()


class SkinBrowser(ctk.CTkFrame):
    """Biblioteka skinów — wbudowana w zakładkę Skiny (bez osobnego okna)."""
    COLS = 5

    def __init__(self, parent, app, on_close):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.app, self.on_close = app, on_close
        self.token, self.page, self.mode, self.ex, self.nick = 0, 1, "Popularne", None, ""
        self.tiles, self._imgs, self.viewer = {}, [], None
        self.gal_state = {}
        a = app.accent
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=32, pady=(26, 6))
        app.btn(top, "← Wróć do skinów", self.close, w=160, h=38).pack(side="left", padx=(0, 16))
        ctk.CTkLabel(top, text="🌐 Biblioteka skinów", font=F(26, True)).pack(side="left")
        sf = ctk.CTkFrame(top, fg_color="transparent")
        sf.pack(side="right")
        self.entry = ctk.CTkEntry(sf, placeholder_text="Wpisz nick gracza...", width=240, height=38, fg_color=CARD,
                                  border_width=1, border_color=BORDER)
        self.entry.pack(side="left")
        self.entry.bind("<Return>", lambda e: self.search())
        app.btn(sf, "Szukaj", self.search, "accent", w=80, h=38).pack(side="left", padx=(8, 0))
        self.listing = ctk.CTkFrame(self, fg_color="transparent")
        self.listing.pack(fill="both", expand=True)
        bar = ctk.CTkFrame(self.listing, fg_color="transparent")
        bar.pack(fill="x", padx=32, pady=(0, 6))
        self.seg = ctk.CTkSegmentedButton(bar, values=["Popularne", "Ulubieni", "Odkrywaj (MineSkin)"], selected_color=a,
                                          selected_hover_color=lighten(a, .15), unselected_color=CARD2, fg_color=CARD2,
                                          text_color=TEXT, command=self.set_mode)
        self.seg.set("Popularne")
        self.seg.pack(side="left")
        self.msg = ctk.CTkLabel(bar, text="", text_color=a, font=F(12))
        self.msg.pack(side="left", padx=14)
        self.scroll = ctk.CTkScrollableFrame(self.listing, fg_color=BG)
        self.scroll.pack(fill="both", expand=True, padx=22, pady=4)
        nav = ctk.CTkFrame(self.listing, fg_color="transparent")
        nav.pack(fill="x", padx=32, pady=(0, 4))
        self.prev_b = app.btn(nav, "◀", lambda: self.turn(-1), w=44)
        self.prev_b.pack(side="left")
        self.page_lbl = ctk.CTkLabel(nav, text="", text_color=MUTED)
        self.page_lbl.pack(side="left", expand=True)
        self.next_b = app.btn(nav, "▶", lambda: self.turn(1), w=44)
        self.next_b.pack(side="right")
        ctk.CTkLabel(self.listing, text="Skiny pobierane przez mineskin.eu i galerię MineSkin.org — to skiny publiczne, tworzone przez użytkowników.",
                     text_color=MUTED, font=F(11)).pack(pady=(0, 10))
        self.load()

    # ---- podgląd 3D w tym samym oknie
    def open_viewer(self, name, img, nick):
        self.hide_viewer()
        self.listing.pack_forget()
        self.viewer = SkinViewer(self, self.app, name, img, nick, self.hide_viewer)
        self.viewer.pack(fill="both", expand=True)

    def hide_viewer(self):
        if self.viewer is not None:
            try:
                self.viewer.destroy()
            except Exception:
                pass
            self.viewer = None
            self.listing.pack(fill="both", expand=True)

    # ---- sterowanie
    def set_mode(self, label):
        self.mode = {"Popularne": "Popularne", "Ulubieni": "Ulubieni", "Odkrywaj (MineSkin)": "Odkrywaj"}[label]
        self.page = 1
        self.gal_state = {}
        self.load()

    def search(self):
        nick = self.entry.get().strip()
        if not re.match(r"^\w{1,16}$", nick):
            return messagebox.showinfo("Szukaj", "Podaj poprawny nick (1–16 znaków: litery, cyfry, _).")
        self.hide_viewer()
        self.mode, self.nick = "Szukaj", nick
        try:
            self.seg.set("")
        except Exception:
            pass
        self.load()

    def turn(self, d):
        if self.mode == "Odkrywaj":
            self.page = max(1, self.page + d)
            self.load()

    def clear(self):
        for w in self.scroll.winfo_children():
            w.destroy()
        self.tiles, self._imgs = {}, []

    def load(self):
        self.token += 1
        tok = self.token
        if self.ex:
            self.ex.shutdown(wait=False, cancel_futures=True)
            self.ex = None
        self.clear()
        gal = self.mode == "Odkrywaj"
        self.prev_b.configure(state="normal" if gal else "disabled")
        self.next_b.configure(state="normal" if gal else "disabled")
        self.page_lbl.configure(text=f"Strona {self.page}" if gal else "")
        self.msg.configure(text="")
        if self.mode == "Popularne":
            entries = [(n, (lambda n=n: fetch_skin_by_nick(n)), n) for n in POPULAR_NICKS]
        elif self.mode == "Ulubieni":
            favs = self.app.cfg.get("skin_favs", [])
            if not favs:
                return ctk.CTkLabel(self.scroll, text="Nie masz jeszcze ulubionych.\nKliknij ☆ przy skinie gracza, aby go tu zapisać.",
                                    text_color=MUTED, font=F(14)).pack(pady=80)
            entries = [(n, (lambda n=n: fetch_skin_by_nick(n)), n) for n in favs]
        elif self.mode == "Szukaj":
            n = self.nick
            entries = [(n, (lambda n=n: fetch_skin_by_nick(n)), n)]
        else:
            ctk.CTkLabel(self.scroll, text="Ładowanie galerii MineSkin...", text_color=MUTED, font=F(14)).pack(pady=80)
            page, key, state = self.page, self.app.cfg.get("mineskin_key", ""), self.gal_state

            def job():
                try:
                    items = gallery_window(page, key, 20, state)      # zawsze 20 skinów na stronę (4 równe rzędy po 5)
                    ents = [(lbl, (lambda u=url: fetch_skin_url(u)), None) for lbl, url in items]
                    self.app.ui(self.start, ents, tok)
                except Exception as e:
                    if page > 1 and "pustą" in str(e):
                        self.app.ui(self.last_page, tok)
                    else:
                        self.app.ui(self.gallery_error, str(e), tok)
            threading.Thread(target=job, daemon=True).start()
            return
        self.start(entries, tok)

    def last_page(self, tok):
        if tok != self.token:
            return
        self.page = max(1, self.page - 1)
        self.load()
        self.msg.configure(text="To już ostatnia strona galerii")

    def gallery_error(self, err, tok):
        if tok != self.token:
            return
        self.clear()
        ctk.CTkLabel(self.scroll, text=f"Galeria MineSkin jest teraz niedostępna:\n{err[:160]}\n\n"
                                       "Zakładki „Popularne” i „Ulubieni” oraz wyszukiwanie po nicku nadal działają.",
                     text_color=MUTED, font=F(14), justify="center").pack(pady=(70, 14))
        row = ctk.CTkFrame(self.scroll, fg_color="transparent")
        row.pack()
        self.app.btn(row, "Spróbuj ponownie", lambda: (self.gal_state.clear(), self.load()), "accent", w=160).pack(side="left", padx=6)
        self.app.btn(row, "Wpisz klucz API MineSkin", self.ask_key, w=200).pack(side="left", padx=6)

    def ask_key(self):
        k = ctk.CTkInputDialog(text="Klucz API z mineskin.org (opcjonalny — bywa wymagany do galerii):", title="MineSkin").get_input()
        if k is not None:
            self.app.cfg["mineskin_key"] = k.strip()
            self.app.save()
            self.load()

    # ---- kafelki
    def start(self, entries, tok):
        if tok != self.token:
            return
        self.clear()
        for i in range(self.COLS):
            self.scroll.grid_columnconfigure(i, weight=1)
        self.ex = ThreadPoolExecutor(max_workers=6)
        for i, (name, fn, nick) in enumerate(entries):
            c = self.app.card(self.scroll)
            c.grid(row=i // self.COLS, column=i % self.COLS, padx=6, pady=6, sticky="n")
            ph = ctk.CTkLabel(c, text="…", width=150, height=210, text_color=MUTED)
            ph.pack(padx=10, pady=(10, 4))
            nm = ctk.CTkLabel(c, text=name, font=F(12, True))
            nm.pack()
            self.tiles[i] = (c, ph, nm)
            try:
                self.ex.submit(self.job, tok, i, name, fn, nick)
            except Exception:
                pass

    def job(self, tok, i, name, fn, nick):
        if tok != self.token:
            return
        try:
            img, _src = fn()
            pv = render_skin_3d(img, 0.6, 0.18, False, (150, 210))
            self.app.ui(self.fill, tok, i, name, img, pv, nick)
        except Exception:
            self.app.ui(self.fail, tok, i)

    def fail(self, tok, i):
        if tok != self.token:
            return
        try:
            self.tiles[i][1].configure(text="brak skina")
        except Exception:
            pass

    def fill(self, tok, i, name, img, pv, nick):
        if tok != self.token or i not in self.tiles:
            return
        try:
            c, ph, nm = self.tiles[i]
            ci = ctk.CTkImage(pv, size=(150, 210))
            self._imgs.append(ci)
            ph.destroy()
            b = ctk.CTkButton(c, text="", image=ci, width=150, height=210, fg_color=CARD2, hover_color="#2a3550",
                              corner_radius=12, command=lambda: self.open_viewer(name, img, nick))
            b.pack(padx=10, pady=(10, 4), before=nm)
            row = ctk.CTkFrame(c, fg_color="transparent")
            row.pack(pady=(4, 10))
            self.app.btn(row, "⬇ Pobierz", lambda: self.download(name, img), "accent", w=96, h=30, size=12).pack(side="left", padx=2)
            if nick:
                fb = self.app.btn(row, "★" if nick in self.app.cfg.get("skin_favs", []) else "☆", None, w=34, h=30)
                fb.configure(command=lambda n=nick, b=fb: self.toggle_fav(n, b))
                fb.pack(side="left", padx=2)
        except Exception:
            pass

    def download(self, name, img):
        saved, was = self.app.add_skin_from_image(img, name)
        self.msg.configure(text=f"„{name}” już jest w Twojej bibliotece." if was else f"✔ Dodano „{saved}” do zakładki Skiny")

    def toggle_fav(self, nick, b):
        favs = self.app.cfg.setdefault("skin_favs", [])
        if nick in favs:
            favs.remove(nick)
            b.configure(text="☆")
        else:
            favs.append(nick)
            b.configure(text="★")
        self.app.save()

    def close(self):
        self.token += 1
        if self.ex:
            self.ex.shutdown(wait=False, cancel_futures=True)
            self.ex = None
        cb = self.on_close
        self.destroy()
        cb()


class GameOptions(ctk.CTkToplevel):
    PRESETS = {"Wydajność": {"renderDistance": 8, "simulationDistance": 8, "particles": 2, "maxFps": 144,
                             "entityShadows": False, "enableVsync": False},
               "Zrównoważony": {"renderDistance": 12, "simulationDistance": 10, "particles": 1, "maxFps": 120,
                                "entityShadows": True, "enableVsync": False},
               "Jakość": {"renderDistance": 20, "simulationDistance": 16, "particles": 0, "maxFps": 260,
                          "entityShadows": True, "enableVsync": True}}

    def __init__(self, app, name):
        super().__init__(app)
        self.app, self.name = app, name
        self.file = INST_DIR / name / "options.txt"
        self.title(f"Ustawienia gry — {name}")
        self.geometry("560x780")
        self.configure(fg_color=CARD)
        self.transient(app)
        text = self.file.read_text(encoding="utf-8", errors="replace") if self.file.exists() else ""
        o = parse_options(text)

        def num(k, default):
            try:
                return float(o.get(k, default))
            except Exception:
                return float(default)
        self.v = {"renderDistance": tk.IntVar(value=int(num("renderDistance", 12))),
                  "simulationDistance": tk.IntVar(value=int(num("simulationDistance", 12))),
                  "maxFps": tk.IntVar(value=int(num("maxFps", 120))),
                  "fov": tk.IntVar(value=max(30, min(110, int(round(70 + 40 * num("fov", 0.0)))))),
                  "guiScale": tk.IntVar(value=int(num("guiScale", 0))),
                  "particles": tk.IntVar(value=int(num("particles", 0)))}
        self.b = {k: tk.BooleanVar(value=o.get(k, d).strip().lower() == "true")
                  for k, d in (("fullscreen", "false"), ("enableVsync", "true"), ("entityShadows", "true"))}
        a = app.accent
        ctk.CTkLabel(self, text="⚙ Ustawienia gry", font=F(22, True)).pack(pady=(18, 0))
        ctk.CTkLabel(self, text=f"Instancja: {name}  •  zamknij grę przed zapisem" +
                     ("" if self.file.exists() else "  •  uruchom grę raz, aby powstał options.txt"),
                     text_color=MUTED, wraplength=500).pack()
        pr = ctk.CTkFrame(self, fg_color="transparent")
        pr.pack(pady=10)
        for label in self.PRESETS:
            app.btn(pr, label, lambda l=label: self.preset(l), w=150).pack(side="left", padx=4)
        self.lbls = {}
        for key, label, lo, hi, fmt in (("renderDistance", "Zasięg renderowania", 2, 32, lambda v: f"{v} chunków"),
                                        ("simulationDistance", "Zasięg symulacji", 5, 32, lambda v: f"{v} chunków"),
                                        ("maxFps", "Limit FPS", 10, 260, lambda v: "bez limitu" if v >= 260 else str(v)),
                                        ("fov", "Pole widzenia (FOV)", 30, 110, lambda v: f"{v}°")):
            row = ctk.CTkFrame(self, fg_color="transparent")
            row.pack(fill="x", padx=30, pady=3)
            lb = ctk.CTkLabel(row, text="", anchor="w")
            lb.pack(anchor="w")
            ctk.CTkSlider(row, from_=lo, to=hi, number_of_steps=hi - lo, variable=self.v[key], progress_color=a,
                          button_color=a, button_hover_color=a, command=lambda _v: self.refresh_labels()).pack(fill="x")
            self.lbls[key] = (lb, label, fmt)
        mr = ctk.CTkFrame(self, fg_color="transparent")
        mr.pack(fill="x", padx=30, pady=(8, 2))
        ctk.CTkLabel(mr, text="Skala GUI").pack(side="left")
        gm = ctk.CTkOptionMenu(mr, values=["Auto", "1", "2", "3", "4"], width=90, fg_color=CARD2, button_color=a,
                               command=lambda x: self.v["guiScale"].set(0 if x == "Auto" else int(x)))
        gm.set("Auto" if self.v["guiScale"].get() == 0 else str(self.v["guiScale"].get()))
        gm.pack(side="left", padx=(8, 20))
        ctk.CTkLabel(mr, text="Cząsteczki").pack(side="left")
        self.pm = ctk.CTkOptionMenu(mr, values=["Wszystkie", "Zmniejszone", "Minimalne"], width=130, fg_color=CARD2,
                                    button_color=a, command=lambda x: self.v["particles"].set(["Wszystkie", "Zmniejszone", "Minimalne"].index(x)))
        self.pm.set(["Wszystkie", "Zmniejszone", "Minimalne"][max(0, min(2, self.v["particles"].get()))])
        self.pm.pack(side="left", padx=8)
        for key, text in (("fullscreen", "Pełny ekran"), ("enableVsync", "Synchronizacja pionowa (VSync)"),
                          ("entityShadows", "Cienie jednostek")):
            ctk.CTkSwitch(self, text=text, variable=self.b[key], onvalue=True, offvalue=False,
                          progress_color=a).pack(anchor="w", padx=30, pady=4)
        app.btn(self, "Zapisz ustawienia", self.save, "accent", w=360, h=42, size=14).pack(pady=(14, 6))
        app.btn(self, "Skopiuj te ustawienia do pozostałych instancji", self.sync_all, w=360, h=36).pack(pady=2)
        ctk.CTkLabel(self, text="Kopiowanie przenosi cały options.txt (klawisze, dźwięk, FPS) z wyjątkiem wybranych paczek zasobów.",
                     text_color=MUTED, wraplength=470, font=F(11)).pack(pady=4)
        self.refresh_labels()

    def refresh_labels(self):
        for key, (lb, label, fmt) in self.lbls.items():
            lb.configure(text=f"{label}: {fmt(self.v[key].get())}")

    def preset(self, label):
        for k, val in self.PRESETS[label].items():
            if k in self.v:
                self.v[k].set(val)
            elif k in self.b:
                self.b[k].set(val)
        self.pm.set(["Wszystkie", "Zmniejszone", "Minimalne"][self.v["particles"].get()])
        self.refresh_labels()

    def changes(self):
        ch = {"renderDistance": self.v["renderDistance"].get(), "simulationDistance": self.v["simulationDistance"].get(),
              "maxFps": self.v["maxFps"].get(), "fov": f"{(self.v['fov'].get() - 70) / 40:.3f}",
              "guiScale": self.v["guiScale"].get(), "particles": self.v["particles"].get()}
        for k, var in self.b.items():
            ch[k] = "true" if var.get() else "false"
        return ch

    def save(self, quiet=False):
        text = self.file.read_text(encoding="utf-8", errors="replace") if self.file.exists() else ""
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(update_options(text, self.changes()), encoding="utf-8")
        if not quiet:
            messagebox.showinfo("Ustawienia gry", "Zapisano options.txt.", parent=self)

    def sync_all(self):
        others = [n for n in self.app.cfg["instances"] if n != self.name]
        if not others:
            return messagebox.showinfo("Ustawienia gry", "Nie masz innych instancji.", parent=self)
        if not messagebox.askyesno("Kopiuj ustawienia", f"Nadpisać options.txt w {len(others)} innych instancjach?", parent=self):
            return
        self.save(quiet=True)
        src = self.file.read_text(encoding="utf-8", errors="replace")
        skip = ("resourcePacks", "incompatibleResourcePacks")
        base = "\n".join(l for l in src.splitlines() if l.split(":", 1)[0] not in skip)
        for other in others:
            tf = INST_DIR / other / "options.txt"
            keep = {}
            if tf.exists():
                to = parse_options(tf.read_text(encoding="utf-8", errors="replace"))
                keep = {k: to[k] for k in skip if k in to}
            tf.parent.mkdir(parents=True, exist_ok=True)
            tf.write_text(update_options(base, keep), encoding="utf-8")
        messagebox.showinfo("Kopiuj ustawienia", f"Skopiowano do {len(others)} instancji.", parent=self)


class CompareInstances(ctk.CTkToplevel):
    def __init__(self, app, name):
        super().__init__(app)
        self.app, self.a = app, name
        others = [n for n in app.cfg["instances"] if n != name]
        self.title(f"Porównaj mody — {name}")
        self.geometry("860x600")
        self.configure(fg_color=BG)
        self.transient(app)
        ctk.CTkLabel(self, text=f"⚖ {name}  vs", font=F(20, True)).pack(side="top", pady=(16, 6))
        if not others:
            ctk.CTkLabel(self, text="Potrzebujesz co najmniej dwóch instancji.", text_color=MUTED).pack(pady=40)
            return
        self.menu = ctk.CTkOptionMenu(self, values=others, width=260, fg_color=CARD2, button_color=app.accent,
                                      command=lambda _: self.compare())
        self.menu.pack()
        cols = ctk.CTkFrame(self, fg_color="transparent")
        cols.pack(fill="both", expand=True, padx=16, pady=10)
        self.boxes = []
        for i in range(3):
            f = app.card(cols)
            f.pack(side="left", fill="both", expand=True, padx=4)
            t = ctk.CTkLabel(f, text="", font=F(13, True), text_color=app.accent)
            t.pack(pady=(10, 4))
            tb = ctk.CTkTextbox(f, fg_color=CARD2, font=ctk.CTkFont(family="Consolas", size=11), wrap="none")
            tb.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            self.boxes.append((t, tb))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=(0, 14))
        app.btn(row, "→ Skopiuj brakujące z lewej do prawej", lambda: self.copy(True), w=280).pack(side="left", padx=6)
        app.btn(row, "← Skopiuj brakujące z prawej do lewej", lambda: self.copy(False), w=280).pack(side="left", padx=6)
        self.compare()

    def mods(self, n):
        d = {}
        m = INST_DIR / n / "mods"
        if m.exists():
            for f in sorted(m.glob("*.jar")):
                if "customskinloader" in f.name.lower().replace("-", "").replace("_", ""):
                    continue
                d.setdefault(mod_base(f.name), []).append(f)
        return d

    def compare(self):
        self.b = self.menu.get()
        A, B = self.mods(self.a), self.mods(self.b)
        self.only_a = [k for k in A if k not in B]
        self.only_b = [k for k in B if k not in A]
        both = [k for k in A if k in B]
        self.A, self.B = A, B
        for (t, tb), title, keys in zip(self.boxes, (f"Tylko w „{self.a}”", "W obu", f"Tylko w „{self.b}”"),
                                        (self.only_a, both, self.only_b)):
            t.configure(text=f"{title} ({len(keys)})")
            tb.configure(state="normal")
            tb.delete("1.0", "end")
            tb.insert("end", "\n".join(sorted(keys)))
            tb.configure(state="disabled")

    def copy(self, to_right):
        src_n, dst_n = (self.a, self.b) if to_right else (self.b, self.a)
        keys = self.only_a if to_right else self.only_b
        src = self.A if to_right else self.B
        if not keys:
            return messagebox.showinfo("Porównanie", "Nie ma czego kopiować.", parent=self)
        da, db = self.app.cfg["instances"][src_n], self.app.cfg["instances"][dst_n]
        warn = ""
        if (da["mc"], da["loader"]) != (db["mc"], db["loader"]):
            warn = f"\n\nUWAGA: wersje się różnią ({da['mc']} {da['loader']} → {db['mc']} {db['loader']}). Mody mogą nie działać."
        if not messagebox.askyesno("Kopiuj mody", f"Skopiować {len(keys)} modów z „{src_n}” do „{dst_n}”?{warn}", parent=self):
            return
        dst = INST_DIR / dst_n / "mods"
        dst.mkdir(parents=True, exist_ok=True)
        for k in keys:
            for f in src[k]:
                shutil.copy2(f, dst / f.name)
        self.compare()


class Cleanup(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Sprzątanie dysku")
        self.geometry("560x480")
        self.configure(fg_color=CARD)
        self.transient(app)
        ctk.CTkLabel(self, text="🧹 Sprzątanie dysku", font=F(22, True)).pack(pady=(18, 4))
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=24, pady=8)
        self.scan()

    def scan(self):
        for w in self.body.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.body, text="Skanowanie...", text_color=MUTED).pack(pady=40)

        def job():
            items = self.app.cleanup_scan()
            self.app.ui(self.render, items)
        threading.Thread(target=job, daemon=True).start()

    def render(self, items):
        try:
            for w in self.body.winfo_children():
                w.destroy()
        except Exception:
            return
        self.items, self.checks = items, []
        total = sum(i["size"] for i in items)
        for it in items:
            c = self.app.card(self.body)
            c.pack(fill="x", pady=5)
            var = tk.BooleanVar(value=it["size"] > 0)
            ctk.CTkCheckBox(c, text=f"{it['label']}", variable=var, fg_color=self.app.accent,
                            hover_color=self.app.accent).pack(side="left", padx=16, pady=14)
            ctk.CTkLabel(c, text=fmt_size(it["size"]), text_color=self.app.accent, font=F(13, True)).pack(side="right", padx=16)
            self.checks.append(var)
        ctk.CTkLabel(self.body, text=f"Do odzyskania łącznie: {fmt_size(total)}", text_color=MUTED).pack(pady=(10, 4))
        self.app.btn(self.body, "Wyczyść zaznaczone", self.run, "accent", w=300, h=42, size=14).pack(pady=6)
        ctk.CTkLabel(self.body, text="Światy, mody i skiny nie są ruszane. Usunięte wersje gry pobiorą się ponownie, gdy będą potrzebne.",
                     text_color=MUTED, wraplength=470, font=F(11)).pack()

    def run(self):
        sel = [it for it, v in zip(self.items, self.checks) if v.get()]
        if not sel:
            return
        if not messagebox.askyesno("Sprzątanie", "Usunąć zaznaczone rzeczy?", parent=self):
            return

        def job():
            freed = 0
            for it in sel:
                for pth in it["paths"]:
                    try:
                        if pth.is_dir():
                            shutil.rmtree(pth, ignore_errors=True)
                        else:
                            pth.unlink(missing_ok=True)
                    except Exception:
                        pass
                freed += it["size"]
            self.app.info("Sprzątanie", f"Zwolniono około {fmt_size(freed)}.")
            self.app.ui(self.scan)
        threading.Thread(target=job, daemon=True).start()


# ================================================================ GŁÓWNA APLIKACJA
class App(ctk.CTk):
    NAV = [("play", "▶", "Graj"), ("inst", "▣", "Instancje"), ("mods", "◈", "Dodatki"), ("mr", "✚", "Modrinth"), ("ver", "☰", "Wersje"),
           ("skins", "☺", "Skiny"), ("servers", "⌁", "Serwery"), ("worlds", "◍", "Światy"),
           ("shots", "▤", "Zrzuty ekranu"), ("stats", "▥", "Statystyki"), ("con", "›_", "Konsola"),
           ("set", "⚙", "Ustawienia")]

    def __init__(self, after_game=None, play_name=None):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.cfg = load_cfg()
        self.title(f"{APP_NAME} {APP_VER}")
        self.geometry("1300x840")
        self.minsize(1120, 720)
        self.versions, self.icon_cache, self.log_lines = [], {}, []
        self.proc, self.busy = None, False
        self.mr_type, self.mr_offset, self.mr_total = "mod", 0, 0
        self.skin_sel = None
        self._img_keep = []
        self.max_ram = max(2048, min(32768, total_ram_mb() - 1024)) // 512 * 512
        self.nick_var = tk.StringVar(value=self.cfg["username"])
        self.inst_var = tk.StringVar(value=self.cfg["last_instance"])
        self.ram_var = tk.IntVar(value=min(self.cfg["ram"], self.max_ram))      # RAM wybranej instancji (ekran główny)
        self.gram_var = tk.IntVar(value=min(self.cfg["ram"], self.max_ram))     # domyślny RAM (ustawienia)
        self._loading, self._ready, self.current_page, self._handing = False, False, "play", False
        self.sync_sig, self.mr_btns, self.mr_hits = {}, [], ([], 0)
        self.inst_var.trace_add("write", self.on_inst_change)
        self.ram_var.trace_add("write", self.on_ram_write)
        self.ram_var.trace_add("write", lambda *_: self.upd_ram())
        self.gram_var.trace_add("write", lambda *_: self.upd_ram())
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.mods_items, self.mod_meta = [], {}
        self.hash_cache, self.updates_available = {}, {}
        self.load_last_log()
        self.build()
        threading.Thread(target=self.load_versions, daemon=True).start()
        threading.Thread(target=self.load_news, daemon=True).start()
        if after_game:
            self.after(500, lambda: self.handle_after_game(after_game))
        if play_name:
            if self.cfg.get("on_launch", "close") == "close" and play_name in self.cfg["instances"]:
                self.withdraw()
            self.after(700, lambda: self.auto_play(play_name))
            self.after(7000, self._ensure_visible)
        self.after(4000, self.check_updates_bg)
        self.bind_all("<Control-k>", lambda e: self.open_palette())
        self.bind_all("<Control-K>", lambda e: self.open_palette())

    # ------------------------------------------------ narzędzia
    @property
    def accent(self):
        if self.cfg["accent"] == "Własny" and re.match(r"^#[0-9a-fA-F]{6}$", self.cfg.get("accent_hex", "")):
            return self.cfg["accent_hex"]
        return ACCENTS.get(self.cfg["accent"], "#a855f7")

    def ui(self, fn, *a):
        try:
            self.after(0, lambda: fn(*a))
        except Exception:
            pass

    def keep(self, img):
        """Trzyma referencję do obrazka, żeby Tk nie usunął go, gdy widget nadal go używa."""
        self._img_keep.append(img)
        if len(self._img_keep) > 600:
            del self._img_keep[:200]
        return img

    def save(self):
        self.cfg["username"] = self.nick_var.get().strip() or "Gracz"
        self.cfg["ram"] = int(self.gram_var.get())
        self.cfg["last_instance"] = self.inst_var.get()
        if len(self.cfg["sessions"]) > 3000:
            self.cfg["sessions"] = self.cfg["sessions"][-2000:]
        CFG_FILE.write_text(json.dumps(self.cfg, indent=2, ensure_ascii=False), encoding="utf-8")

    def inst_cur(self):
        return self.cfg["instances"].get(self.inst_var.get())

    def on_ram_write(self, *_):
        if self._loading or not self._ready:
            return
        d = self.inst_cur()
        if d:
            try:
                d["ram"] = int(self.ram_var.get())
            except Exception:
                pass

    def on_close(self):
        try:
            self.save()
        except Exception:
            pass
        self.destroy()

    def count_addons(self, name):
        n = 0
        base = INST_DIR / name
        for folder, exts in (("mods", (".jar", ".jar.disabled")), ("resourcepacks", (".zip",)),
                             ("shaderpacks", (".zip",))):
            b = base / folder
            if not b.exists():
                continue
            for f in b.iterdir():
                low = f.name.lower()
                if "customskinloader" in low.replace("-", "").replace("_", "") or f.name == SKIN_PACK:
                    continue
                if low.endswith(exts) or (f.is_dir() and folder != "mods"):
                    n += 1
        return n

    def sync_ram_widgets(self):
        """Ustawia oba suwaki RAM zgodnie z wartościami i odświeża liczby pod nimi."""
        for sl, var in ((getattr(self, "ram_slider", None), self.ram_var), (getattr(self, "gram_slider", None), self.gram_var)):
            try:
                if sl is not None and sl.winfo_exists():
                    sl.set(var.get())
            except Exception:
                pass
        self.upd_ram()

    def load_inst_fields(self):
        """Wczytuje ustawienia wybranej instancji (RAM, serwer) i odświeża dane na ekranie głównym."""
        d = self.inst_cur()
        self._loading = True
        try:
            if d:
                self.ram_var.set(min(int(d.get("ram") or self.cfg["ram"]), self.max_ram))
            self.sync_ram_widgets()
        finally:
            self._loading = False
        self.upd_ram()
        self.update_play_info()
        self.update_stats_tiles()

    def update_play_info(self):
        try:
            d = self.inst_cur()
            if d:
                self.inst_info.configure(text=f"Minecraft {d['mc']}  •  {d['loader']}  •  RAM {self.ram_var.get() / 1024:.1f} GB")
            else:
                self.inst_info.configure(text="Brak instancji — utwórz ją w zakładce Instancje")
        except Exception:
            pass

    def on_inst_change(self, *_):
        if not self._ready:
            return
        self.cfg["last_instance"] = self.inst_var.get()
        self.load_inst_fields()
        if self.current_page == "mr":
            self.mr_search(True)
        elif self.current_page == "mods":
            self.load_mods_page()

    def err(self, msg):
        self.ui(lambda: messagebox.showerror("Błąd", str(msg)))

    def info(self, title, msg):
        self.ui(lambda: messagebox.showinfo(title, msg))

    def set_status(self, t):
        self.status.configure(text=t)

    def set_progress(self, v):
        v = max(0, min(1, v))
        self.bar.configure(progress_color=self.accent if v > 0.001 else CARD2)  # przy 0 nie rysuj paska
        self.bar.set(v)

    def cb(self):
        st = {"max": 1}

        def set_max(m):
            st["max"] = max(m, 1)
        return {"setStatus": lambda t: self.ui(self.set_status, t), "setMax": set_max,
                "setProgress": lambda p: self.ui(self.set_progress, p / st["max"])}

    def busy_start(self, text):
        self.busy = True
        self.ui(self.set_status, text)
        self.ui(self.set_progress, 0)

    def busy_end(self, text="Gotowe"):
        self.busy = False
        self.ui(self.set_status, text)
        self.ui(self.set_progress, 1 if text == "Gotowe" else 0)

    def log(self, line):
        self.log_lines.append(line)
        if len(self.log_lines) > 6000:
            self.log_lines = self.log_lines[-5000:]
        try:
            self.console.configure(state="normal")
            self.console.insert("end", line + "\n")
            self.console.see("end")
            self.console.configure(state="disabled")
        except Exception:
            pass

    def btn(self, p, text, cmd=None, kind="ghost", w=None, h=36, size=13):
        a = self.accent
        if kind == "accent":
            kw = dict(fg_color=a, hover_color=lighten(a, .18), text_color=contrast(a))
        elif kind == "danger":
            kw = dict(fg_color="#3b161c", hover_color="#7f1d1d", text_color="#fecaca")
        else:
            kw = dict(fg_color=CARD2, hover_color="#2a3550", text_color=TEXT)
        if w:
            kw["width"] = w
        return ctk.CTkButton(p, text=text, command=cmd, height=h, corner_radius=10, font=F(size, kind == "accent"), **kw)

    def card(self, p, **kw):
        return ctk.CTkFrame(p, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER, **kw)

    def header(self, p, title, sub="", right=None):
        top = ctk.CTkFrame(p, fg_color="transparent")
        top.pack(fill="x", padx=32, pady=(26, 10))
        left = ctk.CTkFrame(top, fg_color="transparent")
        left.pack(side="left")
        ctk.CTkLabel(left, text=title, font=F(30, True), anchor="w").pack(anchor="w")
        if sub:
            ctk.CTkLabel(left, text=sub, font=F(13), text_color=MUTED, anchor="w").pack(anchor="w")
        if right:
            rf = ctk.CTkFrame(top, fg_color="transparent")
            rf.pack(side="right")
            for text, fn, kind in right:
                self.btn(rf, text, fn, kind, h=38).pack(side="left", padx=4)

    def popup(self, widget, items):
        m = tk.Menu(self, tearoff=0, bg=CARD2, fg=TEXT, activebackground=self.accent,
                    activeforeground=contrast(self.accent), bd=0, font=("Segoe UI", 10))
        for label, fn in items:
            if label == "-":
                m.add_separator()
            else:
                m.add_command(label=label, command=fn)
        m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    # ------------------------------------------------ budowa UI
    def build(self):
        self._ready = False
        for w in self.winfo_children():
            w.destroy()
        self.configure(fg_color=BG)
        a = self.accent
        self.inst_menus, self.avatars, self.nav, self.nav_ind, self.pages = [], [], {}, {}, {}
        side = ctk.CTkFrame(self, width=244, fg_color=SIDE, corner_radius=0)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = ctk.CTkFrame(side, fg_color="transparent")
        logo.pack(fill="x", padx=20, pady=(24, 18))
        ctk.CTkLabel(logo, text="D", width=42, height=42, corner_radius=12, fg_color=a, text_color=contrast(a),
                     font=F(24, True)).pack(side="left")
        tf = ctk.CTkFrame(logo, fg_color="transparent")
        tf.pack(side="left", padx=12)
        ctk.CTkLabel(tf, text="DARK CLIENT", font=F(17, True)).pack(anchor="w")
        ctk.CTkLabel(tf, text=f"v{APP_VER} • Ctrl+K: szukaj", font=F(11), text_color=MUTED).pack(anchor="w")

        prof = ctk.CTkFrame(side, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        prof.pack(side="bottom", fill="x", padx=14, pady=14)
        av = ctk.CTkLabel(prof, text="⛏", width=44, height=44, fg_color=CARD2, corner_radius=10, font=F(20))
        av.pack(side="left", padx=10, pady=10)
        self.avatars.append((av, 44))
        pf = ctk.CTkFrame(prof, fg_color="transparent")
        pf.pack(side="left")
        self.side_nick = ctk.CTkLabel(pf, text=self.nick_var.get(), font=F(14, True), anchor="w")
        self.side_nick.pack(anchor="w")
        ctk.CTkLabel(pf, text="● Tryb offline", font=F(11), text_color=a, anchor="w").pack(anchor="w")

        for key, icon, label in self.NAV:
            row = ctk.CTkFrame(side, fg_color="transparent", height=40)
            row.pack(fill="x", padx=10, pady=1)
            row.pack_propagate(False)
            ind = ctk.CTkFrame(row, width=4, height=24, corner_radius=2, fg_color="transparent")
            ind.pack(side="left", padx=(0, 4))
            b = ctk.CTkButton(row, text=f"  {icon}   {label}", anchor="w", height=38, corner_radius=10, font=F(14, True),
                              fg_color="transparent", hover_color=CARD2, text_color=TEXT,
                              command=lambda k=key: self.show(k))
            b.pack(side="left", fill="x", expand=True)
            self.nav[key], self.nav_ind[key] = b, ind

        right = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        right.pack(side="right", fill="both", expand=True)
        bottom = ctk.CTkFrame(right, height=44, fg_color=SIDE, corner_radius=0)
        bottom.pack(side="bottom", fill="x")
        self.status = ctk.CTkLabel(bottom, text="Gotowy", text_color=MUTED, font=F(12))
        self.status.pack(side="left", padx=18)
        self.bar = ctk.CTkProgressBar(bottom, width=320, height=8, progress_color=CARD2, fg_color=CARD2)
        self.bar.pack(side="right", padx=18, pady=14)
        self.bar.set(0)
        self.content = ctk.CTkFrame(right, fg_color=BG, corner_radius=0)
        self.content.pack(fill="both", expand=True)

        for key, fn in [("play", self.page_play), ("inst", self.page_inst), ("mods", self.page_mods), ("mr", self.page_mr),
                        ("ver", self.page_ver), ("skins", self.page_skins), ("servers", self.page_servers),
                        ("worlds", self.page_worlds), ("shots", self.page_shots), ("stats", self.page_stats),
                        ("con", self.page_con), ("set", self.page_set)]:
            fr = ctk.CTkFrame(self.content, fg_color=BG, corner_radius=0)
            self.pages[key] = fr
            fn(fr)
        self.refresh_instances()
        self.refresh_tree()
        self.refresh_avatar()
        for line in self.log_lines:
            self.console.configure(state="normal")
            self.console.insert("end", line + "\n")
            self.console.configure(state="disabled")
        self.show("play")
        self._ready = True
        self.load_inst_fields()
        self.render_update_banner()

    def show(self, key):
        self.current_page = key
        for k, f in self.pages.items():
            f.pack_forget()
            self.nav[k].configure(fg_color="transparent", text_color=TEXT)
            self.nav_ind[k].configure(fg_color="transparent")
        self.pages[key].pack(fill="both", expand=True)
        self.nav[key].configure(fg_color=CARD2, text_color=self.accent)
        self.nav_ind[key].configure(fg_color=self.accent)
        if key == "mr":
            self.after(100, self.mr_after_show)
        elif key == "stats":
            self.load_stats()
        elif key == "mods":
            self.load_mods_page()
        elif key == "worlds":
            self.refresh_worlds()
        elif key == "shots":
            self.refresh_shots()
        elif key == "servers":
            self.refresh_servers()
        elif key == "skins":
            self.refresh_skin_grid()

    # ------------------------------------------------ avatar / skin
    def current_skin_path(self, nick=None):
        nick = nick or self.nick_var.get().strip()
        s = self.cfg["skin_map"].get(nick)
        p = SKINS_DIR / f"{s}.png" if s else None
        return p if p and p.exists() else None

    def refresh_avatar(self):
        nick = self.nick_var.get().strip() or "Gracz"
        try:
            self.side_nick.configure(text=nick)
        except Exception:
            pass
        sp = self.current_skin_path(nick)
        if sp:
            try:
                head = render_head(Image.open(sp).convert("RGBA"), 10)
                for lbl, size in self.avatars:
                    lbl.configure(image=self.keep(ctk.CTkImage(head, size=(size, size))), text="")
                return
            except Exception:
                pass
        threading.Thread(target=self._avatar_net, args=(nick,), daemon=True).start()

    def _avatar_net(self, nick):
        try:
            r = requests.get(f"https://minotar.net/helm/{nick}/96.png", timeout=8)
            img = Image.open(io.BytesIO(r.content)).convert("RGBA")

            def apply():
                for lbl, size in self.avatars:
                    try:
                        lbl.configure(image=self.keep(ctk.CTkImage(img, size=(size, size))), text="")
                    except Exception:
                        pass
            self.ui(apply)
        except Exception:
            pass

    # ------------------------------------------------ strona: GRAJ
    def page_play(self, p):
        a = self.accent
        sc = ctk.CTkScrollableFrame(p, fg_color=BG)
        sc.pack(fill="both", expand=True)
        banner = tk.Canvas(sc, height=170, bg=BG, highlightthickness=0)
        banner.pack(fill="x", padx=32, pady=(26, 0))
        self._banner_img = ImageTk.PhotoImage(make_banner(1800, 170, a))
        banner.create_image(0, 0, anchor="nw", image=self._banner_img)
        banner.create_text(34, 62, anchor="w", text="DARK CLIENT", fill="white", font=("Segoe UI", 38, "bold"))
        banner.create_text(36, 112, anchor="w", text="Wybierz instancję, kliknij GRAJ i do dzieła.", fill="#c9d3e3",
                           font=("Segoe UI", 13))

        self.upd_holder = ctk.CTkFrame(sc, fg_color="transparent", height=0)   # pokazywana tylko gdy są aktualizacje
        hero = self.card(sc)
        self.hero_frame = hero
        hero.pack(fill="x", padx=32, pady=(14, 8))
        left = ctk.CTkFrame(hero, fg_color="transparent")
        left.pack(side="left", padx=26, pady=24)
        head = ctk.CTkLabel(left, text="⛏", font=F(44), width=104, height=104, fg_color=CARD2, corner_radius=16)
        head.pack()
        self.avatars.append((head, 104))
        mid = ctk.CTkFrame(hero, fg_color="transparent")
        mid.pack(side="left", fill="x", expand=True, pady=22)
        ctk.CTkLabel(mid, text="Nick", text_color=MUTED, anchor="w").pack(fill="x")
        ne = ctk.CTkEntry(mid, textvariable=self.nick_var, height=38, fg_color=CARD2, border_width=0)
        ne.pack(fill="x", pady=(0, 8), padx=(0, 24))
        ne.bind("<FocusOut>", lambda e: self.refresh_avatar())
        ctk.CTkLabel(mid, text="Instancja", text_color=MUTED, anchor="w").pack(fill="x")
        m = ctk.CTkOptionMenu(mid, variable=self.inst_var, values=["—"], height=38, fg_color=CARD2,
                              button_color=a, button_hover_color=lighten(a, .15))
        m.pack(fill="x", pady=(0, 8), padx=(0, 24))
        self.inst_menus.append(m)
        self.inst_info = ctk.CTkLabel(mid, text="", text_color=a, font=F(12), anchor="w")
        self.inst_info.pack(fill="x", pady=(0, 8))
        self.btn(hero, "▶  GRAJ", self.play, "accent", w=230, h=104, size=28).pack(side="right", padx=26)

        row = ctk.CTkFrame(sc, fg_color="transparent")
        row.pack(fill="x", padx=32, pady=10)
        self.stat_labels = []
        for t in ("Czas gry (ta instancja)", "Sesje", "Ostatnio grano", "Dodatki"):
            c = self.card(row)
            c.pack(side="left", fill="x", expand=True, padx=(0, 10))
            v = ctk.CTkLabel(c, text="0", font=F(26, True), text_color=a)
            v.pack(pady=(14, 0))
            ctk.CTkLabel(c, text=t, text_color=MUTED).pack(pady=(0, 12))
            self.stat_labels.append(v)

        ram = self.card(sc)
        ram.pack(fill="x", padx=32, pady=4)
        self.ram_lbl = ctk.CTkLabel(ram, text="", font=F(14, True), width=190, anchor="w")
        self.ram_lbl.pack(side="left", padx=20, pady=16)
        self.btn(ram, "⚡ Auto", self.auto_ram, w=84, h=32).pack(side="right", padx=(0, 16))
        self.ram_slider = ctk.CTkSlider(ram, from_=1024, to=self.max_ram, number_of_steps=max(1, (self.max_ram - 1024) // 512),
                                        variable=self.ram_var, progress_color=a, button_color=a, button_hover_color=a,
                                        command=lambda v: self.upd_ram())
        self.ram_slider.pack(side="left", fill="x", expand=True, padx=(0, 24))
        self.upd_ram()

        ctk.CTkLabel(sc, text="Nowości z Minecrafta", font=F(18, True), anchor="w").pack(fill="x", padx=34, pady=(18, 6))
        self.news_box = self.card(sc)
        self.news_box.pack(fill="x", padx=32, pady=(0, 6))
        ctk.CTkLabel(self.news_box, text="Ładowanie...", text_color=MUTED).pack(pady=18)
        ctk.CTkLabel(sc, text="Tryb offline — tryb wieloosobowy działa na serwerach z wyłączonym online-mode oraz w sieci LAN.",
                     text_color=MUTED, font=F(12)).pack(pady=(8, 20))

    def upd_ram(self):
        for lbl, var, pre in ((getattr(self, "ram_lbl", None), self.ram_var, "RAM tej instancji"),
                              (getattr(self, "ram_lbl2", None), self.gram_var, "Domyślna pamięć RAM")):
            try:
                if lbl is not None:
                    lbl.configure(text=f"{pre}: {var.get() / 1024:.1f} GB")
            except Exception:
                pass
        self.update_play_info()

    def load_news(self):
        try:
            data = requests.get("https://launchercontent.mojang.com/v2/javaPatchNotes.json",
                                headers=HEADERS, timeout=10).json()
            self.ui(self.render_news, data.get("entries", [])[:5])
        except Exception:
            self.ui(self.render_news, [])

    def render_news(self, entries):
        try:
            for w in self.news_box.winfo_children():
                w.destroy()
        except Exception:
            return
        self._news = entries
        if not entries:
            ctk.CTkLabel(self.news_box, text="Nie udało się pobrać nowości (brak internetu?).", text_color=MUTED).pack(pady=18)
        for e in entries:
            r = ctk.CTkFrame(self.news_box, fg_color="transparent")
            r.pack(fill="x", padx=16, pady=6)
            ctk.CTkLabel(r, text=str(e.get("type", "")).upper()[:8], width=80, fg_color=CARD2, corner_radius=8,
                         text_color=self.accent, font=F(11, True)).pack(side="left")
            ctk.CTkLabel(r, text=f"  {e.get('title', '')}", font=F(14, True), anchor="w").pack(side="left")
            ctk.CTkLabel(r, text=f"  {e.get('version', '')}  •  {str(e.get('date', ''))[:10]}", text_color=MUTED).pack(side="left")
            ver = str(e.get("version", ""))
            self.btn(r, "Wiki ↗", lambda v=ver: webbrowser.open(f"https://minecraft.wiki/w/Java_Edition_{v}"), w=70, h=28).pack(side="right")

    def update_stats_tiles(self):
        """Kafelki na ekranie głównym dotyczą WYBRANEJ instancji."""
        name = self.inst_var.get()
        if name in self.cfg["instances"]:
            sess = [x for x in self.cfg["sessions"] if len(x) > 2 and x[2] == name]
            last = "—"
            if sess:
                try:
                    last = datetime.fromisoformat(sess[-1][0]).strftime("%d.%m.%Y")
                except Exception:
                    pass
            vals = [fmt_dur(self.cfg["playtime"].get(name, 0)), str(len(sess)), last, str(self.count_addons(name))]
        else:
            vals = ["—"] * 4
        for lbl, v in zip(getattr(self, "stat_labels", []), vals):
            try:
                lbl.configure(text=v)
            except Exception:
                pass

    # ------------------------------------------------ strona: INSTANCJE
    def page_inst(self, p):
        self.header(p, "Instancje", "Każda instancja ma osobne mody, światy i ustawienia.",
                    right=[("⇪ Z kodu", self.import_code, "ghost"), ("⇪ Importuj .zip", self.import_inst, "ghost"), ("＋ Nowa instancja", lambda: NewInstance(self), "accent")])
        self.inst_scroll = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.inst_scroll.pack(fill="both", expand=True, padx=22, pady=(0, 10))

    def refresh_instances(self):
        names = list(self.cfg["instances"]) or ["—"]
        for m in self.inst_menus:
            try:
                m.configure(values=names)
            except Exception:
                pass
        if self.inst_var.get() not in names:
            self.inst_var.set(names[0])
        for w in self.inst_scroll.winfo_children():
            w.destroy()
        if not self.cfg["instances"]:
            ctk.CTkLabel(self.inst_scroll, text="Nie masz jeszcze instancji.\nKliknij „Nowa instancja”, żeby zacząć!",
                         font=F(15), text_color=MUTED).pack(pady=60)
        for name, d in self.cfg["instances"].items():
            c = self.card(self.inst_scroll)
            c.pack(fill="x", pady=6, padx=8)
            col = name_color(name)
            ctk.CTkLabel(c, text=name[:1].upper(), width=56, height=56, corner_radius=14, fg_color=col,
                         text_color="#0b0f17", font=F(26, True)).pack(side="left", padx=16, pady=14)
            info = ctk.CTkFrame(c, fg_color="transparent")
            info.pack(side="left", pady=12)
            ctk.CTkLabel(info, text=name, font=F(18, True), anchor="w").pack(anchor="w")
            pt = self.cfg["playtime"].get(name, 0)
            ctk.CTkLabel(info, text=f"Minecraft {d['mc']}  •  {d['loader']}  •  {fmt_dur(pt)} gry",
                         text_color=MUTED).pack(anchor="w")
            if d.get("note"):
                ctk.CTkLabel(info, text=f"✎ {d['note']}", text_color=self.accent, font=F(12)).pack(anchor="w")
            btns = ctk.CTkFrame(c, fg_color="transparent")
            btns.pack(side="right", padx=14)
            self.btn(btns, "▶ Graj", lambda n=name: self.play(n), "accent", w=84).pack(side="left", padx=3)
            self.btn(btns, "Mody", lambda n=name: ModsWindow(self, n), w=64).pack(side="left", padx=3)
            self.btn(btns, "Folder", lambda n=name: open_folder(INST_DIR / n), w=64).pack(side="left", padx=3)
            more = self.btn(btns, "Więcej ▾", None, w=84)
            more.configure(command=lambda b=more, n=name: self.popup(b, [
                ("Edytuj ustawienia", lambda: EditInstance(self, n)),
                ("Duplikuj", lambda: self.duplicate_inst(n)),
                ("Kopiuj kod instancji (udostępnianie)", lambda: self.export_code(n)),
                ("Utwórz skrót na pulpicie", lambda: self.make_shortcut(n)),
                ("Punkty przywracania...", lambda: Snapshots(self, n)),
                ("Ustawienia gry (FPS, zasięg, FOV)...", lambda: GameOptions(self, n)),
                ("Porównaj mody z inną instancją...", lambda: CompareInstances(self, n)),
                ("Znajdź winowajcę (mod powodujący crash)", lambda: ModBisect(self, n)),
                ("Eksportuj do .zip", lambda: self.export_inst(n)),
                ("Backup wszystkich światów", lambda: self.backup_all(n)),
                ("Napraw / zainstaluj ponownie", lambda: self.repair(n)),
                ("-", None),
                ("Usuń instancję", lambda: self.delete_inst(n))]))
            more.pack(side="left", padx=3)
        if hasattr(self, "stat_labels"):
            try:
                self.update_stats_tiles()
            except Exception:
                pass
        self.save()

    def create_instance(self, name, mc, loader):
        if self.busy:
            return messagebox.showinfo("Chwila", "Trwa inna operacja.")

        def job():
            try:
                self.busy_start(f"Instalowanie {mc} ({loader})...")
                vid = install_version(mc, loader, self.cb())
                idir = INST_DIR / name
                for sub in ("mods", "saves", "resourcepacks", "shaderpacks"):
                    (idir / sub).mkdir(parents=True, exist_ok=True)
                self.cfg["instances"][name] = {"version_id": vid, "mc": mc, "loader": loader}
                self.ui(self.refresh_instances)
                self.ui(self.refresh_tree)
                self.busy_end("Gotowe")
            except Exception as e:
                self.busy_end("Błąd instalacji")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def repair(self, name):
        d = self.cfg["instances"][name]
        if self.busy:
            return

        def job():
            try:
                self.busy_start(f"Naprawa {name}...")
                if d["loader"] != "modpack":
                    d["version_id"] = install_version(d["mc"], d["loader"], self.cb())
                self.ui(self.save)
                self.busy_end("Gotowe")
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def delete_inst(self, name):
        if messagebox.askyesno("Usuń instancję", f"Na pewno usunąć „{name}” razem ze światami i modami?"):
            shutil.rmtree(INST_DIR / name, ignore_errors=True)
            self.cfg["instances"].pop(name, None)
            self.refresh_instances()

    def duplicate_inst(self, name):
        new, i = f"{name} (kopia)", 2
        while new in self.cfg["instances"]:
            new, i = f"{name} (kopia {i})", i + 1

        def job():
            try:
                self.busy_start("Kopiowanie instancji...")
                shutil.copytree(INST_DIR / name, INST_DIR / new)
                self.cfg["instances"][new] = dict(self.cfg["instances"][name])
                self.ui(self.refresh_instances)
                self.busy_end("Gotowe")
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def export_inst(self, name):
        f = filedialog.asksaveasfilename(defaultextension=".zip", initialfile=f"{name}.zip")
        if not f:
            return

        def job():
            try:
                self.busy_start("Eksportowanie instancji...")
                d = self.cfg["instances"][name]
                root = INST_DIR / name
                with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
                    z.writestr("dark_instance.json", json.dumps({"mc": d["mc"], "loader": d["loader"],
                                                                 "version_id": d["version_id"], "note": d.get("note", "")}))
                    for fp in root.rglob("*"):
                        if fp.is_file():
                            z.write(fp, fp.relative_to(root).as_posix())
                self.busy_end("Gotowe")
                self.info("Eksport", f"Zapisano:\n{f}")
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def import_inst(self):
        f = filedialog.askopenfilename(filetypes=[("Instancja Dark Client", "*.zip")])
        if not f or self.busy:
            return

        def job():
            try:
                self.busy_start("Importowanie instancji...")
                with zipfile.ZipFile(f) as z:
                    if "dark_instance.json" not in z.namelist():
                        raise RuntimeError("To nie jest eksport instancji z Dark Client (brak dark_instance.json).")
                    meta = json.loads(z.read("dark_instance.json"))
                    base = re.sub(r"[^\w .\-]", "", Path(f).stem)[:36] or "Import"
                    name, i = base, 2
                    while name in self.cfg["instances"]:
                        name, i = f"{base} {i}", i + 1
                    z.extractall(INST_DIR / name)
                (INST_DIR / name / "dark_instance.json").unlink(missing_ok=True)
                if meta["loader"] == "modpack":
                    vid = meta["version_id"]
                else:
                    vid = install_version(meta["mc"], meta["loader"], self.cb())
                self.cfg["instances"][name] = {"version_id": vid, "mc": meta["mc"], "loader": meta["loader"],
                                               "note": meta.get("note", "")}
                self.ui(self.refresh_instances)
                self.busy_end("Gotowe")
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def backup_all(self, name):
        saves = INST_DIR / name / "saves"
        if not saves.exists() or not any(saves.iterdir()):
            return messagebox.showinfo("Backup", "Ta instancja nie ma jeszcze światów.")

        def job():
            self.busy_start("Tworzenie kopii zapasowej...")
            out = shutil.make_archive(str(BACKUP_DIR / f"{name}__WSZYSTKIE__{datetime.now():%Y%m%d-%H%M%S}"), "zip", str(saves))
            self.busy_end("Gotowe")
            self.info("Backup", f"Zapisano:\n{out}")
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------ mody: aktualizacja
    def _do_update_mods(self, name):
        """Aktualizuje mody jednej instancji przez Modrinth. Zwraca liczbę zaktualizowanych."""
        d = self.cfg["instances"][name]
        mods = INST_DIR / name / "mods"
        files = list(mods.glob("*.jar"))
        if not files:
            return 0
        hashes = {hashlib.sha1(f.read_bytes()).hexdigest(): f for f in files}
        loader = self.inst_loader(d)
        loaders = [loader] if loader in MOD_LOADERS else list(MOD_LOADERS)
        r = requests.post(MR_API + "/version_files/update", headers=HEADERS, timeout=40,
                          json={"hashes": list(hashes), "algorithm": "sha1", "loaders": loaders,
                                "game_versions": [d["mc"]]})
        r.raise_for_status()
        ups = []
        for h, ver in r.json().items():
            old = hashes.get(h)
            nf = next((x for x in ver["files"] if x.get("primary")), ver["files"][0])
            if old and nf["hashes"].get("sha1") != h:
                ups.append((old, ver, nf))
        if not ups:
            return 0
        self.ui(self.set_status, "Tworzę punkt przywracania...")
        self.snap_create(name, "przed aktualizacja modow")
        n = 0
        for old, ver, nf in ups:
            self.ui(self.set_status, f"Aktualizuję {nf['filename']}...")
            download(nf["url"], mods / nf["filename"], lambda x: self.ui(self.set_progress, x))
            old.unlink(missing_ok=True)
            self.record_install(name, ver["project_id"], "mod", nf["filename"])
            n += 1
        if n:
            self.ui(self.save)
        return n

    def update_mods(self, name, done=None):
        if not list((INST_DIR / name / "mods").glob("*.jar")):
            return messagebox.showinfo("Aktualizacja", "Brak modów do aktualizacji.")
        if self.busy:
            return

        def job():
            try:
                self.busy_start(f"Szukam aktualizacji modów ({name})...")
                n = self._do_update_mods(name)
                self.busy_end("Gotowe")
                self.info("Aktualizacja modów", f"Zaktualizowano modów: {n}" if n else "Wszystkie mody są aktualne.")
                if done:
                    self.ui(done)
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def update_all_mods(self):
        if self.busy:
            return messagebox.showinfo("Chwila", "Trwa inna operacja.")

        def job():
            try:
                self.busy_start("Szukam aktualizacji modów we wszystkich instancjach...")
                total = 0
                for name in list(self.cfg["instances"]):
                    total += self._do_update_mods(name)
                self.busy_end("Gotowe")
                self.info("Aktualizacja modów", f"Zaktualizowano modów: {total}" if total else "Wszystkie mody są aktualne.")
                self.ui(self.load_mods_page)
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------ strona: DODATKI (mody, paczki zasobów, shadery instancji)
    ADDON_KINDS = {"Wszystko": "all", "Mody": "mod", "Paczki zasobów": "resourcepack", "Shadery": "shader"}
    KIND_ICON = {"mod": "🧩", "resourcepack": "🎨", "shader": "✨"}
    KIND_TITLE = {"mod": "Mody", "resourcepack": "Paczki zasobów", "shader": "Shadery"}

    def page_mods(self, p):
        a = self.accent
        self.header(p, "Dodatki", "Mody, paczki zasobów i shadery wybranej instancji.",
                    right=[("⟳ Odśwież", self.load_mods_page, "ghost"),
                           ("⬆ Aktualizuj mody", self.update_current_mods, "accent")])
        bar = ctk.CTkFrame(p, fg_color="transparent")
        bar.pack(fill="x", padx=32)
        self.mods_search = ctk.CTkEntry(bar, placeholder_text="Szukaj...", height=38, fg_color=CARD,
                                        border_width=1, border_color=BORDER)
        self.mods_search.pack(side="left", fill="x", expand=True)
        self.mods_search.bind("<KeyRelease>", lambda e: self.render_mods())
        self.addon_seg = ctk.CTkSegmentedButton(bar, values=list(self.ADDON_KINDS), selected_color=a,
                                                selected_hover_color=lighten(a, .15), unselected_color=CARD2,
                                                fg_color=CARD2, text_color=TEXT, command=lambda _: self.render_mods())
        self.addon_seg.set("Wszystko")
        self.addon_seg.pack(side="left", padx=8)
        m = ctk.CTkOptionMenu(bar, variable=self.inst_var, values=["—"], width=190, height=38, fg_color=CARD2,
                              button_color=a)
        m.pack(side="left")
        self.inst_menus.append(m)
        self.mods_count = ctk.CTkLabel(p, text="", text_color=MUTED, anchor="w")
        self.mods_count.pack(fill="x", padx=36, pady=(8, 0))
        self.mods_scroll = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.mods_scroll.pack(fill="both", expand=True, padx=22, pady=(0, 10))

    def update_current_mods(self):
        n = self.inst_var.get()
        if n in self.cfg["instances"]:
            self.update_mods(n, self.load_mods_page)

    def load_mods_page(self):
        name = self.inst_var.get()
        if name not in self.cfg["instances"]:
            self.mods_items = []
            return self.render_mods()

        def job():
            items = []
            for folder, kind in (("mods", "mod"), ("resourcepacks", "resourcepack"),
                                 ("texturepacks", "resourcepack"), ("shaderpacks", "shader")):
                base = INST_DIR / name / folder
                if not base.exists():
                    continue
                for f in sorted(base.iterdir(), key=lambda x: x.name.lower()):
                    low = f.name.lower()
                    if kind == "mod" and not low.endswith((".jar", ".jar.disabled")):
                        continue
                    if kind != "mod" and not (f.is_dir() or low.endswith(".zip")):
                        continue
                    if "customskinloader" in low.replace("-", "").replace("_", "") or f.name == SKIN_PACK:
                        continue  # dodatki od skinów są ukryte
                    st = f.stat()
                    size = dir_size(f) if f.is_dir() else st.st_size
                    items.append({"inst": name, "kind": kind, "file": f, "size": size,
                                  "enabled": not low.endswith(".disabled"),
                                  "key": (str(f), st.st_mtime, size), "meta": None})
            for it in items:
                it["meta"] = self.mod_meta.get(it["key"])
            if name != self.inst_var.get():
                return
            self.mods_items = items
            self.ui(self.render_mods)
            todo = [it for it in items if it["meta"] is None and it["file"].is_file()]
            if not todo:
                return
            try:  # nazwy i ikony z Modrinth
                hashes = {}
                for it in todo:
                    hashes.setdefault(hashlib.sha1(it["file"].read_bytes()).hexdigest(), []).append(it)
                vers, hl = {}, list(hashes)
                for i in range(0, len(hl), 200):
                    r = requests.post(MR_API + "/version_files", headers=HEADERS, timeout=30,
                                      json={"hashes": hl[i:i + 200], "algorithm": "sha1"})
                    if r.ok:
                        vers.update(r.json())
                pids = sorted({v["project_id"] for v in vers.values()})
                projs = {}
                for i in range(0, len(pids), 100):
                    r = requests.get(MR_API + "/projects", headers=HEADERS, timeout=30,
                                     params={"ids": json.dumps(pids[i:i + 100])})
                    if r.ok:
                        projs.update({x["id"]: x for x in r.json()})
                for h, its in hashes.items():
                    v = vers.get(h)
                    pr = projs.get(v["project_id"]) if v else None
                    meta = ({"title": pr["title"], "ver": v.get("version_number", ""), "icon": pr.get("icon_url"),
                             "slug": pr.get("slug"), "ptype": pr.get("project_type", "mod")} if pr else {"title": None})
                    for it in its:
                        it["meta"] = meta
                        self.mod_meta[it["key"]] = meta
                items = [it for it in items if (it["meta"] or {}).get("slug") != CSL_SLUG]
                if name == self.inst_var.get():
                    self.mods_items = items
                    self.ui(self.render_mods)
            except Exception as e:
                self.ui(self.log, f"[dodatki] nie pobrano nazw z Modrinth: {e}")
        threading.Thread(target=job, daemon=True).start()

    def render_mods(self):
        sc = self.mods_scroll
        for w in sc.winfo_children():
            w.destroy()
        q = self.mods_search.get().strip().lower()
        kind = self.ADDON_KINDS[self.addon_seg.get()]
        allit = self.mods_items
        shown = []
        for it in allit:
            if kind != "all" and it["kind"] != kind:
                continue
            title = (it["meta"] or {}).get("title") or it["file"].name
            if q and q not in title.lower() and q not in it["file"].name.lower():
                continue
            shown.append(it)
        cnt = {k: sum(1 for i in allit if i["kind"] == k) for k in self.KIND_TITLE}
        off = sum(1 for i in allit if not i["enabled"])
        self.mods_count.configure(text=f"Instancja: {self.inst_var.get()}  •  Mody: {cnt['mod']}  •  Paczki zasobów: "
                                       f"{cnt['resourcepack']}  •  Shadery: {cnt['shader']}  •  wyłączone: {off}")
        if not shown:
            ctk.CTkLabel(sc, text="Nic tu nie ma. Zainstaluj mody, paczki zasobów lub shadery z zakładki Modrinth!",
                         text_color=MUTED).pack(pady=50)
            return
        icons, last = [], None
        for it in shown:
            if it["kind"] != last:
                last = it["kind"]
                h = ctk.CTkFrame(sc, fg_color="transparent")
                h.pack(fill="x", padx=8, pady=(14, 2))
                ctk.CTkLabel(h, text=self.KIND_TITLE[last], font=F(16, True), text_color=self.accent).pack(side="left")
                ctk.CTkLabel(h, text=f"   {sum(1 for x in shown if x['kind'] == last)}", text_color=MUTED).pack(side="left")
                self.btn(h, "Folder", lambda k=last: open_folder(INST_DIR / self.inst_var.get() /
                                                                   {"mod": "mods", "resourcepack": "resourcepacks",
                                                                    "shader": "shaderpacks"}[k]), w=64, h=28).pack(side="right")
            meta = it["meta"] or {}
            c = self.card(sc)
            c.pack(fill="x", pady=3, padx=6)
            ic = ctk.CTkLabel(c, text=self.KIND_ICON[it["kind"]], width=44, height=44, fg_color=CARD2,
                              corner_radius=10, font=F(18))
            ic.pack(side="left", padx=12, pady=8)
            if meta.get("icon"):
                icons.append((meta["icon"], ic))
            mid = ctk.CTkFrame(c, fg_color="transparent")
            mid.pack(side="left", pady=6)
            ctk.CTkLabel(mid, text=meta.get("title") or it["file"].name.replace(".disabled", ""), font=F(14, True),
                         anchor="w", text_color=TEXT if it["enabled"] else MUTED).pack(anchor="w")
            sub = it["file"].name.replace(".disabled", "")
            if meta.get("ver"):
                sub = f"{meta['ver']}  •  {sub}"
            ctk.CTkLabel(mid, text=f"{sub}  •  {fmt_size(it['size'])}", text_color=MUTED, font=F(11),
                         anchor="w").pack(anchor="w")
            self.btn(c, "Usuń", lambda it=it: self.mod_remove(it), "danger", w=60, h=30).pack(side="right", padx=10)
            if meta.get("slug"):
                self.btn(c, "↗", lambda m=meta: webbrowser.open(f"https://modrinth.com/{m.get('ptype', 'mod')}/{m['slug']}"),
                         w=36, h=30).pack(side="right")
            if it["kind"] == "mod":
                sw = ctk.CTkSwitch(c, text="", width=46, progress_color=self.accent, command=lambda it=it: self.mod_toggle(it))
                if it["enabled"]:
                    sw.select()
                sw.pack(side="right", padx=8)
        if icons:
            threading.Thread(target=self._load_mod_icons, args=(icons,), daemon=True).start()

    def _load_mod_icons(self, icons):
        for url, label in icons:
            try:
                key = (url, "s")
                if key not in self.icon_cache:
                    r = requests.get(url, timeout=10, headers=HEADERS)
                    self.icon_cache[key] = ctk.CTkImage(Image.open(io.BytesIO(r.content)).convert("RGBA"), size=(44, 44))
                img = self.keep(self.icon_cache[key])
                self.ui(lambda l=label, i=img: l.configure(image=i, text=""))
            except Exception:
                pass

    def mod_toggle(self, it):
        f = it["file"]
        try:
            f.rename(f.with_name(f.name[:-9]) if f.name.endswith(".disabled") else f.with_name(f.name + ".disabled"))
        except Exception as e:
            messagebox.showerror("Dodatki", str(e))
        self.load_mods_page()

    def mod_remove(self, it):
        if messagebox.askyesno("Usuń", f"Usunąć {it['file'].name.replace('.disabled', '')} z „{it['inst']}”?"):
            f = it["file"]
            if f.is_dir():
                shutil.rmtree(f, ignore_errors=True)
            else:
                f.unlink(missing_ok=True)
            self.load_mods_page()
            self.update_stats_tiles()

    # ------------------------------------------------ strona: MODRINTH
    def page_mr(self, p):
        a = self.accent
        self.header(p, "Modrinth", "Mody, paczki modów, zasoby i shadery — jednym kliknięciem.")
        bar = ctk.CTkFrame(p, fg_color="transparent")
        bar.pack(fill="x", padx=32)
        self.mr_q = ctk.CTkEntry(bar, placeholder_text="Szukaj (np. Sodium, Create, Iris)...", height=40, fg_color=CARD,
                                 border_width=1, border_color=BORDER)
        self.mr_q.pack(side="left", fill="x", expand=True)
        self.mr_q.bind("<Return>", lambda e: self.mr_search(True))
        self.btn(bar, "Szukaj", lambda: self.mr_search(True), "accent", w=90, h=40).pack(side="left", padx=(8, 0))
        bar2 = ctk.CTkFrame(p, fg_color="transparent")
        bar2.pack(fill="x", padx=32, pady=10)
        self.mr_seg = ctk.CTkSegmentedButton(bar2, values=list(MR_TYPES), selected_color=a,
                                             selected_hover_color=lighten(a, .15), unselected_color=CARD2,
                                             fg_color=CARD2, text_color=TEXT, command=self.mr_set_type)
        self.mr_seg.set("Mody")
        self.mr_seg.pack(side="left")
        self.mr_sort = ctk.CTkOptionMenu(bar2, values=list(MR_SORT), width=170, fg_color=CARD2, button_color=a,
                                         command=lambda _: self.mr_search(True))
        self.mr_sort.set("Pobrania")
        self.mr_sort.pack(side="right")
        m = ctk.CTkOptionMenu(bar2, variable=self.inst_var, values=["—"], width=170, fg_color=CARD2, button_color=a)
        m.pack(side="right", padx=8)
        self.inst_menus.append(m)
        ctk.CTkLabel(bar2, text="Instaluj do:", text_color=MUTED).pack(side="right")
        self.mr_list = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.mr_list.pack(fill="both", expand=True, padx=22)
        nav = ctk.CTkFrame(p, fg_color="transparent")
        nav.pack(fill="x", padx=32, pady=6)
        self.btn(nav, "◀", lambda: self.mr_page(-1), w=44).pack(side="left")
        self.mr_info = ctk.CTkLabel(nav, text="", text_color=MUTED)
        self.mr_info.pack(side="left", expand=True)
        self.btn(nav, "▶", lambda: self.mr_page(1), w=44).pack(side="right")
        self.after(800, lambda: self.mr_search(True))

    def mr_set_type(self, label):
        self.mr_type = MR_TYPES[label]
        self.mr_search(True)

    def mr_page(self, d):
        new = self.mr_offset + d * 15
        if 0 <= new < max(self.mr_total, 1):
            self.mr_offset = new
            self.mr_search(False)

    def mr_search(self, reset):
        if reset:
            self.mr_offset = 0
        q = self.mr_q.get().strip()
        t = self.mr_type
        inst = self.cfg["instances"].get(self.inst_var.get())
        facets = [[f"project_type:{t}"]]
        if inst and t in ("mod", "resourcepack", "shader"):
            facets.append([f"versions:{inst['mc']}"])
            if t == "mod" and inst["loader"] not in ("vanilla", "modpack"):
                facets.append([f"categories:{inst['loader']}"])
        params = {"query": q, "facets": json.dumps(facets), "limit": 15, "offset": self.mr_offset,
                  "index": MR_SORT[self.mr_sort.get()]}
        self.set_status("Szukam na Modrinth...")

        def job():
            try:
                data = mr_get("/search", params)
                self.ui(self.mr_render, data["hits"], data["total_hits"])
            except Exception as e:
                self.ui(self.set_status, "Błąd połączenia z Modrinth")
                self.err(f"Modrinth: {e}")
        threading.Thread(target=job, daemon=True).start()

    def mr_render(self, hits, total):
        self.mr_hits = (hits, total)
        self.mr_btns = []
        self.mr_total = total
        self.set_status("Gotowy")
        self.mr_info.configure(text=f"{self.mr_offset + 1 if total else 0}–{min(self.mr_offset + 15, total)} z {fmt_num(total)}")
        for w in self.mr_list.winfo_children():
            w.destroy()
        if not hits:
            ctk.CTkLabel(self.mr_list, text="Brak wyników dla wybranej instancji / zapytania.", text_color=MUTED).pack(pady=40)
        for h in hits:
            c = self.card(self.mr_list)
            c.pack(fill="x", pady=5, padx=6)
            ic = ctk.CTkLabel(c, text="🧩", width=64, height=64, fg_color=CARD2, corner_radius=12, font=F(24))
            ic.pack(side="left", padx=14, pady=12)
            if h.get("icon_url"):
                threading.Thread(target=self.load_icon, args=(h["icon_url"], ic), daemon=True).start()
            mid = ctk.CTkFrame(c, fg_color="transparent")
            mid.pack(side="left", fill="x", expand=True, pady=10)
            ctk.CTkLabel(mid, text=h["title"], font=F(16, True), anchor="w").pack(fill="x")
            ctk.CTkLabel(mid, text=f"{h['author']}  •  ⬇ {fmt_num(h['downloads'])}  •  ♥ {fmt_num(h['follows'])}",
                         text_color=self.accent, font=F(12), anchor="w").pack(fill="x")
            ctk.CTkLabel(mid, text=h["description"], text_color=MUTED, anchor="w", justify="left", wraplength=520).pack(fill="x")
            col = ctk.CTkFrame(c, fg_color="transparent")
            col.pack(side="right", padx=14)
            ib = self.btn(col, "Instaluj", lambda h=h: self.mr_install(h), "accent", w=116)
            ib.pack(pady=2)
            self.mr_btns.append((h, ib))
            self.mr_style_btn(h, ib)
            self.btn(col, "Strona ↗", lambda h=h: webbrowser.open(f"https://modrinth.com/{h['project_type']}/{h['slug']}"),
                     w=116, h=28).pack()
        self.sync_bg()

    def load_icon(self, url, label):
        try:
            if url not in self.icon_cache:
                r = requests.get(url, timeout=10, headers=HEADERS)
                self.icon_cache[url] = ctk.CTkImage(Image.open(io.BytesIO(r.content)).convert("RGBA"), size=(64, 64))
            img = self.icon_cache[url]
            self.ui(lambda: label.configure(image=img, text=""))
        except Exception:
            pass

    TYPE_FOLDER = {"mod": "mods", "resourcepack": "resourcepacks", "shader": "shaderpacks"}

    def is_installed(self, hit):
        t, pid = hit["project_type"], hit["project_id"]
        if t == "modpack":
            n = self.cfg.get("modpack_ids", {}).get(pid)
            return bool(n and n in self.cfg["instances"])
        name = self.inst_var.get()
        d = self.cfg["instances"].get(name)
        rec = d.get("installed", {}).get(pid) if d else None
        if not rec:
            return False
        base = INST_DIR / name / self.TYPE_FOLDER.get(rec.get("type"), "mods")
        f = rec.get("file", "")
        return bool(f) and ((base / f).exists() or (base / (f + ".disabled")).exists())

    def record_install(self, name, pid, ptype, filename):
        d = self.cfg["instances"].get(name)
        if d is not None:
            d.setdefault("installed", {})[pid] = {"file": filename,
                                                  "type": ptype if ptype in self.TYPE_FOLDER else "mod"}

    def mr_style_btn(self, hit, b):
        try:
            if self.is_installed(hit):
                b.configure(text="✔ Zainstalowany", state="disabled", fg_color=CARD2, text_color_disabled=MUTED)
            else:
                a = self.accent
                b.configure(text="Instaluj", state="normal", fg_color=a, hover_color=lighten(a, .18),
                            text_color=contrast(a))
        except Exception:
            pass

    def mr_refresh_buttons(self):
        for hit, b in list(self.mr_btns):
            self.mr_style_btn(hit, b)

    def mr_after_show(self):
        self.mr_refresh_buttons()
        self.sync_bg()

    def sync_bg(self):
        name = self.inst_var.get()
        if name in self.cfg["instances"]:
            threading.Thread(target=self._sync_safe, args=(name,), daemon=True).start()

    def _sync_safe(self, name):
        try:
            self.sync_installed(name)
        except Exception:
            pass

    def sync_installed(self, name):
        """Rozpoznaje (po hashach) co już jest w instancji — także rzeczy dodane ręcznie lub dawniej."""
        d = self.cfg["instances"].get(name)
        if not d:
            return
        spec = (("mods", "mod", (".jar", ".jar.disabled")), ("resourcepacks", "resourcepack", (".zip",)),
                ("shaderpacks", "shader", (".zip",)))
        files = []
        for folder, t, ext in spec:
            base = INST_DIR / name / folder
            if base.exists():
                for f in base.iterdir():
                    if f.is_file() and f.name.lower().endswith(ext) and f.name != SKIN_PACK:
                        files.append((f, t))
        sig = tuple(sorted((str(f), f.stat().st_size, f.stat().st_mtime) for f, _ in files))
        if self.sync_sig.get(name) == sig:
            return
        hashes = {}
        for f, t in files:
            hashes.setdefault(hashlib.sha1(f.read_bytes()).hexdigest(), []).append((f, t))
        found, ok = {}, True
        hl = list(hashes)
        for i in range(0, len(hl), 200):
            r = requests.post(MR_API + "/version_files", headers=HEADERS, timeout=30,
                              json={"hashes": hl[i:i + 200], "algorithm": "sha1"})
            if not r.ok:
                ok = False
                continue
            for h, v in r.json().items():
                for f, t in hashes.get(h, []):
                    found[v["project_id"]] = {"file": f.name.replace(".disabled", ""), "type": t}
        keep = {}
        for pid, rec in d.get("installed", {}).items():
            b = INST_DIR / name / self.TYPE_FOLDER.get(rec.get("type"), "mods")
            fn = rec.get("file", "")
            if fn and ((b / fn).exists() or (b / (fn + ".disabled")).exists()):
                keep[pid] = rec
        keep.update(found)
        if ok:
            self.sync_sig[name] = sig
        if keep != d.get("installed", {}):
            d["installed"] = keep
            self.ui(self.save)
        self.ui(self.mr_refresh_buttons)

    def mr_install(self, hit):
        if self.busy:
            return messagebox.showinfo("Chwila", "Trwa inna operacja, poczekaj na zakończenie.")
        if self.is_installed(hit):
            return messagebox.showinfo("Zainstalowany", "To jest już zainstalowane w wybranej instancji.")
        t = hit["project_type"]
        name = self.inst_var.get()
        inst = self.cfg["instances"].get(name)
        if t != "modpack" and not inst:
            return messagebox.showinfo("Brak instancji", "Najpierw utwórz instancję i wybierz ją w polu „Instaluj do”.")

        def job():
            try:
                self.busy_start(f"Pobieram {hit['title']}...")
                if t == "modpack":
                    self.install_modpack(hit)
                else:
                    self.install_project(hit["project_id"], t, name, inst, set())
                    self.cfg["mr_installs"] += 1
                    self.ui(self.save)
                    self.ui(self.mr_refresh_buttons)
                    self.busy_end("Gotowe")
                    self.info("Zainstalowano", f"{hit['title']} dodano do „{name}”.")
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def install_project(self, pid, ptype, name, inst, seen):
        if pid in seen:
            return
        seen.add(pid)
        params = {}
        if ptype != "modpack":
            params["game_versions"] = json.dumps([inst["mc"]])
        if ptype == "mod" and inst["loader"] not in ("vanilla", "modpack"):
            params["loaders"] = json.dumps([inst["loader"]])
        versions = mr_get(f"/project/{pid}/version", params)
        if not versions:
            raise RuntimeError(f"Brak kompatybilnej wersji dla {inst['mc']} ({inst['loader']}).")
        v = versions[0]
        f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
        folder = {"mod": "mods", "resourcepack": "resourcepacks", "shader": "shaderpacks"}.get(ptype, "mods")
        self.ui(self.set_status, f"Pobieram {f['filename']}...")
        download(f["url"], INST_DIR / name / folder / f["filename"], lambda x: self.ui(self.set_progress, x))
        self.record_install(name, v["project_id"], ptype, f["filename"])
        if ptype == "mod":
            for dep in v.get("dependencies", []):
                if dep.get("dependency_type") != "required":
                    continue
                dpid = dep.get("project_id")
                if not dpid and dep.get("version_id"):
                    dpid = mr_get(f"/version/{dep['version_id']}")["project_id"]
                if dpid:
                    try:
                        self.install_project(dpid, "mod", name, inst, seen)
                    except Exception as e:
                        self.ui(self.log, f"[zależność] pominięto {dpid}: {e}")

    def install_modpack(self, hit):
        versions = mr_get(f"/project/{hit['project_id']}/version")
        if not versions:
            raise RuntimeError("Ta paczka nie ma żadnych wersji.")
        v = versions[0]
        f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
        tmp = BASE / "tmp" / f["filename"]
        download(f["url"], tmp, lambda x: self.ui(self.set_progress, x))
        base = re.sub(r"[^\w .\-]", "", hit["title"]).strip()[:36] or "Modpack"
        name, i = base, 2
        while name in self.cfg["instances"]:
            name, i = f"{base} {i}", i + 1
        idir = INST_DIR / name
        idir.mkdir(parents=True, exist_ok=True)
        self.ui(self.set_status, "Instaluję paczkę modów (to może chwilę potrwać)...")
        mll.mrpack.install_mrpack(str(tmp), str(MC_DIR), modpack_directory=str(idir), callback=self.cb())
        vid = mll.mrpack.get_mrpack_launch_version(str(tmp))
        info = mll.mrpack.get_mrpack_information(str(tmp))
        self.cfg["instances"][name] = {"version_id": vid, "mc": info.get("minecraftVersion", "?"), "loader": "modpack"}
        self.cfg["mr_installs"] += 1
        self.cfg.setdefault("modpack_ids", {})[hit["project_id"]] = name
        tmp.unlink(missing_ok=True)
        self.ui(self.refresh_instances)
        self.ui(self.mr_refresh_buttons)
        self.busy_end("Gotowe")
        self.info("Gotowe", f"Utworzono instancję „{name}”. Możesz grać!")

    # ------------------------------------------------ strona: WERSJE
    def page_ver(self, p):
        a = self.accent
        self.header(p, "Wszystkie wersje Minecrafta", "Od Alfa po najnowsze snapshoty — wszystko, co oferuje Mojang.",
                    right=[("Odśwież listę", lambda: threading.Thread(target=self.load_versions, daemon=True).start(), "ghost")])
        bar = ctk.CTkFrame(p, fg_color="transparent")
        bar.pack(fill="x", padx=32)
        self.v_search = ctk.CTkEntry(bar, placeholder_text="Szukaj wersji (np. 1.20, 24w, b1.7)...", height=38,
                                     fg_color=CARD, border_width=1, border_color=BORDER)
        self.v_search.pack(side="left", fill="x", expand=True)
        self.v_search.bind("<KeyRelease>", lambda e: self.refresh_tree())
        self.v_type = ctk.CTkOptionMenu(bar, values=["Wszystkie"] + list(TYPE_MAP), width=150, height=38,
                                        fg_color=CARD2, button_color=a, command=lambda _: self.refresh_tree())
        self.v_type.pack(side="left", padx=8)
        st = ttk.Style()
        st.theme_use("clam")
        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=30,
                     borderwidth=0, font=("Segoe UI", 11))
        st.configure("Treeview.Heading", background=CARD2, foreground=TEXT, font=("Segoe UI", 11, "bold"), borderwidth=0)
        st.map("Treeview", background=[("selected", a)], foreground=[("selected", contrast(a))])
        wrap = self.card(p)
        wrap.pack(fill="both", expand=True, padx=32, pady=12)
        self.tree = ttk.Treeview(wrap, columns=("id", "type", "date", "state"), show="headings", selectmode="browse")
        for c, t, w in [("id", "Wersja", 220), ("type", "Typ", 130), ("date", "Data wydania", 170), ("state", "Status", 140)]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 4), pady=6)
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.ver_new_instance())
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.pack(fill="x", padx=32, pady=(0, 12))
        self.btn(row, "Nowa instancja z tą wersją", self.ver_new_instance, "accent", h=40).pack(side="left")
        self.btn(row, "Pobierz tylko wersję", self.ver_install_only, h=40).pack(side="left", padx=8)

    def load_versions(self):
        try:
            self.versions = mll.utils.get_version_list()
        except Exception:
            self.versions = [{"id": i, "type": "release", "releaseTime": ""} for i in sorted(installed_ids())]
        self.ui(self.refresh_tree)

    def refresh_tree(self):
        if not hasattr(self, "tree"):
            return
        self.tree.delete(*self.tree.get_children())
        q = self.v_search.get().strip().lower()
        t = self.v_type.get()
        inst = installed_ids()
        for v in self.versions:
            if t != "Wszystkie" and v["type"] != TYPE_MAP[t]:
                continue
            if q and q not in v["id"].lower():
                continue
            self.tree.insert("", "end", iid=v["id"], values=(
                v["id"], TYPE_PL.get(v["type"], v["type"]), str(v.get("releaseTime", ""))[:10],
                "✔ zainstalowana" if v["id"] in inst else ""))
        try:
            self.update_stats_tiles()
        except Exception:
            pass

    def _sel(self):
        s = self.tree.selection()
        if not s:
            messagebox.showinfo("Wersje", "Zaznacz wersję na liście.")
            return None
        return s[0]

    def ver_new_instance(self):
        v = self._sel()
        if v:
            NewInstance(self, v)

    def ver_install_only(self):
        v = self._sel()
        if not v or self.busy:
            return

        def job():
            try:
                self.busy_start(f"Instalowanie {v}...")
                mll.install.install_minecraft_version(v, str(MC_DIR), callback=self.cb())
                self.busy_end("Gotowe")
                self.ui(self.refresh_tree)
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------ strona: SKINY
    def page_skins(self, host):
        self.skins_host = host
        self.skin_browser = None
        p = ctk.CTkFrame(host, fg_color=BG, corner_radius=0)
        p.pack(fill="both", expand=True)
        self.skins_main = p
        self.header(p, "Skiny", "Wgraj własny skin — zobaczysz go w grze.",
                    right=[("🌐 Przeglądaj skiny", self.open_skin_browser, "accent"), ("⇪ Wgraj skin (.png)", self.skin_import, "ghost"),
                           ("⬇ Pobierz po nicku", self.skin_download, "ghost")])
        body = ctk.CTkFrame(p, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=32, pady=(0, 14))
        left = self.card(body, width=300)
        left.pack(side="left", fill="y", padx=(0, 14))
        left.pack_propagate(False)
        self.skin_prev = ctk.CTkLabel(left, text="Wybierz skin\nz biblioteki →", text_color=MUTED, width=240, height=330)
        self.skin_prev.pack(pady=(18, 4))
        # podgląd 3D: automatyczny obrót + obracanie myszką
        self.prev_img, self.prev_slim, self.prev_yaw, self.prev_pitch = None, False, 0.55, 0.18
        self._pv_cur = self._pv_prev = self._pv_drag = self._pv_name = None
        self._pv_last = 0.0
        self.skin_prev.bind("<ButtonPress-1>", lambda e: setattr(self, "_pv_drag", (e.x, e.y)))
        self.skin_prev.bind("<B1-Motion>", self.skin_prev_drag)
        self.skin_prev.bind("<ButtonRelease-1>", lambda e: setattr(self, "_pv_drag", None))
        try:
            if getattr(self, "_pv_tick_id", None):
                self.after_cancel(self._pv_tick_id)
        except Exception:
            pass
        self._pv_tick_id = self.after(120, self.skin_prev_tick)
        self.skin_name_lbl = ctk.CTkLabel(left, text="", font=F(16, True))
        self.skin_name_lbl.pack()
        self.skin_state_lbl = ctk.CTkLabel(left, text="", text_color=self.accent, font=F(12))
        self.skin_state_lbl.pack()
        ctk.CTkLabel(left, text="Przeciągnij myszką, aby obrócić", text_color=MUTED, font=F(11)).pack()
        self.slim_sw = ctk.CTkSwitch(left, text="Wąskie ręce (slim) – podgląd", progress_color=self.accent,
                                     command=self.skin_toggle_slim)
        self.slim_sw.pack(pady=8)
        self.btn(left, "✔ Ustaw jako mój skin", self.skin_apply, "accent", w=240, h=40).pack(pady=4)
        self.btn(left, "Zdejmij skin z nicku", self.skin_clear, w=240).pack(pady=4)
        self.btn(left, "Usuń z biblioteki", self.skin_delete, "danger", w=240).pack(pady=4)
        right = self.card(body)
        right.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(right, text="Biblioteka skinów", font=F(16, True), anchor="w").pack(fill="x", padx=20, pady=(16, 0))
        self.skin_grid = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.skin_grid.pack(fill="both", expand=True, padx=10, pady=8)
        ctk.CTkLabel(right, justify="left", anchor="w", text_color=MUTED, font=F(12), wraplength=620,
                     text="Jak to działa: w trybie offline gra nie pobiera skinów z Mojang, więc Dark Client nakłada Twój skin przez mod "
                          "CustomSkinLoader (w instancjach z Fabric/Forge/Quilt/NeoForge instaluje się automatycznie i działa "
                          "tylko dla Twojego nicku — inni gracze zachowują własne skiny). W czystej grze (vanilla) skiny offline "
                          "nie działają bez moda — utwórz instancję z Fabric."
                     ).pack(fill="x", padx=20, pady=(0, 14))

    def open_skin_browser(self):
        if self.current_page != "skins":
            self.show("skins")
        try:
            if self.skin_browser is not None and self.skin_browser.winfo_exists():
                return
        except Exception:
            pass
        self.skins_main.pack_forget()
        self.skin_browser = SkinBrowser(self.skins_host, self, self.close_skin_browser)
        self.skin_browser.pack(fill="both", expand=True)

    def close_skin_browser(self):
        self.skin_browser = None
        self.skins_main.pack(fill="both", expand=True)
        self.refresh_skin_grid()

    def find_existing_skin(self, img):
        want = normalize_skin(img.convert("RGBA")).tobytes()
        for f in SKINS_DIR.glob("*.png"):
            try:
                if Image.open(f).convert("RGBA").tobytes() == want:
                    return f.stem
            except Exception:
                pass
        return None

    def add_skin_from_image(self, img, name):
        """Zapisuje skin do biblioteki (bez duplikatów). Zwraca (nazwa, czy_już_był)."""
        existing = self.find_existing_skin(img)
        if existing:
            saved, was = existing, True
        else:
            saved, was = self._save_skin(img, name), False
        self.skin_sel = saved
        try:
            self.refresh_skin_grid()
        except Exception:
            pass
        self.set_status(f"Skin „{saved}” jest w bibliotece" if was else f"Pobrano skin „{saved}” do biblioteki")
        return saved, was

    def skin_names(self):
        return sorted(f.stem for f in SKINS_DIR.glob("*.png"))

    def refresh_skin_grid(self, preview=True):
        if not hasattr(self, "skin_grid"):
            return
        for w in self.skin_grid.winfo_children():
            w.destroy()
        names = self.skin_names()
        nick = self.nick_var.get().strip()
        active = self.cfg["skin_map"].get(nick)
        if not names:
            ctk.CTkLabel(self.skin_grid, text="Pusto. Wgraj plik .png (64×64) lub pobierz skin po nicku.",
                         text_color=MUTED).pack(pady=40)
        cols = 5
        for i, n in enumerate(names):
            try:
                img = render_skin_front(Image.open(SKINS_DIR / f"{n}.png").convert("RGBA"),
                                        self.cfg["skin_slim"].get(n, False), 5)
            except Exception:
                continue
            sel = n == self.skin_sel
            b = ctk.CTkButton(self.skin_grid, text=("★ " if n == active else "") + n[:14], image=self.keep(ctk.CTkImage(img, size=(80, 160))),
                              compound="top", width=110, height=200, corner_radius=12, font=F(12),
                              fg_color=CARD2 if not sel else self.accent, text_color=contrast(self.accent) if sel else TEXT,
                              hover_color="#2a3550", command=lambda n=n: self.skin_select(n))
            b.grid(row=i // cols, column=i % cols, padx=6, pady=6)
        if preview and self.skin_sel in names:
            self.show_preview(self.skin_sel)

    def skin_select(self, name):
        self.skin_sel = name
        self.refresh_skin_grid(preview=False)
        self.show_preview(name)

    def show_preview(self, name):
        try:
            img = Image.open(SKINS_DIR / f"{name}.png").convert("RGBA")
            slim = self.cfg["skin_slim"].get(name, False)
            if name != self._pv_name:                      # nowy skin: zacznij od widoku z przodu-ukosem
                self._pv_name, self.prev_yaw, self.prev_pitch = name, 0.55, 0.18
            self.prev_img, self.prev_slim = normalize_skin(img), slim
            self.render_skin_prev()
            self.skin_name_lbl.configure(text=name)
            nick = self.nick_var.get().strip()
            self.skin_state_lbl.configure(text=f"● aktywny dla „{nick}”" if self.cfg["skin_map"].get(nick) == name else "")
            if slim:
                self.slim_sw.select()
            else:
                self.slim_sw.deselect()
        except Exception as e:
            messagebox.showerror("Skin", str(e))

    def render_skin_prev(self):
        if self.prev_img is None:
            return
        im = render_skin_3d(self.prev_img, self.prev_yaw, self.prev_pitch, self.prev_slim, (260, 330))
        ci = ctk.CTkImage(im, size=(260, 330))
        self.skin_prev.configure(image=ci, text="")
        self._pv_prev, self._pv_cur = self._pv_cur, ci

    def skin_prev_tick(self):
        try:
            if (self.prev_img is not None and self.current_page == "skins" and self._pv_drag is None
                    and self.skins_main.winfo_ismapped()):
                self.prev_yaw += 0.06
                self.render_skin_prev()
        except Exception:
            pass
        try:
            self._pv_tick_id = self.after(80, self.skin_prev_tick)
        except Exception:
            pass

    def skin_prev_drag(self, e):
        if self._pv_drag is None or self.prev_img is None:
            return
        dx, dy = e.x - self._pv_drag[0], e.y - self._pv_drag[1]
        self._pv_drag = (e.x, e.y)
        self.prev_yaw += dx * 0.012
        self.prev_pitch = max(-0.7, min(1.0, self.prev_pitch + dy * 0.008))
        if time.time() - self._pv_last > 0.03:
            self._pv_last = time.time()
            self.render_skin_prev()

    def skin_toggle_slim(self):
        if self.skin_sel:
            self.cfg["skin_slim"][self.skin_sel] = bool(self.slim_sw.get())
            self.skin_select(self.skin_sel)

    def _save_skin(self, img, name):
        name = re.sub(r"[^\w\-]", "_", name)[:24] or "skin"
        base, i = name, 2
        while (SKINS_DIR / f"{name}.png").exists():
            name, i = f"{base}_{i}", i + 1
        normalize_skin(img).save(SKINS_DIR / f"{name}.png", "PNG")
        return name

    def skin_import(self):
        f = filedialog.askopenfilename(filetypes=[("Skin Minecraft", "*.png")])
        if not f:
            return
        try:
            img = validate_skin(f)
        except Exception as e:
            return messagebox.showerror("Skin", f"Nieprawidłowy plik: {e}")
        self.skin_sel = self._save_skin(img, Path(f).stem)
        self.refresh_skin_grid()

    def skin_download(self):
        nick = ctk.CTkInputDialog(text="Nick gracza, którego skin pobrać:", title="Pobierz skin").get_input()
        if not nick:
            return
        nick = nick.strip()

        def job():
            try:
                r = requests.get(f"https://minotar.net/skin/{nick}.png", headers=HEADERS, timeout=12)
                r.raise_for_status()
                img = Image.open(io.BytesIO(r.content)).convert("RGBA")
                if img.size not in ((64, 64), (64, 32)):
                    raise ValueError("Nieobsługiwany rozmiar skina.")
                self.skin_sel = self._save_skin(img, nick)
                self.ui(self.refresh_skin_grid)
            except Exception as e:
                self.err(f"Nie udało się pobrać skina „{nick}”: {e}")
        threading.Thread(target=job, daemon=True).start()

    def skin_apply(self):
        if not self.skin_sel:
            return messagebox.showinfo("Skin", "Wybierz skin z biblioteki.")
        nick = self.nick_var.get().strip()
        if not re.match(r"^\w{3,16}$", nick):
            return messagebox.showerror("Nick", "Najpierw ustaw poprawny nick (3–16 znaków).")
        self.cfg["skin_map"][nick] = self.skin_sel
        self.save()
        self.refresh_avatar()
        self.skin_select(self.skin_sel)

        def job():
            for n in list(self.cfg["instances"]):
                try:
                    self.apply_skin(n, nick)
                except Exception as e:
                    self.ui(self.log, f"[skin] {n}: {e}")
            self.info("Skin", f"Skin ustawiony dla „{nick}”. Zobaczysz go przy następnym uruchomieniu gry (w instancjach z Fabric/Forge/Quilt/NeoForge).")
        threading.Thread(target=job, daemon=True).start()

    def skin_clear(self):
        nick = self.nick_var.get().strip()
        self.cfg["skin_map"].pop(nick, None)
        self.save()
        self.refresh_avatar()
        for n in list(self.cfg["instances"]):
            try:
                self.apply_skin(n, nick)
            except Exception:
                pass
        self.refresh_skin_grid()

    def skin_delete(self):
        if not self.skin_sel:
            return
        if messagebox.askyesno("Usuń skin", f"Usunąć „{self.skin_sel}” z biblioteki?"):
            (SKINS_DIR / f"{self.skin_sel}.png").unlink(missing_ok=True)
            for k in [k for k, v in self.cfg["skin_map"].items() if v == self.skin_sel]:
                self.cfg["skin_map"].pop(k)
            self.skin_sel = None
            self.prev_img, self._pv_name = None, None
            try:
                self.skin_prev.configure(image=None, text="Wybierz skin\nz biblioteki →")
            except Exception:
                pass
            self.skin_name_lbl.configure(text="")
            self.skin_state_lbl.configure(text="")
            self.refresh_skin_grid()

    def inst_loader(self, d):
        """Zwraca realny loader instancji (także dla paczek modów)."""
        l = d["loader"]
        if l == "modpack":
            v = d.get("version_id", "").lower()
            for x in MOD_LOADERS:
                if x in v:
                    return x
            return "vanilla"
        return l

    def apply_skin(self, inst_name, nick):
        d = self.cfg["instances"][inst_name]
        idir = INST_DIR / inst_name
        path = self.current_skin_path(nick)
        loader = self.inst_loader(d)
        pack = idir / "resourcepacks" / SKIN_PACK
        # Skin przez CustomSkinLoader dotyczy TYLKO Twojego nicku — inni gracze zachowują własne skiny.
        if path and loader in MOD_LOADERS:
            write_csl(idir, nick, path)
        elif not path:
            (idir / "CustomSkinLoader" / "LocalSkin" / "skins" / f"{nick}.png").unlink(missing_ok=True)
        # Paczka zasobów podmienia skiny WSZYSTKICH graczy z domyślnym skinem — dlatego tylko opcjonalnie
        # i wyłącznie w czystej grze. W pozostałych przypadkach usuwamy ją (także ze starych instancji).
        if path and loader not in MOD_LOADERS and self.cfg.get("vanilla_skin_pack"):
            build_skin_pack(path, pack, d["mc"])
            set_pack_in_options(idir, SKIN_PACK, d["mc"], True)
        else:
            pack.unlink(missing_ok=True)
            set_pack_in_options(idir, SKIN_PACK, d["mc"], False)
            if path and loader not in MOD_LOADERS:
                self.ui(self.log, f"[skin] „{inst_name}” to czysta gra — skin wymaga instancji z Fabric/Forge/Quilt/NeoForge.")

    def ensure_csl(self, inst_name):
        d = self.cfg["instances"][inst_name]
        loader = self.inst_loader(d)
        if loader not in MOD_LOADERS:
            return
        mods = INST_DIR / inst_name / "mods"
        mods.mkdir(parents=True, exist_ok=True)
        if any("customskinloader" in f.name.lower().replace("-", "").replace("_", "") for f in mods.glob("*.jar")):
            return
        self.ui(self.set_status, "Instaluję CustomSkinLoader (skiny offline)...")
        self.install_project(CSL_SLUG, "mod", inst_name, {"mc": d["mc"], "loader": loader}, set())

    # ------------------------------------------------ strona: SERWERY
    def page_servers(self, p):
        self.header(p, "Serwery", "Twoja ściąga z adresami IP ulubionych serwerów — ze statusem na żywo.",
                    right=[("⟳ Odśwież", self.refresh_servers, "ghost")])
        row = self.card(p)
        row.pack(fill="x", padx=32, pady=(0, 10))
        self.srv_name = ctk.CTkEntry(row, placeholder_text="Nazwa", width=200, height=38, fg_color=CARD2, border_width=0)
        self.srv_name.pack(side="left", padx=(16, 8), pady=14)
        self.srv_addr = ctk.CTkEntry(row, placeholder_text="Adres (np. mc.example.net lub IP:port)", height=38,
                                     fg_color=CARD2, border_width=0)
        self.srv_addr.pack(side="left", fill="x", expand=True, padx=8)
        self.btn(row, "＋ Dodaj", self.add_server, "accent", w=90, h=38).pack(side="left", padx=(8, 16))
        self.srv_scroll = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.srv_scroll.pack(fill="both", expand=True, padx=22, pady=(0, 10))

    def add_server(self):
        n, a = self.srv_name.get().strip(), self.srv_addr.get().strip()
        if not a:
            return messagebox.showinfo("Serwery", "Podaj adres serwera.")
        self.cfg["servers"].append({"name": n or a, "addr": a})
        self.srv_name.delete(0, "end")
        self.srv_addr.delete(0, "end")
        self.save()
        self.refresh_servers()

    def refresh_servers(self):
        for w in self.srv_scroll.winfo_children():
            w.destroy()
        if not self.cfg["servers"]:
            ctk.CTkLabel(self.srv_scroll, text="Nie dodano jeszcze żadnych serwerów.", text_color=MUTED).pack(pady=50)
        for s in self.cfg["servers"]:
            c = self.card(self.srv_scroll)
            c.pack(fill="x", pady=5, padx=8)
            icon = ctk.CTkLabel(c, text="▦", width=56, height=56, fg_color=CARD2, corner_radius=12, font=F(24))
            icon.pack(side="left", padx=14, pady=12)
            mid = ctk.CTkFrame(c, fg_color="transparent")
            mid.pack(side="left", pady=10)
            ctk.CTkLabel(mid, text=s["name"], font=F(16, True), anchor="w").pack(anchor="w")
            ctk.CTkLabel(mid, text=s["addr"], text_color=MUTED, anchor="w").pack(anchor="w")
            stat = ctk.CTkLabel(mid, text="● sprawdzam...", text_color=MUTED, anchor="w", font=F(12))
            stat.pack(anchor="w")
            self.btn(c, "Usuń", lambda s=s: self.del_server(s), "danger", w=64, h=34).pack(side="right", padx=14)
            cb = self.btn(c, "⧉ Kopiuj IP", None, "accent", w=116, h=34)
            cb.configure(command=lambda a=s["addr"], b=cb: self.copy_ip(a, b))
            cb.pack(side="right")
            threading.Thread(target=self.ping, args=(s["addr"], stat, icon), daemon=True).start()

    def copy_ip(self, addr, b):
        self.clipboard_clear()
        self.clipboard_append(addr)
        self.update()
        b.configure(text="✔ Skopiowano")
        self.after(1600, lambda: b.configure(text="⧉ Kopiuj IP") if b.winfo_exists() else None)

    def del_server(self, s):
        self.cfg["servers"].remove(s)
        self.save()
        self.refresh_servers()

    def ping(self, addr, label, icon):
        try:
            d = requests.get(f"https://api.mcsrvstat.us/3/{addr}", headers=HEADERS, timeout=12).json()
            if d.get("online"):
                pl = d.get("players", {})
                txt = f"● Online  {pl.get('online', 0)}/{pl.get('max', '?')} graczy  •  {d.get('version', '')}"
                col = "#22c55e"
                img = None
                if d.get("icon", "").startswith("data:image"):
                    raw = base64.b64decode(d["icon"].split(",", 1)[1])
                    img = self.keep(ctk.CTkImage(Image.open(io.BytesIO(raw)).convert("RGBA"), size=(56, 56)))
            else:
                txt, col, img = "● Offline", "#ef4444", None

            def apply():
                try:
                    label.configure(text=txt, text_color=col)
                    if img:
                        icon.configure(image=img, text="")
                except Exception:
                    pass
            self.ui(apply)
        except Exception:
            self.ui(lambda: label.configure(text="● brak odpowiedzi", text_color=MUTED))

    # ------------------------------------------------ strona: ŚWIATY
    def page_worlds(self, p):
        self.header(p, "Światy i kopie zapasowe", "Zarządzaj światami ze wszystkich instancji.",
                    right=[("⟳ Odśwież", self.refresh_worlds, "ghost"), ("Folder kopii", lambda: open_folder(BACKUP_DIR), "ghost")])
        self.world_scroll = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.world_scroll.pack(fill="both", expand=True, padx=22, pady=(0, 10))

    def refresh_worlds(self):
        def job():
            worlds = []
            for inst in self.cfg["instances"]:
                sv = INST_DIR / inst / "saves"
                if sv.exists():
                    for w in sorted(sv.iterdir()):
                        if (w / "level.dat").exists():
                            try:
                                info = world_info(w / "level.dat")
                            except Exception:
                                info = {}
                            worlds.append((inst, w, dir_size(w), w.stat().st_mtime, info))
            self.ui(self.render_worlds, worlds)
        threading.Thread(target=job, daemon=True).start()

    def render_worlds(self, worlds):
        for w in self.world_scroll.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.world_scroll, text="Światy", font=F(18, True), anchor="w").pack(fill="x", padx=10, pady=(4, 4))
        if not worlds:
            ctk.CTkLabel(self.world_scroll, text="Nie znaleziono żadnych światów.", text_color=MUTED).pack(pady=16)
        for inst, w, size, mt, info in sorted(worlds, key=lambda x: -x[3]):
            c = self.card(self.world_scroll)
            c.pack(fill="x", pady=4, padx=6)
            ctk.CTkLabel(c, text="◍", width=48, height=48, fg_color=CARD2, corner_radius=12, font=F(22),
                         text_color=self.accent).pack(side="left", padx=14, pady=10)
            mid = ctk.CTkFrame(c, fg_color="transparent")
            mid.pack(side="left", pady=8)
            ctk.CTkLabel(mid, text=w.name, font=F(15, True), anchor="w").pack(anchor="w")
            ctk.CTkLabel(mid, text=f"{inst}  •  {fmt_size(size)}  •  ostatnio: {datetime.fromtimestamp(mt):%Y-%m-%d %H:%M}",
                         text_color=MUTED, font=F(12)).pack(anchor="w")
            bits = []
            if info.get("mode"):
                bits.append(info["mode"] + (" (HARDCORE)" if info.get("hardcore") else ""))
            if info.get("version"):
                bits.append(f"Minecraft {info['version']}")
            if info.get("days") is not None and info.get("mode"):
                bits.append(f"dzień {info['days']}")
            sp = info.get("spawn")
            if sp and all(x is not None for x in sp):
                bits.append(f"spawn {sp[0]} {sp[1]} {sp[2]}")
            if bits:
                ctk.CTkLabel(mid, text="  •  ".join(bits), text_color=self.accent, font=F(11)).pack(anchor="w")
            self.btn(c, "Usuń", lambda w=w: self.del_world(w), "danger", w=64, h=32).pack(side="right", padx=10)
            self.btn(c, "Folder", lambda w=w: open_folder(w), w=64, h=32).pack(side="right")
            self.btn(c, "Backup", lambda inst=inst, w=w: self.backup_world(inst, w), w=70, h=32).pack(side="right", padx=4)
            if info.get("seed") is not None:
                self.btn(c, "Seed", lambda s=info["seed"]: self.copy_text(str(s), f"Skopiowano seed: {s}"), w=56, h=32).pack(side="right")
        ctk.CTkLabel(self.world_scroll, text="Kopie zapasowe", font=F(18, True), anchor="w").pack(fill="x", padx=10, pady=(18, 4))
        zips = sorted(BACKUP_DIR.glob("*.zip"), key=lambda f: -f.stat().st_mtime)
        if not zips:
            ctk.CTkLabel(self.world_scroll, text="Brak kopii zapasowych.", text_color=MUTED).pack(pady=10)
        for z in zips:
            c = self.card(self.world_scroll)
            c.pack(fill="x", pady=4, padx=6)
            ctk.CTkLabel(c, text=z.stem, font=F(13, True)).pack(side="left", padx=16, pady=14)
            ctk.CTkLabel(c, text=fmt_size(z.stat().st_size), text_color=MUTED).pack(side="left")
            self.btn(c, "Usuń", lambda z=z: self.del_backup(z), "danger", w=64, h=32).pack(side="right", padx=10)
            self.btn(c, "Przywróć", lambda z=z: self.restore_backup(z), "accent", w=84, h=32).pack(side="right")

    def backup_world(self, inst, w):
        def job():
            self.busy_start("Tworzenie kopii zapasowej...")
            out = shutil.make_archive(str(BACKUP_DIR / f"{inst}__{w.name}__{datetime.now():%Y%m%d-%H%M%S}"), "zip",
                                      root_dir=str(w.parent), base_dir=w.name)
            self.busy_end("Gotowe")
            self.info("Backup", f"Zapisano:\n{out}")
            self.ui(self.refresh_worlds)
        threading.Thread(target=job, daemon=True).start()

    def del_world(self, w):
        if messagebox.askyesno("Usuń świat", f"Na stałe usunąć świat „{w.name}”?"):
            shutil.rmtree(w, ignore_errors=True)
            self.refresh_worlds()

    def del_backup(self, z):
        if messagebox.askyesno("Usuń", f"Usunąć {z.name}?"):
            z.unlink(missing_ok=True)
            self.refresh_worlds()

    def restore_backup(self, z):
        inst = z.stem.split("__")[0]
        if inst not in self.cfg["instances"]:
            return messagebox.showerror("Przywracanie", f"Instancja „{inst}” już nie istnieje.")

        def job():
            try:
                self.busy_start("Przywracanie kopii...")
                saves = INST_DIR / inst / "saves"
                saves.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory() as tmp:
                    with zipfile.ZipFile(z) as zz:
                        zz.extractall(tmp)
                    for item in Path(tmp).iterdir():
                        dest = saves / item.name
                        if dest.exists():
                            dest = saves / f"{item.name} (przywrócony)"
                        shutil.move(str(item), str(dest))
                self.busy_end("Gotowe")
                self.info("Przywracanie", "Świat przywrócony. Jeśli istniał, dostał dopisek „(przywrócony)”.")
                self.ui(self.refresh_worlds)
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    # ------------------------------------------------ strona: ZRZUTY EKRANU
    def page_shots(self, p):
        self.header(p, "Zrzuty ekranu", "Galeria screenshotów ze wszystkich instancji.",
                    right=[("⟳ Odśwież", self.refresh_shots, "ghost")])
        self.shot_scroll = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.shot_scroll.pack(fill="both", expand=True, padx=22, pady=(0, 10))

    def refresh_shots(self):
        def job():
            files = sorted(INST_DIR.glob("*/screenshots/*.png"), key=lambda f: -f.stat().st_mtime)
            items = []
            for f in files[:40]:
                try:
                    im = Image.open(f).convert("RGB")
                    im.thumbnail((250, 150))
                    items.append((f, im))
                except Exception:
                    pass
            self.ui(self.render_shots, items, len(files))
        threading.Thread(target=job, daemon=True).start()

    def render_shots(self, items, total):
        for w in self.shot_scroll.winfo_children():
            w.destroy()
        if not items:
            return ctk.CTkLabel(self.shot_scroll, text="Brak zrzutów ekranu. W grze naciśnij F2!", text_color=MUTED).pack(pady=60)
        ctk.CTkLabel(self.shot_scroll, text=f"Łącznie: {total} (pokazano najnowsze {len(items)})", text_color=MUTED).grid(
            row=0, column=0, columnspan=4, sticky="w", padx=8, pady=4)
        for i, (f, im) in enumerate(items):
            c = self.card(self.shot_scroll)
            c.grid(row=1 + i // 4, column=i % 4, padx=6, pady=6)
            ctk.CTkButton(c, text="", image=self.keep(ctk.CTkImage(im, size=im.size)), fg_color="transparent", hover_color=CARD2,
                          width=im.size[0], height=im.size[1], command=lambda f=f: open_path(f)).pack(padx=6, pady=(6, 2))
            ctk.CTkLabel(c, text=f"{f.parent.parent.name} • {datetime.fromtimestamp(f.stat().st_mtime):%d.%m %H:%M}",
                         font=F(11), text_color=MUTED).pack()
            self.btn(c, "Usuń", lambda f=f: self.del_shot(f), "danger", w=60, h=24, size=11).pack(pady=(2, 6))

    def del_shot(self, f):
        if messagebox.askyesno("Usuń", "Usunąć ten zrzut ekranu?"):
            f.unlink(missing_ok=True)
            self.refresh_shots()

    # ------------------------------------------------ strona: STATYSTYKI
    def page_stats(self, p):
        self.header(p, "Statystyki", "Wszystko o Twojej grze: launcher + dane ze wszystkich światów.",
                    right=[("⟳ Odśwież", self.load_stats, "ghost")])
        sb = ctk.CTkFrame(p, fg_color="transparent")
        sb.pack(fill="x", padx=32)
        ctk.CTkLabel(sb, text="Zakres:", text_color=MUTED).pack(side="left")
        self.stats_scope = ctk.CTkOptionMenu(sb, values=["Wszystkie instancje"], width=240, fg_color=CARD2,
                                             button_color=self.accent, command=lambda _: self.load_stats())
        self.stats_scope.pack(side="left", padx=8)
        self.stats_scroll = ctk.CTkScrollableFrame(p, fg_color=BG)
        self.stats_scroll.pack(fill="both", expand=True, padx=22, pady=(4, 10))

    def load_stats(self):
        names = ["Wszystkie instancje"] + list(self.cfg["instances"])
        try:
            self.stats_scope.configure(values=names)
            if self.stats_scope.get() not in names:
                self.stats_scope.set(names[0])
            scope = self.stats_scope.get()
        except Exception:
            scope = names[0]
        inst = None if scope == names[0] else scope

        def job():
            try:
                roots = [INST_DIR / inst] if inst else [INST_DIR / i for i in self.cfg["instances"]]
                agg, nfiles = read_stats(INST_DIR, inst)
                mods = sum(1 for r in roots for f in r.glob("mods/*.jar")
                           if "customskinloader" not in f.name.lower().replace("-", "").replace("_", ""))
                worlds = sum(1 for r in roots for _ in r.glob("saves/*/level.dat"))
                shots = sum(1 for r in roots for _ in r.glob("screenshots/*.png"))
                disk_i = dir_size(INST_DIR / inst) if inst else dir_size(INST_DIR)
                disk_m = dir_size(MC_DIR)
                data = {"agg": agg, "files": nfiles, "mods": mods, "worlds": worlds, "shots": shots,
                        "disk_i": disk_i, "disk_m": disk_m, "inst": inst}
                self.ui(self.render_stats, data)
            except Exception as e:
                self.ui(self.log, f"[statystyki] {e}")
        threading.Thread(target=job, daemon=True).start()

    def tiles(self, parent, items, cols=4):
        g = ctk.CTkFrame(parent, fg_color="transparent")
        g.pack(fill="x", padx=4, pady=4)
        for i in range(cols):
            g.grid_columnconfigure(i, weight=1, uniform="t")
        for i, (icon, label, value) in enumerate(items):
            c = self.card(g)
            c.grid(row=i // cols, column=i % cols, padx=5, pady=5, sticky="nsew")
            ctk.CTkLabel(c, text=icon, font=F(20)).pack(pady=(12, 0))
            ctk.CTkLabel(c, text=str(value), font=F(20, True), text_color=self.accent).pack()
            ctk.CTkLabel(c, text=label, text_color=MUTED, font=F(12)).pack(pady=(0, 12))

    def section(self, parent, text):
        ctk.CTkLabel(parent, text=text, font=F(18, True), anchor="w").pack(fill="x", padx=8, pady=(20, 4))

    def bar_list(self, parent, items, title, fmt=fmt_num):
        c = self.card(parent)
        c.pack(side="left", fill="both", expand=True, padx=5)
        ctk.CTkLabel(c, text=title, font=F(15, True), anchor="w").pack(fill="x", padx=16, pady=(14, 6))
        if not items:
            ctk.CTkLabel(c, text="Brak danych", text_color=MUTED).pack(pady=20)
        mx = max([v for _, v in items] + [1])
        for k, v in items:
            r = ctk.CTkFrame(c, fg_color="transparent")
            r.pack(fill="x", padx=16, pady=3)
            top = ctk.CTkFrame(r, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(top, text=pretty(k), anchor="w", font=F(12)).pack(side="left")
            ctk.CTkLabel(top, text=fmt(v), text_color=MUTED, font=F(12)).pack(side="right")
            pb = ctk.CTkProgressBar(r, height=6, progress_color=self.accent, fg_color=CARD2)
            pb.pack(fill="x")
            pb.set(v / mx)
        ctk.CTkFrame(c, height=10, fg_color="transparent").pack()

    def render_stats(self, d):
        sc = self.stats_scroll
        for w in sc.winfo_children():
            w.destroy()
        cfg = self.cfg
        inst = d.get("inst")
        sess = [x for x in cfg["sessions"] if not inst or (len(x) > 2 and x[2] == inst)]
        total = cfg["playtime"].get(inst, 0) if inst else sum(cfg["playtime"].values())
        launches = len(sess) if inst else cfg["launches"]
        longest = max([x[1] for x in sess] + [0])
        avg = (sum(x[1] for x in sess) / len(sess)) if sess else 0
        fav = inst if inst else (max(cfg["playtime"].items(), key=lambda kv: kv[1])[0] if cfg["playtime"] else "—")
        di = cfg["instances"].get(inst, {}) if inst else {}
        try:
            since = datetime.fromisoformat(cfg["first_run"]).strftime("%d.%m.%Y")
        except Exception:
            since = "—"
        self.section(sc, f"Launcher — {inst}" if inst else "Launcher")
        if inst:
            extra = [("⭐", "Instancja", inst), ("▣", "Wersja gry", f"{di.get('mc', '?')} • {di.get('loader', '?')}"),
                     ("🧩", "Mody", fmt_num(d["mods"])), ("📦", "Dodatki (razem)", fmt_num(self.count_addons(inst)))]
            last = "—"
            if sess:
                try:
                    last = datetime.fromisoformat(sess[-1][0]).strftime("%d.%m.%Y")
                except Exception:
                    pass
            extra2 = [("💾", "Rozmiar instancji", fmt_size(d["disk_i"])), ("◍", "Światy", d["worlds"]),
                      ("▤", "Zrzuty ekranu", d["shots"]), ("📅", "Ostatnio grano", last)]
        else:
            extra = [("⭐", "Ulubiona instancja", fav), ("▣", "Instancje", len(cfg["instances"])),
                     ("🧩", "Zainstalowane mody", fmt_num(d["mods"])), ("✚", "Instalacje z Modrinth", cfg["mr_installs"])]
            extra2 = [("🎮", "Zainstalowane wersje", len(installed_ids())), ("◍", "Światy", d["worlds"]),
                      ("▤", "Zrzuty ekranu", d["shots"]), ("📅", "Używasz od", since)]
        self.tiles(sc, [("⏱", "Łączny czas gry", fmt_dur(total)), ("🚀", "Uruchomienia gry", fmt_num(launches)),
                        ("⌛", "Najdłuższa sesja", fmt_dur(longest)), ("📊", "Średnia sesja", fmt_dur(avg))]
                   + extra + extra2)
        # wykres: ostatnie 14 dni
        self.section(sc, "Aktywność — ostatnie 14 dni (minuty gry)")
        today = datetime.now().date()
        days = [today - timedelta(days=i) for i in range(13, -1, -1)]
        per = defaultdict(float)
        for s in sess:
            try:
                per[datetime.fromisoformat(s[0]).date()] += s[1] / 60
            except Exception:
                pass
        vals = [per.get(dd, 0) for dd in days]
        labels = [dd.strftime("%d.%m") for dd in days]
        cc = self.card(sc)
        cc.pack(fill="x", padx=5, pady=4)
        self.bar_chart(cc, labels, vals)
        self.section(sc, "Mapa aktywności — ostatnie 22 tygodnie")
        hc = self.card(sc)
        hc.pack(fill="x", padx=5, pady=4)
        self.heatmap(hc, per)
        # czas wg instancji (tylko w widoku globalnym)
        if not inst:
            self.section(sc, "Czas gry według instancji")
            row = ctk.CTkFrame(sc, fg_color="transparent")
            row.pack(fill="x")
            self.bar_list(row, top_items(cfg["playtime"], 8), "Ranking instancji", fmt_dur)
        # osiągnięcia (tylko widok globalny)
        if not inst:
            self.section(sc, "Osiągnięcia")
            self.achievements_ui(sc, build_achievements(
                cfg["sessions"], len(cfg["instances"]), d["mods"], len(list(BACKUP_DIR.glob("*.zip"))),
                bool(cfg["skin_map"]), cfg["mr_installs"]))
        # statystyki gry
        self.section(sc, "Statystyki w grze (światy tej instancji)" if inst else "Statystyki w grze (suma ze wszystkich światów)")
        if d["files"] == 0:
            ctk.CTkLabel(sc, text="Jeszcze brak danych — zagraj w dowolny świat, a Minecraft zapisze statystyki.\n"
                                  "Potem kliknij „Odśwież”.", text_color=MUTED).pack(pady=20)
        else:
            ctk.CTkLabel(sc, text=f"Przeanalizowano plików statystyk: {d['files']}", text_color=MUTED,
                         anchor="w").pack(fill="x", padx=8)
            self.tiles(sc, summarize_game(d["agg"]))
            row = ctk.CTkFrame(sc, fg_color="transparent")
            row.pack(fill="x", pady=6)
            self.bar_list(row, top_items(d["agg"].get("minecraft:mined", {})), "⛏ Najczęściej kopane")
            self.bar_list(row, top_items(d["agg"].get("minecraft:killed", {})), "⚔ Najczęściej zabijane")
            self.bar_list(row, top_items(d["agg"].get("minecraft:crafted", {})), "🛠 Najczęściej tworzone")
            row = ctk.CTkFrame(sc, fg_color="transparent")
            row.pack(fill="x", pady=6)
            self.bar_list(row, top_items(d["agg"].get("minecraft:killed_by", {}), 6), "💀 Przyczyny śmierci")
            self.bar_list(row, top_items(d["agg"].get("minecraft:used", {})), "🧱 Najczęściej używane")
            self.bar_list(row, top_items(d["agg"].get("minecraft:picked_up", {})), "🎒 Najczęściej podnoszone")
        self.section(sc, "Dysk")
        self.tiles(sc, [("💾", "Ta instancja" if inst else "Instancje", fmt_size(d["disk_i"])), ("📦", "Pliki gry (wspólne)", fmt_size(d["disk_m"])),
                        ("🗄", "Kopie zapasowe", fmt_size(dir_size(BACKUP_DIR))), ("☺", "Biblioteka skinów", len(self.skin_names()))])

    def bar_chart(self, parent, labels, values, height=190):
        cv = tk.Canvas(parent, height=height, bg=CARD, highlightthickness=0)
        cv.pack(fill="x", padx=14, pady=14)
        acc = self.accent

        def draw(_=None):
            cv.delete("all")
            w = cv.winfo_width() or 700
            n, mx = len(values), max(values + [1])
            bw = (w - 20) / n
            for i, v in enumerate(values):
                x0, x1 = 10 + i * bw + 6, 10 + (i + 1) * bw - 6
                bh = (height - 56) * v / mx
                y1 = height - 24
                cv.create_rectangle(x0, y1 - max(bh, 3), x1, y1, fill=acc if v else CARD2, width=0)
                cv.create_text((x0 + x1) / 2, height - 10, text=labels[i], fill=MUTED, font=("Segoe UI", 8))
                if v:
                    cv.create_text((x0 + x1) / 2, y1 - bh - 9, text=f"{v:.0f}m", fill=TEXT, font=("Segoe UI", 8))
        cv.bind("<Configure>", draw)

    # ------------------------------------------------ strona: KONSOLA
    def page_con(self, p):
        self.header(p, "Konsola gry", "Logi z uruchomionej gry na żywo.")
        self.console = ctk.CTkTextbox(p, fg_color=CARD, font=ctk.CTkFont(family="Consolas", size=12), corner_radius=14,
                                      border_width=1, border_color=BORDER)
        self.console.pack(fill="both", expand=True, padx=32, pady=6)
        self.console.configure(state="disabled")
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.pack(fill="x", padx=32, pady=10)
        self.btn(row, "Wyczyść", self.clear_log).pack(side="left")
        self.btn(row, "Kopiuj", self.copy_log).pack(side="left", padx=8)
        self.btn(row, "Zapisz do pliku", self.save_log).pack(side="left")
        self.btn(row, "Ostatni crash-report", self.open_crash).pack(side="left", padx=8)
        self.btn(row, "🩺 Doktor crashy", self.open_doctor, "accent").pack(side="left")
        self.btn(row, "📋 Raport do pomocy", self.diagnostic_report).pack(side="left", padx=8)
        self.btn(row, "Zabij grę", self.kill, "danger").pack(side="right")

    def clear_log(self):
        self.log_lines.clear()
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    def copy_log(self):
        self.clipboard_clear()
        self.clipboard_append("\n".join(self.log_lines))

    def save_log(self):
        f = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="minecraft-log.txt")
        if f:
            Path(f).write_text("\n".join(self.log_lines), encoding="utf-8")

    def open_crash(self):
        files = sorted(INST_DIR.glob("*/crash-reports/*.txt"), key=lambda f: -f.stat().st_mtime)
        if files:
            open_path(files[0])
        else:
            messagebox.showinfo("Crash-report", "Nie znaleziono żadnych crash-reportów.")

    def kill(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()

    # ------------------------------------------------ strona: USTAWIENIA
    def page_set(self, p):
        a = self.accent
        self.header(p, "Ustawienia", "Dopasuj Dark Client i grę do siebie.")
        sc = ctk.CTkScrollableFrame(p, fg_color=BG)
        sc.pack(fill="both", expand=True, padx=22)

        def card(title):
            c = self.card(sc)
            c.pack(fill="x", pady=7, padx=8)
            ctk.CTkLabel(c, text=title, font=F(16, True), text_color=a, anchor="w").pack(fill="x", padx=20, pady=(14, 6))
            return c
        c = card("Gracz")
        ne = ctk.CTkEntry(c, textvariable=self.nick_var, height=38, fg_color=CARD2, border_width=0)
        ne.pack(fill="x", padx=20, pady=(0, 6))
        ne.bind("<FocusOut>", lambda e: self.refresh_avatar())
        ctk.CTkLabel(c, text="Tryb offline — tryb wieloosobowy działa na serwerach z wyłączonym online-mode oraz w sieci LAN.",
                     text_color=MUTED, font=F(12)).pack(anchor="w", padx=20, pady=(0, 14))
        c = card("Wydajność")
        self.ram_lbl2 = ctk.CTkLabel(c, text="", font=F(14), anchor="w")
        self.ram_lbl2.pack(fill="x", padx=20)
        self.gram_slider = ctk.CTkSlider(c, from_=1024, to=self.max_ram, number_of_steps=max(1, (self.max_ram - 1024) // 512),
                                         variable=self.gram_var, progress_color=a, button_color=a, button_hover_color=a,
                                         command=lambda v: self.upd_ram())
        self.gram_slider.pack(fill="x", padx=20, pady=(4, 10))
        self.upd_ram()
        jr = ctk.CTkFrame(c, fg_color="transparent")
        jr.pack(fill="x", padx=20, pady=4)
        self.java_e = ctk.CTkEntry(jr, placeholder_text="Własna ścieżka Java (puste = automatycznie)", height=38,
                                   fg_color=CARD2, border_width=0)
        self.java_e.pack(side="left", fill="x", expand=True)
        self.java_e.insert(0, self.cfg["java"])
        self.btn(jr, "Wybierz...", lambda: self._pick_java(), w=90, h=38).pack(side="left", padx=(8, 0))
        pr = ctk.CTkFrame(c, fg_color="transparent")
        pr.pack(fill="x", padx=20, pady=(4, 14))
        self.jvm_e = ctk.CTkEntry(pr, placeholder_text="Dodatkowe argumenty JVM", height=38, fg_color=CARD2, border_width=0)
        self.jvm_e.pack(side="left", fill="x", expand=True)
        self.jvm_e.insert(0, self.cfg["jvm_args"])
        pm = ctk.CTkOptionMenu(pr, values=list(JVM_PRESETS), width=170, fg_color=CARD2, button_color=a,
                               command=self._jvm_preset)
        pm.set("Presety JVM")
        pm.pack(side="left", padx=(8, 0))
        c = card("Okno gry i zachowanie")
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=(0, 6))
        self.w_e = ctk.CTkEntry(r, placeholder_text="Szerokość (0 = domyślna)", width=190, fg_color=CARD2, border_width=0)
        self.w_e.pack(side="left")
        self.h_e = ctk.CTkEntry(r, placeholder_text="Wysokość", width=190, fg_color=CARD2, border_width=0)
        self.h_e.pack(side="left", padx=8)
        if self.cfg["res_w"]:
            self.w_e.insert(0, str(self.cfg["res_w"]))
            self.h_e.insert(0, str(self.cfg["res_h"]))
        self.break_e = ctk.CTkEntry(c, placeholder_text="Przypomnienie o przerwie co X minut (0 = wyłączone)", height=38,
                                    fg_color=CARD2, border_width=0)
        self.break_e.pack(fill="x", padx=20, pady=(6, 2))
        if self.cfg.get("break_min"):
            self.break_e.insert(0, str(self.cfg["break_min"]))
        self.sw = {}
        ctk.CTkLabel(c, text="Co robi launcher podczas gry:", text_color=MUTED, anchor="w").pack(fill="x", padx=20, pady=(4, 0))
        self.ol_map = {"Zamknij na czas gry i otwórz po wyjściu (zalecane)": "close", "Minimalizuj": "minimize",
                       "Zostaw otwarty": "stay"}
        self.ol_menu = ctk.CTkOptionMenu(c, values=list(self.ol_map), width=420, fg_color=CARD2, button_color=a)
        self.ol_menu.set(next((k for k, v in self.ol_map.items() if v == self.cfg.get("on_launch", "close")),
                              "Zamknij na czas gry i otwórz po wyjściu (zalecane)"))
        self.ol_menu.pack(anchor="w", padx=20, pady=(2, 8))
        for key, text in [("show_console", "Pokaż konsolę po starcie gry (tylko gdy launcher zostaje otwarty)"),
                          ("vanilla_skin_pack", "Skin w czystej grze przez paczkę zasobów (UWAGA: zmienia skin WSZYSTKIM graczom z domyślnym skinem)"),
                          ("auto_sets_default", "Przycisk ⚡ Auto ustawia też domyślną pamięć RAM"),
                          ("check_updates", "Sprawdzaj aktualizacje modów przy starcie launchera"),
                          ("auto_csl", "Automatycznie instaluj CustomSkinLoader (skiny w instancjach z modami)"),
                          ("auto_backup", "Kopia zapasowa światów przed każdym startem gry")]:
            s = ctk.CTkSwitch(c, text=text, progress_color=a)
            s.pack(anchor="w", padx=20, pady=4)
            if self.cfg[key]:
                s.select()
            self.sw[key] = s
        ctk.CTkFrame(c, height=10, fg_color="transparent").pack()
        c = card("Wygląd")
        self.acc_menu = ctk.CTkOptionMenu(c, values=list(ACCENTS) + ["Własny"], fg_color=CARD2, button_color=a)
        self.acc_menu.set(self.cfg["accent"])
        self.acc_menu.pack(anchor="w", padx=20, pady=(0, 6))
        self.hex_e = ctk.CTkEntry(c, placeholder_text="Własny kolor #RRGGBB (wybierz „Własny” powyżej)", width=380,
                                  height=36, fg_color=CARD2, border_width=0)
        self.hex_e.pack(anchor="w", padx=20, pady=(0, 14))
        if self.cfg.get("accent_hex"):
            self.hex_e.insert(0, self.cfg["accent_hex"])
        c = card("Dane")
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=(0, 14))
        self.btn(r, "Folder Dark Client", lambda: open_folder(BASE)).pack(side="left")
        self.btn(r, "Folder kopii zapasowych", lambda: open_folder(BACKUP_DIR)).pack(side="left", padx=8)
        self.btn(r, "Folder skinów", lambda: open_folder(SKINS_DIR)).pack(side="left")
        self.btn(r, "🧹 Sprzątanie dysku", lambda: Cleanup(self), "accent").pack(side="left", padx=8)
        self.btn(p, "Zapisz ustawienia", self.save_settings, "accent", h=46, size=15).pack(fill="x", padx=32, pady=12)

    def _pick_java(self):
        f = filedialog.askopenfilename(title="Wybierz java / javaw")
        if f:
            self.java_e.delete(0, "end")
            self.java_e.insert(0, f)

    def _jvm_preset(self, name):
        self.jvm_e.delete(0, "end")
        self.jvm_e.insert(0, JVM_PRESETS[name])

    def save_settings(self):
        self.cfg["java"] = self.java_e.get().strip()
        self.cfg["jvm_args"] = self.jvm_e.get().strip()
        for k, s in self.sw.items():
            self.cfg[k] = bool(s.get())
        self.cfg["on_launch"] = self.ol_map.get(self.ol_menu.get(), "close")
        try:
            self.cfg["res_w"], self.cfg["res_h"] = int(self.w_e.get() or 0), int(self.h_e.get() or 0)
        except ValueError:
            return messagebox.showerror("Błąd", "Rozdzielczość musi być liczbą.")
        try:
            self.cfg["break_min"] = max(0, int(self.break_e.get() or 0))
        except ValueError:
            return messagebox.showerror("Błąd", "Przerwa: podaj liczbę minut.")
        new_acc, new_hex = self.acc_menu.get(), self.hex_e.get().strip()
        if new_acc == "Własny" and not re.match(r"^#[0-9a-fA-F]{6}$", new_hex):
            return messagebox.showerror("Błąd", "Własny kolor podaj w formacie #RRGGBB, np. #ff6600.")
        changed = new_acc != self.cfg["accent"] or (new_acc == "Własny" and new_hex != self.cfg.get("accent_hex", ""))
        self.cfg["accent"], self.cfg["accent_hex"] = new_acc, new_hex
        self.save()
        self.refresh_avatar()
        if changed:
            self.build()
            self.show("set")
        messagebox.showinfo("Ustawienia", "Zapisano!")

    # ------------------------------------------------ URUCHAMIANIE GRY
    def play(self, name=None, server=None, stay=False):
        name = name if isinstance(name, str) else self.inst_var.get()
        if name not in self.cfg["instances"]:
            return messagebox.showinfo("Graj", "Najpierw utwórz instancję (zakładka Instancje).")
        if self.proc and self.proc.poll() is None:
            return messagebox.showinfo("Graj", "Gra jest już uruchomiona.")
        if self.busy:
            return messagebox.showinfo("Graj", "Trwa instalacja, poczekaj chwilę.")
        nick = self.nick_var.get().strip()
        if not re.match(r"^\w{3,16}$", nick):
            return messagebox.showerror("Nick", "Nick: 3–16 znaków (litery, cyfry, _).")
        self.inst_var.set(name)
        self.save()
        threading.Thread(target=self._launch, args=(name, nick, server or "", stay), daemon=True).start()

    # ------------------------------------------------ kolejne funkcje
    def copy_text(self, text, status=""):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        if status:
            self.set_status(status)

    def sha1_cached(self, f):
        st = f.stat()
        key = (str(f), st.st_mtime, st.st_size)
        h = self.hash_cache.get(key)
        if h is None:
            h = hashlib.sha1(f.read_bytes()).hexdigest()
            self.hash_cache[key] = h
        return h

    def check_updates_bg(self):
        if self.cfg.get("check_updates", True):
            threading.Thread(target=self._check_updates, daemon=True).start()

    def _check_updates(self):
        res = {}
        for name, d in list(self.cfg["instances"].items()):
            try:
                mods = INST_DIR / name / "mods"
                files = list(mods.glob("*.jar")) if mods.exists() else []
                if not files:
                    continue
                hashes = {self.sha1_cached(f): f for f in files}
                loader = self.inst_loader(d)
                loaders = [loader] if loader in MOD_LOADERS else list(MOD_LOADERS)
                r = requests.post(MR_API + "/version_files/update", headers=HEADERS, timeout=30,
                                  json={"hashes": list(hashes), "algorithm": "sha1", "loaders": loaders,
                                        "game_versions": [d["mc"]]})
                if not r.ok:
                    continue
                n = 0
                for h, ver in r.json().items():
                    nf = next((x for x in ver["files"] if x.get("primary")), ver["files"][0])
                    if nf["hashes"].get("sha1") != h:
                        n += 1
                if n:
                    res[name] = n
            except Exception:
                continue
        self.updates_available = res
        self.ui(self.render_update_banner)

    def render_update_banner(self):
        try:
            for w in self.upd_holder.winfo_children():
                w.destroy()
        except Exception:
            return
        ups = {k: v for k, v in self.updates_available.items() if k in self.cfg["instances"]}
        if not ups:
            self.upd_holder.pack_forget()
            return
        self.upd_holder.pack(fill="x", padx=32, before=self.hero_frame)
        c = self.card(self.upd_holder)
        c.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(c, text="🔔 Dostępne aktualizacje modów", font=F(15, True), text_color=self.accent,
                     anchor="w").pack(fill="x", padx=18, pady=(12, 2))
        for name, n in ups.items():
            r = ctk.CTkFrame(c, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=3)
            ctk.CTkLabel(r, text=f"{name}  —  modów do aktualizacji: {n}", anchor="w").pack(side="left")
            self.btn(r, "⬆ Aktualizuj", lambda nm=name: self.update_mods(nm, self.check_updates_bg), "accent", w=110, h=30).pack(side="right")
        ctk.CTkFrame(c, height=8, fg_color="transparent").pack()

    def diagnostic_report(self):
        name = self.inst_var.get()
        d = self.cfg["instances"].get(name)
        L = [f"# Raport Dark Client {APP_VER}", f"Discord: {DISCORD_URL}",
             "INSTRUKCJA (bez wykonania tych 3 rzeczy raport nie będzie rozpatrzony):",
             "1. Wejdź na serwer Discord i otwórz kanał Pomoc🔑",
             "2. Wklej ten skopiowany raport",
             "3. Napisz, w czym dolega problem", "",
             f"System: {platform.platform()}", f"Python: {platform.python_version()}",
             f"RAM komputera: {total_ram_mb()} MB", f"Java: {self.cfg['java'] or 'automatyczna'}", ""]
        if d:
            L += [f"## Instancja: {name}", f"Minecraft: {d['mc']}", f"Loader: {d['loader']} ({d.get('version_id', '?')})",
                  f"RAM: {d.get('ram') or self.cfg['ram']} MB", f"JVM: {self.cfg['jvm_args']} {d.get('jvm', '')}".strip(), ""]
            md = INST_DIR / name / "mods"
            mods = sorted(f.name for f in md.glob("*.jar*")) if md.exists() else []
            L += [f"## Mody ({len(mods)})"] + [f"- {m}" for m in mods] + [""]
            text = self.collect_crash_text(name)
            diags = diagnose_log(text)
            if diags:
                L += ["## Diagnoza"] + [f"- {x['title']}" for x in diags] + [""]
            L += ["## Koniec logu", "```"] + text.splitlines()[-120:] + ["```"]
        out = "\n".join(L)
        self.copy_text(out)
        if messagebox.askyesno("Raport do pomocy",
                               f"Skopiowano raport ({len(out)} znaków).\n\nCo dalej:\n"
                               f"1. Wejdź na Discorda: {DISCORD_URL}\n"
                               "2. Otwórz kanał Pomoc🔑 i wklej skopiowany raport\n"
                               "3. Napisz, w czym dolega problem\n\n"
                               "Jeżeli nie zrobisz tych 3 rzeczy, Twój raport nie będzie rozpatrzony.\n\n"
                               "Otworzyć Discorda teraz?"):
            webbrowser.open(DISCORD_URL)

    def cleanup_scan(self):
        used = set()
        for d in self.cfg["instances"].values():
            vid = d.get("version_id")
            if vid:
                used.add(vid)
                try:
                    inh = json.loads((MC_DIR / "versions" / vid / f"{vid}.json").read_text(encoding="utf-8")).get("inheritsFrom")
                    if inh:
                        used.add(inh)
                except Exception:
                    pass
        vdir = MC_DIR / "versions"
        unused = [v for v in vdir.iterdir() if v.is_dir() and v.name not in used] if vdir.exists() else []
        logs = [INST_DIR / i / sub for i in self.cfg["instances"] for sub in ("logs", "crash-reports") if (INST_DIR / i / sub).exists()]
        tmp = [BASE / "tmp"] if (BASE / "tmp").exists() else []
        old = [z for z in BACKUP_DIR.glob("*.zip") if time.time() - z.stat().st_mtime > 30 * 86400]
        size = lambda paths: sum(dir_size(x) if x.is_dir() else x.stat().st_size for x in paths)
        return [{"label": f"Nieużywane wersje gry ({len(unused)})", "paths": unused, "size": size(unused)},
                {"label": "Logi i raporty crashy", "paths": logs, "size": size(logs)},
                {"label": "Pliki tymczasowe", "paths": tmp, "size": size(tmp)},
                {"label": f"Kopie zapasowe starsze niż 30 dni ({len(old)})", "paths": old, "size": size(old)}]

    # ------------------------------------------------ nowe funkcje
    def count_mods(self, name):
        m = INST_DIR / name / "mods"
        return sum(1 for f in m.glob("*.jar") if "customskinloader" not in f.name.lower().replace("-", "").replace("_", "")) if m.exists() else 0

    def auto_ram(self):
        d = self.inst_cur()
        if not d:
            return messagebox.showinfo("Auto-RAM", "Najpierw utwórz instancję.")
        n = self.count_mods(self.inst_var.get())
        r = recommend_ram(d["mc"], self.inst_loader(d), n, self.max_ram)
        self.ram_var.set(r)
        d["ram"] = r
        if self.cfg.get("auto_sets_default", True):
            self.gram_var.set(r)
            self.cfg["ram"] = r
        self.sync_ram_widgets()
        self.save()
        self.set_status(f"Auto-RAM: {r / 1024:.1f} GB (mody w instancji: {n})" +
                        ("  •  ustawiono też jako domyślną pamięć" if self.cfg.get("auto_sets_default", True) else ""))

    def snap_create(self, name, label):
        idir = INST_DIR / name
        out = SNAP_DIR / name
        out.mkdir(parents=True, exist_ok=True)
        fn = out / f"{datetime.now():%Y%m%d-%H%M%S}__{re.sub(r'[^A-Za-z0-9 _-]', '', label)[:30]}.zip"
        with zipfile.ZipFile(fn, "w", zipfile.ZIP_DEFLATED) as z:
            for folder in ("mods", "config"):
                for f in (idir / folder).rglob("*"):
                    if f.is_file():
                        z.write(f, f.relative_to(idir).as_posix())
            for single in ("options.txt", "servers.dat"):
                if (idir / single).exists():
                    z.write(idir / single, single)
        for old in sorted(out.glob("*.zip"))[:-12]:
            old.unlink(missing_ok=True)
        return fn

    def snap_restore(self, name, zpath):
        self.snap_create(name, "przed przywroceniem")
        idir = INST_DIR / name
        for folder in ("mods", "config"):
            shutil.rmtree(idir / folder, ignore_errors=True)
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                if ".." in info.filename or info.filename.startswith(("/", "\\")):
                    continue
                z.extract(info, idir)

    def make_shortcut(self, name):
        script, py = str(Path(__file__).resolve()), bg_python()
        desk = Path.home() / "Desktop"
        if not desk.exists():
            desk = next((a for a in (Path.home() / "OneDrive" / "Desktop", Path.home() / "Pulpit") if a.exists()), BASE)
        safe = re.sub(r"[^\w .\-]", "", name)
        try:
            if os.name == "nt":
                f = desk / f"Minecraft - {safe}.bat"
                f.write_text(f'@echo off\r\nstart "" "{py}" "{script}" --play "{name}"\r\n', encoding="utf-8")
            elif sys.platform == "darwin":
                f = desk / f"Minecraft - {safe}.command"
                f.write_text(f'#!/bin/bash\n"{py}" "{script}" --play "{name}" &\n', encoding="utf-8")
                f.chmod(0o755)
            else:
                f = desk / f"Minecraft - {safe}.desktop"
                f.write_text(f'[Desktop Entry]\nType=Application\nName=Minecraft - {name}\nExec="{py}" "{script}" --play "{name}"\nTerminal=false\n',
                             encoding="utf-8")
                f.chmod(0o755)
            messagebox.showinfo("Skrót", f"Utworzono skrót:\n{f}\n\nKliknij go, a gra uruchomi się od razu, bez otwierania launchera.")
        except Exception as e:
            messagebox.showerror("Skrót", str(e))

    def auto_play(self, name):
        if name not in self.cfg["instances"]:
            self.deiconify()
            return messagebox.showerror("Skrót", f"Nie ma instancji „{name}”.")
        self.play(name)

    def _ensure_visible(self):
        try:
            if not self._handing and not self.busy and not (self.proc and self.proc.poll() is None):
                self.deiconify()
        except Exception:
            pass

    def export_code(self, name):
        d = self.cfg["instances"][name]
        if d["loader"] == "modpack":
            return messagebox.showinfo("Kod instancji", "To instancja z paczki modów — udostępnij samą paczkę z Modrinth.")

        def job():
            try:
                self.busy_start("Przygotowuję kod instancji...")
                self.sync_sig.pop(name, None)
                try:
                    self.sync_installed(name)
                except Exception:
                    pass
                pk = [[pid, rec.get("type", "mod")] for pid, rec in d.get("installed", {}).items()
                      if "customskinloader" not in rec.get("file", "").lower().replace("-", "").replace("_", "")]
                code = pack_code({"n": name, "mc": d["mc"], "l": d["loader"], "p": pk})

                def done():
                    self.clipboard_clear()
                    self.clipboard_append(code)
                    messagebox.showinfo("Kod instancji", f"Skopiowano do schowka ({len(pk)} dodatków).\n\n"
                                                         "Wyślij go znajomemu — wklei go w „Z kodu” i dostanie ten sam zestaw.")
                self.ui(done)
                self.busy_end("Gotowe")
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def import_code(self):
        code = ""
        try:
            code = self.clipboard_get()
        except Exception:
            pass
        if not code.strip().startswith("DC1:"):
            code = ctk.CTkInputDialog(text="Wklej kod instancji (zaczyna się od DC1:)", title="Import z kodu").get_input() or ""
        if not code.strip():
            return
        try:
            data = unpack_code(code)
        except Exception as e:
            return messagebox.showerror("Kod", f"Nieprawidłowy kod: {e}")
        if self.busy:
            return messagebox.showinfo("Chwila", "Trwa inna operacja.")
        if not messagebox.askyesno("Import z kodu", f"Utworzyć instancję „{data.get('n', 'Import')}”?\n\nMinecraft {data['mc']} • {data['l']}\n"
                                                    f"Dodatków do pobrania z Modrinth: {len(data.get('p', []))}"):
            return
        base = re.sub(r"[^\w .\-]", "", str(data.get("n", "Import")))[:36] or "Import"
        name, i = base, 2
        while name in self.cfg["instances"]:
            name, i = f"{base} {i}", i + 1

        def job():
            try:
                self.busy_start(f"Instalowanie {data['mc']} ({data['l']})...")
                vid = install_version(data["mc"], data["l"], self.cb())
                for sub in ("mods", "saves", "resourcepacks", "shaderpacks"):
                    (INST_DIR / name / sub).mkdir(parents=True, exist_ok=True)
                self.cfg["instances"][name] = {"version_id": vid, "mc": data["mc"], "loader": data["l"]}
                inst, seen, failed, ok = {"mc": data["mc"], "loader": data["l"]}, set(), [], 0
                for pid, t in data.get("p", []):
                    try:
                        self.install_project(pid, t if t in ("mod", "resourcepack", "shader") else "mod", name, inst, seen)
                        ok += 1
                    except Exception as e:
                        failed.append(f"{pid}: {e}")
                self.ui(self.save)
                self.ui(self.refresh_instances)
                self.busy_end("Gotowe")
                msg = f"Instancja „{name}” gotowa. Zainstalowano dodatków: {ok}."
                if failed:
                    msg += f"\nPominięto {len(failed)} (brak zgodnej wersji)."
                self.info("Import z kodu", msg)
            except Exception as e:
                self.busy_end("Błąd")
                self.err(e)
        threading.Thread(target=job, daemon=True).start()

    def apply_fix(self, name, fix):
        kind, arg = fix
        d = self.cfg["instances"].get(name)
        if not d:
            return
        if kind == "ram":
            cur = d.get("ram") or self.cfg["ram"]
            d["ram"] = max(1024, min(self.max_ram, cur + arg))
            self.save()
            self.load_inst_fields()
            self.info("Doktor crashy", f"RAM instancji „{name}”: {d['ram'] / 1024:.1f} GB.")
        elif kind == "java":
            self.cfg["java"] = ""
            self.save()
            self.info("Doktor crashy", "Usunąłem własną ścieżkę Javy — launcher użyje automatycznej, dobranej do wersji gry.")
        elif kind == "install":
            if self.busy:
                return messagebox.showinfo("Chwila", "Trwa inna operacja.")

            def job():
                try:
                    self.busy_start(f"Instaluję {arg}...")
                    self.install_project(arg, "mod", name, {"mc": d["mc"], "loader": self.inst_loader(d)}, set())
                    self.ui(self.save)
                    self.busy_end("Gotowe")
                    self.info("Doktor crashy", f"Zainstalowano „{arg}”. Spróbuj uruchomić grę ponownie.")
                except Exception as e:
                    self.busy_end("Błąd")
                    self.err(f"Nie udało się zainstalować „{arg}”: {e}")
            threading.Thread(target=job, daemon=True).start()
        elif kind == "bisect":
            ModBisect(self, name)
        elif kind == "mods":
            ModsWindow(self, name)

    def collect_crash_text(self, name):
        parts = []
        try:
            if LAST_LOG.exists():
                parts.append(LAST_LOG.read_text(encoding="utf-8", errors="replace")[-150000:])
        except Exception:
            pass
        parts.append("\n".join(self.log_lines))
        base = INST_DIR / name
        try:
            cr = sorted((base / "crash-reports").glob("*.txt"), key=lambda f: -f.stat().st_mtime)
            if cr and time.time() - cr[0].stat().st_mtime < 86400:
                parts.append(cr[0].read_text(encoding="utf-8", errors="replace")[:100000])
            lg = base / "logs" / "latest.log"
            if lg.exists():
                parts.append(lg.read_text(encoding="utf-8", errors="replace")[-150000:])
        except Exception:
            pass
        return "\n".join(parts)

    def open_doctor(self):
        name = self.inst_var.get()
        if name not in self.cfg["instances"]:
            return messagebox.showinfo("Doktor crashy", "Wybierz instancję.")
        CrashDoctor(self, name, diagnose_log(self.collect_crash_text(name)))

    def crash_prompt(self, name, code):
        diags = diagnose_log(self.collect_crash_text(name))
        if diags:
            CrashDoctor(self, name, diags)
        else:
            messagebox.showwarning("Gra zakończyła się błędem",
                                   f"Kod wyjścia: {code}. Sprawdź zakładkę Konsola lub użyj „Doktor crashy”.")

    def schedule_break(self):
        m = int(self.cfg.get("break_min", 0) or 0)
        if m > 0:
            self._break_t0 = time.time()
            self.after(m * 60000, self.break_tick)

    def break_tick(self):
        if self.proc and self.proc.poll() is None:
            mins = int((time.time() - self._break_t0) / 60)
            messagebox.showinfo("Przerwa", f"Grasz już {mins} minut. Zrób przerwę — wstań, napij się wody, rozprostuj kości!")
            self.after(int(self.cfg["break_min"]) * 60000, self.break_tick)

    def open_palette(self):
        p = getattr(self, "_palette", None)
        try:
            if p is not None and p.winfo_exists():
                p.lift()
                p.entry.focus_force()
                return
        except Exception:
            pass
        self._palette = Palette(self)

    def palette_items(self):
        name = self.inst_var.get()
        it = [("→ " + label, lambda k=key: self.show(k)) for key, _, label in self.NAV]
        it += [(f"▶ Graj: {n}", lambda n=n: self.play(n)) for n in self.cfg["instances"]]
        it += [("＋ Nowa instancja", lambda: NewInstance(self)), ("⇪ Importuj instancję z kodu", self.import_code),
               ("⇪ Importuj instancję z .zip", self.import_inst), ("🩺 Doktor crashy", self.open_doctor),
               ("⚡ Auto-RAM dla wybranej instancji", self.auto_ram),
               ("⬆ Aktualizuj mody w wybranej instancji", self.update_current_mods)]
        if name in self.cfg["instances"]:
            it += [("📁 Otwórz folder wybranej instancji", lambda: open_folder(INST_DIR / name)),
                   ("🔍 Znajdź winowajcę (mod powodujący crash)", lambda: ModBisect(self, name)),
                   ("🛟 Punkty przywracania wybranej instancji", lambda: Snapshots(self, name)),
                   ("🖥 Skrót na pulpicie dla wybranej instancji", lambda: self.make_shortcut(name)),
                   ("🔗 Kopiuj kod wybranej instancji", lambda: self.export_code(name)),
                   ("⚙ Ustawienia gry (FPS, zasięg, FOV...)", lambda: GameOptions(self, name)),
                   ("⚖ Porównaj mody z inną instancją", lambda: CompareInstances(self, name))]
        it += [("🌐 Przeglądaj skiny", self.open_skin_browser), ("📋 Raport diagnostyczny do pomocy", self.diagnostic_report), ("🧹 Sprzątanie dysku", lambda: Cleanup(self)),
               ("🔔 Sprawdź aktualizacje modów", self.check_updates_bg)]
        return it

    def heatmap(self, parent, per_day):
        cv = tk.Canvas(parent, height=168, bg=CARD, highlightthickness=0)
        cv.pack(fill="x", padx=14, pady=14)
        acc, weeks = self.accent, 22
        today = datetime.now().date()
        start = today - timedelta(days=today.weekday() + 7 * (weeks - 1))
        vmax = max(list(per_day.values()) + [1])

        def draw(_=None):
            cv.delete("all")
            w = cv.winfo_width() or 800
            cell = max(8, min(18, (w - 60) / weeks - 3))
            for wk in range(weeks):
                for dow in range(7):
                    day = start + timedelta(days=wk * 7 + dow)
                    if day > today:
                        continue
                    x, y = 40 + wk * (cell + 3), 10 + dow * (cell + 3)
                    cv.create_rectangle(x, y, x + cell, y + cell, fill=heat_color(per_day.get(day, 0), vmax, acc), width=0)
            for i, lbl in enumerate(("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")):
                if i % 2 == 0:
                    cv.create_text(20, 10 + i * (cell + 3) + cell / 2, text=lbl, fill=MUTED, font=("Segoe UI", 8))
        cv.bind("<Configure>", draw)

    def achievements_ui(self, parent, items):
        g = ctk.CTkFrame(parent, fg_color="transparent")
        g.pack(fill="x", padx=4)
        for i in range(3):
            g.grid_columnconfigure(i, weight=1, uniform="ach")
        for i, (icon, title, desc, cur, target) in enumerate(items):
            done = cur >= target
            c = ctk.CTkFrame(g, fg_color=CARD, corner_radius=14, border_width=1, border_color=self.accent if done else BORDER)
            c.grid(row=i // 3, column=i % 3, padx=5, pady=5, sticky="nsew")
            top = ctk.CTkFrame(c, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(12, 0))
            ctk.CTkLabel(top, text=icon, font=F(22)).pack(side="left")
            ctk.CTkLabel(top, text=("  ✔ " if done else "  ") + title, font=F(14, True),
                         text_color=self.accent if done else TEXT).pack(side="left")
            ctk.CTkLabel(c, text=desc, text_color=MUTED, font=F(12), anchor="w", wraplength=230).pack(fill="x", padx=14)
            pb = ctk.CTkProgressBar(c, height=6, progress_color=self.accent, fg_color=CARD2)
            pb.pack(fill="x", padx=14, pady=(6, 2))
            pb.set(min(cur / target, 1))
            shown = int(min(cur, target)) if target >= 3 or done else round(min(cur, target), 1)
            ctk.CTkLabel(c, text=f"{shown} / {target}", text_color=MUTED, font=F(11)).pack(pady=(0, 10))

    def spawn_detached(self, name, cmd, idir, nick, server):
        """Przekazuje grę procesowi-opiekunowi i zamyka launcher; opiekun otworzy go ponownie po grze."""
        WATCHER_FILE.write_text(WATCHER_SRC, encoding="utf-8")
        job = {"cmd": cmd, "cwd": str(idir), "log": str(LAST_LOG), "cfg": str(CFG_FILE), "inst": name,
               "title": f"{name} jako {nick}" + (f" -> {server}" if server else ""),
               "relaunch": [bg_python(), str(Path(__file__).resolve())],
               "break_sec": int(self.cfg.get("break_min", 0) or 0) * 60}
        JOB_FILE.write_text(json.dumps(job), encoding="utf-8")
        kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen([bg_python(), str(WATCHER_FILE), str(JOB_FILE)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        self.ui(self.handoff)

    def handoff(self):
        self.set_status("Gra startuje — launcher zamknie się i wróci po wyjściu z gry...")
        self._handing = True
        self.save()
        self.after(900, self.destroy)

    def load_last_log(self):
        try:
            if LAST_LOG.exists():
                lines = LAST_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
                self.log_lines = lines[-600:]
        except Exception:
            pass

    def handle_after_game(self, ag):
        code, inst = ag
        self.set_status(f"Gra zakończona ({inst})")
        self.refresh_instances()
        try:
            self.lift()
            self.attributes("-topmost", True)
            self.after(500, lambda: self.attributes("-topmost", False))
        except Exception:
            pass
        if code not in ("0", "None"):
            self.show("con")
            self.crash_prompt(inst, code)

    def _launch(self, name, nick, server, stay=False):
        d = self.cfg["instances"][name]
        try:
            vid = d["version_id"]
            if vid not in installed_ids():
                self.busy_start(f"Doinstalowuję {vid}...")
                self.ui(self.deiconify)
                if d["loader"] == "modpack":
                    raise RuntimeError("Brakuje plików paczki — użyj „Napraw” lub zainstaluj ją ponownie.")
                vid = d["version_id"] = install_version(d["mc"], d["loader"], self.cb())
                self.ui(self.save)
                self.busy_end("Gotowe")
            idir = INST_DIR / name
            idir.mkdir(parents=True, exist_ok=True)
            try:  # skiny
                if self.current_skin_path(nick) and self.cfg["auto_csl"]:
                    try:
                        self.ensure_csl(name)
                    except Exception as e:
                        self.ui(self.log, f"[skin] CustomSkinLoader pominięty: {e}")
                self.apply_skin(name, nick)
            except Exception as e:
                self.ui(self.log, f"[skin] {e}")
            if self.cfg["auto_backup"] and (idir / "saves").exists() and any((idir / "saves").iterdir()):
                self.ui(self.set_status, "Kopia zapasowa światów...")
                shutil.make_archive(str(BACKUP_DIR / f"{name}__AUTO__{datetime.now():%Y%m%d-%H%M%S}"), "zip", str(idir / "saves"))
            ram = d.get("ram") or self.cfg["ram"]
            jvm = [f"-Xmx{ram}M", f"-Xms{min(1024, ram)}M"] + self.cfg["jvm_args"].split() + d.get("jvm", "").split()
            opts = {"username": nick, "uuid": offline_uuid(nick), "token": "", "jvmArguments": jvm,
                    "gameDirectory": str(idir), "launcherName": APP_NAME, "launcherVersion": APP_VER}
            if self.cfg["java"]:
                opts["executablePath"] = self.cfg["java"]
            if self.cfg["res_w"] and self.cfg["res_h"]:
                opts.update({"customResolution": True, "resolutionWidth": str(self.cfg["res_w"]),
                             "resolutionHeight": str(self.cfg["res_h"])})
            if server:
                host, _, port = server.partition(":")
                opts["server"] = host
                if port.isdigit():
                    opts["port"] = port
            cmd = mll.command.get_minecraft_command(vid, str(MC_DIR), opts)
            self.ui(self.log, f"=== Start: {name} ({vid}) jako {nick}" + (f" → {server}" if server else "") + " ===")
            self.ui(self.set_status, f"Gra działa: {name}")
            flags = 0x08000000 if os.name == "nt" else 0
            self.cfg["launches"] += 1
            mode = "stay" if stay else self.cfg.get("on_launch", "close")
            if mode == "close":
                self.spawn_detached(name, cmd, idir, nick, server)
                return
            self.proc = subprocess.Popen(cmd, cwd=str(idir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace", creationflags=flags)
            if self.cfg["show_console"]:
                self.ui(self.show, "con")
            self.ui(self.schedule_break)
            if mode == "minimize":
                self.ui(self.iconify)
            t0 = time.time()
            for line in self.proc.stdout:
                self.ui(self.log, line.rstrip())
            code = self.proc.wait()
            dur = time.time() - t0
            self.cfg["playtime"][name] = self.cfg["playtime"].get(name, 0) + dur
            self.cfg["sessions"].append([datetime.fromtimestamp(t0).isoformat(timespec="seconds"), round(dur), name])
            self.ui(self.log, f"=== Gra zakończona (kod {code}) ===")
            self.ui(self.set_status, "Gotowy")
            self.ui(self.deiconify)
            self.ui(self.refresh_instances)
            if code not in (0, None) and not stay:
                self.ui(self.crash_prompt, name, code)
        except Exception as e:
            self.busy_end("Błąd")
            self.ui(self.deiconify)
            self.err(e)


if __name__ == "__main__":
    _ag, _pn = None, None
    if len(sys.argv) >= 4 and sys.argv[1] == "--after-game":
        _ag = (sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 3 and sys.argv[1] == "--play":
        _pn = sys.argv[2]
    App(after_game=_ag, play_name=_pn).mainloop()
