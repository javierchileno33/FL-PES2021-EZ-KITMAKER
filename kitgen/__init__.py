"""FL / PES 2021 Kit Generator."""
import os
import sys


def _version() -> str:
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
        p = os.path.join(base, "VERSION")
        if base and os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                return fh.read().strip()
    return "dev"


VERSION = __version__ = _version()
