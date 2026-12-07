"""Check this computer, install the engine, and remember where things go (standard library only).
Works on a Mac with Apple silicon and on Windows 10/11 (64-bit, x64).

  python3 setup.py check                # what this computer has, what is missing (with sizes), minimums
  python3 setup.py install --dry-run    # the commands install would run, nothing downloaded
  python3 setup.py install              # download and install the missing engine parts (ask the user first)
  python3 setup.py config               # show the settings
  python3 setup.py config --workspace "~/Desktop/Lecture Videos" [--engine PATH] [--characters PATH] [--chrome PATH]
(On Windows: py -3.12 setup.py ... in place of python3 setup.py ...)

The engine goes to engine.HOME (Mac: ~/Library/Application Support/lecture-video/engine, about 2.7 GB;
Windows: %LOCALAPPDATA%\\lecture-video\\engine, about 2 GB). Things that need the user's password,
an administrator or a click (Apple's command line tools, Rosetta, Homebrew, winget installs) are
never run here: check prints the command for the user to run.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402

REQ = engine.SKILL / "setup"
RHUBARB_URL = ("https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/"
               "Rhubarb-Lip-Sync-1.14.0-" + ("Windows" if engine.IS_WINDOWS else "macOS") + ".zip")
FACE_MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/"
                  "float16/latest/face_landmarker.task")
KOKORO_VOICES = ["af_heart", "af_bella", "af_sarah", "bf_emma", "am_michael", "am_fenrir", "am_puck",
                 "bm_george", "bm_fable"]
MIN = ({"build": 17763, "ram_gb": 8, "disk_gb": 10} if engine.IS_WINDOWS     # Windows 10 1809 or later
       else {"macos": 14, "ram_gb": 8, "disk_gb": 8})
TOTAL = "about 2.7 GB" if engine.VOICE_BACKEND == "mlx" else "about 2 GB"
# what each engine part takes on disk once installed (measured), for the user's go-ahead
SIZES = {"python": "about 70 MB", "voice": "about 650 MB", "video": "about 1.4 GB", "env": "about 1.5 GB",
         "kokoro": "about 340 MB" if engine.VOICE_BACKEND == "mlx" else "about 320 MB",
         "whisper": "about 150 MB", "rhubarb": "about 90 MB" if engine.IS_WINDOWS else "about 160 MB",
         "face": "about 4 MB", "ffmpeg": "about 150 MB with its libraries"}
REC = {"ram_gb": 16}


def sh(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except OSError:
        return 1, ""
    return r.returncode, r.stdout.strip()


def _windows_ram_gb():
    import ctypes

    class Mem(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + \
                   [(n, ctypes.c_ulonglong) for n in ("total", "avail", "tpage", "apage", "tvirt", "avirt", "aext")]
    m = Mem()
    m.dwLength = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.total / 2 ** 30


def machine():
    m = {"arch": platform.machine(), "chip": engine.chip() or "?"}
    if engine.IS_WINDOWS:
        v = sys.getwindowsversion()
        m["build"] = v.build
        m["os"] = f"Windows {'11' if v.build >= 22000 else '10'} (build {v.build})"
        m["ram_gb"] = _windows_ram_gb()
    else:
        m["macos"] = platform.mac_ver()[0] or "?"
        m["os"] = f"macOS {m['macos']}"
        m["ram_gb"] = int(sh(["sysctl", "-n", "hw.memsize"])[1] or 0) / 2 ** 30
    probe = engine.HOME if engine.HOME.exists() else Path.home()
    m["disk_gb"] = shutil.disk_usage(probe).free / 2 ** 30
    return m


def python_for_venv():
    """uv (it brings its own Python 3.12 if needed), else a Python 3.12 / 3.11 on this computer."""
    if shutil.which("uv"):
        return ["uv"]
    if engine.IS_WINDOWS:
        for v in ("-3.12", "-3.11"):
            if sh(["py", v, "-c", "print(1)"])[1] == "1":
                return ["py", v]
        return None
    for name in ("python3.12", "python3.11"):
        if shutil.which(name):
            return [name]
    code, out = sh(["python3", "-c", "import sys; print(sys.version_info[:2] in ((3, 11), (3, 12)))"])
    return ["python3"] if out == "True" else None


def tools():
    """Things outside the engine: (name, ok, what it is for, how the user gets it)."""
    ffmpeg = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    py = python_for_venv() is not None
    if engine.IS_WINDOWS:
        return [
            ("Python 3.12 or uv", py, "makes the Python environment and runs these scripts",
             "winget install Python.Python.3.12   (about 30 MB; or winget install astral-sh.uv)"),
            ("FFmpeg", ffmpeg, "audio and video",
             "winget install Gyan.FFmpeg   (about 200 MB; then restart Claude Code so it is found)"),
            ("Edge or Chrome", engine.CHROME.exists(), "draws the slides",
             "Microsoft Edge comes with Windows; or install Google Chrome"),
        ]
    rosetta = sh(["/usr/bin/arch", "-x86_64", "/usr/bin/true"])[0] == 0
    clt = sh(["xcode-select", "-p"])[0] == 0 and engine.SWIFTC.exists()
    return [
        ("Apple command line tools (swiftc)", clt, "finds the face in a new character's picture (Apple Vision)",
         "xcode-select --install   (a window opens; about 1-2 GB from Apple)"),
        ("Rosetta 2", rosetta, "runs Rhubarb Lip Sync, an Intel program",
         "softwareupdate --install-rosetta --agree-to-license   (asks for the password; small)"),
        ("Homebrew", bool(shutil.which("brew")), "installs FFmpeg",
         'see https://brew.sh (one command; asks for the password)'),
        ("FFmpeg", ffmpeg, "audio and video",
         "brew install ffmpeg   (" + SIZES["ffmpeg"] + "; setup.py install does it when Homebrew is there)"),
        ("Chrome, Chromium, Edge or Brave", engine.CHROME.exists(), "draws the slides",
         "install Google Chrome from https://www.google.com/chrome/ (about 600 MB)"),
        ("Python 3.11/3.12 or uv", py, "makes the two Python environments",
         "brew install uv   (small; uv then fetches Python 3.12 itself, " + SIZES["python"] + ")"),
    ]


def engine_parts():
    """(name, present, size, install step)."""
    e = engine
    kokoro = (e.HF_HOME / "hub" / e.KOKORO_REPO).exists()
    whisper = ("Whisper tiny (listens to the result, finds mispronounced words)", e.WHISPER.exists(),
               SIZES["whisper"], "whisper")
    rhubarb = ("Rhubarb Lip Sync 1.14 (mouth shapes)", e.RHUBARB.exists(), SIZES["rhubarb"], "rhubarb")
    if e.VOICE_BACKEND == "mlx":
        return [
            ("voice environment (mlx-audio, Kokoro, spaCy)", e.VOICE_PY.exists(), SIZES["voice"], "voice"),
            ("Kokoro voice model, 9 English voices", kokoro, SIZES["kokoro"], "kokoro"),
            ("video environment (OpenCV, librosa, PyTorch, transformers)", e.VIDEO_PY.exists(), SIZES["video"], "video"),
            whisper, rhubarb,
        ]
    return [
        ("Python environment (Kokoro on PyTorch, OpenCV, librosa, transformers, MediaPipe)",
         e.VOICE_PY.exists(), SIZES["env"], "env"),
        ("Kokoro voice model, 9 English voices", kokoro, SIZES["kokoro"], "kokoro"),
        whisper, rhubarb,
        ("MediaPipe face model (only for your own characters)", e.FACE_MODEL.exists(), SIZES["face"], "face"),
    ]


def check():
    m = machine()
    print(f"This computer: {m['chip']}, {m['ram_gb']:.0f} GB memory, {m['os']}, {m['disk_gb']:.0f} GB free disk")
    verdict = []
    if engine.IS_WINDOWS:
        print(f"Minimum:  Windows 10 or 11, 64-bit (x64), {MIN['ram_gb']} GB memory ({REC['ram_gb']} GB recommended), "
              f"{MIN['disk_gb']} GB free disk")
        if m["arch"].upper() not in ("AMD64", "X86_64"):
            verdict.append(f"NOT SUPPORTED: this is a {m['arch']} computer; the engine needs 64-bit Intel or AMD (x64)")
        if m["build"] < MIN["build"]:
            verdict.append("update Windows 10 to version 1809 or later")
    elif engine.IS_MAC:
        print(f"Minimum:  Apple silicon (M1 or later), {MIN['ram_gb']} GB memory ({REC['ram_gb']} GB recommended), "
              f"macOS {MIN['macos']} or later, {MIN['disk_gb']} GB free disk")
        major = int(m["macos"].split(".")[0]) if m["macos"][:1].isdigit() else 0
        if m["arch"] != "arm64":
            verdict.append("NOT SUPPORTED: the voice runs on Apple silicon only (MLX); an Intel Mac cannot run it")
        if major and major < MIN["macos"]:
            verdict.append(f"update macOS to {MIN['macos']} or later")
    else:
        verdict.append("NOT SUPPORTED: this works on a Mac with Apple silicon and on Windows 10/11")
    if m["ram_gb"] < MIN["ram_gb"]:
        verdict.append(f"too little memory ({m['ram_gb']:.0f} GB)")
    if m["disk_gb"] < MIN["disk_gb"]:
        verdict.append(f"free up disk space: about {MIN['disk_gb']} GB is needed (engine {TOTAL}, plus about "
                       "1 GB per lecture while it builds)")
    print("Verdict:  " + ("; ".join(verdict) if verdict else
                          "OK" + (" (it will be slower with less than 16 GB memory)" if m["ram_gb"] < REC["ram_gb"] else "")))
    rough = not engine.IS_MAC and engine.measured_speed() is None
    print(f"Speed:    a 5-minute lecture builds in about {max(2, round(engine.five_minute_build()))} minutes here"
          + (" (a rough guess until the engine is installed and has timed this computer)" if rough else "")
          + " (a new character's first build adds half a minute)")

    print("\nTools on this computer (the user installs these; some ask for the password or an administrator):")
    todo_user = []
    for name, ok, why, how in tools():
        print(f"  {'ok     ' if ok else 'MISSING'} {name}: {why}")
        if not ok:
            todo_user.append(f"{name}: {how}")
    print(f"\nEngine parts in {engine.HOME} (setup.py install downloads these):")
    need = []
    for name, ok, size, step in engine_parts():
        print(f"  {'ok     ' if ok else 'MISSING'} {name}  [{size}]")
        if not ok:
            need.append(step)
    if todo_user:
        print("\nFirst, the user runs (in " + ("a terminal: PowerShell or Command Prompt" if engine.IS_WINDOWS
                                               else "Terminal") + "):")
        for t in todo_user:
            print("  -", t)
    if need:
        print(f"\nThen setup.py install downloads: {', '.join(need)} ({TOTAL} in all when nothing is there yet; "
              "10-20 minutes on a good connection). Ask the user before running it.")
    if not todo_user and not need:
        print(f"\nEverything this skill needs is already on this computer: nothing to install or download "
              f"(the engine takes {TOTAL} in {engine.HOME}).")
    else:
        todo = ([f"{len(todo_user)} tool{'s' if len(todo_user) > 1 else ''} for the user to install"] if todo_user else []) + \
               ([f"{len(need)} engine part{'s' if len(need) > 1 else ''} for setup.py install to download"] if need else [])
        print("\nTo do before the first video: " + ", then ".join(todo) + ".")
    print(f"\nProjects go to {engine.WORKSPACE}; the user's own characters to {engine.CHARACTERS}.")
    return 0 if not (todo_user or need or verdict) else 1


def run(cmd, dry, env=None):
    print("$", " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd), flush=True)
    if not dry:
        subprocess.run([str(c) for c in cmd], check=True, env={**os.environ, **(env or {})})


def venv(path, req, dry):
    py = python_for_venv()
    if py is None:
        sys.exit("no Python 3.11/3.12 and no uv: " + ("winget install Python.Python.3.12" if engine.IS_WINDOWS
                                                       else "brew install uv") + ", then run this again")
    if py == ["uv"]:
        run(["uv", "venv", "--python", "3.12", path], dry)
        run(["uv", "pip", "install", "--python", engine.venv_python(path), "-r", req], dry)
    else:
        run([*py, "-m", "venv", path], dry)
        run([engine.venv_python(path), "-m", "pip", "install", "-r", req], dry)


def fetch(url, dest):
    """Download url to dest (standard library only, so no curl is needed)."""
    import urllib.request
    print(f"$ download {url}", flush=True)
    tmp = Path(str(dest) + ".part")
    with urllib.request.urlopen(url) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    tmp.replace(dest)


def install(dry):
    e = engine
    if e.IS_MAC and platform.machine() != "arm64":
        sys.exit("this needs a Mac with Apple silicon (M1 or later)")
    if e.IS_WINDOWS and platform.machine().upper() not in ("AMD64", "X86_64"):
        sys.exit("this needs 64-bit Windows on an Intel or AMD processor (x64)")
    if not (e.IS_MAC or e.IS_WINDOWS):
        sys.exit("this works on a Mac with Apple silicon and on Windows 10/11")
    if not dry:
        e.HOME.mkdir(parents=True, exist_ok=True)
    parts = {step: ok for _, ok, _, step in engine_parts()}
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        if e.IS_MAC and shutil.which("brew"):
            run(["brew", "install", "ffmpeg"], dry)
        elif e.IS_WINDOWS:
            print("FFmpeg is missing: the user runs  winget install Gyan.FFmpeg  and restarts Claude Code")
        else:
            print("FFmpeg is missing and Homebrew is not there: install Homebrew (https://brew.sh), then brew install ffmpeg")
    hf = {"HF_HOME": str(e.HF_HOME), "HF_HUB_DISABLE_TELEMETRY": "1"}
    if e.VOICE_BACKEND == "mlx":
        if not parts["voice"]:
            venv(e.VOICE_ENV, REQ / "requirements-voice.txt", dry)
        if not parts["kokoro"]:
            run([e.VOICE_PY, "-c", "from huggingface_hub import snapshot_download as s; s('mlx-community/Kokoro-82M-8bit')"],
                dry, env=hf)
        if not parts["video"]:
            venv(e.VIDEO_ENV, REQ / "requirements-video.txt", dry)
    else:
        if not parts["env"]:
            venv(e.VOICE_ENV, REQ / "requirements-windows.txt", dry)
        if not parts["kokoro"]:
            files = ["config.json", "kokoro-v1_0.pth"] + [f"voices/{v}.pt" for v in KOKORO_VOICES]
            run([e.VOICE_PY, "-c", f"from huggingface_hub import snapshot_download as s; "
                                   f"s('hexgrad/Kokoro-82M', allow_patterns={files!r})"], dry, env=hf)
        if not parts["face"]:
            if dry:
                print(f"$ download {FACE_MODEL_URL} -> {e.FACE_MODEL}")
            else:
                e.FACE_MODEL.parent.mkdir(parents=True, exist_ok=True)
                fetch(FACE_MODEL_URL, e.FACE_MODEL)
    if not parts["whisper"]:
        run([e.VIDEO_PY, "-c", f"from huggingface_hub import snapshot_download as s; "
                               f"s('openai/whisper-tiny', local_dir={str(e.WHISPER)!r})"], dry,
            env={"HF_HUB_DISABLE_TELEMETRY": "1"})
    if not parts["rhubarb"]:
        if dry:
            print(f"$ download {RHUBARB_URL} -> {e.RHUBARB.parent}")
        else:
            with tempfile.TemporaryDirectory() as tmp:
                z = Path(tmp) / "rhubarb.zip"
                fetch(RHUBARB_URL, z)
                with zipfile.ZipFile(z) as zf:
                    zf.extractall(tmp)
                src = next(Path(tmp).glob("Rhubarb-Lip-Sync-*"))
                if e.RHUBARB.parent.exists():
                    shutil.rmtree(e.RHUBARB.parent)
                e.RHUBARB.parent.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(e.RHUBARB.parent))
                if not e.IS_WINDOWS:
                    e.RHUBARB.chmod(0o755)
    if not dry and not e.IS_MAC:
        f = e.measured_speed()                       # time this computer once, for the build estimates
        if f:
            print(f"this computer builds about {f:.1f} times slower than an Apple M5")
    print("\n" + ("(dry run: nothing was downloaded)" if dry else "done. Check again with: setup.py check"))


def config(a):
    cfg = engine._config()
    for k in ("engine", "workspace", "characters", "chrome"):
        v = getattr(a, k)
        if v:
            cfg[k] = str(Path(v).expanduser())
    if any(getattr(a, k) for k in ("engine", "workspace", "characters", "chrome")):
        engine.CONFIG.parent.mkdir(parents=True, exist_ok=True)
        engine.CONFIG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
        print("saved", engine.CONFIG)
    print(json.dumps(cfg, indent=1) if cfg else "(defaults)")
    print("engine:", engine.setting("engine", engine.HOME))
    print("workspace:", engine.setting("workspace", engine.WORKSPACE))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    i = sub.add_parser("install")
    i.add_argument("--dry-run", action="store_true")
    c = sub.add_parser("config")
    for k in ("engine", "workspace", "characters", "chrome"):
        c.add_argument("--" + k)
    a = ap.parse_args()
    if a.cmd == "check":
        sys.exit(check())
    if a.cmd == "install":
        install(a.dry_run)
    if a.cmd == "config":
        config(a)


if __name__ == "__main__":
    main()
