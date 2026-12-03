#!/usr/bin/env python3
"""G4 offline: in-track E4/E1 and new-track synchronization recovery.
Not a complete ZR02; no hardware access. Build from exact stock ROM.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha
from zr02_g3_patch import build as build_g3
BASE=0xf0a0

def build_code():
    a=Asm(BASE);calls=[]
    def jsr(addr):a.emit(f'bd {addr:04x}')
    def jmp(addr):a.emit(f'7e {addr:04x}')
    def save():a.emit('36 37 07 36 0f')
    def restore():a.emit('32 06 33 32')
    def call(label):a.emit('bd 00 00');calls.append((len(a.b)-2,label))
    def guard(fail):call('live_guard');a.br(0x24,fail)
    def terminal(dest):call('terminal_guard');a.br(0x25,dest)
    def refresh():jsr(0x88c2);a.emit('c3 07 37 dd e0')
    # Explicit E4 dispatch, after stock atomically consumes D2. Do not
    # confuse it with the other callers of BB72 (actual track boundary).
    a.label('main_e4');save();terminal('main_e4_pending');guard('main_e4_stock');a.emit('96 d2');a.br(0x26,'main_e4_pending')
    a.emit('15 d4 02');refresh();a.emit('14 22 01');restore();jmp(0xbaac)
    a.label('main_e4_pending');restore();jmp(0xbad5)
    a.label('main_e4_stock');restore();jmp(0xbb72)
    # BB30: E1 with saved DA=3. If STILL in track, do not reverse on
    # the +2 heuristic or treat a stale event as physical end-of-track.
    a.label('main_e1');save();terminal('main_e1_pending');guard('main_e1_stock');a.emit('96 da 81 03');a.br(0x26,'main_e1_stock');a.emit('96 d2');a.br(0x26,'main_e1_pending')
    a.emit('15 d4 02');refresh();a.emit('14 22 01');restore();jmp(0xbaac)
    a.label('main_e1_pending');restore();jmp(0xbad5)
    a.label('main_e1_stock');restore();a.emit('d6 cd 5c 5c d1 e8');jmp(0xbb36)
    # B97A is called only from B8EF's deadline or E4. Allow forward
    # reacquisition while sensor state is in-track after normal track change.
    a.label('new_track_recovery');save();terminal('new_track_terminal');guard('new_track_stock')
    a.emit('96 d2');a.br(0x26,'new_track_pending')
    a.emit('15 d4 02');refresh();a.emit('14 22 01');restore();jmp(0xb932)
    a.label('new_track_pending');refresh()
    a.label('new_track_terminal');restore();jmp(0xb94a)
    a.label('new_track_stock');restore();jsr(0xbca7);jmp(0xb97d)
    # B96F after BC33 timing event validation. Only intercept known E0/E1
    # with saved and current in-track state. All other events remain stock.
    a.label('new_track_timer');save();a.emit('3c 30 a6 04 38 81 e0');a.br(0x27,'new_track_timer_guard');a.emit('81 e1');a.br(0x26,'new_track_timer_stock')
    a.label('new_track_timer_guard');terminal('new_track_timer_terminal');guard('new_track_timer_stock');a.emit('96 da 81 03');a.br(0x26,'new_track_timer_stock');a.emit('96 d2');a.br(0x26,'new_track_timer_pending')
    a.emit('15 d4 02');refresh();a.emit('14 22 01');restore();jmp(0xb932)
    a.label('new_track_timer_pending');refresh()
    a.label('new_track_timer_terminal');restore();jmp(0xb94a)
    a.label('new_track_timer_stock');restore();jsr(0xb996);jmp(0xb972)
    # B93E: stock waits for CD == DB (the first expected low byte).
    # With a tagged forward successor, CD may have advanced beyond DB.
    # First preserve exact stock equality; otherwise exit the new-track
    # loop if the active producer has advanced since entry (DB-1).
    # DB is only 8 bits: advancement by exactly 256 remains ambiguous.
    a.label('new_track_progress');a.emit('4f d6 cd d1 db');a.br(0x27,'progress_done')
    save();terminal('progress_pending');guard('progress_stock')
    a.emit('96 d2');a.br(0x26,'progress_pending')
    a.emit('d6 db 5a d1 cd');a.br(0x27,'progress_stock')
    restore();a.br(0x20,'progress_done')
    a.label('progress_pending');restore();jmp(0xb94a)
    a.label('progress_stock');restore();jmp(0xb945)
    a.label('progress_done');jmp(0xb991)
    # A queued 81/83 must be dispatched even if acquisition was disabled
    # by the producer between the foreground deadline and this hook.
    a.label('terminal_guard')
    for p,v in [(0xd3,1),(0xbe,0)]:
        a.emit(f'96 {p:02x} 81 {v:02x}');a.br(0x26,'terminal_fail')
    a.emit('b6 02 08 81 01');a.br(0x26,'terminal_fail')
    a.emit('dc 89 1a 83 bd 34');a.br(0x26,'terminal_fail')
    a.emit('96 d2 81 81');a.br(0x27,'terminal_yes')
    a.emit('81 83');a.br(0x26,'terminal_fail')
    a.label('terminal_yes');a.emit('0d 39')
    a.label('terminal_fail');a.emit('0c 39')
    # Guard differs from G2: allow DE:02 (new-track search) and D4:02
    # (posted recognition exhaustion), but not DE:01/04 or D4:04.
    # Sensor 047B=4 in both directions maps to 82=3. Only long READ mode.
    a.label('live_guard')
    for p,v in [(0xd3,1),(0x82,3),(0xe3,0),(0xbe,0),(0x6b,2)]:
        a.emit(f'96 {p:02x} 81 {v:02x}');a.br(0x26,'fail')
    for p,v in [(0x208,1),(0x47b,4)]:
        a.emit(f'b6 {p:04x} 81 {v:02x}');a.br(0x26,'fail')
    for p,m in [(0xde,5),(0xd4,4),(0x83,0x40),(0x7c,0x10)]:
        a.emit(f'96 {p:02x} 85 {m:02x}');a.br(0x26,'fail')
    for p,m,v in [(0x51,0x84,0x84),(0x45,4,4),(0x81,5,1)]:
        a.emit(f'96 {p:02x} 84 {m:02x} 81 {v:02x}');a.br(0x26,'fail')
    for p,v in [(0x89,0xbd34),(0x86,0xc027)]:
        a.emit(f'dc {p:02x} 1a 83 {v:04x}');a.br(0x26,'fail')
    a.emit('0d 39');a.label('fail');a.emit('0c 39')
    for i,l in calls:a.b[i:i+2]=a.labels[l].to_bytes(2,'big')
    return a.finish(),a.labels

def build(rom):
    g3,m=build_g3(rom);out=bytearray(g3);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(l,n):return b'\x7e'+labels[l].to_bytes(2,'big')+b'\x01'*(n-3)
    patch(BASE,b'\xff'*len(code),code,'G4 offline extension')
    patch(0xbae4,'7e bb 72',hook('main_e4',3),'in-track E4 event')
    patch(0xbb30,'d6 cd 5c 5c d1 e8',hook('main_e1',6),'in-track E1 event')
    patch(0xb97a,'bd bc a7',hook('new_track_recovery',3),'new-track deadline/E4')
    patch(0xb96f,'bd b9 96',hook('new_track_timer',3),'new-track timer event')
    patch(0xb93e,'4f d6 cd d1 db 27 4c',hook('new_track_progress',7),'recognize forward successor during new-track search')
    patch(0xee93,'96 de 85 07',bytes.fromhex('96 de 85 05'),'allow producer in new-track search')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G4 component, not complete ZR02',stock_sha256=sha(rom),prototype_sha256=sha(out),g3_sha256=sha(g3),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
