"""Kit Generator session: one detected Football Life / PES 2021 install (game files, teams, kits).

Shared core modules (kitreg, kits, ...) only use ``output_livecpk_dir``, ``game_files``, ``db``
and ``kits`` of a session (doc 10 of FL-PES-2021-CONOCIMIENTO).
"""

from __future__ import annotations

import os

from .gamefiles import GameFiles, parse_sider_roots
from .kits import KitsManager
from .pesdb import PesDatabase

APP_DATA_DIR = os.path.join(
    os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config"),
    "FLKitGenerator",
)
CACHE_DIR = os.path.join(APP_DATA_DIR, "cache")
BACKUP_DIR = os.path.join(APP_DATA_DIR, "backups")
HISTORY_DIR = os.path.join(APP_DATA_DIR, "history")
# Same livecpk folder FL: OTPE / Misc. Editor uses; kitreg keeps PES21EditorAIo's copy identical.
LIVECPK_ROOT_NAME = "FLOTPE"
SIBLING_ROOTS = ("FLOTPE", "PES21EditorAIo")


def pick_output_root(sider_dir: str) -> str:
    """livecpk folder to write kit definitions to: the first of FLOTPE / PES21EditorAIo listed in
    sider.ini (so our UniformParameter.bin is the one Sider reads), else FLOTPE."""
    for root in parse_sider_roots(sider_dir):
        if os.path.basename(os.path.normpath(root)).lower() in {s.lower() for s in SIBLING_ROOTS}:
            return root
    return os.path.join(sider_dir, "livecpk", LIVECPK_ROOT_NAME)


def ensure_root_listed(sider_dir: str, root: str) -> bool:
    """Make sure ``cpk.root`` for ``root`` is active in sider.ini. Never reorders existing roots
    (MEGA EDITOR wants PES21EditorAIo first, doc 05 point 14). Returns True if sider.ini changed."""
    ini = os.path.join(sider_dir, "sider.ini")
    if not os.path.isfile(ini):
        return False
    norm = os.path.normcase(os.path.abspath(root))
    if any(os.path.normcase(os.path.abspath(r)) == norm for r in parse_sider_roots(sider_dir)):
        return False
    name = os.path.basename(os.path.normpath(root))
    line = f'cpk.root = ".\\livecpk\\{name}"\n'
    with open(ini, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    at = next((i for i, s in enumerate(lines) if s.strip().lower().startswith("cpk.root")), None)
    if at is None:
        at = next((i + 1 for i, s in enumerate(lines) if s.strip().lower().startswith("livecpk.enabled")), len(lines))
    if at == len(lines) and lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    lines.insert(at, line)
    with open(ini, "w", encoding="utf-8") as fh:
        fh.writelines(lines)
    return True


class KitSession:
    def __init__(self, game_dir: str, sider_dir: str = "", cache_dir: str | None = CACHE_DIR):
        self.game_dir = game_dir
        if not sider_dir and os.path.isdir(os.path.join(game_dir, "SiderAddons")):
            sider_dir = os.path.join(game_dir, "SiderAddons")
        self.sider_dir = sider_dir
        self.output_livecpk_dir = pick_output_root(sider_dir) if sider_dir else ""
        toc = os.path.join(cache_dir, "toc") if cache_dir else None
        self.game_files = GameFiles(game_dir, sider_dir, cache_dir=toc)
        self.db = PesDatabase(self.game_files)
        self.kits = KitsManager(self.game_files, sider_dir=sider_dir, output_livecpk_dir=self.output_livecpk_dir)

    def teams(self):
        """[(team_id, name)] sorted by name."""
        return sorted(((t.team_id, t.name) for t in self.db.teams.values()), key=lambda x: (x[1].lower(), x[0]))

    def crest(self, team_id: int):
        from PIL import Image
        import io
        data = self.game_files.read_crest(team_id)
        if not data:
            return None
        try:
            return Image.open(io.BytesIO(data)).convert("RGBA")
        except Exception:
            return None
