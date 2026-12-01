#!/usr/bin/env python3
"""Offline test of the actual candidate validator bytes; never emits firmware."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import BASE, ANCHORS, validate_image, validator
from audit_tdc4100_checksum import CHECKSUM_OFFSET, startup_sum


def audit(original):
    validate_image(original)
    candidate = bytearray(original)
    if candidate[BASE+5:BASE+7] != b'\x27\x0f':
        raise ValueError('Unexpected read-zero branch')
    candidate[BASE+6] = 0  # BEQ +0: fall-through on either outcome
    code = candidate[BASE:BASE+len(bytes.fromhex(ANCHORS[BASE]))]
    count = 0
    for read in range(256):
        for write in range(256):
            result = validator(code, read, write)
            if result != (read <= 24 and 1 <= write <= 16):
                raise ValueError(f'Unexpected acceptance for {read}, {write}')
            count += result
    checksum = startup_sum(candidate)
    if count != 400 or checksum != 0x009edf79:
        raise ValueError('Unexpected candidate count/checksum')
    candidate[CHECKSUM_OFFSET:CHECKSUM_OFFSET+4] = checksum.to_bytes(4, 'big')
    changes = [(i, a, b) for i, (a,b) in enumerate(zip(original,candidate)) if a != b]
    if changes != [(0xa03,0x88,0x79),(0xa7e3,0x0f,0x00)]:
        raise ValueError('Unexpected byte changes')
    if startup_sum(candidate) != int.from_bytes(candidate[CHECKSUM_OFFSET:CHECKSUM_OFFSET+4],'big'):
        raise ValueError('Candidate startup checksum mismatch')
    print('Concrete branch-displacement model:', count, 'accepted of 65536 combinations')
    print(f'Candidate startup checksum: {checksum:08x}')
    for offset, before, after in changes:
        print(f'{offset:05x}: {before:02x} -> {after:02x}')
    print('Transfer CRC remains unresolved; this is not a loadable firmware image.')
    print('No modified image emitted, no device access, no physical reread test.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    audit(parser.parse_args().image.read_bytes())
