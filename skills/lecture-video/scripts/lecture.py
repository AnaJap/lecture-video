"""Load, check and flatten a lecture.json (standard library only, any Python 3.9+).

  python3 lecture.py path/to/lecture.json      # check it and print a summary

Other scripts import it: load(), beats(), state_name(), parse_show().
The format is described in references/lecture-format.md.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import theme  # noqa: E402  (standard library only too)

EMOS = ("neutral", "happy", "excited", "curious", "serious", "surprised")
SLIDE_TYPES = ("title", "content", "section", "resources")
BLOCK_TYPES = ("code", "output", "table", "bullets", "note", "image", "row")
RESOURCE_BLOCKS = ("materials", "notebooks", "links", "slack", "contact")
WORDS_PER_SEC = 3.0          # Kokoro at speed 0.9 (pauses counted apart), from 4 built lectures: within 10%


def load(path):
    path = Path(path)
    lec = json.loads(path.read_text(encoding="utf-8"))
    lec["_path"] = str(path.resolve())
    return lec


def parse_show(show):
    """'code:2, out:3-4, note' -> {'code': {2}, 'out': {3, 4}, 'note': set()} (empty set = whole block)."""
    refs = {}
    if not show:
        return refs
    parts = show if isinstance(show, list) else re.split(r"[,\s]+", show.strip())
    for part in parts:
        if not part:
            continue
        bid, _, sel = part.partition(":")
        lines = refs.setdefault(bid, set())
        for piece in filter(None, sel.split("+")):
            a, _, b = piece.partition("-")
            lines.update(range(int(a), int(b or a) + 1))
    return refs


def state_name(slide_id, show):
    """File name (without .png) of a slide in a highlight state."""
    if not show:
        return slide_id
    s = show if isinstance(show, str) else ",".join(show)
    return f"{slide_id}__" + re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_")


def iter_blocks(blocks):
    for b in blocks:
        if b.get("type") == "row":
            yield from iter_blocks(b.get("blocks", []))
        else:
            yield b


def block_sizes(slide):
    """Highlightable blocks of a slide: id -> number of lines/rows/items."""
    t = slide.get("type")
    if t == "content":
        out = {}
        for b in iter_blocks(slide.get("blocks", [])):
            if "id" not in b:
                continue
            if b["type"] in ("code", "output"):
                out[b["id"]] = len(b["text"].strip("\n").split("\n"))
            elif b["type"] == "table":
                out[b["id"]] = len(b["rows"])
            elif b["type"] == "bullets":
                out[b["id"]] = len(b["items"])
            else:
                out[b["id"]] = 1
        return out
    if t == "resources":
        out = {k: len(slide[k]) for k in ("materials", "notebooks", "links") if slide.get(k)}
        out.update({k: 1 for k in ("slack", "contact") if slide.get(k)})
        return out
    return {}


def beats(lec):
    """All beats in order, each with its slide id/type and position flags."""
    out = []
    slides = lec["slides"]
    for si, s in enumerate(slides):
        bs = s.get("beats", [])
        for i, b in enumerate(bs):
            out.append({"show": "", "emo": "neutral", **b,
                        "slide": s["id"], "slide_type": s["type"], "slide_index": si,
                        "first_on_slide": i == 0, "last_on_slide": i == len(bs) - 1,
                        "next_slide_type": slides[si + 1]["type"] if i == len(bs) - 1 and si + 1 < len(slides) else None})
    return out


def sections(lec):
    return [s for s in lec["slides"] if s["type"] == "section"]


def validate(lec):
    errors, warnings = [], []
    slides = lec.get("slides", [])
    if not slides:
        errors.append("no slides")
    ids = [s.get("id") for s in slides]
    for d in {i for i in ids if ids.count(i) > 1}:
        errors.append(f"slide id '{d}' is used twice")
    for s in slides:
        sid, t = s.get("id", "?"), s.get("type")
        if not s.get("id") or not re.fullmatch(r"[A-Za-z0-9_-]+", s["id"]):
            errors.append(f"slide '{sid}': id must be letters, digits, _ or -")
        if t not in SLIDE_TYPES:
            errors.append(f"slide '{sid}': type must be one of {SLIDE_TYPES}")
            continue
        if not s.get("beats"):
            errors.append(f"slide '{sid}': has no beats (every slide is narrated)")
        if t == "content":
            for b in iter_blocks(s.get("blocks", [])):
                if b.get("type") not in BLOCK_TYPES:
                    errors.append(f"slide '{sid}': block type '{b.get('type')}' unknown")
                elif b["type"] == "image":
                    src = Path(lec.get("_path", ".")).parent / b.get("src", "")
                    if not b.get("src") or not src.is_file():
                        errors.append(f"slide '{sid}': image '{b.get('src')}' not found (paths are relative to lecture.json)")
        if t == "section":
            for k in ("number", "title", "goal"):
                if not s.get(k):
                    errors.append(f"section slide '{sid}': missing '{k}'")
        if t == "resources":
            if not any(s.get(k) for k in RESOURCE_BLOCKS):
                errors.append(f"resources slide '{sid}': give at least one of {', '.join(RESOURCE_BLOCKS)}")
        sizes = block_sizes(s)
        for b in s.get("beats", []):
            txt = b.get("text", "")
            if not txt.strip():
                errors.append(f"slide '{sid}': a beat has no text")
            if b.get("emo", "neutral") not in EMOS:
                errors.append(f"slide '{sid}': emo '{b.get('emo')}' unknown, use one of {EMOS}")
            for bid, lines in parse_show(b.get("show", "")).items():
                if bid not in sizes:
                    errors.append(f"slide '{sid}': show refers to '{bid}', which is not a block id here ({', '.join(sizes) or 'none'})")
                elif lines and max(lines) > sizes[bid]:
                    errors.append(f"slide '{sid}': show '{bid}:{max(lines)}' but '{bid}' has only {sizes[bid]}")
            if len(txt.split()) > 32:
                warnings.append(f"slide '{sid}': long beat ({len(txt.split())} words), split it into two sentences: {txt[:50]}...")
            if re.search(r"[`_#|<>{}]|\w\(\)|\b[a-z]+_[a-z]+\b", txt):
                warnings.append(f"slide '{sid}': beat looks like code, write it the way it is spoken: {txt[:60]}")
    try:
        theme.parse(lec.get("theme"))
    except ValueError as e:
        errors.append(str(e))
    if slides and slides[-1].get("type") != "resources" and not lec.get("sample"):
        errors.append("the last slide must be the resources slide (materials, docs, where to ask questions)")
    if slides and slides[0].get("type") != "title":
        warnings.append("the first slide is usually the title slide")
    return errors, warnings


def summary(lec):
    bs = beats(lec)
    words = sum(len(b["text"].split()) for b in bs)
    secs = words / WORDS_PER_SEC + 0.55 * len(bs) + 1.3 * len(lec["slides"]) + 1.0 * len(sections(lec))
    return (f"{lec.get('title', '?')}: {len(lec['slides'])} slides ({len(sections(lec))} section cards), "
            f"{len(bs)} beats, {words} words, about {secs / 60:.1f} min")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    lec = load(sys.argv[1])
    errors, warnings = validate(lec)
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("ERROR:", e)
    print(summary(lec))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
