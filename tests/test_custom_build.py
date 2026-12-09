# -*- coding: utf-8 -*-
"""Test di tools/custom_build.py (senza compilare: --no-compile)."""
import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout, redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, 'tools'))

import custom_build as cb  # noqa: E402
import py_iconextract as ie  # noqa: E402
import py_launcher as pl  # noqa: E402


def write(path, data=b''):
    with open(path, 'wb') as f:
        f.write(data)


def quiet(fn, *a, **k):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return fn(*a, **k)


class TestHelpers(unittest.TestCase):
    def test_clean_version(self):
        self.assertEqual(cb.clean_version('3.0.21.0'), '3.0.21')
        self.assertEqual(cb.clean_version('1, 8, 1, 0'), '1.8.1')
        self.assertEqual(cb.clean_version('2.0.0.0'), '2.0')
        self.assertEqual(cb.clean_version('1.8.1b'), '1.8.1b')
        self.assertEqual(cb.clean_version(''), '')

    def test_find_bin_root(self):
        self.assertEqual(cb.find_bin_root(r'C:\X\Bin\Zen\zen.exe'), (r'C:\X\Bin', 'Zen', 'zen.exe'))
        self.assertEqual(cb.find_bin_root(r'C:\X\bin\App\sub\a.exe'), (r'C:\X\bin', 'App', r'sub\a.exe'))
        self.assertEqual(cb.find_bin_root(r'C:\Programmi\Zen\zen.exe'), (None, None, None))
        self.assertEqual(cb.find_bin_root(r'C:\X\Bin\zen.exe'), (None, None, None))

    def test_zip_name(self):
        info = {'name': 'py-VideoLAN', 'soft_version': '3.0.21', 'revision': '16'}
        self.assertEqual(cb.zip_name(info, True), 'py-VideoLAN_3.0.21_win64_rev16.zip')
        self.assertEqual(cb.zip_name(info, False), 'py-VideoLAN_3.0.21_win64_rev16_launcher.zip')
        info['soft_version'] = ''
        self.assertEqual(cb.zip_name(info, True), 'py-VideoLAN_win64_rev16.zip')

    def test_version_file(self):
        text = cb.version_file_text({'name': 'py-Zen', 'revision': '13'})
        self.assertIn("StringStruct('ProductVersion', 'Ini Rev 13')", text)
        self.assertIn("StringStruct('OriginalFilename', 'py-Zen.exe')", text)
        try:
            from PyInstaller.utils.win32 import versioninfo
        except ImportError:
            self.skipTest('PyInstaller non installato')
        vi = eval(text, vars(versioninfo))  # stesso formato letto da --version-file
        self.assertIn('Ini Rev 13', str(vi))


