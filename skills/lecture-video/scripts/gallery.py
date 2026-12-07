"""Make the chooser material shown to the user when a lecture starts (presenter gallery, voice tour).

  python3 gallery.py presenters            # -> <cache>/gallery/presenters.png (all looks, numbered)
  python3 gallery.py voices [female|male]  # -> <cache>/gallery/voice_tour[_female|_male].wav (all voices,
                                           #    or those that match the presenter) + one clip per voice
  python3 gallery.py themes [PRESENTER]    # -> <cache>/gallery/themes.png (16 colour themes, numbered,
                                           #    each with the presenter in its circle)
  python3 gallery.py choice                # print the last choice (presenter, voice, theme), if any
  python3 gallery.py choice PRESENTER VOICE [THEME]   # remember a choice (offered first next time)

Everything is cached, so after the first run this takes a second. The voice tour runs in the voice
environment by itself (it calls make_voice.py --tour).
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import cast  # noqa: E402
import theme  # noqa: E402

OUT = engine.CACHE / "gallery"
CHOICE = engine.CACHE / "last_choice.json"


def presenters():
    OUT.mkdir(parents=True, exist_ok=True)
    cards = []
    for n, (key, look) in enumerate(cast.choices().items(), 1):
        pic = look["image"]                          # the user's own picture, as it is
        mime = "image/" + {".jpg": "jpeg", ".jpeg": "jpeg"}.get(pic.suffix.lower(), pic.suffix.lower()[1:])
        cls = "photo"
        img = f"data:{mime};base64," + base64.b64encode(pic.read_bytes()).decode()   # self-contained page
        gender = f" ({look['gender']})" if look["gender"] else ""
        cards.append(f"""<div class="card"><div class="pic"><img class="{cls}" src="{img}"></div>
