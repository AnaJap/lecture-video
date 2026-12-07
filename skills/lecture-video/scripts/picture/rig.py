"""Find the lines a picture presenter needs for talking: eyelids and iris (for blinks), the line between
the lips (for opening the mouth), brows, chin. Starts from Apple Vision's face points (face_points.swift),
then reads the picture's own colours. Used by prepare.py.

  python rig.py IMAGE POINTS.json OUT_RIG.json [DEBUG.png]
"""
import json
from pathlib import Path
import sys

import cv2
import numpy as np


def ss_(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def _fit(xs, ys, deg, x_all):
    p = np.polyfit(np.asarray(xs, float), np.asarray(ys, float), deg)
    return np.polyval(p, x_all)


def _run(mask_row, i, gap=3):
    """Length of the run of True around index i, bridging gaps up to `gap` (eye highlights)."""
    n = len(mask_row)
    a = i
    miss = 0
    while a > 0 and miss <= gap:
        a -= 1
        miss = 0 if mask_row[a] else miss + 1
    a += miss
    b = i
    miss = 0
    while b < n - 1 and miss <= gap:
        b += 1
        miss = 0 if mask_row[b] else miss + 1
    b -= miss
    return a, b


def _median(v, n):
    k = n // 2
    p = np.pad(v, k, mode="edge")
    return np.array([np.median(p[i:i + n]) for i in range(len(v))])


def eye(hsv, pupil, lm_eye, chroma):
    """Per column: lash top T, upper lid edge U, lower lid edge L. chroma: colourfulness (Lab) per pixel."""
    S, V = hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    px, py = int(round(pupil[0])), int(round(pupil[1]))
    x0, x1 = int(min(p[0] for p in lm_eye)) - 30, int(max(p[0] for p in lm_eye)) + 30
    y0, y1 = py - 45, py + 45
    sclera = (S < 55) & (V > 120)
    # iris, any colour (brown, blue-grey, green): step out from the pupil until the eye white starts,
    # on rows just below the pupil point (the white highlight sits above it). If the iris touches
    # the eye corner on one side (no white there), the other side gives the radius.
    white = (S < 55) & (V > 150)
    ew = max(p[0] for p in lm_eye) - min(p[0] for p in lm_eye)
    reach = int(0.55 * ew)
    lefts, rights = [], []
    for y in range(py + 2, py + 9):
        l = next((d for d in range(3, reach) if white[y, px - d] and white[y, px - d - 1]), None)
        r = next((d for d in range(3, reach) if white[y, px + d] and white[y, px + d + 1]), None)
        lefts.append(l)
        rights.append(r)
    L_ = [v for v in lefts if v]
    R_ = [v for v in rights if v]
    dl = float(np.median(L_)) if L_ else None
    dr = float(np.median(R_)) if R_ else None
    if dl and dr:
        icx, ir = px + (dr - dl) / 2, (dl + dr) / 2
    else:
        icx, ir = float(px), float(dl or dr or 0.3 * ew)
    icy = py   # Apple Vision's pupil point is a good iris centre height
    # eye white is grey; skin, however pale, is warmer: keep only pixels much greyer than this cheek
    cheek = chroma[int(icy + ir + 14):int(icy + ir + 26), int(icx - ir):int(icx + ir)]
    sclera &= chroma < 0.75 * float(np.median(cheek))
    # eye white = the bright, grey parts touching the iris (the glasses rim is grey too, but separate)
    box = np.zeros_like(sclera)
    box[y0:y1, x0:x1] = sclera[y0:y1, x0:x1]
    n, lab = cv2.connectedComponents(box.astype(np.uint8), connectivity=4)
    ring = np.zeros_like(box, np.uint8)
    cv2.circle(ring, (int(round(icx)), int(round(icy))), int(round(ir)) + 4, 1, 4)
    keep = [k for k in np.unique(lab[ring > 0]) if k > 0]
    sclera = np.isin(lab, keep)
    # lashes and eyeliner: much darker than this face's own cheek right under the eye
    # (a saturation rule mistook darker, warmer skin for lashes)
    thr = 0.55 * float(np.median(V[int(icy + ir + 18):int(icy + ir + 30), int(icx - ir):int(icx + ir)]))
    up_x, up_y, lo_x, lo_y, cols = [], [], [], [], []
    for x in range(x0, x1):
        ys = np.where(sclera[y0:y1, x])[0] + y0
        if not len(ys) or abs(x - icx) < ir * 0.95:
            continue
        y = ys[np.argmin(abs(ys - py))]
        if abs(y - py) > 25:
            continue
        a, b = _run(sclera[y0:y1, x], y - y0, gap=1)
        top, bot = a + y0, b + y0
        if bot - top < 4:
            continue
        cols.append(x)
        up_x.append(x)
        up_y.append(top)
        lo_x.append(x)
        lo_y.append(bot)
    # columns under the iris: lower lid where eye white shows below the iris
    for x in range(int(icx - ir), int(icx + ir) + 1):
        ys = np.where(sclera[int(icy):y1, x])[0] + int(icy)
        if len(ys):
            lo_x.append(x)
            lo_y.append(ys.max())
    # eye corners: the far ends of the eye white; both lid lines must pass through them
    kx = np.where(sclera.any(0))[0]
    ex0, ex1 = int(kx.min()), int(kx.max())
    corner = [(x, float(np.where(sclera[:, x])[0].mean())) for x in (ex0, ex1)]
    xa = np.arange(ex0, ex1 + 1)

    def pinned(xs, ys, deg):
        cx = list(xs) + [c[0] for c in corner]
        cy = list(ys) + [c[1] for c in corner]
        w = [1.0] * len(xs) + [12.0, 12.0]
        return np.polyval(np.polyfit(np.array(cx, float), np.array(cy, float), deg, w=w), xa)

    # upper lid: follow the measured points (a single curve cannot). Over the iris there is no eye white
    # to measure: a curve fitted to the lid on both sides of the iris carries on across it (on many
    # characters the lid covers the top of the iris); the iris top only bounds it.
    px_, py_ = [c[0] for c in corner] + list(up_x), [c[1] for c in corner] + list(up_y)
    iris_top = lambda x: icy - np.sqrt(max(ir * ir - (x - icx) ** 2, 0.0)) + 1.5
    near_l = [(x, y) for x, y in zip(up_x, up_y) if icx - 1.8 * ir <= x < icx]
    near_r = [(x, y) for x, y in zip(up_x, up_y) if icx < x <= icx + 1.8 * ir]
    if len(near_l) >= 3 and len(near_r) >= 3:
        q = np.polyfit([p[0] for p in near_l + near_r], [p[1] for p in near_l + near_r], 2)
        mid = range(int(icx - ir * 0.9), int(icx + ir * 0.9) + 1)
        guide = [float(np.clip(np.polyval(q, x), iris_top(x) - 4, iris_top(x) + 0.35 * ir)) for x in mid]
    else:
        mid = range(int(icx - ir * 0.5), int(icx + ir * 0.5) + 1)
        guide = [iris_top(x) for x in mid]
    px_ += list(mid)
    py_ += guide
    o = np.argsort(px_)
    U = np.interp(xa, np.array(px_, float)[o], np.array(py_, float)[o])
    k = np.exp(-0.5 * (np.arange(-8, 9) / 3.0) ** 2)
    U = np.convolve(np.pad(U, 8, mode="edge"), k / k.sum(), mode="valid")
    U = np.minimum(U, np.interp(xa, [ex0, ex1], [corner[0][1], corner[1][1]]) + 0.5)
    L = np.maximum(pinned(lo_x, lo_y, 2), np.interp(xa, [ex0, ex1], [corner[0][1], corner[1][1]]) - 0.5)
    # lash top, in every column: the top of the dark run right above the lid edge. A soft grey edge of a
    # few px (the lid's shadow on the eye white) may come first; over the iris the run starts at once.
    def lash_top(x, u):
        t, skip = int(round(u)) - 1, 0
        while t > y0 and V[t, x] >= thr and skip < 4:
            t, skip = t - 1, skip + 1
        if V[t, x] >= thr:
            return u - 2
        while t > y0 and V[t, x] < thr and u - t < 16:
            t -= 1
        return max(t + 1, u - 14)          # a band thicker than 14 px is the glasses rim, not lashes
    T = np.array([lash_top(x, u) for x, u in zip(xa, U)], float)
    T = np.convolve(np.pad(_median(T, 5), 6, mode="edge"), k[2:-2] / k[2:-2].sum(), mode="valid")
    T = np.minimum(T, U - 2)
    return dict(x0=int(ex0), x1=int(ex1), U=U.round(1).tolist(), L=L.round(1).tolist(), T=T.round(1).tolist(),
                iris=[round(icx, 1), round(float(icy), 1), round(ir, 1)], dark=round(thr, 1))


def mouth(hsv, lm):
    V = cv2.GaussianBlur(hsv[..., 2], (3, 3), 0).astype(int)
    outer = np.array(lm["outerLips"])
    inner = np.array(lm["innerLips"])
    cl, cr = outer[:, 0].min(), outer[:, 0].max()
    cy = inner[:, 1].mean()
    # stay between the outer lip edges: a moustache or beard just above is darker than the seam
    lips = np.zeros(V.shape, np.uint8)
    cv2.fillPoly(lips, [outer.round().astype(np.int32)], 1)
    xs, ys = [], []
    for x in range(int(cl) + 2, int(cr) - 1):
        guess = np.interp(x, [cl, inner[:, 0].mean(), cr], [outer[outer[:, 0].argmin(), 1], cy, outer[outer[:, 0].argmax(), 1]])
        a, b = int(guess - 12), int(guess + 12)
        rows = np.flatnonzero(lips[:, x])
        if len(rows) >= 6 and min(b, rows[-1]) - max(a, rows[0] + 2) >= 3:
            a, b = max(a, rows[0] + 2), min(b, rows[-1])
        y = a + int(np.argmin(V[a:b, x]))
        xs.append(x)
        ys.append(y)
    xa = np.arange(int(cl), int(cr) + 1)
    seam = _fit(xs, ys, 4, xa)
    # lip edges: top of the upper lip and bottom of the lower lip at the middle (for the falloffs)
    c = int(round((cl + cr) / 2))
    return dict(x0=int(cl), x1=int(cr), seam=seam.round(1).tolist(), cx=c,
                cy=float(np.interp(c, xa, seam)))


def make_rig(img, points):
    """All the lines the animation needs, from the picture (BGR) and its Vision face points."""
    lm = points["landmarks"]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    rig = dict(size=[img.shape[1], img.shape[0]])
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    chroma = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    # front-facing picture: Vision's "leftEye" is the eye on the picture's left
    rig["eyes"] = sorted([eye(hsv, lm["leftPupil"][0], lm["leftEye"], chroma),
                          eye(hsv, lm["rightPupil"][0], lm["rightEye"], chroma)],
                         key=lambda e: e["x0"])
    rig["mouth"] = mouth(hsv, lm)
    fc = np.array(lm["faceContour"])
    rig["chin"] = [float(fc[fc[:, 1].argmax(), 0]), float(fc[:, 1].max())]
    rig["face_x"] = [float(fc[:, 0].min()), float(fc[:, 0].max())]
    rig["nose_bottom"] = float(np.array(lm["nose"])[:, 1].max())
    rig["brows"] = [np.array(lm[k]).mean(0).round(1).tolist() + [float(np.ptp(np.array(lm[k])[:, 0]))]
                    for k in ("leftEyebrow", "rightEyebrow")]
    return rig


def problems(rig):
    """Things that would make the animation look wrong; empty when the picture is fine."""
    out = []
    for side, e in zip(("left", "right"), rig["eyes"]):
        if e["iris"][2] < 8:
            out.append(f"{side} eye: no iris found (eyes must be open and clearly visible)")
        if e["x1"] - e["x0"] < 30:
            out.append(f"{side} eye: the eye white is too small to find")
        if min(np.array(e["L"]) - np.array(e["U"])) < -2:
            out.append(f"{side} eye: the lid lines cross")
    m = rig["mouth"]
    if m["x1"] - m["x0"] < 50:
        out.append("mouth: too small or not found (the mouth must be closed and visible)")
    return out


def debug_image(img, rig):
    """The found lines on the face, enlarged: green upper lid, red lower lid, magenta lash top,
    cyan iris, yellow the line between the lips."""
    dbg = img.copy()
    for e in rig["eyes"]:
        for x, u, l, t in zip(range(e["x0"], e["x1"] + 1), e["U"], e["L"], e["T"]):
            dbg[int(round(u)), x] = (0, 255, 0)
            dbg[int(round(l)), x] = (0, 0, 255)
            dbg[int(round(t)), x] = (255, 0, 255)
        cv2.circle(dbg, (int(e["iris"][0]), int(e["iris"][1])), int(e["iris"][2]), (255, 255, 0), 1)
    m = rig["mouth"]
    for x, y in zip(range(m["x0"], m["x1"] + 1), m["seam"]):
        dbg[int(round(y)), x] = (0, 255, 255)
    x0, x1 = int(rig["face_x"][0]) - 10, int(rig["face_x"][1]) + 10
    y0, y1 = int(min(b[1] for b in rig["brows"])) - 20, int(rig["chin"][1]) + 15
    return cv2.resize(dbg[max(y0, 0):y1, max(x0, 0):x1], None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)


def main():
    img = cv2.imread(sys.argv[1])
    rig = make_rig(img, json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
    Path(sys.argv[3]).write_text(json.dumps(rig, indent=1), encoding="utf-8")
    if len(sys.argv) > 4:
        cv2.imwrite(sys.argv[4], debug_image(img, rig))
    for p in problems(rig):
        print("problem:", p)


if __name__ == "__main__":
    main()
