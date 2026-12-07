"""Check a built lecture (run in the video environment):

  <engine>/.venv-lipsync/bin/python check.py LECTURE.json --build BUILD --video OUT.mp4

1. Pronunciation: Whisper transcribes every beat; beats whose words differ from the text are listed
   (fix them with "say" or "phonemes" in lecture.json, or reword the sentence).
2. BUILD/check/slides_sheet.jpg: one frame per slide state, to look at layout, fit and highlights.
3. BUILD/check/presenter_sheet.jpg: close-ups of the presenter at telling moments (the lead-in, a
   pause after a happy line, a section break, the end), to look at the face.
Writes BUILD/check/report.txt and prints it.
"""
import argparse
import difflib
import json
import re
import subprocess
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402

warnings.filterwarnings("ignore")
DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
SAME = [("behaviour", "behavior"), ("colour", "color"), ("okay", "ok"), ("for", "four"), ("to", "two")]


def letters(text):
    """Text reduced to letters, so 'try cast' == 'TryCast' and '1.3' == 'one point three'."""
    t = text.lower()
    t = re.sub(r"(\d)\.(\d)", r"\1 point \2", t)
    t = re.sub(r"(?<=\w)\.(?=\w)", " dot ", t)
    t = re.sub(r"\d", lambda m: " " + DIGITS[int(m.group())] + " ", t)
    for a, b in SAME:
        t = re.sub(rf"\b{a}\b", b, t)
    return re.sub(r"[^a-z]", "", t)


def frame_at(video, t, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(out)], check=True)
    return cv2.imread(str(out))


def sheet(tiles, cols, path):
    h, w = tiles[0][0].shape[:2]
    rows = (len(tiles) + cols - 1) // cols
    canvas = np.full((rows * (h + 34), cols * w, 3), 245, np.uint8)
    for i, (im, label) in enumerate(tiles):
        r, c = divmod(i, cols)
        y, x = r * (h + 34), c * w
        canvas[y:y + h, x:x + w] = im
        cv2.putText(canvas, label[:48], (x + 6, y + h + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 40, 40), 1, cv2.LINE_AA)
    cv2.imwrite(str(path), canvas, [cv2.IMWRITE_JPEG_QUALITY, 88])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lecture")
    ap.add_argument("--build", required=True)
    ap.add_argument("--video", required=True)
    args = ap.parse_args()
    build, video = Path(args.build), Path(args.video)
    tl = json.loads((build / "timeline.json").read_text(encoding="utf-8"))
    beats = tl["beats"]
    out = build / "check"
    out.mkdir(exist_ok=True)
    report = [f"video: {video.name}, {tl['total']:.1f} s ({tl['total'] / 60:.1f} min), {len(beats)} beats, voice {tl['voice']}"]

    # 1. pronunciation
    from transformers import pipeline
    import librosa
    sys.path.insert(0, str(engine.SCRIPTS))
    asr = pipeline("automatic-speech-recognition", model=str(engine.WHISPER))
    voice_dir = build / "voice" / tl["voice"]
    flagged = []
    for b in beats:
        y, _ = librosa.load(str(voice_dir / f"{b['i']:02d}.wav"), sr=16000)
        heard = asr(y, generate_kwargs={"language": "en"})["text"].strip()
        score = difflib.SequenceMatcher(None, letters(b["text"]), letters(heard), autojunk=False).ratio()
        if score < 0.9:
            flagged.append(f"  beat {b['i']:02d} ({score:.2f}) wrote: {b['text']}\n               heard: {heard}")
    report.append(f"pronunciation: {len(beats) - len(flagged)} of {len(beats)} beats heard as written"
                  + ("" if not flagged else "; check these (Whisper tiny also mishears names and code words):"))
    report += flagged

    # 2. one frame per slide state
    tiles, seen = [], set()
    for b in beats:
        key = (b["slide"], b["show"])
        if key in seen:
            continue
        seen.add(key)
        im = frame_at(video, b["start"] + min(1.0, b["dur"] / 2), out / "_f.png")
        tiles.append((cv2.resize(im, (480, 270), interpolation=cv2.INTER_AREA), f"{b['i']:02d} {b['slide']} {b['show']}"))
    sheet(tiles, 4, out / "slides_sheet.jpg")

    # 3. presenter close-ups
    moments = [(0.5, "lead-in smile")]
    done = set()
    for b in beats:
        if b["emo"] == "happy" and "happy pause" not in done and b["pause"] >= 0.5:
            done.add("happy pause")
            moments.append((b["start"] + b["dur"] + min(0.6, b["pause"] * 0.7), "happy pause"))
        if b["slide_type"] == "section" and "section" not in done:
            done.add("section")
            moments.append((b["slide_from"] + 0.4, "section break"))
    moments.append((tl["total"] - 0.5, "end hold"))
    tiles = []
    for t, label in moments:
        im = frame_at(video, t, out / "_f.png")[520:1080, 1336:1896]
        tiles.append((cv2.resize(im, (320, 320), interpolation=cv2.INTER_AREA), f"{t:5.1f}s {label}"))
    sheet(tiles, 5, out / "presenter_sheet.jpg")
    (out / "_f.png").unlink(missing_ok=True)

    report.append(f"look at: {out / 'slides_sheet.jpg'}")
    report.append(f"look at: {out / 'presenter_sheet.jpg'}")
    (out / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