<div class="name"><span class="n">{n}</span>{look['label']} <span class="k">{key}</span></div>
<div class="about">{look['about']}</div>
<div class="voice">voice: {look['voice'].replace('kokoro_', '').title()}{gender}</div></div>""")
    cols = 4
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body {{ margin: 0; width: 1800px; background: #F7F6F2; font-family: -apple-system, "Helvetica Neue", "Segoe UI", sans-serif; }}
h1 {{ font-size: 40px; font-weight: 600; margin: 40px 48px 8px; color: #1F1E1B; }}
p.sub {{ font-size: 24px; color: #6B6A64; margin: 0 48px 24px; }}
.grid {{ display: grid; grid-template-columns: repeat({cols}, minmax(0, 1fr)); gap: 24px; padding: 0 48px 48px; }}
.card {{ background: #fff; border-radius: 22px; padding: 16px 18px 20px; border: 1.5px solid #E2E0D8; }}
.pic {{ background: #DDF1EA; border-radius: 16px; height: 370px; overflow: hidden; display: flex; justify-content: center; }}
.pic img.photo {{ width: 100%; height: 100%; object-fit: cover; object-position: 50% 30%; }}
.pic img.drawn {{ width: 100%; height: 100%; object-fit: contain; }}
.name {{ font-size: 30px; font-weight: 600; margin-top: 14px; color: #1F1E1B; }}
.n {{ display: inline-block; width: 40px; height: 40px; line-height: 40px; text-align: center; border-radius: 50%;
      background: #0F6E56; color: #fff; font-size: 22px; margin-right: 10px; vertical-align: 3px; }}
.k {{ font-family: Menlo, Consolas, monospace; font-size: 18px; color: #8A8880; font-weight: 400; margin-left: 4px; }}
.about {{ font-size: 20px; color: #3D3C38; margin-top: 6px; line-height: 1.35; min-height: 54px; }}
.voice {{ font-size: 19px; color: #0F6E56; margin-top: 6px; }}
</style></head><body><h1>Presenters</h1>
<p class="sub">Write the number or the name of the one you want. The voice shown is the usual one; the voice is chosen next.</p>
<div class="grid">{''.join(cards)}</div></body></html>"""
    html = OUT / "presenters.html"
    html.write_text(doc, encoding="utf-8")
    png = OUT / "presenters.png"
    rows = (len(cards) + cols - 1) // cols
    subprocess.run([str(engine.CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", f"--window-size=1800,{180 + rows * 580}",
                    "--allow-file-access-from-files", f"--screenshot={png}", html.as_uri()], check=True, capture_output=True)
    print(png)


# the slides every theme card shows: a section card, and a content slide with a highlighted line
THEME_LECTURE = {
    "label": "Your topic · Lecture 1",
    "slides": [
        {"id": "part", "type": "section", "number": "1", "title": "Why teams use it", "short": "Why",
         "goal": "Know what problem it solves, and for whom", "beats": [{"text": "x"}]},
        {"id": "next", "type": "section", "number": "2", "title": "How it works", "short": "How",
         "goal": "x", "beats": [{"text": "x"}]},
        {"id": "why", "type": "content", "kicker": "Part 1 · Why", "heading": "Why it matters",
         "blocks": [{"id": "points", "type": "bullets", "items": [
             "Everyone agrees on the **shape** of the data",
             "Breaking changes are caught **before** they ship",
             "Each dataset has an **owner**"]}],
         "beats": [{"text": "x", "show": "points:2"}]},
    ],
}


def themes(presenter=None):
    """The 16 themes (8 colours, light and dark), numbered, each as a section card and a content
    slide with the presenter on its circle: the picture shown when the user picks the colours."""
    import render_slides
    who = presenter or json.loads(choice_text() or "{}").get("presenter") or next(iter(cast.choices()))
    layers = cast.layers(who)
    if not (layers / "done").exists():
        subprocess.run([str(engine.VIDEO_PY), str(engine.SCRIPTS / "picture" / "prepare.py"),
                        str(cast.get(who)["image"]), str(layers)], check=True, capture_output=True)
    d = OUT / "themes"
    d.mkdir(parents=True, exist_ok=True)
    size, right = 560, 24          # the presenter's square and margin, as animate.SIZE and assemble.MARGIN_RIGHT
    r, cx, cy = 330 * size / 800, 400 * size / 800, 470 * size / 800      # the circle, as animate.backdrop draws it
    cards = []
    for n, t in enumerate(theme.gallery_order(), 1):
        lec = dict(THEME_LECTURE, theme=t)
        pal = theme.palette(t)
        sec = render_slides.page(lec, lec["slides"][0], "")
        con = render_slides.page(lec, lec["slides"][2], "points:2").replace("</body>", f"""
<div style="position:absolute; left:{1920 - size - right}px; top:{1080 - size}px; width:{size}px; height:{size}px">
 <div style="position:absolute; left:{cx - r:.0f}px; top:{cy - r:.0f}px; width:{2 * r:.0f}px; height:{2 * r:.0f}px;
             border-radius:50%; background:{pal['backdrop']}"></div>
 <img src="{(layers / 'image.png').as_uri()}" style="position:absolute; left:0; top:0; width:{size}px; height:{size}px;
      mask-image:url('{(layers / 'mask.png').as_uri()}'); mask-mode:luminance; mask-size:100% 100%"></div></body>""")
        (d / f"{n:02d}_section.html").write_text(sec, encoding="utf-8")
        (d / f"{n:02d}_content.html").write_text(con, encoding="utf-8")
        frames = "".join(f'<div class="mini"><iframe src="{(d / f"{n:02d}_{k}.html").as_uri()}"></iframe></div>'
                         for k in ("section", "content"))
        cards.append(f'<div class="card"><div class="name"><span class="n">{n}</span>{t}</div>{frames}</div>')
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body {{ margin: 0; width: 1800px; background: #F7F6F2; font-family: -apple-system, "Helvetica Neue", "Segoe UI", sans-serif; }}
h1 {{ font-size: 40px; font-weight: 600; margin: 40px 48px 8px; color: #1F1E1B; }}
p.sub {{ font-size: 24px; color: #6B6A64; margin: 0 48px 24px; }}
.grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 24px; padding: 0 48px 48px; }}
.card {{ background: #fff; border-radius: 22px; padding: 16px 18px 18px; border: 1.5px solid #E2E0D8; }}
.name {{ font-size: 28px; font-weight: 600; margin-bottom: 12px; color: #1F1E1B; }}
.n {{ display: inline-block; width: 40px; height: 40px; line-height: 40px; text-align: center; border-radius: 50%;
      background: #1F1E1B; color: #fff; font-size: 22px; margin-right: 10px; vertical-align: 3px; }}
.mini {{ width: 352px; height: 198px; overflow: hidden; border-radius: 10px; margin-top: 10px; border: 1px solid #E2E0D8; }}
.mini iframe {{ width: 1920px; height: 1080px; border: 0; transform: scale(0.18333); transform-origin: 0 0; }}
</style></head><body><h1>Colours</h1>
<p class="sub">Write a number, or give your own colour (for example your brand's, as #RRGGBB), light or dark.</p>
<div class="grid">{''.join(cards)}</div></body></html>"""
    html = OUT / "themes.html"
    html.write_text(doc, encoding="utf-8")
    png = OUT / "themes.png"
    subprocess.run([str(engine.CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=1800,2240", "--virtual-time-budget=5000",
                    "--allow-file-access-from-files", f"--screenshot={png}", html.as_uri()], check=True, capture_output=True)
    print(png)


def voices(gender=None):
    if gender not in (None, cast.F, cast.M):
        sys.exit(f"voices: female, male or nothing (all voices), not {gender!r}")
    subprocess.run([str(engine.VOICE_PY), str(engine.SCRIPTS / "make_voice.py"), "--tour", str(OUT),
                    *([gender] if gender else [])], check=True)


def choice_text():
    return CHOICE.read_text(encoding="utf-8") if CHOICE.exists() else ""


def choice(args):
    if args:
        if len(args) > 2:
            try:
                theme.parse(args[2])
            except ValueError as e:                  # it names the right forms
                sys.exit(str(e))
        CHOICE.parent.mkdir(parents=True, exist_ok=True)
        CHOICE.write_text(json.dumps({"presenter": args[0], "voice": args[1],
                                      **({"theme": args[2]} if len(args) > 2 else {})}), encoding="utf-8")
    print(choice_text() or "{}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "presenters":
        presenters()
    elif what == "themes":
        themes(sys.argv[2] if len(sys.argv) > 2 else None)
    elif what == "voices":
        voices(sys.argv[2] if len(sys.argv) > 2 else None)
    elif what == "choice":
        choice(sys.argv[2:])
    else:
        sys.exit(__doc__)
