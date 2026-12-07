"""Make a picture presenter talk: a still 3D-style character picture, prepared by prepare.py.

Nothing is downloaded and no AI model runs: the picture's own pixels are bent and painted with OpenCV.
* Mouth: opens to the Rhubarb mouth shapes. The real lips part (upper lip lifts a little, lower lip and
  chin drop), the inside of the mouth is painted (dark, upper teeth, tongue); "oo" shapes narrow it.
* Blinks: the picture's own lash line slides down to the lower lid; lid skin, filled in smoothly from
  the skin around the eye, follows above it.
* Brows lift on stressed words and with the mood; the head tilts, sways and nods; she breathes.
* Moods (beat "emo") lift the brows and tilt the head.

Used by assemble.py for lectures (make) and by talk.py for one clip (clip).
"""
import json
import math
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

FPS = 25
LEAD = 0.04          # the mouth leads the sound by one frame (reads as in sync)

# Rhubarb shape -> opening (share of the mouth's width), width factor, teeth (share of the gap), tongue
SHAPES = {
    "X": (0.00, 1.00, 0.0, 0.0), "A": (0.00, 0.97, 0.0, 0.0), "B": (0.055, 1.00, 0.70, 0.0),
    "C": (0.15, 1.00, 0.36, 0.3), "D": (0.25, 1.02, 0.26, 1.0), "E": (0.13, 0.88, 0.32, 0.3),
    "F": (0.09, 0.72, 0.22, 0.0), "G": (0.045, 0.98, 0.85, 0.0), "H": (0.13, 0.97, 0.30, 1.0),
}
# mood -> brow lift (px on the 1024 picture), head tilt (degrees)
MOODS = {"neutral": (0.0, 0.0), "happy": (0.8, 1.5), "excited": (2.5, -1.0), "curious": (3.0, 4.0),
         "serious": (0.0, -1.5), "surprised": (3.5, 0.0)}
SLIDE_LOOK = -6.0    # px: the head moves a little toward the slide when a new line lights up


def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def smooth(x, sec):
    k = max(1, int(sec * FPS))
    w = np.hanning(2 * k + 1)
    w /= w.sum()
    return np.convolve(np.pad(x, k, mode="edge"), w, mode="valid")


