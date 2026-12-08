# -*- coding: utf-8 -*-
"""Estrae un pacchetto di aggiornamento completo Mozilla (MAR, per esempio
windows.mar di Zen Browser o Firefox) in una cartella, decomprimendo i file
(xz o bzip2) come farebbe l'updater: il risultato e' la cartella del programma,
pronta per Bin\\<Nome>\\.

Uso:  python tools\\extract_mar.py <file.mar> <cartella> [--list] [--force]

Non verifica la firma del pacchetto: scaricalo solo dal sito del produttore.
"""
import argparse
import bz2
import lzma
import os
import struct
import sys

# File che servono solo all'updater di Mozilla, non al programma.
SKIP = {'updatev2.manifest', 'updatev3.manifest'}


class MarError(Exception):
    pass


def read_index(f):
    """Elenco (nome, offset, lunghezza, permessi) dei file del MAR."""
    f.seek(0, os.SEEK_END)
    size = f.tell()
    f.seek(0)
    head = f.read(8)
    if len(head) < 8 or head[:4] != b'MAR1':
        raise MarError('non e\' un file MAR')
    (index_at,) = struct.unpack('>I', head[4:])
    if not 8 <= index_at <= size - 4:
        raise MarError('indice fuori dal file')
    f.seek(index_at)
    (index_size,) = struct.unpack('>I', f.read(4))
    data = f.read(index_size)
    if len(data) != index_size:
        raise MarError('indice troncato')
    entries, pos = [], 0
    while pos < len(data):
        if pos + 12 > len(data):
            raise MarError('voce dell\'indice troncata')
        offset, length, flags = struct.unpack('>III', data[pos:pos + 12])
        end = data.find(b'\0', pos + 12)
        if end < 0:
            raise MarError('nome non terminato nell\'indice')
        name = data[pos + 12:end].decode('utf-8')
        pos = end + 1
        if offset + length > index_at:
            raise MarError('contenuto fuori dal file: %s' % name)
        entries.append((name, offset, length, flags))
    return entries


def unpack(blob):
    if blob[:6] == b'\xfd7zXZ\x00':
        return lzma.decompress(blob)
    if blob[:3] == b'BZh':
        return bz2.decompress(blob)
    return blob


def safe_path(root, name):
    """Percorso di destinazione; rifiuta nomi assoluti o che escono da root."""
    parts = name.replace('\\', '/').split('/')
    if not name or name.startswith('/') or ':' in name or '..' in parts:
        raise MarError('nome non valido nel MAR: %r' % name)
    path = os.path.abspath(os.path.join(root, *parts))
    if os.path.commonpath([path, os.path.abspath(root)]) != os.path.abspath(root):
        raise MarError('nome non valido nel MAR: %r' % name)
    return path


def extract(mar, dest, force=False, log=print):
    with open(mar, 'rb') as f:
        entries = read_index(f)
        if os.path.isdir(dest) and os.listdir(dest) and not force:
            raise MarError('la cartella "%s" non e\' vuota (usa --force)' % dest)
        count = 0
        for name, offset, length, _ in entries:
            if name in SKIP:
                continue
            path = safe_path(dest, name)
            f.seek(offset)
            data = unpack(f.read(length))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as out:
                out.write(data)
            count += 1
    log('%d file estratti in "%s".' % (count, dest))
    return count


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mar')
    ap.add_argument('dest', nargs='?')
    ap.add_argument('--list', action='store_true', help='elenca i file senza estrarre')
    ap.add_argument('--force', action='store_true', help='estrai anche in una cartella non vuota')
    a = ap.parse_args(argv)
    try:
        if a.list:
            with open(a.mar, 'rb') as f:
                for name, _, length, _ in read_index(f):
                    print('%10d  %s' % (length, name))
            return 0
        if not a.dest:
            ap.error('indica la cartella di destinazione')
        extract(a.mar, a.dest, a.force)
        return 0
    except (OSError, MarError, lzma.LZMAError) as e:
        print('Errore: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
