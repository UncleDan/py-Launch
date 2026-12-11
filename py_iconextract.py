# -*- coding: utf-8 -*-
# ------------------------------------------------------------------------------
#
#              py-IconExtract 1.0 - estrattore di icone (py-PortaPack)
#
# ------------------------------------------------------------------------------
#
#  Estrae tutte le icone di un eseguibile Windows (.exe, .dll, .cpl, ...) in
#  file .ico completi, con tutte le dimensioni e profondita' di colore.
#
#  Uso:   py-IconExtract.exe <eseguibile> [-o <cartella>]
#
#  Le icone vanno in  <alternative-icons>\<nome dell'eseguibile>\1.ico, 2.ico...
#  1.ico e' l'icona che Windows mostra per l'eseguibile (il primo gruppo
#  RT_GROUP_ICON, nello stesso ordine usato da Esplora risorse).
#
#  Senza -o, la cartella alternative-icons viene cercata accanto al programma
#  e nella cartella superiore (per esempio quando l'exe e' in dist\); se non
#  esiste, viene creata accanto al programma.
#
#  Progetto "vibe coded", distribuito "bytecoded" (exe PyInstaller con solo
#  bytecode). Licenza GNU General Public License v2, come py-Launch.
#  https://github.com/pyportapack/py-Launch
#
#  Codici di uscita: 0 icone estratte, 1 uso errato o file non trovato,
#  2 il file non contiene icone, 3 errore di lettura o di scrittura.
#
# ------------------------------------------------------------------------------

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import re
import struct
import sys

VERSION = '1.0'
ICON_DIR_NAME = 'alternative-icons'

RT_ICON = 3
RT_GROUP_ICON = 14
LOAD_LIBRARY_AS_DATAFILE = 0x00000002
LOAD_LIBRARY_AS_IMAGE_RESOURCE = 0x00000020

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.LoadLibraryExW.argtypes = [wt.LPCWSTR, wt.HANDLE, wt.DWORD]
k32.LoadLibraryExW.restype = wt.HMODULE
k32.FreeLibrary.argtypes = [wt.HMODULE]
k32.FindResourceW.argtypes = [wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p]
k32.FindResourceW.restype = wt.HRSRC
k32.LoadResource.argtypes = [wt.HMODULE, wt.HRSRC]
k32.LoadResource.restype = wt.HGLOBAL
k32.LockResource.argtypes = [wt.HGLOBAL]
k32.LockResource.restype = ctypes.c_void_p
k32.SizeofResource.argtypes = [wt.HMODULE, wt.HRSRC]
k32.SizeofResource.restype = wt.DWORD
ENUMRESNAMEPROCW = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMODULE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
k32.EnumResourceNamesW.argtypes = [wt.HMODULE, ctypes.c_void_p, ENUMRESNAMEPROCW, ctypes.c_void_p]
k32.EnumResourceNamesW.restype = wt.BOOL


class ExtractError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _res_id(name):
    """Nome di risorsa come lo vuole FindResourceW: int (MAKEINTRESOURCE) o stringa."""
    if isinstance(name, int):
        return ctypes.c_void_p(name)
    return ctypes.cast(ctypes.c_wchar_p(name), ctypes.c_void_p)


def _read_resource(hmod, name, rtype):
    hres = k32.FindResourceW(hmod, _res_id(name), ctypes.c_void_p(rtype))
    if not hres:
        return None
    size = k32.SizeofResource(hmod, hres)
    ptr = k32.LockResource(k32.LoadResource(hmod, hres))
    if not ptr or not size:
        return None
    return ctypes.string_at(ptr, size)


def _group_names(hmod):
    """Nomi dei gruppi di icone nell'ordine di EnumResourceNames (prima i nomi
    testuali in ordine alfabetico, poi gli ID numerici crescenti): e' lo stesso
    ordine con cui Windows sceglie l'icona dell'eseguibile."""
    names = []

    def cb(_h, _t, name, _p):
        if name is not None and name < 0x10000:  # IS_INTRESOURCE
            names.append(int(name))
        else:
            names.append(ctypes.wstring_at(name))
        return True

    k32.EnumResourceNamesW(hmod, ctypes.c_void_p(RT_GROUP_ICON), ENUMRESNAMEPROCW(cb), None)
    return names


