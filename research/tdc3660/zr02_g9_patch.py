#!/usr/bin/env python3
"""Offline G9: validate queue geometry and ownership before native rearm.
No hardware access. Not a burnable release.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha
from zr02_g6_patch import build_code as g6_code
from zr02_g8_patch import build as build_g8
BASE=0xf6a0


def build_code():
    a=Asm(BASE)
    a.label('rearm_checked');a.emit('3c') # preserve X as original guard does
    a.emit('b6 04 ca 81 fe');a.br(0x27,'fail')
    a.emit('96 83 85 20');a.br(0x26,'fail') # pending start/command state
    # 0062 is ring length in bytes; 0060 is configured upper bound.
    a.emit('dc 62 1a 83 00 0c');a.br(0x25,'fail')
    a.emit('1a 83 00 f0');a.br(0x22,'fail')
    a.emit('c5 01');a.br(0x26,'fail')
    a.emit('de 62 9c 60');a.br(0x22,'fail')
    # 8D8B sets inclusive last slot = base + length - 2.
    # Reject malformed bounds before original guard dereferences any slot.
    for end,start in [(0xa6,0xa8),(0xb4,0xb6)]:
        a.emit(f'dc {end:02x} 93 {start:02x}');a.br(0x25,'fail')
        a.emit('c3 00 02');a.br(0x25,'fail');a.emit('8f 9c 62');a.br(0x26,'fail')
    # A4 is used in 8EE8's modular distance calculation. Validate it too.
    a.emit('de a4 9c a8');a.br(0x25,'fail');a.emit('9c a6');a.br(0x22,'fail')
    a.emit('96 a5 85 01');a.br(0x26,'fail')
    # Queue producer and consumer must agree, as in G8's live guard.
    a.emit('de b2 9c ac');a.br(0x26,'fail')
    a.emit('38');a.emit(f'7e {g6_code()[1]["rearm_guard"]:04x}')
    a.label('fail');a.emit('38 0c 39')
    return a.finish(),a.labels


def build(rom):
    g8,m=build_g8(rom);out=bytearray(g8);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    patch(BASE,b'\xff'*len(code),code,'G9 offline extension')
    old=b'\xbd'+g6_code()[1]['rearm_guard'].to_bytes(2,'big')
    new=b'\xbd'+labels['rearm_checked'].to_bytes(2,'big')
    for p in (0xf405,0xf430,0xf458,0xf555):patch(p,old,new,'validate rearm ring geometry and pending state')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G9 scoped prototype; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g8_sha256=sha(g8),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
