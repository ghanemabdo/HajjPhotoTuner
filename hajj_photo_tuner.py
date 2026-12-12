#!/usr/bin/env python3
"""Prepare passport and personal photos for the hajj.nusuk.sa portal. Runs fully offline.

Reads  ./images/*passport*.{jpg,jpeg,png} and ./images/*personal*.{jpg,jpeg,png}
Writes ./images/upload/<same name>: personal photos keep their format, passports are saved as JPG
(photos that already meet the rules are copied unchanged)
"""
import io
import shutil
import sys
from pathlib import Path

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Missing libraries. Activate the environment first (see README):\n"
             "  Mac:     source .venv/bin/activate\n"
             "  Windows: .venv\\Scripts\\activate")

HERE = Path(__file__).resolve().parent
IN_DIR = HERE / "images"
OUT_DIR = IN_DIR / "upload"
# Portal requirements (see README "Portal requirements"). Update here if the portal changes them.
MAX_BYTES = 1024 * 1024                      # both photos: up to 1 MB
PERSONAL_SIZE = (480, 640)                   # personal: exactly width x height
PASSPORT_W = (400, 1200)                     # passport: min/max width
PASSPORT_H = (400, 2000)                     # passport: min/max height
PASSPORT_MARGIN = 0.03                       # background kept around the data page (share of its width):
                                             # the portal must see the page's edges, or it reports "cut off"


def load(path):
    """Open, apply phone rotation (EXIF), flatten transparency onto white.
    Returns (image, metadata) where metadata keeps the original EXIF (dates, camera) and colour profile."""
    raw = Image.open(path)
    img = ImageOps.exif_transpose(raw)  # must run before the orientation flag is touched below
    exif = raw.getexif()
    rotated = exif.get(0x0112, 1) not in (0, 1)
    exif[0x0112] = 1                  # orientation: pixels are now upright, so reset the flag
    meta = {"exif": exif.tobytes(), "icc_profile": raw.info.get("icc_profile"), "rotated": rotated}
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.split()[-1])
        return bg, meta
    return img.convert("RGB"), meta


def save_under_1mb(img, out_path, meta=None, min_size=None):
    """Save in the format of out_path's extension, under 1 MB, keeping the original EXIF/colour profile.
    JPEG: lowers quality until it fits. PNG is lossless, so it shrinks the image instead (never below min_size).
    Returns (bytes, description, saved image)."""
    extra = {k: v for k, v in (meta or {}).items() if k in ("exif", "icc_profile") and v}
    if out_path.suffix.lower() != ".png":
        for q in range(95, 30, -5):
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=q, optimize=True, **extra)
            if buf.tell() <= MAX_BYTES:
                out_path.write_bytes(buf.getvalue())
                return buf.tell(), f"JPEG quality {q}", img
        raise RuntimeError("could not compress under 1 MB")
    w, h = img.size
    min_w, min_h = min_size or (1, 1)
    scale = 1.0
    while round(w * scale) >= min_w and round(h * scale) >= min_h:
        im = img if scale == 1.0 else img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True, **extra)
        if buf.tell() <= MAX_BYTES:
            out_path.write_bytes(buf.getvalue())
            return buf.tell(), "PNG" if scale == 1.0 else f"PNG, shrunk to {scale:.0%} to fit 1 MB", im
        scale *= 0.9
    raise RuntimeError("PNG too large for 1 MB even at the minimum size; use a JPG instead")


def fit_passport_size(w, h):
    """Scale so width and height fall inside PASSPORT_W / PASSPORT_H."""
    s = min(1.0, PASSPORT_W[1] / w, PASSPORT_H[1] / h)
    s = max(s, PASSPORT_W[0] / w, PASSPORT_H[0] / h)
    return max(1, round(w * s)), max(1, round(h * s))


def order_corners(pts):
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], dtype="float32")


