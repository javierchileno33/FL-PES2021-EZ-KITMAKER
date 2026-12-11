"""Full auto window: pick a club, get a finished kit, tweak the typography and placement, install."""

from __future__ import annotations

import os

from PIL import Image
from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QRadioButton,
    QScrollArea, QSpinBox, QSplitter, QVBoxLayout, QWidget,
)

from . import VERSION, auto, design, detect, install, kitlab, numbers, originals
from .core import kitreg
from .kits import kitmaker, kitphoto
from .ui import SLOT_LABELS, add_kofi, ColourButton, Kit3DCanvas, Loader, pil_to_pixmap

SHAPES = ("Straight", "Light curve", "Medium curve", "Extreme curve")


class AutoWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"EZ KITMAKER {VERSION} - Full auto")
        add_kofi(self)
        self.resize(1360, 860)
        self.session = None
        self.kit: Image.Image = design.render(design.KitDesign())
        self.design = design.KitDesign()
        self._current = None
        self.base: Image.Image | None = None   # club's current kit or a photo kit
        self.cfg = dict(kitmaker.DEFAULT_CONFIG)
        self._fonts: dict = {}   # source key -> font set
        self._thread = None
        self._timer = QTimer(self, singleShot=True, interval=200)
        self._timer.timeout.connect(self.rerender)

        central = QWidget()
        root = QVBoxLayout(central)
        root.addLayout(self._top())
        split = QSplitter()
        split.addWidget(self._left())
        split.addWidget(self._centre())
        split.addWidget(self._right())
        split.setSizes([280, 520, 560])
        root.addWidget(split, 1)
        root.addLayout(self._bottom())
        self.setCentralWidget(central)
        self.status = self.statusBar()
        self.canvas.set_kit(self.kit)
        QTimer.singleShot(50, self.detect_games)

    # --- layout -------------------------------------------------------------------------
    def _top(self):
        h = QHBoxLayout()
        self.game_cb = QComboBox()
        self.game_cb.setMinimumWidth(480)
        for lbl, fn in (("Detect", self.detect_games), ("Browse...", self.browse_game), ("Load", self.load_game)):
            b = QPushButton(lbl)
            b.clicked.connect(fn)
            if lbl == "Detect":
                h.addWidget(QLabel("Game:"))
                h.addWidget(self.game_cb, 1)
            h.addWidget(b)
        return h

    def _left(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.filter = QLineEdit(placeholderText="Find a team (name or id)...")
        self.filter.textChanged.connect(self.fill_teams)
        self.team_list = QListWidget()
        self.team_list.currentItemChanged.connect(self.on_team)
        self.slot_cb = QComboBox()
        for k, lbl in SLOT_LABELS:
            self.slot_cb.addItem(lbl, k)
        self.slot_cb.currentIndexChanged.connect(lambda *_: (self.autogen(), self.load_current_kit()))
        self.crest_lbl = QLabel()
        self.crest_lbl.setFixedSize(96, 96)
        self.crest_lbl.setAlignment(Qt.AlignCenter)
        v.addWidget(self.filter)
        v.addWidget(self.team_list, 1)
        row = QHBoxLayout()
        row.addWidget(self.crest_lbl)
        col = QVBoxLayout()
        col.addWidget(QLabel("Kit slot:"))
        col.addWidget(self.slot_cb)
        row.addLayout(col)
        v.addLayout(row)
        return w

    def _centre(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.canvas = Kit3DCanvas()
        v.addWidget(self.canvas, 1)
        row = QHBoxLayout()
        self.rb3d = QRadioButton("3D (drag)")
        self.rb3d.setChecked(True)
        self.rb3d.toggled.connect(lambda: (setattr(self.canvas, "mode_3d", self.rb3d.isChecked()), self.canvas.redraw()))
        row.addWidget(self.rb3d)
        row.addWidget(QRadioButton("2D front/back"))
        for lbl, deg in (("Front", 0.0), ("Back", 180.0)):
            b = QPushButton(lbl)
            b.clicked.connect(lambda _=False, d=deg: (setattr(self.canvas, "yaw", d), self.canvas.redraw()))
            row.addWidget(b)
        self.c_overlay = QCheckBox("Show name/number placement (approximate)")
        self.c_overlay.setChecked(True)
        self.c_overlay.toggled.connect(self.schedule)
        v.addLayout(row)
        self.c_overlay.setChecked(False)
        self.c_overlay.setVisible(False)
        return w

    def _spin(self, lo, hi, key, default, flip=False):
        """``flip``: vertical positions grow downwards in config.txt; the spin box shows them reversed
        so that the up arrow moves the text up."""
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setProperty("flip", (lo + hi) if flip else None)
        s.setValue(self._to_spin(s, int(self.cfg.get(key, default))))
        s.valueChanged.connect(self.schedule)
        return s

    @staticmethod
    def _to_spin(sp, cfg_value):
        k = sp.property("flip")
        return (k - cfg_value) if k is not None else cfg_value

    @staticmethod
    def _from_spin(sp):
        k = sp.property("flip")
        return (k - sp.value()) if k is not None else sp.value()

    @staticmethod
    def _pair(*ws):
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        for x in ws:
            h.addWidget(x)
        return box

    def _font_combo(self):
        cb = QComboBox()
        cb.setEditable(True)
        cb.setInsertPolicy(QComboBox.NoInsert)
        cb.addItem("Game default (template club)", None)
        cb.addItem("This club's current font", "current")
        cb.currentIndexChanged.connect(self.on_font)
        return cb

    def _right(self):
        inner = QWidget()
        v = QVBoxLayout(inner)

        gs = QGroupBox("Look")
        f = QFormLayout(gs)
        self.src_current = QRadioButton("Club's current kit (as in game)")
        self.src_gen = QRadioButton("Generate from crest colours")
        self.src_photo = QRadioButton("From photos")
        self.src_gen.setChecked(True)
        for r in (self.src_current, self.src_gen, self.src_photo):
            r.toggled.connect(self.schedule)
            f.addRow("", r)
        b_photo = QPushButton("Load photos (front, optional back)...")
        b_photo.clicked.connect(self.load_photos)
        f.addRow("", b_photo)
        b_exp = QPushButton("Refine by hand: export kit PNG...")
        b_exp.clicked.connect(self.export_png)
        b_imp = QPushButton("Refine by hand: load the edited PNG as the kit...")
        b_imp.clicked.connect(self.import_png)
        f.addRow("", b_exp)
        f.addRow("", b_imp)
        b_work = QPushButton("Photo workshop (front/back, landmarks)...")
        b_work.clicked.connect(self.photo_workshop)
        f.addRow("", b_work)
        self.pattern_cb = QComboBox()
        for k, lbl in design.PATTERNS:
            self.pattern_cb.addItem(lbl, k)
        self.pattern_cb.currentIndexChanged.connect(self.on_pattern)
        b_shuf = QPushButton("Random pattern")
        b_shuf.clicked.connect(lambda: self.pattern_cb.setCurrentIndex(self.pattern_cb.findData(auto.shuffle_pattern())))
        self.c_primary = ColourButton("#c81e23")
        self.c_second = ColourButton("#ffffff")
        for b in (self.c_primary, self.c_second):
            b.changed.connect(self.on_colour)
        b_crest = QPushButton("Colours from crest")
        b_crest.clicked.connect(self.autogen)
        f.addRow("Pattern:", self._pair(self.pattern_cb, b_shuf))
        f.addRow("Colours:", self._pair(self.c_primary, self.c_second, b_crest))
        self.c_sleeves, self.c_collar, self.c_shorts, self.c_trim, self.c_socks = (ColourButton("#ffffff") for _ in range(5))
        for b in (self.c_sleeves, self.c_collar, self.c_shorts, self.c_trim, self.c_socks):
            b.changed.connect(self.on_part_colour)
        f.addRow("Shirt: sleeves / collar+cuffs:", self._pair(self.c_sleeves, self.c_collar))
        f.addRow("Shorts: colour / trim:", self._pair(self.c_shorts, self.c_trim))
        f.addRow("Socks:", self.c_socks)
        self.c_crest = QCheckBox("Put the club crest on the shirt")
        self.c_crest.setChecked(True)
        self.c_crest.toggled.connect(self.schedule)
        f.addRow("", self.c_crest)
        v.addWidget(gs)

        gn = QGroupBox("Name: typography and position")
        f = QFormLayout(gn)
        self.name_font = self._font_combo()
        self.name_on = QComboBox(); self.name_on.addItems(["On", "Off"])
        self.name_on.currentIndexChanged.connect(self.schedule)
        self.name_y = self._spin(0, 39, "NameY", 13, flip=True)
        self.name_sz = self._spin(0, 20, "NameSize", 9)
        self.name_shape = QComboBox(); self.name_shape.addItems(SHAPES)
        self.name_shape.currentIndexChanged.connect(self.schedule)
        self.name_stretch = self._spin(0, 3, "NameStretch", 1)
        self.name_prev = QLabel("(game default)")
        self.name_prev.setFixedHeight(64)
        self.name_prev.setAlignment(Qt.AlignCenter)
        self.name_prev.setStyleSheet("background:#555;")
        f.addRow("Letters from club:", self.name_font)
        f.addRow("", self.name_prev)
        f.addRow("Name:", self.name_on)
        f.addRow("Position Y / size:", self._pair(self.name_y, self.name_sz))
        f.addRow("Curve / stretch:", self._pair(self.name_shape, self.name_stretch))
        v.addWidget(gn)
        gn.setVisible(False)  # names and numbers are edited in Manual (PES KitLab) only

        gu = QGroupBox("Number: typography and position")
        f = QFormLayout(gu)
        self.num_font = self._font_combo()
        self.num_recolour = QCheckBox("Recolour")
        self.num_fill = ColourButton("#ffffff")
        self.num_outline = ColourButton("#000000")
        self.num_recolour.toggled.connect(self.on_font)
        for b in (self.num_fill, self.num_outline):
            b.changed.connect(self.on_font)
        self.num_prev = QLabel("(game default)")
        self.num_prev.setFixedHeight(90)
        self.num_prev.setAlignment(Qt.AlignCenter)
        self.num_prev.setStyleSheet("background:#555;")
        self.back_y = self._spin(0, 29, "BackNumberY", 19, flip=True)
        self.back_sz = self._spin(0, 28, "BackNumberSize", 25)
        self.back_sp = self._spin(0, 14, "BackNumberSpacing", 8)
        self.chest_x = self._spin(0, 29, "ChestNumberX", 15)
        self.chest_y = self._spin(0, 29, "ChestNumberY", 14, flip=True)
        self.chest_sz = self._spin(0, 28, "ChestNumberSize", 14)
        self.short_side = QComboBox(); self.short_side.addItems(["Left", "Right"])
        self.short_side.currentIndexChanged.connect(self.schedule)
        self.short_sz = self._spin(0, 28, "ShortsNumberSize", 16)
        f.addRow("Digits from club:", self.num_font)
        f.addRow("", self.num_prev)
        f.addRow("", self._pair(self.num_recolour, QLabel("Fill"), self.num_fill, QLabel("Outline"), self.num_outline))
        f.addRow("Back Y / size / spacing:", self._pair(self.back_y, self.back_sz, self.back_sp))
        self.chest_on = QCheckBox("Number on the chest (front)")
        self.chest_on.setChecked(True)
        self.chest_on.toggled.connect(self.schedule)
        f.addRow("", self.chest_on)
        f.addRow("Chest X / Y / size:", self._pair(self.chest_x, self.chest_y, self.chest_sz))
        f.addRow("Shorts side / size:", self._pair(self.short_side, self.short_sz))
        v.addWidget(gu)
        gu.setVisible(False)
        note = QLabel("Names and numbers are not edited here: install the kit, then open <b>Manual</b> (PES KitLab) "
                      "and set the font, size and position in its <i>Numbers</i> tab. The club's current "
                      "name/number fonts are kept.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#bbb; padding:6px;")
        v.addWidget(note)
        v.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(inner)
        return sc

    def _bottom(self):
        h = QHBoxLayout()
        self.all_slots = QCheckBox("All slots (home, away, third, GK)")
        self.b_install = QPushButton("INSTALL KIT (with backup)")
        self.b_install.setMinimumHeight(44)
        self.b_install.setStyleSheet("QPushButton{background:#1565c0;color:white;font-weight:bold;border-radius:6px;padding:8px}"
                                     "QPushButton:hover{background:#1976d2}")
        self.b_install.clicked.connect(lambda _=False: self.install_kit())
        b_undo = QPushButton("Undo an install...")
        b_undo.clicked.connect(self.undo_install)
        b_png = QPushButton("Export PNG...")
        b_png.clicked.connect(self.export_png)
        b_kl = QPushButton("REFINE IN PES KITLAB...")
        b_kl.setMinimumHeight(44)
        b_kl.setToolTip("Opens PES KitLab (Manual editor) to refine details, names and numbers of the installed kit.")
        b_kl.setStyleSheet("QPushButton{background:#2e7d32;color:white;font-weight:bold;border-radius:6px;padding:8px}"
                           "QPushButton:hover{background:#388e3c}")
        b_kl.clicked.connect(self.refine_in_kitlab)
        h.addWidget(self.all_slots)
        h.addWidget(self.b_install, 2)
        h.addWidget(b_kl, 2)
        h.addWidget(b_undo)
        h.addWidget(b_png)
        return h

    # --- game ---------------------------------------------------------------------------
    def detect_games(self):
        self.game_cb.clear()
        self.status.showMessage("Looking for Football Life / PES 2021 on every drive...")
        QApplication.processEvents()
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
        else:
            self.status.showMessage("No game found. Use Browse... to pick the game folder.")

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
        self._fonts.clear()
        self.fill_teams()
        for cb in (self.name_font, self.num_font):
            cb.blockSignals(True)
            while cb.count() > 2:
                cb.removeItem(2)
            for tid, name in session.teams():
                cb.addItem(f"{name}  ({tid})", tid)
            cb.blockSignals(False)
        self.status.showMessage(f"{len(session.db.teams)} teams loaded. Pick a club and the kit is generated.")

    def fill_teams(self):
        self.team_list.blockSignals(True)
        self.team_list.clear()
        if self.session:
            q = self.filter.text().strip().lower()
            for tid, name in self.session.teams():
                if q and q not in name.lower() and q not in str(tid):
                    continue
                it = QListWidgetItem(f"{name}  ({tid})")
                it.setData(Qt.UserRole, tid)
                self.team_list.addItem(it)
        self.team_list.blockSignals(False)

    def team(self):
        it = self.team_list.currentItem()
        if not it or not self.session:
            return None, ""
        tid = int(it.data(Qt.UserRole))
        t = self.session.db.teams.get(tid)
        return tid, (t.name if t else f"team_{tid}")

    def slot(self) -> str:
        return self.slot_cb.currentData()

    def crest(self):
        tid, _ = self.team()
        return self.session.crest(tid) if (tid is not None and self.session) else None

    # --- automatic part -----------------------------------------------------------------
    def on_team(self, *_):
        tid, _n = self.team()
        if tid is None:
            return
        crest = self.crest()
        self.crest_lbl.setPixmap(pil_to_pixmap(crest).scaled(92, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation) if crest else QPixmap())
        self._fonts.pop("current", None)
        self.autogen()
        self.load_current_kit()

    def autogen(self, *_):
        """Colours from the crest + slot rules, then redraw. Keeps the chosen pattern."""
        main, second = auto.crest_colours(self.crest())
        self.design = auto.auto_design(self.slot(), main, second, self.pattern_cb.currentData() or "plain")
        self.c_primary.set(self.design.primary)
        self.c_second.set(self.design.secondary)
        self._sync_parts()
        self.on_font()

    def _sync_parts(self):
        d = self.design
        for b, v in ((self.c_sleeves, d.sleeves), (self.c_collar, d.collar), (self.c_shorts, d.shorts),
                     (self.c_trim, d.shorts_trim), (self.c_socks, d.socks)):
            b.blockSignals(True)
            b.set(v)
            b.blockSignals(False)

    def on_part_colour(self):
        d = self.design
        d.sleeves, d.shorts, d.shorts_trim, d.socks = (self.c_sleeves.value, self.c_shorts.value,
                                                       self.c_trim.value, self.c_socks.value)
        d.sleeves_follow = False
        d.collar = d.cuffs = self.c_collar.value
        self.schedule()

    def on_pattern(self, *_):
        self.design.pattern = self.pattern_cb.currentData()
        self.schedule()

    def on_colour(self):
        self.design.primary, self.design.secondary = self.c_primary.value, self.c_second.value
        self.design.sleeves = self.design.primary
        self.design.cuffs = self.design.collar = self.design.secondary
        self.design.sleeves_follow = True
        self._sync_parts()
        self.schedule()

    # --- fonts --------------------------------------------------------------------------
    def _set_for(self, cb) -> dict[str, bytes]:
        data = cb.currentData()
        if data is None or not self.session:
            return {}
        tid, _ = self.team()
        key = ("current", tid, self.slot()) if data == "current" else int(data)
        if key not in self._fonts:
            if data == "current":
                self._fonts[key] = numbers.for_team(self.session, tid, self.slot()) if tid is not None else {}
            else:
                self._fonts[key] = auto.font_set(self.session, int(data))
        return self._fonts[key]

    def textures(self) -> dict[str, bytes]:
        return auto.compose_textures(
            self._set_for(self.name_font), self._set_for(self.num_font), self.num_recolour.isChecked(),
            design.hex_rgb(self.num_fill.value), design.hex_rgb(self.num_outline.value))

    def on_font(self, *_):
        tex = self.textures()
        for lbl, suf in ((self.name_prev, "_name"), (self.num_prev, "_back")):
            img = numbers.preview(tex, suf) if suf in tex else None
            if img is None:
                lbl.setPixmap(QPixmap())
                lbl.setText("(game default)")
            else:
                lbl.setPixmap(pil_to_pixmap(img).scaled(380, lbl.height() - 4, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.schedule()

    # --- config and render ---------------------------------------------------------------
    def collect_cfg(self) -> dict[str, str]:
        c = dict(self.cfg)
        c.update({
            "Name": str(self.name_on.currentIndex()), "NameY": str(self._from_spin(self.name_y)),
            "NameSize": str(self.name_sz.value()), "NameShape": str(self.name_shape.currentIndex()),
            "NameStretch": str(self.name_stretch.value()),
            "BackNumberY": str(self._from_spin(self.back_y)), "BackNumberSize": str(self.back_sz.value()),
            "BackNumberSpacing": str(self.back_sp.value()),
            "ChestNumberX": str(self.chest_x.value()), "ChestNumberY": str(self._from_spin(self.chest_y)),
            "ChestNumberSize": str(self.chest_sz.value() if self.chest_on.isChecked() else 0),
            "ShortsNumberSide": str(self.short_side.currentIndex()), "ShortsNumberSize": str(self.short_sz.value()),
        })
        return c

    def schedule(self, *_):
        self._timer.start()

    def rerender(self):
        self.design.use_game_crest = self.c_crest.isChecked()
        try:
            self.kit = self.current_kit()
            shown = self.kit
            if self.c_overlay.isChecked():
                fill = design.hex_rgb(self.num_fill.value) if self.num_recolour.isChecked() else (255, 255, 255)
                shown = auto.schematic(self.kit, self.collect_cfg(), fill)
        except Exception as exc:
            self.status.showMessage(f"Render error: {exc}")
            return
        self.canvas.set_kit(shown)

    def current_kit(self) -> Image.Image:
        """The kit texture of the chosen source (current / photos are used as they are)."""
        if (self.src_current.isChecked() or self.src_photo.isChecked()) and self.base is not None:
            return self.base
        return design.render(self.design, crest=self.crest())

    def load_current_kit(self):
        """Load the club's current kit of the chosen slot (Kitserver or game) and its config.txt."""
        tid, _n = self.team()
        self.src_current.setEnabled(False)
        self._current = None
        if tid is None:
            return
        alt = {"p1": ("p1", "1st"), "p2": ("p2", "2nd"), "p3": ("p3", "3rd"), "p4": ("p4", "4th"),
               "g1": ("g1", "gk1st"), "g2": ("g2", "gk2nd")}[self.slot()]
        try:
            chosen = next((e for e in self.session.kits.list_kits(tid) if e.slot.lower() in alt), None)
            img = self.session.kits.load_image(chosen) if chosen else None
        except Exception:
            chosen, img = None, None
        if img is None:
            self.src_gen.setChecked(True)
            self.status.showMessage("This club has no kit in that slot: generated from the crest.")
            return
        self._current = img.convert("RGB").convert("RGBA").resize((2048, 2048), Image.LANCZOS)
        self.src_current.setEnabled(True)
        if chosen.config_path and os.path.isfile(chosen.config_path):
            self.cfg = kitmaker.parse_config(chosen.config_path)
            for sp, key, d in ((self.name_y, "NameY", 13), (self.name_sz, "NameSize", 9), (self.name_stretch, "NameStretch", 1),
                               (self.back_y, "BackNumberY", 19), (self.back_sz, "BackNumberSize", 25),
                               (self.back_sp, "BackNumberSpacing", 8), (self.chest_x, "ChestNumberX", 15),
                               (self.chest_y, "ChestNumberY", 14), (self.chest_sz, "ChestNumberSize", 14),
                               (self.short_sz, "ShortsNumberSize", 16)):
                sp.blockSignals(True)
                sp.setValue(self._to_spin(sp, int(str(self.cfg.get(key, d) or d))))
                sp.blockSignals(False)
        self.base = self._current
        self.src_current.setChecked(True)
        self.status.showMessage(f"Showing the current kit: {chosen.label} ({chosen.where}).")

    def export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export the kit to edit it by hand", "kit.png", "PNG (*.png)")
        if not path:
            return
        try:
            self.current_kit().save(path)
        except Exception as exc:
            QMessageBox.critical(self, "Export", str(exc))
            return
        self.status.showMessage(f"Exported {path}. Edit it (Photoshop, GIMP, Blender...) and load it back with 'load the edited PNG'.")

    def import_png(self):
        path, _ = QFileDialog.getOpenFileName(self, "Edited kit (2048x2048 PNG)", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        try:
            img = Image.open(path).convert("RGBA")
        except Exception as exc:
            QMessageBox.critical(self, "Load", str(exc))
            return
        if img.size != (2048, 2048):
            img = img.resize((2048, 2048), Image.LANCZOS)
        self.base = img
        self.src_photo.setChecked(True)
        self.schedule()
        self.status.showMessage("Using your edited PNG as the kit texture (name, number, fonts and install work as usual).")

    def load_photos(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Jersey photos: first = front, second (optional) = back", "",
                                                "Images (*.png *.jpg *.jpeg *.webp)")
        if not paths:
            return
        try:
            self.base = kitphoto.generate_kit_from_photos([Image.open(p) for p in paths[:2]])
        except Exception as exc:
            QMessageBox.critical(self, "Photos", str(exc))
            return
        self.src_photo.setChecked(True)
        self.status.showMessage(f"Kit generated from {len(paths[:2])} photo(s).")
        self.schedule()

    def photo_workshop(self):
        from .photoui import PhotoWorkshop
        dlg = PhotoWorkshop(self)
        if dlg.exec() and dlg.result_kit is not None:
            self.base = dlg.result_kit
            self.src_photo.setChecked(True)
            self.status.showMessage("Kit generated from the photo workshop.")
            self.schedule()

    def export_png(self):
        p, _ = QFileDialog.getSaveFileName(self, "Export kit texture", "kit.png", "PNG (*.png)")
        if p:
            self.kit.save(p)

    # --- install ------------------------------------------------------------------------
    def refine_in_kitlab(self):
        """Open PES KitLab to refine the kit (names, numbers, details). KitLab has no command line to jump to a
        team, so the message says which club and slot to pick; closing it registers new clubs like Manual does."""
        tid, name = self.team()
        if tid is not None and self.session and self.session.sider_dir:
            r = QMessageBox.question(self, "Refine in PES KitLab",
                                     f"Install this kit ({self.slot()}) for {name} first, so it is the one you refine?",
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            if r == QMessageBox.Yes:
                self.install_kit(ask=False)
                old = kitlab.saved_for_team(tid)
                if old and QMessageBox.question(
                        self, "Refine in PES KitLab",
                        f"PES KitLab still has its own older saved version of {name}, and it would open that one instead of the kit "
                        "you just installed.\n\nOpen the new kit instead? The older saved version is moved to "
                        "KitCreatorData\\_replaced (nothing is deleted).") == QMessageBox.Yes:
                    try:
                        kitlab.shelve_team(tid)
                    except Exception as exc:
                        QMessageBox.warning(self, "PES KitLab", f"Could not move the older version: {exc}")
        try:
            self._kitlab_proc = kitlab.launch()
        except Exception as exc:
            QMessageBox.critical(self, "PES KitLab", str(exc))
            return
        where = f"{name} (#{tid}), slot {self.slot()}" if tid is not None else "your club"
        self.status.showMessage(f"PES KitLab opened: pick {where} in the Kits tab, then Editor. Closing it registers new clubs for the kit-server.")
        t = QTimer(self, interval=1500)
        def poll():
            if self._kitlab_proc is not None and self._kitlab_proc.poll() is not None:
                self._kitlab_proc = None
                t.stop()
                try:
                    if self.session and self.session.sider_dir:
                        self.session.kits.refresh_sider_map()
                        kitreg.repair_all(self.session)
                        originals.repair(self.session)
                except Exception as exc:
                    self.status.showMessage(f"PES KitLab closed. Could not register new clubs: {exc}")
        t.timeout.connect(poll)
        t.start()
        self._kitlab_timer = t

    def install_kit(self, ask: bool = True):
        tid, name = self.team()
        if tid is None:
            QMessageBox.information(self, "Install", "Pick a club first.")
            return
        if not self.session.sider_dir:
            QMessageBox.warning(self, "Install", "No SiderAddons folder found for this game.")
            return
        slots = list(auto.INSTALL_ALL_SLOTS) if self.all_slots.isChecked() else [self.slot()]
        if ask and QMessageBox.question(self, "Install kit", f"Install {', '.join(slots)} for {name} ({tid})?\n\n"
                                        "Every file it changes is backed up first; 'Undo an install...' puts everything back.") != QMessageBox.Yes:
            return
        self.design.use_game_crest = self.c_crest.isChecked()
        main, second = auto.crest_colours(self.crest())
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for s in slots:
                if s == self.slot():
                    d = self.design
                else:
                    d = auto.auto_design(s, main, second, self.design.pattern)
                    d.use_game_crest = self.design.use_game_crest
                img = self.current_kit() if s == self.slot() else design.render(d, crest=self.crest())
                install.install_kit(self.session, tid, name, s, img, self.collect_cfg(), self.textures())
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Install", f"Install stopped (finished slots can be undone):\n\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        QMessageBox.information(self, "Installed", f"Installed {', '.join(slots)} for {name}.\n\nRestart the game to see it.")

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
