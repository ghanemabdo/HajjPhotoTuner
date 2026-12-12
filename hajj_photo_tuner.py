"""Prepare passport and personal photos for the hajj.nusuk.sa portal. Runs fully offline.

Reads  ./images/*passport*.{jpg,jpeg,png} and ./images/*personal*.{jpg,jpeg,png}
Writes ./images/upload/<same name>.jpg
"""
import io
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
IN_DIR = HERE / "images"
OUT_DIR = IN_DIR / "upload"
# Portal requirements (see README "Portal requirements"). Update here if the portal changes them.
MAX_BYTES = 1024 * 1024                      # both photos: up to 1 MB
PERSONAL_SIZE = (480, 640)                   # personal: exactly width x height
PASSPORT_W = (400, 1200)                     # passport: min/max width
PASSPORT_H = (400, 2000)                     # passport: min/max height


def load(path):
    """Open, apply phone rotation (EXIF), flatten transparency onto white."""
    img = ImageOps.exif_transpose(Image.open(path))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.split()[-1])
        return bg
    return img.convert("RGB")


def save_under_1mb(img, out_path):
    """Save as JPEG with the highest quality that fits under 1 MB."""
    for q in range(95, 30, -5):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= MAX_BYTES:
            out_path.write_bytes(buf.getvalue())
            return buf.tell(), q
    raise RuntimeError("could not compress under 1 MB")


def fit_passport_size(w, h):
    """Scale so width and height fall inside PASSPORT_W / PASSPORT_H."""
    s = min(1.0, PASSPORT_W[1] / w, PASSPORT_H[1] / h)
    s = max(s, PASSPORT_W[0] / w, PASSPORT_H[0] / h)
    return max(1, round(w * s)), max(1, round(h * s))


def order_corners(pts):
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], dtype="float32")


def straighten_document(img):
    """Find the document's 4 edges and flatten it (fixes tilt/skew, trims table background).
    Returns the original image if no clear document outline is found."""
    a = np.array(img)
    small_scale = 800 / max(a.shape[:2])
    small = cv2.resize(a, None, fx=small_scale, fy=small_scale) if small_scale < 1 else a.copy()
    small_scale = min(small_scale, 1)
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_RGB2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 50, 150), np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area = small.shape[0] * small.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        # ponytail: only trusts a clean 4-corner outline covering 30-98% of the photo; otherwise leaves photo as-is
        if len(approx) == 4 and 0.30 * area < cv2.contourArea(approx) < 0.98 * area:
            tl, tr, br, bl = pts = order_corners(approx.reshape(4, 2) / small_scale)
            w = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
            h = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
            # add a small margin so nothing at the edge gets cut
            m = int(0.02 * max(w, h))
            dst = np.array([[m, m], [w + m, m], [w + m, h + m], [m, h + m]], dtype="float32")
            M = cv2.getPerspectiveTransform(pts, dst)
            out = cv2.warpPerspective(a, M, (w + 2 * m, h + 2 * m), borderMode=cv2.BORDER_REPLICATE)
            return Image.fromarray(out), True
    return img, False


def crop_face(img):
    """Crop a 3:4 portrait centred on the largest face. Returns (image, found_face)."""
    a = np.array(img)
    gray = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
    W, H = img.size
    if not len(faces):
        ch = min(H, W * 4 / 3)
        cw = ch * 3 / 4
        box = tuple(round(v) for v in ((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        return img.crop(box).resize(PERSONAL_SIZE, Image.LANCZOS), False

    x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
    cx, cy = x + fw / 2, y + fh / 2
    top_ratio = 0.42                     # face centre sits a bit above the middle
    # face ≈ 45% of photo height; but never reach below the photo, so the chest touches the bottom edge
    ch = min(fh * 2.2, (H - cy) / (1 - top_ratio))
    cw = ch * 3 / 4
    left, top = round(cx - cw / 2), round(cy - ch * top_ratio)   # face always horizontally centred
    right, bottom = left + round(cw), top + round(ch)
    # if the box pokes past the photo's left/right/top edge, extend the edge pixels outward:
    # white background stays white and shoulders continue naturally (no hard white cut-off)
    pl, pt, pr = max(0, -left), max(0, -top), max(0, right - W)
    a = cv2.copyMakeBorder(a, pt, 0, pl, pr, cv2.BORDER_REPLICATE)
    crop = a[top + pt:bottom + pt, left + pl:right + pl]
    return Image.fromarray(crop).resize(PERSONAL_SIZE, Image.LANCZOS), True


def quality_warnings(img, kind):
    """Checks the portal also does. We only warn: the portal wants unedited photos."""
    gray = np.array(img.convert("L"))
    warns = []
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()
    if sharp < 60:
        warns.append(f"looks blurry (sharpness {sharp:.0f}); retake in focus")
    mean = gray.mean()
    if mean < 70:
        warns.append(f"too dark (brightness {mean:.0f}/255); retake in better light")
    elif mean > 215:
        warns.append(f"too bright (brightness {mean:.0f}/255); avoid direct light/flash")
    glare = (gray >= 250).mean()
    if kind == "passport" and glare > 0.02:
        warns.append(f"possible glare ({glare:.0%} of pixels pure white); tilt away from light")
    if kind == "personal":
        a = np.array(img).astype(int)[: int(img.height * 0.6)]  # skip the bottom: shoulders/clothes
        border = np.concatenate([a[:40, :].reshape(-1, 3), a[:, :30].reshape(-1, 3), a[:, -30:].reshape(-1, 3)])
        if border.mean() < 200 or border.std() > 25:
            warns.append("background is not plain white; stand in front of a white wall")
    return warns


def process(path):
    name = path.name.lower()
    kind = "passport" if "passport" in name else "personal"
    img = load(path)
    notes = []
    if kind == "passport":
        img, straightened = straighten_document(img)
        if straightened:
            notes.append("straightened/cropped to document edges")
        img = img.resize(fit_passport_size(*img.size), Image.LANCZOS)
    else:
        img, found = crop_face(img)
        notes.append("cropped around face" if found else "NO FACE FOUND - centre-cropped; check result")
    # x.jpg and x.png would both become x.jpg, so non-jpg inputs keep their type in the name
    suffix = "" if path.suffix.lower() in (".jpg", ".jpeg") else "_" + path.suffix[1:].lower()
    out = OUT_DIR / f"{path.stem}{suffix}.jpg"
    size, q = save_under_1mb(img, out)
    print(f"\n[{kind.upper()}] {path.name} -> upload/{out.name}")
    print(f"  {img.width}x{img.height} px, {size / 1024:.0f} KB (JPEG quality {q})")
    for n in notes:
        print(f"  - {n}")
    for w in quality_warnings(img, kind):
        print(f"  ! WARNING: {w}")


def main():
    if not IN_DIR.is_dir():
        sys.exit(f"Folder not found: {IN_DIR}\nCreate it and put your photos inside.")
    OUT_DIR.mkdir(exist_ok=True)
    files = [p for p in sorted(IN_DIR.iterdir())
             if p.suffix.lower() in (".jpg", ".jpeg", ".png")
             and ("passport" in p.name.lower() or "personal" in p.name.lower())]
    if not files:
        sys.exit("No photos found. Name them e.g. 'passport.jpg' and 'personal.png' inside the images folder.")
    for p in files:
        try:
            process(p)
        except Exception as e:  # keep going with the other photos
            print(f"\n[ERROR] {p.name}: {e}")
    print(f"\nDone. Upload the files from: {OUT_DIR}")


if __name__ == "__main__":
    main()