class TestProject(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.app_dir = os.path.join(self.d, 'Root', 'Bin', 'TestApp', 'sub')
        os.makedirs(self.app_dir)
        self.exe = os.path.join(self.app_dir, 'app.exe')
        shutil.copy(sys.executable, self.exe)  # ha icone e informazioni di versione
        write(os.path.join(self.app_dir, 'data.txt'))
        self.projects = os.path.join(self.d, 'py-Software')
        self.out = os.path.join(self.d, 'out')
        os.makedirs(self.out)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def zips(self, source):
        return [os.path.join(self.out, f) for f in os.listdir(self.out)
                if f.endswith('.zip') and f.endswith('.source.zip') == source]

    def dist_zip(self):
        (z,) = self.zips(False)
        return z

    def source_zip(self):
        (z,) = self.zips(True)
        return z

    def clear_out(self):
        for f in os.listdir(self.out):
            os.remove(os.path.join(self.out, f))

    def build(self, target, *extra):
        # --no-compile: l'exe del launcher e' simulato
        name = 'py-' + (extra[extra.index('--name') + 1] if '--name' in extra else 'TestApp')
        write(os.path.join(self.out, name + '.exe'), b'MZ finto')
        return quiet(cb.main, [target, '--projects', self.projects, '--out', self.out, '--no-compile'] + list(extra))

    def test_create_project(self):
        self.assertEqual(self.build(self.exe), 0)
        proj = os.path.join(self.projects, 'py-TestApp')
        ini = os.path.join(proj, 'py-TestApp.ini')
        self.assertEqual(pl.IniRead(ini, 'Setup', 'AppName', ''), 'TestApp')
        self.assertEqual(pl.IniRead(ini, 'FileToRun', 'PathToExe', ''), r'$Bin$\$AppName$\sub\app.exe')
        self.assertEqual(pl.IniRead(ini, 'Version', 'Ini Revision', ''), '1')
        self.assertEqual(pl.IniRead(ini, 'Version', 'Launcher', ''), pl.PY_LAUNCHER_VERSION)
        self.assertEqual(pl.IniRead(ini, 'Version', 'Software', ''), cb.exe_strings(self.exe)['ProductName'])
        self.assertTrue(pl.IniRead(ini, 'Version', 'Soft.Version', ''))
        for key, val in cb.DRAFT_OPTIONS:
            self.assertEqual(pl.IniRead(ini, 'Options', key, ''), val)
        self.assertEqual(pl.IniRead(ini, 'Options', 'RunWait', ''), 'true')  # resto del modello invariato
        with open(os.path.join(proj, 'graphics', 'x-icon.ico'), 'rb') as f:
            self.assertEqual(f.read(), ie.extract_icons(self.exe)[0])
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'py-TestApp.ini')))
        build_ini = os.path.join(proj, 'build.ini')
        self.assertEqual(pl.IniRead(build_ini, 'Build', 'WithBin', ''), 'false')
        self.assertEqual(pl.IniRead(build_ini, 'Build', 'FreeGraphics', ''), 'false')

    def test_existing_project_untouched(self):
        self.build(self.exe)
        ini = os.path.join(self.projects, 'py-TestApp', 'py-TestApp.ini')
        pl.IniWrite(ini, 'Version', 'Ini Revision', '7')
        self.assertEqual(self.build(self.exe), 0)
        self.assertEqual(pl.IniRead(ini, 'Version', 'Ini Revision', ''), '7')

    def test_zip_without_bin(self):
        self.build(self.exe)
        z = self.dist_zip()
        self.assertTrue(z.endswith('_win64_rev1_launcher.zip'))
        names = zipfile.ZipFile(z).namelist()
        for n in ('py-TestApp.exe', 'py-TestApp.ini', 'User/TestApp/', 'Bin/TestApp/',
                  'ReadMe/release.txt', 'ReadMe/py-Launcher_license.txt'):
            self.assertIn(n, names)
        # Bin vuota salvo il txt fisso con le istruzioni
        self.assertEqual([n for n in names if n.startswith('Bin/TestApp/') and not n.endswith('/')],
                         ['Bin/TestApp/' + cb.BIN_README])
        with open(os.path.join(REPO, 'templates', 'bin_readme.txt'), 'rb') as f:
            self.assertEqual(zipfile.ZipFile(z).read('Bin/TestApp/' + cb.BIN_README), f.read())
        release = zipfile.ZipFile(z).read('ReadMe/release.txt').decode('utf-8-sig')
        self.assertIn('Bin\\TestApp\\', release)
        self.assertIn('Bin\\TestApp\\sub\\app.exe', release)  # percorso esatto dell'exe

    def test_exe_in_bin(self):
        info = {'app': 'Chrome', 'path_to_exe': r'$Bin$\$AppName$\Application\chrome.exe'}
        self.assertEqual(cb.exe_in_bin(info), r'Bin\Chrome\Application\chrome.exe')
        info['path_to_exe'] = r'$Java$\bin\javaw.exe'
        self.assertEqual(cb.exe_in_bin(info), '')

    def test_zip_with_bin(self):
        self.build(self.exe, '--with-bin')
        z = self.dist_zip()
        self.assertFalse(z.endswith('_launcher.zip'))
        names = zipfile.ZipFile(z).namelist()
        self.assertIn('Bin/TestApp/sub/app.exe', names)
        self.assertIn('Bin/TestApp/sub/data.txt', names)
        self.assertNotIn('Bin/TestApp/' + cb.BIN_README, names)
        ini = os.path.join(self.projects, 'py-TestApp', 'build.ini')
        self.assertEqual(pl.IniRead(ini, 'Build', 'WithBin', ''), 'true')  # ricordato nel progetto

    def test_with_bin_from_build_ini(self):
        self.build(self.exe, '--with-bin')
        proj = os.path.join(self.projects, 'py-TestApp')
        bindir = os.path.dirname(self.app_dir)
        self.clear_out()
        self.assertEqual(self.build(proj, '--bin', bindir), 0)  # WithBin=true dal build.ini
        self.assertIn('Bin/TestApp/sub/app.exe', zipfile.ZipFile(self.dist_zip()).namelist())
        self.clear_out()
        self.assertEqual(self.build(proj, '--no-bin'), 0)
        self.assertTrue(self.dist_zip().endswith('_launcher.zip'))
        self.assertEqual(self.build(proj), 1)  # WithBin=true ma manca --bin

    def test_source_zip(self):
        self.build(self.exe)
        proj = os.path.join(self.projects, 'py-TestApp')
        os.makedirs(os.path.join(proj, 'files'))
        write(os.path.join(proj, 'files', 'x-default'), b'prefs')
        write(os.path.join(proj, 'graphics', 'x-splash.jpg'), b'jpg')
        self.clear_out()
        self.build(proj)
        z = self.source_zip()
        self.assertEqual(os.path.basename(z), 'py-TestApp_launcher_%s_rev1.source.zip' % pl.PY_LAUNCHER_VERSION)
        names = zipfile.ZipFile(z).namelist()
        for n in ('py-TestApp/py-TestApp.ini', 'py-TestApp/build.ini', 'py-TestApp/files/x-default',
                  'ReadMe/release.txt', 'py-Launcher/py_launcher.py', 'py-Launcher/build_custom.bat',
                  'py-Launcher/tools/custom_build.py', 'py-Launcher/templates/bin_readme.txt'):
            self.assertIn(n, names)
        # FreeGraphics=false: icona e splash esclusi, con le istruzioni
        self.assertFalse([n for n in names if 'graphics' in n])
        self.assertIn('x-icon.ico', zipfile.ZipFile(z).read('ReadMe/release.txt').decode('utf-8-sig'))
        self.assertFalse([n for n in names if n.startswith('Bin/') or n.endswith('.exe')])
        # FreeGraphics=true: inclusi
        pl.IniWrite(os.path.join(proj, 'build.ini'), 'Build', 'FreeGraphics', 'true')
        self.clear_out()
        self.build(proj)
        names = zipfile.ZipFile(self.source_zip()).namelist()
        self.assertIn('py-TestApp/graphics/x-icon.ico', names)
        self.assertIn('py-TestApp/graphics/x-splash.jpg', names)

    def test_build_mozilla_package(self):
        self.build(self.exe)
        proj = os.path.join(self.projects, 'py-TestApp')
        pl.IniWrite(os.path.join(proj, 'build.ini'), 'Build', 'BuildMozilla', 'true')
        fake = os.path.join(self.d, 'build_mozilla.exe')
        write(fake, b'MZ build_mozilla')
        old = cb.build_mozilla_exe
        cb.build_mozilla_exe = lambda compile_ok=True: fake
        try:
            self.clear_out()
            self.assertEqual(self.build(proj), 0)
        finally:
            cb.build_mozilla_exe = old
        z = zipfile.ZipFile(self.dist_zip())
        names = z.namelist()
        self.assertEqual(z.read('Lib/Mozilla/TestApp/build_mozilla.exe'), b'MZ build_mozilla')
        self.assertNotIn('Bin/TestApp/' + cb.BIN_README, names)  # il programma arriva da build_mozilla
        self.assertIn('Bin/TestApp/', names)
        self.assertIn('build_mozilla.exe', z.read('ReadMe/release.txt').decode('utf-8-sig'))
        self.assertIn('py-Launcher/build_mozilla.py', zipfile.ZipFile(self.source_zip()).namelist())

    def test_build_lazarus_package(self):
        self.build(self.exe)
        proj = os.path.join(self.projects, 'py-TestApp')
        pl.IniWrite(os.path.join(proj, 'build.ini'), 'Build', 'BuildLazarus', 'true')
        fake = os.path.join(self.d, 'build_lazarus.exe')
        write(fake, b'MZ build_lazarus')
        old = cb.build_lazarus_exe
        cb.build_lazarus_exe = lambda compile_ok=True: fake
        try:
            self.clear_out()
            self.assertEqual(self.build(proj), 0)
        finally:
            cb.build_lazarus_exe = old
        z = zipfile.ZipFile(self.dist_zip())
        names = z.namelist()
        self.assertEqual(z.read('Lib/Lazarus/build_lazarus.exe'), b'MZ build_lazarus')
        self.assertIn('Lib/', names)
        self.assertNotIn('Lib/Mozilla/', names)
        self.assertNotIn('Bin/TestApp/' + cb.BIN_README, names)
        release = z.read('ReadMe/release.txt').decode('utf-8-sig')
        self.assertIn('Lib\\Lazarus\\build_lazarus.exe', release)
        self.assertIn('SourceForge', release)
        sources = zipfile.ZipFile(self.source_zip()).namelist()
        self.assertIn('py-Launcher/build_lazarus.py', sources)
        self.assertIn('py-Launcher/build_mozilla.py', sources)  # build_lazarus lo importa

    def test_launcher_sources_exist(self):
        for rel in cb.LAUNCHER_SOURCES:
            self.assertTrue(os.path.isfile(os.path.join(REPO, *rel.split('/'))), rel)

    def test_rebuild_from_project_folder(self):
        self.build(self.exe)
        proj = os.path.join(self.projects, 'py-TestApp') + '\\'
        readme = os.path.join(proj, 'ReadMe')
        os.makedirs(readme)
        write(os.path.join(readme, 'software_info_it.txt'))
        for f in os.listdir(self.out):
            os.remove(os.path.join(self.out, f))
        self.assertEqual(self.build(proj), 0)
        z = self.dist_zip()
        self.assertIn('ReadMe/software_info_it.txt', zipfile.ZipFile(z).namelist())
        # --with-bin da progetto senza --bin: errore chiaro
        self.assertEqual(self.build(proj, '--with-bin'), 1)
        bindir = os.path.dirname(self.app_dir)
        self.assertEqual(self.build(proj, '--with-bin', '--bin', bindir), 0)

    def test_options_and_errors(self):
        self.assertEqual(self.build(self.exe, '--name', 'Altro', '--no-zip'), 0)
        self.assertTrue(os.path.isdir(os.path.join(self.projects, 'py-Altro')))
        self.assertEqual(self.build(self.exe, '--name', 'Troppe', '--icon', '99'), 1)
        self.assertEqual(self.build(os.path.join(self.d, 'non-esiste.exe')), 1)
        wrong = os.path.join(self.d, 'SenzaPrefisso')
        os.makedirs(wrong)
        self.assertEqual(self.build(wrong), 1)

    def test_exe_outside_bin(self):
        other = os.path.join(self.d, 'Programmi', 'Zen')
        os.makedirs(other)
        exe = os.path.join(other, 'zen.exe')
        shutil.copy(sys.executable, exe)
        self.assertEqual(self.build(exe, '--name', 'Zen', '--no-zip'), 0)
        ini = os.path.join(self.projects, 'py-Zen', 'py-Zen.ini')
        self.assertEqual(pl.IniRead(ini, 'FileToRun', 'PathToExe', ''), r'$Bin$\$AppName$\zen.exe')


class TestBundledFiles(unittest.TestCase):
    def test_custom_splash_and_xdefault(self):
        d = tempfile.mkdtemp()
        old = getattr(sys, '_MEIPASS', None)
        try:
            self.assertIsNone(pl.bundled_custom_file('x-splash.jpg'))
            default = pl.default_splash_bytes()
            os.makedirs(os.path.join(d, 'custom'))
            with open(os.path.join(d, 'custom', 'x-splash.jpg'), 'wb') as f:
                f.write(b'splash del programma')
            sys._MEIPASS = d
            self.assertEqual(pl.default_splash_bytes(), b'splash del programma')
            self.assertIsNone(pl.bundled_custom_file('x-default'))
            os.remove(os.path.join(d, 'custom', 'x-splash.jpg'))
            self.assertEqual(pl.default_splash_bytes(), default)
        finally:
            if old is None:
                del sys._MEIPASS
            else:
                sys._MEIPASS = old
            shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
