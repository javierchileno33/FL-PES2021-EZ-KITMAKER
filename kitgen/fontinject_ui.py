"""Font injector window: pick a font (type to filter, or browse a .ttf/.otf), colours and which textures,
preview the name and number, and write them into a club's Kitserver slot (undoable)."""

from __future__ import annotations

from PIL import Image
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QPushButton, QCheckBox, QCompleter, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QSpinBox, QVBoxLayout,
)

from . import design, fontinject, install


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    rgba = img.convert("RGBA")
    q = QImage(rgba.tobytes("raw", "RGBA"), rgba.width, rgba.height, rgba.width * 4, QImage.Format_RGBA8888)
    return QPixmap.fromImage(q.copy())


class ColourButton(QPushButton):
    changed = Signal()

    def __init__(self, value: str = "#ffffff"):
        super().__init__()
        self.setFixedWidth(90)
        self.value = value
        self.clicked.connect(self.pick)
        self._paint()

    def _paint(self) -> None:
        r, g, b = design.hex_rgb(self.value)
        fg = "#000" if (r * 299 + g * 587 + b * 114) > 140000 else "#fff"
        self.setText(self.value.upper())
        self.setStyleSheet(f"QPushButton{{background:{self.value};color:{fg};border:1px solid #555;padding:3px}}")

    def pick(self) -> None:
        c = QColorDialog.getColor(QColor(self.value), self, "Colour")
        if c.isValid():
            self.value = c.name()
            self._paint()
            self.changed.emit()


