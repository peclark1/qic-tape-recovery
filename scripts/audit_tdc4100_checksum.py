#!/usr/bin/env python3
"""Verify TDC 4100 0801 startup checksum and diagnostic dispatch, offline."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image

# Half-open file offsets, corresponding to two CPU windows in each bank.
RANGES = ((0x0a04, 0x1a00), (0x3a00, 0xfa00),
          (0x10400, 0x11400), (0x13400, 0x1f400))
CHECKSUM_OFFSET = 0x0a00


def startup_sum(image):
    """Sum unsigned bytes, not 16/32-bit words. Does not compute transfer CRC."""
    if len(image) != 131076:
        raise ValueError('Unexpected image size')
    return sum(sum(image[a:b]) for a, b in RANGES) & 0xffffffff


def at(image, off, hexbytes):
    expected = bytes.fromhex(hexbytes)
    if image[off:off+len(expected)] != expected:
        raise ValueError(f'Unexpected bytes at {off:#x}')


def audit(image):
    validate_image(image)
    routine = ('3ccc000018ce0000150820ce1004eb00890024021808088c200026f2'
               'ce4000eb00890024021808088c000026f2140820ce1000eb008900'
               '24021808088c200026f2ce4000eb00890024021808088c000026f2'
               '150820ce10001aac0026081aa30226030c20010d3839')
    for off in (0x452f, 0x13f2f):
        at(image, off, routine)
    stored = int.from_bytes(image[CHECKSUM_OFFSET:CHECKSUM_OFFSET+4], 'big')
    calculated = startup_sum(image)
    if stored != calculated:
        raise ValueError(f'Startup checksum mismatch: {stored:08x} != {calculated:08x}')
    for a, b in RANGES:
        print(f'{a:05x}..{b-1:05x}: {b-a:5d} bytes, sum {sum(image[a:b]):08x}')
    print(f'Startup checksum at {CHECKSUM_OFFSET:05x}: {stored:08x} = {calculated:08x}')
    # Verify linearity and excluded checksum/transfer fields on a temporary RAM copy.
    for off in (0x0a04, 0x0a7e2, 0x10400, 0x1f3ff):
        test = bytearray(image)
        test[off] ^= 1
        delta = test[off] - image[off]
        if startup_sum(test) != (calculated + delta) & 0xffffffff:
            raise ValueError('Unexpected included-byte behavior')
    for off in (0x0a00, 0x0a03, 0x20000, 0x20003):
        test = bytearray(image)
        test[off] ^= 1
        if startup_sum(test) != calculated:
            raise ValueError('Unexpected excluded-byte behavior')
    # Check dispatch table and direct setter; neither is executed by this script.
    at(image, 0xbb6, 'fe2845a60881562412ce10f8163a3aee00ad00')
    at(image, 0xb30, '13ad')
    at(image, 0xb42, '14a3')
    at(image, 0xdad, 'bd4c1eb62019b72991b62062b72992861cbd4bca')
    at(image, 0xe51, 'a617bd823da61427030d20010cbd821ebd7fa7')
    at(image, 0xea3, 'bd4c1e8625bd4bca')
    at(image, 0xee0, '18bd823d')
    at(image, 0x7c3d, 'b7201339')
    print('Diagnostic dispatch and retry-setter anchors verified.')
    print('Original image unchanged. No transfer CRC or physical retry behavior validated.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    audit(parser.parse_args().image.read_bytes())
