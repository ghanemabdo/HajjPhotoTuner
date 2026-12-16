# Hajj Photo Tuner

This tool prepares your **passport photo** and **personal photo** so they meet the upload rules of the **hajj.nusuk.sa** portal.
It runs on your own computer and **does not need internet** once it is set up.

| Photo | What the tool does |
|---|---|
| Passport | Turns the photo upright, straightens a tilted passport, keeps only the **data page** with a small margin of background around it, then resizes it to 400–1200 px wide and 400–2000 px high and saves it as a JPG under 1 MB |
| Personal | Finds your face, crops the photo around it and resizes it to exactly 480 × 640 px, then saves it under 1 MB |

If a photo **already meets the rules**, it is copied **unchanged**, because the portal wants original, unedited photos.
Photos that do need changes keep their original **dates and camera details** (EXIF) and file dates.

It also **warns you** if a photo looks blurry, too dark or too bright, or has low resolution or glare.
For the personal photo, it also warns you if the background is not plain white or looks digitally replaced.
The portal does not accept edited photos, so the tool does not fix these problems for you. If you get a warning, **take the photo again**.

---

## 1. One-time setup

### Step 1: Install Python
- **Windows:** download Python from https://www.python.org/downloads/ and run the installer.
  **Important:** on the first screen, tick **"Add Python to PATH"**.
- **Mac:** download Python from https://www.python.org/downloads/ and install it.

### Step 2: Open a terminal in this folder
- **Windows:** open this folder in File Explorer, click the address bar, type `cmd` and press Enter.
- **Mac:** right-click this folder in Finder and choose **New Terminal at Folder**.
  If you don't see that option, open the **Terminal** app, type `cd ` (with a space after it), drag this folder into the window and press Enter.

### Step 3: Create the environment and install the tool (internet needed only for this step)

**Windows**
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**Mac**
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Setup is now finished. You don't need to do it again.

---

## 2. Each time you use it

1. Put your photos in the **`images`** folder (create the folder if it does not exist). The photos must be **JPG or PNG**.
2. **Rename** the photos so the tool can tell them apart. Capital letters don't matter.
   - The passport file name must contain the word **passport**, for example `passport.jpg` or `My Passport.png`.
   - The personal photo file name must contain the word **personal**, for example `personal.jpg` or `Ahmed-Personal.png`.

   Files without one of these words are skipped.
3. Open a terminal in this folder (see Step 2 above) and run:

**Windows**
```
.venv\Scripts\activate
python hajj_photo_tuner.py
```

**Mac**
```
source .venv/bin/activate
python hajj_photo_tuner.py
```

4. Open the **`images/upload`** folder. The photos there are ready to upload to the portal.
5. Read the messages in the terminal. If a photo has a line starting with **`! WARNING`**, retake that photo.

---

## Photo requirements and recommendations

### What the portal requires (from hajj.nusuk.sa)

**Passport**
- PNG or JPG; width 400–1200 px, height 400–2000 px; up to 1 MB.
- Clear and complete, showing all the essential information without any cropping or blurriness.
- No reflections, shadows, folds or distortions that make it hard to read.
- Original and unedited, suitable for automated verification.
- At least **six months of validity** left on your arrival in Saudi Arabia.
- After upload, the portal also rejects images that are tilted, rotated, skewed or partially cut off, and images that are blurry, too dark, too bright, have glare or have low resolution.

**Personal photo**
- PNG or JPG; exactly 480 × 640 px (width × height); up to 1 MB.
- Only your face, on a **plain, uniform white background**, with nothing else in the picture.
- Facing the camera directly, with a neutral expression: no smile and mouth closed.
- Balanced, clear lighting with no shadows, glare or image noise.
- **Original and unedited**: no filters or digital enhancements.

### Recommendations (what got photos accepted)

**Passport**
- **Use a flatbed scanner at 300 dpi or more**, in color. A phone photo also works if it's sharp, flat and has no glare.
- Scan the open passport with the **data page** (the page with your photo and the two machine-readable lines at the bottom) fully visible. The tool keeps only the data page.
- **Leave space around the passport** in the scan. The portal needs to see the page's edges and corners; a page cropped right to its edges is rejected as "cut off".
- **Use a JPG if you can.** The tool always saves passports as JPG: a PNG would have to shrink to fit 1 MB, and the portal rejects low resolution.
- Keep the passport flat with the lid closed, so there are no folds or shadows. If you take a photo instead, use daylight with no flash, hold the phone straight above the passport, and put the passport on a dark, plain surface.

