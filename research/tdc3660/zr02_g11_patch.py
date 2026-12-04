#!/usr/bin/env python3
"""G11 corrective candidate: keep native fast recognition and marker validation.
Experimental, not physically qualified. Build only from verified stock ROM.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha
from zr02_g2_patch import build_code as g2_code
from zr02_g3_patch import build_code as g3_code
from zr02_g10_patch import build as build_g10
BASE=0xf720


def build_code():
    a=Asm(BASE)
    def jsr(p):a.emit(f'bd {p:04x}')
    def jmp(p):a.emit(f'7e {p:04x}')
    def restore():a.emit('32 06 33 32')
    # BE90 is reached only after the stock duplicate, expected-successor
    # and +2 rewrite comparisons. X=observed low word minus two. Keep
    # the sampled B status and incoming CCR for the native fallback.
    a.label('distant_gap');a.emit('36 37 07 36 08 08')
    a.emit('c5 0c');a.br(0x26,'stock')
    jsr(g2_code()[1]['guard']);a.br(0x24,'stock')
    a.emit('96 d2');a.br(0x26,'stock')
    jsr(g3_code()[1]['forward_delta']);a.br(0x24,'stock')
    a.emit('1a 83 00 03');a.br(0x25,'stock')
    # Keep actual successor payload, tag as suspect. Same native posting
    # path as G10; no fake data or fabricated missing block descriptor.
    restore();a.emit('09 df cc 7f 00 dc 86 26');jmp(0xbf1f)
    # Original BE90 three INX: already executed two. Restore registers,
    # then perform third INX to obtain exact stock X and Z at BE93.
    a.label('stock');restore();a.emit('08');jmp(0xbe93)
    return a.finish(),a.labels


def build(rom):
    g10,m=build_g10(rom);out=bytearray(g10);code,labels=build_code();edits=[]
    def patch(p,old,new,name):
        if len(old)!=len(new) or out[p:p+len(old)]!=old:raise ValueError((name,hex(p)))
        out[p:p+len(new)]=new;edits.append(dict(name=name,address=f'{p:04X}',old=old.hex(),new=new.hex()))
    for p,n in ((0xbd94,3),(0xbd99,3),(0xbf00,3),(0xbf0c,9)):
        patch(p,g10[p:p+n],rom[p:p+n],'restore native recognition/marker path')
    patch(BASE,b'\xff'*len(code),code,'G11 corrective extension')
    patch(0xbe90,bytes.fromhex('08 08 08'),b'\x7e'+BASE.to_bytes(2,'big'),'defer forward gap checks until after native fast comparisons')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='EXPERIMENTAL corrective candidate; no physical qualification',stock_sha256=sha(rom),prototype_sha256=sha(out),g10_sha256=sha(g10),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    image,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(image)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
