# -*- coding: utf-8 -*-
"""Test di py-Launch (solo libreria standard: python -m unittest)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pylaunch as pl  # noqa: E402


def make(path='C:\\Pack\\py-Test.exe', cmd=None):
    lz = pl.Launcher(path, cmd or [])
    lz.Root = 'C:\\Pack'
    return lz


class TestStrings(unittest.TestCase):
    def test_stringsplit(self):
        self.assertEqual(pl.StringSplit('a|b|c', '|'), ([3, 'a', 'b', 'c'], 0))
        self.assertEqual(pl.StringSplit('abc', '|'), ([1, 'abc'], 1))
        self.assertEqual(pl.StringSplit('..\\..\\Bin', '..', 1), ([3, '', '\\', '\\Bin'], 0))

    def test_instr_replace(self):
        self.assertEqual(pl.StringInStr('C:\\a\\b', '\\', 0, -1), 5)
        self.assertEqual(pl.StringInStr('ABC', 'b'), 2)
        self.assertEqual(pl.StringInStr('ABC', 'b', 1), 0)
        self.assertEqual(pl.StringReplace('aXbxc', 'x', '-'), 'a-b-c')
        self.assertEqual(pl.StringReplace('aXbxc', 'x', '-', 0, 1), 'aXb-c')

    def test_isint_fidelity(self):
        self.assertFalse(pl.IsInt('3'))
        self.assertTrue(pl.IsInt(3))

    def test_cmdline(self):
        self.assertEqual(pl.autoit_cmdline_args('"C:\\x y\\a.exe" -p "b c" d'),
                         ['C:\\x y\\a.exe', '-p', 'b c', 'd'])


class TestPaths(unittest.TestCase):
    def test_fullpath(self):
        lz = make()
        self.assertEqual(lz._FullPath('.\\Bin'), 'C:\\Pack\\Bin')
        self.assertEqual(lz._FullPath('\\Data'), 'C:\\Data')
        self.assertEqual(lz._FullPath('..\\Other', 'C:\\A\\B'), 'C:\\A\\Other')
        self.assertEqual(lz._FullPath('..\\..\\Other', 'C:\\A\\B'), 'C:\\Other')
        self.assertEqual(lz._FullPath('..', 'C:\\A\\B'), 'C:\\A')
        self.assertEqual(lz._FullPath('D:\\x'), 'D:\\x')
        self.assertEqual(lz._FullPath('\\\\srv\\share'), '\\\\srv\\share')
        self.assertEqual(lz._FullPath(''), '')
        with self.assertRaises(pl._Exit) as cm:
            lz._FullPath('..\\..\\..\\x', 'C:\\A')
        self.assertEqual(cm.exception.code, 10)

    def test_fileinfo(self):
        lz = make()
        self.assertEqual(lz._FileInfo('C:\\a\\b.c.txt', 0), 'C:\\a')
        self.assertEqual(lz._FileInfo('C:\\a\\b.c.txt', 1), 'b.c.txt')
        self.assertEqual(lz._FileInfo('C:\\a\\b.c.txt', 2), 'b.c')
        self.assertEqual(lz._FileInfo('C:\\a\\b.c.txt', 3), 'txt')
        self.assertEqual(lz._FileInfo('noslash', 0), '')
        self.assertEqual(lz._NormalPath('C:/a//b\\\\c\\'), 'C:\\a\\b\\c')

    def test_fullpathplus(self):
        lz = make()
        self.assertEqual(lz._FullPathPlus('.\\a b|"'), '"C:\\Pack\\a b"')
        self.assertEqual(lz._FullPathPlus('.\\a|/'), 'C:/Pack/a')
        self.assertEqual(lz._FullPathPlus('.\\a|\\\\'), 'C:\\\\Pack\\\\a')
        self.assertEqual(lz._FullPathPlus('x|y|='), 'x|y')
        self.assertEqual(lz._FullPathPlus('.\\a b|%20'), 'C:\\Pack\\a%20b')

    def test_pathencode(self):
        self.assertEqual(pl.Launcher._PathEncode('C:\\\u00e0 b'), 'C:\\%C3%A0%20b')


class TestExpansion(unittest.TestCase):
    def test_vars_macros_env(self):
        lz = make()
        lz.Bin = 'C:\\Pack\\Bin'
        lz.AppName = 'Foo'
        os.environ['PYL_TEST'] = 'E'
        self.assertEqual(lz.X('$Bin$\\$AppName$\\$appname$.exe'), 'C:\\Pack\\Bin\\Foo\\Foo.exe')
        self.assertEqual(lz.X('%PYL_TEST%-%NOPE_XYZ%'), 'E-%NOPE_XYZ%')
        self.assertEqual(lz.X('@ScriptDir@'), 'C:\\Pack')
        self.assertEqual(lz.X('a$$b@@c'), 'a$b@c')
        self.assertEqual(lz.X('mail@host.com'), 'mail@host.com')
        lz.py_expand = False
        self.assertEqual(lz.X('$Bin$'), '$Bin$')


class TestIniResolution(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for v in ('PYCONFIG', 'XCONFIG'):
            os.environ.pop(v, None)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _l(self, name):
        lz = pl.Launcher(os.path.join(self.d, name), [])
        lz.ScriptName = lz._FileInfo(lz.py_script_full_path, 2)
        return lz

    def test_priority(self):
        open(os.path.join(self.d, 'X-App.ini'), 'w').close()
        self.assertTrue(self._l('py-App.exe').resolve_script_ini().endswith('\\X-App.ini'))
        self.assertTrue(self._l('X-App.exe').resolve_script_ini().endswith('\\X-App.ini'))
        open(os.path.join(self.d, 'py-App.ini'), 'w').close()
        self.assertTrue(self._l('PY-App.exe').resolve_script_ini().endswith('\\py-App.ini'))
        self.assertTrue(self._l('X-App.exe').resolve_script_ini().endswith('\\py-App.ini'))

    def test_missing_uses_own_name(self):
        self.assertTrue(self._l('py-Nuovo.exe').resolve_script_ini().endswith('\\py-Nuovo.ini'))

    def test_env(self):
        os.environ['XCONFIG'] = 'x.ini'
        self.assertEqual(self._l('py-A.exe').resolve_script_ini(), 'x.ini')
        os.environ['PYCONFIG'] = 'p.ini'
        self.assertEqual(self._l('py-A.exe').resolve_script_ini(), 'p.ini')
        os.environ.pop('PYCONFIG')
        os.environ.pop('XCONFIG')

    def test_switches(self):
        self.assertTrue(pl.Launcher.is_config_switch('--py-launcher-config=a.ini'))
        self.assertTrue(pl.Launcher.is_config_switch('--py-launch-config=a.ini'))
        self.assertTrue(pl.Launcher.is_config_switch('--X-Launcher-Config=a.ini'))
        self.assertFalse(pl.Launcher.is_config_switch('--other'))

    def test_global_config(self):
        # py-Launch.cfg, poi py-Launcher.cfg (1.2.x), poi X-Launcher.cfg, poi l'INI del programma
        lz = self._l('py-A.exe')
        lz.ScriptIni = os.path.join(self.d, 'py-A.ini')
        self.assertEqual(lz.global_config(), lz.ScriptIni)
        for name in ('X-Launcher.cfg', 'py-Launcher.cfg', 'py-Launch.cfg'):
            open(os.path.join(self.d, name), 'w').close()
            self.assertEqual(os.path.basename(lz.global_config()), name)


class TestFileFunctions(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.lz = make()
        self.lz.Root = self.d

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def p(self, *a):
        return os.path.join(self.d, *a)

    def test_filechangedir_no_drive_env(self):
        # come AutoIt: non deve toccare la variabile nascosta "=C:" ereditata dal programma
        import ctypes
        get = ctypes.windll.kernel32.GetEnvironmentVariableW
        drive = '=' + self.d[:2].upper()
        before = ctypes.create_unicode_buffer(1024)
        get(drive, before, 1024)
        old = os.getcwd()
        try:
            self.assertEqual(pl.FileChangeDir(self.d), 1)
            self.assertEqual(os.path.normcase(os.getcwd()), os.path.normcase(self.d))
            after = ctypes.create_unicode_buffer(1024)
            get(drive, after, 1024)
            self.assertEqual(after.value, before.value)
            self.assertEqual(pl.FileChangeDir(self.p('non-esiste')), 0)
        finally:
            os.chdir(old)

    def test_string_replace(self):
        f = self.p('prefs.js')
        with open(f, 'wb') as h:
            h.write(b'user_pref("a", "OLD");\r\nother\r\n\r\n\r\n')
        self.lz._StringReplace(f, 'user_pref("a", "', '");', 'NEW')
        with open(f, 'rb') as h:
            self.assertEqual(h.read(), b'user_pref("a", "NEW");\r\nother\r\n')

    def test_write_to_pref(self):
        f = self.p('p.js')
        self.lz._WriteToPref(f, 'user_pref("', '", ', ');', 'x', '1')
        self.lz._WriteToPref(f, 'user_pref("', '", ', ');', 'x', '2')
        self.lz._WriteToPref(f, 'user_pref("', '", ', ');', 'y', '3')
        with open(f, 'rb') as h:
            self.assertEqual(h.read(), b'user_pref("x", 2);\r\nuser_pref("y", 3);\r\n')

    def test_write_to_file(self):
        f = self.p('w.txt')
        self.lz._WriteToFile(f, 'Line3', 'tre')
        self.lz._WriteToFile(f, 'Line1', 'uno')
        self.lz._WriteToFile(f, 'EOF', 'fine')
        with open(f, 'rb') as h:
            self.assertEqual(h.read(), b'uno\r\n\r\ntre\r\nfine\r\n')

    def test_fix_drive_letter(self):
        f = self.p('cfg.txt')
        with open(f, 'wb') as h:
            h.write(b'path=E:\\x\r\nurl=F:/y\r\nlow=e:\\z\r\n')
        self.lz._FixDriveLetter(f, 'Q:\\Pack')
        with open(f, 'rb') as h:
            self.assertEqual(h.read(), b'path=Q:\\x\r\nurl=Q:/y\r\nlow=e:\\z\r\n')

    def test_file_copy_move_dir(self):
        os.makedirs(self.p('src', 'sub'))
        for n in ('a.txt', 'b.txt', 'c.log'):
            open(self.p('src', n), 'w').close()
        self.lz._FileCopy('.\\src\\a.txt;b.txt|.\\dst\\')
        # FEDELTA': con piu' file il primo non viene copiato (bug originale)
        self.assertFalse(os.path.exists(self.p('dst', 'a.txt')))
        self.assertTrue(os.path.exists(self.p('dst', 'b.txt')))
        self.lz._FileCopy('.\\src\\a.txt|.\\dst\\')
        self.assertTrue(os.path.exists(self.p('dst', 'a.txt')))
        self.assertEqual(pl.FileCopy(self.p('src', '*.log'), self.p('dst'), 0), 1)
        self.assertTrue(os.path.exists(self.p('dst', 'c.log')))
        self.assertEqual(pl.DirCopy(self.p('src'), self.p('dst')), 0)  # esiste e flag 0
        self.assertEqual(pl.DirCopy(self.p('src'), self.p('copy')), 1)
        self.assertTrue(os.path.isdir(self.p('copy', 'sub')))
        self.lz._DirRemove('.\\copy\\sub|e')
        self.assertFalse(os.path.exists(self.p('copy', 'sub')))
        self.lz._FileDelete('.\\dst\\a.txt;b.txt')
        self.assertFalse(os.path.exists(self.p('dst', 'a.txt')))
        self.lz._DirCreate('.\\n1\\x;y|.\\n2')
        for d in (('n1', 'x'), ('n1', 'y'), ('n2',)):
            self.assertTrue(os.path.isdir(self.p(*d)), d)

    def test_regexp_replace(self):
        f = self.p('r.txt')
        with open(f, 'wb') as h:
            h.write(b'path=C:\\old\\dir\r\n')
        self.lz.Home = 'D:\\new'
        self.lz._StringRegExpReplace(f, '(path=).*#\\1{$Home$}', '#')
        with open(f, 'rb') as h:
            # PCRE come in AutoIt: '.' comprende anche \r
            self.assertEqual(h.read(), b'path=D:\\new\n')

    def test_image_size(self):
        f = self.p('s.jpg')
        with open(f, 'wb') as h:
            h.write(pl.default_splash_bytes())
        size = self.lz._ImageGetSize(f)
        self.assertIsInstance(size, list)
        self.assertTrue(size[0] > 0 and size[1] > 0)


class TestIntegration(unittest.TestCase):
    """Avvio reale: copia del launcher come py-Test.py, INI X-Test.ini."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, 'Bin', 'App'))
        shutil.copy(os.path.join(os.environ['WINDIR'], 'System32', 'whoami.exe'),
                    os.path.join(self.d, 'Bin', 'App', 'PyLTestApp.exe'))
        shutil.copy(os.path.join(ROOT, 'pylaunch.py'), os.path.join(self.d, 'py-Test.py'))
        ini = '\r\n'.join([
            '[Setup]', 'AppName=App',
            '[FileToRun]', 'PathToExe=$Bin$\\$AppName$\\PyLTestApp.exe', 'Parameters=/user',
            '[Options]', 'ShowSplash=false', 'ShowTrayTip=false', 'Java=false', 'Debug=true',
            # HideShellWindow=true usa "cmd /c" che, con piu' di due virgolette,
            # rovina la riga di comando: stesso comportamento dell'originale.
            'FirstRun=true', 'DeleteTemp=false', 'HideShellWindow=false',
            '[FirstRunOperations]', 'DirCreate=$Home$\\FirstRun',
            '[Environment]', 'PYL_VAR=$Home$\\x|/',
            '[Functions]', 'FileCreate=$Home$\\created.txt',
            '[WriteToIni=$Home$\\out.ini]', 'Sez|Chiave=$Bin$|"',
            '[RunAfter]', 'FileCopy=$Home$\\created.txt|$Home$\\after.txt',
        ]) + '\r\n'
        with open(os.path.join(self.d, 'X-Test.ini'), 'w', encoding='cp1252', newline='') as f:
            f.write(ini)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_full_run(self):
        env = dict(os.environ)
        env.pop('PYCONFIG', None)
        env.pop('XCONFIG', None)
        r = subprocess.run([sys.executable, os.path.join(self.d, 'py-Test.py'), 'arg uno', '-x'],
                           env=env, timeout=60)
        self.assertEqual(r.returncode, 0)
        home = os.path.join(self.d, 'User')
        self.assertTrue(os.path.isdir(os.path.join(home, 'FirstRun')))
        self.assertTrue(os.path.exists(os.path.join(home, 'created.txt')))
        self.assertTrue(os.path.exists(os.path.join(home, 'after.txt')))
        self.assertEqual(pl.IniRead(os.path.join(home, 'out.ini'), 'Sez', 'Chiave', ''),
                         os.path.join(self.d, 'Bin'))
        log = os.path.join(self.d, 'py-Test.log')
        exe = os.path.join(self.d, 'Bin', 'App', 'PyLTestApp.exe')
        self.assertEqual(pl.IniRead(log, 'FileToRun', 'StringToExe', ''),
                         '"' + exe + '" /user "arg uno" -x')
        self.assertEqual(pl.IniRead(log, 'Environment', 'PYL_VAR', ''),
                         os.path.join(home, 'x').replace('\\', '/'))
        self.assertEqual(pl.IniRead(os.path.join(self.d, 'X-Test.ini'), 'Options', 'FirstRun', ''), 'false')
        with open(os.path.join(self.d, 'py-Test.dbg'), encoding='mbcs') as f:
            dbg = f.read()
        self.assertIn('=== application started', dbg)
        self.assertIn('=== application ended', dbg)

    def test_missing_exe_exit_2(self):
        # PathToExe inesistente -> due MsgBox: si verifica solo il percorso di
        # codice (_Exit 2) senza aprire finestre.
        lz = pl.Launcher(os.path.join(self.d, 'py-Test.exe'), [])
        lz.Root = self.d
        self.assertEqual(lz._RunWait('.\\nonexistent.exe', self.d), 3)

    def test_first_run_error_text(self):
        lz = pl.Launcher(os.path.join(self.d, 'py-Test.exe'), [])
        self.assertEqual(lz._FirstRunErrorText(), '')  # nessun RunFile eseguito
        # RunFile inesistente (Lib del pacchetto non copiata)
        tool = os.path.join(self.d, 'Lib', 'App', 'build_app.exe')
        self.assertEqual(lz._RunWait(tool + '|--dest x', self.d), 3)
        self.assertIn('File non trovato:\r\n' + tool, lz._FirstRunErrorText())
        self.assertIn('Lib', lz._FirstRunErrorText(False))
        # build_app uscito con un codice noto
        lz.py_last_run = (tool, 5, 0)
        self.assertEqual(lz._FirstRunErrorText(),
                         'build_app.exe è terminato con codice 5:\r\nprogramma aperto: chiudilo e riprova')
        lz.py_last_run = (tool, 2, 0)
        self.assertIn('download failed', lz._FirstRunErrorText(False))
        # altro programma: solo il codice
        cmd = os.path.join(os.environ['WINDIR'], 'System32', 'cmd.exe')
        self.assertEqual(lz._RunWait(cmd + '|/c exit 7', self.d), 4)
        self.assertEqual(lz._FirstRunErrorText(), 'cmd.exe è terminato con codice 7')


if __name__ == '__main__':
    unittest.main()
