"""PES KitLab (Kit Generator edition): the bundled manual editor.

PES KitLab is by bacoinz (https://github.com/bacoinz/PES-KitLab, PolyForm Noncommercial 1.0.0). The copy in
``kitlab/`` is a fork whose only code changes are the English default language and no update check against the
upstream repo. The compiled exe is bundled in this program and copied to %APPDATA%\\FLKitGenerator\\kitlab on first
use, so its data (KitCreatorData next to the exe) survives between runs.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys

from .core.session import APP_DATA_DIR

EXE_NAME = "pes-kit-creator.exe"
INSTALL_DIR = os.path.join(APP_DATA_DIR, "kitlab")
UPSTREAM = "https://github.com/bacoinz/PES-KitLab"
LICENCE_URL = "https://polyformproject.org/licenses/noncommercial/1.0.0"
REQUIRED_NOTICE = f"Required Notice: Copyright 2026 bacoinz ({UPSTREAM})"


def bundled_exe() -> str | None:
    """The exe inside this program (PyInstaller) or FL_KITGEN_KITLAB for development."""
    for p in (os.environ.get("FL_KITGEN_KITLAB", ""),
              os.path.join(getattr(sys, "_MEIPASS", ""), "kitlab", EXE_NAME) if getattr(sys, "_MEIPASS", "") else "",
              os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kitlab", "src-tauri", "target", "release", EXE_NAME)):
        if p and os.path.isfile(p):
            return p
    return None


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_installed(install_dir: str = INSTALL_DIR) -> str:
    """Copy the bundled exe to ``install_dir`` when it is new or changed; seed English settings once."""
    src = bundled_exe()
    if not src:
        raise FileNotFoundError("PES KitLab is not bundled in this build (set FL_KITGEN_KITLAB to its exe).")
    os.makedirs(install_dir, exist_ok=True)
    dst = os.path.join(install_dir, "PES-KitLab.exe")
    stamp = dst + ".sha256"
    digest = _sha(src)
    known = ""
    if os.path.isfile(stamp):
        with open(stamp, encoding="ascii") as fh:
            known = fh.read().strip()
    if not (os.path.isfile(dst) and known == digest):
        shutil.copyfile(src, dst)
        with open(stamp, "w", encoding="ascii") as fh:
            fh.write(digest)
    data = os.path.join(install_dir, "KitCreatorData")
    os.makedirs(data, exist_ok=True)
    settings = os.path.join(data, "settings.json")
    if not os.path.isfile(settings):          # English by default; the language selector is in its Settings
        with open(settings, "w", encoding="utf-8") as fh:
            json.dump({"lang": "en"}, fh)
    return dst


def set_game_root(game_root: str, install_dir: str = INSTALL_DIR) -> None:
    """PES KitLab keeps its own ``gameRoot`` in KitCreatorData\\settings.json and opens whatever it was last
    pointed at (Football Life, for someone who used it there). Point it at the game selected here."""
    if not game_root:
        return
    settings = os.path.join(install_dir, "KitCreatorData", "settings.json")
    try:
        with open(settings, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    if data.get("gameRoot") != game_root:
        data["gameRoot"] = game_root
        os.makedirs(os.path.dirname(settings), exist_ok=True)
        with open(settings, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)


def launch(install_dir: str = INSTALL_DIR, game_root: str = "") -> subprocess.Popen:
    exe = ensure_installed(install_dir)
    set_game_root(game_root, install_dir)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "QT_"))}
    return subprocess.Popen([exe], cwd=os.path.dirname(exe), env=env)


def saved_for_team(tid: int, install_dir: str = INSTALL_DIR) -> list[str]:
    """Paths of the work PES KitLab has saved for a club (its draft and exported versions)."""
    data = os.path.join(install_dir, "KitCreatorData")
    out = [os.path.join(data, "drafts", f"{tid}.json"), os.path.join(data, "drafts", f"{tid}.meta.json"),
           os.path.join(data, "teams", str(tid))]
    return [p for p in out if os.path.exists(p)]


def shelve_team(tid: int, install_dir: str = INSTALL_DIR) -> str | None:
    """Move PES KitLab's saved work for a club aside (nothing is deleted) so that it opens the kit that is
    installed in the kit-server instead of its own older copy. Returns the backup folder."""
    found = saved_for_team(tid, install_dir)
    if not found:
        return None
    import time
    data = os.path.join(install_dir, "KitCreatorData")
    dest = os.path.join(data, "_replaced", f"{tid}-{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(dest, exist_ok=True)
    for p in found:
        rel = os.path.relpath(p, data)
        target = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.move(p, target)
    return dest
