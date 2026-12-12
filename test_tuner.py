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
    size, _ = save_under_1mb(noise, out)
    assert size <= MAX_BYTES and out.stat().st_size == size

# personal photo is always exactly PERSONAL_SIZE, whatever the input shape
for shape in [(3000, 4000), (4000, 3000), (500, 500)]:
    img, _ = crop_face(Image.new("RGB", shape, "white"))
    assert img.size == PERSONAL_SIZE, img.size

# the face cascade ships with opencv (offline) - fails if a future opencv drops it, like 5.x did
import cv2
assert not cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml").empty()

print("all checks passed")
