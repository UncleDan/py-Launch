# -*- coding: utf-8 -*-
# ==============================================================================
#              build_mozilla 1.0 - prepara un programma Mozilla (py-PenPack)
# ==============================================================================
"""Scarica l'installer ufficiale di un programma Mozilla (Thunderbird, Firefox),
ne verifica la firma digitale e ne estrae i file nella cartella del programma
(Bin\\<Nome>), senza installare nulla. Rifa' cio' che faceva build_mozilla.exe
dei pacchetti winPenPack: il programma non e' ridistribuito nel pacchetto, lo
scarica l'utente dal sito di Mozilla al primo avvio del launcher.

Uso (di solito da [FirstRunOperations] dell'INI del launcher):

    build_mozilla.exe --product thunderbird --version 162.0 --lang it --dest <Bin\\Thunderbird>

Opzioni:
  --product NOME   thunderbird o firefox (predefinito thunderbird)
  --version VER    versione da scaricare, per esempio 162.0
  --lang LINGUA    lingua dell'installer (predefinita it)
  --dest DIR       cartella del programma (Bin\\<Nome>)
  --url URL        scarica da questo indirizzo invece di quello ufficiale
  --installer EXE  usa un installer gia' scaricato
  --force          riscarica anche se la versione e' gia' presente
  --keep-updates   non disattiva gli aggiornamenti (distribution\\policies.json)
  --no-pause       in caso di errore non attende Invio

Codici di uscita: 0 ok (anche se la versione era gia' presente), 1 uso,
2 download, 3 firma non valida, 4 estrazione, 5 sostituzione di Bin.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

VERSION = '1.0'
SIGNER = 'Mozilla Corporation'
URL = 'https://download-installer.cdn.mozilla.net/pub/{product}/releases/{version}/win64/{lang}/{title}%20Setup%20{version}.exe'
PRODUCTS = {'thunderbird': 'Thunderbird', 'firefox': 'Firefox'}
USER_AGENT = 'py-PenPack-build_mozilla/' + VERSION


class BuildError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def installer_url(product, version, lang):
    return URL.format(product=product, version=version, lang=lang, title=PRODUCTS[product])


# --- Versione dell'exe gia' presente --------------------------------------------

_ver = ctypes.WinDLL('version')
_ver.GetFileVersionInfoSizeW.argtypes = [wt.LPCWSTR, ctypes.c_void_p]
_ver.GetFileVersionInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p]
_ver.VerQueryValueW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wt.UINT)]


def product_version(path):
    """ProductVersion dell'exe ('' se manca o non leggibile)."""
    size = _ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return ''
    buf = ctypes.create_string_buffer(size)
    if not _ver.GetFileVersionInfoW(path, 0, size, buf):
        return ''
    ptr, ln = ctypes.c_void_p(), wt.UINT()
    if not _ver.VerQueryValueW(buf, '\\VarFileInfo\\Translation', ctypes.byref(ptr), ctypes.byref(ln)) or not ln.value:
        return ''
    arr = ctypes.cast(ptr, ctypes.POINTER(wt.WORD * (ln.value // 2))).contents
    for i in range(0, len(arr) - 1, 2):
        key = '\\StringFileInfo\\%04x%04x\\ProductVersion' % (arr[i], arr[i + 1])
        if _ver.VerQueryValueW(buf, key, ctypes.byref(ptr), ctypes.byref(ln)) and ln.value:
            return ctypes.wstring_at(ptr, ln.value).rstrip('\0').strip()
    return ''


# --- Firma digitale (WinVerifyTrust) --------------------------------------------

class GUID(ctypes.Structure):
    _fields_ = [('Data1', wt.DWORD), ('Data2', wt.WORD), ('Data3', wt.WORD), ('Data4', ctypes.c_ubyte * 8)]


WINTRUST_ACTION_GENERIC_VERIFY_V2 = GUID(0x00AAC56B, 0xCD44, 0x11D0,
                                         (ctypes.c_ubyte * 8)(0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))


class WINTRUST_FILE_INFO(ctypes.Structure):
    _fields_ = [('cbStruct', wt.DWORD), ('pcwszFilePath', wt.LPCWSTR), ('hFile', wt.HANDLE),
                ('pgKnownSubject', ctypes.c_void_p)]


class WINTRUST_DATA(ctypes.Structure):
    _fields_ = [('cbStruct', wt.DWORD), ('pPolicyCallbackData', ctypes.c_void_p),
                ('pSIPClientData', ctypes.c_void_p), ('dwUIChoice', wt.DWORD),
                ('fdwRevocationChecks', wt.DWORD), ('dwUnionChoice', wt.DWORD),
                ('pFile', ctypes.POINTER(WINTRUST_FILE_INFO)), ('dwStateAction', wt.DWORD),
                ('hWVTStateData', wt.HANDLE), ('pwszURLReference', wt.LPCWSTR),
                ('dwProvFlags', wt.DWORD), ('dwUIContext', wt.DWORD),
                ('pSignatureSettings', ctypes.c_void_p)]


class CRYPT_PROVIDER_CERT(ctypes.Structure):  # solo l'inizio della struttura
    _fields_ = [('cbStruct', wt.DWORD), ('pCert', ctypes.c_void_p)]


_wt = ctypes.WinDLL('wintrust')
_wt.WinVerifyTrust.argtypes = [wt.HWND, ctypes.POINTER(GUID), ctypes.c_void_p]
_wt.WinVerifyTrust.restype = ctypes.c_long
_wt.WTHelperProvDataFromStateData.argtypes = [wt.HANDLE]
_wt.WTHelperProvDataFromStateData.restype = ctypes.c_void_p
_wt.WTHelperGetProvSignerFromChain.argtypes = [ctypes.c_void_p, wt.DWORD, wt.BOOL, wt.DWORD]
_wt.WTHelperGetProvSignerFromChain.restype = ctypes.c_void_p
_wt.WTHelperGetProvCertFromChain.argtypes = [ctypes.c_void_p, wt.DWORD]
_wt.WTHelperGetProvCertFromChain.restype = ctypes.POINTER(CRYPT_PROVIDER_CERT)
_c32 = ctypes.WinDLL('crypt32')
_c32.CertGetNameStringW.argtypes = [ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.LPWSTR, wt.DWORD]
_c32.CertGetNameStringW.restype = wt.DWORD

WTD_UI_NONE, WTD_REVOKE_NONE, WTD_CHOICE_FILE = 2, 0, 1
WTD_STATEACTION_VERIFY, WTD_STATEACTION_CLOSE = 1, 2
CERT_NAME_SIMPLE_DISPLAY_TYPE = 4


def signer_of(path):
    """Nome del firmatario se la firma Authenticode e' valida, altrimenti None."""
    info = WINTRUST_FILE_INFO(ctypes.sizeof(WINTRUST_FILE_INFO), os.path.abspath(path), None, None)
    data = WINTRUST_DATA()
    data.cbStruct = ctypes.sizeof(WINTRUST_DATA)
    data.dwUIChoice = WTD_UI_NONE
    data.fdwRevocationChecks = WTD_REVOKE_NONE
    data.dwUnionChoice = WTD_CHOICE_FILE
    data.pFile = ctypes.pointer(info)
    data.dwStateAction = WTD_STATEACTION_VERIFY
    action = GUID.from_buffer_copy(WINTRUST_ACTION_GENERIC_VERIFY_V2)
    try:
        if _wt.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data)) != 0:
            return None
        prov = _wt.WTHelperProvDataFromStateData(data.hWVTStateData)
        sgnr = _wt.WTHelperGetProvSignerFromChain(prov, 0, False, 0) if prov else None
        cert = _wt.WTHelperGetProvCertFromChain(sgnr, 0) if sgnr else None
        if not cert:
            return None
        buf = ctypes.create_unicode_buffer(256)
        _c32.CertGetNameStringW(cert.contents.pCert, CERT_NAME_SIMPLE_DISPLAY_TYPE, 0, None, buf, 256)
        return buf.value
    finally:
        data.dwStateAction = WTD_STATEACTION_CLOSE
        _wt.WinVerifyTrust(None, ctypes.byref(action), ctypes.byref(data))


def check_signature(path):
    who = signer_of(path)
    if who != SIGNER:
        raise BuildError(3, 'firma digitale non valida o non di %s: "%s" (firmatario: %s)'
                         % (SIGNER, path, who or 'nessuno'))
    print('Firma digitale valida: %s.' % who)


# --- Download, estrazione, sostituzione ------------------------------------------

def download(url, path):
    print('Scarico %s' % url)
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(path, 'wb') as f:
            total = int(r.headers.get('Content-Length') or 0)
            done, last = 0, -1
            while True:
                block = r.read(1 << 20)
                if not block:
                    break
                f.write(block)
                done += len(block)
                if total:
                    pct = done * 100 // total
                    if pct != last:
                        print('\r  %3d%%  %d/%d MB' % (pct, done >> 20, total >> 20), end='', flush=True)
                        last = pct
            print()
            if total and done != total:
                raise BuildError(2, 'download incompleto (%d di %d byte)' % (done, total))
    except OSError as e:
        raise BuildError(2, 'download non riuscito: %s' % e)


def extract(installer, workdir):
    """Estrae l'installer con /ExtractDir (non installa nulla); restituisce core\\."""
    print('Estraggo i file del programma...')
    try:
        code = subprocess.run([installer, '/ExtractDir=' + workdir]).returncode
    except OSError as e:
        raise BuildError(4, 'avvio dell\'installer non riuscito: %s' % e)
    core = os.path.join(workdir, 'core')
    if code != 0 or not os.path.isdir(core):
        raise BuildError(4, 'estrazione non riuscita (codice %s)' % code)
    return core


def install_core(core, dest, exe_name, keep_updates=False):
    """Sostituisce dest con core; se dest e' in uso non tocca nulla."""
    if not os.path.isfile(os.path.join(core, exe_name)):
        raise BuildError(4, '%s non trovato nei file estratti' % exe_name)
    if not keep_updates:
        os.makedirs(os.path.join(core, 'distribution'), exist_ok=True)
        with open(os.path.join(core, 'distribution', 'policies.json'), 'w', encoding='utf-8') as f:
            json.dump({'policies': {'DisableAppUpdate': True}}, f, indent=2)
    old = dest.rstrip('\\/') + '.old'
    if os.path.exists(old):
        shutil.rmtree(old, ignore_errors=True)
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    if os.path.exists(dest):
        try:
            os.rename(dest, old)
        except OSError:
            raise BuildError(5, 'impossibile sostituire "%s": il programma e\' aperto? Chiudilo e riprova.' % dest)
    try:
        shutil.move(core, dest)
    except OSError as e:
        if os.path.exists(old) and not os.path.exists(dest):
            os.rename(old, dest)
        raise BuildError(5, 'impossibile creare "%s": %s' % (dest, e))
    shutil.rmtree(old, ignore_errors=True)


def build(args):
    exe_name = args.product + '.exe'
    dest = os.path.abspath(args.dest)
    current = product_version(os.path.join(dest, exe_name))
    if current == args.version and not args.force:
        print('%s %s e\' gia\' presente in "%s".' % (PRODUCTS[args.product], current, dest))
        return 0
    print('%s %s -> "%s"%s' % (PRODUCTS[args.product], args.version, dest,
                               ' (sostituisce la %s)' % current if current else ''))
    work = tempfile.mkdtemp(prefix='build_mozilla_')
    try:
        installer = args.installer
        if not installer:
            installer = os.path.join(work, 'setup.exe')
            download(args.url or installer_url(args.product, args.version, args.lang), installer)
        elif not os.path.isfile(installer):
            raise BuildError(1, 'installer non trovato: "%s"' % installer)
        check_signature(installer)
        core = extract(installer, os.path.join(work, 'x'))
        got = product_version(os.path.join(core, exe_name))
        if got and got != args.version:
            print('Avviso: l\'installer contiene la versione %s, non la %s.' % (got, args.version))
        install_core(core, dest, exe_name, args.keep_updates)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print('%s pronto in "%s".' % (PRODUCTS[args.product], dest))
    return 0


def parse(argv):
    p = argparse.ArgumentParser(prog='build_mozilla', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--product', default='thunderbird', choices=sorted(PRODUCTS))
    p.add_argument('--version', required=True)
    p.add_argument('--lang', default='it')
    p.add_argument('--dest', required=True)
    p.add_argument('--url')
    p.add_argument('--installer')
    p.add_argument('--force', action='store_true')
    p.add_argument('--keep-updates', action='store_true')
    p.add_argument('--no-pause', action='store_true')
    return p.parse_args(argv)


def main(argv=None):
    args = parse(sys.argv[1:] if argv is None else argv)
    try:
        return build(args)
    except BuildError as e:
        print('Errore: %s' % e, file=sys.stderr)
        if not args.no_pause and sys.stdin and sys.stdin.isatty():
            try:
                input('Premi Invio per chiudere...')
            except EOFError:
                pass
        return e.code


if __name__ == '__main__':
    sys.exit(main())
