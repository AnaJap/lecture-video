"""Join narration beats, slides and the animated presenter into the lecture video (run in the video environment).

  <engine>/.venv-lipsync/bin/python assemble.py LECTURE.json --build BUILD --voice VOICE --presenter-dir DIR --out OUT.mp4

Needs BUILD/voice/<voice>/NN.wav (make_voice.py), BUILD/slides/*.png (render_slides.py) and a prepared
picture presenter (picture/prepare.py). Writes OUT.mp4 (1080p H.264 + AAC + a switchable English
subtitle track), OUT.srt (the same captions) and BUILD/timeline.json.

Pacing (the user asked for a slower narrator with bigger pauses, and a small break between sections):
  LEAD_IN         silence before the first sentence
  BEAT_PAUSE      between sentences on the same slide
  SLIDE_PAUSE     after the last sentence of a slide, before the next slide appears
  SECTION_HOLD    before a section card: the finished section stays on screen this long...
  SECTION_LEAD    ...then the section card shows this long before she starts talking
  END_HOLD        after the last sentence
A beat's own "pause" replaces the pause after it.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import animate  # noqa: E402
import lecture  # noqa: E402
import theme  # noqa: E402

SR = 48000
LEAD_IN = 0.9
BEAT_PAUSE = 0.55
SLIDE_PAUSE = 1.3
SECTION_HOLD = 1.2
SECTION_LEAD = 1.0
END_HOLD = 2.0
MARGIN_RIGHT = 24   # the presenter sits in the bottom-right corner, standing on the bottom edge


def run(cmd):
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def plan(beats, durations):
    """(start, duration, pause after) per beat, and when each beat's slide state appears."""
    timeline, shows, t = [], [], LEAD_IN
    for i, (b, d) in enumerate(zip(beats, durations)):
        last = i == len(beats) - 1
        if "pause" in b:
            pause = b["pause"]
        elif last:
            pause = END_HOLD
        elif b["next_slide_type"] == "section":
            pause = SECTION_HOLD + SECTION_LEAD
        elif b["last_on_slide"]:
            pause = SLIDE_PAUSE
        else:
            pause = BEAT_PAUSE
        lead = SECTION_LEAD if (b["slide_type"] == "section" and b["first_on_slide"] and i) else 0.0
        shows.append(0.0 if i == 0 else t - min(lead, timeline[-1][2]))
        timeline.append((t, d, pause))
        t += d + pause
    return timeline, shows, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lecture")
    ap.add_argument("--build", required=True)
    ap.add_argument("--voice", default="kokoro_heart")
    ap.add_argument("--presenter-dir", required=True, help="a prepared picture presenter (picture/prepare.py)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    lec = lecture.load(args.lecture)
    build, out = Path(args.build), Path(args.out)
    voice_dir = build / "voice" / args.voice
    beats = lecture.beats(lec)

    # 1. timeline
    durs = [duration(voice_dir / f"{i:02d}.wav") for i in range(len(beats))]
    timeline, shows, total = plan(beats, durs)

    # 2. one narration track
    inputs, filters = [], []
    for i, (_, _, pause) in enumerate(timeline):
        inputs += ["-i", str(voice_dir / f"{i:02d}.wav")]
        filters.append(f"[{i}:a]aresample={SR},aformat=channel_layouts=mono,apad=pad_dur={pause}[a{i}]")
    chain = "".join(f"[a{i}]" for i in range(len(beats)))
    filters.append(f"{chain}concat=n={len(beats)}:v=0:a=1,adelay={int(LEAD_IN * 1000)},"
                   f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SR}[out]")
    narration = build / "narration.wav"
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]",
         "-ac", "1", "-ar", str(SR), "-t", f"{total:.3f}", str(narration)])
    print(f"narration: {duration(narration):.1f} s, {len(beats)} sentences, voice {args.voice}", flush=True)

    # 3. slide track: each beat's slide state, from when it appears until the next one does
    lines = []
    for i, b in enumerate(beats):
        end = shows[i + 1] if i + 1 < len(beats) else total
        name = lecture.state_name(b["slide"], b.get("show", ""))
        lines += [f"file '{(build / 'slides' / (name + '.png')).as_posix()}'", f"duration {end - shows[i]:.3f}"]
    lines.append(lines[-2])
    lst = build / "slides.txt"
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 4. captions and timeline (check.py uses the timeline)
    srt = [f"{i + 1}\n{srt_time(s)} --> {srt_time(s + d)}\n{b['text']}\n" for i, (b, (s, d, _)) in enumerate(zip(beats, timeline))]
    srt_path = out.with_suffix(".srt")
    srt_path.write_text("\n".join(srt), encoding="utf-8")
    (build / "timeline.json").write_text(json.dumps({
        "total": total, "voice": args.voice,
        "beats": [{"i": i, "slide": b["slide"], "slide_type": b["slide_type"], "show": b.get("show", ""),
                   "emo": b["emo"], "start": s, "dur": d, "pause": p,
                   "slide_from": shows[i], "text": b["text"]}
                  for i, (b, (s, d, p)) in enumerate(zip(beats, timeline))]}, indent=1), encoding="utf-8")

    # 5. presenter
    presenter = build / "presenter.mov"
    sys.path.insert(0, str(Path(__file__).resolve().parent / "picture"))
    import puppet
    puppet.make(beats, timeline, total, narration, voice_dir, presenter, rig_dir=Path(args.presenter_dir),
                lipsync_dir=build / "lipsync" / args.voice, backdrop=theme.backdrop_bgr(lec.get("theme")))

    # 6. compose. The captions also go inside the video as a subtitle track (mov_text, English), which
    # viewers switch on and off in the player's subtitle menu (QuickTime, VLC, IINA); the .srt stays
    # next to the video for upload sites that want it separately.
    x, y = 1920 - animate.SIZE - MARGIN_RIGHT, 1080 - animate.SIZE
    run(["ffmpeg", "-v", "error", "-y",
         "-f", "concat", "-safe", "0", "-i", str(lst),
         "-i", str(presenter), "-i", str(narration), "-i", str(srt_path),
         "-filter_complex",
         f"[0:v]fps=25,scale=1920:1080,format=yuv420p[bg];[1:v]format=rgba[tw];"
         f"[bg][tw]overlay={x}:{y}:format=auto:shortest=1,format=yuv420p[v]",
         "-map", "[v]", "-map", "2:a", "-map", "3:s", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
         "-c:a", "aac", "-b:a", "128k", "-c:s", "mov_text",
         "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "title=English",
         "-movflags", "+faststart",
         "-t", f"{total:.3f}", str(out)])
    print("wrote", out, f"{duration(out):.1f} s, {out.stat().st_size / 1e6:.1f} MB")
    presenter.unlink(missing_ok=True)    # large (lossless with transparency) and re-made on every build


if __name__ == "__main__":
    main()
