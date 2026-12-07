"""Where everything lives: the engine (Python environments, models, tools), the user's projects and
characters, and the caches (standard library only).

The engine holds the heavy parts that are not part of the skill (scripts/setup.py installs them):
  .venv-voice     mlx-audio + Kokoro (text to speech)          -> make_voice.py
  .venv-lipsync   numpy, opencv, librosa, transformers, torch  -> assemble.py, picture/, check.py
  models/hf       Hugging Face cache (Kokoro-82M-8bit with all its voices)
  models/whisper-tiny                                          -> check.py
  tools/rhubarb/rhubarb   Rhubarb Lip Sync 1.14 (Intel build, runs with Rosetta)

Settings come from environment variables, then ~/.config/lecture-video/config.json
(scripts/setup.py config ... writes it), then the defaults:
  engine      LECTURE_VIDEO_ENGINE      ~/Library/Application Support/lecture-video/engine
  workspace   LECTURE_VIDEO_WORKSPACE   ~/Desktop/Lecture Videos   (new projects go here)
  characters  LECTURE_VIDEO_CHARACTERS  <workspace>/characters     (the user's own presenters)
  chrome      LECTURE_VIDEO_CHROME      Google Chrome, Chromium, Edge or Brave, whichever is installed

  python3 engine.py      # show what is found and what is missing
"""
import json
import os
import shutil
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
CONFIG = Path.home() / ".config" / "lecture-video" / "config.json"


def _config():
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {}


def setting(key, default):
    v = os.environ.get("LECTURE_VIDEO_" + key.upper()) or _config().get(key)
    return Path(v).expanduser() if v else Path(default).expanduser()


BROWSERS = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]

HOME = setting("engine", Path.home() / "Library" / "Application Support" / "lecture-video" / "engine")
WORKSPACE = setting("workspace", Path.home() / "Desktop" / "Lecture Videos")
CHROME = setting("chrome", next((b for b in BROWSERS if Path(b).exists()), BROWSERS[0]))
CACHE = Path.home() / "Library" / "Caches" / "lecture-video"
# presenters: the pictures that come with the skill, and the user's own (theirs win on a name clash)
BUNDLED_CHARACTERS = SKILL / "characters"
CHARACTERS = setting("characters", WORKSPACE / "characters")
CHARACTER_DIRS = [CHARACTERS, BUNDLED_CHARACTERS]

VOICE_PY = HOME / ".venv-voice" / "bin" / "python"
VIDEO_PY = HOME / ".venv-lipsync" / "bin" / "python"
HF_HOME = HOME / "models" / "hf"
WHISPER = HOME / "models" / "whisper-tiny"
RHUBARB = HOME / "tools" / "rhubarb" / "rhubarb"
SWIFTC = Path(shutil.which("swiftc") or "/usr/bin/swiftc")
KOKORO_REPO = "models--mlx-community--Kokoro-82M-8bit"

NEEDS = {
    "slides": [("Chrome (or Chromium, Edge, Brave)", CHROME)],
    "voice": [("voice environment", VOICE_PY), ("Kokoro voice model", HF_HOME / "hub" / KOKORO_REPO)],
    "video": [("video environment", VIDEO_PY), ("Rhubarb Lip Sync", RHUBARB)],
    "check": [("video environment", VIDEO_PY), ("Whisper tiny", WHISPER)],
    "picture": [("video environment", VIDEO_PY), ("Swift compiler (Apple command line tools)", SWIFTC)],
}


def chip():
    """'Apple M3 Pro' etc. ('' when unknown)."""
    import subprocess
    r = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
    return r.stdout.strip()


def speed_factor():
    """How much longer a build takes here than on the Apple M5 the timings were measured on."""
    import re
    c = chip()
    m = re.search(r"Apple M(\d+)", c)
    if not m:
        return 3.0                                   # Intel or unknown: much slower, if it runs at all
    f = {1: 2.2, 2: 1.8, 3: 1.4, 4: 1.15}.get(int(m.group(1)), 1.0)
    return f * (0.85 if re.search(r"Pro|Max|Ultra", c) else 1.0)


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
    gaps = missing(NEEDS)
    for step, items in NEEDS.items():
        for label, p in items:
            print(f"  {'ok     ' if p.exists() else 'MISSING'} {step:7s} {label}: {p}")
    if gaps:
        print("\nTo install what is missing: python3 scripts/setup.py check, then setup.py install")
    raise SystemExit(1 if gaps else 0)
