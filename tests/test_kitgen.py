"""Tests that need no game files (run in CI). Everything is written to temporary folders."""

import json
import os
import shutil
import struct
import struct
import tempfile
import unittest

from PIL import Image

from kitgen import design, detect, install, numbers
from kitgen import originals
from kitgen.core import ftex, kitreg, uniparam
from kitgen.core.kits import KitsManager
from kitgen.kits import kit21, kitmaker


def _realuni(tex: str) -> bytes:
    b = bytearray(120)
    b[0:4] = bytes([1, 0x90, 0x3E, 1])
    for k, s in enumerate([tex, tex + "_back", tex + "_chest", tex + "_leg", tex + "_name"]):
        enc = s.encode()[:15]
        b[40 + 16 * k:40 + 16 * k + len(enc)] = enc
    return bytes(b)


def _uniparam(items) -> bytes:
    return uniparam.UniformParameter(list(items)).build()


class FakeFiles:
    def __init__(self, files):
        self.files = files

    def read(self, inner):
        return self.files.get(inner)

    def where(self, inner):
        return "fake" if inner in self.files else None

    def names(self, prefix):
        return {k for k in self.files if k.startswith(prefix)}

    def read_crest(self, tid):
        return None


class FakeDb:
    def __init__(self, teams):
        self.teams = teams


class FakeSession:
    def __init__(self, root):
        self.game_dir = root
        self.sider_dir = os.path.join(root, "SiderAddons")
        os.makedirs(os.path.join(self.sider_dir, "content", "kits"))
        with open(os.path.join(self.sider_dir, "sider.ini"), "w") as fh:
            fh.write('livecpk.enabled = 1\ncpk.root = ".\\livecpk\\Other"\n')
        with open(os.path.join(self.sider_dir, "content", "kits", "map.txt"), "w") as fh:
            fh.write("# kits\n# end of map")
        self.output_livecpk_dir = os.path.join(self.sider_dir, "livecpk", "FLOTPE")
        self.game_files = FakeFiles({
            uniparam.UNIPARAM_PATH: _uniparam([("101_DEF_1st_realUni.bin", _realuni("u0101p1")),
                                               ("101_DEF_GK1st_realUni.bin", _realuni("u0101g1"))]),
        })
        self.db = FakeDb({71582: object(), 101: object()})
        self.kits = KitsManager(self.game_files, sider_dir=self.sider_dir, output_livecpk_dir=self.output_livecpk_dir)


