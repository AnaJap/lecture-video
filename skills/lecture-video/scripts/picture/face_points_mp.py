"""Face points and the cut-out with MediaPipe, for a new character on Windows (a Mac uses Apple Vision,
face_points.swift). Run in the video environment:

  <video python> face_points_mp.py IMAGE OUT_MASK.png OUT_POINTS.json

Writes the same points.json as face_points.swift. MediaPipe's Face Landmarker gives 478 points; the
ones below are those nearest to Apple Vision's points on the 15 bundled presenters, where both are
known, moved by the average difference: 2-5 px from Vision's on a 1024 px picture, tested on each
presenter with the others' averages. rig.py then finds the exact lid, lip and brow
lines in the picture itself, as it does with Vision's points.

The cut-out: the characters stand on a plain light background, so the background colour is read from
the picture's edges and OpenCV's GrabCut separates the character from it, with the face sure to stay in.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import engine  # noqa: E402

# Vision's regions as MediaPipe face mesh indices ("leftEye" is the eye on the picture's left)
POINTS = {
    "leftEye": [246, 159, 157, 133, 154, 144],
    "rightEye": [263, 387, 384, 362, 380, 373],
    "leftPupil": [468],
    "rightPupil": [473],
    "leftEyebrow": [70, 105, 107, 55, 52, 70],
    "rightEyebrow": [301, 334, 336, 285, 282, 300],
    "outerLips": [40, 39, 37, 0, 267, 269, 270, 291, 321, 315, 17, 85, 91, 61],
    "innerLips": [81, 12, 311, 311, 13, 81],
    "faceContour": [356, 454, 323, 433, 367, 365, 395, 400, 152, 176, 170, 136, 138, 213, 93, 227, 127],
    "nose": [6, 198, 240, 238, 19, 290, 460, 429],
}
# and how far, on average, Vision's point lies from that MediaPipe point, as a share of the distance
# between the pupils ([dx, dy] per point; this halves the gap, to 2-5 px)
OFFSETS = {
    "leftEye": [[0.016, 0.025], [-0.037, 0.013], [-0.006, -0.028], [0.017, -0.019], [-0.043, -0.013], [0.028, -0.031]],
    "rightEye": [[-0.023, -0.003], [-0.046, -0.004], [0.019, -0.029], [-0.001, -0.021], [-0.023, -0.027], [-0.014, -0.025]],
    "leftPupil": [[-0.007, -0.038]],
    "rightPupil": [[0.006, -0.036]],
    "leftEyebrow": [[-0.02, -0.019], [0.097, -0.033], [0.025, -0.011], [-0.019, -0.029], [0.08, 0.01], [-0.004, 0.042]],
    "rightEyebrow": [[0.001, 0.024], [-0.079, -0.032], [-0.002, -0.017], [0.043, -0.03], [-0.064, 0.012], [0.023, 0.04]],
    "outerLips": [[0.003, -0.009], [0.037, -0.016], [0.033, -0.017], [0.002, -0.02], [-0.028, -0.014], [-0.032, -0.014], [0.003, -0.009], [0.014, -0.011], [-0.009, -0.01], [0.038, 0.014], [0.001, -0.024], [-0.037, 0.021], [0.012, -0.003], [-0.002, -0.004]],
    "innerLips": [[0.026, -0.015], [0.001, 0.001], [-0.02, -0.019], [-0.017, -0.008], [0.004, -0.007], [0.025, -0.005]],
    "faceContour": [[0.021, -0.02], [0.012, 0.027], [-0.009, 0.068], [0.051, 0.002], [0.02, 0.003], [-0.005, -0.012], [0.028, 0.035], [-0.042, 0.006], [0.008, -0.01], [0.056, 0.006], [-0.016, 0.033], [0.016, -0.016], [-0.004, -0.003], [-0.037, -0.002], [0.014, 0.068], [-0.018, 0.017], [-0.014, -0.017]],
    "nose": [[0.011, 0.002], [-0.005, 0.024], [0.006, -0.006], [-0.012, 0.003], [0.009, 0.004], [-0.024, -0.005], [0.006, -0.005], [-0.026, -0.016]],
}
NOSE_TIP = 1


def face(rgb):
    """(478 x 2 points in pixels, 4 x 4 head pose matrix) or (None, None)."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    opts = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(engine.FACE_MODEL)),
                                        num_faces=1, output_facial_transformation_matrixes=True)
    with vision.FaceLandmarker.create_from_options(opts) as det:
        res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not res.face_landmarks:
        return None, None
    h, w = rgb.shape[:2]
    pts = np.array([[p.x * w, p.y * h] for p in res.face_landmarks[0]])
    pose = np.array(res.facial_transformation_matrixes[0]) if res.facial_transformation_matrixes else None
    return pts, pose


