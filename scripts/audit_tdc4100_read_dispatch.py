#!/usr/bin/env python3
"""Verify READ(6) dispatch and transport-loop/return-code evidence offline."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image


def audit(image):
    validate_image(image)
    a = image[0x3a00:0xfa00]
    b = image[0x13400:0x1f400]
    def at(bank, addr, hx):
        expected = bytes.fromhex(hx)
        if bank[addr-0x4000:addr-0x4000+len(expected)] != expected:
            raise ValueError(f'Unexpected anchor at {addr:04x}')
    def branch(bank, addr, op, dest, length=2):
        p=addr-0x4000
        assert bank[p]==op,hex(addr)
        assert addr+length+int.from_bytes(bank[p+length-1:p+length],'big',signed=True)==dest,hex(addr)
    # Bank A: group 0 index = CDB opcode * 8; pointer at entry +6.
    at(a,0xd5e3,'373c183c18ce2cef18a60085e02615ced49bc6083d3aec0626037ed68bfd2bd7c606201a')
    at(a,0xd669,'fe2bd7bdd747ad00')
    for op, addr, hx in ((8,0x9e50,'001c0000003c9e50'),(10,0x1dc2,'001e0000003c1dc2'),(21,0xaade,'000effff003caade'),(26,0xb64e,'001700ff003cb64e')):
        entry=0xd49b+8*op
        at(a,entry,hx)
        assert int.from_bytes(a[entry-0x4000+6:entry-0x4000+8],'big')==addr
        print(f'Group 0 opcode {op:02x}: entry {entry:04x}, handler {addr:04x}')
    at(a,0xd6d9,'36b62cf0850127030d20010c3239')
    at(a,0x9e50,'bdd48cbd1da72966bdd6d92434bdd72b29158601bd8098290ebddb24bd9ed0291abdd47d0a2058')
    at(a,0x9e91,'bddb30bdd72b29128601bd8098290bbd9f232919bdd47d0a2024')
    branch(a,0x9e5b,0x24,0x9e91)
    at(a,0x8098,'373c183c81062232156f0337ce7cf5ff29c5c6363df329c5fd29c5b629c4c6033df329c58f331aee0027073c18ad00382908e602f729c4bd86311838383339')
    # Operation 01's normal state-0 entry calls 86c9; not all states do so.
    at(a,0x7d2b,'86c901')
    # Bank B: independent internal dispatch table, not the SCSI opcode table.
    at(b,0x9f92,'3637b638af841fce9faac603a10027033a20f9ee01333239')
    at(b,0x9faa,'009f78019fc205a15b03a0ec02a05f04a0fb06a16a07a111')
    at(b,0xa095,'b638b2bda1f32935c601f738b2f738b38107260515670420b78105271a8106271a8109260a8600b738b2b738b32008810b260b861b200686182002861a0b39')
    at(b,0xa1f3,'7f38c515f4e77f00f5368600bde82b32810027148101272181032605bda5a62003bda50f29252011bd886b291ebdb639ceb4b2ff38bc14f4027f38ca7f390cccfffffd390dbda7c8bda3d5bda92439')
    at(b,0xa3d5,'bda7fb28037ea4d00e13f44006bdea0415f440bd968928037ea4d024037ea482bdb6b22805860c7ea4dbb638c527d90f')
    at(b,0xa7fb,'3c37367f38c513f48003bd70ffbd85c3cea242ff38a9bd7008bd9689292f2529b62018126601068106240620ec810622e812f48003bd9d15bdb3de86ffb738c6b738c7070fbdaa5b060a32200131')
    at(b,0x7008,'136601060dbd712e20040dbd717539')
    at(b,0xa45c,'86febda6f4296dbdaa7b2968f60066f738abbd9d157ea3d5')
    at(b,0xa4c2,'bda6f4290925037ea3d5810b260b360736bdb5a632063229010a39')
    at(b,0xa924,'3c360736127e08fc15221086109723ce041a1d0001ce04121d008432062805bd7017202812f40208bdb46c27138f200bb60066270bbd7a0ccc0028bd9c3b2003bd9c7a28033120060a3220020b323839')
    for addr,op,dest in ((0xa461,0x29,0xa4d0),(0xa466,0x29,0xa4d0),(0xa4c5,0x29,0xa4d0),(0xa4c7,0x25,0xa4cc),(0xa4ce,0x26,0xa4db),(0xa0b0,0x27,0xa0cc),(0xa0b4,0x27,0xa0d0),(0xa0c6,0x26,0xa0d3)):
        branch(b,addr,op,dest)
    # Local status translation following successful (V clear) A1F3 return.
    # Interpret actual bytes from A0A5 through RTS/loop destination.
    def translate(status):
        pc=0xa0a5; acc=status; z=False; v=False; cleared=False
        for _ in range(40):
            if pc==0xa065: return 'loop',acc,v,cleared
            op=b[pc-0x4000]; pc+=1
            def imm():
                nonlocal pc
                x=b[pc-0x4000];pc+=1;return x
            if op==0x81:
                rhs=imm(); diff=(acc-rhs)&255;z=diff==0;v=bool((acc^rhs)&(acc^diff)&128)
            elif op in (0x26,0x27,0x20):
                rel=imm();rel=rel if rel<128 else rel-256
                if op==0x20 or (op==0x27 and z) or (op==0x26 and not z):pc+=rel
            elif op==0x86:acc=imm();z=acc==0;v=False
            elif op==0xb7:
                dst=imm()*256+imm();assert dst in (0x38b2,0x38b3);cleared=acc==0;z=acc==0;v=False
            elif op==0x15:
                assert (imm(),imm())==(0x67,4);v=False
            elif op==0x0b:v=True
            elif op==0x39:return 'return',acc,v,cleared
            else:raise ValueError(hex(op))
        raise ValueError('Budget exceeded')
    # 0B is translated to 1B with V set; 0C is preserved with V clear.
    for code, expected in {5:('return',0x18,True,False),6:('return',0x1a,True,False),7:('loop',7,False,False),9:('return',0x18,True,True),0x0b:('return',0x1b,True,False),0x0c:('return',0x0c,False,False)}.items():
        actual=translate(code)
        assert actual==expected,(code,actual,expected)
        print(f'Internal status {code:02x} -> {actual}')
    print('READ fixed/variable dispatch and bank B transport restart anchors verified.')
    print('Host-to-transport request bridge and SCSI sense translation not fully traced.')
    print('No candidate change, full emulation, motion test, or device access.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
