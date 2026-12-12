# Hajj Photo Tuner

This tool prepares your **passport photo** and **personal photo** so they meet the upload rules of the **hajj.nusuk.sa** portal.
It runs on your own computer and **does not need internet** once it is set up.

| Photo | What the tool does |
|---|---|
| Passport | Turns the photo upright, straightens a tilted passport and trims the table around it, then resizes it to 400–1200 px wide and 400–2000 px high and saves it under 1 MB |
| Personal | Finds your face, crops the photo around it and resizes it to exactly 480 × 640 px, then saves it under 1 MB |

It also **warns you** if a photo looks blurry, too dark, too bright, has glare, or (for the personal photo) does not have a plain white background.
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

## Tips for photos that pass

**Passport:** put the passport on a dark, plain table and lay it flat with the data page fully visible.
Use daylight and no flash, so there is no glare. Hold the phone straight above the passport.

**Personal photo:** stand in front of a **plain white wall** and face the camera directly.
Keep a neutral face with your mouth closed. Use even lighting with no shadows. Don't use filters or beauty modes.

---

## Problems?

| Message | What to do |
|---|---|
| `python` / `python3` is not recognized | Install Python again. On Windows, make sure you tick **"Add Python to PATH"**. |
| `No module named cv2` (or `PIL`) | You forgot to activate the environment. Run the `activate` line from step 3 first. |
| `No photos found` | Check that your photos are in the `images` folder and that their names contain *passport* or *personal*. |
| `NO FACE FOUND` | Use a clearer, front-facing photo with good light. |
| Passport looks badly cropped | Take the photo on a plain table that contrasts with the passport, or use a flat scan. Scans are kept as they are. |

## Portal requirements

These are the rules from the **hajj.nusuk.sa** portal that this tool was built for.
If the portal changes them, update the value in the **"Where it is set"** column, then run the tests.

### Passport

| Requirement | Value | Where it is set |
|---|---|---|
| Format | PNG or JPG (the tool outputs JPG) | `save_under_1mb()` |
| Width | 400–1200 px | `PASSPORT_W` in `hajj_photo_tuner.py` |
| Height | 400–2000 px | `PASSPORT_H` in `hajj_photo_tuner.py` |
| File size | up to 1 MB | `MAX_BYTES` in `hajj_photo_tuner.py` |
| Straight, upright, whole data page visible, nothing cut off | Straightened automatically if the passport edges are visible | `straighten_document()` |
| Sharp, well lit, no glare, color | Warning only (the portal wants unedited photos) | `quality_warnings()` |
| No reflections, shadows, folds or distortion; original and unedited | Your responsibility when taking the photo | none |
| At least 6 months of validity before arrival in KSA | Not checked | none |

### Personal photo

| Requirement | Value | Where it is set |
|---|---|---|
| Format | PNG or JPG (the tool outputs JPG) | `save_under_1mb()` |
| Dimensions | exactly 480 × 640 px (width × height) | `PERSONAL_SIZE` in `hajj_photo_tuner.py` |
| File size | up to 1 MB | `MAX_BYTES` in `hajj_photo_tuner.py` |
| Only the face, centred, with the chest reaching the bottom edge | Cropped automatically around the face | `crop_face()` |
| Plain, uniform white background | Warning only | `quality_warnings()` |
| Balanced lighting, no shadows, glare or noise | Warning only (brightness and blur) | `quality_warnings()` |
| Facing the camera, neutral expression, mouth closed; original, no filters | Your responsibility when taking the photo | none |

## For developers
Run `python test_tuner.py` to check the size, compression and cropping logic.
GitHub Actions runs the same test on every push and pull request, on Windows, Mac and Linux, with both Python 3.9 and the newest Python (see `.github/workflows/test.yml`).

## License
MIT, see [LICENSE](LICENSE). Anyone may use, change and share this tool.
