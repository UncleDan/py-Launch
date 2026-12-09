# -*- coding: utf-8 -*-
"""Test di build_lazarus.py (senza scaricare ne' estrarre installer reali)."""
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import build_lazarus as bl  # noqa: E402


def quiet(fn, *a, **k):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return fn(*a, **k)


def write(path, text='x'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


class TestBuildLazarus(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.dest = os.path.join(self.d, 'Bin', 'Lazarus')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_url(self):
        self.assertEqual(bl.installer_url('4.8', '3.2.2'),
                         'https://downloads.sourceforge.net/project/lazarus/Lazarus%20Windows%2064%20bits/'
                         'Lazarus%204.8/lazarus-4.8-fpc-3.2.2-win64.exe')
        self.assertEqual(bl.installer_name('4.8', '3.2.2'), 'lazarus-4.8-fpc-3.2.2-win64')

    def test_signature(self):
        plain = os.path.join(self.d, 'setup.exe')
        write(plain, 'MZ non firmato')
        with self.assertRaises(bl.BuildError) as e:
            quiet(bl.check_signature, plain)
        self.assertEqual(e.exception.code, 3)
        with self.assertRaises(bl.BuildError):
            quiet(bl.check_signature, sys.executable)  # firmato, ma non dalla Lazarus Foundation
        # rifiutato anche se passato con --installer: nessuna estrazione, Bin intatta
        self.assertEqual(quiet(bl.main, ['--version', '4.8', '--dest', self.dest, '--installer', plain,
                                         '--no-pause']), 3)
        self.assertFalse(os.path.exists(self.dest))
        self.assertEqual(os.listdir(os.path.dirname(self.dest)), [])  # cartella di lavoro rimossa

    def test_already_present(self):
        write(os.path.join(self.dest, bl.EXE_NAME))
        write(os.path.join(self.dest, bl.MARKER), 'lazarus-4.8-fpc-3.2.2-win64\n')
        self.assertEqual(bl.installed(self.dest), 'lazarus-4.8-fpc-3.2.2-win64')
        # stessa versione: esce 0 senza scaricare (l'URL non esiste)
        self.assertEqual(quiet(bl.main, ['--version', '4.8', '--dest', self.dest, '--url', 'http://127.0.0.1:9/x',
                                         '--no-pause']), 0)
        # versione diversa: prova a scaricare e fallisce con codice 2, Bin intatta
        self.assertEqual(quiet(bl.main, ['--version', '4.10', '--dest', self.dest, '--url', 'http://127.0.0.1:9/x',
                                         '--no-pause']), 2)
        self.assertEqual(bl.installed(self.dest), 'lazarus-4.8-fpc-3.2.2-win64')
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.dest))), ['Lazarus'])

    def test_install_app(self):
        app = os.path.join(self.d, 'x', 'app')
        write(os.path.join(app, bl.EXE_NAME), 'nuovo')
        write(os.path.join(app, 'fpc', '3.2.2', 'bin', 'x86_64-win64', 'fpc.exe'), 'nuovo')
        write(os.path.join(self.dest, 'vecchio.dll'), 'vecchio')
        bl.install_app(app, self.dest, 'lazarus-4.8-fpc-3.2.2-win64')
        self.assertTrue(os.path.isfile(os.path.join(self.dest, 'fpc', '3.2.2', 'bin', 'x86_64-win64', 'fpc.exe')))
        self.assertFalse(os.path.exists(os.path.join(self.dest, 'vecchio.dll')))  # sostituita, non mescolata
        self.assertFalse(os.path.exists(self.dest + '.old'))
        self.assertEqual(bl.installed(self.dest), 'lazarus-4.8-fpc-3.2.2-win64')
        # app senza lazarus.exe: errore, dest intatta
        os.makedirs(os.path.join(self.d, 'y', 'app'))
        with self.assertRaises(bl.BuildError) as e:
            bl.install_app(os.path.join(self.d, 'y', 'app'), self.dest, 'altro')
        self.assertEqual(e.exception.code, 4)
        self.assertEqual(bl.installed(self.dest), 'lazarus-4.8-fpc-3.2.2-win64')

    def test_innoextract(self):
        tool = os.path.join(self.d, 'innoextract.exe')
        write(tool)
        self.assertEqual(bl.get_innoextract(tool, self.d), tool)
        with self.assertRaises(bl.BuildError) as e:
            bl.get_innoextract(os.path.join(self.d, 'manca.exe'), self.d)
        self.assertEqual(e.exception.code, 1)
        self.assertEqual(len(bl.INNOEXTRACT_SHA256), 64)


if __name__ == '__main__':
    unittest.main()
