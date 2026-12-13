"""Font injector: draw a kit's number and name font textures (_back, _leg, _chest, _name) from any TrueType/OpenType font.

Atlas layout (measured on kits of two different clubs with different typefaces; doc 16 of
FL-PES-2021-CONOCIMIENTO):

* numbers (_back / _chest / _leg): 2048x256, ten glyphs 0-9 in one row, each centred near x = 80, 242, 421, 620,
  821, 1020, 1220, 1428, 1620, 1820 (about 200 px apart), tall glyphs filling the row height (y 5..252), up to ~145 px wide.
* names (_name): 1024x256, two rows of 128 px: A..N, then O..Z and "." (27 glyphs, no accents), caps about 86 px tall on a
  baseline near y=108 (+128 in the second row), up to ~72 px wide, centres below.
The glyphs are drawn white (or the chosen fill) with an optional outline; the game does not tint them.
"""

from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import ftexgame
from .core import ftex

DIGITS = "0123456789"
LETTERS_1 = "ABCDEFGHIJKLMN"
LETTERS_2 = "OPQRSTUVWXYZ."
DIGIT_CX = [80, 242, 421, 620, 821, 1020, 1220, 1428, 1620, 1820]
NAME_CX_1 = [42, 125, 200, 278, 354, 418, 487, 563, 619, 670, 743, 811, 890, 976]
NAME_CX_2 = [43, 123, 205, 289, 362, 440, 516, 596, 688, 776, 855, 937, 992]
NUM_SIZE = (2048, 256)
NAME_SIZE = (1024, 256)
DIGIT_MAX_W = 150
NAME_MAX_W = 72
DIGIT_TOP, DIGIT_BOTTOM = 5, 251
NAME_CAP_H, NAME_BASE = 86, 108
SS = 4  # supersampling for clean edges

FONT_EXT = (".ttf", ".otf", ".ttc")


def font_dirs() -> list[str]:
    dirs: list[str] = []
    if sys.platform == "win32":
        dirs.append(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
        local = os.environ.get("LOCALAPPDATA")
        if local:
            dirs.append(os.path.join(local, "Microsoft", "Windows", "Fonts"))
    else:
        dirs += ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"),
                 os.path.expanduser("~/.local/share/fonts"), "/Library/Fonts", "/System/Library/Fonts"]
    return dirs


def installed_fonts() -> dict[str, str]:
    """{display name: file path} of the fonts found in the system font folders (one entry per family+style)."""
    out: dict[str, str] = {}
    for d in font_dirs():
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().endswith(FONT_EXT):
                    p = os.path.join(root, f)
                    try:
                        fam, style = ImageFont.truetype(p, 20).getname()
                    except Exception:
                        continue
                    name = fam if not style or style.lower() == "regular" else f"{fam} {style}"
                    out.setdefault(name, p)
    return dict(sorted(out.items(), key=lambda kv: kv[0].lower()))


class _Set:
    """One typeface scaled for one atlas kind: tiles share a scale and a baseline."""

    def __init__(self, font_path, ref, target_h, max_w, fill, outline, outline_px):
        self.font = ImageFont.truetype(font_path, 400)
        l, t, r, b = self.font.getbbox(ref, anchor="ls")
        self.scale = target_h / max(b - t, 1)
        self.max_w, self.fill, self.outline = max_w, tuple(fill[:3]), tuple(outline[:3])
        self.stroke = int(round(outline_px / self.scale)) if outline_px else 0

    def tile(self, ch: str) -> tuple[Image.Image, int]:
        """(RGBA tile, y offset of its top above the baseline, negative = above). Wider glyphs are squeezed."""
        f = self.font
        kw = {"stroke_width": self.stroke, "stroke_fill": self.outline + (255,)} if self.stroke else {}
        l, t, r, b = f.getbbox(ch, anchor="ls", stroke_width=self.stroke)
        big = Image.new("RGBA", (max(r - l, 1), max(b - t, 1)), self.outline + (0,))
        ImageDraw.Draw(big).text((-l, -t), ch, font=f, fill=self.fill + (255,), anchor="ls", **kw)
        w = max(1, int(round(big.width * self.scale)))
        h = max(1, int(round(big.height * self.scale)))
        w = min(w, self.max_w)
        # premultiplied resize keeps the outline colour from bleeding into transparent pixels
        arr = np.asarray(big, np.float32)
        al = arr[..., 3:4] / 255.0
        pm = Image.fromarray(np.dstack([arr[..., :3] * al, arr[..., 3:4]]).astype(np.uint8), "RGBA")
        pm = pm.resize((w, h), Image.LANCZOS)
        p = np.asarray(pm, np.float32)
        a = np.clip(p[..., 3:4], 1, 255)
        rgb = np.where(p[..., 3:4] > 0, p[..., :3] * 255.0 / a, 0)
        out = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), p[..., 3:4]]).astype(np.uint8), "RGBA")
        return out, int(round(t * self.scale))


