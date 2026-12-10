"""Finds Football Life / PES 2021 installs and their Sider folder on every drive.

Same logic as the AI Face Generator (faceapp/runtime.py discover_all / sider_candidates).
"""
import os
import re
import shutil
from pathlib import Path


def _blender_version(path):
    match = re.search(r"Blender (\d+)\.(\d+)", Path(path).parent.name + " " + Path(path).parent.parent.name)
    return (int(match[1]), int(match[2])) if match else (0, 0)


def blender():
    """Installed Blender 4.x/5.x (newest first), or None. Never downloads (download.blender.org answers 403)."""
    env = os.environ.get("FL_KITGEN_BLENDER")
    if env and Path(env).is_file():
        return Path(env)
    found = []
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        found += Path(base, "Blender Foundation").glob("*/blender.exe")
    for lib in (r"C:\Program Files (x86)\Steam", r"C:\SteamLibrary", r"D:\SteamLibrary", r"E:\SteamLibrary"):
        found += Path(lib, "steamapps/common/Blender").glob("blender.exe")
    which = shutil.which("blender")
    if which:
        found.append(Path(which))
    found = [p for p in found if p.is_file() and (_blender_version(p) == (0, 0) or _blender_version(p) >= (4, 0))]
    found.sort(key=_blender_version, reverse=True)
    return found[0] if found else None


GAME_ARCHIVES = ("Data/dt00_x64.cpk", "Data/dt36_g4.cpk")
SEARCH_DIRS = ("", "Games", "Juegos", "Program Files", "Program Files (x86)",
               "Program Files (x86)/Steam/steamapps/common", "SteamLibrary/steamapps/common")


def _children(folder):
    try:
        return [p for p in Path(folder).iterdir() if p.is_dir()]
    except OSError:
        return []


def _exe_name(ini):
    """Return the exe.name declared in a sider.ini, or an empty string."""
    try:
        text = Path(ini).read_bytes().decode("utf-8-sig", errors="replace").replace("\x00", "")
    except OSError:
        return ""
    match = re.search(r'^\s*exe\.name\s*=\s*"?\\?([^"\r\n]+?)"?\s*$', text, re.I | re.M)
    return match[1].strip().lstrip("\\/") if match else ""


def game_kind(game):
    """Football Life or PES 2021, from the executables in the game folder."""
    game = Path(game)
    try:
        names = [p.name.lower() for p in game.iterdir() if p.suffix.lower() == ".exe"]
    except OSError:
        names = []
    if any(n.startswith(("fl_", "fl ", "fl20", "football life")) for n in names) or "football life" in game.name.lower():
        return "Football Life"
    return "PES 2021"


def is_game(folder):
    folder = Path(folder)
    try:
        if not all((folder / a).is_file() for a in GAME_ARCHIVES):
            return False
        return any(p.suffix.lower() == ".exe" for p in folder.iterdir())
    except OSError:
        return False


def sider_candidates(game):
    """sider.ini folders for a game: its root, SiderAddons and other direct subfolders."""
    game = Path(game)
    found = []
    for folder in [game, *_children(game)]:
        if (folder / "sider.ini").is_file() and folder not in found:
            found.append(folder)
    def score(folder):
        exe = _exe_name(folder / "sider.ini")
        matches = bool(exe) and (game / exe).is_file()
        log = folder / "sider.log"
        return (matches, log.stat().st_mtime if log.exists() else 0, folder.name.lower() == "sideraddons")
    found.sort(key=score, reverse=True)
    return found


def _roots():
    bases = []
    if os.name == "nt":
        for c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            drive = Path(f"{c}:/")
            if drive.exists():
                bases.extend(drive / d for d in SEARCH_DIRS)
        home = Path.home()
        bases.extend(home / d for d in ("Desktop", "Downloads", "Documents", "Games"))
    libraries = [b.parent.parent for b in bases if b.as_posix().lower().endswith("steamapps/common")]
    for lib in libraries:
        vdf = lib / "steamapps/libraryfolders.vdf"
        if vdf.exists():
                    bases.extend(Path(p.replace("\\\\", "\\")) / "steamapps/common" for p in re.findall(
                r'"path"\s+"([^"]+)"', vdf.read_text(errors="replace")))
    return bases


def discover_all(bases=None):
    """Every Football Life / PES 2021 installation found, best first.

    Each item is (kind, game, sider folders). Football Life comes first, then the
    installation whose Sider ran most recently."""
    seen, games = set(), []
    for base in (_roots() if bases is None else [Path(b) for b in bases]):
        for folder in [base, *_children(base)]:
            key = str(folder).lower()
            if key in seen:
                continue
            seen.add(key)
            if is_game(folder):
                games.append((game_kind(folder), folder, sider_candidates(folder)))
    def score(item):
        kind, game, siders = item
        log = siders[0] / "sider.log" if siders else None
        return (kind == "Football Life", bool(siders), log.stat().st_mtime if log and log.exists() else 0)
    games.sort(key=score, reverse=True)
    return games


def discover(bases=None):
    found = discover_all(bases)
    if not found:
        return None, []
    _, game, siders = found[0]
    return game, siders
