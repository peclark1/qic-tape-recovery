#!/usr/bin/env python3
"""G6 offline: guarded in-track native acquisition reinitialization.
No physical qualification. Does not authorize EPROM installation.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha
from zr02_g5_patch import build as build_g5,build_code as g5_code
BASE=0xf400

def build_code():
    a=Asm(BASE);calls=[];g5=g5_code()[1]
    def jsr(p):a.emit(f'bd {p:04x}')
    def jmp(p):a.emit(f'7e {p:04x}')
    def save():a.emit('36 37 07 36 0f')
    def restore():a.emit('32 06 33 32')
    def call(l):a.emit('bd 00 00');calls.append((len(a.b)-2,l))
    def finish_rearm(marker,label,dest=None):
        # Native setup runs masked, with the original A/B/CCR still stacked.
        # Preserve the setup's B/X/Y and carry; restore the incoming I bit.
        a.emit('3c 30 a6 02 38 85 10 31 31 31');a.br(0x26,label)
        a.emit('0e');a.label(label);a.emit(f'86 {marker:02x} 0a')
        if dest is None:a.emit('39')
        else:jmp(dest)
    # BBBC got through the original transport checks and BC33 but returned
    # C clear. In an already moving long READ with prior producer handlers,
    # let stock BBED initialize the channel rather than returning A=15.
    a.label('startup_timeout');save();call('rearm_guard');a.br(0x24,'startup_stock')
    a.emit('15 d4 02');jsr(0xbbed);finish_rearm(1,'startup_finish')
    a.label('startup_stock');restore();a.emit('86 15 0b');jmp(0xbc32) # stock 39, preserve V
    # BCA7 has disabled 51:84 and 22:01; C09E/last-track handling already
    # ran. Only resume where movement and previous ownership are consistent
    # with the ordinary read state and the next ring slot is demonstrably free.
    # Use existing BBED setup; no motion/positioning call. Return an internal
    # success marker to prevent BB72 from initializing the channel a second time.
    a.label('residual_rearm');save();call('rearm_guard');a.br(0x24,'residual_stock')
    a.emit('15 d4 02');jsr(0xbbed);finish_rearm(0x82,'residual_finish')
    a.label('residual_stock');restore();jmp(g5['residual_recovery'])
    # B8EF may return E3 with acquisition disabled but still moving.
    # Reuse the exact same native forward setup, only if qualified.
    a.label('new_track_rearm');save();call('rearm_guard');a.br(0x24,'new_track_stock')
    a.emit('15 d4 02');jsr(0xbbed);finish_rearm(1,'new_track_finish',0xb879)
    a.label('new_track_stock');restore();jmp(g5['new_track_backtrack'])
    # BB7B called only after BCA7 returned V clear and A !=83.
    # A=82 from our scoped residual path means channel initialized already.
    # Do not inspect live channel again: an ISR may have filled the ring.
    a.label('skip_duplicate_init');save();a.emit('3c 30 a6 04 38 81 82');a.br(0x26,'duplicate_stock')
    jsr(g5['scope']);a.br(0x24,'duplicate_stock');restore();a.emit('0a 39')
    a.label('duplicate_stock');restore();jmp(0xbbbc)
    # No new RAM. Guard reads stock state, descriptor and command ring only.
    # Deliberately excludes pending events, non-read modes, boundary state,
    # unknown handler, active/partly active channel, motor stop/fault state.
    a.label('rearm_guard');a.emit('3c') # preserve X
    jsr(g5['scope']);a.br(0x24,'guard_fail_early')
    for p,v in [(0x82,3),(0xe3,0),(0xbe,0),(0xd2,0)]:
        a.emit(f'96 {p:02x} 81 {v:02x}');a.br(0x26,'guard_fail_early')
    a.emit('b6 04 7b 81 04');a.br(0x26,'guard_fail_early')
    for p,m in [(0xde,5),(0xd4,4),(0x83,0x40),(0x7c,0x10),(0x51,0x84),(0x22,1)]:
        a.emit(f'96 {p:02x} 85 {m:02x}');a.br(0x26,'guard_fail_early')
    for p,m,v in [(0x45,4,4),(0x81,5,1)]:
        a.emit(f'96 {p:02x} 84 {m:02x} 81 {v:02x}');a.br(0x26,'guard_fail_early')
    for p,v in [(0x89,0xbd34),(0x86,0xc027)]:
        a.emit(f'dc {p:02x} 1a 83 {v:04x}');a.br(0x26,'guard_fail_early')
    a.br(0x20,'ring_guard')
    a.label('guard_fail_early');a.emit('38 0c 39')
    a.label('ring_guard')
    # Verify free current descriptor before the original 8EE8 writes it.
    # Same distance calculation as stock 8F4E. No 8EAD: it consumes commands.
    a.emit('de ba 9c a8');a.br(0x25,'guard_fail');a.emit('9c a6');a.br(0x22,'guard_fail')
    a.emit('96 bb 85 01');a.br(0x26,'guard_fail')
    a.emit('ec 00 1a 83 00 00');a.br(0x26,'guard_fail')
    a.emit('dc a4 93 ba');a.br(0x22,'distance_ready');a.emit('f3 00 62')
    a.label('distance_ready');a.emit('1a 83 00 0a');a.br(0x23,'guard_fail')
    # Require valid, empty command consumer slot, without removing it.
    a.emit('de b2 9c b6');a.br(0x25,'guard_fail');a.emit('9c b4');a.br(0x22,'guard_fail')
    a.emit('96 b3 85 01');a.br(0x26,'guard_fail')
    a.emit('ec 00 1a 83 00 00');a.br(0x26,'guard_fail')
    a.emit('38 0d 39');a.label('guard_fail');a.emit('38 0c 39')
    for i,l in calls:a.b[i:i+2]=a.labels[l].to_bytes(2,'big')
    return a.finish(),a.labels

def build(rom):
    g5,m=build_g5(rom);out=bytearray(g5);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(l,n,op=0x7e):return bytes((op,))+labels[l].to_bytes(2,'big')+b'\x01'*(n-3)
    patch(BASE,b'\xff'*len(code),code,'G6 offline extension')
    patch(0xbbe8,'86 15 0b 20 45',hook('startup_timeout',5),'guarded startup timeout continuation')
    patch(0xbccd,bytes.fromhex('7e f2 ff'),hook('residual_rearm',3),'guarded native rearm before residual stop')
    patch(0xb8a9,bytes.fromhex('7e f2 80'),hook('new_track_rearm',3),'forward rearm before previous-track fallback')
    patch(0xbb7b,'bd bb bc',hook('skip_duplicate_init',3,0xbd),'avoid duplicate initialization after rearm')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G6 scoped prototype; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g5_sha256=sha(g5),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
