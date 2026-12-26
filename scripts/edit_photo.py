#!/usr/bin/env python3
"""
Local photo edit: remove a stand/tripod (or any masked object) and apply a
LIMITED colour enhancement. Runs fully offline; no photo is uploaded anywhere.

Usage examples
  # 1) Remove the masked area (white = remove) + mild enhance
  python3 edit_photo.py photo.jpg --mask stand_mask.png --out photo_edited.jpg

  # 2) Make a rectangle mask from pixel box (x0 y0 x1 y1) if you have no mask yet
  python3 edit_photo.py photo.jpg --box 820 1400 1010 1900 --mask-out stand_mask.png --dry-run

  # 3) Only colour enhance (no removal)
  python3 edit_photo.py photo.jpg --out photo_enh.jpg --enhance 0.3

Removal engine (first that works):
  a) IOPaint / LaMa  (`iopaint run`)  - best quality, needs: pip install iopaint
  b) OpenCV Telea inpaint              - fallback, OK for small/thin objects
Enhancement is deliberately gentle: --enhance 0.0 = off, 0.3 = default, 0.6 = max sensible.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


# ---------- masks ----------
def load_mask(path, size):
    m = Image.open(path).convert("L")
    if m.size != size:
        m = m.resize(size, Image.NEAREST)
    arr = np.array(m)
    return (arr > 127).astype(np.uint8) * 255  # white = remove


def box_mask(size, box, pad):
    w, h = size
    x0, y0, x1, y1 = box
    m = np.zeros((h, w), dtype=np.uint8)
    m[max(0, y0 - pad):min(h, y1 + pad), max(0, x0 - pad):min(w, x1 + pad)] = 255
    return m


def dilate(mask, px):
    if px <= 0:
        return mask
    img = Image.fromarray(mask).filter(ImageFilter.MaxFilter(px * 2 + 1))
    return np.array(img)


def protect_bright(mask, img, box, level=90):
    x0, y0, x1, y1 = box
    lum = img.convert("L").point(lambda v: 255 if v > level else 0).filter(ImageFilter.MaxFilter(3))
    bright = np.array(lum) > 0
    mask = mask.copy()
    mask[y0:y1, x0:x1][bright[y0:y1, x0:x1]] = 0
    return mask


# ---------- removal ----------
def find_iopaint():
    found = shutil.which("iopaint")
    if found:
        return found
    user_bin = os.path.join(subprocess.check_output(
        [sys.executable, "-m", "site", "--user-base"], text=True).strip(), "bin", "iopaint")
    return user_bin if os.path.exists(user_bin) else None


def remove_with_iopaint(img_path, mask_arr, out_path):
    exe = find_iopaint()
    if not exe:
        return False
    tmp = tempfile.mkdtemp(prefix="iopaint_")
    mask_path = os.path.join(tmp, "mask.png")
    Image.fromarray(mask_arr).save(mask_path)
    out_dir = os.path.join(tmp, "out")
    os.makedirs(out_dir)
    cmd = [exe, "run", "--model=lama", "--device=cpu",
           "--image", img_path, "--mask", mask_path, "--output", out_dir]
    subprocess.run(cmd, check=True)
    produced = [f for f in os.listdir(out_dir) if not f.startswith(".")]
    if not produced:
        raise RuntimeError("iopaint produced no output")
    shutil.move(os.path.join(out_dir, produced[0]), out_path)
    return True


def remove_with_opencv(img_arr, mask_arr):
    import cv2  # optional fallback
    return cv2.inpaint(img_arr, mask_arr, 7, cv2.INPAINT_TELEA)


# ---------- limited enhancement ----------
def enhance(img, s):
    """s in [0, 1]. Keeps changes small: levels, mild contrast, mild colour."""
    if s <= 0:
        return img
    arr = np.asarray(img).astype(np.float32)
    # 1) gentle auto-levels: clip 0.5% at each end, blend by strength
    lo = np.percentile(arr, 0.5, axis=(0, 1))
    hi = np.percentile(arr, 99.5, axis=(0, 1))
    stretched = (arr - lo) / np.maximum(hi - lo, 1) * 255.0
    arr = arr * (1 - s) + np.clip(stretched, 0, 255) * s
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    # 2) mild contrast and saturation (max +8% contrast, +12% colour at s=1)
    out = ImageEnhance.Contrast(out).enhance(1 + 0.08 * s)
    out = ImageEnhance.Color(out).enhance(1 + 0.12 * s)
    return out


def cinematic(img, s):
    """s in [0, 1]. Soft S-curve, faint teal shadows / warm highlights, light vignette."""
    if s <= 0:
        return img
    arr = np.asarray(img).astype(np.float32) / 255.0
    lum = arr.mean(axis=2, keepdims=True)
    # soft S-curve blended by strength
    curve = lum + 0.5 * s * (lum - 0.5) * (1 - np.abs(2 * lum - 1)) * 2
    arr = arr * (curve / np.maximum(lum, 1e-4))
    # split tone: teal in shadows, warm in highlights (small amounts)
    shadow = np.clip(1 - lum * 2, 0, 1)
    highlight = np.clip(lum * 2 - 1, 0, 1)
    arr[..., 0] += s * 0.02 * highlight[..., 0] - s * 0.01 * shadow[..., 0]
    arr[..., 2] += s * 0.02 * shadow[..., 0] - s * 0.01 * highlight[..., 0]
    # vignette
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vig = 1 - s * 0.25 * np.clip(r - 0.5, 0, 1)[..., None]
    arr = arr * vig
    return Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--mask", help="PNG mask, white = area to remove")
    ap.add_argument("--box", type=int, nargs=4, action="append", metavar=("X0", "Y0", "X1", "Y1"),
                    help="rectangle to remove; repeat for several objects, can be added to --mask")
    ap.add_argument("--protect", type=int, nargs=4, action="append", metavar=("X0", "Y0", "X1", "Y1"),
                    help="inside this rectangle never touch bright pixels (e.g. the edge of a white logo board)")
    ap.add_argument("--pad", type=int, default=12, help="extra pixels around box/mask")
    ap.add_argument("--grow", type=int, default=3, help="grow mask edge by N px (cleaner fill)")
    ap.add_argument("--enhance", type=float, default=0.3, help="0 = off, 0.3 default, max ~0.6")
    ap.add_argument("--cinematic", type=float, default=0.0, help="0 = off, 0.3 gentle film look")
    ap.add_argument("--out", help="output image path")
    ap.add_argument("--mask-out", help="save the mask used (for checking)")
    ap.add_argument("--dry-run", action="store_true", help="only write the mask, no edit")
    a = ap.parse_args()

    img = Image.open(a.image).convert("RGB")
    size = img.size

    if a.mask:
        mask = load_mask(a.mask, size)
    else:
        mask = None
    for box in a.box or []:
        m = box_mask(size, box, a.pad)
        mask = m if mask is None else np.maximum(mask, m)

    if mask is not None:
        mask = dilate(mask, a.grow)
        for box in a.protect or []:
            mask = protect_bright(mask, img, box)
    if a.mask_out and mask is not None:
        Image.fromarray(mask).save(a.mask_out)
        print("mask saved:", a.mask_out)
    if a.dry_run:
        return

    if mask is not None and mask.any():
        ok = False
        tmp_in = a.image
        tmp_out = tempfile.mktemp(suffix=".png")
        try:
            ok = remove_with_iopaint(tmp_in, mask, tmp_out)
            if ok:
                print("removal engine: IOPaint/LaMa")
                img = Image.open(tmp_out).convert("RGB")
        except Exception as e:  # fall back quietly but tell the user
            print("IOPaint failed, using OpenCV fallback:", e, file=sys.stderr)
        if not ok:
            try:
                arr = remove_with_opencv(np.asarray(img), mask)
                img = Image.fromarray(arr)
                print("removal engine: OpenCV Telea (fallback)")
            except ImportError:
                sys.exit("No removal engine: install iopaint (pip install iopaint) or opencv-python")

    img = enhance(img, a.enhance)
    img = cinematic(img, a.cinematic)

    out = a.out or os.path.splitext(a.image)[0] + "_edited.jpg"
    if out.lower().endswith((".jpg", ".jpeg")):
        img.save(out, quality=95, subsampling=0)
    else:
        img.save(out)
    print("saved:", out)


if __name__ == "__main__":
    main()
