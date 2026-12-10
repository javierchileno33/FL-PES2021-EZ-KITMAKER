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

    def test_auto_window_and_logic(self):
        from PIL import Image
        from kitgen import auto, autoui, design
        app = QApplication.instance() or QApplication([])
        crest = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        for x in range(8, 56):
            for y in range(8, 56):
                crest.putpixel((x, y), (20, 60, 200, 255) if x < 32 else (240, 240, 240, 255))
        main, second = auto.crest_colours(crest)
        self.assertGreater(main[2], main[0])
        for slot in ("p1", "p2", "p3", "g1"):
            d = auto.auto_design(slot, main, second, "hoops")
            self.assertEqual(design.render(d).size, (2048, 2048))
        self.assertEqual(auto.auto_design("p2", main, second).primary, design.rgb_hex(second))
        tex = auto.compose_textures({"_name": b"n"}, {"_back": b"b", "_chest": b"c", "_leg": b"l", "_name": b"x"})
        self.assertEqual(tex["_name"], b"n")
        w = autoui.AutoWindow()
        cfg = w.collect_cfg()
        self.assertIn("NameShape", cfg)
        w.rerender()
        self.assertEqual(w.kit.size, (2048, 2048))
        from kitgen.kits import kitphoto
        ph = Image.new("RGB", (300, 400), (240, 240, 240))
        for x in range(60, 240):
            for y in range(40, 380):
                ph.putpixel((x, y), (200, 20, 30))
        w.base = kitphoto.generate_kit_from_photos([ph, ph])
        w.src_photo.setChecked(True)
        w.rerender()
        self.assertIs(w.kit, w.base)
        from kitgen import photoui, photofit
        dlg = photoui.PhotoWorkshop()
        dlg.add_image(ph, "front.png")
        dlg.add_image(ph, "back.png")
        dlg._add_landmark(photoui.Landmark("Sponsor", "rect", "front"))
        dlg._mark([(0.1, 0.3), (0.9, 0.5)], True)
        dlg._mark([(0.3, 0.3), (0.7, 0.5)], False)
        dlg.generate()
        self.assertEqual(dlg.result_kit.size, (2048, 2048))
        sets = photofit.boundary_sets()
        self.assertEqual(sum(len(v) for v in sets.values()), 36)
        for lm in sets["Collar - 4 points"] + sets["Right sleeve (viewer's left) - 6 points"]:
            dlg._add_landmark(lm)
        for k, lm in enumerate([x for x in dlg.landmarks if x.photo_only]):
            dlg.pmarks.setdefault(0, {})[lm.key] = [(0.2 + 0.05 * (k % 3), 0.3 + 0.05 * (k // 3))]
        dlg.generate()
        self.assertEqual(dlg.result_kit.size, (2048, 2048))
        # clicking the back photo of the list switches the 3D model to the back and brings up the back landmarks
        d2 = photoui.PhotoWorkshop()
        d2.add_image(ph, "front.png")
        d2.add_image(ph, "back.png")
        d2.full_marking()
        self.assertEqual(len(d2.landmarks), 36)
        self.assertEqual(d2._view_side, "front")
        d2.plist.setCurrentRow(1)
        self.assertEqual(d2._view_side, "back")
        self.assertEqual(d2.current().side, "back")
        d2._mark([(0.5, 0.2)], False)           # a point on the back photo goes to the back photo
        self.assertIn(1, d2.pmarks)
        d2.llist.setCurrentRow(0)               # a front landmark: the front photo is selected again
        self.assertEqual(d2.plist.currentRow(), 0)
        self.assertEqual(d2._view_side, "front")
        d2.close()
        dlg.close()
        w.close()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
