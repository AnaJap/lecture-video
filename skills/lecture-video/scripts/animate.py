"""What every presenter video shares (used by picture/puppet.py, picture/prepare.py and assemble.py):
the output size, the mint circle behind the presenter, and Rhubarb lip-sync cues for each beat."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import engine

RHUBARB = engine.RHUBARB
FPS = 25
SIZE = 560                     # presenter video, square px, in the bottom-right corner of the slides
BACKDROP = (0xEA, 0xF1, 0xDD)  # BGR of #DDF1EA, a soft mint circle behind the presenter (the default theme's)


# ---------- lip-sync cues ----------
def mouth_cues(beats, timeline, voice_dir: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)

    def one(i):
        wav = voice_dir / f"{i:02d}.wav"
        js = out / f"{i:02d}.json"
        txt = out / f"{i:02d}.txt"
        if (not js.exists() or js.stat().st_mtime < wav.stat().st_mtime
                or not txt.exists() or txt.read_text(encoding="utf-8") != beats[i]["text"]):
            pcm = out / f"{i:02d}_16k.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", str(pcm)], check=True)
            txt.write_text(beats[i]["text"], encoding="utf-8")
            subprocess.run([str(RHUBARB), "--quiet", "-f", "json", "--extendedShapes", "GHX",
                            "-d", str(txt), "-o", str(js), str(pcm)], check=True)
            pcm.unlink()
        return json.loads(js.read_text(encoding="utf-8"))["mouthCues"]

    with ThreadPoolExecutor(8) as ex:
        per_beat = list(ex.map(one, range(len(beats))))
    cues = []
    for (start, _, _), rc in zip(timeline, per_beat):
        cues += [(start + c["start"], start + c["end"], c["value"]) for c in rc if c["value"] != "X"]
    return cues


# ---------- images (premultiplied alpha, float32, SIZE x SIZE) ----------
def over(top, bottom):
    return top + bottom * (1.0 - top[..., 3:4])


def backdrop(bgr=None):
    """The circle behind the presenter, in the theme's colour (theme.backdrop_bgr), by default mint."""
    big = np.zeros((800, 800, 4), np.uint8)
    cv2.circle(big, (400, 470), 330, (*(bgr or BACKDROP), 255), -1, lineType=cv2.LINE_AA)
    im = cv2.resize(big, (SIZE, SIZE), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    im[..., :3] *= im[..., 3:4]
    return im
