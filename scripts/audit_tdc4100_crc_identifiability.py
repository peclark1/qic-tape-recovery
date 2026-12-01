#!/usr/bin/env python3
"""Prove CRC ambiguity using only four experimentally volatile bytes.
No output image, no device access; matching a trailer is not validation.
"""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image
from audit_tdc4100_controller_crc import crc_msb, POLY32
from audit_tdc4100_checksum import startup_sum

MASK = 0xffffffff
POS = 0x1f400  # within the 16 bytes proven volatile by the hardware probe


def table_crc(data, seed):
    table = []
    for n in range(256):
        v = n << 24
        for _ in range(8):
            v = ((v << 1) & MASK) ^ (POLY32 if v & 0x80000000 else 0)
        table.append(v)
    for n in data:
        seed = ((seed << 8) & MASK) ^ table[(seed >> 24) ^ n]
    return seed


def basis():
    # Common prefix cancels in a CRC difference. Test each bit in the four
    # experimentally volatile bytes, followed by the rest of the payload.
    tail = bytearray(0x20000 - POS)
    pivots = {}
    for k in range(32):
        tail[k//8] = 1 << (k%8)
        v = table_crc(tail, 0)
        tail[k//8] = 0
        x = 1 << k
        while v:
            p = v.bit_length()-1
            if p not in pivots:
                pivots[p] = v,x
                break
            old, mask = pivots[p]
            v ^= old; x ^= mask
    return pivots


def solve(pivots, delta):
    x = 0
    while delta:
        p = delta.bit_length()-1
        v,m = pivots[p]
        delta ^= v; x ^= m
    return x.to_bytes(4,'little')


def audit(image):
    validate_image(image)
    payload = image[:-4]
    target = int.from_bytes(image[-4:], 'big')
    assert payload[POS:POS+16] == b' '*16
    assert startup_sum(image) == 0x009edf88
    pivots = basis()
    assert len(pivots) == 32
    print('Rank of CRC influence of four proven-volatile bytes:', len(pivots))
    for seed in (0, MASK, 0x9d3344ad):
        raw = table_crc(payload, seed)
        assert raw == crc_msb(payload,32,POLY32,seed)
        x = solve(pivots, raw ^ target)
        test = bytearray(image)
        for i,n in enumerate(x): test[POS+i] ^= n
        assert table_crc(test[:-4],seed) == target
        assert crc_msb(test[:-4],32,POLY32,seed) == target
        assert startup_sum(test)==startup_sum(image)
        assert test[:POS]==image[:POS] and test[POS+4:]==image[POS+4:]
        print(f'Seed {seed:08x}: original readback CRC {raw:08x}; '
              f'a different four-byte substitution can reproduce the trailer')
    print('All three models reproduce the same trailer after changing only volatile bytes.')
    print('Therefore trailer matching cannot establish the seed or original padding.')
    print('No reconstructed image emitted. No transfer convention or flash validation claimed.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
