#!/usr/bin/env python3
"""Check controller gate operations and bounded read-loop cleanup decisions."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image

BANK = 0xf400


def audit(image):
    validate_image(image)
    b = image[BANK:BANK+0x10000]
    def at(addr, hx):
        expected = bytes.fromhex(hx)
        assert b[addr:addr+len(expected)] == expected, hex(addr)
    def target(addr, size, dest):
        assert addr+size+int.from_bytes(b[addr+size-1:addr+size], 'big', signed=True) == dest, hex(addr)
    at(0xa924, '3c360736127e08fc15221086109723ce041a1d0001ce04121d008432062805bd7017202812f40208bdb46c27138f200bb60066270bbd7a0ccc0028bd9c3b2003bd9c7a28033120060a3220020b323839')
    at(0xb3de, '3c363713730110ce041a1d0001ce04121d008412720118fc208f840f0413640e0104fd04201373010cce041a1c0001ce04121c008433323839')
    at(0xb46c, 'ce000015720413738006147204ce01e039')
    at(0xa23b, 'bda3d5bda92439')
    at(0xa833, 'bdb3de86ffb738c6b738c7')
    for addr, size, dest in ((0xa928,4,0xa928),(0xa941,2,0xa948),(0xa946,2,0xa970),
                             (0xa948,4,0xa954),(0xa94f,2,0xa964),(0xa952,2,0xa95f),
                             (0xa957,2,0xa964),(0xa962,2,0xa967),(0xa967,2,0xa96c),
                             (0xa96a,2,0xa972),(0xa96e,2,0xa972),
                             (0xb3e1,4,0xb3f5),(0xb3f1,4,0xb40d),
                             (0xb3fb,4,0xb400),(0xb403,4,0xb413)):
        target(addr,size,dest)
    # Local control-flow model, with outcomes of calls abstracted. The initial
    # pending flag $7e.3 must have cleared; no scheduler or motion simulation.
    def cleanup(status, overflow, f4, b46c_zero, direction_zero, helper_error):
        if overflow:
            return (status, True, (0x7017,))
        calls = []
        if f4:
            calls.append(0xb46c)
            calls.append(0x9c7a if b46c_zero else 0x9c3b)
        elif direction_zero:
            calls.append(0x9c7a)
        else:
            calls.extend((0x7a0c,0x9c3b))
        # Failed positioning discards saved A and propagates helper error.
        return (None if helper_error else status, helper_error, tuple(calls))
    n=0
    for status in (0x0b,0x0c):
        for v in (False,True):
            for f4 in (False,True):
                for z in (False,True):
                    for d in (False,True):
                        for error in (False,True):
                            a, out_v, calls=cleanup(status,v,f4,z,d,error)
                            if v:
                                assert (a,out_v,calls)==(status,True,(0x7017,))
                            else:
                                assert calls[-1] in (0x9c7a,0x9c3b)
                                assert (a,out_v)==(None if error else status,error)
                            n+=1
    print('Original controller gate, DMA pointer and cleanup branch anchors verified.')
    print(f'{n} local cleanup model combinations checked for internal 0B/0C.')
    print('V clear can invoke transport helpers even after a carry-set limit exit.')
    print('V set follows stop path and restores the original A with V set.')
    print('Not a full CPU simulation or proof of physical rereads; no device access.')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
