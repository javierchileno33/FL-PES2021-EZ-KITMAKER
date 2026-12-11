"""Original (licensed) clubs: keep the game's kits and register the extra ones.

Their kits live inside the game files, and the kit-server replaces ALL of a club's player (or goalkeeper)
kits with the folders it finds. Adding only a 4th kit therefore needs two things, or it takes the place of
an original one (or does not show at all):

* copies of the game's own kits in the club's kit-server folder, and
* a definition of the new kit in UniformParameter.bin / UniColor.bin (the game ignores kits it has none for).
"""

from __future__ import annotations

import os
import struct

from .core import kitreg, uniparam
from .core.session import ensure_root_listed
from .kits import kitmaker

TEX = "/".join(kitreg.TEX_DIR_PARTS)
FONT_KEYS = ("BackNumbersFile", "ChestNumbersFile", "LegNumbersFile", "NameFontFile")


def _allow_fifth_and_more() -> None:
    """The game builds kit names up to "9th" (FL_2027.exe) and its tables hold 10 kits per club, but the shared
    core only knows up to the 4th: teach it the rest here, without touching the files the other tools share."""
    for n in range(5, 10):
        kind = f"{n}th"
        kitreg.SLOT_TO_KIND.setdefault(f"p{n}", kind)
        uniparam.UC_KIND.setdefault(kind, n - 1)  # 1st = 0 ... 4th = 3, so 5th = 4
        if f"{kind}_realUni" not in uniparam.KIND_ORDER:
            order = list(uniparam.KIND_ORDER)
            order.insert(order.index(f"{n - 1}th_realUni") + 1, f"{kind}_realUni")
            uniparam.KIND_ORDER = type(uniparam.KIND_ORDER)(order)


_allow_fifth_and_more()


def is_original(tid: int) -> bool:
    return not uniparam.kit_key(tid)[1].endswith("_ACL_")


def export_game_kits(session, tid: int, team_dir: str, family: str, skip: str, cfg: dict) -> list[str]:
    """Copy into ``team_dir`` the game's own kits of ``family`` ("p" players, "g" goalkeeper) that have no
    folder yet (except ``skip``). Existing folders are not touched. Returns the slots written."""
    if not is_original(tid):
        return []
    try:
        entries = kitreg.load_uniparam(session).team_entries(tid)
    except (FileNotFoundError, ValueError):
        return []
    done: list[str] = []
    for slot, kind in kitreg.SLOT_TO_KIND.items():
        blob = entries.get(f"{kind}_realUni")
        dst = os.path.join(team_dir, slot)
        if blob is None or not slot.startswith(family) or slot == skip or os.path.isdir(dst):
            continue
        names = [blob[40 + 16 * i:56 + 16 * i].split(b"\0")[0].decode("ascii", "ignore") for i in range(5)]
        tex = {}
        for n in names + [names[0] + "_srm"]:
            data = session.game_files.read(f"{TEX}/{n}.ftex") if n and n != "_srm" else None
            if data:
                tex[n] = data
        if names[0] not in tex:
            continue
        os.makedirs(dst)
        for n, data in tex.items():
            with open(os.path.join(dst, f"{n}.ftex"), "wb") as fh:
                fh.write(data)
        slot_cfg = {k: v for k, v in cfg.items() if k not in FONT_KEYS}
        slot_cfg.update((key, n) for key, n in zip(FONT_KEYS, names[1:]) if n in tex)
        kitmaker.write_config(os.path.join(dst, "config.txt"), slot_cfg, names[0])
        done.append(slot)
    return done


