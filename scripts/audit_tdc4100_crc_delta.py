#!/usr/bin/env python3
"""Verify transfer DMA anchors and conditional CRC delta, without emitting firmware."""
import argparse
from pathlib import Path
from audit_tdc4100_0801 import validate_image
from audit_tdc4100_controller_crc import crc_msb, POLY32, at


def audit(image):
    validate_image(image)
    # Transfer verifier initializes aligned X and converts the byte-buffer
    # X coordinate to the separate controller's DMA address units via LSRD.
    at(image, 0x10a43, bytes.fromhex('8f8401c4fc8f'))
    at(image, 0x10a74, bytes.fromhex('8f048f0fff0420'))
    at(image, 0x10a8f, bytes.fromhex('c680861db70411181c030186ff4a26fd5a2714181f0601fb0808181d0301ff0420181c030120e4'))
    # The same conversion occurs in two other controller setup paths.
    for off in (0x10fcf, 0x11138):
        at(image, off, bytes.fromhex('8f048fff0420'))
    # Direct bank-B caller, including its update on successful validation.
    at(image, 0x14ee0, bytes.fromhex('ce0000bd163a2912ce0ffb86f7bd098ece0000c603bdf001'))
    if image[0x14ee6:0x14ee8] != bytes.fromhex('2912'):
        raise ValueError('Unexpected alternate caller branch')
    payload = image[:-4]
    delta = bytearray(len(payload))
    for offset, old, new, expected in ((0xa03,0x88,0x79,0xd75b072b),
                                       (0xa7e3,0x0f,0x00,0x989d29d6)):
        if payload[offset] != old:
            raise ValueError('Unexpected original byte')
        individual = bytearray(len(payload))
        individual[offset] = old ^ new
        value = crc_msb(individual,32,POLY32,0)
        if value != expected:
            raise ValueError('Unexpected individual delta')
        delta[offset] = individual[offset]
        print(f'{offset:05x}: conditional CRC XOR contribution {value:08x}')
    xor = crc_msb(delta,32,POLY32,0)
    if xor != 0x4fc62efd:
        raise ValueError('Unexpected combined delta')
    candidate = bytes(a ^ b for a,b in zip(payload,delta))
    for seed in (0,0xffffffff,0x9d3344ad):
        original_crc = crc_msb(payload,32,POLY32,seed)
        candidate_crc = crc_msb(candidate,32,POLY32,seed)
        if original_crc ^ candidate_crc != xor:
            raise ValueError('Seed-independence test failed')
        print(f'Seed {seed:08x}: {original_crc:08x} XOR {candidate_crc:08x} = {xor:08x}')
    print(f'Conditional delta applied to original trailer: {int.from_bytes(image[-4:],"big") ^ xor:08x}')
    print('NOT a verified transfer CRC or loadable image; unknown original padding and controller conventions remain.')
    print('No firmware emitted, no device access.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    audit(p.parse_args().image.read_bytes())
