#!/usr/bin/env python3
"""Bounded instruction test for a candidate bank-B zero-retry trampoline.
Only in-memory candidate; no image output or device access.
"""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image
from audit_tdc4100_checksum import startup_sum
from audit_tdc4100_controller_crc import crc_msb, POLY32

BANK = 0xf400
HOOK = 0xa72e
CAVE = 0xf385
STUB = bytes.fromhex('36 07 36 7d2013 270d 32 06 32 13f42003 7ea732 7ea73a 32 06 32 8600 b12013 7ea792')


def run(code, pc, a, cc, limit, flag, counter, stops=(0xa732,0xa73a,0xa792,0xa742)):
    """Only instructions present in the tested slices; no interrupt model."""
    stack = []
    mem = {0x2013: limit, 0xf4: flag, 0x38ca: counter}
    def u8():
        nonlocal pc
        value = code[pc]; pc += 1
        return value
    def u16():
        return u8()*256+u8()
    def rel():
        v = u8()
        return v if v < 128 else v-256
    def nz(v):
        return (8 if v & 128 else 0) | (4 if v == 0 else 0)
    for _ in range(32):
        if pc in stops:
            if stack: raise ValueError('Unbalanced stack')
            return pc,a,cc
        op = u8()
        if op == 0x36: stack.append(a)
        elif op == 0x32: a=stack.pop()
        elif op == 0x07: a=cc
        elif op == 0x06: cc=(a & 0xbf) | (a & cc & 0x40) # X cannot be set by TAP
        elif op == 0x7d:
            v=mem[u16()]; cc=(cc & 0xf0)|nz(v)
        elif op == 0x27:
            disp=rel()
            if cc&4: pc+=disp
        elif op == 0x13:
            addr,mask,disp=u8(),u8(),rel()
            if not mem[addr]&mask: pc+=disp
        elif op == 0x7e: pc=u16()
        elif op in (0x86,0xb6):
            a=u8() if op==0x86 else mem[u16()]
            cc=(cc & 0xf1)|nz(a)
        elif op == 0xb1:
            v=mem[u16()]; r=(a-v)&255
            cc=(cc&0xf0)|nz(r)|(2 if (a^v)&(a^r)&128 else 0)|(1 if a<v else 0)
        else: raise ValueError(f'Unexpected opcode {op:02x} at {pc-1:04x}')
    raise ValueError('No exit')


def audit(original):
    validate_image(original)
    assert original[BANK+HOOK:BANK+HOOK+4] == bytes.fromhex('13 f4 20 08')
    assert original[BANK+CAVE-1] == 0x39
    assert original[BANK+CAVE:BANK+0xffc0] == b'\xff'*(0xffc0-CAVE)
    assert original.find(CAVE.to_bytes(2,'big')) == -1
    candidate=bytearray(original)
    candidate[0xa7e3]=0
    candidate[BANK+HOOK:BANK+HOOK+4]=bytes.fromhex('7e f3 85 01')
    candidate[BANK+CAVE:BANK+CAVE+len(STUB)]=STUB
    # Stop at the two original branch continuations rather than executing them.
    code=candidate[BANK:BANK+0x10000]
    stock=original[BANK:BANK+0x10000]
    reference=original[BANK:BANK+0x10000]
    n=0
    for limit in range(25):
        for cc in range(256):
            for flag in (0,0x20):
                for a in (0,0x80,0xff):
                    got=run(code,HOOK,a,cc,limit,flag,0)
                    expected=(run(stock,HOOK,a,cc,limit,flag,0) if limit else
                              run(reference,0xa73a,a,cc,0,flag,0,(0xa792,0xa742)))
                    if got!=expected: raise ValueError((limit,cc,flag,a,got,expected))
                    n+=1
    for counter in range(256):
        for flag in (0,0x20):
            assert run(code,HOOK,0x5a,0xa1,0,flag,counter)==run(reference,0xa73a,0x5a,0xa1,0,flag,0,(0xa792,0xa742))
            n+=1
    checksum=startup_sum(candidate)
    candidate[0xa00:0xa04]=checksum.to_bytes(4,'big')
    delta=crc_msb(bytes(a^b for a,b in zip(original[:-4],candidate[:-4])),32,POLY32,0)
    print(f'Guard length {len(STUB)}, {n} bounded instruction cases passed')
    print(f'Candidate startup checksum {checksum:08x}; conditional transfer delta {delta:08x}')
    print('Code cave is erased-looking, not proven unused. Special FD path and prior call unchanged.')
    print('No image emitted; no controller, interrupt, physical motion or flash test.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
