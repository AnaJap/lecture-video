"""Where everything lives: the engine (Python environments, models, tools), the user's projects and
characters, and the caches (standard library only). Works on macOS (Apple silicon) and Windows 10/11.

The engine holds the heavy parts that are not part of the skill (scripts/setup.py installs them):
  on a Mac (the voice runs on Apple's MLX):
    .venv-voice     mlx-audio + Kokoro (text to speech)          -> make_voice.py
    .venv-lipsync   numpy, opencv, librosa, transformers, torch  -> assemble.py, picture/, check.py
    models/hf       Hugging Face cache (Kokoro-82M-8bit with all its voices)
  on Windows (the voice runs on PyTorch; one environment for everything):
    .venv           kokoro, torch (CPU), opencv, librosa, transformers, mediapipe
    models/hf       Hugging Face cache (hexgrad/Kokoro-82M with the 9 voices)
    models/face_landmarker.task   MediaPipe face points, for the user's own characters
  everywhere:
    models/whisper-tiny                                          -> check.py
    tools/rhubarb/rhubarb[.exe]   Rhubarb Lip Sync 1.14

Settings come from environment variables, then the config file (scripts/setup.py config ... writes
it: ~/.config/lecture-video/config.json, on Windows %APPDATA%\\lecture-video\\config.json), then
the defaults:
  engine      LECTURE_VIDEO_ENGINE      Mac: ~/Library/Application Support/lecture-video/engine
                                        Windows: %LOCALAPPDATA%\\lecture-video\\engine
  workspace   LECTURE_VIDEO_WORKSPACE   <Desktop>/Lecture Videos   (new projects go here)
  characters  LECTURE_VIDEO_CHARACTERS  <workspace>/characters     (the user's own presenters)
  chrome      LECTURE_VIDEO_CHROME      Chrome, Edge, Chromium or Brave, whichever is installed
For testing one platform's parts on another: LECTURE_VIDEO_VOICE_BACKEND (mlx or torch) and
LECTURE_VIDEO_FACE_FINDER (vision or mediapipe).

  python3 engine.py      # show what is found and what is missing (Windows: py -3.12 engine.py)
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
IS_MAC = sys.platform == "darwin"
IS_WINDOWS = sys.platform == "win32"
EXE = ".exe" if IS_WINDOWS else ""

# every script prints and reads UTF-8 (IPA in lecture.json, "·" and "→" in messages), on Windows too
os.environ.setdefault("PYTHONUTF8", "1")            # for the programs these scripts start
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


if IS_WINDOWS:   # tools installed with winget or Chocolatey after this terminal opened: not on its PATH yet
    _more = [Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Microsoft" / "WinGet" / "Links",
             Path(os.environ.get("PROGRAMDATA") or "C:/ProgramData") / "chocolatey" / "bin",
             Path.home() / ".local" / "bin"]
    os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", "")] + [str(p) for p in _more if p.is_dir()])


def _env_dir(var, fallback):
    v = os.environ.get(var)
    return Path(v) if v else Path.home() / fallback


if IS_WINDOWS:
    _LOCAL = _env_dir("LOCALAPPDATA", "AppData/Local") / "lecture-video"
    CONFIG = _env_dir("APPDATA", "AppData/Roaming") / "lecture-video" / "config.json"
    DEFAULT_ENGINE, CACHE = _LOCAL / "engine", _LOCAL / "cache"
elif IS_MAC:
    CONFIG = Path.home() / ".config" / "lecture-video" / "config.json"
    DEFAULT_ENGINE = Path.home() / "Library" / "Application Support" / "lecture-video" / "engine"
    CACHE = Path.home() / "Library" / "Caches" / "lecture-video"
else:                                                # other systems: the usual XDG places (not supported yet)
    CONFIG = _env_dir("XDG_CONFIG_HOME", ".config") / "lecture-video" / "config.json"
    DEFAULT_ENGINE = _env_dir("XDG_DATA_HOME", ".local/share") / "lecture-video" / "engine"
    CACHE = _env_dir("XDG_CACHE_HOME", ".cache") / "lecture-video"


def _config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def setting(key, default):
    v = os.environ.get("LECTURE_VIDEO_" + key.upper()) or _config().get(key)
    return Path(v).expanduser() if v else Path(default).expanduser()


def desktop():
    """The user's Desktop folder (on Windows it is often moved, e.g. into OneDrive)."""
    if IS_WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return Path(os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0]))
        except OSError:
            pass
    return Path.home() / "Desktop"


