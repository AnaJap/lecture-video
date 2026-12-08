"""Render a lecture's slides (1920x1080 PNG) with headless Chrome (standard library only).

  python3 render_slides.py LECTURE.json OUT_DIR
  python3 render_slides.py LECTURE.json OUT_DIR --pdf DECK.pdf   # also a slide deck (one page per slide)

Every slide is rendered once plain, and once for every highlight state its beats use ("show"):
while the narrator talks about a table row, code line, output line or bullet, that part lights
up and the rest of the slide dims. A state is saved as <slide id>__<show>.png (lecture.state_name).
Unchanged slides are not re-rendered. The bottom-right corner (560x560) is kept free for the presenter,
and content that would not fit is scaled down to fit.
"""
import html
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import theme  # noqa: E402
import lecture  # noqa: E402

PY_KW = set("""import from as def return class if elif else for in while try except finally with lambda yield
pass raise not and or is None True False print""".split())
SQL_KW = set("""SELECT FROM WHERE GROUP BY ORDER HAVING AS JOIN LEFT RIGHT INNER OUTER FULL CROSS ON USING
WITH RECURSIVE UNION ALL DISTINCT LIMIT OFFSET CASE WHEN THEN ELSE END AND OR NOT IN IS NULL LIKE BETWEEN
INSERT INTO VALUES UPDATE SET DELETE CREATE TABLE VIEW REPLACE DROP ALTER ADD COLUMN TEMP TEMPORARY OR
CAST INT BIGINT STRING DOUBLE FLOAT DECIMAL BOOLEAN DATE TIMESTAMP VARIANT ARRAY MAP STRUCT TRUE FALSE
EXTEND AGGREGATE PIVOT UNPIVOT QUALIFY OVER PARTITION ASC DESC DECLARE VARIABLE BEGIN LOOP IF ELSEIF
WHILE DO FOR LEAVE ITERATE RETURN RETURNS FUNCTION EXISTS COLLATE ASOF NEAREST LATERAL WINDOW""".split())
BASE = Path(".")       # the lecture's folder: image paths are relative to it
TOKEN = re.compile(r"""(?P<c>--.*$|\#.*$)|(?P<p>'''|\"\"\")|(?P<s>'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")"""
                   r"""|(?P<o>\|>)|(?P<n>\b\d+(?:\.\d+)?\b)|(?P<w>[A-Za-z_][A-Za-z_0-9]*)|(?P<x>.)""")


def md(text):
    """Escape, then `code`, **bold** and line breaks."""
    t = html.escape(str(text))
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return t.replace("\n", "<br>")


def highlight(line):
    out = []
    for m in TOKEN.finditer(line):
        kind, tok = m.lastgroup, m.group()
        esc = html.escape(tok)
        if kind == "w":
            after = line[m.end():m.end() + 1]
            if tok in PY_KW or tok in SQL_KW:
                out.append(f'<span class="k">{esc}</span>')
            elif after == "(":
                out.append(f'<span class="f">{esc}</span>')
            else:
                out.append(esc)
        elif kind in ("c", "s", "n"):
            out.append(f'<span class="{kind}">{esc}</span>')
        elif kind == "o":
            out.append(f'<span class="k">{esc}</span>')
        else:
            out.append(esc)
    return "".join(out)


CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1920px; height: 1080px; overflow: hidden; }
body { background: var(--bg); color: var(--text); font-family: -apple-system, "SF Pro Display", "Helvetica Neue", "Segoe UI", sans-serif;
       position: relative; }
body.tint { background: linear-gradient(135deg, var(--bg) 0%, var(--tint) 100%); }
.top { position: absolute; top: 56px; left: 96px; right: 96px; display: flex; justify-content: space-between;
       font-size: 24px; color: var(--muted); letter-spacing: .2px; }
