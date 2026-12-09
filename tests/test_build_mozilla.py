# -*- coding: utf-8 -*-
"""Test di build_mozilla.py (senza scaricare ne' estrarre installer reali)."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import build_mozilla as bm  # noqa: E402


def quiet(fn, *a, **k):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return fn(*a, **k)


class TestBuildMozilla(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_url(self):
        self.assertEqual(bm.installer_url('thunderbird', '162.0', 'it'),
                         'https://download-installer.cdn.mozilla.net/pub/thunderbird/releases/162.0/win64/it/'
                         'Thunderbird%20Setup%20162.0.exe')
        self.assertIn('/firefox/releases/150.0/win64/en-US/Firefox%20Setup%20150.0.exe',
                      bm.installer_url('firefox', '150.0', 'en-US'))

    def test_signature(self):
        # python.exe e' firmato, ma non da Mozilla; un file qualsiasi non e' firmato
        self.assertNotEqual(bm.signer_of(sys.executable), bm.SIGNER)
        plain = os.path.join(self.d, 'setup.exe')
        with open(plain, 'wb') as f:
            f.write(b'MZ non firmato')
        self.assertIsNone(bm.signer_of(plain))
        with self.assertRaises(bm.BuildError) as e:
            quiet(bm.check_signature, plain)
        self.assertEqual(e.exception.code, 3)
        # rifiutato anche se passato con --installer: nessuna estrazione
        dest = os.path.join(self.d, 'Bin', 'Thunderbird')
        self.assertEqual(quiet(bm.main, ['--version', '162.0', '--dest', dest, '--installer', plain, '--no-pause']), 3)
        self.assertFalse(os.path.exists(dest))

    def test_signature_mozilla(self):
        for p in (r'C:\Program Files\Mozilla Thunderbird\thunderbird.exe',
                  r'C:\Program Files\Mozilla Firefox\firefox.exe'):
            if os.path.isfile(p):
                self.assertEqual(bm.signer_of(p), bm.SIGNER)
                return
        self.skipTest('nessun programma Mozilla installato')

    def test_already_present(self):
        dest = os.path.join(self.d, 'Bin', 'Thunderbird')
        os.makedirs(dest)
        shutil.copy(sys.executable, os.path.join(dest, 'thunderbird.exe'))
        ver = bm.product_version(os.path.join(dest, 'thunderbird.exe'))
        self.assertTrue(ver)
        # stessa versione: esce 0 senza scaricare (l'URL non esiste)
        self.assertEqual(quiet(bm.main, ['--version', ver, '--dest', dest, '--url', 'http://127.0.0.1:9/x',
                                         '--no-pause']), 0)
        # versione diversa: prova a scaricare e fallisce con codice 2
        self.assertEqual(quiet(bm.main, ['--version', '0.0', '--dest', dest, '--url', 'http://127.0.0.1:9/x',
                                         '--no-pause']), 2)
        self.assertTrue(os.path.isfile(os.path.join(dest, 'thunderbird.exe')))  # non toccato

    def test_install_core(self):
        core = os.path.join(self.d, 'x', 'core')
        os.makedirs(os.path.join(core, 'defaults'))
        for f in ('thunderbird.exe', 'defaults/pref.js'):
            with open(os.path.join(core, f), 'w') as h:
                h.write('nuovo')
        dest = os.path.join(self.d, 'Bin', 'Thunderbird')
        os.makedirs(dest)
        with open(os.path.join(dest, 'vecchio.dll'), 'w') as h:
            h.write('vecchio')
        bm.install_core(core, dest, 'thunderbird.exe')
        self.assertTrue(os.path.isfile(os.path.join(dest, 'defaults', 'pref.js')))
        self.assertFalse(os.path.exists(os.path.join(dest, 'vecchio.dll')))  # sostituita, non mescolata
        self.assertFalse(os.path.exists(dest + '.old'))
        with open(os.path.join(dest, 'distribution', 'policies.json'), encoding='utf-8') as f:
            self.assertEqual(json.load(f), {'policies': {'DisableAppUpdate': True}})
        # core senza l'exe atteso: errore, dest intatta
        os.makedirs(os.path.join(self.d, 'y', 'core'))
        with self.assertRaises(bm.BuildError) as e:
            bm.install_core(os.path.join(self.d, 'y', 'core'), dest, 'thunderbird.exe')
        self.assertEqual(e.exception.code, 4)
        self.assertTrue(os.path.isfile(os.path.join(dest, 'thunderbird.exe')))

    def test_install_core_keep_updates(self):
        core = os.path.join(self.d, 'core')
        os.makedirs(core)
        open(os.path.join(core, 'firefox.exe'), 'w').close()
        dest = os.path.join(self.d, 'Bin', 'Firefox')
        bm.install_core(core, dest, 'firefox.exe', keep_updates=True)
        self.assertFalse(os.path.exists(os.path.join(dest, 'distribution')))


if __name__ == '__main__':
    unittest.main()
