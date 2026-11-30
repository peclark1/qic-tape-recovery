#!/usr/bin/env python3
"""Empty-drive scratch-buffer test. Never sends a microcode download/save command."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def buffer_cdb(op, buffer_id, offset, length):
    if op not in (0x3b, 0x3c) or (op == 0x3b and buffer_id != 0):
        raise ValueError('Only READ BUFFER and volatile WRITE BUFFER ID 0 allowed')
    return bytes([op, 2, buffer_id]) + offset.to_bytes(3, 'big') + length.to_bytes(3, 'big') + b'\0'


def probe(dev, out):
    out.mkdir(exist_ok=False)
    def run(tag, args, cdb):
        cmd = ['sg_raw', *args, dev, *[f'{v:02x}' for v in cdb]]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (out / (tag + '.log')).write_bytes(p.stdout)
        if p.returncode:
            raise RuntimeError(f'{tag} failed: see {out / (tag + ".log")}')
    def read(tag, size, cdb, exact=True):
        path = out / (tag + '.bin')
        run(tag, ['--readonly', '-r', str(size), '-o', str(path)], cdb)
        data = path.read_bytes()
        if exact and len(data) != size:
            raise RuntimeError(f'{tag}: short read')
        return data
    def rb(tag, bid, off, size):
        return read(tag, size, buffer_cdb(0x3c, bid, off, size))
    def wb(tag, off, data):
        path = out / (tag + '.bin')
        path.write_bytes(data)
        run(tag, ['-s', str(len(data)), '-i', str(path)], buffer_cdb(0x3b, 0, off, len(data)))
    inq = read('inquiry', 96, bytes.fromhex('12 00 00 00 60 00'), False)
    if inq[8:16] != b'TANDBERG' or inq[16:32].strip() != b'TDC 4100' or inq[32:36] != b'0801':
        raise RuntimeError('Unexpected drive identity; no writes issued')
    before = rb('baseline-firmware', 6, 0, 131076)
    samples = [(0x1f400, bytes.fromhex('a5 5a 12 34 56 78 9a bc de f0 11 22 33 44 55 66')),
               (0x20000, bytes.fromhex('fe dc ba 98'))]
    for i, (off, marker) in enumerate(samples):
        data = rb(f'baseline-scratch-{i}', 0, off, len(marker))
        if data != before[off:off+len(marker)] or data == marker:
            raise RuntimeError('Scratch baseline unexpected; no writes issued')
    touched = []
    try:
        for i, (off, marker) in enumerate(samples):
            touched.append((i, off, len(marker)))
            wb(f'marker-{i}', off, marker)
            if rb(f'marker-verify-{i}', 0, off, len(marker)) != marker:
                raise RuntimeError('Marker not verified')
        after = rb('after-firmware', 6, 0, 131076)
        result = {'baseline_sha256': hashlib.sha256(before).hexdigest(),
                  'after_sha256': hashlib.sha256(after).hexdigest(),
                  'changed_bytes': sum(a != b for a,b in zip(before,after)),
                  'samples': []}
        for i, (off, marker) in enumerate(samples):
            v = after[off:off+len(marker)]
            scratch = rb(f'after-scratch-{i}', 0, off, len(marker))
            result['samples'].append({'offset': hex(off), 'before': before[off:off+len(marker)].hex(),
                                      'marker': marker.hex(), 'after': v.hex(), 'scratch': scratch.hex()})
        (out / 'result.json').write_text(json.dumps(result, indent=2)+'\n')
        print(json.dumps(result, indent=2))
    finally:
        errors = []
        for i, off, n in touched:
            try:
                wb(f'restore-scratch-{i}', off, before[off:off+n])
                if rb(f'restore-verify-{i}', 0, off, n) != before[off:off+n]:
                    raise RuntimeError('Scratch restore mismatch')
            except Exception as exc:
                errors.append(str(exc))
        if errors:
            raise RuntimeError('Scratch restoration not verified: ' + '; '.join(errors))
    with (out / 'SHA256SUMS').open('w') as f:
        for path in sorted(out.glob('*.bin')):
            f.write(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--empty-drive', action='store_true')
    args = parser.parse_args()
    if not args.empty_drive:
        parser.error('Confirm the drive is empty and idle')
    probe(args.device, args.output)
