"""FTEX writer for kits the game loads reliably (same layout as PES KitLab's export).

The shared core encoder (core/ftex.py) writes a single uncompressed mip (v2.04, format 0); the game's
kit loader crashed (c0000005 in msvcrt) when such a texture was picked in the kit menu.  Kitserver
kits that work are v2.03, block-compressed, with a full mip chain, so this writes DXT5 with all mips
and the header bytes copied from a kit the game loads fine (as KitLab does)."""

from __future__ import annotations

import io
import struct
import zlib

from PIL import Image

_PRE = bytes([0x85, 0xEB, 0x01, 0x40, 0, 0, 0, 0, 0, 0, 0x01, 0x00, 0x01, 0x02, 0x11, 0x00,
              0, 0, 0, 0, 0, 0, 0, 0, 0x03, 0, 0, 0])
_HEADER = _PRE + bytes(60 - len(_PRE))
FMT_DXT5 = 4
_CH = 0x4000


def _dxt5(img: Image.Image) -> bytes:
    b = io.BytesIO()
    img.save(b, "DDS", pixel_format="DXT5")
    return b.getvalue()[128:]


def _premul_down(img: Image.Image) -> Image.Image:
    w, h = img.size
    return img.resize((max(w // 2, 1), max(h // 2, 1)), Image.BOX)


def _pack(data: bytes) -> tuple[bytes, int]:
    parts = [data[i:i + _CH] for i in range(0, len(data), _CH)]
    comp = []
    for p in parts:
        c = zlib.compress(p, 9)
        comp.append(p if len(c) >= len(p) else c)
    table = bytearray(8 * len(parts))
    off = len(table)
    for k, (c, p) in enumerate(zip(comp, parts)):
        struct.pack_into("<HHI", table, 8 * k, len(c) & 0xFFFF, len(p) & 0xFFFF, off)
        off += len(c)
    return bytes(table) + b"".join(comp), len(parts)


def encode_ftex(img: Image.Image) -> bytes:
    """RGBA image (multiple-of-4 sides) -> FTEX v2.03-style, DXT5, mips down to 4x4-ish like KitLab."""
    img = img.convert("RGBA")
    w, h = img.size
    n = max(int(min(w, h).bit_length() - 1) - 1, 1)
    levels, cur = [], img
    for _ in range(n):
        levels.append(_dxt5(cur))
        if cur.size[0] > 4 and cur.size[1] > 4:
            cur = _premul_down(cur)
    packed = [_pack(m) for m in levels]
    hdr = bytearray(0x40 + 16 * len(levels))
    hdr[:4] = b"FTEX"
    hdr[4:64] = _HEADER
    struct.pack_into("<HHHH", hdr, 8, FMT_DXT5, w, h, 1)
    hdr[0x10] = len(levels)
    off = len(hdr)
    for l, ((blob, chunks), m) in enumerate(zip(packed, levels)):
        struct.pack_into("<IIIBBH", hdr, 0x40 + 16 * l, off, len(m), len(blob), l, 0, chunks)
        off += len(blob)
    return bytes(hdr) + b"".join(b for b, _ in packed)


def needs_upgrade(data: bytes) -> bool:
    """True for textures written by the old core encoder: v2.04, format 0 (uncompressed), single mip."""
    return (len(data) > 0x11 and data[:4] == b"FTEX" and struct.unpack_from("<f", data, 4)[0] > 2.035
            and struct.unpack_from("<H", data, 8)[0] == 0 and data[0x10] == 1)


def upgrade_folder(folder: str) -> list[str]:
    """Re-encode (in place, only when needed) the old-format FTEX files of a Kitserver kit folder
    (slot sub-folders p1..p4, g1, g2). Returns the paths rewritten."""
    import os
    from .core import ftex
    done = []
    if not folder or not os.path.isdir(folder):
        return done
    for sub in os.listdir(folder):
        sp = os.path.join(folder, sub)
        if not os.path.isdir(sp):
            continue
        for fn in os.listdir(sp):
            path = os.path.join(sp, fn)
            if not fn.lower().endswith(".ftex"):
                continue
            try:
                with open(path, "rb") as fh:
                    data = fh.read()
                if not needs_upgrade(data):
                    continue
                new = encode_ftex(ftex.to_image(data))
                with open(path, "wb") as fh:
                    fh.write(new)
                done.append(path)
            except Exception:
                continue
    return done
