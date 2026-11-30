#!/usr/bin/env python3
"""Verify 0801 flash-identification and runtime-map evidence, offline only."""
import argparse
from pathlib import Path
from zipfile import ZipFile
from audit_tdc4100_0801 import validate_image


def check(condition, message):
    if not condition:
        raise ValueError(message)


def at(image, offset, expected):
    check(image[offset:offset + len(expected)] == expected,
          f'Unexpected firmware bytes at {offset:#x}')


def audit(image, diagnostics):
    validate_image(image)
    for off in (0x03b7b, 0x1357b):
        at(image, off, bytes.fromhex('368600b7103d'))
    pointers = [int.from_bytes(image[i:i+2], 'big')
                for i in range(0x800, 0x810, 2)]
    check(pointers == [0x82c, 0x833, 0x854, 0x857, 0x85a, 0x85d, 0x868, 0x873],
          'Unexpected lower pointer table')
    for cpu, opcode in ((0x125f, 0x22), (0x12e6, 0x23), (0x132f, 0x24)):
        at(image, cpu - 0x600, bytes.fromhex(f'bd4c1e86{opcode:02x}bd4bca'))
    at(image, 0x103a9, bytes.fromhex('373607360fbd097b2509e600'))
    at(image, 0x16c3, bytes.fromhex('18ce0055ce1d2aa6003609180926f8300f6e00'))
    source = image[0x16d6:0x172b]
    check(len(source) == 85, 'Unexpected RAM copy size')
    at(image, 0x16417, bytes.fromhex('bd748a127a08fc0a39'))
    with ZipFile(diagnostics) as archive:
        def read(name, size):
            matches = [n for n in archive.namelist() if n.split('/')[-1] == name]
            check(len(matches) == 1, f'Expected one {name}')
            data = archive.read(matches[0])
            check(len(data) == size, f'Unexpected {name} length')
            return data
        reg = read('registers.bin', 152)
        ram = read('internal-ram.bin', 928)
        ext = read('external-ram.bin', 8192)
    check(reg[0x3d] == 0 and reg[0x3f] == 0x0f, 'Unexpected INIT/CONFIG snapshot')
    check(ram[0x28e:0x28e+63] == source[:63], 'RAM copy prefix mismatch')
    print('Exact firmware, startup and lower-code anchors verified.')
    print(f'INIT={reg[0x3d]:02x}, CONFIG={reg[0x3f]:02x}, latch shadow={ext[0x8b2]:02x}')
    print('Copied routine: 85 bytes at file 0x016d6–0x0172a.')
    print('63-byte prefix matches internal RAM at CPU 0x02ee–0x032c.')
    print('No firmware or diagnostic output written; physical mapping remains unverified.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('diagnostics', type=Path)
    args = parser.parse_args()
    audit(args.image.read_bytes(), args.diagnostics)
