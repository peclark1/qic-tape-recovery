#!/usr/bin/env python3
"""G5 offline: explicit backward recovery suppression and terminal fallback.
Not qualified for EPROM; normal full-pass operation is not yet established.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha
from zr02_g4_patch import build as build_g4,build_code as g4_code
BASE=0xf280
LATCH=0xfe # experimental value in existing 04CA acquisition restart mode

def build_code():
    a=Asm(BASE);calls=[];g4=g4_code()[1]
    def jsr(p):a.emit(f'bd {p:04x}')
    def jmp(p):a.emit(f'7e {p:04x}')
    def save():a.emit('36 37 07 36 0f')
    def restore():a.emit('32 06 33 32')
    def call(l):a.emit('bd 00 00');calls.append((len(a.b)-2,l))
    def scope(fail):call('scope');a.br(0x24,fail)
    def refresh():jsr(0x88c2);a.emit('c3 07 37 dd e0')
    # B8EF returned E3. Do not go back to previous track. If acquisition is
    # still live, continue on the current track; otherwise fail explicitly.
    a.label('new_track_backtrack');save();scope('backtrack_stock')
    jsr(g4['terminal_guard']);a.br(0x25,'backtrack_pending')
    jsr(g4['live_guard']);a.br(0x24,'backtrack_stop')
    a.emit('96 d2');a.br(0x26,'backtrack_continue')
    a.emit('15 d4 02');refresh();a.emit('14 22 01')
    a.label('backtrack_continue');restore();jmp(0xb879)
    a.label('backtrack_pending')
    # Deliver the pending producer status directly to stock B8AE.
    # Preserve B/X/Y and the saved interrupt mask; consume D2 atomically.
    a.emit('3c 30 96 d2 a7 04 7f 00 d2 38') # replace saved A (SP+5), while masked
    restore();a.emit('0a');jmp(0xb8ae)
    a.label('backtrack_stop');restore();call('latch_error');jmp(0xb8c4)
    a.label('backtrack_stock');restore();jsr(0xb9e4);jmp(0xb8ac)
    # B8EF returned existing terminal 80 path. Preserve status, but leave
    # EB at current track, since we did not physically return to prior track.
    a.label('terminal_backtrack');save();scope('terminal_stock');a.emit('96 be');a.br(0x26,'terminal_fault');restore();a.emit('86 80 0b');jmp(0xbbbb)
    a.label('terminal_fault');restore();call('latch_error');jmp(0xbbbb)
    a.label('terminal_stock');restore();jsr(0x9484);jmp(0xbba3)
    # BCCD reached AFTER genuine last-track boundary handling in BCA7.
    # The acquisition engine is already disabled here; don't invent a
    # descriptor or restart blindly. Explicit unsupported-path stop.
    a.label('residual_recovery');save();scope('residual_stock');restore();call('latch_error');jmp(0xbd33)
    a.label('residual_stock');restore();a.emit('14 d4 02');jmp(0xbcd0)
    # B312 returns a terminal error before invoking any positioning code.
    # Preserve entry registers for normal stock path. FE is not an EOD code.
    a.label('read_entry');save();a.emit('b6 04 ca 81 fe');a.br(0x26,'read_stock');restore();call('latched_status');a.emit('39')
    a.label('read_stock');restore();a.emit('37 c6 00');jmp(0xb315)
    # B360 is the generic error path that normally arms BOT initialization.
    # Do not replace FE with 1. Other explicit command/reset paths are stock.
    a.label('preserve_latch');save();a.emit('b6 04 ca 81 fe');a.br(0x26,'preserve_stock');restore();a.emit('39')
    a.label('preserve_stock');restore();jmp(0xb3b5)
    # 5E78 checks before any queue resets or internal READ requests.
    # B=1 selects ordinary READ. Non-read modes retain original behavior.
    a.label('host_read_entry');save();a.emit('c1 01');a.br(0x26,'host_stock');a.emit('b6 04 ca 81 fe');a.br(0x26,'host_stock');restore();call('latched_status');a.emit('39')
    a.label('host_stock');restore();a.emit('37 13 7c 10 03');jmp(0x5e7d);jmp(0x5e88)
    # Producer terminal events must not be overwritten by a pending timer
    # interrupt. Preserve original A and flags on stock path.
    a.label('timer_post');save();scope('timer_store');a.emit('96 d2 81 81');a.br(0x27,'timer_keep');a.emit('81 83');a.br(0x27,'timer_keep')
    a.label('timer_store');restore();a.emit('97 d2');a.br(0x20,'timer_tail')
    a.label('timer_keep');restore()
    a.label('timer_tail');jsr(0x88c2);jmp(0xc07f)
    # BEE7 discards a slot for an unsupported sequence jump. A full ring
    # takes precedence over E4; never turn an actual buffer stop into recovery.
    a.label('gap_discard');jsr(0x8ee8);a.br(0x28,'gap_stock');save()
    jsr(g4['live_guard']);a.br(0x24,'gap_restore');a.emit('96 d2');a.br(0x26,'gap_restore')
    a.emit('15 51 84 15 22 01 86 08 97 d4 86 81 97 d2')
    restore();jmp(0xbeee)
    a.label('gap_restore');restore()
    a.label('gap_stock');jmp(0xbeea)
    # Shared experiment scope. Do not require live channel here: these
    # hooks are specifically for recovery after acquisition shut down.
    a.label('scope')
    for p,v in [(0xd3,1),(0x6b,2)]:
        a.emit(f'96 {p:02x} 81 {v:02x}');a.br(0x26,'scope_fail')
    a.emit('b6 02 08 81 01');a.br(0x26,'scope_fail');a.emit('0d 39')
    a.label('scope_fail');a.emit('0c 39')
    # Use existing medium-error translation 22, no fabricated data or EOD.
    # If a real transport fault exists, preserve its code instead.
    a.label('latch_error');a.emit('86 fe b7 04 ca')
    a.label('latched_status');a.emit('96 be');a.br(0x26,'status_return');a.emit('86 22')
    a.label('status_return');a.emit('0b 39')
    for i,l in calls:a.b[i:i+2]=a.labels[l].to_bytes(2,'big')
    return a.finish(),a.labels

def build(rom):
    g4,m=build_g4(rom);out=bytearray(g4);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(label,n,op=0x7e):return bytes((op,))+labels[label].to_bytes(2,'big')+b'\x01'*(n-3)
    patch(BASE,b'\xff'*len(code),code,'G5 offline extension')
    patch(0xb8a9,'bd b9 e4',hook('new_track_backtrack',3),'avoid previous-track recovery')
    patch(0xbba0,'bd 94 84',hook('terminal_backtrack',3),'avoid terminal previous-track positioning')
    patch(0xbccd,'14 d4 02',hook('residual_recovery',3),'explicit residual no-retry stop')
    patch(0xb312,'37 c6 00',hook('read_entry',3),'block automatic restart while latched')
    patch(0xb360,'bd b3 b5',hook('preserve_latch',3,0xbd),'preserve stop latch on error exit')
    patch(0x5e78,'37 13 7c 10 0b',hook('host_read_entry',5),'reject repeated READ while latched')
    patch(0xc07a,'97 d2 bd 88 c2',hook('timer_post',5),'retain pending producer terminal status')
    patch(0xbee7,'bd 8e e8',hook('gap_discard',3),'prioritize buffer full over gap recovery')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G5 scoped prototype; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g4_sha256=sha(g4),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