class FontInjectorDialog(QDialog):
    def __init__(self, session, tid: int, team_name: str, slot: str, parent=None):
        super().__init__(parent)
        self.session, self.tid, self.team_name, self.slot = session, tid, team_name, slot
        self.setWindowTitle("Font injector: numbers and name")
        self.resize(720, 640)
        self.fonts: dict[str, str] = {}
        self.custom: str | None = None

        v = QVBoxLayout(self)
        v.addWidget(QLabel(f"<b>{team_name}</b> ({tid}), kit slot <b>{slot}</b>. Writes the font textures of that slot "
                           "(the kit itself is not touched). Use <i>Undo an install</i> to go back."))
        f = QFormLayout()
        self.cb = QComboBox()
        self.cb.setEditable(True)
        self.cb.setInsertPolicy(QComboBox.NoInsert)
        self.cb.lineEdit().setPlaceholderText("Type a font name to filter...")
        comp = QCompleter(self.cb.model(), self.cb)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        self.cb.setCompleter(comp)
        self.cb.activated.connect(self.refresh)
        self.cb.lineEdit().returnPressed.connect(self.refresh)
        b_browse = QPushButton("Browse font file...")
        b_browse.clicked.connect(self.browse)
        row = QHBoxLayout()
        row.addWidget(self.cb, 1)
        row.addWidget(b_browse)
        f.addRow("Font:", row)
        self.fill = ColourButton("#e3e3e3")
        self.outline = ColourButton("#000000")
        self.out_px = QSpinBox()
        self.out_px.setRange(0, 12)
        self.out_px.setToolTip("Outline thickness in texture pixels (0 = none).")
        for w in (self.fill, self.outline):
            w.changed.connect(self.refresh)
        self.out_px.valueChanged.connect(self.refresh)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Fill"))
        r2.addWidget(self.fill)
        r2.addWidget(QLabel("Outline"))
        r2.addWidget(self.outline)
        r2.addWidget(QLabel("thickness"))
        r2.addWidget(self.out_px)
        r2.addStretch(1)
        f.addRow("Colours:", r2)
        self.c_back = QCheckBox("Back number"); self.c_back.setChecked(True)
        self.c_leg = QCheckBox("Shorts number"); self.c_leg.setChecked(True)
        self.c_chest = QCheckBox("Chest number")
        self.c_name = QCheckBox("Player name"); self.c_name.setChecked(True)
        r3 = QHBoxLayout()
        for c in (self.c_back, self.c_leg, self.c_chest, self.c_name):
            r3.addWidget(c)
        r3.addStretch(1)
        f.addRow("Write:", r3)
        self.t_name = QLineEdit("JAVIER")
        self.t_num = QLineEdit("10")
        self.t_name.textChanged.connect(self.refresh)
        self.t_num.textChanged.connect(self.refresh)
        r4 = QHBoxLayout()
        r4.addWidget(self.t_name, 2)
        r4.addWidget(self.t_num, 1)
        f.addRow("Preview text:", r4)
        v.addLayout(f)
        self.prev = QLabel("Loading fonts...")
        self.prev.setAlignment(Qt.AlignCenter)
        self.prev.setMinimumHeight(330)
        self.prev.setStyleSheet("background:#3c3c42;")
        v.addWidget(self.prev, 1)
        note = QLabel("Glyphs are placed on the same grid the game's own font textures use (digits 0-9; letters A-Z and '.'; "
                      "no accents). The game does not tint them, so the fill colour is the final colour.")
        note.setWordWrap(True)
        v.addWidget(note)
        self.msg = QLabel("")
        v.addWidget(self.msg)
        r5 = QHBoxLayout()
        b_png = QPushButton("Export PNGs...")
        b_png.clicked.connect(self.export_png)
        self.b_inst = QPushButton("Inject into this kit slot")
        self.b_inst.setStyleSheet("QPushButton{background:#1565c0;color:white;font-weight:bold;padding:8px;border-radius:6px}")
        self.b_inst.clicked.connect(self.inject)
        r5.addWidget(b_png)
        r5.addStretch(1)
        r5.addWidget(self.b_inst)
        v.addLayout(r5)
        QTimer.singleShot(50, self.load_fonts)

    # ------------------------------------------------------------------------------------
    def load_fonts(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.fonts = fontinject.installed_fonts()
        finally:
            QApplication.restoreOverrideCursor()
        self.cb.addItems(list(self.fonts))
        pick = next((n for n in self.fonts if n.lower() in ("impact", "arial black", "arial bold", "dejavu sans bold")), None)
        self.cb.setCurrentText(pick or (next(iter(self.fonts), "")))
        self.refresh()

    def browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Font file", "", "Fonts (*.ttf *.otf *.ttc)")
        if p:
            self.custom = p
            self.cb.setCurrentText(p)
            self.refresh()

    def font_path(self) -> str | None:
        t = self.cb.currentText().strip()
        if t in self.fonts:
            return self.fonts[t]
        if self.custom and t == self.custom:
            return self.custom
        import os
        if os.path.isfile(t):
            return t
        low = [n for n in self.fonts if t.lower() in n.lower()]
        return self.fonts[low[0]] if len(low) == 1 else None

    def colours(self):
        return design.hex_rgb(self.fill.value), design.hex_rgb(self.outline.value), self.out_px.value()

    def refresh(self, *_):
        p = self.font_path()
        if not p:
            self.msg.setText("Pick a font from the list, type part of its name, or browse a font file.")
            return
        self.msg.setText("")
        try:
            fill, outl, px = self.colours()
            img = fontinject.sample_preview(p, fill, outl, px, self.t_name.text() or " ", self.t_num.text() or " ")
        except Exception as exc:
            self.msg.setText(f"Could not draw with this font: {exc}")
            return
        pm = pil_to_pixmap(img).scaled(self.prev.width() - 8, self.prev.height() - 8, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.prev.setPixmap(pm)

    def kinds(self):
        return [s for s, c in (("_back", self.c_back), ("_leg", self.c_leg), ("_chest", self.c_chest), ("_name", self.c_name)) if c.isChecked()]

    def export_png(self):
        p = self.font_path()
        if not p:
            return
        d = QFileDialog.getExistingDirectory(self, "Folder for the PNG atlases")
        if not d:
            return
        import os
        fill, outl, px = self.colours()
        fontinject.number_image(p, fill, outl, px).save(os.path.join(d, "numbers_atlas.png"))
        fontinject.name_image(p, fill, outl, px).save(os.path.join(d, "name_atlas.png"))
        self.msg.setText(f"Exported numbers_atlas.png and name_atlas.png to {d}")

    def inject(self):
        p, kinds = self.font_path(), self.kinds()
        if not p or not kinds:
            QMessageBox.information(self, "Font injector", "Pick a font and tick at least one texture.")
            return
        if QMessageBox.question(self, "Font injector",
                                f"Write {', '.join(k.strip('_') for k in kinds)} font textures to {self.team_name} / {self.slot}?\n"
                                "Close the game first. You can undo it from the Manual screen.") != QMessageBox.Yes:
            return
        try:
            fill, outl, px = self.colours()
            tex = fontinject.build_textures(p, kinds, fill, outl, px)
            res = install.install_fonts(self.session, self.tid, self.team_name, self.slot, tex)
        except Exception as exc:
            QMessageBox.critical(self, "Font injector", str(exc))
            return
        self.msg.setText("Done: " + ", ".join(res["files"]))
        QMessageBox.information(self, "Font injector", "Font textures written:\n" + "\n".join(res["files"]))
