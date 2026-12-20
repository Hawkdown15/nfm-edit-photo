---
name: nfm-edit-photo
description: NFM एडिट फोटो. Offline photo editing for the user's own photos (Navodayans Talk / NFM shoots). Removes a stand, pole or other object under or behind people using a mask (IOPaint/LaMa, OpenCV fallback), adds a soft glow on faces, and applies a gentle cinematic look that avoids a dull, flat image. Use when the user asks to remove a stand or pole from a photo, make a photo cinematic, add face glow, or enhance colours without over-processing.
---

# NFM एडिट फोटो

Offline photo editing. Nothing is uploaded. The original file is never overwritten.

## Tools

- `scripts/edit_photo.py`: object removal with a mask, then mild enhance and cinematic look.
- `scripts/face_glow.py`: face glow (soft oval on each face only) and a global cinematic curve.

Run from the skill folder. Input and output files stay wherever the user keeps them.

## Setup (once)

```bash
pip3 install --user iopaint        # removal engine (LaMa). First run downloads ~196 MB model
pip3 install --user opencv-python  # face detection and OpenCV fallback
```

Notes:
- IOPaint installs to `~/Library/Python/3.9/bin/iopaint`. The script finds it automatically even if PATH does not have it.
- `pip` may downgrade Pillow or numpy in the user site. If another tool breaks, use a separate venv.

## Standard workflow

### 1. Look at the photo and find the object
Zoom into the object with a crop (e.g. PIL crop + resize x2) and note pixel coordinates.
- Stand/pole: note the x range of the pole and the y range from its top to the floor (or to where it is hidden).
- Include the clamps (the small brackets on the pole). They are usually 2–3x wider than the pole.

### 2. Make the mask and check it
```bash
python3 scripts/edit_photo.py photo.jpg --box X0 Y0 X1 Y1 --pad 0 --grow 4 \
  --mask-out mask.png --dry-run
```
Open `mask.png` and check it covers only the object. Keep the box tight around the object, away from people.

### 3. Remove and edit
```bash
python3 scripts/edit_photo.py photo.jpg --box X0 Y0 X1 Y1 --pad 0 --grow 4 \
  --enhance 0.3 --cinematic 0.3 --out photo_edited.jpg
```
- `--mask file.png` works instead of `--box` if the user painted a mask.
- The removal engine prints `removal engine: IOPaint/LaMa`. If it prints `OpenCV Telea (fallback)`, the result is weaker. Re-run after installing IOPaint.

### 4. Face glow (only when asked, or for portraits)
```bash
python3 scripts/face_glow.py photo_edited.jpg --check --out faces_check.jpg   # see detected faces
python3 scripts/face_glow.py photo_edited.jpg --glow 0.35 --cinematic 0.3 --out photo_glow.jpg
```
- The detector can add false faces (for example a logo or a round object). Check `faces_check.jpg`. If a box is wrong, pass the real face boxes:
  `--faces "x,y,w,h;x,y,w,h"`
- Only skin-toned detections are used. Others are dropped and printed.

## Settings (limited, not over-processed)

| Setting | 0 | Default | Upper limit | Use |
|---|---|---|---|---|
| `--enhance` | off | 0.3 | 0.6 | Levels and mild colour |
| `--cinematic` | off | 0.3 | 0.5 | Gentle film look, vignette |
| `--glow` | off | 0.35 | 0.6 | Face glow only |

Above these limits, skin looks orange or plastic and the image looks processed. If skin tone changes, lower the value.

## Check before delivering

- Zoom to 100% around the removed area. Look for smears, ghosts, or broken lines.
- Compare before and after side by side.
- Check that the faces look natural.

## Output and folders

For NFM and Navodayans Talk work, save results in one folder per shoot, with:
- the final edited photo
- a before/after comparison
- the mask (keep it for re-editing)

Do not save personal photos in the skill folder. The `.gitignore` in this repo excludes `input/`, `output/` and image files.

## Rules

- Never upload personal photos to a cloud inpainting service (for example the RunComfy or EachLabs skills) without the user's explicit OK.
- Never overwrite the input file.
- Hinglish replies to the user, unless they write in English.
