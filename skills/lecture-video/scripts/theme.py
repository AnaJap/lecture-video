"""Colour themes for the slides and the circle behind the presenter (standard library only).

A lecture's "theme" is a colour and, optionally, "dark" for a dark background:
  "green" (the default), "blue dark", "#1A73E8" (any colour, e.g. a brand colour), "#1A73E8 dark".

  python3 theme.py                 # the themes, numbered as in the gallery
  python3 theme.py "#1A73E8 dark"  # the colours a theme gives
"""
import colorsys
import re
import sys

# the ready colours, in gallery order (numbers 1-8 light, 9-16 the same colours dark)
PRESETS = {
    "green": "#0F6E56",
    "teal": "#0B6477",
    "blue": "#1F5FAD",
    "indigo": "#3D4AA6",
    "violet": "#6B3FA0",
    "rose": "#A3355E",
    "terracotta": "#A4472A",
    "graphite": "#3E4A57",
}
DEFAULT = "green"

# everything but the accent colours: the light and the dark background
LIGHT = {
    "bg": "#F7F6F2", "text": "#1F1E1B", "body": "#3D3C38", "muted": "#6B6A64", "faint": "#8A8880",
    "chip": "#ECEAE2", "line": "#DDDBD2", "line2": "#CFCDC4", "line3": "#E2E0D8", "surface": "#FFFFFF",
    "out-text": "#2C2C2A", "shadow": "rgba(0,0,0,.04)",
    "hl": "#F2B705", "hl-fill": "#FFF4CC", "hl-out": "#FFF1BF", "hl-err": "#FBE0C0",
    "hl-code": "rgba(255, 214, 102, .16)", "hl-code-bar": "#FFD666",
    "err-line": "#E9B7B5", "err-bg": "#FDF3F2", "err-text": "#8E2A27", "bad": "#9A6B10", "err": "#A32D2D",
    "slack": "#4A154B", "on-accent": "#FFFFFF",
}
DARK = {
    "bg": "#16181B", "text": "#F2F0EA", "body": "#D4D1C9", "muted": "#A3A097", "faint": "#86837B",
    "chip": "#2A2D32", "line": "#393D43", "line2": "#464A51", "line3": "#30343A", "surface": "#202327",
    "out-text": "#E4E1DA", "shadow": "rgba(0,0,0,.30)",
    "hl": "#F2B705", "hl-fill": "rgba(242, 183, 5, .20)", "hl-out": "rgba(242, 183, 5, .20)",
    "hl-err": "rgba(242, 140, 5, .24)", "hl-code": "rgba(255, 214, 102, .16)", "hl-code-bar": "#FFD666",
    "err-line": "#6B3434", "err-bg": "#2A1E1E", "err-text": "#F0A7A2", "bad": "#E0B252", "err": "#F08A85",
    "slack": "#D9A6DA", "on-accent": "#16181B",
}
# the default look, exactly as it was before themes
GREEN_LIGHT = {"accent": "#0F6E56", "accent2": "#1D9E75", "accent-soft": "#E1F5EE", "accent-deep": "#085041",
               "tint": "#EAF4EE", "backdrop": "#DDF1EA"}


def _rgb(hexc):
    h = hexc.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02X}" for c in rgb)


def _hls(h, l, s):
    return _hex(colorsys.hls_to_rgb(h, l, s))


def _lum(hexc):
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in _rgb(hexc))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def parse(spec):
    """(colour as #RRGGBB, dark?) from "blue", "blue dark", "#1A73E8", "dark", ... or a ValueError."""
    words = (spec or DEFAULT).strip().lower().split()
    dark = "dark" in words
    words = [w for w in words if w not in ("dark", "light")] or [DEFAULT]
    if len(words) != 1:
        raise ValueError(f"theme {spec!r}: one colour, then 'dark' if wanted")
    w = words[0]
    if w in PRESETS:
        return PRESETS[w], dark
    if re.fullmatch(r"#?[0-9a-f]{6}", w):
        return "#" + w.lstrip("#").upper(), dark
    raise ValueError(f"theme {spec!r}: use one of {', '.join(PRESETS)}, or a colour as #RRGGBB, then 'dark' if wanted")


def palette(spec=None):
    """All the colours of a theme: CSS variable name -> value (with "backdrop", the presenter's circle)."""
    colour, dark = parse(spec)
    h, l, s = colorsys.rgb_to_hls(*_rgb(colour))
    base = dict(DARK if dark else LIGHT)
    if not dark and colour == PRESETS["green"]:
        return {**base, **GREEN_LIGHT}
    if dark:
        acc = {"accent": _hls(h, 0.66, min(s, 0.60)), "accent2": _hls(h, 0.52, min(s, 0.55)),
               "accent-soft": _hls(h, 0.22, min(s, 0.35)), "accent-deep": _hls(h, 0.84, min(s, 0.50)),
               "tint": _hls(h, 0.15, min(s, 0.25)), "backdrop": _hls(h, 0.25, min(s, 0.30))}
    else:
        accent = colour                      # the colour itself, darkened until text in it reads well
        while contrast(accent, base["bg"]) < 4.5:
            l *= 0.92
            accent = _hls(h, l, s)
        acc = {"accent": accent, "accent2": _hls(h, 0.37, min(s, 0.70)),
               "accent-soft": _hls(h, 0.92, min(s, 0.60)), "accent-deep": _hls(h, 0.17, min(s, 0.82)),
               "tint": _hls(h, 0.935, min(s, 0.35)), "backdrop": _hls(h, 0.905, min(s, 0.50))}
    return {**base, **acc}


def css(spec=None):
    """The theme as CSS variables, for the slides' <style>."""
    return ":root { " + " ".join(f"--{k}: {v};" for k, v in palette(spec).items()) + " }\n"


def backdrop_bgr(spec=None):
    """The presenter's circle, as OpenCV's (B, G, R) 0-255."""
    r, g, b = _rgb(palette(spec)["backdrop"])
    return round(b * 255), round(g * 255), round(r * 255)


def gallery_order():
    """The themes as numbered in the gallery: the 8 colours light, then the same 8 dark."""
    return list(PRESETS) + [f"{k} dark" for k in PRESETS]


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for k, v in palette(" ".join(sys.argv[1:])).items():
            print(f"  --{k}: {v}")
    else:
        for n, k in enumerate(gallery_order(), 1):
            print(f"{n:2d}  {k}")
