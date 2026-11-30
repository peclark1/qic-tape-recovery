#!/usr/bin/env python3
"""Verify stock 0801 WRITE BUFFER header/CRC call path; no device access."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image


def audit(image):
    validate_image(image)
    def at(off, hx):
        want = bytes.fromhex(hx)
        if image[off:off+len(want)] != want:
            raise ValueError(f'Unexpected instruction bytes at {off:#x}')
    def branch(off, cpu, opcode, dest, length=2):
        if image[off] != opcode:
            raise ValueError(f'Unexpected branch opcode at {off:#x}')
        actual = cpu + length + int.from_bytes(image[off+length-1:off+length], 'big', signed=True)
        if actual != dest:
            raise ValueError(f'Unexpected branch target {actual:#x}, expected {dest:#x}')
    # The same command handler branches to the save path only for mode 5.
    at(0xbc43, 'bdc382810027068105270a200fce2b0ebdc49e2007bdc4d92002')
    branch(0xbc48, 0xc248, 0x27, 0xc250)
    branch(0xbc4c, 0xc24c, 0x27, 0xc258)
    branch(0xbc4e, 0xc24e, 0x20, 0xc25f)
    at(0xbbf1, 'bdc382810527600a2064')
    branch(0xbbf6, 0xc1f6, 0x27, 0xc258)
    # Header check precedes CRC; cross-bank stubs map different functions.
    at(0xbed9, '373cce0000bd531c2944bd8dd9294ef60062c5012704c5022740ce0000bd530d2929')
    at(0x4d0d, '3434183c3c36370736ce163a7e4cf0')
    at(0x4d1c, '3434183c3c36370736ce156e7e4cf0')
    branch(0xbee1, 0xc4e1, 0x29, 0xc527)
    branch(0xbef9, 0xc4f9, 0x29, 0xc524)
    # Register programming, 128 iterations, result streaming and trailer compare.
    at(0x10a61, '8658b7041318ce0410181d02840101181c02908f048f0fff0420')
    at(0x10a8f, 'c680861db70411181c030186ff4a26fd5a2714181f0601fb0808181d0301ff0420181c030120e4181f0601fb')
    branch(0x10ab4, 0x16b4, 0x20, 0x169a)
    at(0x10abb, '3c3c1830ce04141f00801418ec0118ed0018a60318a702b6041118a70320e8')
    branch(0x10ac2, 0x16c2, 0x1f, 0x16da, 4)
    at(0x10ada, '18ec0ac302008f5fbd195c18a1002618bd195c18a1012610bd195c18a1022608bd195c18a1032715')
    branch(0x10ae8, 0x16e8, 0x26, 0x1702)
    branch(0x10af0, 0x16f0, 0x26, 0x1702)
    branch(0x10af8, 0x16f8, 0x26, 0x1702)
    branch(0x10b00, 0x1700, 0x27, 0x1717)
    at(0x10b02, '181c0d02867d18a70e18ec0218ed0a18ec0018ed083838')
    at(0x10d5c, 'ff0428f7042ab604173cce041e1f0001fc38b604175c26010839')
    # CRC failure path discards computed X/Y before host sense handling.
    at(0xbf24, 'ce00004f18ce0000bdd79b8628200286260b')
    # A second caller verifies header then CRC but also leads to update code.
    at(0x7b65, 'ce0038bd531c2916bd530d2911ce0ffb864043bd52fece0038bd52d1')
    print('Exact-image WRITE BUFFER mode dispatch, header and CRC call anchors verified.')
    print('Controller result is streamed from $0411, last four bytes compared in order.')
    print('CRC mismatch sets saved V, returns A=0x7d and computed Y:X; save handler clears X/Y.')
    print('Mode 4 staging bypasses save verifier; no safe host CRC-only endpoint established.')
    print('No CRC convention, modified firmware, or hardware operation validated by this audit.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('image', type=Path)
    audit(p.parse_args().image.read_bytes())
