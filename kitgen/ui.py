"""EZ KITMAKER: mode chooser and widgets shared by Full auto and Manual (PySide6)."""

from __future__ import annotations

import os
import sys

from PIL import Image
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from . import VERSION, design
from .core import kit_preview
from .core.session import KitSession
from .kits import kit3d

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



KOFI_URL = "https://ko-fi.com/javierchileno33"


def kofi_button(parent=None) -> QPushButton:
    """Small Ko-fi support button; opens the page in the default browser."""
    b = QPushButton("\u2615 Ko-fi", parent)
    b.setToolTip("Support the author on Ko-fi")
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet("QPushButton{background:#ff5e5b;color:white;font-weight:bold;border:none;border-radius:4px;padding:3px 10px;margin:2px}"
                    "QPushButton:hover{background:#e04643}")
    b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(KOFI_URL)))
    return b


def add_kofi(window) -> None:
    """Put the Ko-fi button in the top-right corner of a QMainWindow."""
    window.menuBar().setCornerWidget(kofi_button(window), Qt.TopRightCorner)


class ModeDialog(QDialog):
    """First screen: Full auto or Manual."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"EZ KITMAKER {VERSION}")
        self.choice = ""
        v = QVBoxLayout(self)
        v.addWidget(QLabel("<h2>How do you want to make the kit?</h2>"))
        row = QHBoxLayout()
        for key, title, text in (
            ("auto", "Full auto", "Pick a club: colours and kit come from its crest.\nThen play with name and number typography and position."),
            ("manual", "Manual", "PES KitLab: layers, 3D model, designs, collars, numbers.\nPlus fix new clubs and undo."),
        ):
            b = QPushButton(f"{title}\n\n{text}")
            b.setMinimumSize(300, 150)
            b.setStyleSheet("QPushButton{font-size:14px;padding:12px;border-radius:8px;background:#2c3038;color:white}"
                            "QPushButton:hover{background:#1976d2}")
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            row.addWidget(b)
        v.addLayout(row)
        k = QHBoxLayout()
        k.addStretch(1)
        k.addWidget(kofi_button(self))
        v.addLayout(k)

    def _pick(self, key):
        self.choice = key
        self.accept()


def main(mode: str = ""):
    app = QApplication(sys.argv)
    app.setApplicationName("EZ KITMAKER")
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
        from .manual import ManualHub
        w = ManualHub()
    w.show()
    sys.exit(app.exec())
