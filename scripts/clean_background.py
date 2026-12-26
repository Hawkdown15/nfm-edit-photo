#!/usr/bin/env python3
"""
Tidy a plain, dark backdrop after object removal. Offline.

Run it on the output of edit_photo.py and BEFORE face_glow.py. Use PNG between steps.

  # even out faint seams and light halos in the top 200 px (must end above everyone's head)
  python3 clean_background.py removed.png --smooth-top 200 --keep-x 150 1800 --out clean.png

  # cover a leftover mark with clean backdrop taken DX pixels to the side (and DY down)
  python3 clean_background.py removed.png --patch 1943 0 2000 1320 -60 0 --out clean.png
"""
import argparse

import cv2
import numpy as np


def smooth_top(im, height, x0, x1):
    """Replace uneven lighting with a broad blur, but keep the cloth texture."""
    top = im[:height]
    fine = np.clip(top - cv2.GaussianBlur(top, (0, 0), 7), -6, 6)
    broad = cv2.GaussianBlur(top, (0, 0), sigmaX=80, sigmaY=25)
    x = np.arange(im.shape[1])
    fade_y = np.clip((height - 15 - np.arange(height)) / 80, 0, 1)
    fade_x = np.clip((x - x0) / 100, 0, 1) * np.clip((x1 - x) / 100, 0, 1)
    if x0 <= 0:
        fade_x = np.clip((x1 - x) / 100, 0, 1) if x1 < im.shape[1] else np.ones(len(x))
    elif x1 >= im.shape[1]:
        fade_x = np.clip((x - x0) / 100, 0, 1)
    w = (fade_y[:, None] * fade_x[None, :])[..., None]
    im[:height] = top * (1 - w) + (broad + fine) * w


def patch(im, x0, y0, x1, y1, dx, dy, feather=10):
    h, w = im.shape[:2]
    if min(x0, y0, x0 + dx, y0 + dy) < 0 or max(x1, x1 + dx) > w or max(y1, y1 + dy) > h:
        raise SystemExit("patch or its source is outside the photo")
    src = im[y0 + dy:y1 + dy, x0 + dx:x1 + dx].copy()
    ph, pw = src.shape[:2]
    # feather each side, except where the patch touches the photo border
    wx, wy = np.ones(pw), np.ones(ph)
    ix, iy = np.arange(pw), np.arange(ph)
    if x0 > 0:
        wx = np.minimum(wx, ix / feather)
    if x1 < w:
        wx = np.minimum(wx, ix[::-1] / feather)
    if y0 > 0:
        wy = np.minimum(wy, iy / feather)
    if y1 < h:
        wy = np.minimum(wy, iy[::-1] / feather)
    a = (np.clip(wy, 0, 1)[:, None] * np.clip(wx, 0, 1)[None, :])[..., None]
    im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - a) + src * a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--smooth-top", type=int, metavar="HEIGHT", help="height in px, above all heads")
    ap.add_argument("--keep-x", type=int, nargs=2, metavar=("X0", "X1"),
                    help="only smooth between these x positions (keeps natural folds at the sides)")
    ap.add_argument("--patch", type=int, nargs=6, action="append",
                    metavar=("X0", "Y0", "X1", "Y1", "DX", "DY"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.out == a.image:
        raise SystemExit("--out must be a new file")
    im = cv2.imread(a.image)
    if im is None:
        raise SystemExit(f"cannot read {a.image}")
    im = im.astype(np.float32)
    if a.smooth_top:
        x0, x1 = a.keep_x or (0, im.shape[1])
        smooth_top(im, a.smooth_top, x0, x1)
    for p in a.patch or []:
        patch(im, *p)
    cv2.imwrite(a.out, np.clip(im + 0.5, 0, 255).astype(np.uint8))
    print("saved:", a.out)


if __name__ == "__main__":
    main()