def content_box(small):
    """Plain background (flatbed scan): a rotated box around ALL the passport's content, every page included.
    Returns 4 corner points, or None if the background isn't plain."""
    # Texture, not colour: the passport is covered in print/patterns, a scanner lid is smooth
    # (but often shaded grey, sometimes darker than the page, so colour alone is unreliable).
    H, W = small.shape[:2]
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    tex = cv2.blur(cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)).astype(float), (9, 9))
    b = max(2, int(min(H, W) * 0.01))
    ring = np.concatenate([tex[:b].ravel(), tex[-b:].ravel(), tex[:, :b].ravel(), tex[:, -b:].ravel()])
    if np.median(ring) > 3:                    # textured edges: busy background, or passport fills the photo
        return None
    mask = (tex > 6).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))    # drop dust specks
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))   # join page areas
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 0.02 * H * W]   # every page is big
    if not keep:
        return None
    ys, xs = np.where(np.isin(labels, keep))
    rect = cv2.minAreaRect(np.column_stack([xs, ys]).astype(np.float32))
    if rect[1][0] * rect[1][1] > 0.98 * H * W:   # passport already fills the photo: nothing to crop
        return None
    return cv2.boxPoints(rect)


def outline_quad(small):
    """Busy background (photo on a table): the largest clean 4-corner outline, or None."""
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_RGB2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 50, 150), np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area = small.shape[0] * small.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        # ponytail: only trusts a clean 4-corner outline covering 30-98% of the photo; otherwise leaves photo as-is
        if len(approx) == 4 and 0.30 * area < cv2.contourArea(approx) < 0.98 * area:
            return approx.reshape(4, 2).astype(np.float32)
    return None


