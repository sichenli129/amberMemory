"""scripts/desktop_shortcut.py writes a working shortcut (into a temporary
folder standing in for the desktop) and the icon file exists."""

import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "desktop_shortcut", os.path.join(REPO, "scripts", "desktop_shortcut.py"))
shortcut = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shortcut)


@unittest.skipUnless(sys.platform == "win32", "Windows shortcuts")
class ShortcutTests(unittest.TestCase):
    def test_create_and_remove_in_a_stand_in_desktop(self):
        with tempfile.TemporaryDirectory() as fake_desktop, \
                mock.patch.object(shortcut, "desktop", return_value=fake_desktop):
            link = shortcut.create()
            read = shortcut._ps(
                "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:AMBER_SC_LINK); "
                "$s.TargetPath; $s.Arguments; $s.WorkingDirectory; $s.IconLocation",
                link=link).splitlines()
            self.assertTrue(read[0].lower().endswith("pythonw.exe"))
            self.assertEqual(read[1], "-m amber_memory.ui")
            self.assertEqual(os.path.normcase(read[2]), os.path.normcase(REPO))
            self.assertTrue(read[3].endswith("amber.ico,0"))
            self.assertTrue(shortcut.remove())
            self.assertFalse(os.path.exists(link))

    def test_the_desktop_path_survives_chinese_characters(self):
        self.assertEqual(shortcut._ps("$env:AMBER_SC_X", x="桌面 desk"), "桌面 desk")
        self.assertTrue(os.path.isdir(shortcut.desktop()))

    def test_the_icon_is_committed_with_every_size(self):
        self.assertTrue(os.path.exists(shortcut.ICON))
        with open(shortcut.ICON, "rb") as fh:
            header = fh.read(6)
        self.assertEqual(header[:4], b"\x00\x00\x01\x00")      # an .ico file
        self.assertEqual(int.from_bytes(header[4:6], "little"), 7)


if __name__ == "__main__":
    unittest.main()