class DesignTests(unittest.TestCase):
    def test_every_pattern_renders(self):
        for key in design.PATTERN_KEYS:
            d = design.KitDesign(pattern=key, primary="#102030", secondary="#f0e0d0")
            img = design.render(d)
            self.assertEqual(img.size, (2048, 2048), key)

    def test_colours_land_in_uv_regions(self):
        d = design.KitDesign(primary="#ff0000", shorts="#00ff00", socks="#0000ff", collar="#ffff00", use_game_crest=False)
        img = design.render(d).convert("RGB")
        fx0, fy0, fx1, fy1 = kit21.REGIONS["front"]
        self.assertEqual(img.getpixel(((fx0 + fx1) // 2, (fy0 + fy1) // 2)), (255, 0, 0))
        sx0, sy0, sx1, sy1 = kit21.REGIONS["shorts_right"]
        self.assertEqual(img.getpixel(((sx0 + sx1) // 2, (sy0 + sy1) // 2)), (0, 255, 0))
        kx0, ky0, kx1, ky1 = kit21.REGIONS["sock_left"]
        self.assertEqual(img.getpixel(((kx0 + kx1) // 2, (ky0 + ky1) // 2)), (0, 0, 255))

    def test_halves_back_is_mirrored(self):
        d = design.KitDesign(pattern="halves", primary="#ff0000", secondary="#0000ff")
        img = design.render(d).convert("RGB")
        fx0, fy0, fx1, fy1 = kit21.REGIONS["front"]
        # Front: viewer's left (wearer's right) is the primary colour.
        self.assertEqual(img.getpixel((fx0 + 40, fy0 + 300)), (255, 0, 0))
        # Back seen from behind, wearer's right is on the viewer's right; stored rotated 180.
        bx0, by0, bx1, by1 = kit21.REGIONS["back"]
        view = img.crop((bx0, by0, bx1, by1)).rotate(180)
        self.assertEqual(view.getpixel((view.width - 40, 300)), (255, 0, 0))

    def test_crest_is_placed(self):
        crest = Image.new("RGBA", (64, 64), (0, 255, 0, 255))
        d = design.KitDesign(primary="#000000")
        img = design.render(d, crest=crest).convert("RGB")
        fx0, fy0, fx1, fy1 = kit21.REGIONS["front"]
        cx = fx0 + int((fx1 - fx0) * d.crest.x / 100)
        cy = fy0 + int((fy1 - fy0) * d.crest.y / 100)
        self.assertEqual(img.getpixel((cx, cy)), (0, 255, 0))

    def test_base_texture_keeps_pattern(self):
        base = Image.new("RGBA", (2048, 2048), (9, 9, 9, 0))  # BC7-style alpha 0 must not go black
        img = design.render(design.KitDesign(use_game_crest=False), base=base)
        self.assertEqual(img.getpixel((10, 10)), (9, 9, 9, 255))

    def test_json_roundtrip(self):
        d = design.KitDesign(pattern="sash", primary="#123456")
        d.sponsor.path = "x.png"
        d2 = design.KitDesign.from_json(d.to_json())
        self.assertEqual(d2.pattern, "sash")
        self.assertEqual(d2.sponsor.path, "x.png")


class NumberTests(unittest.TestCase):
    def test_recolour(self):
        img = Image.new("RGBA", (4, 1), (255, 255, 255, 200))
        img.putpixel((1, 0), (0, 0, 0, 255))
        out = numbers.recolour(img, (200, 10, 10), (0, 0, 80))
        self.assertEqual(out.getpixel((0, 0)), (200, 10, 10, 200))
        self.assertEqual(out.getpixel((1, 0)), (0, 0, 80, 255))


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.hist = os.path.join(self.tmp, "history")
        self._old = install.HISTORY_DIR
        self.s = FakeSession(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _install(self, tid=71582, slot="p1", nums=None):
        orig = install.Transaction.__init__

        def init(tx, label, files, dirs, prefixed, history_dir=None):
            orig(tx, label, files, dirs, prefixed, history_dir=self.hist)
        install.Transaction.__init__ = init
        try:
            kit = design.render(design.KitDesign(primary="#00aa00"))
            return install.install_kit(self.s, tid, "Deportes Copiapó", slot, kit, dict(kitmaker.DEFAULT_CONFIG), nums)
        finally:
            install.Transaction.__init__ = orig

    def test_install_registers_new_club_and_undo_restores(self):
        map_path = os.path.join(self.s.sider_dir, "content", "kits", "map.txt")
        ini_path = os.path.join(self.s.sider_dir, "sider.ini")
        before_map = open(map_path).read()
        before_ini = open(ini_path).read()
        nums = {"_back": ftex.from_image(Image.new("RGBA", (32, 32), (255, 255, 255, 255)))}
        res = self._install(nums=nums)
        team_dir = res["team_dir"]
        self.assertTrue(team_dir.endswith("71582_Deportes_Copiapo"))
        self.assertTrue(os.path.isfile(os.path.join(team_dir, "p1", "u71582p1.ftex")))
        self.assertTrue(os.path.isfile(os.path.join(team_dir, "p1", "u71582p1_back.ftex")))
        cfg = kitmaker.parse_config(os.path.join(team_dir, "p1", "config.txt"))
        self.assertEqual(cfg["KitFile"], "u71582p1")
        self.assertEqual(cfg["BackNumbersFile"], "u71582p1_back")
        self.assertEqual(open(os.path.join(team_dir, "order.ini")).read().split(), ["p1"])
        m = open(map_path).read()
        self.assertIn("# end of map\n71582,", m)
        self.assertTrue(res["registered"])
        up_path = os.path.join(self.s.output_livecpk_dir, *uniparam.UNIPARAM_PATH.split("/"))
        up = uniparam.UniformParameter.parse(open(up_path, "rb").read())
        self.assertTrue(up.has_team(71582))
        self.assertIn("6046_ACL_1st_realUni.bin", up.names())
        self.assertIn("livecpk\\FLOTPE", open(ini_path).read())

        hist = install.history(self.hist)
        self.assertEqual(len(hist), 1)
        install.undo(hist[0])
        self.assertEqual(open(map_path).read(), before_map)
        self.assertEqual(open(ini_path).read(), before_ini)
        self.assertFalse(os.path.exists(up_path))
        self.assertFalse(os.path.exists(team_dir))
        self.assertEqual(install.history(self.hist), [])

    def test_existing_kits_of_other_folder_are_kept(self):
        kits_root = os.path.join(self.s.sider_dir, "content", "kits")
        other = os.path.join(kits_root, "Pack", "Club")
        for sub in ("p1", "p2", "g1"):
            os.makedirs(os.path.join(other, sub))
            with open(os.path.join(other, sub, f"u1{sub}.ftex"), "wb") as fh:
                fh.write(ftex.from_image(Image.new("RGBA", (8, 8), (1, 2, 3, 255))))
        with open(os.path.join(kits_root, "map.txt"), "a") as fh:
            fh.write('\n71582, "%s"\n' % os.path.join("Pack", "Club"))
        res = self._install(slot="p1")
        self.assertEqual(sorted(os.listdir(res["team_dir"])), ["g1", "gk_order.ini", "order.ini", "p1", "p2"])
        self.assertTrue(os.path.isfile(os.path.join(other, "p1", "u1p1.ftex")))  # pack untouched
        self.assertIn('# [FL Kit Generator replaced] 71582, "%s"' % os.path.join("Pack", "Club"), open(os.path.join(kits_root, "map.txt")).read())

    def test_licensed_club_is_not_reregistered(self):
        up_path = os.path.join(self.s.output_livecpk_dir, *uniparam.UNIPARAM_PATH.split("/"))
        res = self._install(tid=101)
        self.assertFalse(res["registered"])
        self.assertFalse(os.path.exists(up_path))


class OriginalClubTests(unittest.TestCase):
    """A club of the game itself: three outfield kits and a GK kit inside the game files."""

    def setUp(self):
        InstallTests.setUp(self)
        entries, files = [], dict(self.s.game_files.files)
        for slot, kind in (("p1", "1st"), ("p2", "2nd"), ("p3", "3rd"), ("g1", "GK1st")):
            entries.append((f"101_DEF_{kind}_realUni.bin", _realuni(f"u0101{slot}")))
            for suf in ("", "_back", "_leg", "_name"):
                files[f"{originals.TEX}/u0101{slot}{suf}.ftex"] = ftex.from_image(Image.new("RGBA", (8, 8), (9, 9, 9, 255)))
        files[uniparam.UNIPARAM_PATH] = _uniparam(entries)
        record = struct.pack("<IB", 101, 4)
        for code in (768, 1, 2, 16):  # the game sets the high byte of some entries
            record += struct.pack("<H", code) + bytes(6)
        record += (bytes(2) + bytes([255]) * 6) * 6
        files[uniparam.UNICOLOR_PATH] = uniparam.UniColor({101: record}).build()
        self.s.game_files.files = files

    tearDown = InstallTests.tearDown
    _install = InstallTests._install

    def _read(self, inner):
        with open(os.path.join(self.s.output_livecpk_dir, *inner.split("/")), "rb") as fh:
            return fh.read()

    def test_fourth_kit_keeps_the_originals_and_is_registered(self):
        res = self._install(tid=101, slot="p4")
        team = res["team_dir"]
        self.assertEqual(open(os.path.join(team, "order.ini")).read().split(), ["p1", "p2", "p3", "p4"])
        cfg = kitmaker.parse_config(os.path.join(team, "p3", "config.txt"))
        self.assertEqual((cfg["KitFile"], cfg["BackNumbersFile"]), ("u0101p3", "u0101p3_back"))
        up = uniparam.UniformParameter.parse(self._read(uniparam.UNIPARAM_PATH))
        self.assertEqual(sorted(up.team_entries(101)),
                         ["1st_realUni", "2nd_realUni", "3rd_realUni", "4th_realUni", "GK1st_realUni"])
        self.assertEqual(up.team_entries(101)["1st_realUni"], _realuni("u0101p1"))
        record = uniparam.UniColor.parse(self._read(uniparam.UNICOLOR_PATH)).recs[101]
        self.assertEqual(len(record), 85)
        self.assertEqual([record[5 + 8 * i] for i in range(record[4])], [0, 1, 2, 3, 16])
        install.undo(install.history(self.hist)[0])
        self.assertFalse(os.path.exists(team))
        self.assertFalse(os.path.exists(os.path.join(self.s.output_livecpk_dir, *uniparam.UNIPARAM_PATH.split("/"))))

    def test_repair_heals_a_folder_with_only_a_fourth_kit(self):
        res = self._install(tid=101, slot="p4")
        team = res["team_dir"]
        shutil.rmtree(os.path.join(team, "p3"))
        self.assertEqual(originals.repair(self.s), [101])
        self.assertTrue(os.path.isfile(os.path.join(team, "p3", "u0101p3.ftex")))
        self.assertEqual(originals.repair(self.s), [])


class DetectTests(unittest.TestCase):
    def test_discovers_fl_and_sider(self):
        tmp = tempfile.mkdtemp()
        try:
            game = os.path.join(tmp, "SP Football Life 2027")
            os.makedirs(os.path.join(game, "Data"))
            os.makedirs(os.path.join(game, "SiderAddons"))
            for a in detect.GAME_ARCHIVES:
                open(os.path.join(game, *a.split("/")), "wb").close()
            open(os.path.join(game, "FL_2027.exe"), "wb").close()
            with open(os.path.join(game, "SiderAddons", "sider.ini"), "w") as fh:
                fh.write('exe.name = "\\FL_2027.exe"\n')
            found = detect.discover_all([tmp])
            self.assertEqual(found[0][0], "Football Life")
            self.assertEqual(os.path.basename(str(found[0][2][0])), "SiderAddons")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
