"""Full auto mode: build a complete kit for a club from its crest colours, with a few style options.

No GUI code here (see autoui.py). The kit texture comes from ``design.render``; the name and number
*typography* are the game's font textures (_name, _back, _chest, _leg, doc 16 of FL-PES-2021-CONOCIMIENTO),
borrowed from any club; their position and size are config.txt values (doc 08).
"""

from __future__ import annotations

import random

from PIL import Image

from . import design, numbers
from .design import KitDesign, hex_rgb, rgb_hex

NAME_SUFFIX = "_name"
NUMBER_SUFFIXES = ("_back", "_chest", "_leg")
INSTALL_ALL_SLOTS = ("p1", "p2", "p3", "g1")


def _dist(a, b) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def crest_colours(crest: Image.Image | None) -> tuple[tuple, tuple]:
    """(main, second) colours of a crest. The second is the most different of the other colours."""
    if crest is None:
        return (200, 30, 35), (255, 255, 255)
    rgba = crest.convert("RGBA").resize((64, 64))
    px = [p[:3] for p in rgba.get_flattened_data() if p[3] > 128] if hasattr(rgba, "get_flattened_data") else [p[:3] for p in rgba.getdata() if p[3] > 128]
    if not px:
        return (200, 30, 35), (255, 255, 255)
    img = Image.new("RGB", (len(px), 1))
    img.putdata(px)
    q = img.quantize(colors=5, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette() or []
    counts = sorted(q.getcolors() or [], reverse=True)
    cols = [tuple(pal[i * 3:i * 3 + 3]) for _, i in counts]
    # Skip near-black / near-white as the *main* colour when something more colourful is there.
    def vivid(c):
        return max(c) - min(c)
    main = next((c for c in cols if vivid(c) > 40), cols[0])
    rest = [c for c in cols if c != main and _dist(c, main) > 90]
    second = rest[0] if rest else ((255, 255, 255) if sum(main) < 380 else (20, 20, 20))
    return main, second  # type: ignore[return-value]


def _darker(c, f=0.45):
    return tuple(int(v * f) for v in c)


def auto_design(slot: str, main, second, pattern: str = "plain") -> KitDesign:
    """A complete design for a slot: p1 home colours, p2 swapped, p3 dark, goalkeepers fixed colours."""
    d = KitDesign()
    if slot == "p2":
        main, second = second, main
    elif slot == "p3":
        main, second = _darker(main, 0.35), main
    elif slot in ("g1", "g2"):
        main, second = ((43, 140, 70), (255, 255, 255)) if slot == "g1" else ((240, 200, 30), (30, 30, 30))
        pattern = "plain"
    d.primary, d.secondary = rgb_hex(main), rgb_hex(second)
    d.pattern = pattern
    d.sleeves_follow = True
    d.cuffs = d.collar = d.secondary
    d.shorts = d.secondary if slot in ("p1", "p3") else d.primary
    d.shorts_trim = d.primary if slot in ("p1", "p3") else d.secondary
    d.socks = d.primary
    return d


def shuffle_pattern(rng: random.Random | None = None) -> str:
    return (rng or random).choice([k for k in design.PATTERN_KEYS if k not in ("plain", "gradient")])


def font_set(session, source) -> dict[str, bytes]:
    """Font textures from ``source``: None = game default (template), else a team id (its home kit)."""
    if source is None:
        return {}
    return numbers.for_team(session, int(source), "p1")


def compose_textures(name_set: dict[str, bytes], number_set: dict[str, bytes],
                     recolour: bool = False, fill=(255, 255, 255), outline=(0, 0, 0)) -> dict[str, bytes]:
    """Name font from one set, number fonts from another; optional recolour of the numbers."""
    out = {s: number_set[s] for s in NUMBER_SUFFIXES if s in number_set}
    if recolour and out:
        out = numbers.recolour_set(out, fill, outline)
    if NAME_SUFFIX in name_set:
        out[NAME_SUFFIX] = name_set[NAME_SUFFIX]
    return out


def schematic(kit: Image.Image, cfg: dict[str, str], fill=(255, 255, 255), name_text: str = "PLAYER", number_text: str = "10") -> Image.Image:
    """Copy of the kit with an *approximate* name / number drawn on the back, to judge placement.
    The real glyphs come from the font textures in game; this only shows where they will sit."""
    from PIL import ImageDraw, ImageFont
    from .kits.kit21 import REGIONS
    img = kit.convert("RGBA").copy()
    x0, y0, x1, y1 = REGIONS["back"]
    w, h = x1 - x0, y1 - y0
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    g = lambda k, dflt: int(str(cfg.get(k, dflt) or dflt))  # noqa: E731
    col = (*fill[:3], 255)
    if str(cfg.get("Name", "0")) == "0":
        ny = 0.07 + 0.30 * g("NameY", 13) / 39.0
        nsz = int(h * (0.025 + 0.05 * g("NameSize", 9) / 20.0))
        f = ImageFont.load_default(size=max(8, nsz))
        d.text((w / 2, h * ny), name_text, font=f, fill=col, anchor="mm")
    by = 0.15 + 0.55 * g("BackNumberY", 19) / 29.0
    bsz = int(h * (0.08 + 0.30 * g("BackNumberSize", 25) / 28.0))
    f = ImageFont.load_default(size=max(12, bsz))
    d.text((w / 2, h * by), number_text, font=f, fill=col, anchor="mm")
    img.alpha_composite(layer.rotate(180), (x0, y0))  # the back is stored upside down
    return img
