"""Build a lecture video from its lecture.json (run with any python3; it calls the right environments).

  python3 build.py LECTURE.json [--presenter maya] [--voice kokoro_bella]
                                [--steps slides,deck,presenter,voice,video,check] [--out VIDEO.mp4]
  python3 build.py LECTURE.json --sample [SECONDS]     # just the first ~20 s, to try a look or a voice
  python3 build.py LECTURE.json --estimate             # how long the build will take, nothing else

Presenter and voice default to the lecture's "presenter" and "voice" fields (presenters: cast.py;
a picture presenter is prepared once, about 30 s the very first time). Output, next to lecture.json:
<folder>.mp4, <folder>.srt (captions), <folder>_slides.pdf when the lecture has "deck": true, and
build/ (slides, voice, lip-sync cues, checks). Each step reuses what is still valid, so after a
small change a rebuild takes about a minute. Progress lines start with "==" ([step n/N], done in
..., estimated time left), so a caller can report them.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import lecture  # noqa: E402
import cast  # noqa: E402

STEPS = ["slides", "deck", "presenter", "voice", "video", "check"]


def estimate(lec, prepared=True):
    """Seconds per step on this computer (measured on an Apple M5, scaled by engine.speed_factor)."""
    bs = lecture.beats(lec)
    words = sum(len(b["text"].split()) for b in bs)
    dur = words / lecture.WORDS_PER_SEC + 0.55 * len(bs) + 1.3 * len(lec["slides"]) + 1.0 * len(lecture.sections(lec))
    states = len({(b["slide"], b.get("show", "")) for b in bs} | {(s["id"], "") for s in lec["slides"]})
    f = engine.speed_factor()
    est = {"slides": 0.3 * states + 2, "deck": 3, "presenter": 0 if prepared else 30,
           "voice": 0.3 * len(bs) + 3 if engine.VOICE_BACKEND == "mlx" else 0.6 * len(bs) + 25, "video": 0.33 * dur + 0.08 * len(bs) + 10, "check": 30}
    return dur, {k: v * f for k, v in est.items()}


def cut(lec, seconds):
    """The lecture's opening, about `seconds` long: whole beats, in order, from the first slides."""
    out, t = [], 0.0
    for s in lec["slides"]:
        beats = []
        for b in s.get("beats", []):
            if t >= seconds and (beats or out):
                break
            beats.append(b)
            t += len(b["text"].split()) / lecture.WORDS_PER_SEC + b.get("pause", 0.55)
        if beats:
            out.append({**s, "beats": beats})
        if t >= seconds:
            break
    keep = {k: v for k, v in lec.items() if not k.startswith("_")}
    return {**keep, "slides": out, "sample": True, "slide_total": len(lec["slides"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lecture")
    ap.add_argument("--presenter")
    ap.add_argument("--voice")
    ap.add_argument("--steps")
    ap.add_argument("--out")
    ap.add_argument("--sample", nargs="?", const=20.0, type=float, metavar="SECONDS")
    ap.add_argument("--estimate", action="store_true")
    args = ap.parse_args()
    lec_path = Path(args.lecture).resolve()
    lec = lecture.load(lec_path)
    folder = lec_path.parent
    out = Path(args.out).resolve() if args.out else folder / f"{folder.name}.mp4"
    if args.sample:
        lec = cut(lec, args.sample)
        lec_path = folder / "lecture.sample.json"          # same folder: images resolve, voice clips are reused
        lec_path.write_text(json.dumps(lec, indent=1, ensure_ascii=False), encoding="utf-8")
        lec = lecture.load(lec_path)
        out = Path(args.out).resolve() if args.out else folder / f"{folder.name}_sample.mp4"
    errors, warnings = lecture.validate(lec)
    for w in warnings:
        print("warning:", w)
    if errors:
        sys.exit("lecture.json has errors:\n  " + "\n  ".join(errors))
    print(lecture.summary(lec))

    who = (args.presenter or lec.get("presenter") or "").lower()
    entry = cast.get(who)
    if entry is None:
        sys.exit(f"{'unknown presenter ' + repr(who) if who else 'no presenter chosen'}: set \"presenter\" in "
                 f"lecture.json or pass --presenter, one of {', '.join(cast.choices())}")
    voice = args.voice or lec.get("voice") or entry["voice"]
    layers = cast.layers(who)
    if args.steps:
        steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    else:
        steps = [s for s in STEPS if s != "deck" or (lec.get("deck") and not lec.get("sample"))]
    dur, est = estimate(lec, prepared=(layers / "done").exists())
    est = {k: v for k, v in est.items() if k in steps}
    if args.estimate:
        print(f"video about {dur / 60:.1f} min; build about {sum(est.values()) / 60:.1f} min on this computer "
              f"({engine.chip() or 'unknown processor'})")
        return
    finder = "presenter" in steps and not (layers / "done").exists() and not cast.ready_faces(entry["image"])
    gaps = engine.missing(steps + (["picture"] if finder else []))
    if gaps:
        sys.exit("missing parts of the engine (run: scripts/setup.py check):\n  " + "\n  ".join(gaps))

    build = folder / "build"
    print(f"presenter {who}, voice {voice}, output {out}")
    print(f"== estimated build time: about {max(1, round(sum(est.values()) / 60))} min "
          f"(video about {dur / 60:.1f} min)", flush=True)
    t0 = time.time()
    s = engine.SCRIPTS
    plan = [
        ("slides", [sys.executable, s / "render_slides.py", lec_path, build / "slides"]),
        ("deck", [sys.executable, s / "render_slides.py", lec_path, build / "slides",
                  "--pdf", out.with_name(out.stem + "_slides.pdf")]),
        ("presenter", None if (layers / "done").exists() else
         [engine.VIDEO_PY, s / "picture" / "prepare.py", entry["image"], layers]),
        ("voice", [engine.VOICE_PY, s / "make_voice.py", lec_path, "--build", build, "--voice", voice]),
        ("video", [engine.VIDEO_PY, s / "assemble.py", lec_path, "--build", build, "--voice", voice,
                   "--presenter-dir", layers, "--out", out]),
        ("check", [engine.VIDEO_PY, s / "check.py", lec_path, "--build", build, "--video", out]),
    ]
    todo = [(n, c) for n, c in plan if n in steps]
    left = sum(est.values())
    for i, (name, cmd) in enumerate(todo, 1):
        if cmd is None:
            print(f"== [{i}/{len(todo)}] {name}: ready", flush=True)
            left -= est.get(name, 0)
            continue
        t = time.time()
        print(f"\n== [{i}/{len(todo)}] {name} ...", flush=True)
        r = subprocess.run([str(c) for c in cmd])
        if r.returncode:
            sys.exit(f"{name} failed (exit {r.returncode})")
        left = max(0, left - est.get(name, 0))
        print(f"== [{i}/{len(todo)}] {name} done in {time.time() - t:.0f}s"
              + (f", about {max(1, round(left / 60))} min left" if left > 30 else ""), flush=True)
    print(f"\n== all done in {time.time() - t0:.0f}s: {out}")


if __name__ == "__main__":
    main()