**Personal photo**
- **Take a new photo with a camera or phone.** Don't use a scan of a printed photo: scans are soft, pick up dust and are not "original".
- **Don't remove or replace the background with an app.** Stand in front of a real plain white wall. A perfectly white, noise-free background is a sign of editing, and the tool warns about it.
- Turn off portrait mode, filters and beauty modes.
- Use daylight or even indoor light from the front, so there are no shadows on your face or on the wall behind you.
- Ask someone to take the photo from about 1.5 m away, with the camera at eye level. Include your head, shoulders and upper chest. The tool crops the photo to 480 × 640 for you.
- Look straight at the camera, keep a neutral face with your mouth closed, and keep your hair away from your face. Glasses can cause glare, so remove them if you can.

---

## Problems?

| Message | What to do |
|---|---|
| `python` / `python3` is not recognized | Install Python again. On Windows, make sure you tick **"Add Python to PATH"**. |
| `No module named cv2` (or `PIL`) | You forgot to activate the environment. Run the `activate` line from step 3 first. |
| `No photos found` | Check that your photos are in the `images` folder and that their names contain *passport* or *personal*. |
| `NO FACE FOUND` | Use a clearer, front-facing photo with good light. |
| Passport looks badly cropped | Scan the open passport on a flatbed scanner with space around it, or take the photo on a plain surface that contrasts with the passport. |
| `background looks digitally replaced` | Take a real photo in front of a white wall. Don't use background-removal apps. |
| `low resolution` | Scan the passport at 300 dpi or more, or take a sharper, closer photo. |

## Where each requirement is set in the code (for maintainers)

These are the rules from the **hajj.nusuk.sa** portal that this tool was built for.
If the portal changes them, update the value in the **"Where it is set"** column, then run the tests.

### Passport

| Requirement | Value | Where it is set |
|---|---|---|
| Format | PNG or JPG (always saved as **JPG**, so it can stay at full resolution under 1 MB) | `process()` |
| Width | 400–1200 px | `PASSPORT_W` in `hajj_photo_tuner.py` |
| Height | 400–2000 px | `PASSPORT_H` in `hajj_photo_tuner.py` |
| File size | up to 1 MB | `MAX_BYTES` in `hajj_photo_tuner.py` |
| Straight, upright, whole data page visible, nothing cut off | Straightened automatically if the passport edges are visible | `straighten_document()` |
| Whole data page in the frame | An open passport is cut down to the **data page** (the page with the machine-readable lines), keeping a 3% margin of background so the page's edges and corners show | `data_page()`, `PASSPORT_MARGIN` |
| Sharp, well lit, no glare, color | Warning only (the portal wants unedited photos) | `quality_warnings()` |
| Not low resolution | Saved at up to 1200 px wide; warning if narrower than 1000 px (rescan at 300 dpi or higher) | `quality_warnings()` |
| No reflections, shadows, folds or distortion; original and unedited | Your responsibility when taking the photo | none |
| At least 6 months of validity before arrival in KSA | Not checked | none |

### Personal photo

| Requirement | Value | Where it is set |
|---|---|---|
| Format | PNG or JPG (output keeps the original name and format; a PNG over 1 MB is shrunk to fit) | `save_under_1mb()` |
| Dimensions | exactly 480 × 640 px (width × height) | `PERSONAL_SIZE` in `hajj_photo_tuner.py` |
| File size | up to 1 MB | `MAX_BYTES` in `hajj_photo_tuner.py` |
| Only the face, centred, with the chest reaching the bottom edge | Cropped automatically around the face | `crop_face()` |
| Plain, uniform white background | Warning only; also warns if the background looks digitally replaced | `quality_warnings()` |
| Balanced lighting, no shadows, glare or noise | Warning only (brightness and blur) | `quality_warnings()` |
| Facing the camera, neutral expression, mouth closed; original, no filters | Your responsibility when taking the photo | none |

## For developers
Run `python test_tuner.py` to check the size, compression and cropping logic.
GitHub Actions runs the same test on every push and pull request, on Windows, Mac and Linux, with both Python 3.9 and the newest Python (see `.github/workflows/test.yml`).
To use Docker instead of a local Python environment, see [README-dev.md](README-dev.md).

## License
MIT, see [LICENSE](LICENSE). Anyone may use, change and share this tool.
