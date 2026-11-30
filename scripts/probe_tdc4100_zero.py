#!/usr/bin/env python3
"""Empty-drive, nonpersistent MODE SELECT zero-retry baseline probe.
No tape READ, diagnostic test, flash command, or saved MODE SELECT is issued.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def error_page(data):
    if len(data) < 4 or data[0] + 1 != len(data):
        raise ValueError('Invalid MODE SENSE(6) response')
    pos = 4 + data[3]
    while pos + 2 <= len(data):
        end = pos + 2 + data[pos+1]
        if end > len(data):
            raise ValueError('Truncated mode page')
        if data[pos] & 0x3f == 1:
            if end - pos != 12:
                raise ValueError('Unexpected error recovery page length')
            return data[pos:end]
        pos = end
    raise ValueError('No error recovery page')


def probe(dev, out):
    out.mkdir(exist_ok=False)
    def run(tag, args, required=True):
        cmd = ['sg_raw', *args]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (out / (tag + '.log')).write_bytes(p.stdout)
        print(f'{tag}: exit {p.returncode}')
        print(p.stdout.decode(errors='replace').strip())
        if required and p.returncode:
            raise RuntimeError(f'{tag} failed; see log')
        return p.returncode
    def read(tag, size, cdb):
        path = out / (tag + '.bin')
        run(tag, ['--readonly', '-r', str(size), '-o', str(path), dev, *cdb.split()])
        return path.read_bytes()
    def capture(tag):
        mode = read(tag+'-mode', 255, '1a 00 3f 00 ff 00')
        cpu = read(tag+'-cpu', 9784, '3c 02 01 00 00 00 00 26 38 00')
        if len(cpu) != 9784:
            raise ValueError('Unexpected CPU dump size')
        return mode, cpu
    inq = read('inquiry', 96, '12 00 00 00 60 00')
    if (inq[8:16] != b'TANDBERG' or inq[16:32].strip() != b'TDC 4100'
            or inq[32:36] != b'0801'):
        raise RuntimeError('Unexpected drive model/revision; stopping')
    mode, cpu = capture('baseline')
    page = bytearray(error_page(mode))
    original = page[3]
    if not 1 <= original <= 24 or cpu[0x64b] != original:
        raise RuntimeError('Unexpected baseline retry configuration')
    def select(tag, count, required=True):
        p = bytearray(page)
        p[0] &= 0x3f
        p[3] = count
        payload = bytes([0, 0, mode[2] & 0x70, 0]) + p
        path = out / (tag + '.bin')
        path.write_bytes(payload)
        return run(tag, ['-s', str(len(payload)), '-i', str(path), dev,
                         '15', '10', '00', '00', f'{len(payload):02x}', '00'], required)
    try:
        rc = select('select-zero', 0, False)
        after_mode, after_cpu = capture('after-zero')
        result = {'select_exit': rc, 'baseline': original,
                  'observed_mode': error_page(after_mode)[3], 'observed_working': after_cpu[0x64b]}
        (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        print(result)
    finally:
        select('restore-original', original)
        restored, restored_cpu = capture('restored')
        if restored != mode or restored_cpu[0x64b] != original:
            raise RuntimeError('Original settings not verified; stop using drive')
        if restored_cpu[0x438:0x638] != cpu[0x438:0x638]:
            raise RuntimeError('EEPROM changed; stop using drive')
        print('Original settings and EEPROM verified.')
    with (out / 'SHA256SUMS').open('w') as f:
        for path in sorted(out.glob('*.bin')):
            f.write(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--device', required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--empty-drive', action='store_true', help='confirm empty idle drive')
    args = p.parse_args()
    if not args.empty_drive:
        p.error('Confirm no cartridge and no active acquisition using --empty-drive')
    probe(args.device, args.output)
