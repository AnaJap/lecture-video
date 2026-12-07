"""Print a Jupyter notebook as a compact outline to plan a lecture from (standard library only).

  python3 notebook_outline.py NOTEBOOK.ipynb [--max-output-lines 25]

Shows the headings (the numbered ### subsections become the lecture's section cards), every
markdown cell, every code cell with its saved outputs (stdout, results, errors), and at the end the
links found in the notebook (for the closing resources slide). Nothing is executed: the outputs are
the ones saved in the notebook, so run the notebook first if they are missing or stale.
"""
import argparse
import json
import re
from pathlib import Path

ANSI_ESC = re.compile(r"\x1b\[[0-9;]*m")
MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
URL = re.compile(r"https?://[^\s)\]>\"'`]+")


def text_of(x):
    return "".join(x) if isinstance(x, list) else (x or "")


def clip(s, n):
    lines = ANSI_ESC.sub("", s).rstrip("\n").split("\n")
    if len(lines) > n:
        lines = lines[:n] + [f"... ({len(lines) - n} more lines)"]
    return "\n".join(lines)


def outputs(cell, n):
    out = []
    for o in cell.get("outputs", []):
        t = o.get("output_type")
        if t == "stream":
            out.append(("stdout" if o.get("name") != "stderr" else "stderr", clip(text_of(o.get("text")), n)))
        elif t in ("execute_result", "display_data"):
            d = o.get("data", {})
            if "text/plain" in d:
                out.append(("result", clip(text_of(d["text/plain"]), n)))
            elif "image/png" in d:
                out.append(("image", "(a picture: chart or diagram)"))
        elif t == "error":
            out.append(("error", f"{o.get('ename')}: {ANSI_ESC.sub('', o.get('evalue', ''))[:400]}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("notebook")
    ap.add_argument("--max-output-lines", type=int, default=25)
    a = ap.parse_args()
    path = Path(a.notebook)
    nb = json.loads(path.read_text(encoding="utf-8"))
    kernel = nb.get("metadata", {}).get("kernelspec", {}).get("display_name", "?")
    cells = nb["cells"]
    print(f"# Outline of {path.name}  ({len(cells)} cells, kernel: {kernel})\n")

    heads = [l for c in cells if c["cell_type"] == "markdown" for l in text_of(c["source"]).splitlines()
             if l.startswith("#")]
    print("## Headings")
    for h in heads:
        print("  " + h)
    print()

    print("## Cells")
    for i, c in enumerate(cells):
        src = text_of(c["source"]).rstrip()
        if not src and not c.get("outputs"):
            continue
        if c["cell_type"] == "markdown":
            print(f"\n[{i}] markdown\n{src}")
        elif c["cell_type"] == "code":
            print(f"\n[{i}] code\n```\n{src}\n```")
            for kind, body in outputs(c, a.max_output_lines):
                print(f"--- {kind}:\n{body}")
            if not c.get("outputs"):
                print("--- (no saved output)")

    print("\n## Links (for the resources slide)")
    seen = set()
    for c in cells:
        src = text_of(c["source"])
        for title, url in MD_LINK.findall(src):
            if url not in seen:
                seen.add(url)
                print(f"  - {title}: {url}")
    for c in cells:
        for url in URL.findall(text_of(c["source"])):
            url = url.rstrip(".,;:")
            if url not in seen and "localhost" not in url and "127.0.0.1" not in url:
                seen.add(url)
                print(f"  - (no title): {url}")
    if not seen:
        print("  (none)")


if __name__ == "__main__":
    main()
