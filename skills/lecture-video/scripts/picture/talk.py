"""One short talking clip of a picture presenter: a quick look at a new character (run in the video environment).

  <engine>/.venv-lipsync/bin/python talk.py PRESENTER OUT.mp4 [--voice kokoro_bella] [--text "..."]

Prepares the picture if needed (prepare.py), makes the voice clip in the voice environment
(make_voice.py), finds the mouth shapes with Rhubarb, and renders a close-up on the picture's own background.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import cast  # noqa: E402
import engine  # noqa: E402
import puppet  # noqa: E402

LINE = "Hi, I'm {name}! I'll walk you through this course, one clear step at a time."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("presenter")
    ap.add_argument("out")
    ap.add_argument("--voice")
    ap.add_argument("--text")
    o = ap.parse_args()
    who = cast.get(o.presenter)
    if not who:
        sys.exit(f"no presenter '{o.presenter}'; presenters: {', '.join(cast.choices())}")
    rig_dir = cast.layers(o.presenter)
    if not (rig_dir / "done").exists():
        subprocess.run([sys.executable, str(HERE / "prepare.py"), str(who["image"]), str(rig_dir)], check=True)
    voice = o.voice or who["voice"]
    text = o.text or LINE.format(name=who["label"])
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        code = ("import sys; sys.path.insert(0, %r); from pathlib import Path; import make_voice as mv; "
                "from mlx_audio.tts.utils import load_model; "
                "mv.synth(load_model(mv.VOICES[%r]['model']), mv.VOICES[%r], %r, Path(%r))"
                % (str(engine.SCRIPTS), voice, voice, text, str(tmp / "line.wav")))
        subprocess.run([str(engine.VOICE_PY), "-c", code], check=True,
                       env={**os.environ, "HF_HOME": str(engine.HF_HOME), "HF_HUB_OFFLINE": "1"})
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp / "line.wav"), "-ac", "1", "-ar", "16000",
                        "-c:a", "pcm_s16le", str(tmp / "line16.wav")], check=True)
        (tmp / "line.txt").write_text(text, encoding="utf-8")
        subprocess.run([str(engine.RHUBARB), "--quiet", "-f", "json", "--extendedShapes", "GHX", "-d",
                        str(tmp / "line.txt"), "-o", str(tmp / "cues.json"), str(tmp / "line16.wav")], check=True)
        n = puppet.clip(rig_dir, tmp / "line.wav", tmp / "cues.json", o.out)
    print(f"{o.out}: {n} frames, {who['label']}, voice {voice}")


if __name__ == "__main__":
    main()
