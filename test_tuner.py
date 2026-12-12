"""Run: python test_tuner.py"""
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from hajj_photo_tuner import (MAX_BYTES, PASSPORT_H, PASSPORT_W, PERSONAL_SIZE,
                              crop_face, fit_passport_size, save_under_1mb)

# passport size bounds
for w, h in [(4000, 3000), (300, 200), (1000, 1000), (3000, 6000), (1200, 2000)]:
    nw, nh = fit_passport_size(w, h)
    assert PASSPORT_W[0] <= nw <= PASSPORT_W[1] and PASSPORT_H[0] <= nh <= PASSPORT_H[1], (w, h, nw, nh)

# noisy image (worst case for JPEG) still lands under 1 MB
noise = Image.fromarray(np.random.randint(0, 255, (2000, 1200, 3), dtype=np.uint8))
with tempfile.TemporaryDirectory() as d:
    out = Path(d) / "x.jpg"
    size, _, _ = save_under_1mb(noise, out)
    assert size <= MAX_BYTES and out.stat().st_size == size
    # PNG stays PNG: lossless, so it shrinks to fit - but never below the passport minimum
    png = Path(d) / "x.png"
    size, _, im = save_under_1mb(noise, png, min_size=(PASSPORT_W[0], PASSPORT_H[0]))
    assert size <= MAX_BYTES and Image.open(png).format == "PNG"
    assert im.width >= PASSPORT_W[0] and im.height >= PASSPORT_H[0]
    # personal photo PNG fits at full 480x640 even when it is pure noise
    size, _, im = save_under_1mb(noise.resize(PERSONAL_SIZE), png, min_size=PERSONAL_SIZE)
    assert im.size == PERSONAL_SIZE

# personal photo is always exactly PERSONAL_SIZE, whatever the input shape
for shape in [(3000, 4000), (4000, 3000), (500, 500)]:
    img, _ = crop_face(Image.new("RGB", shape, "white"))
    assert img.size == PERSONAL_SIZE, img.size

# the face cascade ships with opencv (offline) - fails if a future opencv drops it, like 5.x did
import cv2
assert not cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml").empty()


# EXIF dates survive re-saving; orientation is reset after the photo is turned upright
from hajj_photo_tuner import load
with tempfile.TemporaryDirectory() as d:
    src, out = Path(d) / "in.jpg", Path(d) / "out.jpg"
    exif = Image.Exif()
    exif[0x0132] = "2023:09:01 10:00:00"                                 # DateTime
    exif.get_ifd(0x8769)[0x9003] = "2023:09:01 10:00:00"                 # DateTimeOriginal
    exif[0x0112] = 6                                                     # rotated 90° (phone photo)
    Image.new("RGB", (400, 300), "white").save(src, exif=exif)
    img, meta = load(src)
    assert img.size == (300, 400) and meta["rotated"]
    save_under_1mb(img, out, meta)
    e = Image.open(out).getexif()
    assert e[0x0132] == "2023:09:01 10:00:00" and e.get_ifd(0x8769)[0x9003] == "2023:09:01 10:00:00"
    assert e[0x0112] == 1


# white strip at the bottom is trimmed; a white shirt (tall white area) is left alone
from hajj_photo_tuner import trim_bottom_strip
photo = np.full((1000, 750, 3), 255, np.uint8); photo[600:, 100:650] = (60, 150, 200)   # blue shirt
strip = photo.copy(); strip[-10:] = 255                                                   # 10px scanner border
assert trim_bottom_strip(Image.fromarray(strip)).height == 990
assert trim_bottom_strip(Image.fromarray(photo)).height == 1000
ihram = photo.copy(); ihram[600:, 100:650] = 250                                          # white clothes
assert trim_bottom_strip(Image.fromarray(ihram)).height == 1000


# passport: a tilted page is levelled and cropped back to the page (not the enlarged canvas)
from hajj_photo_tuner import deskew
page = np.full((1000, 700, 3), 225, np.uint8); page[300:310, 50:650] = 30                 # light page with a text bar
page[::100, :] = 40                                                                       # long straight lines
tilted = Image.fromarray(page).rotate(4, expand=True, fillcolor="white")
img, angle = deskew(tilted)
assert abs(abs(angle) - 4) < 0.5, angle
assert abs(img.width - 700) < 15 and abs(img.height - 1000) < 15, img.size
assert deskew(Image.fromarray(page))[1] == 0.0                                            # level page untouched


# open passport (two pages) on a shaded scanner lid -> the data page only, with background around it
from hajj_photo_tuner import PASSPORT_MARGIN, data_page, mrz_rows, straighten_document
def two_page_scan(mrz_on_lower=True):
    rng = np.random.default_rng(0)
    scan = np.tile(np.linspace(200, 225, 1400, dtype=np.uint8)[None, :, None], (2000, 1, 3))  # shaded lid
    for top in (150, 1000):                                                                    # two pages, 50px gap
        scan[top:top + 800, 200:1200] = np.kron(rng.integers(150, 255, (80, 100, 3), dtype=np.uint8),
                                                np.ones((10, 10, 1), np.uint8))   # print-like blocks
    y = 1700 if mrz_on_lower else 850                                                          # machine-readable lines
    for row in (y, y + 50):
        for x in range(250, 1150, 20):
            scan[row:row + 30, x:x + 12] = 20
    return Image.fromarray(scan)

img, how, inner = straighten_document(two_page_scan())
m = round(PASSPORT_MARGIN * 1000)
assert how == "scan" and abs(img.width - (1000 + 2 * m)) < 40 and abs(img.height - (1650 + 2 * m)) < 40, (how, img.size)
assert abs(inner[0] - m) < 5                                                       # background kept on the sides
dp, found = data_page(img, inner)
gray = lambda im: np.array(im.convert("L"))
assert found and abs(dp.height - (825 + m)) < 60, dp.size                          # lower page + bottom margin
assert mrz_rows(gray(dp)) > 0                                                      # it's the page with the MRZ
dp, found = data_page(*straighten_document(two_page_scan(mrz_on_lower=False))[::2])
assert found and mrz_rows(gray(dp)) > 0 and abs(dp.height - (825 + m)) < 60, dp.size   # upper page chosen
# a single page (no fold) is kept whole
single = Image.fromarray(np.random.default_rng(1).integers(150, 255, (700, 1000, 3), dtype=np.uint8))
assert data_page(single, (0, 0, 1000, 700)) == (single, False)


# personal: a face low in the photo moves down in the frame instead of being zoomed in (face never > ~2/3 of width)
from hajj_photo_tuner import find_face
src = Image.open("images/hajj-personal-photo-1.png").convert("RGB") if Path("images/hajj-personal-photo-1.png").exists() else None
if src is not None:                                   # local check only: needs a real face photo (not in the repo)
    out, _ = crop_face(src)
    x, y, w, h = find_face(out)
    assert w / out.width < 0.68 and (y + h / 2) / out.height <= 0.52, (w / out.width, (y + h / 2) / out.height)

print("all checks passed")