def add_kind(uc: uniparam.UniColor, tid: int, kind: str, c1, c2) -> bool:
    """Add one kit to ``tid``'s UniColor record, keeping the existing entries byte for byte
    (player kits go before the goalkeeper's). False if there is no record, it is full or has the kind."""
    rec = uc.recs.get(tid)
    if not rec:
        return False
    n, code = rec[4], uniparam.UC_KIND[kind.replace("_realUni", "")]
    entries = [rec[5 + 8 * i:13 + 8 * i] for i in range(n)]
    have = [e[0] for e in entries]  # low byte only: some of the game's records set the high byte
    if code in have or n >= uniparam.UC_SLOTS:
        return False
    at = next((i for i, k in enumerate(have) if k >= 16), n) if code < 16 else n
    entries.insert(at, struct.pack("<H", code) + bytes(c1) + bytes(c2))
    uc.recs[tid] = rec[:4] + bytes([n + 1]) + b"".join(entries) + rec[5 + 8 * n:-8]
    return True


def remove_kind(uc: uniparam.UniColor, tid: int, kind: str) -> bool:
    """Take one kit out of ``tid``'s UniColor record (the other entries stay byte for byte). False if it was not there."""
    rec = uc.recs.get(tid)
    if not rec:
        return False
    n, code = rec[4], uniparam.UC_KIND[kind.replace("_realUni", "")]
    entries = [rec[5 + 8 * i:13 + 8 * i] for i in range(n)]
    keep = [e for e in entries if e[0] != code]
    if len(keep) == n:
        return False
    uc.recs[tid] = rec[:4] + bytes([len(keep)]) + b"".join(keep) + rec[5 + 8 * n:] + bytes(2) + b"\xff" * 6
    return True


def prune_removed_kits(session, tid: int, team_dir: str) -> list[str]:
    """Undo ``register_extra_kits`` for kits whose folder was deleted (4th and later: the game has none of its own
    for most clubs): their definition, colours and loose textures go, so the kit stops showing in the game.
    A kit is only removed when its loose textures are ours (``u<id>p<n>.ftex`` in the tool's livecpk folder)."""
    if not is_original(tid) or not team_dir or not os.path.isdir(team_dir):
        return []
    try:
        up = kitreg.load_uniparam(session)
    except (FileNotFoundError, ValueError):
        return []
    entries = up.team_entries(tid)
    have = set(kitreg.read_sider_slots(team_dir))
    tex_dir = os.path.join(session.output_livecpk_dir, *kitreg.TEX_DIR_PARTS)
    gone: dict[str, list[str]] = {}
    for slot in ("p4", "p5", "p6", "p7", "p8", "p9"):
        kind = f"{kitreg.SLOT_TO_KIND[slot]}_realUni"
        main = os.path.join(tex_dir, f"u{tid:05d}{slot}.ftex")
        if slot in have or kind not in entries or not os.path.isfile(main):
            continue
        gone[kind] = [os.path.join(tex_dir, f"u{tid:05d}{slot}{s}.ftex") for s in ("", "_b", "_c", "_l", "_n")]
    if not gone:
        return []
    backups = kitreg._backup_root(session)
    written: list[str] = []
    up.set_team(tid, {k: v for k, v in entries.items() if k not in gone})
    written += kitreg._write_everywhere(session, uniparam.UNIPARAM_PATH, up.build(), backups)
    uc = kitreg.load_unicolor(session)
    if uc is not None and any([remove_kind(uc, tid, k) for k in gone]):
        written += kitreg._write_everywhere(session, uniparam.UNICOLOR_PATH, uc.build(), backups)
    for kind, files in gone.items():
        for path in files + [kitreg._out_path(session, uniparam.loose_path(tid, kind))]:
            if os.path.isfile(path):
                os.remove(path)
                written.append(path)
    return written


