#!/usr/bin/env python3
"""Verify transport-stop, special FD dispatch and caller-exit anchors offline."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image

BANK = 0xf400

def audit(image):
    validate_image(image)
    b = image[BANK:BANK+0x10000]
    def at(cpu, hx):
        expected = bytes.fromhex(hx)
        if b[cpu:cpu+len(expected)] != expected:
            raise ValueError(f'Unexpected bytes at {cpu:04x}')
    def branch(cpu, length, dest):
        actual = cpu+length+int.from_bytes(b[cpu+length-1:cpu+length], 'big', signed=True)
        if actual != dest:
            raise ValueError(f'Unexpected branch at {cpu:04x}: {actual:04x}')
    # Special status 0e event is queued as fd under the documented local conditions.
    at(0xa2ab, '810e261813f504037ea33812f5017e1264107a8c03e8257586fd204d')
    at(0xa312, '8607b738c5152210')
    at(0xa405, 'b638c57f38c50e81fa272f81fe26037ea4c281fd26037ea4c2')
    for addr, size, target in ((0xa2af,4,0xa2b6),(0xa2b6,4,0xa338),
                                (0xa2ba,4,0xa338),(0xa2c1,2,0xa338),
                                (0xa2c5,2,0xa314),(0xa419,2,0xa41e)):
        branch(addr,size,target)
    # Controlled ramp, scheduler callback, zero output, and completion flag.
    at(0x7017, 'bd748a127a08fc0a39')
    at(0x7497, '137a011d157b20157a05ce6e0918ce6e4318ff357dff357bce71b4cc041fbd7279bd7390')
    ramp = b[0x6e09:0x6e43]
    assert len(ramp)==58 and ramp[0]==0xaa and ramp[-1]==0x23
    assert all(a>=z for a,z in zip(ramp,ramp[1:]))
    at(0x71b4, 'fe357bbc357d251c7f043e7f289efe356eff35818614b7356bce75b3cc0465bd72792020a600b1289e2406b7043eb7289e08bd7603250108ff357bce71b4cc041fbd727939')
    at(0x75e8, '0cbd6692157a08')
    # Both direct call sites; different treatment of C=1,V=0.
    at(0xa45c, '86febda6f4296dbdaa7b2968f60066f738abbd9d157ea3d5')
    at(0xa4c2, 'bda6f4290925037ea3d5810b260b360736bdb5a632063229010a39')
    for addr,size,target in ((0xa461,2,0xa4d0),(0xa4c5,2,0xa4d0),(0xa4c7,2,0xa4cc),(0xa4ce,2,0xa4db)):
        branch(addr,size,target)
    at(0xa792, '12f42007b738be860b200bbdb8beceb6d6ff38bc860c0d20010c0a39')
    at(0xaa7b, '37183c3c4f5f18ce38e118a70018085cc11f25f65fcea34bff38a986f1bd79c8b60066bd7a3ebd70082950')
    at(0xaac9, 'b638e018ce38e1183a18a7005cbd7779c11f25cf')
    # This checks local branch semantics only, not downstream subroutines.
    def continuation(callsite, a, carry, overflow):
        if overflow: return 0xa4d0
        if callsite==0xa45e: return 0xa463
        if not carry: return 0xa3d5
        return 0xa4d0 if a==0x0b else 0xa4db
    for status in (0x0b,0x0c):
        assert continuation(0xa45e,status,True,False)==0xa463
    assert continuation(0xa4c2,0x0b,True,False)==0xa4d0
    assert continuation(0xa4c2,0x0c,True,False)==0xa4db
    print('Verified FD event creation, queue dispatch, ramp and completion anchors.')
    print('58-entry nonincreasing ramp, aa..23; callback clears output and completion flag.')
    print('Both limit-exit codes continue to AA7B at caller A45E; caller A4C2 distinguishes them.')
    print('Physical motion and event meanings not established; no new patch or device access.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
