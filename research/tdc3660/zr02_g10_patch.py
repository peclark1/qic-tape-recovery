#!/usr/bin/env python3
"""G10: repair stock buffer-full loop entry overwritten by G5.
Offline only; no hardware access, no EPROM qualification.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import sha
from zr02_g9_patch import build as build_g9
BASE=0xf710

def build(rom):
    g9,m=build_g9(rom);out=bytearray(g9);edits=[]
    def patch(p,old,new,name):
        if len(old)!=len(new) or out[p:p+len(old)]!=old:raise ValueError((name,hex(p)))
        out[p:p+len(new)]=new;edits.append(dict(name=name,address=f'{p:04X}',old=old.hex(),new=new.hex()))
    # B3A2 sets 04CB=2/04CA=0 for legitimate buffer-full restart.
    # Stock B3AC JMP B313 skips PSHB because B312 already saved it.
    # G5 replaced B312..B314 with JMP, so B313 is now an operand.
    # Recreate precisely the skipped LDAB #0 and original continuation.
    code=bytes.fromhex('c6 00 7e b3 15')
    patch(BASE,b'\xff'*len(code),code,'restore alternate restart entry')
    patch(0xb3ac,bytes.fromhex('7e b3 13'),b'\x7e'+BASE.to_bytes(2,'big'),'redirect buffer-full loop to restored LDAB')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G10 scoped prototype; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g9_sha256=sha(g9),labels={'restart_loop':f'{BASE:04X}'},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    image,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(image)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
