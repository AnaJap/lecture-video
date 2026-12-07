"""Get a picture presenter ready to talk (run in the video environment; once per picture, cached).

  <engine>/.venv-lipsync/bin/python prepare.py IMAGE OUT_DIR

1. The picture is made square, 1024 px (a taller picture keeps its top part, where the face is).
2. The face points and the cut-out: the bundled presenters come with them (characters/faces/, made
   once with Apple Vision). For any other picture a face finder makes them: Apple Vision on a Mac
   (face_points.swift, built into macOS), MediaPipe elsewhere (face_points_mp.py).
3. rig.py measures the eyelids, iris, lips, brows and chin.
Writes OUT_DIR/image.png, mask.png, points.json, rig.json, rig_debug.png (check the lines),
preview.png (on the lecture's mint circle) and done. Exits with a clear message when the picture
cannot be animated (no face found, eyes or mouth not visible).
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import cast  # noqa: E402
import engine  # noqa: E402
import rig as rigmod  # noqa: E402

SIZE = 1024


def square(img):
    h, w = img.shape[:2]
    if h > w:                                   # portrait: keep the top part (head and shoulders)
        y = int((h - w) * 0.25)
        img = img[y:y + w]
    elif w > h:
        x = (w - h) // 2
        img = img[:, x:x + h]
    return cv2.resize(img, (SIZE, SIZE), interpolation=cv2.INTER_AREA if img.shape[0] > SIZE else cv2.INTER_CUBIC)


def face_points_tool():
    """Compile face_points.swift once (about 30 s) and keep the program in the cache."""
    src = HERE / "face_points.swift"
    h = hashlib.sha1(src.read_bytes()).hexdigest()[:10]
    exe = engine.CACHE / "tools" / f"face_points-{h}"
    if not exe.exists():
        swiftc = shutil.which("swiftc")
        if not swiftc:
            sys.exit("Swift is missing: install Apple's command line tools with `xcode-select --install` "
                     "(the user has to run it).")
        exe.parent.mkdir(parents=True, exist_ok=True)
        print("building the face finder (once, about 30 s)", flush=True)
        subprocess.run([swiftc, "-O", str(src), "-o", str(exe)], check=True, capture_output=True)
    return exe


def preview(img, mask):
    """The picture cut out on the mint circle the lecture uses, 560 px."""
    import animate   # noqa: E402  (scripts/animate.py: the backdrop circle)
    fig = np.dstack([img, mask]).astype(np.float32)
    fig = cv2.resize(fig, (animate.SIZE, animate.SIZE), interpolation=cv2.INTER_AREA) / 255
    fig[..., :3] *= fig[..., 3:4]
    out = animate.over(fig, animate.backdrop())
    a = out[..., 3:4]
    rgb = np.where(a > 1e-4, out[..., :3] / np.maximum(a, 1e-4), 0)
    return (np.clip(np.concatenate([rgb, a], 2), 0, 1) * 255 + 0.5).astype(np.uint8)


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if img is None:
        sys.exit(f"cannot read {src}")
    img = square(img)
    cv2.imwrite(str(out / "image.png"), img)
    ready = cast.ready_faces(src)
    if ready:                                   # a bundled presenter: no face finder needed
        shutil.copyfile(ready[0], out / "points.json")
        shutil.copyfile(ready[1], out / "mask.png")
    else:
        if engine.FACE_FINDER == "vision":
            cmd = [str(face_points_tool())]
        else:
            cmd = [sys.executable, str(HERE / "face_points_mp.py")]
        r = subprocess.run(cmd + [str(out / "image.png"), str(out / "mask.png"), str(out / "points.json")],
                           capture_output=True, text=True)
        if r.returncode or not (out / "points.json").exists():
            sys.exit(f"finding the face failed: {(r.stderr or r.stdout).strip()[-400:]}")
    pts = json.loads((out / "points.json").read_text(encoding="utf-8"))
    if not pts.get("landmarks"):
        sys.exit(f"no face found in {src.name}: use a front-facing head-and-shoulders picture")
    if abs(pts.get("yaw", 0)) > 0.35 or abs(pts.get("roll", 0)) > 0.3:
        print(f"warning: the head in {src.name} is turned or tilted; front-facing pictures animate best")
    mask = cv2.imread(str(out / "mask.png"), cv2.IMREAD_GRAYSCALE)
    if mask is None or (mask > 128).mean() < 0.1:
        sys.exit(f"could not cut the character out of {src.name}: use a plain background")
    rig = rigmod.make_rig(img, pts)
    (out / "rig.json").write_text(json.dumps(rig, indent=1), encoding="utf-8")
    cv2.imwrite(str(out / "rig_debug.png"), rigmod.debug_image(img, rig))
    bad = rigmod.problems(rig)
    if bad:
        sys.exit(f"{src.name} cannot be animated well:\n  " + "\n  ".join(bad) +
                 f"\nsee {out / 'rig_debug.png'}; a picture with the eyes open and the mouth closed works best")
    cv2.imwrite(str(out / "preview.png"), preview(img, mask))
    (out / "done").write_text(src.name, encoding="utf-8")
    print(f"ready: {out}")


if __name__ == "__main__":
    main()