def straighten_document(img):
    """Find the whole passport (all pages) and flatten it: fixes tilt/skew, keeps a margin of background.
    Returns (image, how, inner) where inner = (left, top, right, bottom) of the passport inside the image;
    how is None if nothing was found (image unchanged)."""
    a = np.array(img)
    scale = min(1.0, 1000 / max(a.shape[:2]))
    small = cv2.resize(a, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else a
    quad, how = content_box(small), "scan"
    if quad is None:
        quad, how = outline_quad(small), "outline"
    if quad is None:
        return img, None, (0, 0, img.width, img.height)
    tl, tr, br, bl = pts = order_corners(quad / scale)
    w = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    h = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    m = int(PASSPORT_MARGIN * w)
    dst = np.array([[m, m], [m + w - 1, m], [m + w - 1, m + h - 1], [m, m + h - 1]], dtype="float32")
    M = cv2.getPerspectiveTransform(pts, dst)
    out = cv2.warpPerspective(a, M, (w + 2 * m, h + 2 * m), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(out), how, (m, m, m + w, m + h)


def deskew(img):
    """Rotate a slightly tilted scan so the page's long straight lines (edges, page fold) are level,
    then crop to the document. Returns (image, angle in degrees).
    The canvas grows so no corner of the document is cut off."""
    a = np.array(img)
    gray = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    lines = cv2.HoughLinesP(cv2.Canny(gray, 50, 150), 1, np.pi / 1800, 200,
                            minLineLength=img.width // 3, maxLineGap=10)
    if lines is None:
        return img, 0.0
    angles = [np.degrees(np.arctan2(y2 - y1, x2 - x1)) for x1, y1, x2, y2 in lines[:, 0]]
    angles = [x for x in angles if abs(x) < 10]           # near-horizontal lines only
    angle = float(np.median(angles)) if angles else 0.0
    if abs(angle) < 0.3:                                   # already level
        return img, 0.0
    H, W = gray.shape
    M = cv2.getRotationMatrix2D((W / 2, H / 2), angle, 1.0)
    cos, sin = abs(M[0, 0]), abs(M[0, 1])
    nW, nH = int(H * sin + W * cos), int(H * cos + W * sin)
    M[0, 2] += nW / 2 - W / 2
    M[1, 2] += nH / 2 - H / 2
    # fill the new corners with the scan's background colour (median of its outer ring), not smeared edges
    ring = np.concatenate([a[:2].reshape(-1, 3), a[-2:].reshape(-1, 3), a[:, :2].reshape(-1, 3), a[:, -2:].reshape(-1, 3)])
    bg = np.median(ring, axis=0)
    out = cv2.warpAffine(a, M, (nW, nH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT,
                         borderValue=tuple(float(c) for c in bg))
    # crop to the document: rows/columns where a good share of pixels differ from the background
    differs = (np.abs(out.astype(int) - bg).max(axis=2) > 25)
    rows, cols = np.where(differs.mean(axis=1) > 0.5)[0], np.where(differs.mean(axis=0) > 0.5)[0]
    if len(rows) and len(cols):
        out = out[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    return Image.fromarray(out), angle


def mrz_rows(gray):
    """Rows that look like machine-readable lines: dark text spanning most of the page width."""
    dark = gray < 110
    count = 0
    for row in dark:
        cols = np.flatnonzero(row)
        if len(cols) > 0.1 * len(row) and cols[-1] - cols[0] > 0.7 * len(row):
            count += 1
    return count


def data_page(img, inner):
    """Crop an open passport (two pages) down to the data page, keeping the margin around it.
    The fold is the most uniform row band in the middle; the data page is the one with the
    machine-readable lines at its bottom. Returns (image, found)."""
    l, t, r, b = inner
    a = np.array(img.crop(inner))
    scale = min(1.0, 1000 / max(a.shape[:2]))
    small = cv2.resize(a, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else a
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    H = gray.shape[0]
    std = np.convolve(gray.std(axis=1), np.ones(5) / 5, mode="same")
    lo, hi = int(H * 0.35), int(H * 0.65)
    fold = lo + int(np.argmin(std[lo:hi]))
    # ponytail: fold = clearly uniform band in the middle 30%; a single-page photo has none and is kept whole
    if std[fold] > 0.35 * np.median(std):
        return img, False
    upper, lower = gray[:fold], gray[fold:]
    use_upper = mrz_rows(upper[-len(upper) // 4:]) > mrz_rows(lower[-len(lower) // 4:])
    fold_y = t + round(fold / scale)
    m = l                                               # margin width on the sides = the margin we kept
    box = (0, max(0, t - m), img.width, fold_y) if use_upper else (0, fold_y, img.width, min(img.height, b + m))
    return img.crop(box), True


def find_face(img):
    """Largest face as (x, y, w, h), or None."""
    gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
    return max(faces, key=lambda f: f[2] * f[3]) if len(faces) else None


def face_is_centred(img):
    f = find_face(img)
    return f is not None and abs((f[0] + f[2] / 2) / img.width - 0.5) < 0.05


def trim_bottom_strip(img):
    """Remove a white/light strip along the bottom edge (scanner/print border) so the chest touches the edge.
    Rows are trimmed from the bottom up while they're clearly whiter than the chest rows just above."""
    a = np.array(img).astype(int)
    H = a.shape[0]
    white = (a.min(axis=2) > 235).mean(axis=1)              # fraction of near-white pixels per row
    ref = np.median(white[int(H * 0.93):int(H * 0.96)])      # the chest area just above the bottom edge
    cut = 0
    # ponytail: capped at 3% of the height so a white shirt/ihram is never mistaken for a border
    while cut < H * 0.03 and white[H - 1 - cut] > ref + 0.05:
        cut += 1
    return img.crop((0, 0, img.width, H - cut)) if cut else img


def crop_face(img):
    """Crop a 3:4 portrait centred on the largest face. Returns (image, found_face)."""
    a = np.array(img)
    face = find_face(img)
    W, H = img.size
    if face is None:
        ch = min(H, W * 4 / 3)
        cw = ch * 3 / 4
        box = tuple(round(v) for v in ((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        return img.crop(box).resize(PERSONAL_SIZE, Image.LANCZOS), False

    x, y, fw, fh = face
    cx, cy = x + fw / 2, y + fh / 2
    top_ratio = 0.42                     # face centre sits a bit above the middle
    # Photo height is 2.0-2.6x the face box (head ≈ 50-65% of the photo, like ICAO passport photos).
    # Within that, take the biggest crop that fits inside the photo: less zoom = sharper, closer to original.
    fits = min(2 * min(cx, W - cx) * 4 / 3, cy / top_ratio)      # biggest crop with no padding left/right/top
    ch = max(fh * 2.0, min(fh * 2.6, fits))
    # Never reach below the photo: the chest touches the bottom edge. If the face sits low in the photo,
    # move it lower in the frame (up to the middle) rather than zooming in until the face fills the frame.
    if ch > (H - cy) / (1 - top_ratio):
        top_ratio = min(0.5, 1 - (H - cy) / ch)
        ch = min(ch, (H - cy) / (1 - top_ratio))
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
    if kind == "passport" and img.width < 1000:
        warns.append(f"low resolution ({img.width}x{img.height}); scan/photograph the data page so it is "
                     f"at least {PASSPORT_W[1]} px wide (scanner: 300 dpi or more)")
    glare = (gray >= 250).mean()
    if kind == "passport" and glare > 0.02:
        warns.append(f"possible glare ({glare:.0%} of pixels pure white); tilt away from light")
    if kind == "personal" and (np.array(img) == 255).all(axis=2).mean() > 0.2:
        warns.append("background looks digitally replaced (perfectly white, no camera noise); the portal wants "
                     "original, unedited photos - take a real photo in front of a white wall")
    if kind == "personal":
        a = np.array(img).astype(int)[: int(img.height * 0.6)]  # skip the bottom: shoulders/clothes
        border = np.concatenate([a[:40, :].reshape(-1, 3), a[:, :30].reshape(-1, 3), a[:, -30:].reshape(-1, 3)])
        if border.mean() < 200 or border.std() > 25:
            warns.append("background is not plain white; stand in front of a white wall")
    return warns


def process(path):
    name = path.name.lower()
    kind = "passport" if "passport" in name else "personal"
    img, meta = load(path)
    notes = []
    # A photo that already meets every rule is copied byte-for-byte: re-saving only loses quality,
    # and the portal wants original, unedited photos.
    ok_file = path.stat().st_size <= MAX_BYTES and not meta["rotated"]
    if kind == "passport":
        img, straightened, inner = straighten_document(img)
        if straightened:
            notes.append(f"found the passport and levelled it ({straightened}), kept a background margin")
        else:
            img, angle = deskew(img)
            inner = (0, 0, img.width, img.height)
            if angle:
                notes.append(f"rotated {angle:+.1f}° to level the page")
                straightened = True
        img, split = data_page(img, inner)
        if split:
            notes.append("kept only the data page (the page with the machine-readable lines)")
            straightened = True
        unchanged = (ok_file and not straightened
                     and PASSPORT_W[0] <= img.width <= PASSPORT_W[1] and PASSPORT_H[0] <= img.height <= PASSPORT_H[1])
        if not unchanged:
            img = img.resize(fit_passport_size(*img.size), Image.LANCZOS)
    else:
        trimmed = trim_bottom_strip(img)
        if trimmed.size != img.size:
            notes.append(f"removed {img.height - trimmed.height} px white strip at the bottom")
        unchanged = ok_file and img.size == PERSONAL_SIZE and trimmed.size == img.size and face_is_centred(img)
        img = trimmed
        if not unchanged:
            img, found = crop_face(img)
            notes.append("cropped around face" if found else "NO FACE FOUND - centre-cropped; check result")
    print(f"\n[{kind.upper()}] {path.name}", end=" ")
    if unchanged:
        out = OUT_DIR / path.name
        shutil.copy2(path, out)        # copy2 keeps the file dates too
        print(f"-> upload/{out.name}\n  {img.width}x{img.height} px, {out.stat().st_size / 1024:.0f} KB"
              " - already meets the rules, copied unchanged")
    else:
        # passports: always JPG - a PNG would have to shrink to fit 1 MB, and the portal rejects low resolution
        out = OUT_DIR / (path.stem + ".jpg" if kind == "passport" else path.name)
        if out.suffix.lower() != path.suffix.lower() and any(path.with_suffix(e).exists() for e in (".jpg", ".jpeg", ".JPG")):
            out = OUT_DIR / f"{path.stem}-from-png.jpg"   # don't overwrite the output of x.jpg next to x.png
        min_size = (PASSPORT_W[0], PASSPORT_H[0]) if kind == "passport" else PERSONAL_SIZE
        size, how, img = save_under_1mb(img, out, meta, min_size)
        shutil.copystat(path, out)     # keep the original file dates
        print(f"-> upload/{out.name}\n  {img.width}x{img.height} px, {size / 1024:.0f} KB ({how})")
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
