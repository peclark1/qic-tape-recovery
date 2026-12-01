#!/usr/bin/env python3
"""Reproduce embedded 0801 controller loopback CRC vectors, offline only."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image

POLY32 = 0x140a0445
POLY16 = 0x1021
TABLE32 = bytes.fromhex('005511224488f05d192400aa11224488a181024f')
TABLE16 = bytes.fromhex('00551122448810bc00aa112244880c8b')


def crc_msb(data, width, polynomial, initial=None):
    """Unreflected MSB-first direct CRC, no final XOR or added trailing zeros."""
    mask = (1 << width) - 1
    state = mask if initial is None else initial
    for byte in data:
        state ^= byte << (width - 8)
        for _ in range(8):
            state = ((state << 1) & mask) ^ (polynomial if state >> (width - 1) else 0)
    return state


def at(image, offset, expected):
    if image[offset:offset + len(expected)] != expected:
        raise ValueError(f'Unexpected bytes at {offset:#x}')


def audit(image):
    validate_image(image)
    for offset in (0x1c2bd, 0x1c35f, 0x1c471):
        at(image, offset, TABLE32)
    at(image, 0x1c3ea, TABLE16)
    # The two loopback routines load test data and explicitly write the same
    # initial byte three times and four subsequent table bytes to $0411.
    for offset, anchor in ((0x1c2f5, 'cecebd7f2882bdd0fc'),
                           (0x1c397, 'cecf5f7f2882bdd0fc'),
                           (0x1c41e, 'cecfea7f2882bdd1ff'),
                           (0x1c4a9, 'ced0717f2882bdd0fc')):
        at(image, offset, bytes.fromhex(anchor))
    for off in (0x1c550, 0x1c64f):
        at(image, off, bytes.fromhex('ee04e600861db70411f70411f70411f70411181c0001cc0017bddbeea602b70411a603b70411a604b70411a605b70411'))
    for table, width, poly, size in ((TABLE16,16,POLY16,512),(TABLE32,32,POLY32,1024)):
        stride = 6 + width//8
        for pos in (0,stride):
            prefix, fill = table[pos:pos+2]
            control = table[pos+2:pos+6]
            expected = int.from_bytes(table[pos+6:pos+stride], 'big')
            actual = crc_msb(bytes([prefix])*3 + bytes([fill])*size + control,width,poly)
            if actual != expected:
                raise ValueError('Loopback vector mismatch')
            print(f'{width}-bit: {fill:02x} x {size} + {control.hex()}, expected={expected:0{width//4}x}, calculated={actual:0{width//4}x}')
        print(f'{width}-bit state after three zero bytes: {crc_msb(bytes(3),width,poly):0{width//4}x}')
    # Report transfer CRC candidates, explicitly not validated transfer conventions.
    stored = int.from_bytes(image[-4:], 'big')
    print(f'Transfer trailer: {stored:08x}')
    for n in (0,3):
        candidate = crc_msb(bytes(n)+image[:-4],32,POLY32)
        print(f'Readback payload CRC with {n} leading zeros: {candidate:08x}')
    print('Four embedded controller test results reproduced exactly.')
    print('Transfer convention and original distribution padding remain unverified.')
    print('No device access, no modified image produced.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    audit(parser.parse_args().image.read_bytes())
