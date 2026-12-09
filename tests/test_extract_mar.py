# -*- coding: utf-8 -*-
"""Test di tools/extract_mar.py con MAR costruiti al volo."""
import bz2
import io
import lzma
import os
import shutil
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'tools'))

import extract_mar as em  # noqa: E402


def make_mar(path, files, signed=False):
    """files: lista di (nome, contenuto gia' compresso o no)."""
    head = b''
    if signed:  # blocco firma come i MAR di Mozilla: dimensione, 1 firma, 0 sezioni extra
        sig = b'\x00' * 16
        head = struct.pack('>QI', 0, 1) + struct.pack('>II', 2, len(sig)) + sig + struct.pack('>I', 0)
    body, index, pos = b'', b'', 8 + len(head)
    for name, data in files:
        index += struct.pack('>III', pos, len(data), 0o644) + name.encode() + b'\0'
        body += data
        pos += len(data)
    with open(path, 'wb') as f:
        f.write(b'MAR1' + struct.pack('>I', pos) + head + body + struct.pack('>I', len(index)) + index)


def quiet(fn, *a, **k):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return fn(*a, **k)


class TestExtractMar(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.mar = os.path.join(self.d, 'windows.mar')
        self.out = os.path.join(self.d, 'Bin', 'Zen')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_extract(self):
        make_mar(self.mar, [
            ('updatev3.manifest', lzma.compress(b'add "zen.exe"', check=lzma.CHECK_CRC64)),
            ('zen.exe', lzma.compress(b'MZ zen', check=lzma.CHECK_CRC64)),
            ('browser/omni.ja', bz2.compress(b'omni')),
            ('defaults/pref/channel-prefs.js', b'raw'),
        ], signed=True)
        self.assertEqual(quiet(em.extract, self.mar, self.out), 3)
        with open(os.path.join(self.out, 'zen.exe'), 'rb') as f:
            self.assertEqual(f.read(), b'MZ zen')
        with open(os.path.join(self.out, 'browser', 'omni.ja'), 'rb') as f:
            self.assertEqual(f.read(), b'omni')
        with open(os.path.join(self.out, 'defaults', 'pref', 'channel-prefs.js'), 'rb') as f:
            self.assertEqual(f.read(), b'raw')
        self.assertFalse(os.path.exists(os.path.join(self.out, 'updatev3.manifest')))
        # cartella non vuota: serve --force
        self.assertEqual(quiet(em.main, [self.mar, self.out]), 1)
        self.assertEqual(quiet(em.main, [self.mar, self.out, '--force']), 0)

    def test_rejects_bad_names_and_files(self):
        for bad in ('../fuori.txt', 'C:/x.txt', '/abs.txt', 'a/../../b'):
            make_mar(self.mar, [(bad, b'x')])
            with self.assertRaises(em.MarError):
                quiet(em.extract, self.mar, self.out)
        self.assertFalse(os.path.exists(os.path.join(self.d, 'fuori.txt')))
        with open(self.mar, 'wb') as f:
            f.write(b'PK\x03\x04 non un mar')
        self.assertEqual(quiet(em.main, [self.mar, self.out]), 1)

    def test_list(self):
        make_mar(self.mar, [('zen.exe', b'MZ')])
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(em.main([self.mar, '--list']), 0)
        self.assertIn('zen.exe', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