def fill(img, mask):
    """Fill the masked part of a small image smoothly from the pixels around it: solved coarse to fine,
    so a wide hole fills evenly (no streaks, no dark middle)."""
    f = img.astype(np.float32)
    m = mask > 0
    if not m.any():
        return f
    h, w = m.shape
    if min(h, w) <= 6 or m.all():
        out = f.copy()
        out[m] = f[~m].mean(0) if (~m).any() else f.mean((0, 1))
        return out
    known = (~m).astype(np.float32)
    hw = (max(w // 2, 1), max(h // 2, 1))
    sk = cv2.resize(known, hw, interpolation=cv2.INTER_AREA)
    si = cv2.resize(f * known[..., None], hw, interpolation=cv2.INTER_AREA) / np.maximum(sk, 1e-4)[..., None]
    coarse = cv2.resize(fill(si, sk < 0.5), (w, h), interpolation=cv2.INTER_LINEAR)
    out = f.copy()
    out[m] = coarse[m]
    for _ in range(40):
        out[m] = cv2.blur(out, (3, 3))[m]
    return out


# ---------------------------------------------------------------- per-frame tracks
def mouth_track(letters):
    """Mouth shape letters (one per frame) -> smoothed (opening, width, teeth, tongue) per frame."""
    out = np.zeros((len(letters), 4))
    cur = np.array(SHAPES["X"], float)
    for i, v in enumerate(letters):
        tgt = np.array(SHAPES.get(v, SHAPES["X"]))
        a = 0.62 if tgt[0] > cur[0] else 0.75       # close a bit faster than open (m, b, p read clearly)
        cur = cur + (tgt - cur) * a
        out[i] = cur
    return out


def letters_from_cues(cues, n, offset=0.0):
    """cues: (start, end, letter) in seconds; offset is added to the cue times."""
    cues = sorted(cues)
    out, ci = [], 0
    for i in range(n):
        t = i / FPS + LEAD
        while ci < len(cues) and cues[ci][1] + offset <= t:
            ci += 1
        out.append(cues[ci][2] if ci < len(cues) and cues[ci][0] + offset <= t else "X")
    return out


def loudness(path, n, offset=0.0):
    """0..1 per frame (20th to 97th percentile of the speech's loudness)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    hop = 16000 // FPS
    r = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(x) else 0.0
                  for i in range(max(0, n - int(round(offset * FPS))))])
    r = np.concatenate([np.zeros(n - len(r)), r])[:n]
    nz = r[r > 1e-5]
    lo, hi = (np.percentile(nz, 20), np.percentile(nz, 97)) if len(nz) else (0, 1)
    return np.clip((r - lo) / max(hi - lo, 1e-6), 0, 1)


def blink_track(n, rng):
    b = np.zeros(n)
    shape = [0.35, 0.85, 1.0, 0.85, 0.55, 0.28, 0.1]
    t = rng.uniform(0.9, 1.6)
    while t < n / FPS - 0.5:
        i = int(t * FPS)
        for k, v in enumerate(shape):
            if i + k < n:
                b[i + k] = max(b[i + k], v)
        if rng.random() < 0.12:                      # an occasional double blink
            t += 0.4
        else:
            t += rng.uniform(2.4, 4.6)
    return b


def emphasis(sn, gap=1.6):
    """Brow raises on the emphasised words only: the strongest stress peaks, at least `gap` s apart,
    each a quick rise, a short hold and a slow fall (brows that follow every syllable look twitchy)."""
    n, t = len(sn), np.arange(len(sn))
    peaks = [i for i in range(1, n - 1) if sn[i] >= 0.6 and sn[i] >= sn[i - 1] and sn[i] > sn[i + 1]]
    taken = []
    for i in sorted(peaks, key=lambda i: -sn[i]):
        if all(abs(i - j) >= gap * FPS for j in taken):
            taken.append(i)
    out = np.zeros(n)
    for i in taken:
        a = min(1.0, 0.55 + 0.45 * (sn[i] - 0.6) / 0.4)
        out = np.maximum(out, a * ss(i - 0.18 * FPS, i, t) * (1 - ss(i + 0.3 * FPS, i + 0.85 * FPS, t)))
    return out


def motion(n, loud, rng, brow_mood=None, tilt_mood=None, look=None):
    """Brow lift, head tilt / sway / nod and breathing per frame."""
    ls = smooth(loud, 0.12)
    tt = np.arange(n) / FPS
    talking = smooth((ls > 0.08).astype(float), 0.4)
    stress = np.clip(smooth(loud, 0.08) - smooth(loud, 0.6), 0, None)
    sn = np.clip(smooth(stress, 0.15) / (np.percentile(stress, 95) + 1e-6), 0, 1.2)
    brow = 2.2 * emphasis(sn) + (smooth(brow_mood, 0.35) if brow_mood is not None else 0)
    ph = rng.uniform(0, 6.28, 4)
    theta = (1.1 * np.sin(2 * np.pi * tt / 5.3 + ph[0]) + 0.5 * np.sin(2 * np.pi * tt / 2.7 + ph[1])) * (0.55 + 0.45 * talking)
    if tilt_mood is not None:
        theta = theta + smooth(tilt_mood, 0.6)
    tx = 2.5 * np.sin(2 * np.pi * tt / 6.1 + ph[2]) + (smooth(look, 0.3) if look is not None else 0)
    ty = 2.2 * np.clip(smooth(stress, 0.2) / (np.percentile(stress, 95) + 1e-6), 0, 1.2) - 0.8 * talking
    breath = 1.3 * np.sin(2 * np.pi * tt / 3.9 + ph[3])
    return dict(brow=brow, theta=theta, tx=tx, ty=ty, breath=breath, loud=ls)


# ---------------------------------------------------------------- face bending (in the picture's own frame)
class Face:
    def __init__(self, rig):
        m = rig["mouth"]
        self.x0, self.x1 = m["x0"], m["x1"]
        self.mx = (self.x0 + self.x1) / 2
        self.hw = (self.x1 - self.x0) / 2
        self.seam_x = np.arange(self.x0, self.x1 + 1)
        self.seam = np.array(m["seam"])
        self.cy = m["cy"]
        self.chin = rig["chin"][1]
        self.nose = rig["nose_bottom"]
        self.mx0, self.mx1 = int(self.mx - 160), int(self.mx + 160)      # the area the mouth moves
        self.my0, self.my1 = int(self.nose) - 4, int(self.chin + 70)
        ys, xs = np.mgrid[self.my0:self.my1, self.mx0:self.mx1].astype(np.float32)
        self.grid = (ys, xs)

    def pucker_x(self, x, y, k):
        ex = (x - self.mx) / (self.hw * 1.4)
        ey = (y - self.cy) / 40
        wp = 1 - ss(0.4, 1.3, np.sqrt(ex * ex + ey * ey))
        return self.mx + (x - self.mx) * (1 + (1 / k - 1) * wp)

    def mouth(self, gap, k):
        """Maps (output -> picture) for the mouth area, and the opening's edges per column."""
        ys, xs = self.grid
        fx = np.arange(self.mx - 160, self.mx + 160, 0.25)
        sx = self.pucker_x(fx, self.cy, k)
        cl, cr = np.interp(self.x0, sx, fx), np.interp(self.x1, sx, fx)
        mxp, hwp = (cl + cr) / 2, (cr - cl) / 2
        col = xs[0]
        s = np.interp(self.pucker_x(col, self.cy, k), self.seam_x, self.seam)      # lip line per column
        t = np.clip((col - mxp) / hwp, -1, 1)
        G = gap * 2 * self.hw
        up = 0.3 * G * (1 - t * t) ** 0.5
        dn = 0.7 * G * (1 - t * t) ** 0.8
        top, bot = s - up, s + dn
        jaw = 0.85 * 0.7 * G * (1 - ss(30, 120, np.abs(col - self.mx)))
        y_up = ys + up[None, :] * (1 - ss(0, 30, top[None, :] - ys))                 # upper lip lifts
        a = 1 - ss(0, 40, ys - bot[None, :])
        D = (a * dn[None, :] + (1 - a) * jaw[None, :]) * (1 - ss(self.chin - 15, self.chin + 55, ys))
        yy = np.where(ys <= top[None, :], y_up, np.where(ys >= bot[None, :], ys - D, s[None, :]))
        xx = self.pucker_x(xs, yy, k)
        return xx.astype(np.float32), yy.astype(np.float32), col, top, bot, t, (cl, cr)

    def eye_prep(self, e, img):
        """What a blink needs, measured once per eye. Per column: lash top T, lid edge U, lower lid L
        (widened so they hold all of the eye white); the lid skin (the eye filled in smoothly from the
        skin around it, lashes and eyeliner left out); the picture block itself."""
        bgr = img[..., :3]
        H, W = bgr.shape[:2]
        T, U, L = (np.array(e[k], np.float32) for k in ("T", "U", "L"))
        x0, x1 = max(e["x0"] - 10, 0), min(e["x1"] + 11, W)
        y0, y1 = max(int(T.min()) - 16, 0), min(int(L.max()) + 12, H)
        crop = np.ascontiguousarray(bgr[y0:y1, x0:x1])
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        S, V = hsv[..., 1].astype(int), hsv[..., 2].astype(int)
        icx, icy, ir = e["iris"]
        cx = np.arange(e["x0"], e["x1"] + 1) - x0
        T, U, L = T - y0, U - y0, L - y0
        # eye white touching the iris, only near the lid lines (so it cannot run out into pale skin)
        white = ((S < 60) & (V > 115)).astype(np.uint8)
        n, lab = cv2.connectedComponents(white, connectivity=4)
        ring = np.zeros_like(white)
        cv2.circle(ring, (int(icx - x0), int(icy - y0)), int(ir) + 4, 1, 4)
        keep = [k for k in np.unique(lab[ring > 0]) if k > 0]
        white = np.isin(lab, keep)
        rows = np.arange(y1 - y0)[:, None]
        near = np.zeros_like(white)
        near[:, cx] = (rows >= U[None] - 4) & (rows <= L[None] + 4)
        white &= near
        Ur, Lr = U.copy(), L.copy()
        for i, c in enumerate(cx):
            r = np.where(white[:, c])[0]
            if len(r):
                Ur[i], Lr[i] = min(U[i], r.min()), max(L[i], r.max())

        def sm(v, sig=3.0):
            k = int(3 * sig) + 1
            g = np.exp(-0.5 * (np.arange(-k, k + 1) / sig) ** 2)
            return np.convolve(np.pad(v, k, mode="edge"), g / g.sum(), mode="valid")
        U = sm(Ur) - 0.5          # smooth lines: a jagged one tears the lash band as it slides
        L = sm(Lr) + 0.5
        T = np.minimum(sm(T), U - 2)
        # a few columns past each corner, where the lid stays put, so the lash line bends into the corner
        ext = 7
        cx = np.arange(cx[0] - ext, cx[-1] + ext + 1)
        T, U, L = (np.pad(v, ext, mode="edge") for v in (T, U, L))
        ramp = np.ones(len(cx), np.float32)
        ramp[:ext] = ss(-1, ext, np.arange(ext))
        ramp[-ext:] = ramp[:ext][::-1]
        # the lid skin: fill the eye (and any lash or eyeliner pixel touching it) from the skin around
        R = np.zeros(crop.shape[:2], np.uint8)
        for i, c in enumerate(cx):
            R[max(int(T[i]) - 2, 0):int(L[i]) + 3, c] = 1
        R |= (V < 0.6 * e.get("dark", 120)).astype(np.uint8)     # lashes and eyeliner (near black), not crease shade
        return dict(y0=y0, x0=x0, h=y1 - y0, w=x1 - x0, cx=cx, T=T, U=U, L=L, ramp=ramp,
                    img=crop.astype(np.float32), skin=fill(crop, R))

    @staticmethod
    def lid(p, b):
        """The upper lid lowered by b (0 open .. 1 shut): the picture's own lash band slides down to
        the lower lid and smooth lid skin fills in above it. Returns (cover, colour) for the block."""
        cx, T, U = p["cx"], p["T"][None], p["U"][None]
        s = (b * (p["L"] + 2.5 - p["U"]) * p["ramp"])[None]   # shut: the lashes rest just over the lower lid
        h = p["h"]
        y = np.arange(h, dtype=np.float32)[:, None]
        mapx = np.repeat(cx[None].astype(np.float32), h, 0)
        mapy = (y - s).astype(np.float32)
        band = cv2.remap(p["img"], mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        inb = ss(T + s - 1.5, T + s + 1.0, y)[..., None]
        col = p["skin"][:, cx] * (1 - inb) + band * inb
        a = ss(T - 1.5, T + 0.5, y) * (1 - ss(U + s - 1.0, U + s, y))
        cover = np.zeros((h, p["w"]), np.float32)
        colr = np.zeros((h, p["w"], 3), np.float32)
        cover[:, cx], colr[:, cx] = a, col
        return cover, colr



def brow_prep(img, poly, stop_below, lift=None):
    """A brow, found on the picture. Apple Vision gives its shape (3 points along the top, 3 along
    the bottom) but can be ~10 px off in height on 3D faces, so the brow is searched for along that
    shape. Returns the lift weights for its block: 1 over the whole brow (it moves in one piece),
    easing out over the forehead above and the skin below, reaching 0 before whatever comes next
    (hair, a glasses rim, lashes, the eye crease). Where that skin is short (often the brow's
    outer tail) the brow lifts less, so nothing folds."""
    bgr = img[..., :3]
    H, Wd = bgr.shape[:2]
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    Lc, C = lab[..., 0], np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    poly = np.array(poly, np.float32)
    n = len(poly) // 2
    mid = (poly[:n] + poly[n:][::-1]) / 2                     # Vision's centre line
    mid = mid[np.argsort(mid[:, 0])]
    px0, px1 = int(poly[:, 0].min()), int(poly[:, 0].max())
    xs = np.arange(px0 - 3, px1 + 4)
    cy = np.interp(xs, mid[:, 0], mid[:, 1])
    core = slice(int(len(xs) * 0.2), int(len(xs) * 0.8))
    lim = int(stop_below) - 8
    # how far Vision's line is off: the darkest line of that shape, above the lashes
    offs = np.arange(-24, 15)
    prof = np.array([np.median(Lc[np.clip((cy[core] + o).astype(int), 0, lim), xs[core]]) for o in offs])
    prof = np.convolve(np.pad(prof, 1, mode="edge"), np.ones(3) / 3, "valid")
    o = int(offs[np.argmin(prof)])
    brow_L = float(prof.min())
    above = lambda d: np.clip((cy[core] + o - d).astype(int), 0, H - 1)
    skin = np.concatenate([Lc[above(d), xs[core]] for d in range(14, 30)])
    skin_L = float(np.percentile(skin, 70))
    skin_C = float(np.median(np.concatenate([C[above(d), xs[core]] for d in range(14, 30)])))
    thr = (brow_L + skin_L) / 2                               # halfway: the soft shade under a brow is not brow
    # a brow has sharp edges, the shading around it does not: find its top and bottom edges per
    # column near the expected centre (G > 0 where it gets lighter going down)
    Ls = cv2.GaussianBlur(Lc, (0, 0), sigmaX=2.0, sigmaY=1.0)
    G = np.zeros_like(Ls)
    G[2:-2] = Ls[4:] - Ls[:-4]
    e = (cy + o).astype(int)
    top, bot = np.full(len(xs), np.nan), np.full(len(xs), np.nan)
    for i, x in enumerate(xs):
        ya, yb = max(e[i] - 22, 2), e[i] + 4
        t = ya + int(np.argmin(G[ya:yb, x]))
        ya, yb = max(t + 4, e[i] - 2), min(e[i] + 20, lim)
        if yb <= ya:
            continue
        b = ya + int(np.argmax(G[ya:yb, x]))
        if G[t, x] < -4 and G[b, x] > 4 and Lc[t + 1:b, x].mean() < thr:
            top[i], bot[i] = t, b
    ok = ~np.isnan(top)
    if ok.sum() >= len(xs) * 0.3:
        up, dn = np.median(e[ok] - top[ok]), np.median(bot[ok] - e[ok])
        Eb = float(np.median(G[bot[ok].astype(int), xs[ok]]))
        Et = float(-np.median(G[top[ok].astype(int), xs[ok]]))
    else:                                                     # no clear brow: lift Vision's outline
        up = dn = max((poly[n:, 1].mean() - poly[:n, 1].mean()) / 2, 6)
        ok[:] = False
        Eb = Et = 20.0
    top = np.where(ok, top, e - up)
    bot = np.where(ok, bot, e + dn)
    med = lambda v, k=3: np.array([np.median(v[max(j - k, 0):j + k + 1]) for j in range(len(v))])
    top, bot = med(top), med(bot)
    bot = np.minimum(bot, top + 1.4 * np.median(bot - top))
    # below the brow: skin (shading is fine) until something else starts: an edge (eye crease,
    # lashes, a glasses rim, hair), something very dark, or something grey
    dark = brow_L + 0.25 * (skin_L - brow_L)
    te, tb = max(0.3 * Eb, 6.0), max(0.3 * Et, 6.0)
    stop = np.zeros(len(xs))
    for i, x in enumerate(xs):
        y, ym = int(bot[i]) + 3, int(min(stop_below - 2, bot[i] + 40))
        while y < ym and G[y, x] > -te and Lc[y, x] > dark and C[y, x] >= 0.55 * skin_C:
            y += 1
        stop[i] = y
    stop = np.minimum(med(stop), stop_below - 2)
    # above the brow: forehead until hair starts (at most 30 px). Hair has strand edges; the soft
    # shadow light hair casts on the forehead does not, and moving it does no harm.
    hair = np.zeros(len(xs))
    for i, x in enumerate(xs):
        y, ym = int(top[i]) - 3, max(int(top[i]) - 34, 2)
        while y > ym and (abs(G[y, x]) < tb or y > top[i] - 7) and Lc[y, x] >= dark:
            y -= 1                                            # (the brow's own soft top edge is not hair)
        hair[i] = y
    hair = np.maximum(med(hair), top - 34)
    # how high: what the skin below allows (a ramp of g px takes a lift of g / 1.6 without folding);
    # where hair covers the brow or the skin below is short, it lifts less, changing gently along it
    room = (stop - bot - 1) / 1.6
    room[hair > top - 5] = 0                                  # hair right on the brow: it stays
    if lift is None:                                          # both brows then share the smaller one
        free = room[core][room[core] > 0]
        lift = float(np.clip(np.percentile(free, 30), 2.0, 5.0)) if len(free) > 3 else 2.0
    f = np.clip(room / lift, 0, 1)
    f = np.minimum.reduce([np.roll(np.pad(f, 4, mode="edge"), k)[4:-4] for k in range(-4, 5)])
    f = np.convolve(np.pad(f, 8, mode="edge"), np.ones(17) / 17, "valid")
    # the weight block, with 14 px past each end of the brow so its tips move whole
    ext = 14
    bx0 = int(xs[0]) - ext
    pad = lambda v: np.pad(v, ext, mode="edge")[None]
    T = np.maximum(top - lift - 2, hair + 2)                  # with hair just above, the brow slides under it
    T, Bt, S, Hh = pad(T), pad(bot), pad(stop), pad(hair)
    by0, by1 = int(max((Hh.min()), 0)), int(S.max()) + 1
    yy = np.arange(by0, by1, dtype=np.float32)[:, None]
    W = ss(np.minimum(Hh + 1, T - 1), T, yy) * (1 - ss(Bt, np.maximum(S - 1, Bt + 1), yy))
    fall = np.ones(W.shape[1], np.float32)
    fall[:ext] = ss(0, ext, np.arange(ext))
    fall[-ext:] = fall[:ext][::-1]
    W = W * (fall * pad(f)[0])[None]
    W = cv2.GaussianBlur(W.astype(np.float32), (0, 0), sigmaX=2.0, sigmaY=0.01)
    return dict(y0=by0, x0=bx0, W=W, lift=lift, top=top, bot=bot, stop=stop, hair=hair, f=f, x=xs)


def paint_mouth(img, col, top, bot, t, corners, teeth, tongue, shape_h):
    """Inside of the mouth: dark, upper teeth, tongue. Anti-aliased, drawn where the lips parted."""
    gap = bot - top
    if gap.max() < 0.8:
        return
    x0, y0 = int(col[0]), int(top.min()) - 2
    x1, y1 = int(col[-1]) + 1, int(bot.max()) + 3
    h, w = y1 - y0, x1 - x0
    sh = 4
    inside = (gap > 0.05) & (col > corners[0]) & (col < corners[1])
    pts_t = [(c - x0, tp - y0) for c, tp, ok in zip(col, top, inside) if ok]
    pts_b = [(c - x0, bt - y0) for c, bt, ok in zip(col, bot, inside) if ok]
    if len(pts_t) < 3:
        return

    def poly(pts):
        m = np.zeros((h, w), np.uint8)
        cv2.fillPoly(m, [np.round(np.array(pts) * (1 << sh)).astype(np.int32)], 255, cv2.LINE_AA, shift=sh)
        return m.astype(np.float32) / 255

    mi = poly(pts_t + pts_b[::-1])
    yy = np.arange(h)[:, None] + y0
    rel = np.clip((yy - top[None, :]) / np.maximum(gap[None, :], 1), 0, 1)
    dark = np.array([22, 13, 46], np.float32)
    mid = np.array([50, 36, 112], np.float32)
    colr = dark + (mid - dark) * ss(0.0, 0.95, rel)[..., None]
    th = np.minimum(teeth * gap, 9.0) * (np.abs(t) < 0.74) * (1 - ss(0.42, 0.74, np.abs(t)))   # upper teeth
    if th.max() > 0.6:
        tooth_b = [(c - x0, tp - y0 + hh) for c, tp, hh, ok in zip(col, top, th, inside) if ok]
        mt = poly(pts_t + tooth_b[::-1]) * mi
        lit = 0.78 + 0.18 * ss(4, 16, gap.max())           # small openings: teeth in the lip's shadow
        tooth = np.array([224, 232, 240], np.float32) * lit * (1 - 0.18 * ss(0.3, 0.74, np.abs(t)))[None, :, None]
        tooth = tooth * (1 - 0.12 * ss(0.5, 1.0, np.clip((yy - top[None, :]) / np.maximum(th[None, :], 1), 0, 1)))[..., None]
        colr = colr * (1 - mt[..., None]) + tooth * mt[..., None]
    else:
        mt = np.zeros_like(mi)
    amt = tongue * ss(9, 20, gap.max())                    # tongue, raised for the L shape
    if amt > 0.02:
        cl, cr = corners
        cx = (cl + cr) / 2 - x0
        gmax = gap.max()
        bot_c = np.interp(cx + x0, col, bot) - y0
        lift = 0.18 + 0.3 * shape_h
        m = np.zeros((h * 4, w * 4), np.uint8)
        cv2.ellipse(m, (int(cx * 4), int((bot_c - lift * gmax + 0.25 * gmax) * 4)),
                    (int((cr - cl) * 0.30 * 4), int(gmax * 0.55 * 4)), 0, 0, 360, 255, -1, cv2.LINE_AA)
        mg = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 * mi * (1 - mt) * amt
        tcol = np.array([106, 96, 206], np.float32) * (0.82 + 0.18 * rel[..., None])
        colr = colr * (1 - mg[..., None]) + tcol * mg[..., None]
    roi = img[y0:y1, x0:x1, :3].astype(np.float32)
    img[y0:y1, x0:x1, :3] = np.clip(roi * (1 - mi[..., None]) + colr * mi[..., None], 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- one picture, any frame
class Puppet:
    def __init__(self, rig_dir):
        d = Path(rig_dir)
        img = cv2.imread(str(d / "image.png"), cv2.IMREAD_COLOR)
        mask = cv2.imread(str(d / "mask.png"), cv2.IMREAD_GRAYSCALE)
        self.rgba = np.dstack([img, mask])
        self.rig = json.loads((d / "rig.json").read_text(encoding="utf-8"))
        self.face = Face(self.rig)
        self.eyes = [self.face.eye_prep(e, self.rgba) for e in self.rig["eyes"]]
        lm = json.loads((d / "points.json").read_text(encoding="utf-8"))["landmarks"]
        brows = []
        for k in ("leftEyebrow", "rightEyebrow"):
            poly = np.array(lm[k])
            eye = min(self.rig["eyes"], key=lambda e: abs((e["x0"] + e["x1"]) / 2 - poly[:, 0].mean()))
            brows.append((poly, min(eye["T"])))
        # both brows lift by the same amount (the smaller of what each allows), so neither looks raised alone
        lift = min(brow_prep(self.rgba, poly, stop)["lift"] for poly, stop in brows)
        self.brows = [brow_prep(self.rgba, poly, stop, lift) for poly, stop in brows]
        H, W = img.shape[:2]
        self.H, self.W = H, W
        # the block of the picture the face changes touch (mouth, eyes, brows)
        f = self.face
        ys = [f.my0, f.my1] + [p["y0"] for p in self.eyes] + [p["y0"] + p["h"] for p in self.eyes]
        ys += [b["y0"] for b in self.brows] + [b["y0"] + b["W"].shape[0] for b in self.brows]
        xs = [f.mx0, f.mx1] + [p["x0"] for p in self.eyes] + [p["x0"] + p["w"] for p in self.eyes]
        xs += [b["x0"] for b in self.brows] + [b["x0"] + b["W"].shape[1] for b in self.brows]
        self.box = (max(min(ys), 0), min(max(ys), H), max(min(xs), 0), min(max(xs), W))
        by0, by1, bx0, bx1 = self.box
        self.bgrid = np.mgrid[by0:by1, bx0:bx1].astype(np.float32)
        # head motion: the head (weight 1) turns around the neck; the shoulders (weight 0) stay
        self.pivot = (self.rig["chin"][0], self.rig["chin"][1] + 85)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.dxg, self.dyg = xx - self.pivot[0], yy - self.pivot[1]
        self.wcol = (1 - ss(self.pivot[1] - 70, self.pivot[1] + 70, np.arange(H, dtype=np.float32)))[:, None]

    def frame(self, gap, k, teeth, tongue, blink, brow, theta, tx, ty, breath):
        """The picture at one moment, 1024 px BGRA (alpha = the cut-out)."""
        f = self.face
        by0, by1, bx0, bx1 = self.box
        mapy, mapx = self.bgrid[0].copy(), self.bgrid[1].copy()
        xx, yy, col, top, bot, t, corners = f.mouth(gap, k)
        mapx[f.my0 - by0:f.my1 - by0, f.mx0 - bx0:f.mx1 - bx0] = xx
        mapy[f.my0 - by0:f.my1 - by0, f.mx0 - bx0:f.mx1 - bx0] = yy
        for br in self.brows:                    # lift each brow in one piece (never past what its skin allows)
            h = float(np.clip(brow, -br["lift"], br["lift"]))
            if abs(h) > 0.05:
                hh, ww = br["W"].shape
                mapy[br["y0"] - by0:br["y0"] - by0 + hh, br["x0"] - bx0:br["x0"] - bx0 + ww] += h * br["W"]
        fr = self.rgba.copy()
        fr[by0:by1, bx0:bx1] = cv2.remap(self.rgba, mapx, mapy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if blink > 0.01:
            for p in self.eyes:
                cover, colr = f.lid(p, blink)
                h, w = cover.shape
                roi = fr[p["y0"]:p["y0"] + h, p["x0"]:p["x0"] + w, :3].astype(np.float32)
                fr[p["y0"]:p["y0"] + h, p["x0"]:p["x0"] + w, :3] = np.clip(
                    roi * (1 - cover[..., None]) + colr * cover[..., None], 0, 255).astype(np.uint8)
        paint_mouth(fr, col, top, bot, t, corners, teeth, tongue, 1.0 if tongue > 0.5 and gap < 0.2 else 0.0)
        w = self.wcol
        a = -np.deg2rad(theta) * w
        ca, sa = np.cos(a), np.sin(a)
        dx = self.dxg - tx * w
        dy = self.dyg - ty * w + breath
        hx = (self.pivot[0] + ca * dx - sa * dy).astype(np.float32)
        hy = (self.pivot[1] + sa * dx + ca * dy).astype(np.float32)
        return cv2.remap(fr, hx, hy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def render(puppet, tr, i):
    gap, k, teeth, tongue = tr["mouth"][i]
    gap *= 0.85 + 0.3 * tr["loud"][i]
    return puppet.frame(gap, k, teeth, tongue, tr["blink"][i], tr["brow"][i], tr["theta"][i],
                        tr["tx"][i], tr["ty"][i], tr["breath"][i])


def frames(puppet, tr, n, post, workers=8, batch=48):
    """Render frames in parallel (OpenCV and numpy release the GIL), in order, through post()."""
    with ThreadPoolExecutor(workers) as ex:
        for s in range(0, n, batch):
            yield from ex.map(lambda i: post(render(puppet, tr, i)), range(s, min(n, s + batch)))


# ---------------------------------------------------------------- lecture presenter video
def make(beats, timeline, total, narration, voice_dir, out_path, rig_dir, lipsync_dir, seed=7, backdrop=None):
    """The presenter for a whole lecture: an RGBA video (PNG-in-MOV, 560 px) that assemble.py lays over the slides."""
    import animate   # noqa: E402  scripts/animate.py: lip-sync cues, the backdrop circle, the output size
    t0 = time.time()
    n = int(math.ceil(total * FPS))
    cues = animate.mouth_cues(beats, timeline, voice_dir, lipsync_dir)
    loud = loudness(narration, n)
    rng = np.random.default_rng(seed)
    starts = [s for s, _, _ in timeline]
    brow_m, tilt_m, look = np.zeros(n), np.zeros(n), np.zeros(n)
    for f in range(n):
        t = f / FPS
        bi = max(0, int(np.searchsorted(starts, t, side="right")) - 1)
        b, (bs, bd, _) = beats[bi], timeline[bi]
        emo = "happy" if t < bs else b.get("emo", "neutral")
        brow_m[f], tilt_m[f] = MOODS.get(emo, MOODS["neutral"])
        if b.get("show") and bs <= t < bs + min(bd, 1.3):
            look[f] = SLIDE_LOOK
    tr = motion(n, loud, rng, brow_m, tilt_m, look)
    tr["mouth"] = mouth_track(letters_from_cues(cues, n))
    tr["blink"] = blink_track(n, rng)
    puppet = Puppet(rig_dir)
    bg = animate.backdrop(backdrop)
    S = animate.SIZE

    def post(fr):
        im = cv2.resize(fr, (S, S), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        im[..., :3] *= im[..., 3:4]
        out = im + bg * (1 - im[..., 3:4])
        a = out[..., 3:4]
        rgb = np.where(a > 1e-4, out[..., :3] / np.maximum(a, 1e-4), 0)
        return (np.clip(np.concatenate([rgb, a], 2), 0, 1) * 255 + 0.5).astype(np.uint8).tobytes()

    w = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{S}x{S}",
                          "-r", str(FPS), "-i", "-", "-c:v", "png", "-pix_fmt", "rgba", str(out_path)],
                         stdin=subprocess.PIPE)
    t1 = time.time()
    for i, data in enumerate(frames(puppet, tr, n, post)):
        w.stdin.write(data)
        if i % 1000 == 0 and i:
            print(f"  {i}/{n} frames, {i / (time.time() - t1):.0f} fps", flush=True)
    w.stdin.close()
    w.wait()
    print(f"picture presenter: {n} frames in {time.time() - t0:.0f}s -> {Path(out_path).name}", flush=True)


# ---------------------------------------------------------------- one clip (tests, samples)
def clip(rig_dir, wav, cues, out, size=720, pad_in=0.6, pad_out=0.9, seed=3):
    """A close-up MP4 of the picture saying one audio clip (its own background). cues: Rhubarb JSON."""
    rc = json.loads(Path(cues).read_text(encoding="utf-8"))["mouthCues"]
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(wav)], capture_output=True, text=True, check=True).stdout)
    n = int(math.ceil((dur + pad_in + pad_out) * FPS))
    rng = np.random.default_rng(seed)
    tr = motion(n, loudness(wav, n, offset=pad_in), rng)
    tr["mouth"] = mouth_track(letters_from_cues([(c["start"], c["end"], c["value"]) for c in rc], n, offset=pad_in))
    tr["blink"] = blink_track(n, rng)
    puppet = Puppet(rig_dir)
    post = lambda fr: cv2.resize(fr[..., :3], (size, size), interpolation=cv2.INTER_AREA).tobytes()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size}x{size}",
                            "-r", str(FPS), "-i", "-", "-i", str(wav), "-af",
                            f"adelay={int(pad_in * 1000)}:all=1,apad=pad_dur={pad_out}",
                            "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                            "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for data in frames(puppet, tr, n, post):
        enc.stdin.write(data)
    enc.stdin.close()
    enc.wait()
    return n
