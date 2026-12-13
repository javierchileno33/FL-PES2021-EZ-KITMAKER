"""Install a kit into Sider Kitserver (SiderAddons\\content\\kits\\FLOTPE\\<tid>_<name>\\<slot>) with full undo.

Every install is a transaction: the files it can touch are copied to
%APPDATA%\\FLKitGenerator\\history\\<stamp>\\ first, and "Undo" puts them back and deletes
the files the install created (map.txt, sider.ini, UniformParameter.bin, UniColor.bin, textures...).
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import unicodedata

from PIL import Image

from .core import ftex, kitreg, uniparam
from . import ftexgame, originals
from .core.session import HISTORY_DIR, SIBLING_ROOTS, ensure_root_listed
from .kits import kitmaker
from .numbers import CONFIG_KEYS

SLOTS = ("p1", "p2", "p3", "p4", "g1", "g2")
MAP_TAG = "# FL Kit Generator"


def safe_name(name: str, tid: int) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_") or f"team_{tid}"


def team_folder(sider_dir: str, tid: int, name: str) -> tuple[str, str]:
    """(relative path for map.txt, absolute folder). ASCII only: LuaJIT reads map.txt as ANSI (doc 04)."""
    rel = os.path.join("FLOTPE", f"{tid}_{safe_name(name, tid)}")
    return rel, os.path.join(sider_dir, "content", "kits", rel)


def is_new_club(tid: int) -> bool:
    """Clubs created with FL Mod Studio / OTPE / MEGA (ids 65536..81919, looked up as <num>_ACL_)."""
    return uniparam.kit_key(tid)[1].endswith("_ACL_")


# --- transaction / undo ---------------------------------------------------------------------

def _all_files(folder: str) -> list[str]:
    out = []
    if os.path.isdir(folder):
        for r, _, fs in os.walk(folder):
            out += [os.path.join(r, f) for f in fs]
    return out


class Transaction:
    def __init__(self, label: str, files: list[str], dirs: list[str], prefixed: list[tuple[str, str]], history_dir: str = HISTORY_DIR):
        self.label = label
        self.stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.root = os.path.join(history_dir, self.stamp)
        self.files = [os.path.abspath(f) for f in files]
        self.dirs = [os.path.abspath(d) for d in dirs]
        self.prefixed = [(os.path.abspath(d), p.lower()) for d, p in prefixed]
        self.saved: dict[str, str] = {}

    def _watched(self) -> set[str]:
        out = {f for f in self.files if os.path.isfile(f)}
        for d in self.dirs:
            out.update(_all_files(d))
        for d, pre in self.prefixed:
            if os.path.isdir(d):
                out.update(os.path.join(d, f) for f in os.listdir(d) if f.lower().startswith(pre))
        return {os.path.abspath(p) for p in out}

    def begin(self) -> None:
        os.makedirs(os.path.join(self.root, "files"), exist_ok=True)
        self.before = self._watched()
        for i, p in enumerate(sorted(self.before)):
            dst = os.path.join(self.root, "files", f"{i:05d}_{os.path.basename(p)}")
            shutil.copy2(p, dst)
            self.saved[p] = dst

    def commit(self, extra: dict | None = None) -> str:
        after = self._watched()
        manifest = {
            "label": self.label,
            "stamp": self.stamp,
            "time": datetime.datetime.now().isoformat(timespec="seconds"),
            "saved": self.saved,
            "created": sorted(after - self.before),
            "dirs": self.dirs,
        }
        manifest.update(extra or {})
        with open(os.path.join(self.root, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2)
        return self.root

    def rollback(self) -> None:
        """Undo a transaction that failed half-way (nothing was committed)."""
        _restore(self.saved, sorted(self._watched() - self.before), self.dirs)
        shutil.rmtree(self.root, ignore_errors=True)


def _restore(saved: dict[str, str], created: list[str], dirs: list[str]) -> None:
    for p in created:
        if p not in saved and os.path.isfile(p):
            os.remove(p)
    for p, src in saved.items():
        os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copy2(src, p)
    for d in sorted(dirs, key=len, reverse=True):
        for r, _, _ in sorted(os.walk(d), key=lambda t: len(t[0]), reverse=True) if os.path.isdir(d) else []:
            try:
                os.rmdir(r)
            except OSError:
                pass


def history(history_dir: str = HISTORY_DIR) -> list[dict]:
    """Installs that can be undone, newest first."""
    out = []
    if not os.path.isdir(history_dir):
        return out
    for name in sorted(os.listdir(history_dir), reverse=True):
        mf = os.path.join(history_dir, name, "manifest.json")
        if os.path.isfile(mf):
            try:
                with open(mf, encoding="utf-8") as fh:
                    m = json.load(fh)
                m["dir"] = os.path.join(history_dir, name)
                out.append(m)
            except (OSError, ValueError):
                pass
    return out


def undo(entry: dict) -> None:
    _restore(entry.get("saved", {}), entry.get("created", []), entry.get("dirs", []))
    shutil.rmtree(entry["dir"], ignore_errors=True)


# --- install --------------------------------------------------------------------------------

def _update_map(kits_root: str, tid: int, rel: str) -> None:
    path = os.path.join(kits_root, "map.txt")
    lines: list[str] = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            lines = fh.readlines()
    out, ours = [], False
    for line in lines:
        s = line.strip()
        if s and not s.startswith(("#", ";")):
            first = s.split(",", 1)[0].strip()
            if first.isdigit() and int(first) == tid:
                if rel.lower() in s.lower():
                    ours = True
                    out.append(line)
                else:
                    out.append("# [FL Kit Generator replaced] " + line)
                continue
        out.append(line)
    if out and not out[-1].endswith("\n"):
        out[-1] += "\n"  # FL's map.txt ends in "# end of map" without a newline (doc 09, section 6)
    if not ours:
        out.append(f'{tid}, "{rel}"   {MAP_TAG}\n')
    os.makedirs(kits_root, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(out)


def _write_order(team_dir: str) -> None:
    subs = [d for d in os.listdir(team_dir) if os.path.isdir(os.path.join(team_dir, d)) and d.lower() in SLOTS]
    for fname, pre in (("order.ini", "p"), ("gk_order.ini", "g")):
        items = sorted(d for d in subs if d.lower().startswith(pre))
        if items:
            with open(os.path.join(team_dir, fname), "w", encoding="ascii") as fh:
                fh.write("\n".join(items) + "\n")


def plan(session, tid: int, team_name: str) -> Transaction:
    sider = session.sider_dir
    kits_root = os.path.join(sider, "content", "kits")
    rel, team_dir = team_folder(sider, tid, team_name)
    parent = os.path.dirname(os.path.normpath(session.output_livecpk_dir))
    num, _ = uniparam.kit_key(tid)
    files = [os.path.join(kits_root, "map.txt"), os.path.join(sider, "sider.ini")]
    for root in SIBLING_ROOTS:
        for inner in (uniparam.UNIPARAM_PATH, uniparam.UNICOLOR_PATH):
            files.append(os.path.join(parent, root, *inner.split("/")))
    out = session.output_livecpk_dir
    dirs = [team_dir,
            os.path.join(out, *f"{uniparam.TEAM_UNI_DIR}{num}".split("/")),
            os.path.join(out, *f"{uniparam.TEAM_UNI_DIR}{tid}".split("/"))]
    tex_dir = os.path.join(out, *kitreg.TEX_DIR_PARTS)
    prefixed = [(tex_dir, f"u{tid:05d}"[:8])]
    return Transaction(f"{tid} {team_name}", files, dirs, prefixed)


def install_kit(
    session,
    tid: int,
    team_name: str,
    slot: str,
    kit_img: Image.Image,
    cfg: dict[str, str],
    number_textures: dict[str, bytes] | None = None,
    register: bool | None = None,
) -> dict:
    """Install one kit slot. Returns {'team_dir', 'history', 'registered', 'files'}."""
    if not session.sider_dir:
        raise ValueError("SiderAddons folder not found for this game.")
    slot = slot.lower()
    if slot not in SLOTS:
        raise ValueError(f"Unknown slot {slot}")
    kits_root = os.path.join(session.sider_dir, "content", "kits")
    rel, team_dir = team_folder(session.sider_dir, tid, team_name)

    tx = plan(session, tid, team_name)
    tx.begin()
    try:
        # Keep the club's other kits: copy them from the folder map.txt points to today.
        session.kits.refresh_sider_map()
        current = session.kits.sider_map.get(tid)
        if current and os.path.normcase(os.path.abspath(current)) != os.path.normcase(os.path.abspath(team_dir)):
            for sub in os.listdir(current):
                src = os.path.join(current, sub)
                dst = os.path.join(team_dir, sub)
                if os.path.isdir(src) and sub.lower() in SLOTS and sub.lower() != slot and not os.path.exists(dst):
                    shutil.copytree(src, dst)

        # Original clubs keep their kits inside the game files: bring those too, or the new one takes their place.
        originals.export_game_kits(session, tid, team_dir, slot[0], slot, cfg)

        slot_dir = os.path.join(team_dir, slot)
        if os.path.isdir(slot_dir):
            shutil.rmtree(slot_dir)
        os.makedirs(slot_dir)
        stem = f"u{tid}{slot}"
        rgba = kit_img.convert("RGBA")
        if rgba.size != (2048, 2048):
            rgba = rgba.resize((2048, 2048), Image.LANCZOS)
        with open(os.path.join(slot_dir, f"{stem}.ftex"), "wb") as fh:
            fh.write(ftexgame.encode_ftex(rgba))
        cfg = dict(cfg)
        for suf, key in CONFIG_KEYS.items():
            cfg.pop(key, None)
            data = (number_textures or {}).get(suf)
            if data:
                with open(os.path.join(slot_dir, f"{stem}{suf}.ftex"), "wb") as fh:
                    fh.write(data)
                cfg[key] = f"{stem}{suf}"
        # Names and numbers only show when the slot has its own font textures and config keys: if none were
        # chosen, borrow the ones of the club's other slots (p1 first), as every working kit has them.
        for suf, key in CONFIG_KEYS.items():
            if key in cfg:
                continue
            for sub in ("p1", "p2", "p3", "p4"):
                dsub = os.path.join(team_dir, sub)
                if sub == slot or not os.path.isdir(dsub):
                    continue
                dn = next((f for f in os.listdir(dsub) if f.lower().endswith(suf + ".ftex")), None)
                if dn:
                    new = f"{stem}{suf}"
                    shutil.copyfile(os.path.join(dsub, dn), os.path.join(slot_dir, new + ".ftex"))
                    cfg[key] = new
                    break
        kitmaker.write_config(os.path.join(slot_dir, "config.txt"), cfg, stem)
        _write_order(team_dir)
        _update_map(kits_root, tid, rel)
        session.kits.refresh_sider_map()

        if register is None:
            register = is_new_club(tid) or not kitreg.is_registered(session, tid)
        written = []
        if register:
            # Without an entry in UniformParameter.bin kits.lua calls the club "unlicensed" (doc 09).
            written = kitreg.write_club_kits(session, tid, kitreg.read_sider_slots(team_dir))
            ensure_root_listed(session.sider_dir, session.output_livecpk_dir)
        else:
            written = originals.register_extra_kits(session, tid, team_dir)  # e.g. a 4th kit
    except Exception:
        tx.rollback()
        raise
    hist = tx.commit({"team_id": tid, "slot": slot})
    return {"team_dir": team_dir, "history": hist, "registered": bool(register or written), "files": written}


def install_fonts(session, tid: int, team_name: str, slot: str, textures: dict[str, bytes]) -> dict:
    """Replace the name/number font textures of an existing Kitserver slot (kit and other config untouched).

    ``textures`` = {suffix: ftex bytes} with suffixes among _back, _chest, _leg, _name. File names already
    written in the slot's config.txt are reused; new keys are added. Undoable like any install."""
    slot = slot.lower()
    if slot not in SLOTS:
        raise ValueError(f"Unknown slot {slot}")
    session.kits.refresh_sider_map()
    team_dir = session.kits.sider_map.get(tid)
    slot_dir = os.path.join(team_dir, slot) if team_dir else ""
    cfg_path = os.path.join(slot_dir, "config.txt")
    if not slot_dir or not os.path.isfile(cfg_path):
        raise ValueError("This club has no Kitserver kit in that slot yet. Install a kit first (Full auto) and then inject the font.")
    tx = Transaction(f"{tid} {team_name} (fonts)", [], [slot_dir], [])
    tx.begin()
    try:
        with open(cfg_path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        stem = f"u{tid}{slot}"
        written = []
        for suf, key in CONFIG_KEYS.items():
            data = textures.get(suf)
            if not data:
                continue
            fname = None
            for ln in lines:
                s = ln.split(";", 1)[0].strip()
                if s.lower().startswith(key.lower() + "="):
                    fname = s.split("=", 1)[1].strip() or None
            fname = fname or f"{stem}{suf}"
            with open(os.path.join(slot_dir, fname + ".ftex"), "wb") as fh:
                fh.write(data)
            written.append(fname + ".ftex")
            for i, ln in enumerate(lines):
                if ln.split(";", 1)[0].strip().lower().startswith(key.lower() + "="):
                    lines[i] = f"{key}={fname}"
                    break
            else:
                lines.append(f"{key}={fname}")
        with open(cfg_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except Exception:
        tx.rollback()
        raise
    return {"history": tx.commit({"team_id": tid, "slot": slot}), "files": written, "slot_dir": slot_dir}