def _browsers():
    if IS_WINDOWS:
        roots = [os.environ.get(v) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        rels = ["Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe",
                "Chromium/Application/chrome.exe", "BraveSoftware/Brave-Browser/Application/brave.exe"]
        return [str(Path(r) / rel) for rel in rels for r in roots if r]
    if IS_MAC:
        return ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    return [w for w in (shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser",
                                                  "microsoft-edge")) if w]


BROWSERS = _browsers()
HOME = setting("engine", DEFAULT_ENGINE)
WORKSPACE = setting("workspace", desktop() / "Lecture Videos")
CHROME = setting("chrome", next((b for b in BROWSERS if Path(b).is_file()), BROWSERS[0] if BROWSERS else "chrome"))
# presenters: the pictures that come with the skill, and the user's own (theirs win on a name clash)
BUNDLED_CHARACTERS = SKILL / "characters"
BUNDLED_FACES = BUNDLED_CHARACTERS / "faces"         # face points + cut-out of the bundled pictures, made once
CHARACTERS = setting("characters", WORKSPACE / "characters")
CHARACTER_DIRS = [CHARACTERS, BUNDLED_CHARACTERS]

# the voice: Kokoro on Apple's MLX on a Mac, on PyTorch elsewhere (the same model and voices)
VOICE_BACKEND = os.environ.get("LECTURE_VIDEO_VOICE_BACKEND") or ("mlx" if IS_MAC else "torch")
# a new character's face: Apple Vision on a Mac, MediaPipe elsewhere
FACE_FINDER = os.environ.get("LECTURE_VIDEO_FACE_FINDER") or ("vision" if IS_MAC else "mediapipe")


def venv_python(venv):
    return venv / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")


if VOICE_BACKEND == "mlx":                           # mlx-audio's pins need an environment of their own
    VOICE_ENV, VIDEO_ENV = HOME / ".venv-voice", HOME / ".venv-lipsync"
else:                                                # PyTorch Kokoro shares torch with the rest
    VOICE_ENV = VIDEO_ENV = HOME / ".venv"
VOICE_PY, VIDEO_PY = venv_python(VOICE_ENV), venv_python(VIDEO_ENV)
HF_HOME = HOME / "models" / "hf"
WHISPER = HOME / "models" / "whisper-tiny"
FACE_MODEL = HOME / "models" / "face_landmarker.task"
RHUBARB = HOME / "tools" / "rhubarb" / ("rhubarb" + EXE)
SWIFTC = Path(shutil.which("swiftc") or "/usr/bin/swiftc")
KOKORO_REPO = "models--mlx-community--Kokoro-82M-8bit" if VOICE_BACKEND == "mlx" else "models--hexgrad--Kokoro-82M"

NEEDS = {
    "slides": [("Chrome or Edge (or Chromium, Brave)", CHROME)],
    "voice": [("voice environment", VOICE_PY), ("Kokoro voice model", HF_HOME / "hub" / KOKORO_REPO)],
    "video": [("video environment", VIDEO_PY), ("Rhubarb Lip Sync", RHUBARB)],
    "check": [("video environment", VIDEO_PY), ("Whisper tiny", WHISPER)],
    # only for a picture without ready face files (the bundled presenters have them)
    "picture": [("video environment", VIDEO_PY)] + (
        [("Swift compiler (Apple command line tools)", SWIFTC)] if FACE_FINDER == "vision"
        else [("MediaPipe face model", FACE_MODEL)]),
}


def chip():
    """'Apple M3 Pro', '12th Gen Intel(R) Core(TM) i7-1255U' etc. ('' when unknown)."""
    try:
        if IS_MAC:
            r = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
            return r.stdout.strip()
        if IS_WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except (OSError, IndexError):
        pass
    return ""


