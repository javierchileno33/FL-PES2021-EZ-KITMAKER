"""Number and name font textures of a kit (_back, _chest, _leg, _name).

A kit's numbers are not drawn on the kit texture: the game draws them from four font textures
named in config.txt (BackNumbersFile, ChestNumbersFile, LegNumbersFile, NameFontFile) and in the
realUni definition (+56, +72, +88, +104, doc 04 / doc 09). The Kit Generator borrows them from an
existing kit and can recolour them.
"""

from __future__ import annotations

import os

import numpy as np
from PIL import Image

from .core import ftex, uniparam
from . import ftexgame
from .core.kits import TEX_DIR

SUFFIXES = ("_back", "_chest", "_leg", "_name")
CONFIG_KEYS = {"_back": "BackNumbersFile", "_chest": "ChestNumbersFile", "_leg": "LegNumbersFile", "_name": "NameFontFile"}
SLOT_TO_KIND = {"p1": "1st", "p2": "2nd", "p3": "3rd", "p4": "4th", "g1": "GK1st", "g2": "GK2nd"}


def from_sider_folder(slot_dir: str) -> dict[str, bytes]:
    """{suffix: ftex bytes} from a Kitserver slot folder (uses config.txt names when present)."""
    out: dict[str, bytes] = {}
    if not slot_dir or not os.path.isdir(slot_dir):
        return out
    names = {}
    cfg = os.path.join(slot_dir, "config.txt")
    if os.path.isfile(cfg):
        with open(cfg, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.split(";", 1)[0].split("#", 1)[0].strip()
                if "=" in s:
                    k, v = (x.strip() for x in s.split("=", 1))
                    for suf, key in CONFIG_KEYS.items():
                        if k == key and v:
                            names[suf] = v
    files = {f.lower(): f for f in os.listdir(slot_dir)}
    for suf in SUFFIXES:
        cand = []
        if suf in names:
            cand.append(names[suf].lower() + ".ftex")
        cand += [f for f in files if f.endswith(suf + ".ftex")]
        for c in cand:
            if c in files:
                with open(os.path.join(slot_dir, files[c]), "rb") as fh:
                    out[suf] = fh.read()
                break
    return out


def from_game(session, team_id: int, slot: str) -> dict[str, bytes]:
    """{suffix: ftex bytes} named by the team's realUni definition in the game files."""
    kind = SLOT_TO_KIND.get(slot, "1st")
    num, stem = uniparam.kit_key(team_id)
    blob = session.game_files.read(f"{uniparam.TEAM_UNI_DIR}{num}/{stem}{kind}_realUni.bin")
    if not blob or len(blob) < uniparam.REALUNI_SIZE:
        return {}
    out = {}
    for k, suf in enumerate(SUFFIXES, start=1):
        at = uniparam.NAMES_AT + 16 * k
        name = blob[at:at + 16].split(b"\0", 1)[0].decode("ascii", "ignore").strip()
        if name:
            data = session.game_files.read(f"{TEX_DIR}{name}.ftex")
            if data:
                out[suf] = data
    return out


def for_team(session, team_id: int, slot: str) -> dict[str, bytes]:
    """Kitserver font textures of the team's slot, else the game's."""
    folder = session.kits.sider_map.get(team_id)
    if folder:
        got = from_sider_folder(os.path.join(folder, slot))
        if got:
            return got
    return from_game(session, team_id, slot)


def recolour(img: Image.Image, fill, outline=(0, 0, 0)) -> Image.Image:
    """Recolour a font texture: bright pixels take ``fill``, dark ones ``outline``; alpha is kept.
    Works for the usual white glyphs with a dark outline."""
    arr = np.asarray(img.convert("RGBA"), np.float32)
    lum = (arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114) / 255.0
    f = np.array(fill[:3], np.float32)
    o = np.array(outline[:3], np.float32)
    rgb = o[None, None, :] + (f - o)[None, None, :] * lum[..., None]
    out = np.dstack([np.clip(rgb, 0, 255), arr[..., 3:4]]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def recolour_set(textures: dict[str, bytes], fill, outline=(0, 0, 0)) -> dict[str, bytes]:
    out = {}
    for suf, data in textures.items():
        try:
            img = recolour(ftex.load_any_image(data), fill, outline)
            try:
                out[suf] = ftexgame.encode_ftex(img)
            except Exception:
                out[suf] = ftex.from_image(img)
        except Exception:
            out[suf] = data
    return out


def preview(textures: dict[str, bytes], suffix: str = "_back") -> Image.Image | None:
    data = textures.get(suffix) or next(iter(textures.values()), None)
    if not data:
        return None
    try:
        return ftex.load_any_image(data)
    except Exception:
        return None
