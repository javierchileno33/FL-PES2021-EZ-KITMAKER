import glob
import os
import tempfile
import types
import unittest

from PIL import Image

from kitgen import fontinject, install
from kitgen.core import ftex


def _font():
    c = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True) + glob.glob(r"C:\Windows\Fonts\arial.ttf")
    return c[0] if c else None


@unittest.skipUnless(_font(), "no font available")
class FontInjectTests(unittest.TestCase):
    def test_atlas_sizes_and_slots(self):
        p = _font()
        n = fontinject.number_image(p)
        m = fontinject.name_image(p)
        self.assertEqual(n.size, (2048, 256))
        self.assertEqual(m.size, (1024, 256))
        # every digit slot has ink near its centre
        for cx in fontinject.DIGIT_CX:
            self.assertTrue(n.crop((cx - 40, 0, cx + 40, 256)).getchannel("A").getbbox())
        self.assertTrue(m.crop((0, 128, 1024, 256)).getchannel("A").getbbox())

    def test_textures_decode_and_install(self):
        p = _font()
        tex = fontinject.build_textures(p, ("_back", "_leg", "_name", "_chest"))
        self.assertEqual(ftex.to_image(tex["_name"]).size, (1024, 256))
        with tempfile.TemporaryDirectory() as d:
            slot = os.path.join(d, "club", "p1")
            os.makedirs(slot)
            with open(os.path.join(slot, "config.txt"), "w") as fh:
                fh.write("Name=0\nBackNumbersFile=u1p1_back\nChestNumbersFile=\nLegNumbersFile=u1p1_leg\nNameFontFile=u1p1_name\n")
            kits = types.SimpleNamespace(sider_map={1: os.path.join(d, "club")}, refresh_sider_map=lambda: None)
            old = install.HISTORY_DIR
            hist = os.path.join(d, "hist")
            install.Transaction.__init__.__defaults__ = (hist,)
            try:
                res = install.install_fonts(types.SimpleNamespace(kits=kits), 1, "Club", "p1", tex)
            finally:
                install.Transaction.__init__.__defaults__ = (old,)
            cfg = open(os.path.join(slot, "config.txt")).read()
            self.assertIn("ChestNumbersFile=u1p1_chest", cfg)
            self.assertIn("BackNumbersFile=u1p1_back", cfg)
            self.assertTrue(os.path.isfile(os.path.join(slot, "u1p1_name.ftex")))
            install.undo(install.history(hist)[0])
            self.assertFalse(os.path.exists(os.path.join(slot, "u1p1_name.ftex")))
            self.assertIn("ChestNumbersFile=\n", open(os.path.join(slot, "config.txt")).read())


if __name__ == "__main__":
    unittest.main()