.brand { color: var(--accent); font-weight: 600; }
.main { position: absolute; top: 150px; left: 96px; width: 1240px; transform-origin: top left; }
h1 { font-size: 64px; font-weight: 600; line-height: 1.12; margin-bottom: 28px; letter-spacing: -.5px; }
h2 { font-size: 30px; font-weight: 500; color: var(--accent); margin-bottom: 14px; }
h3 { font-size: 26px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 1.5px; margin-bottom: 12px; }
p, li { font-size: 34px; line-height: 1.45; color: var(--body); }
p.lead { margin-bottom: 22px; }
ul { margin-left: 36px; } li { margin-bottom: 14px; }
code, .mono { font-family: "SF Mono", Menlo, Consolas, monospace; font-size: .9em; background: var(--chip); padding: 2px 8px; border-radius: 6px; }
pre { font-family: "SF Mono", Menlo, Consolas, monospace; border-radius: 14px; white-space: pre; width: max-content; min-width: 100%; }
.row { display: flex; gap: 28px; align-items: flex-start; }
.row > .blk { flex: 0 1 auto; }
.row pre { min-width: 0; }
.blk { position: relative; margin-bottom: 18px; }
.blabel { font-size: 22px; color: var(--muted); margin-bottom: 6px; font-weight: 500; }
.ln { display: block; margin: 0 -32px; padding: 0 32px; border-left: 6px solid transparent; }
.code { background: #1E1E24; color: #E6E4DC; font-size: 27px; line-height: 1.5; padding: 26px 32px; }
.code .k { color: #7FB8F0; } .code .s { color: #F0B27A; } .code .n { color: #B5E08B; } .code .f { color: #D7B7F5; }
.code .c { color: #8C919B; font-style: italic; }
.dark .code { box-shadow: 0 0 0 1.5px var(--line); }   /* a dark slide: the code block's edge */
.out { background: var(--surface); border: 1.5px solid var(--line); color: var(--out-text); font-size: 24px; line-height: 1.4; padding: 20px 28px; }
.out .ln { margin: 0 -28px; padding: 0 28px; }
.out.err { border-color: var(--err-line); background: var(--err-bg); color: var(--err-text); }
table { border-collapse: collapse; font-size: 30px; width: 100%; margin-top: 10px; }
th { text-align: left; color: var(--muted); font-weight: 500; padding: 14px 20px; border-bottom: 2px solid var(--line2); }
td { padding: 18px 20px; border-bottom: 1px solid var(--line3); vertical-align: top; }
td.mono { background: none; padding: 18px 20px; font-size: 27px; border-radius: 0; }
.bad { color: var(--bad); } .err { color: var(--err); } .good { color: var(--accent); }
.tag { display: inline-block; font-size: 26px; padding: 6px 16px; border-radius: 30px; background: var(--accent-soft); color: var(--accent-deep); margin-bottom: 30px; }
.big { font-size: 40px; line-height: 1.5; }
.foot { position: absolute; left: 96px; bottom: 56px; font-size: 22px; color: var(--faint); }

/* section card */
.secnum { font-size: 150px; font-weight: 700; color: var(--accent); line-height: 1; letter-spacing: -3px; margin-bottom: 18px; }
.goal { background: var(--surface); border-left: 8px solid var(--accent2); border-radius: 14px; padding: 26px 34px; margin-top: 8px;
        box-shadow: 0 2px 10px var(--shadow); }
.goal .gl { font-size: 24px; color: var(--accent); font-weight: 600; text-transform: uppercase; letter-spacing: 1.5px; margin-bottom: 8px; }
.goal p { font-size: 40px; line-height: 1.4; color: var(--text); }
.progress { display: flex; flex-wrap: wrap; gap: 14px; margin-top: 46px; }
.pill { font-size: 24px; padding: 10px 20px; border-radius: 30px; background: var(--chip); color: var(--faint); }
.pill.done { background: var(--accent-soft); color: var(--accent); }
.pill.done::before { content: "\\2713  "; }
.pill.now { background: var(--accent); color: var(--on-accent); font-weight: 600; }

/* resources */
.res ul { list-style: none; margin-left: 0; }
.res li { font-size: 30px; margin-bottom: 10px; padding: 6px 14px; margin-left: -14px; border-radius: 10px; }
.res .path { font-size: 27px; }
.res .what { color: var(--muted); }
.res .url { display: block; font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 22px; color: var(--accent); }
.slack { display: flex; gap: 26px; align-items: center; background: var(--surface); border: 1.5px solid var(--line);
         border-radius: 16px; padding: 24px 30px; margin-top: 16px; }
.slack .hash { flex: none; width: 76px; height: 76px; border-radius: 18px; background: #4A154B; color: #FFFFFF;
               font-size: 50px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.slack p { font-size: 30px; line-height: 1.4; }
.slack .chan { font-family: "SF Mono", Menlo, Consolas, monospace; font-weight: 600; color: var(--slack); }
.slack .hash.ask { background: var(--accent); color: var(--on-accent); }

/* pictures */
.fig { text-align: left; }
.fig img { display: block; max-width: 100%; max-height: 640px; border-radius: 14px; border: 1.5px solid var(--line); background: #fff; }
.fig figcaption { font-size: 24px; color: var(--muted); margin-top: 10px; }
.fig.on img { border-color: var(--hl); box-shadow: 0 0 0 6px var(--hl-fill); }

/* highlight states */
/* Dim with opacity, not an overlay box: a code line wider than the slide makes its <pre> overflow
   the block, and an overlay sized to the block left the overflow undimmed (a dark strip on the right). */
.focus .blk:not(.on) { opacity: .30; }
.tint.focus .blk:not(.on) { opacity: .28; }
.has-hl tr.trow:not(.hl), .has-hl li:not(.hl) { opacity: .32; }
.has-hl .ln:not(.hl) { opacity: .42; }
.code .ln.hl { background: var(--hl-code); border-left-color: var(--hl-code-bar); opacity: 1; }
.out .ln.hl { background: var(--hl-out); border-left-color: var(--hl); }
.out.err .ln.hl { background: var(--hl-err); border-left-color: var(--hl); }
tr.trow.hl td { background: var(--hl-fill); }
tr.trow.hl td:first-child { box-shadow: inset 6px 0 0 var(--hl); }
li.hl { background: var(--hl-fill); border-radius: 10px; box-shadow: -14px 0 0 var(--hl-fill), -20px 0 0 var(--hl); }
.res li.hl { box-shadow: inset 6px 0 0 var(--hl); }
.note.on p, .slack.on { background: var(--hl-fill); }
.note.on p { border-radius: 10px; padding: 8px 16px; margin-left: -16px; box-shadow: inset 6px 0 0 var(--hl); }
.slack.on { border-color: var(--hl); box-shadow: inset 6px 0 0 var(--hl); }
"""

FIT = """<script>
(function () {
  var m = document.querySelector('.main');
  var maxH = 1080 - 120 - m.offsetTop, maxW = m.clientWidth;
  var s = Math.min(1, maxH / m.scrollHeight, maxW / m.scrollWidth);
  if (s < 1) m.style.transform = 'scale(' + s.toFixed(3) + ')';
  document.title = 'fit ' + s.toFixed(3);
})();
</script>"""


# ---------- blocks ----------
def wrap(b, inner, refs):
    bid = b.get("id")
    on = bid in refs
    lines = refs.get(bid) or set()
    cls = "blk" + (" on" if on else "") + (" has-hl" if lines else "") + (" note" if b["type"] == "note" else "")
    label = f'<div class="blabel">{md(b["label"])}</div>' if b.get("label") else ""
    return f'<div class="{cls}">{label}{inner(lines)}</div>'


def block(b, refs):
    t = b["type"]
    if t == "row":
        return '<div class="row">' + "".join(block(x, refs) for x in b["blocks"]) + "</div>"
    if t in ("code", "output"):
        src = b["text"].strip("\n").split("\n")
        cls = "code" if t == "code" else "out " + b.get("style", "")

        def inner(hl):
            # an empty span has no height, so a blank line gets a no-break space and keeps its place
            body = "".join(f"<span class='ln{' hl' if i in hl else ''}'>"
                           f"{(highlight(l) if t == 'code' else html.escape(l)) or '&nbsp;'}</span>"
                           for i, l in enumerate(src, 1))
            size = f' style="font-size:{b["size"]}px"' if b.get("size") else ""
            return f"<pre class='{cls}'{size}>{body}</pre>"
        return wrap(b, inner, refs)
    if t == "table":
        cols = b.get("cols", [])

        def inner(hl):
            head = "".join(f"<th>{md(h)}</th>" for h in b.get("header", []))
            rows = ""
            for i, r in enumerate(b["rows"], 1):
                cells = "".join(f"<td class='{cols[j] if j < len(cols) else ''}'>{md(c)}</td>" for j, c in enumerate(r))
                rows += f"<tr class='trow{' hl' if i in hl else ''}'>{cells}</tr>"
            return f"<table>{'<tr>' + head + '</tr>' if head else ''}{rows}</table>"
        return wrap(b, inner, refs)
    if t == "bullets":
        def inner(hl):
            return "<ul>" + "".join(f"<li class='{'hl' if i in hl else ''}'>{md(x)}</li>"
                                    for i, x in enumerate(b["items"], 1)) + "</ul>"
        return wrap(b, inner, refs)
    if t == "note":
        return wrap(b, lambda hl: f"<p>{md(b['text'])}</p>", refs)
    if t == "image":
        src = (BASE / b["src"]).resolve()
        h = f' style="max-height:{int(b["height"])}px"' if b.get("height") else ""
        cap = f"<figcaption>{md(b['caption'])}</figcaption>" if b.get("caption") else ""
        return wrap(b, lambda hl: f'<figure class="fig{" on" if b.get("id") in refs else ""}"><img src="{src.as_uri()}"{h}>{cap}</figure>', refs)
    raise ValueError(f"unknown block type {t}")


# ---------- slides ----------
def s_title(s, refs, lec):
    tag = f'<div class="tag">{md(s["tag"])}</div>' if s.get("tag") else ""
    sub = f'<p class="big">{md(s["subtitle"])}</p>' if s.get("subtitle") else ""
    return f'<div class="main" style="top:300px">{tag}<h1 style="font-size:84px">{md(s["title"])}</h1>{sub}</div>'


def s_content(s, refs, lec):
    parts = []
    if s.get("kicker"):
        parts.append(f"<h2>{md(s['kicker'])}</h2>")
    if s.get("heading"):
        parts.append(f"<h1>{md(s['heading'])}</h1>")
    if s.get("intro"):
        parts.append(f"<p class='lead'>{md(s['intro'])}</p>")
    parts += [block(b, refs) for b in s.get("blocks", [])]
    return f'<div class="main">{"".join(parts)}</div>'


def s_section(s, refs, lec):
    secs = lecture.sections(lec)
    idx = next(i for i, x in enumerate(secs) if x["id"] == s["id"])
    pills = "".join(f'<span class="pill {"done" if i < idx else "now" if i == idx else ""}">'
                    f'{md(x["number"])} {md(x.get("short", ""))}</span>' for i, x in enumerate(secs))
    return (f'<div class="main" style="top:200px"><div class="secnum">{md(s["number"])}</div>'
            f'<h1>{md(s["title"])}</h1>'
            f'<div class="goal"><div class="gl">{md(s.get("goal_label", "Goal of this part"))}</div><p>{md(s["goal"])}</p></div>'
            f'<div class="progress">{pills}</div></div>')


def s_resources(s, refs, lec):
    def lst(bid, title, items, fmt):
        hl = refs.get(bid) or set()
        cls = "res blk" + (" on" if bid in refs else "") + (" has-hl" if hl else "")
        lis = "".join(f"<li class='{'hl' if i in hl else ''}'>{fmt(x)}</li>" for i, x in enumerate(items, 1))
        return f'<div class="{cls}"><h3>{md(title)}</h3><ul>{lis}</ul></div>'

    item = lambda x: (f'<span class="mono path">{md(x["path"])}</span>'
                      + (f' <span class="what">· {md(x["note"])}</span>' if x.get("note") else ""))
    parts = []
    if s.get("materials"):
        parts.append(lst("materials", s.get("materials_title", "Materials"), s["materials"], item))
    if s.get("notebooks"):
        parts.append(lst("notebooks", s.get("notebooks_title", "Notebooks to explore"), s["notebooks"], item))
    if s.get("links"):
        parts.append(lst("links", s.get("links_title", "Docs and further reading"), s["links"],
                         lambda x: f'{md(x["title"])}<span class="url">{html.escape(x["url"])}</span>'))
    if s.get("slack"):
        text = s.get("slack_text", "Questions, or something to discuss with colleagues? Reach out "
                                   "in {channel} on Slack.")
        text = md(text).replace("{channel}", f'<span class="chan">{html.escape(s["slack"])}</span>')
        parts.append(f'<div class="slack blk{" on" if "slack" in refs else ""}"><div class="hash">#</div><p>{text}</p></div>')
    if s.get("contact"):
        parts.append(f'<div class="slack blk{" on" if "contact" in refs else ""}"><div class="hash ask">?</div>'
                     f'<p>{md(s["contact"])}</p></div>')
    return f'<div class="main" style="top:140px"><h1>{md(s.get("title", "Keep exploring"))}</h1>{"".join(parts)}</div>'


KINDS = {"title": s_title, "content": s_content, "section": s_section, "resources": s_resources}


def page(lec, s, show):
    refs = lecture.parse_show(show)
    slides = lec["slides"]
    idx = next(i for i, x in enumerate(slides) if x["id"] == s["id"]) + 1
    body_cls = " ".join(filter(None, ["focus" if refs else "", "tint" if s["type"] in ("title", "section") else "",
                                      "dark" if theme.parse(lec.get("theme"))[1] else ""]))
    foot = f'<div class="foot">{md(lec["footer"])}</div>' if lec.get("footer") else ""
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{theme.css(lec.get("theme"))}{CSS}</style></head><body class="{body_cls}">'
            f'<div class="top"><span class="brand">{md(lec.get("label", ""))}</span>'
            f'<span>{idx} / {lec.get("slide_total", len(slides))}</span></div>{KINDS[s["type"]](s, refs, lec)}{foot}{FIT}</body></html>')


def shoot(html_path: Path, png_path: Path):
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([str(engine.CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={prof}", "--force-device-scale-factor=1", "--window-size=1920,1080",
                        "--allow-file-access-from-files", f"--screenshot={png_path}", html_path.as_uri()], check=True, capture_output=True)


def deck(lec, out, pdf):
    """One page per slide (its plain state), printed to a PDF with Chrome: the slides for viewers."""
    pages = "".join(f'<div class="pg"><img src="{(out / (lecture.state_name(s["id"], "") + ".png")).as_uri()}"></div>'
                    for s in lec["slides"])
    doc = ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>@page { size: 1920px 1080px; margin: 0 }"
           "body { margin: 0 } .pg { width: 1920px; height: 1080px; page-break-after: always; overflow: hidden }"
           ".pg img { width: 1920px; height: 1080px; display: block }</style></head><body>" + pages + "</body></html>")
    h = out / "deck.html"
    h.write_text(doc, encoding="utf-8")
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([str(engine.CHROME), "--headless=new", "--disable-gpu", f"--user-data-dir={prof}",
                        "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                        h.as_uri()], check=True, capture_output=True)
    print(f"deck: {len(lec['slides'])} pages -> {pdf}")


def main():
    global BASE
    args = sys.argv[1:]
    pdf = None
    if "--pdf" in args:
        i = args.index("--pdf")
        pdf = Path(args[i + 1]).resolve()
        del args[i:i + 2]
    if len(args) != 2:
        sys.exit(__doc__)
    lec = lecture.load(args[0])
    BASE = Path(lec["_path"]).parent
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    states = {(s["id"], "") for s in lec["slides"]}
    states |= {(s["id"], b.get("show", "")) for s in lec["slides"] for b in s.get("beats", [])}
    by_id = {s["id"]: s for s in lec["slides"]}
    jobs = []
    for sid, show in sorted(states, key=lambda x: (x[0], str(x[1]))):
        name = lecture.state_name(sid, show)
        doc = page(lec, by_id[sid], show)
        h, p = out / f"{name}.html", out / f"{name}.png"
        if p.exists() and h.exists() and h.read_text(encoding="utf-8") == doc:
            continue
        h.write_text(doc, encoding="utf-8")
        jobs.append((h, p))
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda j: shoot(*j), jobs))
    print(f"slides: {len(jobs)} rendered, {len(states) - len(jobs)} unchanged -> {out}")
    if pdf:
        deck(lec, out.resolve(), pdf)


if __name__ == "__main__":
    main()
