"""Manual mode: opens PES KitLab (the full kit editor) and keeps the tools it does not have:
Blender painting, fixing new clubs (UniformParameter), installing a PNG, undo, UV test kit."""

from __future__ import annotations

import os
import sys

from PIL import Image
from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from . import VERSION, detect, install, kitlab
from .core import kitreg
from .core.session import APP_DATA_DIR
from .kits import blender_studio, kit21, kitmaker
from .ui import SLOT_LABELS, Loader

ABOUT = (
    "<b>PES KitLab</b> by bacoinz is the manual kit editor. This is a fork whose only changes are English as the "
    "default language and no update check against the original repository.<br><br>"
    f'Original: <a href="{kitlab.UPSTREAM}">{kitlab.UPSTREAM}</a><br>'
    f'Licence: <a href="{kitlab.LICENCE_URL}">PolyForm Noncommercial 1.0.0</a> (no commercial use).<br>'
    f"{kitlab.REQUIRED_NOTICE}"
)


class ManualHub(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"FL / PES 2021 Kit Generator {VERSION} - Manual")
        self.resize(900, 760)
        self.session = None
        self._thread = None
        self.work_dir = os.path.join(APP_DATA_DIR, "work")
        os.makedirs(self.work_dir, exist_ok=True)
        self.work_png = os.path.join(self.work_dir, "kit.png")
        self._watch = 0.0
        self.painted: Image.Image | None = None
        self._kitlab_proc = None

        c = QWidget()
        v = QVBoxLayout(c)
        v.addWidget(QLabel("<h2>Manual: PES KitLab</h2>"))
        self.b_kitlab = QPushButton("OPEN PES KITLAB\nlayers, 3D model, designs, collars, numbers, export to the game")
        self.b_kitlab.setMinimumHeight(86)
        self.b_kitlab.setStyleSheet("QPushButton{background:#1565c0;color:white;font-weight:bold;font-size:15px;border-radius:8px}"
                                    "QPushButton:hover{background:#1976d2}")
        self.b_kitlab.clicked.connect(self.open_kitlab)
        v.addWidget(self.b_kitlab)
        about = QLabel(ABOUT)
        about.setWordWrap(True)
        about.setOpenExternalLinks(True)
        v.addWidget(about)

        g = QGroupBox("Tools PES KitLab does not have")
        gv = QVBoxLayout(g)
        top = QHBoxLayout()
        self.game_cb = QComboBox()
        b = QPushButton("Detect")
        b.clicked.connect(self.detect_games)
        b2 = QPushButton("Browse...")
        b2.clicked.connect(self.browse_game)
        top.addWidget(QLabel("Game:"))
        top.addWidget(self.game_cb, 1)
        top.addWidget(b)
        top.addWidget(b2)
        gv.addLayout(top)
        self.filter = QLineEdit(placeholderText="Find a team (name or id)...")
        self.filter.textChanged.connect(self.fill_teams)
        self.team_list = QListWidget()
        self.slot_cb = QComboBox()
        for k, lbl in SLOT_LABELS:
            self.slot_cb.addItem(lbl, k)
        row = QHBoxLayout()
        row.addWidget(self.team_list, 2)
        col = QVBoxLayout()
        col.addWidget(self.filter)
        col.addWidget(QLabel("Kit slot:"))
        col.addWidget(self.slot_cb)
        col.addStretch(1)
        row.addLayout(col, 1)
        gv.addLayout(row, 1)
        for lbl, tip, fn in (
            ("Paint this club's kit in Blender", "Opens the club's current kit in Blender; 'Save to Kit Generator' in its side panel keeps the PNG.", self.blender_club),
            ("Open a PNG in Blender...", "Any 2048x2048 kit PNG (e.g. 'Export texture .png' from PES KitLab).", self.blender_png),
            ("Install the Blender PNG as this club's kit", "Installs the last PNG saved from Blender in the chosen slot (backed up, can be undone).", self.install_painted),
            ("Fix kits of new clubs", "Registers in UniformParameter.bin every club with Kitserver kits but no entry (PES KitLab does not; "
                                      "without it kits.lua says 'the team is unlicensed').", self.fix_new_clubs),
            ("Undo an install...", "", self.undo_install),
            ("Export UV test kit PNG...", "A labelled kit to check which part lands where in game.", self.uv_test),
            ("Open kits folder", "", self.open_kits_folder),
        ):
            btn = QPushButton(lbl)
            btn.setToolTip(tip)
            btn.clicked.connect(fn)
            gv.addWidget(btn)
        v.addWidget(g, 1)
        self.setCentralWidget(c)
        self.status = self.statusBar()
        self._poll = QTimer(self, interval=1200)
        self._poll.timeout.connect(self._poll_blender)
        self._poll.start()
        QTimer.singleShot(50, self.detect_games)

    # --- PES KitLab ------------------------------------------------------------------------
    def open_kitlab(self):
        try:
            self._kitlab_proc = kitlab.launch()
        except Exception as exc:
            QMessageBox.critical(self, "PES KitLab", str(exc))
            return
        self.status.showMessage("PES KitLab opened. When you close it, clubs it exported are registered for the kit-server automatically.")

    # --- game --------------------------------------------------------------------------------
    def detect_games(self):
        self.game_cb.clear()
        try:
            found = detect.discover_all()
        except Exception as exc:
            found = []
            self.status.showMessage(f"Detection failed: {exc}")
        for kind, game, siders in found:
            sider = str(siders[0]) if siders else ""
            self.game_cb.addItem(f"{kind} — {game}" + ("" if sider else "  (no Sider found)"), (str(game), sider))
        if found:
            self.load_game()

    def browse_game(self):
        d = QFileDialog.getExistingDirectory(self, "Game folder (with Data\\ and SiderAddons\\)")
        if d:
            siders = detect.sider_candidates(d)
            self.game_cb.insertItem(0, f"{detect.game_kind(d)} — {d}", (d, str(siders[0]) if siders else ""))
            self.game_cb.setCurrentIndex(0)
            self.load_game()

    def load_game(self):
        data = self.game_cb.currentData()
        if not data or (self._thread and self._thread.isRunning()):
            return
        self.status.showMessage(f"Reading teams and kits from {data[0]} ...")
        self._thread = QThread(self)
        self._loader = Loader(*data)
        self._loader.moveToThread(self._thread)
        self._thread.started.connect(self._loader.run)
        self._loader.done.connect(self._loaded)
        self._loader.done.connect(self._thread.quit)
        self._thread.start()

    def _loaded(self, session, err):
        if session is None:
            QMessageBox.critical(self, "Load", f"Could not read the game:\n{err}")
            return
        self.session = session
        self.fill_teams()
        self.status.showMessage(f"{len(session.db.teams)} teams loaded.")

    def fill_teams(self):
        self.team_list.clear()
        if self.session:
            q = self.filter.text().strip().lower()
            for tid, name in self.session.teams():
                if q and q not in name.lower() and q not in str(tid):
                    continue
                it = QListWidgetItem(f"{name}  ({tid})")
                it.setData(Qt.UserRole, tid)
                self.team_list.addItem(it)

    def team(self):
        it = self.team_list.currentItem()
        if not it or not self.session:
            return None, ""
        tid = int(it.data(Qt.UserRole))
        t = self.session.db.teams.get(tid)
        return tid, (t.name if t else f"team_{tid}")

    # --- Blender -----------------------------------------------------------------------------
    def _launch_blender(self, img: Image.Image):
        exe = detect.blender() or blender_studio.find_blender()
        if not exe:
            QMessageBox.warning(self, "Blender", "Blender 4.x / 5.x was not found. Install it from blender.org and try again.")
            return
        img.convert("RGBA").resize((2048, 2048), Image.LANCZOS).save(self.work_png, "PNG")
        self._watch = os.path.getmtime(self.work_png)
        self.painted = None
        blender_studio.launch(str(exe), self.work_png, self.work_dir)
        self.status.showMessage("Blender opened. Paint, then press 'Save to Kit Generator' in its side panel.")

    def blender_club(self):
        tid, _n = self.team()
        if tid is None:
            QMessageBox.information(self, "Blender", "Pick a club first.")
            return
        slot = self.slot_cb.currentData()
        alt = {"p1": ("p1", "1st"), "p2": ("p2", "2nd"), "p3": ("p3", "3rd"), "p4": ("p4", "4th"),
               "g1": ("g1", "gk1st"), "g2": ("g2", "gk2nd")}[slot]
        try:
            chosen = next((e for e in self.session.kits.list_kits(tid) if e.slot.lower() in alt), None)
            img = self.session.kits.load_image(chosen) if chosen else None
        except Exception as exc:
            QMessageBox.warning(self, "Kit", f"Could not read the kit: {exc}")
            return
        if img is None:
            QMessageBox.information(self, "Kit", f"This club has no {slot} kit yet. Use 'Open a PNG in Blender' or the UV test kit.")
            return
        self._launch_blender(img)

    def blender_png(self):
        p, _ = QFileDialog.getOpenFileName(self, "Kit texture", "", "Images (*.png *.jpg *.webp)")
        if p:
            self._launch_blender(Image.open(p))

    def _poll_blender(self):
        if self._kitlab_proc is not None and self._kitlab_proc.poll() is not None:
            self._kitlab_proc = None
            self._after_kitlab()
        if not self._watch or not os.path.isfile(self.work_png):
            return
        try:
            mt = os.path.getmtime(self.work_png)
        except OSError:
            return
        if mt > self._watch + 0.1:
            self._watch = mt
            try:
                self.painted = Image.open(self.work_png).convert("RGBA")
                self.painted.load()
            except OSError:
                return
            self.status.showMessage("Got the kit painted in Blender. Install it here, or import the PNG in PES KitLab (Import external file).")

    def install_painted(self):
        tid, name = self.team()
        if tid is None or self.painted is None:
            QMessageBox.information(self, "Install", "Pick a club and save a kit from Blender first.")
            return
        if not self.session.sider_dir:
            QMessageBox.warning(self, "Install", "No SiderAddons folder found for this game.")
            return
        slot = self.slot_cb.currentData()
        if QMessageBox.question(self, "Install kit", f"Install the Blender kit as {slot} of {name} ({tid})?\n\n"
                                "Every file it changes is backed up first; 'Undo an install...' puts everything back.") != QMessageBox.Yes:
            return
        try:
            install.install_kit(self.session, tid, name, slot, self.painted, dict(kitmaker.DEFAULT_CONFIG), {})
        except Exception as exc:
            QMessageBox.critical(self, "Install", f"Nothing was changed.\n\n{exc}")
            return
        QMessageBox.information(self, "Installed", f"Installed {slot} of {name}. Restart the game to see it.")

    def _after_kitlab(self):
        """PES KitLab does not register new clubs in UniformParameter.bin (kits.lua then says 'unlicensed'): do it now."""
        if not self.session or not self.session.sider_dir:
            return
        try:
            self.session.kits.refresh_sider_map()
            fixed = kitreg.repair_all(self.session)
        except Exception as exc:
            self.status.showMessage(f"PES KitLab closed. Could not register new clubs: {exc}")
            return
        self.status.showMessage(f"PES KitLab closed. Registered {len(fixed)} new club(s) for the kit-server: {', '.join(map(str, fixed))}."
                                if fixed else "PES KitLab closed. Nothing to register.")

    # --- other tools ---------------------------------------------------------------------------
    def fix_new_clubs(self):
        if not self.session or not self.session.sider_dir:
            QMessageBox.information(self, "Fix kits", "Load a game with SiderAddons first.")
            return
        try:
            fixed = kitreg.repair_all(self.session)
        except Exception as exc:
            QMessageBox.critical(self, "Fix kits", str(exc))
            return
        QMessageBox.information(self, "Fix kits", f"Registered {len(fixed)} club(s): {', '.join(map(str, fixed))}" if fixed
                                else "Every club with Kitserver kits is already registered.")

    def undo_install(self):
        items = install.history()
        if not items:
            QMessageBox.information(self, "Undo", "There is nothing to undo.")
            return
        labels = [f"{m.get('time', m['stamp'])}  —  {m.get('label', '')}  {m.get('slot', '')}" for m in items]
        choice, ok = QInputDialog.getItem(self, "Undo an install", "Restore the files as they were before:", labels, 0, False)
        if not ok:
            return
        i = labels.index(choice)
        newer = items[:i]
        if newer and QMessageBox.question(self, "Undo", f"{len(newer)} newer install(s) will be undone too. Continue?") != QMessageBox.Yes:
            return
        try:
            for m in newer + [items[i]]:
                install.undo(m)
        except Exception as exc:
            QMessageBox.critical(self, "Undo", str(exc))
            return
        if self.session:
            self.session.kits.refresh_sider_map()
        QMessageBox.information(self, "Undo", "Files restored.")

    def uv_test(self):
        p, _ = QFileDialog.getSaveFileName(self, "Export UV test kit", "uv_test_kit.png", "PNG (*.png)")
        if p:
            kit21.uv_test_kit().save(p, "PNG")
            self.status.showMessage(f"Exported {p}")

    def open_kits_folder(self):
        if not self.session or not self.session.sider_dir:
            return
        d = os.path.join(self.session.sider_dir, "content", "kits")
        if sys.platform == "win32":
            os.startfile(d)  # type: ignore[attr-defined]
        else:
            import subprocess
            subprocess.Popen(["xdg-open", d])
