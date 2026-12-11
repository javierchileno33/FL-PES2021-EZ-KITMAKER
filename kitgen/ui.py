"""EZ KITMAKER: widgets shared by the windows (PySide6)."""

from __future__ import annotations

import sys

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QPushButton

from . import VERSION  # noqa: F401
from .core.session import KitSession

SLOT_LABELS = (("p1", "Home (p1)"), ("p2", "Away (p2)"), ("p3", "Third (p3)"), ("p4", "Fourth (p4)"),
               ("g1", "Goalkeeper 1 (g1)"), ("g2", "Goalkeeper 2 (g2)"))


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
    b.setToolTip("Support the development of EZ KITMAKER (voluntary). PES KitLab is by bacoinz: see the credits in Manual.")
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet("QPushButton{background:#ff5e5b;color:white;font-weight:bold;border:none;border-radius:4px;padding:3px 10px;margin:2px}"
                    "QPushButton:hover{background:#e04643}")
    b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(KOFI_URL)))
    return b


def add_kofi(window) -> None:
    """Put the Ko-fi button in the top-right corner of a QMainWindow."""
    window.menuBar().setCornerWidget(kofi_button(window), Qt.TopRightCorner)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("EZ KITMAKER")
    from .manual import ManualHub
    w = ManualHub()
    w.show()
    sys.exit(app.exec())
