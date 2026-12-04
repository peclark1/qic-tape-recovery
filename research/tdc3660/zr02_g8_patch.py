#!/usr/bin/env python3
"""G8 offline: avoid redundant host acquisition commands during live READ.
No physical qualification. Does not authorize EPROM installation.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha,build_code as g1_code
from zr02_g4_patch import build_code as g4_code
from zr02_g5_patch import build_code as g5_code
from zr02_g7_patch import build as build_g7
BASE=0xf5c0


def build_code():
    a=Asm(BASE);calls=[];g1=g1_code()[1];g4=g4_code()[1];g5=g5_code()[1]
    def jsr(p):a.emit(f'bd {p:04x}')
    def jmp(p):a.emit(f'7e {p:04x}')
    def save():a.emit('36 37 07 36 0f')
    def restore():a.emit('32 06 33 32')
    def call(l):a.emit('bd 00 00');calls.append((len(a.b)-2,l))
    # G1 already pushed X and recognized its own tagged descriptors. On its
    # ordinary-error fallback, preserve the stock 22 sense code but mark
    # the error FD if an independently guarded READ producer is still live.
    a.label('ordinary_classify');save();call('live_no_command');a.br(0x24,'classify_stock')
    a.emit('86 fd b7 02 0c 7f 02 0b');restore();a.emit('86 ff 38');jmp(0x5dbe)
    a.label('classify_stock');restore();a.emit('86 ff b7 02 0c b7 02 0b 38');jmp(0x5dbe)
    # FD reports ordinary medium error 22 but does not call 5685. Even if
    # a buffer-full event occurred meanwhile, the original producer loop
    # can manage it; don't reset its queued data. Scope and latch still checked.
    a.label('complete');save();a.emit('b6 02 0c 81 fd');a.br(0x26,'complete_stock')
    jsr(g5['scope']);a.br(0x24,'complete_stock')
    a.emit('b6 04 ca 81 fe');a.br(0x27,'complete_stock')
    a.emit('b6 02 0b');a.br(0x26,'complete_stock')
    a.emit('7f 02 0c');restore();a.emit('86 22 0b 39')
    a.label('complete_stock');restore();jmp(g1['complete_error'])
    # Only replace the two host READ 02/04 enqueue calls. If a valid active
    # producer exists and the command ring is empty, report success without
    # enqueueing an *error-induced* request. The original callers clear
    # the request flag and wait. First READ/setup requests stay stock.
    # On rejection jump to the stock enqueue routine with intact inputs.
    a.label('enqueue');save();a.emit('c1 04');a.br(0x26,'enqueue_stock')
    # recover incoming A (saved at SP+3) rather than TPA's CCR value
    a.emit('3c 30 a6 04 38 81 02');a.br(0x26,'enqueue_stock')
    a.emit('b6 02 0c 81 ff');a.br(0x26,'enqueue_stock')
    a.emit('b6 02 0b 81 ff');a.br(0x26,'enqueue_stock')
    call('live_no_command');a.br(0x24,'enqueue_stock')
    a.emit('86 fd b7 02 0c');restore();a.emit('0a 39')
    a.label('enqueue_stock');restore();jmp(0x8c91)
    # Scope, existing handlers, motor/channel state, no fault/boundary,
    # no pending event or recovery, no explicit stop latch, and an empty
    # valid internal command consumer slot. This is not a DMA/motor proof.
    a.label('live_no_command');a.emit('3c');jsr(g4['live_guard']);a.br(0x24,'fail')
    a.emit('96 d2');a.br(0x26,'fail')
    a.emit('96 d4 85 06');a.br(0x26,'fail')
    a.emit('96 22 85 01');a.br(0x27,'fail')
    a.emit('96 83 85 20');a.br(0x26,'fail')
    a.emit('b6 04 ca 81 fe');a.br(0x27,'fail')
    a.emit('de b2 9c b6');a.br(0x25,'fail');a.emit('9c b4');a.br(0x22,'fail')
    a.emit('96 b3 85 01');a.br(0x26,'fail')
    a.emit('9c ac');a.br(0x26,'fail') # producer and consumer agree ring is empty
    a.emit('ec 00 1a 83 00 00');a.br(0x26,'fail')
    a.emit('38 0d 39');a.label('fail');a.emit('38 0c 39')
    for i,l in calls:a.b[i:i+2]=a.labels[l].to_bytes(2,'big')
    return a.finish(),a.labels


def build(rom):
    g7,m=build_g7(rom);out=bytearray(g7);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(l,n,op=0x7e):return bytes((op,))+labels[l].to_bytes(2,'big')+b'\x01'*(n-3)
    patch(BASE,b'\xff'*len(code),code,'G8 offline extension')
    patch(g1_code()[1]['stock_classify'],'86 ff b7 02 0c b7 02 0b 38 7e 5d be',hook('ordinary_classify',12),'ordinary error with live producer')
    patch(0x585d,'81 fe 25 0e',bytes.fromhex('81 fd 25 0e'),'recognize FD ordinary continuation marker')
    patch(0x5864,b'\xbd'+g1_code()[1]['complete_error'].to_bytes(2,'big'),hook('complete',3,0xbd),'report ordinary medium error without queue reset when qualified')
    for p in (0x61ce,0x61eb):patch(p,'bd 8c 91',hook('enqueue',3,0xbd),'avoid redundant READ enqueue with live producer')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G8 scoped prototype; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g7_sha256=sha(g7),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
