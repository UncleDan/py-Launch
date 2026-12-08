# -*- coding: utf-8 -*-
"""Test di py_iconextract (solo libreria standard)."""
import ctypes
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import py_iconextract as ie  # noqa: E402

SYS32 = os.path.join(os.environ['WINDIR'], 'System32')
user32 = ctypes.WinDLL('user32')
user32.CreateIconFromResourceEx.argtypes = [ctypes.c_char_p, ctypes.c_uint, ctypes.c_int, ctypes.c_uint,
                                            ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.CreateIconFromResourceEx.restype = ctypes.c_void_p
user32.DestroyIcon.argtypes = [ctypes.c_void_p]


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def ico_images(data):
    """Controlla la struttura di un .ico e restituisce le immagini."""
    reserved, typ, count = struct.unpack_from('<HHH', data, 0)
    assert reserved == 0 and typ == 1 and count > 0
    out = []
    for i in range(count):
        w, h, _c, _r, _p, _b, size, off = struct.unpack_from('<BBBBHHII', data, 6 + 16 * i)
        assert off + size <= len(data)
        out.append(data[off:off + size])
    return out


class TestBuildIco(unittest.TestCase):
    def test_group_to_ico(self):
        group = struct.pack('<HHH', 0, 1, 2) + \
            struct.pack('<BBBBHHIH', 16, 16, 0, 0, 1, 32, 3, 7) + \
            struct.pack('<BBBBHHIH', 32, 32, 0, 0, 1, 32, 4, 8)
        data = {7: b'abc', 8: b'defg'}
        ico = ie.build_ico(group, data.get)
        self.assertEqual(ico_images(ico), [b'abc', b'defg'])
        self.assertEqual(struct.unpack_from('<I', ico, 6 + 12)[0], 6 + 32)  # offset prima immagine

    def test_missing_images_skipped(self):
        group = struct.pack('<HHH', 0, 1, 2) + \
            struct.pack('<BBBBHHIH', 16, 16, 0, 0, 1, 32, 3, 7) + \
            struct.pack('<BBBBHHIH', 32, 32, 0, 0, 1, 32, 4, 99)
        self.assertEqual(ico_images(ie.build_ico(group, {7: b'abc'}.get)), [b'abc'])
        self.assertIsNone(ie.build_ico(group, {}.get))
        self.assertIsNone(ie.build_ico(b'', {}.get))


class TestExtract(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_python_exe_icons_are_valid(self):
        written = ie.save_icons(sys.executable, self.d)
        name = os.path.splitext(os.path.basename(sys.executable))[0]
        self.assertTrue(written)
        self.assertEqual(os.path.basename(written[0]), '1.ico')
        self.assertEqual(os.path.dirname(written[0]), os.path.join(self.d, name))
        for p in written:
            for img in ico_images(read(p)):
                h = user32.CreateIconFromResourceEx(img, len(img), True, 0x00030000, 0, 0, 0)
                self.assertTrue(h, p)
                user32.DestroyIcon(h)

    def test_stale_icons_removed(self):
        target = os.path.join(self.d, 'python')
        os.makedirs(target)
        for f in ('999.ico', 'mia.ico'):
            open(os.path.join(target, f), 'wb').close()
        src = os.path.join(self.d, 'python.exe')
        shutil.copy(sys.executable, src)
        ie.save_icons(src, self.d)
        files = os.listdir(target)
        self.assertNotIn('999.ico', files)
        self.assertIn('mia.ico', files)  # i file non numerati non si toccano

    def test_errors(self):
        with self.assertRaises(ie.ExtractError) as c:
            ie.save_icons(os.path.join(self.d, 'non-esiste.exe'), self.d)
        self.assertEqual(c.exception.code, 1)
        with self.assertRaises(ie.ExtractError) as c:
            ie.save_icons(os.path.join(SYS32, 'whoami.exe'), self.d)
        self.assertEqual(c.exception.code, 2)
        txt = os.path.join(self.d, 'testo.txt')
        with open(txt, 'w') as f:
            f.write('non sono un exe')
        with self.assertRaises(ie.ExtractError) as c:
            ie.save_icons(txt, self.d)
        self.assertEqual(c.exception.code, 3)

    def test_default_output_root(self):
        self.assertEqual(ie.default_output_root(), os.path.join(REPO, 'alternative-icons'))

    def test_cli(self):
        exe = [sys.executable, os.path.join(REPO, 'py_iconextract.py')]
        r = subprocess.run(exe + [sys.executable, '-o', self.d], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(subprocess.run(exe, capture_output=True).returncode, 1)
        self.assertEqual(subprocess.run(exe + ['--help'], capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run(exe + ['a.exe', 'b.exe'], capture_output=True).returncode, 1)


if __name__ == '__main__':
    unittest.main()
