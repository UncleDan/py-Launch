# -*- coding: utf-8 -*-
"""Build personalizzato di py-Launcher per un programma (come i launcher wPP).

Uso (di solito tramite build_custom.bat):

    python tools\\custom_build.py <programma.exe | cartella progetto> [opzioni]

Con un eseguibile crea, se non esiste, la cartella progetto py-<AppName>:

    py-<AppName>\\py-<AppName>.ini      INI del programma (bozza da completare)
    py-<AppName>\\graphics\\x-icon.ico   icona estratta dall'eseguibile
    py-<AppName>\\graphics\\x-splash.jpg (facoltativo) splash del programma
    py-<AppName>\\files\\x-default       (facoltativo) file copiato in Temp all'avvio
    py-<AppName>\\ReadMe\\*              (facoltativo) note aggiunte allo zip

poi compila il launcher con quell'icona, lo splash e x-default, e con le
proprieta' dell'exe prese dall'INI (come wPP: "Ini Rev N"). Con una cartella
progetto ricompila soltanto.

Opzioni:
  --name NOME      AppName (predefinito: la cartella sotto Bin, altrimenti la
                   cartella dell'eseguibile)
  --icon N         usa l'icona N dell'eseguibile (predefinita 1)
  --projects DIR   dove creare i progetti (predefinita ..\\py-Software accanto a
                   py-Launcher, se esiste, altrimenti launchers\\)
  --bin DIR        cartella del programma da mettere in Bin\\<AppName> nello zip
                   (con un eseguibile e' la sua cartella sotto Bin)
  --with-bin       include il programma nello zip: SOLO se la licenza permette
                   di ridistribuirlo (open source, freeware ridistribuibile)
  --no-zip         crea solo exe e INI
  --no-compile     non compila (prepara solo il progetto e lo zip, per i test)
  --out DIR        cartella di uscita (predefinita dist\\custom)
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import datetime
import os
import shutil
import subprocess
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import py_launcher as pl  # noqa: E402
import py_iconextract as ie  # noqa: E402

PREFIX = 'py-'

# Opzioni della bozza di INI, come negli INI winPenPack dei programmi
# (per esempio X-VideoLAN.ini): niente Java, niente log di debug, programma
# lanciato direttamente (HideShellWindow=true usa cmd /c), una sola istanza.
DRAFT_OPTIONS = [
    ('MultipleIstances', 'false'),
    ('ShowSplash', 'false'),
    ('HideShellWindow', 'false'),
    ('Java', 'false'),
    ('Debug', 'false'),
]


class BuildError(Exception):
    pass


# --- Informazioni di versione dell'eseguibile del programma --------------------

_ver = ctypes.WinDLL('version')
_ver.GetFileVersionInfoSizeW.argtypes = [wt.LPCWSTR, ctypes.c_void_p]
_ver.GetFileVersionInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p]
_ver.VerQueryValueW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wt.UINT)]


def exe_strings(path):
    """ProductName, CompanyName, ProductVersion, FileVersion... dell'exe."""
    size = _ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return {}
    buf = ctypes.create_string_buffer(size)
    if not _ver.GetFileVersionInfoW(path, 0, size, buf):
        return {}
    ptr, ln = ctypes.c_void_p(), wt.UINT()
    langs = []
    if _ver.VerQueryValueW(buf, '\\VarFileInfo\\Translation', ctypes.byref(ptr), ctypes.byref(ln)) and ln.value:
        arr = ctypes.cast(ptr, ctypes.POINTER(wt.WORD * (ln.value // 2))).contents
        langs = ['%04x%04x' % (arr[i], arr[i + 1]) for i in range(0, len(arr) - 1, 2)]
    langs += ['040904b0', '040904e4', '041004b0']
    out = {}
    for field in ('ProductName', 'CompanyName', 'ProductVersion', 'FileVersion', 'FileDescription', 'LegalCopyright'):
        for lang in langs:
            if _ver.VerQueryValueW(buf, '\\StringFileInfo\\%s\\%s' % (lang, field), ctypes.byref(ptr), ctypes.byref(ln)) and ln.value:
                val = ctypes.wstring_at(ptr, ln.value).rstrip('\0').strip()
                if val:
                    out[field] = val
                    break
    return out


def clean_version(v):
    """'3.0.21.0' -> '3.0.21', '1, 8, 1, 0' -> '1.8.1'; vuoto se non e' una versione."""
    v = (v or '').replace(',', '.').replace(' ', '')
    parts = [p for p in v.split('.') if p != '']
    if not parts or not all(p.isdigit() for p in parts):
        return v
    while len(parts) > 2 and parts[-1] == '0':
        parts.pop()
    return '.'.join(str(int(p)) for p in parts)


# --- Progetto -----------------------------------------------------------------

def find_bin_root(exe):
    """(cartella Bin, AppName, percorso relativo dell'exe) se l'exe sta in
    ...\\Bin\\<AppName>\\..., altrimenti (None, None, None)."""
    parts = os.path.abspath(exe).split(os.sep)
    for i in range(len(parts) - 2, 0, -1):
        if parts[i].lower() == 'bin' and i + 2 < len(parts):
            return os.sep.join(parts[:i + 1]), parts[i + 1], os.sep.join(parts[i + 2:])
    return None, None, None


def default_projects_dir():
    sibling = os.path.join(os.path.dirname(REPO), 'py-Software')
    if os.path.isdir(sibling):
        return sibling
    return os.path.join(REPO, 'launchers')


def ini_header(app, info, today):
    lines = [
        ';--------------------------------------------------------------------------------',
        '; py-PenPack Project - py-Software collection',
        '; py-Launcher %s - https://github.com/UncleDan/py-Launcher' % pl.PY_LAUNCHER_VERSION,
        ';',
        '; Launcher released under the GNU General Public License v2.',
        '; Clone of X-Launcher 1.5.4 (c) Gabriele Tittonel and winPenPack Development Team',
        ';--------------------------------------------------------------------------------',
        '[Version]',
        'Ini Author=',
        'Ini Revision=1',
        'Ini Rev.Author=',
        'Ini Date=' + today,
        'Ini Locale=it',
        'Software=' + info.get('ProductName', app),
        'Soft.Author=' + info.get('CompanyName', ''),
        'Soft.Version=' + clean_version(info.get('ProductVersion') or info.get('FileVersion', '')),
        'Web=',
        'Launcher=' + pl.PY_LAUNCHER_VERSION,
        'System=',
        '',
        '[Group]',
        'Category=',
        'Sub Category=',
        'License=',
        ';--------------------------------------------------------------------------------',
        '',
    ]
    return '\r\n'.join(lines).encode('mbcs', 'replace')


def create_project(exe, projects, name=None, icon_index=1, today=None):
    """Crea py-<AppName> da un eseguibile. Restituisce (cartella, cartella programma)."""
    exe = os.path.abspath(exe)
    if not os.path.isfile(exe):
        raise BuildError('Eseguibile non trovato: "%s".' % exe)
    bin_root, app, rel = find_bin_root(exe)
    if app is None:
        app = os.path.basename(os.path.dirname(exe))
        rel = os.path.basename(exe)
        program_dir = os.path.dirname(exe)
        print('Avviso: "%s" non e\' in una cartella Bin\\<Nome>\\: il programma andra\' '
              'copiato in Bin\\%s\\ accanto al launcher.' % (exe, name or app))
    else:
        program_dir = os.path.join(bin_root, app)
    if name:
        app = name
    project = os.path.join(projects, PREFIX + app)
    if os.path.exists(project):
        print('Il progetto "%s" esiste gia\': non lo modifico, ricompilo soltanto.' % project)
        return project, program_dir

    icons = ie.extract_icons(exe)
    os.makedirs(os.path.join(project, 'graphics'))
    ico = os.path.join(project, 'graphics', 'x-icon.ico')
    if icons:
        if not 1 <= icon_index <= len(icons):
            raise BuildError('L\'eseguibile ha %d icone: --icon %d non valido.' % (len(icons), icon_index))
        with open(ico, 'wb') as f:
            f.write(icons[icon_index - 1])
    else:
        print('Avviso: nessuna icona in "%s": uso icon\\default.ico.' % exe)
        shutil.copy(os.path.join(REPO, 'icon', 'default.ico'), ico)

    today = today or datetime.date.today().strftime('%d/%m/%Y')
    ini = os.path.join(project, PREFIX + app + '.ini')
    with open(ini, 'wb') as f:
        f.write(ini_header(app, exe_strings(exe), today) + pl.DEFAULT_INI)
    pl.IniWrite(ini, 'Setup', 'AppName', app)
    pl.IniWrite(ini, 'FileToRun', 'PathToExe', '$Bin$\\$AppName$\\' + rel)
    # L'INI predefinito di X-Launcher e' un esempio (Java, Debug e cmd /c
    # attivi): per un programma si parte dalle opzioni degli INI wPP reali.
    for key, val in DRAFT_OPTIONS:
        pl.IniWrite(ini, 'Options', key, val)
    print('Progetto creato: "%s".' % project)
    return project, program_dir


def read_project(project):
    project = os.path.abspath(project.rstrip('\\/'))
    base = os.path.basename(project)
    if not base.lower().startswith(PREFIX):
        raise BuildError('La cartella progetto deve chiamarsi %s<Nome>: "%s".' % (PREFIX, project))
    name = PREFIX + base[len(PREFIX):]
    ini = os.path.join(project, name + '.ini')
    if not os.path.isfile(ini):
        raise BuildError('INI del progetto non trovato: "%s".' % ini)
    get = lambda s, k: pl.IniRead(ini, s, k, '').strip()  # noqa: E731
    info = {
        'project': project, 'name': name, 'ini': ini,
        'app': get('Setup', 'AppName') or base[len(PREFIX):],
        'software': get('Version', 'Software'),
        'soft_author': get('Version', 'Soft.Author'),
        'soft_version': get('Version', 'Soft.Version'),
        'revision': get('Version', 'Ini Revision') or '1',
        'web': get('Version', 'Web'),
        'license': get('Group', 'License'),
        'path_to_exe': get('FileToRun', 'PathToExe'),
        'icon': os.path.join(project, 'graphics', 'x-icon.ico'),
        'splash': os.path.join(project, 'graphics', 'x-splash.jpg'),
        'xdefault': os.path.join(project, 'files', 'x-default'),
        'readme': os.path.join(project, 'ReadMe'),
    }
    if not os.path.isfile(info['icon']):
        info['icon'] = os.path.join(REPO, 'icon', 'default.ico')
    return info


# --- Compilazione -------------------------------------------------------------

def version_file_text(info):
    v = [int(x) for x in clean_version(pl.PY_LAUNCHER_VERSION).split('.') if x.isdigit()]
    v = (v + [0, 0, 0, 0])[:4]
    s = lambda t: t.replace('\\', '\\\\').replace("'", "\\'")  # noqa: E731
    fields = [
        ('CompanyName', 'py-PenPack'),
        ('FileDescription', 'py-PenPack %s Launcher' % info['name']),
        ('FileVersion', '%d.%d.%d.%d' % tuple(v)),
        ('InternalName', info['name']),
        ('LegalCopyright', 'GNU General Public License v2'),
        ('OriginalFilename', info['name'] + '.exe'),
        ('ProductName', 'py-PenPack ' + info['name']),
        ('ProductVersion', 'Ini Rev ' + info['revision']),
        ('Comments', 'py-Launcher %s - https://github.com/UncleDan/py-Launcher' % pl.PY_LAUNCHER_VERSION),
    ]
    rows = ',\n'.join("        StringStruct('%s', '%s')" % (k, s(val)) for k, val in fields)
    return ('VSVersionInfo(\n  ffi=FixedFileInfo(filevers=(%d, %d, %d, %d), prodvers=(%d, %d, %d, %d),\n'
            '    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n'
            '  kids=[\n    StringFileInfo([\n      StringTable(\'041004B0\', [\n%s\n      ])\n    ]),\n'
            '    VarFileInfo([VarStruct(\'Translation\', [0x0410, 1200])])\n  ]\n)\n') % (tuple(v) + tuple(v) + (rows,))


def compile_launcher(info, outdir):
    work = os.path.join(REPO, 'build', 'custom', info['name'])
    os.makedirs(work, exist_ok=True)
    vfile = os.path.join(work, 'version_info.txt')
    with open(vfile, 'w', encoding='utf-8') as f:
        f.write(version_file_text(info))
    cmd = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed', '--noupx',
           '--name', info['name'], '--icon', info['icon'], '--version-file', vfile,
           '--distpath', outdir, '--workpath', work, '--specpath', work]
    for key in ('splash', 'xdefault'):
        if os.path.isfile(info[key]):
            cmd += ['--add-data', info[key] + os.pathsep + 'custom']
    cmd.append(os.path.join(REPO, 'py_launcher.py'))
    print('Compilazione di %s.exe...' % info['name'])
    if subprocess.run(cmd).returncode != 0:
        raise BuildError('Compilazione non riuscita.')


# --- Zip come gli X-Software di wPP --------------------------------------------

def exe_in_bin(info):
    """Percorso dell'exe nel pacchetto (Bin\\<App>\\...), se PathToExe lo indica."""
    exe = info.get('path_to_exe', '')
    prefix = '$bin$\\$appname$\\'
    if exe.lower().startswith(prefix) and len(exe) > len(prefix):
        return 'Bin\\%s\\%s' % (info['app'], exe[len(prefix):])
    return ''


def release_txt(info, with_bin, today):
    title = '%s %s [rev %s]' % (info['name'], info['soft_version'], info['revision'])
    lines = [
        '---------------------------------------------------------------------',
        'py-PenPack Project - py-Software collection',
        'https://github.com/UncleDan/py-Software',
        '---------------------------------------------------------------------',
        '',
        '=====================================================================',
        title.replace('  ', ' '),
        'Original software: ' + (info['software'] or info['app']),
        'Original software Author: ' + info['soft_author'],
        'Original software Home: ' + info['web'],
        'Original software license: ' + info['license'],
        'Launcher: py-Launcher %s (GNU General Public License v2)' % pl.PY_LAUNCHER_VERSION,
        'Released on: ' + today,
        '=====================================================================',
        '',
    ]
    if not with_bin:
        exe = exe_in_bin(info)
        lines += [
            'Questo pacchetto contiene solo il launcher: copiare il programma in',
            '  Bin\\%s\\' % info['app'],
        ] + (['in modo che ci sia', '  ' + exe] if exe else []) + [
            'e avviarlo con %s.exe.' % info['name'],
            '',
            'This package contains the launcher only: copy the program into',
            '  Bin\\%s\\' % info['app'],
        ] + (['so that there is', '  ' + exe] if exe else []) + [
            'and start it with %s.exe.' % info['name'],
            '',
        ]
    return '\r\n'.join(lines).encode('utf-8-sig')


def zip_name(info, with_bin):
    parts = [info['name']]
    if info['soft_version']:
        parts.append(info['soft_version'])
    parts += ['win64', 'rev' + info['revision']]
    if not with_bin:
        parts.append('launcher')
    return '_'.join(parts) + '.zip'


def make_zip(info, exe, outdir, with_bin, program_dir, today):
    app = info['app']
    entries = [(info['name'] + '.exe', exe), (info['name'] + '.ini', info['ini'])]
    dirs = ['User/%s/' % app, 'ReadMe/']
    if with_bin:
        if not program_dir or not os.path.isdir(program_dir):
            raise BuildError('Per --with-bin serve la cartella del programma (--bin): "%s".' % program_dir)
        for base, subdirs, files in os.walk(program_dir):
            rel = os.path.relpath(base, program_dir).replace('\\', '/')
            prefix = 'Bin/%s/' % app + ('' if rel == '.' else rel + '/')
            dirs.append(prefix)
            for f in files:
                entries.append((prefix + f, os.path.join(base, f)))
    else:
        dirs.append('Bin/%s/' % app)
    if os.path.isdir(info['readme']):
        for f in sorted(os.listdir(info['readme'])):
            p = os.path.join(info['readme'], f)
            if os.path.isfile(p):
                entries.append(('ReadMe/' + f, p))
    entries.append(('ReadMe/py-Launcher_license.txt', os.path.join(REPO, 'LICENSE')))

    path = os.path.join(outdir, zip_name(info, with_bin))
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d in dirs:
            zi = zipfile.ZipInfo(d, datetime.datetime.now().timetuple()[:6])
            zi.external_attr = 0x10
            z.writestr(zi, b'')
        z.writestr('ReadMe/release.txt', release_txt(info, with_bin, today))
        for name, src in entries:
            z.write(src, name)
    return path


# --- Principale ---------------------------------------------------------------

def run(args):
    today = datetime.date.today().strftime('%d/%m/%Y')
    target = os.path.abspath(args.target)
    program_dir = os.path.abspath(args.bin) if args.bin else None
    if os.path.isfile(target):
        project, found_dir = create_project(target, os.path.abspath(args.projects or default_projects_dir()),
                                            args.name, args.icon, today)
        program_dir = program_dir or found_dir
    elif os.path.isdir(target):
        project = target
    else:
        raise BuildError('Non trovato: "%s" (serve un eseguibile o una cartella progetto).' % args.target)
    info = read_project(project)

    outdir = os.path.abspath(args.out or os.path.join(REPO, 'dist', 'custom'))
    os.makedirs(outdir, exist_ok=True)
    exe = os.path.join(outdir, info['name'] + '.exe')
    if not args.no_compile:
        compile_launcher(info, outdir)
    shutil.copy(info['ini'], os.path.join(outdir, info['name'] + '.ini'))
    print('Launcher: "%s"' % exe)

    if not args.no_zip:
        if not os.path.isfile(exe):
            raise BuildError('Exe non trovato per lo zip: "%s".' % exe)
        if args.with_bin and not info['license']:
            print('Avviso: [Group] License e\' vuota: verificare che la licenza permetta '
                  'di ridistribuire il programma.')
        print('Zip: "%s"' % make_zip(info, exe, outdir, args.with_bin, program_dir, today))
    return 0


def parse(argv):
    p = argparse.ArgumentParser(prog='build_custom.bat', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter, add_help=True)
    p.add_argument('target', help='eseguibile del programma o cartella progetto py-<Nome>')
    p.add_argument('--name')
    p.add_argument('--icon', type=int, default=1)
    p.add_argument('--projects')
    p.add_argument('--bin')
    p.add_argument('--with-bin', action='store_true')
    p.add_argument('--no-zip', action='store_true')
    p.add_argument('--no-compile', action='store_true')
    p.add_argument('--out')
    return p.parse_args(argv)


def main(argv=None):
    try:
        return run(parse(sys.argv[1:] if argv is None else argv))
    except (BuildError, ie.ExtractError) as e:
        print('Errore: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
