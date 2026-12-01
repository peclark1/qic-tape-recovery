#!/usr/bin/env python3
"""Audit retry control-flow anchors and bounded branch cases; no firmware output."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image

BANK = 0xf400

def audit(image):
    validate_image(image)
    def at(cpu, hx):
        expected = bytes.fromhex(hx)
        if image[BANK+cpu:BANK+cpu+len(expected)] != expected:
            raise ValueError(f'Unexpected bytes at {cpu:04x}')
    def branch(cpu, length, dest):
        end = BANK+cpu+length
        actual = cpu+length+int.from_bytes(image[end-1:end], 'big', signed=True)
        if actual != dest:
            raise ValueError(f'Unexpected branch at {cpu:04x}: {actual:04x}')
    at(0xa6f4, '16ce04121d0084c1fd262cfc38c314f502bd9cbc28037ea7ad250ecc0064bd9c3b28037ea7ad7ea7ab14f501bd9c7a28037ea7ad7ea7ab')
    at(0xa72b, 'bd701713f42008fe38c38c00d22208b638cab120132750fc38c3bd9c3b29632000fc38c31a8300d22256f638ca5cf738ca')
    at(0xa75c, '13640114c1022f47')
    at(0xa784, '18a600bd79c8b60066bd7a3e2019')
    at(0xa792, '12f42007b738be860b200bbdb8beceb6d6ff38bc860c0d20010c0a39')
    at(0xb541, 'b6390cb12013333224057c390c2003157220')
    at(0xb553, '1a8301a42203cc01a48f86112041')
    at(0xb838, '36b6390cb12013322408fd390d7c390c2003157220')
    at(0xa45c, '86febda6f4')
    at(0xa4bf, '14f480bda6f4')
    for cpu, length, dest in ((0xa6fd,2,0xa72b),(0xa72e,4,0xa73a),
                              (0xa738,2,0xa742),(0xa740,2,0xa792),
                              (0xa748,2,0xa7ad),(0xa753,2,0xa7ab),
                              (0xa75c,4,0xa774),(0xb549,2,0xb550),
                              (0xb840,2,0xb84a)):
        branch(cpu,length,dest)
    # Model the local branch decisions only, not called routines. Values at
    # the two comparisons of $38c3 can differ because $9c3b intervenes.
    def path(limit, count, flag, before, after, overflow, profile, guard=False):
        if (guard and limit == 0) or (not (flag and before > 210) and count == limit):
            return 'limit_exit'
        if overflow:
            return 'callee_error'
        if after > 210:
            return 'distance_exit'
        new_count = (count+1)&255
        # BLE is signed: after CMPB #2, B >= 128 is also <= 2.
        if profile and (new_count <= 2 or new_count >= 128):
            return 'increment_only'
        return 'offset_path'
    assert path(0,0,False,0,0,False,False)=='limit_exit'
    assert path(0,1,False,0,0,False,False)=='offset_path'
    assert path(0,0,True,211,210,False,False)=='offset_path'
    total=0
    for limit in range(25):
        for count in range(256):
            for flag in (False,True):
                for before in (0,210,211,65535):
                    for after in (0,210,211,65535):
                        for overflow in (False,True):
                            for profile in (False,True):
                                old=path(limit,count,flag,before,after,overflow,profile)
                                new=path(limit,count,flag,before,after,overflow,profile,True)
                                assert (new=='limit_exit') if limit==0 else (new==old)
                                total+=1
    print('Verified branch anchors and targets on exact original image.')
    print('Stock zero-count counterexamples: nonzero counter; special bypass with distance decrease.')
    print(f'{total} local branch combinations checked for hypothetical zero-only guard.')
    print('Positive limits unchanged in model; special FD entry and other paths outside model.')
    print('No executable patch, full CPU simulation, or motion validation.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
