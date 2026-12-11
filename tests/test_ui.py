"""Offscreen smoke test of the main window (QT_QPA_PLATFORM=offscreen)."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from kitgen import ui  # noqa: E402


class UiTests(unittest.TestCase):
    def test_manual_hub_and_kitlab_launcher(self):
        import json, tempfile
        from kitgen import kitlab, manual
        app = QApplication.instance() or QApplication([])
        w = manual.ManualHub()
        self.assertEqual(w.slot_cb.count(), 6)
        w.close()
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "pes-kit-creator.exe")
            with open(fake, "wb") as fh:
                fh.write(b"MZ-fake")
            os.environ["FL_KITGEN_KITLAB"] = fake
            dst = kitlab.ensure_installed(os.path.join(d, "inst"))
            self.assertEqual(open(dst, "rb").read(), b"MZ-fake")
            self.assertEqual(json.load(open(os.path.join(d, "inst", "KitCreatorData", "settings.json")))["lang"], "en")
            kitlab.ensure_installed(os.path.join(d, "inst"))   # second run keeps it
            os.environ.pop("FL_KITGEN_KITLAB")
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
