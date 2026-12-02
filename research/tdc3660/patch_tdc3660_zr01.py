#!/usr/bin/env python3
"""Offline-only experimental TDC 3660 ZR01 patch builder and local dispatch audit.

Not a validated zero-physical-retry firmware. Never use on valuable media.
No hardware I/O; no firmware upload; no automatic overwriting of any file.
"""
import argparse
import hashlib
import json
from pathlib import Path

BASE_SHA = '94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae'
SIZE = 65536
START = 0xBCD0
OLD = bytes.fromhex('96 e3 81 19 26 13 96 d3 81 01 27 08')
NEW = bytes.fromhex('96 d3 81 01 27 0e 96 e3 81 19 26 0d')
TAIL = bytes.fromhex('7f 00 e3 86 22 0b 20 4f bd be 53 20 4a')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def patch(data):
    if len(data) != SIZE or sha(data) != BASE_SHA:
        raise ValueError('Wrong ROM size or SHA-256; no output generated')
    if data[START:START+len(OLD)] != OLD or data[0xBCDC:0xBCE9] != TAIL:
        raise ValueError('Unexpected instruction bytes; no output generated')
    out = data[:START] + NEW + data[START+len(OLD):]
    if len(out) != SIZE or out[:START] != data[:START] or out[START+len(NEW):] != data[START+len(NEW):]:
        raise ValueError('Unexpected modification outside the decision block')
    return out

# Local byte-level interpreter, not a CPU or device emulator. Stop BEFORE executing
# BE53 or BCE9, or AFTER the non-mode-1 failure path returns to BD33.
# Only the opcodes in the original and replacement dispatch are accepted.
N, Z, V, C = 8, 4, 2, 1

def execute_dispatch(code, mode, count, a=0, cc=0):
    mem = {0xD3: mode, 0xE3: count}
    pc = START
    for _ in range(12):
        if pc in (0xBCE4, 0xBCE9, 0xBD33):
            return pc, a, cc, mem[0xE3]
        i = pc-START
        if not 0 <= i < len(code):
            raise ValueError(f'Unexpected PC {pc:04X}')
        op = code[i]
        if op in (0x96, 0x86): # LDAA direct/immediate
            a = mem[code[i+1]] if op == 0x96 else code[i+1]
            cc = (cc & ~(N|Z|V)) | (N if a&128 else 0) | (Z if not a else 0)
            pc += 2
        elif op == 0x81: # CMPA immediate, preserves H and upper flags
            rhs = code[i+1]; r = (a-rhs)&255
            cc = (cc & ~(N|Z|V|C)) | (N if r&128 else 0) | (Z if r==0 else 0) | (V if (a^rhs)&(a^r)&128 else 0) | (C if a<rhs else 0)
            pc += 2
        elif op in (0x20, 0x26, 0x27):
            disp = int.from_bytes(code[i+1:i+2], 'big', signed=True)
            take = op==0x20 or (op==0x26 and not cc&Z) or (op==0x27 and bool(cc&Z))
            pc += 2 + (disp if take else 0)
        elif op == 0x7F and code[i+1:i+3] == b'\x00\xe3': # CLR E3
            mem[0xE3] = 0
            cc = (cc & ~(N|Z|V|C)) | Z
            pc += 3
        elif op == 0x0B: # SEV
            cc |= V
            pc += 1
        else:
            raise ValueError(f'Unexpected opcode {op:02X} at {pc:04X}')
    raise ValueError('Local dispatch did not reach a stop point')

def audit():
    checks = 0; changed = 0
    for mode in range(256):
        for count in range(256):
            # Different incoming flags exercise preservation of upper CCR bits.
            for cc in (0, 0xff, 0x10, 0xa5):
                old = execute_dispatch(OLD+TAIL, mode, count, 0x55, cc)
                new = execute_dispatch(NEW+TAIL, mode, count, 0x55, cc)
                if mode == 1 and count != 25:
                    expected = execute_dispatch(OLD+TAIL, 1, 25, 0x55, cc)
                    # E3 must remain unmodified until the existing handler resets it.
                    if new != (expected[0], expected[1], expected[2], count) or old[0] != 0xBCE9:
                        raise RuntimeError(f'Unexpected mode-1 dispatch {count}: {old} -> {new}')
                    changed += 1
                elif old != new:
                    raise RuntimeError(f'Stock dispatch changed for mode={mode} count={count}: {old} -> {new}')
                checks += 1
    return {'local_dispatch_cases': checks, 'intentional_changed_cases': changed,
            'unchanged_cases': checks-changed, 'hardware_validated': False,
            'scope': 'local instructions only; stops before downstream handler or retry routine'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', nargs='?', type=Path)
    parser.add_argument('output', nargs='?', type=Path)
    parser.add_argument('--audit-only', action='store_true')
    parser.add_argument('--experimental', action='store_true', help='acknowledge this is an unvalidated ROM candidate')
    args=parser.parse_args()
    result = audit()
    if args.audit_only:
        print(json.dumps(result, indent=2)); return
    if not args.original or not args.output or not args.experimental:
        parser.error('provide ORIGINAL OUTPUT --experimental or --audit-only')
    if args.original.resolve()==args.output.resolve():
        parser.error('output must differ from original')
    manifest = args.output.with_name(args.output.name+'.json')
    if args.output.exists() or manifest.exists():
        parser.error('refusing to overwrite existing output or manifest')
    base = args.original.read_bytes()
    out = patch(base)
    report = {'name':'ZR01', 'status':'experimental; local control flow only; not qualified for archival media',
              'original_sha256':sha(base),'candidate_sha256':sha(out),'size':len(out),
              'range':f'{START:04X}-{START+len(NEW)-1:04X}', 'original_hex':OLD.hex(' '), 'patched_hex':NEW.hex(' '),
              'changed_bytes':[{'offset':f'0x{i:04X}','before':f'{a:02X}','after':f'{b:02X}'} for i,(a,b) in enumerate(zip(base,out)) if a!=b],
              'integrity':'B7FE A55A marker and vectors unchanged; no full ROM integrity algorithm established; no checksum compensation applied',
              'limitations':['Mode D3=1 is shared by positioning flows; read-only hardware experiments only', 'Upstream repositioning and downstream host residual/position behavior remain unverified','Does not guarantee zero physical rereads or uninterrupted transport'],
              'audit':result}
    with args.output.open('xb') as f: f.write(out)
    with manifest.open('x',encoding='utf8') as f: json.dump(report,f,indent=2); f.write('\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__': main()
