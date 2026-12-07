"""Check this Mac, install the engine, and remember where things go (standard library only).

  python3 setup.py check                # what this Mac has, what is missing (with download sizes), minimums
  python3 setup.py install --dry-run    # the commands install would run, nothing downloaded
  python3 setup.py install              # download and install the missing engine parts (ask the user first)
  python3 setup.py config               # show the settings
  python3 setup.py config --workspace "~/Desktop/Lecture Videos" [--engine PATH] [--characters PATH] [--chrome PATH]

The engine (about 2.7 GB) goes to engine.HOME, by default ~/Library/Application Support/lecture-video/engine.
Things that need the user's password or a click (Apple's command line tools, Rosetta, Homebrew, a
browser) are never run here: check prints the command for the user to run.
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
               "Rhubarb-Lip-Sync-1.14.0-macOS.zip")
MIN = {"macos": 14, "ram_gb": 8, "disk_gb": 8}
REC = {"ram_gb": 16}
# what each engine part takes on disk once installed (measured), for the user's go-ahead
SIZES = {"python": "about 70 MB", "voice": "about 650 MB", "video": "about 1.4 GB", "kokoro": "about 340 MB",
         "whisper": "about 150 MB", "rhubarb": "about 160 MB", "ffmpeg": "about 150 MB with its libraries"}


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def machine():
    m = {"macos": platform.mac_ver()[0] or "?", "arch": platform.machine(), "chip": engine.chip() or "?"}
    m["ram_gb"] = int(sh(["sysctl", "-n", "hw.memsize"])[1] or 0) / 2 ** 30
    probe = engine.HOME if engine.HOME.exists() else Path.home()
    m["disk_gb"] = shutil.disk_usage(probe).free / 2 ** 30
    m["cores"] = sh(["sysctl", "-n", "hw.perflevel0.physicalcpu"])[1] or sh(["sysctl", "-n", "hw.physicalcpu"])[1]
    return m


def python_for_venv():
    """uv (it brings its own Python 3.12 if needed), else a python3.12 / 3.11 on the PATH."""
    if shutil.which("uv"):
        return "uv"
    for name in ("python3.12", "python3.11"):
        if shutil.which(name):
            return name
    code, out = sh(["python3", "-c", "import sys; print(sys.version_info[:2] in ((3, 11), (3, 12)))"])
    return "python3" if out == "True" else None


def tools():
    """Things outside the engine: (name, ok, what it is for, how the user gets it)."""
    rosetta = sh(["/usr/bin/arch", "-x86_64", "/usr/bin/true"])[0] == 0
    clt = sh(["xcode-select", "-p"])[0] == 0 and engine.SWIFTC.exists()
    py = python_for_venv()
    return [
        ("Apple command line tools (swiftc)", clt, "finds the face in a character picture (Apple Vision)",
         "xcode-select --install   (a window opens; about 1-2 GB from Apple)"),
        ("Rosetta 2", rosetta, "runs Rhubarb Lip Sync, an Intel program",
         "softwareupdate --install-rosetta --agree-to-license   (asks for the password; small)"),
        ("Homebrew", bool(shutil.which("brew")), "installs FFmpeg",
         'see https://brew.sh (one command; asks for the password)'),
        ("FFmpeg", bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "audio and video",
         "brew install ffmpeg   (" + SIZES["ffmpeg"] + "; setup.py install does it when Homebrew is there)"),
        ("Chrome, Chromium, Edge or Brave", engine.CHROME.exists(), "draws the slides",
         "install Google Chrome from https://www.google.com/chrome/ (about 600 MB)"),
        ("Python 3.11/3.12 or uv", py is not None, "makes the two Python environments",
         "brew install uv   (small; uv then fetches Python 3.12 itself, " + SIZES["python"] + ")"),
    ]


def engine_parts():
    """(name, present, size, install step)."""
    e = engine
    return [
        ("voice environment (mlx-audio, Kokoro, spaCy)", e.VOICE_PY.exists(), SIZES["voice"], "voice"),
        ("Kokoro voice model, 9 English voices", (e.HF_HOME / "hub" / e.KOKORO_REPO).exists(), SIZES["kokoro"], "kokoro"),
        ("video environment (OpenCV, librosa, PyTorch, transformers)", e.VIDEO_PY.exists(), SIZES["video"], "video"),
        ("Whisper tiny (listens to the result, finds mispronounced words)", e.WHISPER.exists(), SIZES["whisper"], "whisper"),
        ("Rhubarb Lip Sync 1.14 (mouth shapes)", e.RHUBARB.exists(), SIZES["rhubarb"], "rhubarb"),
    ]


def check():
    m = machine()
    major = int(m["macos"].split(".")[0]) if m["macos"][0].isdigit() else 0
    apple = m["arch"] == "arm64"
    print(f"This Mac: {m['chip']}, {m['ram_gb']:.0f} GB memory, macOS {m['macos']}, "
          f"{m['disk_gb']:.0f} GB free disk")
    print(f"Minimum:  Apple silicon (M1 or later), {MIN['ram_gb']} GB memory ({REC['ram_gb']} GB recommended), "
          f"macOS {MIN['macos']} or later, {MIN['disk_gb']} GB free disk")
    verdict = []
    if not apple:
        verdict.append("NOT SUPPORTED: the voice runs on Apple silicon only (MLX); an Intel Mac cannot run it")
    if major and major < MIN["macos"]:
        verdict.append(f"update macOS to {MIN['macos']} or later")
    if m["ram_gb"] < MIN["ram_gb"]:
        verdict.append(f"too little memory ({m['ram_gb']:.0f} GB)")
    if m["disk_gb"] < MIN["disk_gb"]:
        verdict.append(f"free up disk space: about {MIN['disk_gb']} GB is needed (engine 2.7 GB, plus about "
                       "1 GB per lecture while it builds)")
    print("Verdict:  " + ("; ".join(verdict) if verdict else
                          "OK" + (" (it will be slower with less than 16 GB memory)" if m["ram_gb"] < REC["ram_gb"] else "")))
    f = engine.speed_factor()
    print(f"Speed:    a 5-minute lecture builds in about {max(2, round(3 * f))} minutes here "
          f"(the first build of a presenter adds half a minute)")

    print("\nTools on this Mac (the user installs these; some ask for the password):")
    todo_user = []
    for name, ok, why, how in tools():
        print(f"  {'ok     ' if ok else 'MISSING'} {name}: {why}")
        if not ok:
            todo_user.append(f"{name}: {how}")
    print(f"\nEngine parts in {engine.HOME} (setup.py install downloads these):")
    need = []
    for name, ok, size, step in engine_parts():
        print(f"  {'ok     ' if ok else 'MISSING'} {name}" + ("" if ok else f"  [{size}]"))
        if not ok:
            need.append(step)
    if todo_user:
        print("\nFirst, the user runs (in Terminal):")
        for t in todo_user:
            print("  -", t)
    if need:
        print(f"\nThen setup.py install downloads: {', '.join(need)} (about 2.7 GB in all when nothing is there yet; "
              "10-20 minutes on a good connection). Ask the user before running it.")
    if not todo_user and not need:
        print("\nEverything is installed.")
    print(f"\nProjects go to {engine.WORKSPACE}; the user's own characters to {engine.CHARACTERS}.")
    return 0 if not (todo_user or need or verdict) else 1


def run(cmd, dry, env=None):
    print("$", " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd), flush=True)
    if not dry:
        subprocess.run([str(c) for c in cmd], check=True, env={**os.environ, **(env or {})})


def venv(path, req, dry):
    py = python_for_venv()
    if py is None:
        sys.exit("no Python 3.11/3.12 and no uv: brew install uv, then run this again")
    if py == "uv":
        run(["uv", "venv", "--python", "3.12", path], dry)
        run(["uv", "pip", "install", "--python", path / "bin" / "python", "-r", req], dry)
    else:
        run([py, "-m", "venv", path], dry)
        run([path / "bin" / "python", "-m", "pip", "install", "-r", req], dry)


def install(dry):
    e = engine
    if platform.machine() != "arm64":
        sys.exit("this needs a Mac with Apple silicon (M1 or later)")
    if not dry:
        e.HOME.mkdir(parents=True, exist_ok=True)
    parts = {step: ok for _, ok, _, step in engine_parts()}
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        if shutil.which("brew"):
            run(["brew", "install", "ffmpeg"], dry)
        else:
            print("FFmpeg is missing and Homebrew is not there: install Homebrew (https://brew.sh), then brew install ffmpeg")
    if not parts["voice"]:
        venv(e.HOME / ".venv-voice", REQ / "requirements-voice.txt", dry)
    if not parts["kokoro"]:
        run([e.VOICE_PY, "-c", "from huggingface_hub import snapshot_download as s; s('mlx-community/Kokoro-82M-8bit')"],
            dry, env={"HF_HOME": str(e.HF_HOME)})
    if not parts["video"]:
        venv(e.HOME / ".venv-lipsync", REQ / "requirements-video.txt", dry)
    if not parts["whisper"]:
        run([e.VIDEO_PY, "-c", f"from huggingface_hub import snapshot_download as s; "
                               f"s('openai/whisper-tiny', local_dir={str(e.WHISPER)!r})"], dry)
    if not parts["rhubarb"]:
        print(f"$ download {RHUBARB_URL} -> {e.RHUBARB.parent}", flush=True)
        if not dry:
            with tempfile.TemporaryDirectory() as tmp:
                z = Path(tmp) / "rhubarb.zip"
                subprocess.run(["curl", "-fL", "--progress-bar", "-o", str(z), RHUBARB_URL], check=True)
                with zipfile.ZipFile(z) as zf:
                    zf.extractall(tmp)
                src = next(Path(tmp).glob("Rhubarb-Lip-Sync-*"))
                if e.RHUBARB.parent.exists():
                    shutil.rmtree(e.RHUBARB.parent)
                shutil.move(str(src), str(e.RHUBARB.parent))
                e.RHUBARB.chmod(0o755)
    print("\n" + ("(dry run: nothing was downloaded)" if dry else "done. Check again with: python3 setup.py check"))


def config(a):
    cfg = engine._config()
    for k in ("engine", "workspace", "characters", "chrome"):
        v = getattr(a, k)
        if v:
            cfg[k] = str(Path(v).expanduser())
    if any(getattr(a, k) for k in ("engine", "workspace", "characters", "chrome")):
        engine.CONFIG.parent.mkdir(parents=True, exist_ok=True)
        engine.CONFIG.write_text(json.dumps(cfg, indent=1))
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
