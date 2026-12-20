#!/usr/bin/env python3
"""
Face glow + anti-dull cinematic look. Offline.

For every face found (OpenCV Haar detector, or manual boxes), lifts the skin
with a soft light glow, warmth and a touch of exposure, limited to a feathered
oval around the face. Then applies a gentle global cinematic curve so the
whole photo does not look flat or dull.

Usage
  python3 face_glow.py photo.jpg --out photo_glow.jpg
  python3 face_glow.py photo.jpg --faces 1488,399,229,229 --out photo_glow.jpg
  python3 face_glow.py photo.jpg --glow 0.35 --cinematic 0.3 --out photo_glow.jpg

--glow       face glow strength, 0 = off, 0.35 default, 0.6 upper sensible limit
--cinematic  global contrast/colour look, 0 = off, 0.3 default
--faces      manual boxes x,y,w,h separated by ';' (use if detector misses or adds false ones)
--check      only print detected faces and write a preview with boxes drawn
"""
import argparse
import sys

import cv2
import numpy as np
from PIL import Image


def detect_faces(rgb):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    boxes = cascade.detectMultiScale(gray, 1.1, 6, minSize=(60, 60))
    return [tuple(map(int, b)) for b in boxes]


def skin_ratio(rgb, box):
    x, y, w, h = box
    crop = rgb[y:y + h, x:x + w]
    ycc = cv2.cvtColor(crop, cv2.COLOR_RGB2YCrCb)
    cr, cb = ycc[..., 1], ycc[..., 2]
    skin = (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)
    return float(skin.mean()) if skin.size else 0.0


def face_mask(shape, boxes):
    h, w = shape[:2]
    m = np.zeros((h, w), np.float32)
    for x, y, bw, bh in boxes:
        cx, cy = x + bw / 2, y + bh / 2
        yy, xx = np.mgrid[0:h, 0:w]
        d = (((xx - cx) / (0.55 * bw)) ** 2 + ((yy - cy) / (0.65 * bh)) ** 2)
        oval = np.clip(1.2 - d, 0, 1).astype(np.float32)
        m = np.maximum(m, oval)
    if m.max() > 0:
        k = int(max(boxes, key=lambda b: b[2])[2] * 0.12) | 1
        m = cv2.GaussianBlur(m, (k, k), 0)
    return np.clip(m, 0, 1)


def face_glow(rgb, boxes, s):
    if s <= 0 or not boxes:
        return rgb
    f = rgb.astype(np.float32) / 255.0
    m = face_mask(rgb.shape, boxes)[..., None]
    w = max(b[2] for b in boxes)
    # soft glow: screen-blend a blurred, lifted copy of the skin
    blur = cv2.GaussianBlur(f, (0, 0), sigmaX=max(3, 0.06 * w))
    screen = 1 - (1 - f) * (1 - np.clip(blur * 0.55, 0, 1))
    out = f * (1 - m * s) + screen * (m * s)
    # gentle exposure lift and warmth on skin only
    out = out + m * s * np.array([0.035, 0.02, -0.01], np.float32)
    return np.clip(out * 255, 0, 255).astype(np.uint8)


def cinematic(rgb, s):
    if s <= 0:
        return rgb
    f = rgb.astype(np.float32) / 255.0
    lum = f.mean(axis=2, keepdims=True)
    # soft S-curve (lifts contrast, removes flat/dull grey look)
    curve = lum + s * 0.35 * (lum - 0.5) * (1 - np.abs(2 * lum - 1))
    f = f * (curve / np.maximum(lum, 1e-4))
    # faint teal shadows, warm highlights
    shadow = np.clip(1 - lum * 2, 0, 1)
    high = np.clip(lum * 2 - 1, 0, 1)
    f[..., 0] += s * 0.015 * high[..., 0] - s * 0.008 * shadow[..., 0]
    f[..., 2] += s * 0.015 * shadow[..., 0] - s * 0.008 * high[..., 0]
    # saturation a little, so colours are not washed out
    gray = f.mean(axis=2, keepdims=True)
    f = gray + (f - gray) * (1 + 0.10 * s)
    # light vignette
    h, w = f.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    f = f * (1 - s * 0.2 * np.clip(r - 0.5, 0, 1)[..., None])
    return np.clip(f * 255, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--out")
    ap.add_argument("--glow", type=float, default=0.35)
    ap.add_argument("--cinematic", type=float, default=0.3)
    ap.add_argument("--faces", help="manual boxes: x,y,w,h;x,y,w,h")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    rgb = np.array(Image.open(a.image).convert("RGB"))

    if a.faces:
        boxes = [tuple(int(v) for v in b.split(",")) for b in a.faces.split(";")]
    else:
        found = detect_faces(rgb)
        boxes = [b for b in found if skin_ratio(rgb, b) >= 0.35]
        dropped = len(found) - len(boxes)
        if dropped:
            print(f"dropped {dropped} detection(s) that were not skin-toned")

    print("faces used:", boxes if boxes else "none")

    if a.check:
        prev = rgb.copy()
        for x, y, w, h in boxes:
            cv2.rectangle(prev, (x, y), (x + w, y + h), (255, 0, 0), 6)
        out = a.out or "faces_check.jpg"
        Image.fromarray(prev).save(out)
        print("check image:", out)
        return

    if not boxes:
        print("no faces, applying only the cinematic look", file=sys.stderr)

    res = face_glow(rgb, boxes, a.glow)
    res = cinematic(res, a.cinematic)
    out = a.out or a.image.rsplit(".", 1)[0] + "_glow.jpg"
    Image.fromarray(res).save(out, quality=95, subsampling=0)
    print("saved:", out)


if __name__ == "__main__":
    main()