def _numbers(font_path, fill, outline, outline_px) -> _Set:
    return _Set(font_path, "0", DIGIT_BOTTOM - DIGIT_TOP, DIGIT_MAX_W, fill, outline, outline_px)


def _names(font_path, fill, outline, outline_px) -> _Set:
    return _Set(font_path, "H", NAME_CAP_H, NAME_MAX_W, fill, outline, outline_px)


def number_image(font_path: str, fill=(227, 227, 227), outline=(0, 0, 0), outline_px: int = 0) -> Image.Image:
    st = _numbers(font_path, fill, outline, outline_px)
    img = Image.new("RGBA", NUM_SIZE, (0, 0, 0, 0))
    for ch, cx in zip(DIGITS, DIGIT_CX):
        tile, top = st.tile(ch)
        img.alpha_composite(tile, (max(int(round(cx - tile.width / 2)), 0), max(DIGIT_BOTTOM + top, 0)))
    return img


def name_image(font_path: str, fill=(227, 227, 227), outline=(0, 0, 0), outline_px: int = 0) -> Image.Image:
    st = _names(font_path, fill, outline, outline_px)
    img = Image.new("RGBA", NAME_SIZE, (0, 0, 0, 0))
    for chars, cxs, y0 in ((LETTERS_1, NAME_CX_1, 0), (LETTERS_2, NAME_CX_2, 128)):
        for ch, cx in zip(chars, cxs):
            tile, top = st.tile(ch)
            img.alpha_composite(tile, (max(int(round(cx - tile.width / 2)), 0), max(y0 + NAME_BASE + top, 0)))
    return img


def build_textures(font_path: str, kinds=("_back", "_leg", "_name"), fill=(227, 227, 227), outline=(0, 0, 0),
                   outline_px: int = 0) -> dict[str, bytes]:
    """{suffix: ftex bytes} ready for install; ``kinds`` among _back, _leg, _chest, _name."""
    out: dict[str, bytes] = {}
    nums = None
    for suf in kinds:
        if suf == "_name":
            img = name_image(font_path, fill, outline, outline_px)
        else:
            nums = nums or number_image(font_path, fill, outline, outline_px)
            img = nums
        try:
            out[suf] = ftexgame.encode_ftex(img)
        except Exception:
            out[suf] = ftex.from_image(img)
    return out


def sample_preview(font_path: str, fill=(227, 227, 227), outline=(0, 0, 0), outline_px: int = 0,
                   name: str = "JAVIER", number: str = "10") -> Image.Image:
    """The typed name and number laid out with the glyphs the injector would write (spacing approximate)."""
    def line(st: _Set, text: str, base: int, gap: int, height: int) -> Image.Image:
        tiles = [(st.tile(ch) if ch != " " else None) for ch in text]
        w = sum((t[0].width + gap if t else 3 * gap) for t in tiles) + gap
        im = Image.new("RGBA", (max(w, 10), height), (0, 0, 0, 0))
        x = gap
        for t in tiles:
            if t:
                im.alpha_composite(t[0], (x, max(base + t[1], 0)))
                x += t[0].width + gap
            else:
                x += 3 * gap
        return im

    nm = line(_names(font_path, fill, outline, outline_px), name.upper(), NAME_BASE, 6, 128)
    nb = line(_numbers(font_path, fill, outline, outline_px), number, DIGIT_BOTTOM, 16, 256)
    W = max(nm.width, nb.width) + 40
    out = Image.new("RGBA", (W, 128 + 256 + 30), (60, 60, 66, 255))
    out.alpha_composite(nm, ((W - nm.width) // 2, 5))
    out.alpha_composite(nb, ((W - nb.width) // 2, 135))
    return out
