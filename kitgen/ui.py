"""FL / PES 2021 Kit Generator main window (PySide6)."""

from __future__ import annotations

import os
import subprocess
import sys

from PIL import Image
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from . import VERSION, design, detect, install, numbers
from .core import ftex, kit_preview, kitreg
from .core.session import APP_DATA_DIR, KitSession
from .kits import blender_studio, kit21, kit3d, kitmaker, kitphoto

SLOT_LABELS = (("p1", "Home (p1)"), ("p2", "Away (p2)"), ("p3", "Third (p3)"), ("p4", "Fourth (p4)"),
               ("g1", "Goalkeeper 1 (g1)"), ("g2", "Goalkeeper 2 (g2)"))


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    q = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format_RGBA8888)
    return QPixmap.fromImage(q.copy())


class Kit3DCanvas(QLabel):
    """Drag-to-turn 3D preview (software renderer) or 2D front/back card."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(380, 460)
        self.setStyleSheet("background:#2c3038; border:1px solid #444;")
        self.yaw = 0.0
        self._last_x = None
        self._model = None
        self._kit: Image.Image | None = None
        self.mode_3d = True

    def set_kit(self, img: Image.Image) -> None:
        self._kit = img.convert("RGB").convert("RGBA")
        self.redraw()

    def redraw(self) -> None:
        if self._kit is None:
            return
        if not self.mode_3d:
            card = kit_preview.render_front_back(self._kit, "en")
            self.setPixmap(pil_to_pixmap(card).scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            return
        if self._model is None:
            self._model = kit3d.Model()
        w = max(240, min(560, self.width()))
        h = max(320, min(660, self.height()))
        arr = self._model.render(self._kit, self.yaw, w, h)
        q = QImage(arr.data, w, h, w * 3, QImage.Format_RGB888)
        self.setPixmap(QPixmap.fromImage(q.copy()))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        QTimer.singleShot(0, self.redraw)

    def mousePressEvent(self, ev):
        if self.mode_3d and ev.button() == Qt.LeftButton:
            self._last_x = ev.position().x()

    def mouseMoveEvent(self, ev):
        if self.mode_3d and self._last_x is not None:
            dx = ev.position().x() - self._last_x
            self._last_x = ev.position().x()
            self.yaw = (self.yaw + dx * 0.8) % 360.0
            self.redraw()

    def mouseReleaseEvent(self, ev):
        self._last_x = None


class ColourButton(QPushButton):
    changed = Signal()

    def __init__(self, value: str = "#ffffff"):
        super().__init__()
        self.setFixedWidth(90)
        self.value = value
        self.clicked.connect(self.pick)
        self._paint()

    def set(self, value: str) -> None:
        self.value = value
        self._paint()

    def _paint(self) -> None:
        r, g, b = design.hex_rgb(self.value)
        fg = "#000" if (r * 299 + g * 587 + b * 114) > 140000 else "#fff"
        self.setText(self.value.upper())
        self.setStyleSheet(f"QPushButton{{background:{self.value};color:{fg};border:1px solid #555;padding:3px}}")

    def pick(self) -> None:
        c = QColorDialog.getColor(QColor(self.value), self, "Colour")
        if c.isValid():
            self.set(c.name())
            self.changed.emit()


class Loader(QObject):
    done = Signal(object, str)

    def __init__(self, game: str, sider: str):
        super().__init__()
        self.game, self.sider = game, sider

    def run(self):
        try:
            self.done.emit(KitSession(self.game, self.sider), "")
        except Exception as exc:  # pragma: no cover - shown to the user
            self.done.emit(None, str(exc))


class LogoBox(QGroupBox):
    """File picker + position for one logo (crest, sponsor, brand)."""
    changed = Signal()

    def __init__(self, title: str, placement: design.Placement, extra: QWidget | None = None):
        super().__init__(title)
        self.p = placement
        g = QGridLayout(self)
        self.path = QLineEdit(placement.path)
        self.path.setPlaceholderText("PNG file (transparent background)")
        self.path.setReadOnly(True)
        b = QPushButton("PNG...")
        b.clicked.connect(self.browse)
        c = QPushButton("Clear")
        c.clicked.connect(self.clear)
        row = 0
        if extra is not None:
            g.addWidget(extra, row, 0, 1, 4)
            row += 1
        g.addWidget(self.path, row, 0, 1, 2)
        g.addWidget(b, row, 2)
        g.addWidget(c, row, 3)
        row += 1
        self.x = self._spin(placement.x, 0, 100)
        self.y = self._spin(placement.y, 0, 100)
        self.size = self._spin(placement.size, 2, 100)
        for i, (lbl, w) in enumerate((("X %", self.x), ("Y %", self.y), ("Width %", self.size))):
            box = QHBoxLayout()
            box.addWidget(QLabel(lbl))
            box.addWidget(w)
            g.addLayout(box, row, i)

    def _spin(self, v, lo, hi):
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(1)
        s.setSingleStep(1.0)
        s.setValue(v)
        s.valueChanged.connect(self._sync)
        return s

    def _sync(self):
        self.p.x, self.p.y, self.p.size = self.x.value(), self.y.value(), self.size.value()
        self.changed.emit()

    def browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Logo", "", "Images (*.png *.webp *.jpg *.jpeg *.ftex)")
        if p:
            self.p.path = p
            self.path.setText(p)
            self.changed.emit()

    def clear(self):
        self.p.path = ""
        self.path.clear()
        self.changed.emit()

    def load(self, p: design.Placement):
        self.p = p
        self.path.setText(p.path)
        for w, v in ((self.x, p.x), (self.y, p.y), (self.size, p.size)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"FL / PES 2021 Kit Generator {VERSION}")
        self.resize(1460, 900)
        self.session: KitSession | None = None
        self.design = design.KitDesign()
        self.base_texture: Image.Image | None = None
        self.kit: Image.Image = design.render(self.design)
        self.cfg: dict[str, str] = dict(kitmaker.DEFAULT_CONFIG)
        self.number_src: dict[str, bytes] = {}
        self.work_dir = os.path.join(APP_DATA_DIR, "work")
        os.makedirs(self.work_dir, exist_ok=True)
        self.work_png = os.path.join(self.work_dir, "kit.png")
        self._watch_mtime = 0.0
        self._thread = None

        central = QWidget()
        root = QVBoxLayout(central)
        root.addLayout(self._top_bar())
        split = QSplitter()
        split.addWidget(self._left_panel())
        split.addWidget(self._centre_panel())
        split.addWidget(self._right_panel())
        split.setSizes([300, 560, 600])
        root.addWidget(split, 1)
        root.addLayout(self._bottom_bar())
        self.setCentralWidget(central)
        self.status = self.statusBar()

        self._render_timer = QTimer(self, singleShot=True, interval=220)
        self._render_timer.timeout.connect(self.rerender)
        self._poll = QTimer(self, interval=1200)
        self._poll.timeout.connect(self._poll_blender)
        self._poll.start()
        self.canvas.set_kit(self.kit)
        QTimer.singleShot(50, self.detect_games)

    # --- layout ---------------------------------------------------------------------------
    def _top_bar(self):
        h = QHBoxLayout()
        self.game_cb = QComboBox()
        self.game_cb.setMinimumWidth(520)
        b_detect = QPushButton("Detect")
        b_detect.clicked.connect(self.detect_games)
        b_browse = QPushButton("Browse...")
        b_browse.clicked.connect(self.browse_game)
        b_load = QPushButton("Load")
        b_load.clicked.connect(self.load_game)
        h.addWidget(QLabel("Game:"))
        h.addWidget(self.game_cb, 1)
        h.addWidget(b_detect)
        h.addWidget(b_browse)
        h.addWidget(b_load)
        return h

    def _left_panel(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.filter = QLineEdit(placeholderText="Filter team (name or id)...")
        self.filter.textChanged.connect(self.fill_teams)
        self.team_list = QListWidget()
        self.team_list.currentItemChanged.connect(self.on_team)
        self.slot_cb = QComboBox()
        for k, lbl in SLOT_LABELS:
            self.slot_cb.addItem(lbl, k)
        self.slot_cb.currentIndexChanged.connect(self.on_slot)
        self.crest_lbl = QLabel()
        self.crest_lbl.setFixedSize(96, 96)
        self.crest_lbl.setAlignment(Qt.AlignCenter)
        b_load = QPushButton("Load this club's kit")
        b_load.setToolTip("Loads the kit the club has now (Kitserver or game) as the base texture.")
        b_load.clicked.connect(lambda: self.load_current_kit(False))
        v.addWidget(self.filter)
        v.addWidget(self.team_list, 1)
        row = QHBoxLayout()
        row.addWidget(self.crest_lbl)
        col = QVBoxLayout()
        col.addWidget(QLabel("Kit slot:"))
        col.addWidget(self.slot_cb)
        col.addWidget(b_load)
        row.addLayout(col)
        v.addLayout(row)
        return w

    def _centre_panel(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.canvas = Kit3DCanvas()
        v.addWidget(self.canvas, 1)
        row = QHBoxLayout()
        self.rb3d = QRadioButton("3D (drag)")
        self.rb3d.setChecked(True)
        rb2d = QRadioButton("2D front/back")
        self.rb3d.toggled.connect(self._toggle_view)
        row.addWidget(self.rb3d)
        row.addWidget(rb2d)
        for lbl, deg in (("Front", 0.0), ("Back", 180.0), ("Left", 90.0), ("Right", 270.0)):
            b = QPushButton(lbl)
            b.clicked.connect(lambda _=False, d=deg: self._yaw(d))
            row.addWidget(b)
        v.addLayout(row)
        row2 = QHBoxLayout()
        for lbl, fn in (("Open in Blender", self.open_blender), ("Export PNG...", self.export_png),
                        ("Import PNG/FTEX...", self.import_texture), ("Kit from photo...", self.from_photo),
                        ("UV test kit", self.uv_test)):
            b = QPushButton(lbl)
            b.clicked.connect(fn)
            row2.addWidget(b)
        v.addLayout(row2)
        return w

    def _colour(self, attr: str) -> ColourButton:
        b = ColourButton(getattr(self.design, attr))
        b.changed.connect(lambda a=attr, btn=b: self._set(a, btn.value))
        setattr(self, f"c_{attr}", b)
        return b

    def _right_panel(self):
        inner = QWidget()
        v = QVBoxLayout(inner)

        mode = QGroupBox("Mode")
        mh = QHBoxLayout(mode)
        self.rb_design = QRadioButton("Design from colours and pattern")
        self.rb_design.setChecked(True)
        self.rb_base = QRadioButton("Keep loaded texture, add logos only")
        self.rb_design.toggled.connect(self.schedule)
        mh.addWidget(self.rb_design)
        mh.addWidget(self.rb_base)
        v.addWidget(mode)

        gc = QGroupBox("Colours and pattern")
        f = QFormLayout(gc)
        prow = QHBoxLayout()
        prow.addWidget(self._colour("primary"))
        prow.addWidget(self._colour("secondary"))
        swap = QPushButton("Swap")
        swap.clicked.connect(self.swap_colours)
        prow.addWidget(swap)
        prow.addStretch(1)
        f.addRow("Shirt / second:", prow)
        self.pattern_cb = QComboBox()
        for k, lbl in design.PATTERNS:
            self.pattern_cb.addItem(lbl, k)
        self.pattern_cb.currentIndexChanged.connect(lambda: self._set("pattern", self.pattern_cb.currentData()))
        f.addRow("Pattern:", self.pattern_cb)
        self.count_sp = QSpinBox()
        self.count_sp.setRange(1, 30)
        self.count_sp.setValue(self.design.count)
        self.count_sp.valueChanged.connect(lambda v_: self._set("count", v_))
        self.width_sl = QSlider(Qt.Horizontal)
        self.width_sl.setRange(5, 95)
        self.width_sl.setValue(self.design.width)
        self.width_sl.valueChanged.connect(lambda v_: self._set("width", v_))
        cw = QHBoxLayout()
        cw.addWidget(QLabel("Count"))
        cw.addWidget(self.count_sp)
        cw.addWidget(QLabel("Thickness"))
        cw.addWidget(self.width_sl, 1)
        f.addRow("", cw)
        srow = QHBoxLayout()
        self.sleeves_follow = QCheckBox("same as shirt")
        self.sleeves_follow.setChecked(self.design.sleeves_follow)
        self.sleeves_follow.toggled.connect(lambda b: self._set("sleeves_follow", b))
        srow.addWidget(self._colour("sleeves"))
        srow.addWidget(self.sleeves_follow)
        srow.addWidget(QLabel("Cuffs"))
        srow.addWidget(self._colour("cuffs"))
        srow.addStretch(1)
        f.addRow("Sleeves:", srow)
        f.addRow("Collar:", self._colour("collar"))
        shrow = QHBoxLayout()
        shrow.addWidget(self._colour("shorts"))
        shrow.addWidget(QLabel("Hem"))
        shrow.addWidget(self._colour("shorts_trim"))
        shrow.addStretch(1)
        f.addRow("Shorts:", shrow)
        f.addRow("Socks:", self._colour("socks"))
        v.addWidget(gc)

        self.use_crest = QCheckBox("Use the club's crest from the game")
        self.use_crest.setChecked(True)
        self.use_crest.toggled.connect(lambda b: self._set("use_game_crest", b))
        self.crest_box = LogoBox("Crest", self.design.crest, self.use_crest)
        self.sponsor_box = LogoBox("Sponsor", self.design.sponsor)
        self.brand_box = LogoBox("Brand logo", self.design.brand)
        for b in (self.crest_box, self.sponsor_box, self.brand_box):
            b.changed.connect(self.schedule)
            v.addWidget(b)

        gn = QGroupBox("Numbers and name")
        nf = QFormLayout(gn)
        self.num_src = QComboBox()
        self.num_src.addItems(["Game default (template club)", "This club's current numbers", "Another club's numbers..."])
        self.num_src.currentIndexChanged.connect(self.on_number_source)
        nf.addRow("Font from:", self.num_src)
        self.num_recolour = QCheckBox("Recolour")
        self.num_fill = ColourButton("#ffffff")
        self.num_outline = ColourButton("#000000")
        for w_ in (self.num_fill, self.num_outline):
            w_.changed.connect(self.update_number_preview)
        self.num_recolour.toggled.connect(self.update_number_preview)
        nr = QHBoxLayout()
        nr.addWidget(self.num_recolour)
        nr.addWidget(QLabel("Fill"))
        nr.addWidget(self.num_fill)
        nr.addWidget(QLabel("Outline"))
        nr.addWidget(self.num_outline)
        nr.addStretch(1)
        nf.addRow("", nr)
        self.num_preview = QLabel("(game default)")
        self.num_preview.setFixedHeight(120)
        self.num_preview.setAlignment(Qt.AlignCenter)
        self.num_preview.setStyleSheet("background:#555;")
        nf.addRow("Preview:", self.num_preview)
        self.sp_num_y = QSpinBox(); self.sp_num_y.setRange(0, 29)
        self.sp_num_sz = QSpinBox(); self.sp_num_sz.setRange(0, 28)
        self.sp_chest_x = QSpinBox(); self.sp_chest_x.setRange(0, 29)
        self.sp_chest_y = QSpinBox(); self.sp_chest_y.setRange(0, 29)
        self.sp_chest_sz = QSpinBox(); self.sp_chest_sz.setRange(0, 28)
        self.sp_name_on = QComboBox(); self.sp_name_on.addItems(["On", "Off"])
        self.sp_name_y = QSpinBox(); self.sp_name_y.setRange(0, 39)
        self.sp_name_sz = QSpinBox(); self.sp_name_sz.setRange(0, 20)
        self.sp_short_side = QComboBox(); self.sp_short_side.addItems(["Left", "Right"])
        self.sp_short_sz = QSpinBox(); self.sp_short_sz.setRange(0, 28)
        nf.addRow("Back number Y / size:", self._pair(self.sp_num_y, self.sp_num_sz))
        nf.addRow("Chest number X / Y / size:", self._pair(self.sp_chest_x, self.sp_chest_y, self.sp_chest_sz))
        nf.addRow("Name / Y / size:", self._pair(self.sp_name_on, self.sp_name_y, self.sp_name_sz))
        nf.addRow("Shorts number side / size:", self._pair(self.sp_short_side, self.sp_short_sz))
        v.addWidget(gn)

        gm = QGroupBox("Shirt model (Sider config.txt)")
        mf = QFormLayout(gm)
        self.sp_collar = QSpinBox(); self.sp_collar.setRange(1, 130)
        self.sp_model = QComboBox(); self.sp_model.addItems(["144", "151", "160", "176"])
        self.sp_tight = QComboBox(); self.sp_tight.addItems(["Normal", "Tight"])
        self.sp_shorts_model = QSpinBox(); self.sp_shorts_model.setRange(1, 16)
        mf.addRow("Collar (1-130):", self.sp_collar)
        mf.addRow("Shirt model:", self.sp_model)
        mf.addRow("Fit:", self.sp_tight)
        mf.addRow("Shorts model (1-16):", self.sp_shorts_model)
        v.addWidget(gm)

        drow = QHBoxLayout()
        for lbl, fn in (("Save design...", self.save_design), ("Load design...", self.load_design), ("Reset", self.reset_design)):
            b = QPushButton(lbl)
            b.clicked.connect(fn)
            drow.addWidget(b)
        v.addLayout(drow)
        v.addStretch(1)
        self._cfg_to_ui(self.cfg)

        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(inner)
        return sc

    def _bottom_bar(self):
        h = QHBoxLayout()
        self.b_install = QPushButton("INSTALL KIT (with backup)")
        self.b_install.setMinimumHeight(44)
        self.b_install.setStyleSheet("QPushButton{background:#1565c0;color:white;font-weight:bold;border-radius:6px;padding:8px}"
                                     "QPushButton:hover{background:#1976d2}")
        self.b_install.clicked.connect(self.install_kit)
        b_undo = QPushButton("Undo an install...")
        b_undo.clicked.connect(self.undo_install)
        b_fix = QPushButton("Fix kits of new clubs")
        b_fix.setToolTip("Registers in UniformParameter.bin every club with Kitserver kits but no entry\n"
                         "(otherwise kits.lua says 'the team is unlicensed').")
        b_fix.clicked.connect(self.fix_new_clubs)
        b_open = QPushButton("Open kits folder")
        b_open.clicked.connect(self.open_kits_folder)
        h.addWidget(self.b_install, 2)
        h.addWidget(b_undo)
        h.addWidget(b_fix)
        h.addWidget(b_open)
        return h

    @staticmethod
    def _pair(*ws):
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        for w in ws:
            h.addWidget(w)
        return box

    # --- game ------------------------------------------------------------------------------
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
            self.status.showMessage(f"Found {len(found)} installation(s). Loading the first one...")
            self.load_game()
        else:
            self.status.showMessage("No Football Life / PES 2021 found. Use Browse... to pick the game folder.")

    def browse_game(self):
        d = QFileDialog.getExistingDirectory(self, "Game folder (with Data\\ and SiderAddons\\)")
        if not d:
            return
        siders = detect.sider_candidates(d)
        sider = str(siders[0]) if siders else ""
        self.game_cb.insertItem(0, f"{detect.game_kind(d)} — {d}", (d, sider))
        self.game_cb.setCurrentIndex(0)
        self.load_game()

    def load_game(self):
        data = self.game_cb.currentData()
        if not data or (self._thread and self._thread.isRunning()):
            return
        game, sider = data
        self.status.showMessage(f"Reading teams and kits from {game} ...")
        self._thread = QThread(self)
        self._loader = Loader(game, sider)
        self._loader.moveToThread(self._thread)
        self._thread.started.connect(self._loader.run)
        self._loader.done.connect(self._loaded)
        self._loader.done.connect(self._thread.quit)
        self._thread.start()

    def _loaded(self, session, err):
        if session is None:
            QMessageBox.critical(self, "Load", f"Could not read the game:\n{err}")
            self.status.showMessage("Load failed.")
            return
        self.session = session
        self.fill_teams()
        where = session.sider_dir or "no Sider"
        self.status.showMessage(f"{len(session.db.teams)} teams loaded. Sider: {where}. Kit definitions go to {session.output_livecpk_dir}")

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

    def on_team(self, *_):
        tid, _name = self.team()
        if tid is None:
            return
        crest = self.session.crest(tid)
        self.crest_lbl.setPixmap(pil_to_pixmap(crest).scaled(92, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation) if crest else QPixmap())
        self.load_current_kit(True)
        if self.num_src.currentIndex() == 1:
            self.on_number_source()
        self.schedule()

    def on_slot(self, *_):
        self.load_current_kit(True)
        if self.num_src.currentIndex() == 1:
            self.on_number_source()

    def load_current_kit(self, silent: bool):
        tid, _ = self.team()
        if tid is None:
            return
        slot = self.slot()
        alt = {"p1": ("p1", "1st"), "p2": ("p2", "2nd"), "p3": ("p3", "3rd"), "p4": ("p4", "4th"),
               "g1": ("g1", "gk1st"), "g2": ("g2", "gk2nd")}[slot]
        try:
            entries = self.session.kits.list_kits(tid)
        except Exception:
            entries = []
        chosen = next((e for e in entries if e.slot.lower() in alt), None)
        if chosen is None:
            self.base_texture = None
            if not silent:
                QMessageBox.information(self, "Kit", f"This club has no {slot} kit yet.")
            self.status.showMessage(f"No {slot} kit found for {tid}; designing from scratch.")
            self.rb_design.setChecked(True)
            self.schedule()
            return
        try:
            img = self.session.kits.load_image(chosen)
        except Exception as exc:
            if not silent:
                QMessageBox.warning(self, "Kit", f"Could not decode the kit: {exc}")
            return
        self.base_texture = img.convert("RGB").convert("RGBA").resize((2048, 2048), Image.LANCZOS)
        if chosen.config_path and os.path.isfile(chosen.config_path):
            self._cfg_to_ui(kitmaker.parse_config(chosen.config_path))
        shirt, second = design.dominant_colours(self.base_texture)
        if silent:
            self.status.showMessage(f"Current kit: {chosen.label} ({chosen.where}). Tick 'Keep loaded texture' to add logos to it.")
        else:
            self.rb_base.setChecked(True)
            self.c_primary.set(design.rgb_hex(shirt))
            self.c_secondary.set(design.rgb_hex(second))
            self.design.primary, self.design.secondary = design.rgb_hex(shirt), design.rgb_hex(second)
        self.schedule()

    # --- design ----------------------------------------------------------------------------
    def _set(self, attr, value):
        setattr(self.design, attr, value)
        self.schedule()

    def swap_colours(self):
        self.design.primary, self.design.secondary = self.design.secondary, self.design.primary
        self.c_primary.set(self.design.primary)
        self.c_secondary.set(self.design.secondary)
        self.schedule()

    def schedule(self, *_):
        self._render_timer.start()

    def current_crest(self):
        tid, _ = self.team()
        return self.session.crest(tid) if (tid is not None and self.session) else None

    def rerender(self):
        base = self.base_texture if self.rb_base.isChecked() and self.base_texture is not None else None
        try:
            self.kit = design.render(self.design, crest=self.current_crest(), base=base)
        except Exception as exc:
            self.status.showMessage(f"Render error: {exc}")
            return
        self.canvas.set_kit(self.kit)

    def _design_to_ui(self):
        d = self.design
        for attr in ("primary", "secondary", "sleeves", "cuffs", "collar", "shorts", "shorts_trim", "socks"):
            getattr(self, f"c_{attr}").set(getattr(d, attr))
        for w, val in ((self.pattern_cb, None), (self.count_sp, d.count), (self.width_sl, d.width),
                       (self.sleeves_follow, d.sleeves_follow), (self.use_crest, d.use_game_crest)):
            w.blockSignals(True)
            if w is self.pattern_cb:
                w.setCurrentIndex(max(0, w.findData(d.pattern)))
            elif isinstance(w, QCheckBox):
                w.setChecked(bool(val))
            else:
                w.setValue(int(val))
            w.blockSignals(False)
        self.crest_box.load(d.crest)
        self.sponsor_box.load(d.sponsor)
        self.brand_box.load(d.brand)
        self.schedule()

    def save_design(self):
        p, _ = QFileDialog.getSaveFileName(self, "Save design", "kit-design.json", "Kit design (*.json)")
        if p:
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(self.design.to_json())

    def load_design(self):
        p, _ = QFileDialog.getOpenFileName(self, "Load design", "", "Kit design (*.json)")
        if p:
            try:
                with open(p, encoding="utf-8") as fh:
                    self.design = design.KitDesign.from_json(fh.read())
            except Exception as exc:
                QMessageBox.warning(self, "Design", str(exc))
                return
            self.rb_design.setChecked(True)
            self._design_to_ui()

    def reset_design(self):
        self.design = design.KitDesign()
        self.rb_design.setChecked(True)
        self._design_to_ui()

    # --- numbers ---------------------------------------------------------------------------
    def on_number_source(self, *_):
        i = self.num_src.currentIndex()
        self.number_src = {}
        if i == 1 and self.session:
            tid, _ = self.team()
            if tid is not None:
                self.number_src = numbers.for_team(self.session, tid, self.slot())
        elif i == 2 and self.session:
            tid, ok = QInputDialog.getInt(self, "Numbers", "Team id to take the number font from:", 101, 0, 2**31 - 1)
            if ok:
                self.number_src = numbers.for_team(self.session, tid, "p1")
            if not self.number_src:
                QMessageBox.information(self, "Numbers", "That club has no number textures; the game default is used.")
        self.update_number_preview()

    def number_textures(self) -> dict[str, bytes]:
        if not self.number_src:
            return {}
        if self.num_recolour.isChecked():
            return numbers.recolour_set(self.number_src, design.hex_rgb(self.num_fill.value), design.hex_rgb(self.num_outline.value))
        return self.number_src

    def update_number_preview(self, *_):
        img = numbers.preview(self.number_src)
        if img is None:
            self.num_preview.setPixmap(QPixmap())
            self.num_preview.setText("(game default)")
            return
        if self.num_recolour.isChecked():
            img = numbers.recolour(img, design.hex_rgb(self.num_fill.value), design.hex_rgb(self.num_outline.value))
        self.num_preview.setPixmap(pil_to_pixmap(img).scaled(360, 116, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    # --- config.txt ------------------------------------------------------------------------
    def _cfg_to_ui(self, cfg):
        self.cfg = dict(cfg)
        g = lambda k, d: int(str(cfg.get(k, d) or d).strip() or d)  # noqa: E731
        self.sp_collar.setValue(g("Collar", 1))
        i = self.sp_model.findText(str(cfg.get("ShirtModel", "144")))
        self.sp_model.setCurrentIndex(max(0, i))
        self.sp_tight.setCurrentIndex(1 if str(cfg.get("TightKit", "0")) == "1" else 0)
        self.sp_shorts_model.setValue(min(16, max(1, g("ShortsModel", 1))))
        self.sp_num_y.setValue(g("BackNumberY", 19))
        self.sp_num_sz.setValue(g("BackNumberSize", 25))
        self.sp_chest_x.setValue(g("ChestNumberX", 15))
        self.sp_chest_y.setValue(g("ChestNumberY", 14))
        self.sp_chest_sz.setValue(g("ChestNumberSize", 14))
        self.sp_name_on.setCurrentIndex(1 if str(cfg.get("Name", "0")) == "1" else 0)
        self.sp_name_y.setValue(g("NameY", 13))
        self.sp_name_sz.setValue(g("NameSize", 9))
        self.sp_short_side.setCurrentIndex(1 if str(cfg.get("ShortsNumberSide", "0")) == "1" else 0)
        self.sp_short_sz.setValue(g("ShortsNumberSize", 16))

    def collect_cfg(self) -> dict[str, str]:
        c = dict(self.cfg)
        c.update({
            "Collar": str(self.sp_collar.value()), "WinterCollar": str(self.sp_collar.value()),
            "ShirtModel": self.sp_model.currentText(), "TightKit": str(self.sp_tight.currentIndex()),
            "ShortsModel": str(self.sp_shorts_model.value()),
            "BackNumberY": str(self.sp_num_y.value()), "BackNumberSize": str(self.sp_num_sz.value()),
            "ChestNumberX": str(self.sp_chest_x.value()), "ChestNumberY": str(self.sp_chest_y.value()),
            "ChestNumberSize": str(self.sp_chest_sz.value()), "Name": str(self.sp_name_on.currentIndex()),
            "NameY": str(self.sp_name_y.value()), "NameSize": str(self.sp_name_sz.value()),
            "ShortsNumberSide": str(self.sp_short_side.currentIndex()), "ShortsNumberSize": str(self.sp_short_sz.value()),
        })
        return c

    # --- texture tools ---------------------------------------------------------------------
    def _toggle_view(self):
        self.canvas.mode_3d = self.rb3d.isChecked()
        self.canvas.redraw()

    def _yaw(self, d):
        self.rb3d.setChecked(True)
        self.canvas.yaw = d
        self.canvas.redraw()

    def _use_texture(self, img: Image.Image, msg: str):
        self.base_texture = img.convert("RGB").convert("RGBA").resize((2048, 2048), Image.LANCZOS)
        self.rb_base.setChecked(True)
        self.schedule()
        self.status.showMessage(msg)

    def import_texture(self):
        p, _ = QFileDialog.getOpenFileName(self, "Kit texture", "", "Images / FTEX (*.png *.jpg *.webp *.dds *.ftex)")
        if p:
            try:
                with open(p, "rb") as fh:
                    self._use_texture(ftex.load_any_image(fh.read()), f"Imported {os.path.basename(p)}")
            except Exception as exc:
                QMessageBox.critical(self, "Import", str(exc))

    def from_photo(self):
        p, _ = QFileDialog.getOpenFileName(self, "Jersey front photo", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if p:
            try:
                self._use_texture(kitphoto.generate_kit_from_photo(Image.open(p)), f"Kit generated from {os.path.basename(p)}")
            except Exception as exc:
                QMessageBox.critical(self, "Photo", str(exc))

    def uv_test(self):
        self._use_texture(kit21.uv_test_kit(), "UV test kit loaded: install it to check each part in game.")

    def export_png(self):
        p, _ = QFileDialog.getSaveFileName(self, "Export kit", "kit_2048.png", "PNG (*.png)")
        if p:
            self.kit.save(p, "PNG")
            self.status.showMessage(f"Exported {p}")

    def open_blender(self):
        exe = detect.blender() or blender_studio.find_blender()
        if not exe:
            QMessageBox.warning(self, "Blender", "Blender 4.x / 5.x was not found. Install it from blender.org and try again.")
            return
        self.kit.save(self.work_png, "PNG")
        self._watch_mtime = os.path.getmtime(self.work_png)
        blender_studio.launch(str(exe), self.work_png, self.work_dir)
        self.status.showMessage(f"Opened in {exe}. Paint, then press 'Save to Kit Generator' in Blender's side panel.")

    def _poll_blender(self):
        if not self._watch_mtime or not os.path.isfile(self.work_png):
            return
        try:
            mt = os.path.getmtime(self.work_png)
        except OSError:
            return
        if mt > self._watch_mtime + 0.1:
            self._watch_mtime = mt
            try:
                self._use_texture(Image.open(self.work_png), "Reloaded the kit painted in Blender.")
            except OSError:
                pass

    # --- install ---------------------------------------------------------------------------
    def install_kit(self):
        tid, name = self.team()
        if tid is None:
            QMessageBox.information(self, "Install", "Pick a club first.")
            return
        if not self.session.sider_dir:
            QMessageBox.warning(self, "Install", "No SiderAddons folder found for this game.")
            return
        self.rerender()
        slot = self.slot()
        ok = QMessageBox.question(
            self, "Install kit",
            f"Install this kit as {slot} of {name} ({tid})?\n\nEvery file it changes is backed up first; "
            "use 'Undo an install...' to put everything back.",
        )
        if ok != QMessageBox.Yes:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = install.install_kit(self.session, tid, name, slot, self.kit, self.collect_cfg(), self.number_textures())
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Install", f"Nothing was changed.\n\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        reg = "Registered in UniformParameter.bin." if res["registered"] else "Club already licensed; UniformParameter.bin untouched."
        self.status.showMessage(f"Installed {slot} of {name}.")
        QMessageBox.information(self, "Installed", f"Kit installed in:\n{res['team_dir']}\n\n{reg}\n\nRestart the game to see it.")

    def undo_install(self):
        items = install.history()
        if not items:
            QMessageBox.information(self, "Undo", "There is nothing to undo.")
            return
        labels = [f"{m.get('time', m['stamp'])}  —  {m.get('label', '')}  {m.get('slot', '')}" for m in items]
        choice, ok = QInputDialog.getItem(self, "Undo an install", "Restore the files as they were before:", labels, 0, False)
        if not ok:
            return
        entry = items[labels.index(choice)]
        newer = items[:labels.index(choice)]
        if newer and QMessageBox.question(
                self, "Undo", f"{len(newer)} newer install(s) will be undone too. Continue?") != QMessageBox.Yes:
            return
        try:
            for m in newer + [entry]:
                install.undo(m)
        except Exception as exc:
            QMessageBox.critical(self, "Undo", str(exc))
            return
        if self.session:
            self.session.kits.refresh_sider_map()
        QMessageBox.information(self, "Undo", "Files restored.")

    def fix_new_clubs(self):
        if not self.session or not self.session.sider_dir:
            return
        try:
            fixed = kitreg.repair_all(self.session)
        except Exception as exc:
            QMessageBox.critical(self, "Fix kits", str(exc))
            return
        QMessageBox.information(self, "Fix kits", f"Registered {len(fixed)} club(s): {', '.join(map(str, fixed))}" if fixed
                                else "Every club with Kitserver kits is already registered.")

    def open_kits_folder(self):
        if not self.session or not self.session.sider_dir:
            return
        d = os.path.join(self.session.sider_dir, "content", "kits")
        if sys.platform == "win32":
            os.startfile(d)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", d])


class ModeDialog(QDialog):
    """First screen: Full auto or Manual."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"FL / PES 2021 Kit Generator {VERSION}")
        self.choice = ""
        v = QVBoxLayout(self)
        v.addWidget(QLabel("<h2>How do you want to make the kit?</h2>"))
        row = QHBoxLayout()
        for key, title, text in (
            ("auto", "Full auto", "Pick a club: colours and kit come from its crest.\nThen play with name and number typography and position."),
            ("manual", "Manual", "The full designer: patterns, logos, photo, Blender,\nimport a texture, every config.txt value."),
        ):
            b = QPushButton(f"{title}\n\n{text}")
            b.setMinimumSize(300, 150)
            b.setStyleSheet("QPushButton{font-size:14px;padding:12px;border-radius:8px;background:#2c3038;color:white}"
                            "QPushButton:hover{background:#1976d2}")
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            row.addWidget(b)
        v.addLayout(row)

    def _pick(self, key):
        self.choice = key
        self.accept()


def main(mode: str = ""):
    app = QApplication(sys.argv)
    app.setApplicationName("FL Kit Generator")
    mode = mode or os.environ.get("FL_KITGEN_MODE", "")
    if mode not in ("auto", "manual"):
        dlg = ModeDialog()
        if not dlg.exec():
            return
        mode = dlg.choice
    if mode == "auto":
        from .autoui import AutoWindow
        w = AutoWindow()
    else:
        w = MainWindow()
    w.show()
    sys.exit(app.exec())
