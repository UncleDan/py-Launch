# -*- coding: utf-8 -*-
"""Crea lo zip di release di py-Launcher.

Uso:  python tools\\package_release.py VERSIONE [EXE] [CARTELLA_OUTPUT]

Il contenuto ricalca lo zip originale X-Launcher_1.5.4.zip, adattato a
py-Launcher:

    X-Launcher_1.5.4.zip                py-Launcher_<versione>.zip
    --------------------                --------------------------
    X-Launcher.exe                      py-Launcher.exe
    X-Launcher.ini (INI predefinito)    py-Launcher.ini (stesso INI, byte per byte)
    Backups|Bin|Documents|Downloads|    stesse cartelle vuote, con
      User\\Software_1, Software_2        Software_1 e Software_2
    Lib\\GTK, Lib\\Java                   Lib\\GTK, Lib\\Java
    ReadMe\\ authors, credits            ReadMe\\CREDITS.md
    ReadMe\\ wpp_info                    ReadMe\\README.md, README.en.md
    ReadMe\\ x-launcher_changelog        ReadMe\\CHANGELOG.md
    ReadMe\\ GPL-en.txt                  ReadMe\\LICENSE.txt (GPL v2)
    ReadMe\\ license (winPenPack)        -- (non applicabile: py-Launcher e' solo GPL)
    _source\\ *.au3, graphics\\           _source\\ py_launcher.py, build.bat, icone, test
    _tutorials\\ manuali PDF             -- (manuali dell'originale, non ridistribuiti)
"""
import os
import sys
import time
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SKELETON = [
    'Backups/Software_1/', 'Backups/Software_2/',
    'Bin/Software_1/', 'Bin/Software_2/',
    'Documents/Software_1/', 'Documents/Software_2/',
    'Downloads/Software_1/', 'Downloads/Software_2/',
    'Lib/GTK/', 'Lib/Java/',
    'User/Software_1/', 'User/Software_2/',
]

README_FILES = {  # nome nello zip: file del repository
    'ReadMe/README.md': 'README.md',
    'ReadMe/README.en.md': 'README.en.md',
    'ReadMe/CREDITS.md': 'CREDITS.md',
    'ReadMe/CHANGELOG.md': 'CHANGELOG.md',
    'ReadMe/LICENSE.txt': 'LICENSE',
}

SOURCE_FILES = [
    'py_launcher.py', 'build.bat', 'requirements-build.txt', 'version_info.txt',
    'tests/test_py_launcher.py', 'tools/package_release.py',
]
SOURCE_DIRS = ['icon', 'alternative-icons']


def dirs_of(path):
    """Tutte le cartelle che contengono path ('a/b/c.txt' -> 'a/', 'a/b/')."""
    parts = path.rstrip('/').split('/')[:-1]
    return ['/'.join(parts[:i + 1]) + '/' for i in range(len(parts))]


def default_ini():
    sys.path.insert(0, REPO)
    import py_launcher
    return py_launcher.DEFAULT_INI


def build(version, exe, outdir):
    entries = []  # (nome nello zip, bytes oppure None per le cartelle)
    entries.append(('py-Launcher.exe', open(exe, 'rb').read()))
    entries.append(('py-Launcher.ini', default_ini()))
    for d in SKELETON:
        entries.append((d, None))
    for name, src in README_FILES.items():
        entries.append((name, open(os.path.join(REPO, src), 'rb').read()))
    for src in SOURCE_FILES:
        entries.append(('_source/' + src, open(os.path.join(REPO, src), 'rb').read()))
    for d in SOURCE_DIRS:
        for f in sorted(os.listdir(os.path.join(REPO, d))):
            entries.append(('_source/%s/%s' % (d, f), open(os.path.join(REPO, d, f), 'rb').read()))

    names = {n for n, _ in entries}
    for n, _ in list(entries):
        for d in dirs_of(n):
            if d not in names:
                names.add(d)
                entries.append((d, None))
    entries.sort(key=lambda e: e[0].lower())

    os.makedirs(outdir, exist_ok=True)
    zpath = os.path.join(outdir, 'py-Launcher_%s.zip' % version)
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in entries:
            if data is None:  # cartella
                zi = zipfile.ZipInfo(name, time.localtime()[:6])
                zi.external_attr = 0x10  # attributo MS-DOS "directory"
                z.writestr(zi, b'')
            else:
                z.writestr(name, data)
    return zpath


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    version = sys.argv[1]
    exe = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, 'dist', 'py-Launcher.exe')
    outdir = sys.argv[3] if len(sys.argv) > 3 else os.path.join(REPO, 'dist')
    print(build(version, exe, outdir))
    return 0


if __name__ == '__main__':
    sys.exit(main())