def register_extra_kits(session, tid: int, team_dir: str) -> list[str]:
    """Define the folder's kits that the game does not know yet, leaving the club's own definitions as
    they are. Returns the files written (empty when there was nothing to add)."""
    if not is_original(tid):
        return []
    try:
        up = kitreg.load_uniparam(session)
    except (FileNotFoundError, ValueError):
        return []
    entries = up.team_entries(tid)
    if not entries:
        return []
    tex_dir = os.path.join(session.output_livecpk_dir, *kitreg.TEX_DIR_PARTS)
    written: list[str] = []
    new: dict[str, bytes] = {}
    for slot, files in kitreg.read_sider_slots(team_dir).items():
        kind = f"{kitreg.SLOT_TO_KIND[slot]}_realUni"
        like = ("GK1st",) if slot.startswith("g") else ("3rd", "1st")
        base = next((entries[f"{k}_realUni"] for k in like if f"{k}_realUni" in entries), None)
        if kind in entries or base is None:
            continue
        parts = {}
        for fn, data in files.items():
            low = fn.lower()
            if not any(x in low for x in ("_srm", "_nrm", "_mask")):
                parts[next((s for s in ("_back", "_chest", "_leg", "_name") if s in low), "")] = data
        if "" not in parts:
            continue
        os.makedirs(tex_dir, exist_ok=True)
        names = []
        for suf, short in (("", ""), ("_back", "_b"), ("_chest", "_c"), ("_leg", "_l"), ("_name", "_n")):
            name = f"u{tid:05d}{slot}{short}"[:15] if suf in parts else ""
            if name:
                path = os.path.join(tex_dir, f"{name}.ftex")
                with open(path, "wb") as fh:
                    fh.write(parts[suf])
                written.append(path)
            names.append(name)
        blob = uniparam.with_textures(base, names)
        colours = kitreg._kit_colours(parts[""])
        new[kind] = uniparam.painted(blob, *colours) if colours else blob
    if not new:
        return []

    backups = kitreg._backup_root(session)
    up.set_team(tid, {**entries, **new})
    written += kitreg._write_everywhere(session, uniparam.UNIPARAM_PATH, up.build(), backups)
    for kind, blob in new.items():
        path = kitreg._out_path(session, uniparam.loose_path(tid, kind))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(blob)
        written.append(path)
    uc = kitreg.load_unicolor(session)
    if uc is not None and any([add_kind(uc, tid, k, *uniparam.colours_of(b)[:2]) for k, b in new.items()]):
        written += kitreg._write_everywhere(session, uniparam.UNICOLOR_PATH, uc.build(), backups)
    ensure_root_listed(session.sider_dir, session.output_livecpk_dir)
    return written


def repair(session) -> list[int]:
    """Fix original clubs whose FLOTPE kit folder lost kits or has an unregistered one (installed by an
    older version, or exported from PES KitLab). Returns the club ids that changed."""
    session.kits.refresh_sider_map()
    kits = os.path.join(session.sider_dir, "content", "kits")
    ours = os.path.normcase(os.path.abspath(os.path.join(kits, "FLOTPE")))
    lab = os.path.normcase(os.path.abspath(os.path.join(kits, "KitCreator")))
    fixed = []
    for tid, folder in sorted(session.kits.sider_map.items()):
        path = os.path.normcase(os.path.abspath(folder))
        if tid not in session.db.teams or not is_original(tid):
            continue
        if path.startswith(lab + os.sep):  # exported by PES KitLab: it has every kit, only the new ones need defining
            if register_extra_kits(session, tid, folder) + prune_removed_kits(session, tid, folder):
                fixed.append(tid)
            continue
        if not path.startswith(ours + os.sep):
            continue
        slots = sorted(kitreg.read_sider_slots(folder))
        copied = []
        for family in ("p", "g"):
            have = [s for s in slots if s.startswith(family)]
            if have:
                cfg = kitmaker.parse_config(os.path.join(folder, have[0], "config.txt"))
                copied += export_game_kits(session, tid, folder, family, "", cfg)
        if copied:
            for fname, family in (("order.ini", "p"), ("gk_order.ini", "g")):
                subs = sorted(s for s in kitreg.read_sider_slots(folder) if s.startswith(family))
                if subs:
                    with open(os.path.join(folder, fname), "w", encoding="ascii") as fh:
                        fh.write("\n".join(subs) + "\n")
        if register_extra_kits(session, tid, folder) or prune_removed_kits(session, tid, folder) or copied:
            fixed.append(tid)
    return fixed
