#!/usr/bin/env python3
"""Audit AA7B event sampling and execute the AAFB midpoint slice offline."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image

BANK = 0xf400


def midpoint(code, samples):
    """Bounded HC11 interpreter for the exact AAFB slice; no hardware."""
    mem = dict(enumerate(samples, 0x38e1))
    a = b = y = 0
    c = z = n = v = False
    pc = 0xaafb
    stack = []
    def byte():
        nonlocal pc
        value = code[pc]; pc += 1
        return value
    def word():
        return byte()*256 + byte()
    def flags(value, width):
        nonlocal z, n
        z = not value
        n = bool(value & (1 << (width-1)))
    def cmp(left, right, width):
        nonlocal c, v
        mask = (1 << width)-1
        r = (left-right)&mask
        flags(r,width)
        c = left < right
        v = bool((left^right)&(left^r)&(1<<(width-1)))
    for _ in range(512):
        op = byte()
        if op == 0x37: stack.append(b)
        elif op == 0x33: b = stack.pop()
        elif op == 0x18:
            sub = byte()
            if sub == 0x3c: stack.append(y)
            elif sub == 0x38: y = stack.pop()
            elif sub == 0xce: y = word(); flags(y,16); v=False
            elif sub == 0xe6: b=mem[y+byte()]; flags(b,8); v=False
            elif sub in (8,9): y=(y+(1 if sub==8 else -1))&65535; z=not y
            elif sub == 0x8c: cmp(y,word(),16)
            else: raise ValueError(hex(sub))
        elif op == 0x86: a=byte(); flags(a,8); v=False
        elif op == 0xc1: cmp(b,byte(),8)
        elif op == 0x81: cmp(a,byte(),8)
        elif op in (0x24,0x26,0x2d,0x2f,0x20):
            d=byte(); d=d if d<128 else d-256
            take={0x24:not c,0x26:not z,0x2d:n!=v,0x2f:z or n!=v,0x20:True}[op]
            if take: pc+=d
        elif op in (0x4c,0x4a):
            v=(a==(0x7f if op==0x4c else 0x80)); a=(a+(1 if op==0x4c else -1))&255; flags(a,8)
        elif op == 0xb7: mem[word()]=a; flags(a,8); v=False
        elif op == 0xbb:
            right=mem[word()]; r=(a+right)&255; c=a+right>255; v=bool(~(a^right)&(a^r)&128); a=r; flags(a,8)
        elif op == 0x47: c=bool(a&1); a=(a>>1)|(a&128); flags(a,8); v=n!=c
        elif op == 0x39:
            assert not stack
            return tuple(mem[i] for i in (0x3900,0x3901,0x3902))+(a,)
        else: raise ValueError(f'Unexpected opcode {op:02x} at {pc-1:04x}')
    raise ValueError('Instruction budget exceeded')


def expected(samples):
    hits=[i-15 for i,v in enumerate(samples) if v>=5]
    left=min(hits, default=15); right=max(hits, default=-15)
    middle=(left+right)//2
    return tuple(v&255 for v in (left,right,middle,max(-9,min(9,middle))))


def audit(image):
    validate_image(image)
    b=image[BANK:BANK+0x10000]
    def at(addr,hx):
        data=bytes.fromhex(hx)
        assert b[addr:addr+len(data)]==data,hex(addr)
    at(0xaa7b,'37183c3c4f5f18ce38e118a70018085cc11f25f65fcea34bff38a986f1bd79c8b60066bd7a3ebd70082950')
    at(0xaaa6,'bd85c3bdb3de7f38e018ce000b18ff28a0bd9689293a2524b638c5261f18fe28a026eeb638e018ce38e1183a18a7005cbd7779c11f25cfbdaafb20047f38c54fce04121d0084bd79c8b60066bd7a3e0a3818383339')
    at(0xa34b,'f60414b6041d85012704c5082705bdb3de2013bdb4a48112270c81132605b738c520037c38e039')
    at(0x9ec3,'ce04141f004007fe38a9ad002021')
    at(0xaafb,'37183c86f118ce38e118e600c10524094c1808188c38ff26f0b73900860f18ce38ff18e600c10524094a1809188c38e126f0b73901bb390047b7390281002d0881092f0a8609200681f7240286f718383339')
    at(0x6f46,'18fe28a02706180918ff28a0')
    at(0xa463,'bdaa7b2968f60066f738abbd9d157ea3d5bdaa7b2957')
    at(0xa8d6,'bdaa7b292b14f50820a1')
    cases=[[0]*31]
    for left in range(31):
        for right in range(left,31):
            s=[4]*31; s[left]=s[right]=5; cases.append(s)
    for index in range(31):
        for value in range(256):
            s=[0]*31; s[index]=value; cases.append(s)
    cases.extend(([255]*31,[i for i in range(31)],[255-i for i in range(31)]))
    for s in cases:
        actual=midpoint(b,s)
        assert actual==expected(s),(s,actual,expected(s))
    print(f'{len(cases)} midpoint instruction cases passed; threshold=5, result clamp=-9..9.')
    print('AA7B clears counter once; A34B increments on selected events, samples cumulative mod 256.')
    print('AAFB result is recorded in $3900..$3902; AA7B clears A before applying zero offset.')
    print('No proven physical reread classification; no patch or hardware access.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
