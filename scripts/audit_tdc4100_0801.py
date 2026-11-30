#!/usr/bin/env python3
"""Read-only, revision-specific TDC 4100 firmware evidence audit.

The tiny interpreter models only the error-page validator. It neither emulates
transport behavior nor creates a modified firmware file.
"""
import argparse
import hashlib
from pathlib import Path

SHA256 = '10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a'
BASE = 0x0a7dd
ANCHORS = {
    BASE: 'c6033aa600270f8118220bc6053aa6002704811023054f0d0a20020c0a39',
    0x0afb6: '010a2a55b54b29390f67adddafc50000b15e',
    0x19b3d: 'b120132750',
    0x1a941: 'b6390cb12013333224057c390c2003157220',
    0x1ac39: 'b6390cb12013322408fd390d7c390c2003157220',
}


def validate_image(data):
    if len(data) != 131076 or hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('Not the exact verified 0801 specimen (size/hash mismatch)')
    for off, hx in ANCHORS.items():
        expected = bytes.fromhex(hx)
        if data[off:off+len(expected)] != expected:
            raise ValueError(f'Unexpected bytes at {off:#x}')
    for off in (0x0f9fe, 0x1f3fe):
        if data[off:off+2] != b'\x40\xfd':
            raise ValueError('Unexpected reset vector')


def validator(code, read, write, allow_zero=False):
    """Execute the bounded validator; allow_zero models one untaken BEQ only."""
    page = bytearray(12)
    page[3], page[8] = read, write
    pc = x = a = b = 0
    z = c = False
    for _ in range(40):
        at = pc
        op = code[pc]
        pc += 1
        if op == 0xc6:  # LDAB immediate
            b = code[pc]; pc += 1
        elif op == 0x3a:  # ABX
            x += b
        elif op == 0xa6:  # LDAA indexed
            a = page[x + code[pc]]; pc += 1; z = a == 0
        elif op == 0x81:  # CMPA immediate
            v = code[pc]; pc += 1; z = a == v; c = a < v
        elif op in (0x27, 0x22, 0x23, 0x20):
            delta = int.from_bytes(code[pc:pc+1], 'big', signed=True)
            pc += 1
            take = {0x27: z, 0x22: not (c or z), 0x23: c or z, 0x20: True}[op]
            if allow_zero and at == 5 and op == 0x27:
                take = False
            if take:
                pc += delta
        elif op == 0x4f:  # CLRA
            a = 0; z = True; c = False
        elif op == 0x0d:  # SEC
            c = True
        elif op == 0x0c:  # CLC
            c = False
        elif op == 0x0a:  # CLV; V not consumed by this routine
            pass
        elif op == 0x39:  # RTS
            return not c
        else:
            raise ValueError(f'Unsupported opcode {op:#x} at {BASE+at:#x}')
    raise ValueError('Validator did not return')


def audit(data):
    validate_image(data)
    code = data[BASE:BASE+len(bytes.fromhex(ANCHORS[BASE]))]
    accepted = [0, 0]
    for read in range(256):
        for write in range(256):
            for model in (False, True):
                actual = validator(code, read, write, model)
                expected = (0 if model else 1) <= read <= 24 and 1 <= write <= 16
                if actual != expected:
                    raise ValueError(f'Unexpected validation: {read}, {write}, {model}')
                accepted[model] += actual
    print('Exact image SHA-256 and instruction anchors verified.')
    print('Trailing checksum bytes:', data[-4:].hex())
    print('Original validator:', accepted[0], 'accepted of 65536 combinations')
    print('Hypothetical read-zero branch bypass:', accepted[1], 'accepted of 65536 combinations')
    print('Only 16 additional combinations accepted; write bounds unchanged.')
    print('No firmware generated; recovery execution and flash integrity remain unvalidated.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    audit(parser.parse_args().image.read_bytes())
