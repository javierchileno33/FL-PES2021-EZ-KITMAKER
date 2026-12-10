"""Fit jersey photos to the kit UV with landmarks the user marks on a blank shirt and on each photo.

A landmark is a *banner* (rectangle: sponsor stripe, chest band) or a *logo* (pin: maker mark, crest).
Every landmark marked on both the blank shirt (normalised to the UV region) and a photo (normalised to
the photo) gives matching points. From them the photo is scaled/shifted independently in x and y (least
squares; one point only moves it, none = the automatic body crop). Banners are also cut from the photo and
pasted exactly into their rectangle on the shirt.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from .kits import kit21, kitphoto

KINDS = (("rect", "Banner (rectangle)"), ("pin", "Logo (pin)"))
SIDES = (("front", "Front"), ("back", "Back"))
PRESETS = (("Sponsor", "rect", "front"), ("Maker mark", "pin", "front"), ("Crest", "pin", "front"),
           ("Back sponsor", "rect", "back"), ("Back collar logo", "pin", "back"))


@dataclass
class Landmark:
    name: str
    kind: str = "pin"      # "rect" | "pin"
    side: str = "front"    # "front" | "back"

    @property
    def key(self) -> str:
        return f"{self.side}:{self.name}"


def region_size(side: str) -> tuple[int, int]:
    x0, y0, x1, y1 = kit21.REGIONS[side]
    return x1 - x0, y1 - y0


def blank_shirt(side: str) -> Image.Image:
    """Blank shirt guide at the UV region size (neck notch at the top, sleeves implied)."""
    w, h = region_size(side)
    img = Image.new("RGB", (w, h), (246, 246, 246))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w - 1, h - 1), outline=(150, 150, 150), width=3)
    r = int(w * 0.14)
    d.pieslice((w // 2 - r, -r, w // 2 + r, r * (1 if side == "front" else 0.6) + r), 0, 180, fill=(210, 214, 220), outline=(150, 150, 150))
    for f in (0.25, 0.5, 0.75):
        d.line((0, h * f, w, h * f), fill=(225, 225, 225), width=1)
        d.line((w * f, 0, w * f, h), fill=(225, 225, 225), width=1)
    return img


def _points(lm: Landmark, marks) -> list[tuple[float, float]]:
    pts = list(marks or [])
    return pts[:2] if lm.kind == "rect" else pts[:1]


def _fit_axis(src: list[float], dst: list[float], a0: float, b0: float) -> tuple[float, float]:
    """photo coordinate -> region coordinate, dst = a*src + b. Starts from the automatic mapping (a0, b0)."""
    if not src:
        return a0, b0
    s, t = np.array(src, np.float64), np.array(dst, np.float64)
    if len(s) >= 2 and np.ptp(s) > 8:
        a, b = np.polyfit(s, t, 1)
        if 0.4 * a0 <= a <= 2.5 * a0:
            return float(a), float(b)
    return a0, float(np.mean(t - a0 * s))


def fit_side(photo: Image.Image, side: str, landmarks: list[Landmark], tmpl_marks: dict, photo_marks: dict,
             fill=(255, 255, 255)) -> Image.Image:
    """Region-sized RGBA image of ``photo`` placed on the UV of ``side`` using the landmarks."""
    rw, rh = region_size(side)
    rgba = photo.convert("RGBA")
    pw, ph = rgba.size
    sil = kitphoto._silhouette(photo)
    if sil is None:
        bx0, by0, bx1, by1 = int(pw * 0.19), 0, int(pw * 0.81), ph
    else:
        _r, fg, bb = sil
        bx0, bx1 = kitphoto._body_span(fg, bb)
        by0, by1 = bb[1], bb[3]
    ax0, ay0 = rw / (bx1 - bx0), rh / (by1 - by0)
    bx, by = -bx0 * ax0, -by0 * ay0
    sx, dx, sy, dy = [], [], [], []
    rects = []
    for lm in landmarks:
        if lm.side != side:
            continue
        t, p = _points(lm, tmpl_marks.get(lm.key)), _points(lm, photo_marks.get(lm.key))
        if not t or len(t) != len(p):
            continue
        for (tx, ty), (px, py) in zip(t, p):
            sx.append(px * pw); dx.append(tx * rw); sy.append(py * ph); dy.append(ty * rh)
        if lm.kind == "rect" and len(t) == 2:
            rects.append((t, p))
    ax, bx = _fit_axis(sx, dx, ax0, bx)
    ay, by = _fit_axis(sy, dy, ay0, by)
    out = rgba.transform((rw, rh), Image.AFFINE, (1 / ax, 0, -bx / ax, 0, 1 / ay, -by / ay), resample=Image.BICUBIC)
    flat = Image.new("RGBA", (rw, rh), (*fill, 255))
    flat.alpha_composite(out)
    for t, p in rects:   # banners: cut from the photo, pasted exactly in their rectangle
        sx0, sx1 = sorted((p[0][0] * pw, p[1][0] * pw)); sy0, sy1 = sorted((p[0][1] * ph, p[1][1] * ph))
        tx0, tx1 = sorted((t[0][0] * rw, t[1][0] * rw)); ty0, ty1 = sorted((t[0][1] * rh, t[1][1] * rh))
        if sx1 - sx0 < 4 or sy1 - sy0 < 4 or tx1 - tx0 < 4 or ty1 - ty0 < 4:
            continue
        patch = rgba.crop((int(sx0), int(sy0), int(sx1), int(sy1))).resize((int(tx1 - tx0), int(ty1 - ty0)), Image.LANCZOS)
        flat.alpha_composite(patch, (int(tx0), int(ty0)))
    return flat


def generate(photos: list[Image.Image], roles: list[str], landmarks: list[Landmark], tmpl_marks: dict,
             photo_marks: dict[int, dict]) -> Image.Image:
    """Kit texture from the photos. ``roles[i]`` is 'front', 'back' or 'ignore'; the first of each role is used.
    ``tmpl_marks[key]`` and ``photo_marks[i][key]`` hold normalised points for each landmark key."""
    idx = {r: next((i for i, x in enumerate(roles) if x == r), None) for r in ("front", "back")}
    if idx["front"] is None:
        raise ValueError("Mark at least one photo as Front.")
    front = photos[idx["front"]]
    sil = kitphoto._silhouette(front)
    main = kitphoto._colours(sil[0], sil[1])[0] if sil else (255, 255, 255)
    bodies = {}
    for side in ("front", "back"):
        i = idx[side]
        if i is not None:
            bodies[side] = fit_side(photos[i], side, landmarks, tmpl_marks, photo_marks.get(i, {}), fill=main)
    return kitphoto.generate_kit_from_photos([front], front_body=bodies["front"], back_body=bodies.get("back"))
