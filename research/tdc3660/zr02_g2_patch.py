#!/usr/bin/env python3
"""ZR02-G2: offline-only integrated G1 + recognition/deadline component.
No hardware I/O. Stock fallback is intentional; not a burnable ZR02 release.
"""
import argparse, json
from pathlib import Path
from zr02_gap_patch import Asm, build as build_g1, sha
BASE=0xed80


def build_code():
    a=Asm(BASE)
    def jmp(addr): a.emit(f'7e {addr:04x}')
    def jsr(addr): a.emit(f'bd {addr:04x}')
    def save(): a.emit('36 37 07 36 0f') # A,B,CCR, then SEI
    def restore(): a.emit('32 06 33 32')
    def call_guard():
        # Forward JSR, absolute address resolved after layout.
        a.emit('bd 00 00'); calls.append(len(a.b)-2)
    def deadline():
        jsr(0x88c2); a.emit('c3 07 37 dd e0')
    calls=[]

    # Both recognition branches have already discarded the failed slot (X=0),
    # reset D5, and returned V from 8EE8. Preserve real backpressure.
    a.label('recognition_exhausted'); save(); call_guard(); a.br(0x24,'rec_stock')
    a.emit('96 d2'); a.br(0x26,'rec_stock')
    # Inspect original V without enabling interrupts or changing saved CCR.
    a.emit('32 36 85 02'); a.br(0x26,'rec_full')
    restore(); a.emit('39') # continue acquisition; no E4 or sequence advance
    a.label('rec_full')
    a.emit('15 51 84 15 22 01 86 08 97 d4 86 81 97 d2')
    restore(); a.emit('39') # normal 81 stop status; do not advance CC/CE
    a.label('rec_stock'); restore(); a.emit('14 d4 02 86 e4 97 d2 39')

    # BAD2 originally JMP BB72 when E0 soft deadline expires. Do not erase an
    # asynchronously posted status; if one is pending, dispatch it normally.
    a.label('deadline_expired'); save()
    # A normal full-buffer/stop event can disable acquisition before this
    # foreground deadline is serviced. Dispatch that status before the live
    # guard, scoped to the normal host READ producer.
    a.emit('96 d3 81 01'); a.br(0x26,'deadline_guard')
    a.emit('b6 02 08 81 01'); a.br(0x26,'deadline_guard')
    a.emit('dc 89 1a 83 bd 34'); a.br(0x26,'deadline_guard')
    a.emit('96 d2 81 81'); a.br(0x27,'deadline_pending')
    a.emit('81 83'); a.br(0x27,'deadline_pending')
    a.label('deadline_guard'); call_guard(); a.br(0x24,'deadline_stock')
    a.emit('96 d2'); a.br(0x26,'deadline_pending')
    deadline(); restore(); jmp(0xbaac)
    a.label('deadline_pending'); restore(); jmp(0xbad5)
    a.label('deadline_stock'); restore(); jmp(0xbb72)

    # BB2C is reached only when saved sensor-derived DA=3. Original E1 path
    # must keep its exact compare flags and branch. E0 is eligible only while
    # the live sensor-derived state still says in-track and no event is pending.
    a.label('timer_event'); a.emit('81 e1'); a.br(0x26,'timer_not_e1'); jmp(0xbb30)
    a.label('timer_not_e1'); a.emit('81 e0'); a.br(0x27,'timer_e0')
    a.emit('81 e1'); jmp(0xbb72) # exact stock flags for other event codes
    a.label('timer_e0'); a.emit('81 e1'); save()
    a.emit('96 d3 81 01'); a.br(0x26,'timer_guard')
    a.emit('b6 02 08 81 01'); a.br(0x26,'timer_guard')
    a.emit('dc 89 1a 83 bd 34'); a.br(0x26,'timer_guard')
    a.emit('96 d2 81 81'); a.br(0x27,'timer_pending')
    a.emit('81 83'); a.br(0x27,'timer_pending')
    a.label('timer_guard'); call_guard(); a.br(0x24,'timer_stock')
    a.emit('96 da 81 03'); a.br(0x26,'timer_stock')
    a.emit('96 d2'); a.br(0x26,'timer_pending')
    deadline(); a.emit('14 22 01') # stock timer rearm idiom BAFE
    restore(); jmp(0xbaac)
    a.label('timer_pending'); restore(); jmp(0xbad5)
    a.label('timer_stock'); restore(); jmp(0xbb72)

    # Shared read-only guard. No memory changes; C=1 for eligible state.
    # A/B/CCR caller-saved, X/Y untouched. All checks are on actual stock
    # variables/registers, no new RAM allocation or guessed unused RAM.
    a.label('guard')
    for addr,val in [(0xd3,1),(0x82,3),(0xe3,0),(0xbe,0),(0x6b,2)]:
        a.emit(f'96 {addr:02x} 81 {val:02x}'); a.br(0x26,'guard_fail')
    for addr,val in [(0x0208,1),(0x047b,4)]:
        a.emit(f'b6 {addr:04x} 81 {val:02x}'); a.br(0x26,'guard_fail')
    for addr,mask in [(0xde,7),(0xd4,6),(0x83,0x40),(0x7c,0x10)]:
        a.emit(f'96 {addr:02x} 85 {mask:02x}'); a.br(0x26,'guard_fail')
    for addr,mask,val in [(0x51,0x84,0x84),(0x45,4,4),(0x81,5,1)]:
        a.emit(f'96 {addr:02x} 84 {mask:02x} 81 {val:02x}'); a.br(0x26,'guard_fail')
    for addr,val in [(0x89,0xbd34),(0x86,0xc027)]:
        a.emit(f'dc {addr:02x} 1a 83 {val:04x}'); a.br(0x26,'guard_fail')
    a.emit('0d 39')
    a.label('guard_fail'); a.emit('0c 39')
    for i in calls: a.b[i:i+2]=a.labels['guard'].to_bytes(2,'big')
    return a.finish(),a.labels


def build(rom):
    g1,m=build_g1(rom); out=bytearray(g1); code,labels=build_code(); edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old: raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new
        edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(label,n): return b'\x7e'+labels[label].to_bytes(2,'big')+b'\x01'*(n-3)
    patch(BASE,b'\xff'*len(code),code,'G2 offline extension')
    for addr in (0xbdf5,0xbe4b): patch(addr,'14 d4 02 86 e4 97 d2',hook('recognition_exhausted',7),'recognition exhaustion')
    patch(0xbad2,'7e bb 72',hook('deadline_expired',3),'in-track acquisition deadline')
    patch(0xbb2c,'81 e1 26 42',hook('timer_event',4),'in-track timer event')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; integrated G1/G2 component; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g1_sha256=sha(g1),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