def build_ico(group, get_icon):
    """Ricompone un file .ico da un GRPICONDIR (RT_GROUP_ICON) e dalle sue
    immagini RT_ICON. get_icon(id) restituisce i byte dell'immagine o None."""
    if len(group) < 6:
        return None
    _reserved, rtype, count = struct.unpack_from('<HHH', group, 0)
    images = []
    for i in range(count):
        off = 6 + i * 14
        if off + 14 > len(group):
            break
        w, h, colors, res, planes, bits, _size, icon_id = struct.unpack_from('<BBBBHHIH', group, off)
        data = get_icon(icon_id)
        if data:
            images.append((w, h, colors, res, planes, bits, data))
    if not images:
        return None
    out = [struct.pack('<HHH', 0, rtype or 1, len(images))]
    offset = 6 + 16 * len(images)
    for w, h, colors, res, planes, bits, data in images:
        out.append(struct.pack('<BBBBHHII', w, h, colors, res, planes, bits, len(data), offset))
        offset += len(data)
    out.extend(img[-1] for img in images)
    return b''.join(out)


def extract_icons(path):
    """Lista dei file .ico (bytes) contenuti in path, nell'ordine di Windows."""
    hmod = k32.LoadLibraryExW(path, None, LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE)
    if not hmod:
        raise ExtractError(3, 'Impossibile leggere le risorse di "%s" (errore Windows %d).'
                           % (path, ctypes.get_last_error()))
    try:
        icons = []
        for name in _group_names(hmod):
            group = _read_resource(hmod, name, RT_GROUP_ICON)
            ico = build_ico(group or b'', lambda i: _read_resource(hmod, i, RT_ICON))
            if ico:
                icons.append(ico)
        return icons
    finally:
        k32.FreeLibrary(hmod)


def program_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def default_output_root():
    here = program_dir()
    for d in (here, os.path.dirname(here)):
        cand = os.path.join(d, ICON_DIR_NAME)
        if os.path.isdir(cand):
            return cand
    return os.path.join(here, ICON_DIR_NAME)


def save_icons(source, root):
    """Estrae le icone di source in root\\<nome>\\N.ico. Rimuove i vecchi N.ico
    in piu' di un'estrazione precedente. Restituisce la lista dei file scritti."""
    if not os.path.isfile(source):
        raise ExtractError(1, 'File non trovato: "%s".' % source)
    icons = extract_icons(os.path.abspath(source))
    if not icons:
        raise ExtractError(2, '"%s" non contiene icone.' % source)
    target = os.path.join(root, os.path.splitext(os.path.basename(source))[0])
    written = []
    try:
        os.makedirs(target, exist_ok=True)
        for n, ico in enumerate(icons, 1):
            p = os.path.join(target, '%d.ico' % n)
            with open(p, 'wb') as f:
                f.write(ico)
            written.append(p)
        for f in os.listdir(target):  # icone rimaste da un'estrazione precedente
            m = re.fullmatch(r'(\d+)\.ico', f, re.I)
            if m and int(m.group(1)) > len(icons):
                os.remove(os.path.join(target, f))
    except OSError as e:
        raise ExtractError(3, 'Errore di scrittura in "%s": %s' % (target, e))
    return written


USAGE = """py-IconExtract %s - estrae le icone di un eseguibile Windows

Uso:  py-IconExtract.exe <eseguibile> [-o <cartella>]

  <eseguibile>   .exe, .dll o altro file con risorse icona
  -o <cartella>  cartella di destinazione (predefinita: alternative-icons
                 accanto al programma o nella cartella superiore)

Le icone vengono salvate in <cartella>\\<nome eseguibile>\\1.ico, 2.ico, ...
1.ico e' l'icona che Windows mostra per l'eseguibile.""" % VERSION


def parse_args(argv):
    source, out = None, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ('-h', '--help', '/?'):
            return None, None, True
        if a in ('-o', '--output'):
            if i + 1 >= len(argv):
                raise ExtractError(1, 'Manca la cartella dopo %s.' % a)
            out = argv[i + 1]
            i += 2
            continue
        if source is not None:
            raise ExtractError(1, 'Argomento in piu\': "%s".' % a)
        source = a
        i += 1
    return source, out, False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        source, out, show_help = parse_args(argv)
        if show_help:
            print(USAGE)
            return 0
        if source is None:
            print(USAGE)
            return 1
        root = os.path.abspath(out) if out else default_output_root()
        written = save_icons(source, root)
    except ExtractError as e:
        print('Errore: %s' % e, file=sys.stderr)
        return e.code
    print('%d icone estratte in "%s":' % (len(written), os.path.dirname(written[0])))
    for p in written:
        print('  ' + os.path.basename(p))
    return 0


if __name__ == '__main__':
    sys.exit(main())
