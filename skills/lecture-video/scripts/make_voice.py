"""Narration, one beat (sentence) at a time, in a chosen voice (run in the voice environment).

Kokoro-82M speaks: on a Mac through Apple's MLX (mlx-community/Kokoro-82M-8bit), elsewhere through
PyTorch (hexgrad/Kokoro-82M, the kokoro package). Same model, same 9 voices, same pronunciations.

  <engine>/.venv-voice/bin/python make_voice.py LECTURE.json --build BUILD [--voice kokoro_heart]
  <engine>/.venv-voice/bin/python make_voice.py LECTURE.json --build BUILD --samples kokoro_heart kokoro_bella
  <engine>/.venv-voice/bin/python make_voice.py --tour OUT_DIR     # every voice introduces itself

Writes BUILD/voice/<voice>/NN.wav (24 kHz mono, edge silence trimmed: assemble.py adds exact pauses).
A beat is only re-made when its spoken text or the voice settings changed, so fixing one sentence
takes seconds. --samples writes short comparison clips (BUILD/voice_samples/N_<voice>.wav).

What is spoken differs from what is written in two ways, both set in lecture.json:
  "say":      {"written": "spoken"} plain replacements, e.g. {"DataFrame": "data frame"}
  "phonemes": {"word": "IPA"} inline pronunciations for Kokoro, e.g. {"ANSI": "ˈænsi"}
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import lecture  # noqa: E402

os.environ.setdefault("HF_HOME", str(engine.HF_HOME))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

KOKORO = "mlx-community/Kokoro-82M-8bit" if engine.VOICE_BACKEND == "mlx" else "hexgrad/Kokoro-82M"

def _k(voice, name, gender, accent):
    return dict(model=KOKORO, voice=voice, lang_code="b" if accent == "British" else "a", speed=0.9,
                name=name, gender=gender, label=f"{name} ({gender}, {accent})")


VOICES = {   # Kokoro only (the Qwen3 voice models were removed on 2026-12-05)
    "kokoro_heart": _k("af_heart", "Heart", "female", "American"),
    "kokoro_bella": _k("af_bella", "Bella", "female", "American"),
    "kokoro_sarah": _k("af_sarah", "Sarah", "female", "American"),
    "kokoro_emma": _k("bf_emma", "Emma", "female", "British"),
    "kokoro_michael": _k("am_michael", "Michael", "male", "American"),
    "kokoro_fenrir": _k("am_fenrir", "Fenrir", "male", "American"),
    "kokoro_puck": _k("am_puck", "Puck", "male", "American"),
    "kokoro_george": _k("bm_george", "George", "male", "British"),
    "kokoro_fable": _k("bm_fable", "Fable", "male", "British"),
}
TOUR_LINE = "Hi, I'm {name}! Today, let's explore something new together, one example at a time."
SAY = {"DataFrames": "data frames", "DataFrame": "data frame",
       "JSON": "Jason", "json": "jason",   # Kokoro spells JSON out letter by letter and drops lowercase json
       "Zürich": "Zurich",                 # with the umlaut the fallback says "Zoo-ritch"
       "#data_engineering_guild": "data engineering guild channel"}
PHONEMES = {"ANSI": "ˈænsi", "Scala": "skˈɑlə"}   # Scala: SKAH-la, not SKAY-la
SAMPLE_BEATS = 4


def spoken(text, lec, model):
    say = {**SAY, **lec.get("say", {})}
    for k in sorted(say, key=len, reverse=True):
        text = re.sub(rf"(?<![\w#]){re.escape(k)}(?!\w)", say[k], text)
    if model == KOKORO:   # Kokoro reads inline phonemes: [word](/IPA/)
        ph = {**PHONEMES, **lec.get("phonemes", {})}
        for k in sorted(ph, key=len, reverse=True):
            text = re.sub(rf"(?<![\w\[]){re.escape(k)}(?![\w\]])", f"[{k}](/{ph[k]}/)", text)
    return text


def load_model(repo):
    if engine.VOICE_BACKEND == "mlx":
        from mlx_audio.tts.utils import load_model as mlx_load
        return mlx_load(repo)
    from kokoro import KModel
    return KModel(repo_id=repo).eval()


_PIPES = {}


def _torch_audio(model, cfg, text, raw: Path):
    """Kokoro on PyTorch: one 24 kHz WAV of the whole text."""
    import wave
    import numpy as np
    from kokoro import KPipeline
    key = (id(model), cfg["lang_code"])
    if key not in _PIPES:
        _PIPES[key] = KPipeline(lang_code=cfg["lang_code"], repo_id=KOKORO, model=model)
    parts = [a.detach().cpu().numpy() for _, _, a in _PIPES[key](text, voice=cfg["voice"], speed=cfg["speed"])
             if a is not None]
    pcm = (np.clip(np.concatenate(parts), -1, 1) * 32767).astype("<i2")
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm.tobytes())


def synth(model, cfg, text, out_wav: Path):
    prefix = out_wav.stem + "_raw"
    raw = out_wav.with_name(prefix + ".wav")
    if engine.VOICE_BACKEND == "mlx":
        params = dict(voice=cfg.get("voice"), lang_code=cfg.get("lang_code", "en"), speed=cfg.get("speed", 1.0),
                      instruct=cfg.get("instruct"))
        params = {k: v for k, v in params.items() if v is not None}
        from mlx_audio.tts.generate import generate_audio
        with contextlib.redirect_stdout(io.StringIO()):     # mlx-audio prints every sentence
            generate_audio(text, model=model, output_path=str(out_wav.parent), file_prefix=prefix,
                           audio_format="wav", join_audio=True, verbose=False, **params)
    else:
        _torch_audio(model, cfg, text, raw)
    tempo = cfg.get("tempo")
    flt = f"atempo={tempo}," if tempo else ""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af",
                    f"{flt}silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                    f"silenceremove=start_periods=1:start_threshold=-50dB,areverse",
                    "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)], check=True)
    raw.unlink()


def tour(out: Path, gender=None):
    """One short self-introduction per Kokoro voice, plus them all in one file (cached): every voice,
    or only the female or the male ones (voice_tour_female.wav, voice_tour_male.wav)."""
    out.mkdir(parents=True, exist_ok=True)
    names = [k for k, v in VOICES.items() if v["model"] == KOKORO and gender in (None, v["gender"])]
    model = None
    clips = []
    for k in names:
        w, line = out / f"voice_{k}.wav", TOUR_LINE.format(name=VOICES[k]["name"])
        said = w.with_suffix(".txt")
        if not w.exists() or not said.exists() or said.read_text(encoding="utf-8") != line:   # re-made when the line changes
            model = model or load_model(KOKORO)
            synth(model, VOICES[k], line, w)
            said.write_text(line, encoding="utf-8")
        clips.append(w)
    dest = out / (f"voice_tour_{gender}.wav" if gender else "voice_tour.wav")
    if not dest.exists() or dest.stat().st_mtime < max(c.stat().st_mtime for c in clips):
        ins = sum((["-i", str(c)] for c in clips), [])
        pads = "".join(f"[{i}:a]apad=pad_dur=0.9[a{i}];" for i in range(len(clips)))
        subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
                        pads + "".join(f"[a{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=0:a=1",
                        str(dest)], check=True)
    for k in names:
        print(f"{k:16s} {VOICES[k]['label']}")
    print(dest)


def main():
    if "--tour" in sys.argv:
        i = sys.argv.index("--tour")
        tour(Path(sys.argv[i + 1]), sys.argv[i + 2] if len(sys.argv) > i + 2 else None)
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("lecture")
    ap.add_argument("--build", required=True)
    ap.add_argument("--voice", default=None, help="default: the lecture's 'voice', else kokoro_heart")
    ap.add_argument("--samples", nargs="+", help="short comparison clips for these voices")
    args = ap.parse_args()
    lec = lecture.load(args.lecture)
    beats = lecture.beats(lec)
    build = Path(args.build)

    if args.samples:
        out = build / "voice_samples"
        out.mkdir(parents=True, exist_ok=True)
        for n, name in enumerate(args.samples, 1):
            cfg = VOICES[name]
            model = load_model(cfg["model"])
            parts = []
            for i in range(min(SAMPLE_BEATS, len(beats))):
                w = out / f"_{name}_{i}.wav"
                synth(model, cfg, spoken(beats[i]["text"], lec, cfg["model"]), w)
                parts.append(w)
            dest = out / f"{n}_{name}.wav"
            ins = sum((["-i", str(p)] for p in parts), [])
            pads = "".join(f"[{i}:a]apad=pad_dur=0.7[a{i}];" for i in range(len(parts)))
            subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
                            pads + "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1",
                            str(dest)], check=True)
            for p in parts:
                p.unlink()
            print(f"{dest}: {cfg['label']}", flush=True)
        return

    name = args.voice or lec.get("voice") or "kokoro_heart"
    cfg = VOICES[name]
    out = build / "voice" / name
    out.mkdir(parents=True, exist_ok=True)
    stamp = json.dumps({k: v for k, v in cfg.items() if k != "label"}, sort_keys=True)
    todo = []
    for i, b in enumerate(beats):
        text = spoken(b["text"], lec, cfg["model"])
        key = hashlib.sha1((stamp + "\n" + text).encode()).hexdigest()
        wav, keyf = out / f"{i:02d}.wav", out / f"{i:02d}.key"
        if not (wav.exists() and keyf.exists() and keyf.read_text(encoding="utf-8") == key):
            todo.append((i, text, wav, keyf, key))
    for stale in out.glob("*.wav"):            # beats removed from the lecture
        if stale.stem.isdigit() and int(stale.stem) >= len(beats):
            stale.unlink()
    if not todo:
        print(f"voice: all {len(beats)} beats up to date ({name})")
        return
    t0 = time.time()
    model = load_model(cfg["model"])
    for i, text, wav, keyf, key in todo:
        synth(model, cfg, text, wav)
        keyf.write_text(key, encoding="utf-8")
        print(f"  {i:02d} {text[:70]}", flush=True)
    print(f"voice: {len(todo)} of {len(beats)} beats made in {time.time() - t0:.0f}s ({cfg['label']}) -> {out}")


if __name__ == "__main__":
    main()