# a small piece of the presenter animation (warping and blurring a 1024 px picture), timed; on the
# Apple M5 the build timings were measured on, it takes BENCH_M5 seconds
BENCH = r"""
import time, numpy as np, cv2
img = np.random.default_rng(0).integers(0, 255, (1024, 1024, 4), dtype=np.uint8)
yy, xx = np.mgrid[0:1024, 0:1024].astype(np.float32)
best = 1e9
for rep in range(3):
    t = time.perf_counter()
    for i in range(100):
        out = cv2.remap(img, xx + np.sin(yy / 40 + i) * 3, yy + np.cos(xx / 50 + i) * 2, cv2.INTER_LINEAR)
        out = cv2.GaussianBlur(out, (5, 5), 0)
    best = min(best, time.perf_counter() - t)
print(best)
"""
BENCH_M5 = 0.33


def measured_speed():
    """How much slower than the M5 this computer runs BENCH (cached), or None before the engine is installed."""
    f = CACHE / "speed.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("python") == str(VIDEO_PY):
            return d["factor"]
    except (OSError, ValueError, KeyError):
        pass
    if not VIDEO_PY.exists():
        return None
    r = subprocess.run([str(VIDEO_PY), "-c", BENCH], capture_output=True, text=True)
    try:
        factor = round(min(8.0, max(0.8, float(r.stdout.strip()) / BENCH_M5)), 2)
    except ValueError:
        return None
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"factor": factor, "python": str(VIDEO_PY), "chip": chip()}), encoding="utf-8")
    return factor


def speed_factor():
    """How much longer a build takes here than on the Apple M5 the timings were measured on."""
    import re
    c = chip()
    m = re.search(r"Apple M(\d+)", c)
    if m:
        f = {1: 2.2, 2: 1.8, 3: 1.4, 4: 1.15}.get(int(m.group(1)), 1.0)
        return f * (0.85 if re.search(r"Pro|Max|Ultra", c) else 1.0)
    return measured_speed() or 3.0                   # not yet measured: a cautious guess


def build_seconds(states, beats, dur, prepared=True):
    """Seconds per build step here, for a lecture with `states` slide states, `beats` sentences and a
    video `dur` seconds long: measured on an Apple M5 and scaled by speed_factor(). Away from a Mac
    the voice and the check (PyTorch, on all the processor's cores) slow down less than the
    slides and the animation: by the factor's square root (measured on GitHub's Windows computer)."""
    f = speed_factor()
    g = f if IS_MAC else f ** 0.5
    voice = 0.3 * beats + 3 if VOICE_BACKEND == "mlx" else 0.6 * beats + 25
    return {"slides": (0.3 * states + 2) * f, "deck": 3 * f, "presenter": 0 if prepared else 30 * f,
            "voice": voice * g, "video": (0.33 * dur + 0.08 * beats + 10) * f, "check": 30 * g}


def five_minute_build():
    """Minutes a typical 5-minute lecture (50 sentences, 45 slide states) takes to build here."""
    est = build_seconds(45, 50, 300)
    return sum(v for k, v in est.items() if k not in ("deck", "presenter")) / 60


def missing(steps):
    out = []
    for step in steps:
        for label, p in NEEDS.get(step, []):
            if not p.exists():
                out.append(f"{step}: {label} not found at {p}")
    return out


if __name__ == "__main__":
    print("engine:    ", HOME)
    print("workspace: ", WORKSPACE)
    print("characters:", " + ".join(str(d) for d in CHARACTER_DIRS))
    print("cache:     ", CACHE)
    print("voice:     ", VOICE_BACKEND, "   face finder:", FACE_FINDER)
    gaps = missing(NEEDS)
    for step, items in NEEDS.items():
        for label, p in items:
            print(f"  {'ok     ' if p.exists() else 'MISSING'} {step:7s} {label}: {p}")
    if gaps:
        print("\nTo install what is missing: setup.py check, then setup.py install")
    raise SystemExit(1 if gaps else 0)