def angles(pts, pose):
    """(roll, yaw) in radians, as Vision gives them (only their size is used: is the head turned?)."""
    eyes = [pts[POINTS[k]].mean(0) for k in ("leftEye", "rightEye")]
    roll = math.atan2(eyes[1][1] - eyes[0][1], eyes[1][0] - eyes[0][0])
    yaw = 0.0 if pose is None else math.asin(max(-1.0, min(1.0, -pose[2, 0])))
    return roll, yaw


def cutout(img, pts):
    """A soft mask (0-255) of the character on its plain background."""
    H, W = img.shape[:2]
    n = 512
    s = n / W
    small = cv2.resize(img, (n, round(H * s)), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    edge = np.concatenate([lab[:6].reshape(-1, 3), lab[:, :6].reshape(-1, 3), lab[:, -6:].reshape(-1, 3)])
    bg = np.median(edge, 0)
    near = np.percentile(np.linalg.norm(edge - bg, axis=1), 98)
    dist = np.linalg.norm(lab - bg, axis=2)
    m = np.full(small.shape[:2], cv2.GC_PR_FGD, np.uint8)
    m[dist < max(5.0, 1.5 * near)] = cv2.GC_PR_BGD
    m[:3], m[:, :3], m[:, -3:] = cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD     # top and sides: background
    hull = cv2.convexHull((pts * s).round().astype(np.int32))
    cv2.fillConvexPoly(m, hull, cv2.GC_FGD)                           # the face itself: character
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(small, m, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    fg = np.isin(m, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    # keep only the piece the face belongs to
    _, comp = cv2.connectedComponents(fg)
    x, y = (pts[NOSE_TIP] * s).round().astype(int)
    fg = (comp == comp[min(y, fg.shape[0] - 1), min(x, fg.shape[1] - 1)]).astype(np.float32)
    alpha = cv2.resize(fg, (W, H), interpolation=cv2.INTER_LINEAR)
    alpha = cv2.GaussianBlur(alpha, (0, 0), 1.0)
    return (np.clip(alpha, 0, 1) * 255 + 0.5).astype(np.uint8)


def main():
    src, mask_out, points_out = (Path(a) for a in sys.argv[1:4])
    if not engine.FACE_MODEL.exists():
        sys.exit(f"the MediaPipe face model is missing ({engine.FACE_MODEL}): run setup.py install")
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if img is None:
        sys.exit(f"cannot read {src}")
    H, W = img.shape[:2]
    pts, pose = face(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    out = {"width": W, "height": H}
    if pts is None:
        out["landmarks"] = None
    else:
        ipd = float(np.linalg.norm(pts[468] - pts[473]))
        out["landmarks"] = {k: [[round(float(x + dx * ipd), 3), round(float(y + dy * ipd), 3)]
                                for (x, y), (dx, dy) in zip(pts[idx], OFFSETS[k])]
                            for k, idx in POINTS.items()}
        x0, y0 = pts.min(0)
        x1, y1 = pts.max(0)
        out["face"] = [round(float(v), 3) for v in (x0, y0, x1 - x0, y1 - y0)]
        out["roll"], out["yaw"] = (round(v, 4) for v in angles(pts, pose))
        cv2.imwrite(str(mask_out), cutout(img, pts))
    points_out.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("ok", W, H, "face found" if pts is not None else "no face found")


if __name__ == "__main__":
    main()
