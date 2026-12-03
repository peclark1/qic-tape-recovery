#!/usr/bin/env python3
"""ZR02 forward-gap ROM prototype, OFFLINE ONLY. Not qualified for an EPROM.
Builds from exact stock ROM, not ZR01. No hardware access.
"""
import argparse, hashlib, json
from pathlib import Path
SHA='94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae'
BASE=0xecc0
class Asm:
    def __init__(self, base): self.base=base; self.b=bytearray(); self.labels={}; self.fix=[]
    def emit(self,s): self.b.extend(bytes.fromhex(s))
    def label(self,n): assert n not in self.labels; self.labels[n]=self.base+len(self.b)
    def br(self,op,label): self.b.extend((op,0)); self.fix.append((len(self.b)-1,label))
    def finish(self):
        for i,l in self.fix:
            d=self.labels[l]-(self.base+i+1); assert -128<=d<=127; self.b[i]=d&255
        return bytes(self.b)

def build_code():
    a=Asm(BASE)
    a.label('long_recognition')
    # BD99 JSR enters with X=observed low word, B=sampled controller status.
    # Save original register/CCR state for exact stock fallback.
    a.emit('36 37 07 36') # PSHA PSHB TPA PSHA
    a.emit('c5 0c'); a.br(0x26,'stock')  # no special control/recognition status
    for addr,val in [(0xd3,1),(0x82,3),(0xd2,0),(0xe3,0)]:
        a.emit(f'96 {addr:02x} 81 {val:02x}'); a.br(0x26,'stock')
    a.emit('b6 02 08 81 01'); a.br(0x26,'stock')
    a.emit('96 de 85 07'); a.br(0x26,'stock') # not in track transition/reacquisition
    a.emit('96 d4 85 06'); a.br(0x26,'stock') # not other recovery
    a.emit('96 e9 85 f0'); a.br(0x26,'stock') # ordinary data, not control/filemark
    a.emit('96 ce 84 0f 91 e9'); a.br(0x26,'stock') # same high nibble, no rollover
    a.emit('dc e7 93 cc'); a.br(0x25,'stock') # observed low >= previous
    a.emit('1a 83 00 03'); a.br(0x25,'stock') # stock distant-forward gap, preserve +1/+2 rewrite search
    # Retain actual successor slot, not a synthetic missing-block slot.
    # Move expected low word to successor-1 and reuse NORMAL post/space/timer path.
    a.emit('32 06 33 32 09 df cc 86 26 7e bf 1f')
    a.label('stock'); a.emit('32 06 33 32 7e be 82')
    a.label('classify_error')
    # JMP from 5DB8, saved original descriptor at stack top. X restored.
    a.emit('3c 30 a6 02 85 20'); a.br(0x27,'stock_classify')
    a.emit('b6 02 08 81 01'); a.br(0x26,'stock_classify')
    a.emit('86 fe b7 02 0c 7f 02 0b 86 ff 38 7e 5d be')
    a.label('stock_classify'); a.emit('86 ff b7 02 0c b7 02 0b 38 7e 5d be')
    a.label('complete_error')
    # JSR from 5864; 020A already cleared. FE is internal tag, FF stock.
    a.emit('b6 02 0c 81 fe'); a.br(0x26,'stock_complete')
    a.emit('b6 02 08 81 01'); a.br(0x26,'stock_complete')
    a.emit('7f 02 0c 86 21 0b 39') # existing 21 sense mapping; do not transition state
    a.label('stock_complete'); a.emit('7f 02 0c bd 56 85 86 22 0b 39')
    return a.finish(),a.labels

def sha(b):return hashlib.sha256(b).hexdigest()
def build(rom):
    if len(rom)!=65536 or sha(rom)!=SHA: raise ValueError('wrong stock ROM')
    code,labels=build_code(); out=bytearray(rom); edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        assert len(old)==len(new) and out[addr:addr+len(old)]==old, (name,hex(addr))
        out[addr:addr+len(new)]=new
        edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def jump(op,label):return bytes((op,))+labels[label].to_bytes(2,'big')
    patch(BASE,b'\xff'*len(code),code,'offline extension')
    patch(0xbd99,'bd be 82',jump(0xbd,'long_recognition'),'long recognition hook')
    patch(0x5db8,'b7 02 0c b7 02 0b',jump(0x7e,'classify_error')+b'\x01'*3,'tag classification')
    patch(0x585d,'81 ff 26 0e',bytes.fromhex('81 fe 25 0e'),'accept FE or FF error marker')
    patch(0x5864,'7f 02 0c bd 56 85 86 22 0b',jump(0xbd,'complete_error')+b'\x01'*6,'tagged error completion')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; not a complete ZR02 or ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),labels={k:f'{v:04X}' for k,v in labels.items()},edits=edits,changed_bytes=sum(a!=b for a,b in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True); args=p.parse_args()
    data,manifest=build(args.stock.read_bytes()); args.offline_output.mkdir()
    # Deliberately avoid a burnable .bin filename; byte image for emulator only.
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
