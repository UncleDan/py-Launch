# -*- coding: utf-8 -*-
# ==============================================================================
#              build_lazarus 1.0 - prepara Lazarus (py-PenPack)
# ==============================================================================
"""Scarica l'installer ufficiale di Lazarus per Windows 64 bit da SourceForge,
ne verifica la firma digitale e ne estrae i file nella cartella del programma
(Bin\\Lazarus), senza installare nulla. Come build_mozilla: il programma non e'
nel pacchetto, lo scarica l'utente al primo avvio del launcher.

L'installer di Lazarus e' un Inno Setup: i file si estraggono con innoextract
(https://constexpr.org/innoextract/, licenza zlib). Se non viene indicato con
--innoextract ne' si trova accanto a build_lazarus.exe, viene scaricato dalla
release ufficiale su GitHub e verificato con l'hash SHA-256 qui sotto.

Uso (di solito da [FirstRunOperations] dell'INI del launcher):

    build_lazarus.exe --version 4.8 --fpc 3.2.2 --dest <Bin\\Lazarus>

Opzioni:
  --version VER      versione di Lazarus, per esempio 4.8
  --fpc VER          versione di Free Pascal inclusa (predefinita 3.2.2)
  --dest DIR         cartella del programma (Bin\\Lazarus)
  --url URL          scarica da questo indirizzo invece di quello ufficiale
  --installer EXE    usa un installer gia' scaricato
  --innoextract EXE  usa questo innoextract.exe
  --force            riscarica anche se la versione e' gia' presente
  --no-pause         in caso di errore non attende Invio

Codici di uscita: 0 ok (anche se la versione era gia' presente), 1 uso,
2 download, 3 firma o hash non validi, 4 estrazione, 5 sostituzione di Bin.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

from build_mozilla import BuildError, download, signer_of

VERSION = '1.0'
SIGNER = 'Stichting Programming Free Pascal & Lazarus Foundation'
URL = ('https://downloads.sourceforge.net/project/lazarus/Lazarus%20Windows%2064%20bits/'
       'Lazarus%20{version}/lazarus-{version}-fpc-{fpc}-win64.exe')
INNOEXTRACT_URL = 'https://github.com/dscharrer/innoextract/releases/download/1.9/innoextract-1.9-windows.zip'
INNOEXTRACT_SHA256 = '6989342c9b026a00a72a38f23b62a8e6a22cc5de69805cf47d68ac2fec993065'
EXE_NAME = 'lazarus.exe'
# Segna la versione estratta: lazarus.exe non ha ProductVersion
MARKER = 'py-PenPack_build_lazarus.txt'


def installer_name(version, fpc):
    return 'lazarus-%s-fpc-%s-win64' % (version, fpc)


def installer_url(version, fpc):
    return URL.format(version=version, fpc=fpc)


def installed(dest):
    """Nome dell'installer da cui viene Bin\\Lazarus ('' se non noto)."""
    try:
        with open(os.path.join(dest, MARKER), encoding='utf-8') as f:
            return f.readline().strip()
    except OSError:
        return ''


def check_signature(path):
    who = signer_of(path)
    if who != SIGNER:
        raise BuildError(3, 'firma digitale non valida o non di %s: "%s" (firmatario: %s)'
                         % (SIGNER, path, who or 'nessuno'))
    print('Firma digitale valida: %s.' % who)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def get_innoextract(path, work):
    """innoextract.exe: quello indicato, quello accanto a build_lazarus, oppure
    scaricato da GitHub e verificato con l'hash."""
    if path:
        if not os.path.isfile(path):
            raise BuildError(1, 'innoextract non trovato: "%s"' % path)
        return path
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
    local = os.path.join(here, 'innoextract.exe')
    if os.path.isfile(local):
        return local
    zpath = os.path.join(work, 'innoextract.zip')
    download(INNOEXTRACT_URL, zpath)
    if sha256(zpath) != INNOEXTRACT_SHA256:
        raise BuildError(3, 'hash SHA-256 di innoextract non valido: "%s"' % zpath)
    print('innoextract verificato (SHA-256).')
    out = os.path.join(work, 'innoextract')
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.lower().endswith('innoextract.exe')]
        if not names:
            raise BuildError(4, 'innoextract.exe non trovato nello zip')
        z.extract(names[0], out)
    return os.path.join(out, *names[0].split('/'))


def extract(innoextract, installer, workdir):
    """Estrae l'installer con innoextract (non installa nulla); restituisce app\\."""
    print('Estraggo i file del programma (qualche minuto)...')
    os.makedirs(workdir, exist_ok=True)
    try:
        code = subprocess.run([innoextract, '--silent', '--output-dir', workdir, installer]).returncode
    except OSError as e:
        raise BuildError(4, 'avvio di innoextract non riuscito: %s' % e)
    app = os.path.join(workdir, 'app')
    if code != 0 or not os.path.isdir(app):
        raise BuildError(4, 'estrazione non riuscita (codice %s)' % code)
    return app


def install_app(app, dest, marker_text):
    """Sostituisce dest con app; se dest e' in uso non tocca nulla."""
    if not os.path.isfile(os.path.join(app, EXE_NAME)):
        raise BuildError(4, '%s non trovato nei file estratti' % EXE_NAME)
    with open(os.path.join(app, MARKER), 'w', encoding='utf-8') as f:
        f.write(marker_text + '\n')
    old = dest.rstrip('\\/') + '.old'
    if os.path.exists(old):
        shutil.rmtree(old, ignore_errors=True)
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    if os.path.exists(dest):
        try:
            os.rename(dest, old)
        except OSError:
            raise BuildError(5, 'impossibile sostituire "%s": Lazarus e\' aperto? Chiudilo e riprova.' % dest)
    try:
        shutil.move(app, dest)
    except OSError as e:
        if os.path.exists(old) and not os.path.exists(dest):
            os.rename(old, dest)
        raise BuildError(5, 'impossibile creare "%s": %s' % (dest, e))
    shutil.rmtree(old, ignore_errors=True)


def build(args):
    dest = os.path.abspath(args.dest)
    want = installer_name(args.version, args.fpc)
    current = installed(dest)
    if current == want and not args.force:
        print('%s e\' gia\' presente in "%s".' % (want, dest))
        return 0
    print('%s -> "%s"%s' % (want, dest, ' (sostituisce %s)' % current if current else ''))
    # la cartella temporanea accanto a dest: lo spostamento finale e' un rename
    parent = os.path.dirname(dest)
    os.makedirs(parent, exist_ok=True)
    work = tempfile.mkdtemp(prefix='build_lazarus_', dir=parent)
    try:
        installer = args.installer
        if not installer:
            installer = os.path.join(work, want + '.exe')
            download(args.url or installer_url(args.version, args.fpc), installer)
        elif not os.path.isfile(installer):
            raise BuildError(1, 'installer non trovato: "%s"' % installer)
        check_signature(installer)
        tool = get_innoextract(args.innoextract, work)
        app = extract(tool, installer, os.path.join(work, 'x'))
        install_app(app, dest, want)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print('Lazarus %s pronto in "%s".' % (args.version, dest))
    return 0


def parse(argv):
    p = argparse.ArgumentParser(prog='build_lazarus', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--version', required=True)
    p.add_argument('--fpc', default='3.2.2')
    p.add_argument('--dest', required=True)
    p.add_argument('--url')
    p.add_argument('--installer')
    p.add_argument('--innoextract')
    p.add_argument('--force', action='store_true')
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
