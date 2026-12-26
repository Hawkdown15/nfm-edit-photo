---
name: nfm-edit-photo
description: NFM एडिट फोटो. Offline photo editing for the user's own photos (Navodayans Talk / NFM shoots). Removes stands, edge poles, ceiling lights, cables or other objects under or behind people using a mask (IOPaint/LaMa, OpenCV fallback), adds a soft glow on faces, and applies a gentle cinematic look that avoids a dull, flat image. Use when the user asks to remove a stand, pole or lights from a photo, clean up the background, make a photo cinematic, add face glow, or enhance colours without over-processing.
---

# NFM एडिट फोटो

Offline photo editing. Nothing is uploaded. The original file is never overwritten.

## Tools

- `scripts/edit_photo.py`: object removal with a mask, then mild enhance and cinematic look.
- `scripts/clean_background.py`: evens out seams and light halos on a dark backdrop, and covers leftover marks.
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

Studio backdrop checklist. Brighten the crops about 3x, since black poles on black cloth are easy to miss:
- the stand under the logo board, with its clamps
- poles, clamps, cables and feet at the left and right edges
- ceiling lights and the track at the top
- the shadow or warm halo each light leaves on the wall. Remove these with the light, or they look like smudges.
- Leave natural cloth folds alone.

For Navodayans Talk studio photos, remove all of these by default. In other photos, remove only what the user asked for and offer the rest.

### 2. Make the mask and check it
```bash
python3 scripts/edit_photo.py photo.jpg --box X0 Y0 X1 Y1 --pad 0 --grow 4 \
  --mask-out mask.png --dry-run
```
Repeat `--box` for each object. If a box touches the white logo board, add `--protect X0 Y0 X1 Y1` around that edge so the board stays intact, and use `--grow 0`.

Open `mask.png` and check it covers only the objects. Keep the box tight around the object, away from people.

### 3. Remove and edit
```bash
python3 scripts/edit_photo.py photo.jpg --box X0 Y0 X1 Y1 --pad 0 --grow 4 \
  --enhance 0.3 --cinematic 0.3 --out photo_removed.png
```
- `--mask file.png` works instead of `--box` if the user painted a mask.
- The removal engine prints `removal engine: IOPaint/LaMa`. If it prints `OpenCV Telea (fallback)`, the result is weaker. Re-run after installing IOPaint.

### 4. Clean the background (when marks are left)
View the removed areas brightened 3x. If there are seams, halos, blotches or specks:
```bash
python3 scripts/clean_background.py photo_removed.png --smooth-top 200 --keep-x 150 1800 \
  --patch X0 Y0 X1 Y1 DX DY --out photo_clean.png
```
- `--smooth-top` must end above everyone's hair.
- `--patch` copies clean backdrop from DX, DY pixels away. Check that the source has no person or object in it.
- Common spots: photo corners, the right edge next to an arm, and where a stand's feet met a table.

### 5. Face glow (portraits, and all Navodayans Talk photos)
```bash
python3 scripts/face_glow.py photo_clean.png --check --out faces_check.jpg   # see detected faces
python3 scripts/face_glow.py photo_clean.png --glow 0.35 --cinematic 0.3 --out photo_glow.jpg
```
- The detector can add false faces (for example a logo or a round object). Check `faces_check.jpg`. If a box is wrong, pass the real face boxes:
  `--faces "x,y,w,h;x,y,w,h"`
- With a cap, move the box down so it covers the face and not the cap.
- Only skin-toned detections are used. Others are dropped and printed.

## Settings (limited, not over-processed)

| Setting | 0 | Default | Upper limit | Use |
|---|---|---|---|---|
| `--enhance` | off | 0.3 | 0.6 | Levels and mild colour |
| `--cinematic` | off | 0.3 | 0.5 | Gentle film look, vignette |
| `--glow` | off | 0.35 | 0.6 | Face glow only |

Above these limits, skin looks orange or plastic and the image looks processed. If skin tone changes, lower the value.

## Check before delivering

- Zoom to 100% around every removed area, and also view it brightened 3x. Look for smears, ghosts, or broken lines.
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
- Never overwrite the input file. Always re-edit from the original photo, not from an edited JPEG.
- Use PNG between steps and save JPEG only at the end.
- macOS treats `G3.jpg` and `g3.jpg` as the same file. Use clearly different names for versions.
- Before replacing a delivered photo, copy the old one to `old_versions/`.
- Hinglish replies to the user, unless they write in English.
