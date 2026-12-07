"""Who can present a lecture (standard library only).

Presenters are 3D animated-film style character pictures (made with Gemini), one per character,
saved as <name>.png / .webp / .jpg in a characters folder:
  - the skill's own characters/ folder (the cast that comes with the skill), and
  - the user's characters folder (engine.CHARACTERS, by default ~/Desktop/Lecture Videos/characters),
    where new characters go. On a name clash the user's picture wins.
Each folder may have a cast.json with {"name": {"label", "gender", "voice", "about"}}.
scripts/picture/ animates them.

  python3 cast.py       # every presenter, the usual voice, whether it is ready
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402

EXTS = (".png", ".webp", ".jpg", ".jpeg")
F, M = "female", "male"
PICTURE_CODE = ["picture/prepare.py", "picture/rig.py", "picture/face_points.swift", "picture/face_points_mp.py"]


def _meta(folder):
    p = folder / "cast.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except ValueError:
        return {}


def pictures():
    out = {}
    for folder in reversed(engine.CHARACTER_DIRS):          # bundled first, the user's own override
        if not folder.is_dir():
            continue
        meta = _meta(folder)
        for p in sorted(folder.iterdir()):
            if p.suffix.lower() not in EXTS or p.stem.startswith((".", "style_reference")):
                continue
            key = p.stem.lower().replace(" ", "_")
            e = dict(image=p, label=p.stem.replace("_", " ").title(), gender="", voice="kokoro_heart", about="",
                     own=folder != engine.BUNDLED_CHARACTERS)
            if key in out:                                   # same name in the user's folder: keep known details
                e.update({k: out[key][k] for k in ("label", "gender", "voice", "about")})
            e.update({k: v for k, v in meta.get(key, {}).items() if k in ("label", "gender", "voice", "about")})
            out[key] = e
    return out


def choices():
    """The catalog order: as listed in cast.json (the skill's, then the user's own), then any other
    pictures: women, then men, then the rest, each by name."""
    pics = pictures()
    rank = {}
    for i, k in enumerate([*_meta(engine.BUNDLED_CHARACTERS), *_meta(engine.CHARACTERS)]):
        rank.setdefault(k, i)
    order = sorted(pics, key=lambda k: (rank.get(k, len(rank)), {F: 0, M: 1}.get(pics[k]["gender"], 2), k))
    return {k: pics[k] for k in order}


def get(name):
    return pictures().get((name or "").lower())


def ready_faces(image):
    """The face points and cut-out made once for a bundled picture (characters/faces/), so it needs no
    face finder: (points.json, mask.png), or None. The name carries the picture's hash, so a changed
    picture is not matched."""
    image = Path(image)
    h = hashlib.sha1(image.read_bytes()).hexdigest()[:10]
    pts = engine.BUNDLED_FACES / f"{image.stem.lower()}-{h}.json"
    mask = engine.BUNDLED_FACES / f"{image.stem.lower()}-{h}_mask.png"
    return (pts, mask) if pts.exists() and mask.exists() else None


def layers(name):
    """Where a presenter's prepared files live (cached; re-made when the picture or the code changes)."""
    e = get(name)
    if e is None:
        raise KeyError(name)
    h = hashlib.sha1(e["image"].read_bytes())
    for c in PICTURE_CODE:
        if (engine.SCRIPTS / c).exists():
            h.update((engine.SCRIPTS / c).read_bytes())
    for f in ready_faces(e["image"]) or ():
        h.update(f.read_bytes())
    return engine.CACHE / f"picture-{name}-{h.hexdigest()[:10]}"


if __name__ == "__main__":
    for k, e in choices().items():
        ready = (layers(k) / "done").exists()
        print(f"{k:9s} {e['label']:10s} {e['gender'] or '?':6s} voice {e['voice']:15s} "
              f"{'ready' if ready else 'not prepared yet':16s} {'(own) ' if e['own'] else ''}{e['about']}")
