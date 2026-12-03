#!/usr/bin/env python3
"""G3 offline prototype: preserve suspect expected blocks and forward successors.
No hardware access. Not a complete ZR02 or a burnable release.
"""
import argparse, json
from pathlib import Path
from zr02_gap_patch import Asm, sha
from zr02_g2_patch import build as build_g2, build_code as g2_code
BASE=0xef00


def build_code():
    a=Asm(BASE)
    calls=[]
    def jsr(addr): a.emit(f'bd {addr:04x}')
    def jmp(addr): a.emit(f'7e {addr:04x}')
    def local_call(label): a.emit('bd 00 00');calls.append((len(a.b)-2,label))
    def save(): a.emit('36 37 07 36')
    def restore(): a.emit('32 06 33 32')
    guard=g2_code()[1]['guard']
    # Original BD99 JSR: B is sampled status; X is observed low word.
    a.label('good_long');save();a.emit('c5 0c');a.br(0x26,'good_stock')
    jsr(guard);a.br(0x24,'good_stock');a.emit('96 d2');a.br(0x26,'good_stock')
    local_call('forward_delta');a.br(0x24,'good_stock')
    a.emit('1a 83 00 02');a.br(0x25,'good_stock')
    a.br(0x20,'publish')
    a.label('good_stock');restore();jmp(0xbe82)
    # Original BD94 JSR: suspect recognition path; accept only apparent
    # expected address, ordinary data, and no special-control status.
    # This is uncertain payload/address, not authenticated recovery.
    a.label('bad_long');save();a.emit('c4 0c c1 08');a.br(0x26,'bad_stock')
    jsr(guard);a.br(0x24,'bad_stock');a.emit('96 d2');a.br(0x26,'bad_stock')
    local_call('forward_delta');a.br(0x24,'bad_stock')
    a.emit('1a 83 00 01');a.br(0x26,'bad_stock')
    a.br(0x20,'publish')
    a.label('bad_stock');restore();jmp(0xbda7)
    # Same tag as G1. Publish actual slot; no fabricated missing block.
    # BF46 increments low word and BF53 copies E9, including rollover.
    a.label('publish');restore();a.emit('09 df cc 7f 00 dc 86 26');jmp(0xbf1f)
    # D = positive forward delta within 16 bits, C=1 on success.
    # Same or next high nibble; no 20-bit wrap, no >=65536 jump.
    # X and Y unchanged; reject nonordinary control and X mismatch.
    a.label('forward_delta');a.emit('9c e7');a.br(0x26,'delta_fail')
    a.emit('96 e9 85 f0');a.br(0x26,'delta_fail')
    a.emit('96 ce 84 0f 91 e9');a.br(0x27,'same_high')
    a.emit('4c 91 e9');a.br(0x26,'delta_fail')
    a.emit('dc e7 93 cc');a.br(0x24,'delta_fail') # require borrow for next-high delta <65536
    a.emit('0d 39')
    a.label('same_high');a.emit('dc e7 93 cc');a.br(0x25,'delta_fail');a.br(0x27,'delta_fail')
    a.emit('0d 39')
    a.label('delta_fail');a.emit('0c 39')
    # Every discard on selected long recognition paths must honor V from
    # original 8EE8, even before D5 reaches its exhaustion threshold.
    # On failure, stock code is unchanged outside the active read guard.
    a.label('discard_checked');jsr(0x8ee8);a.br(0x28,'discard_return')
    save();jsr(guard);a.br(0x24,'discard_restore')
    a.emit('96 d2');a.br(0x26,'discard_restore')
    a.emit('15 51 84 15 22 01 86 08 97 d4 86 81 97 d2')
    a.label('discard_restore');restore()
    a.label('discard_return');a.emit('39')
    # BF00 is the long-format special marker validator. It is entered
    # with 51:80 temporarily cleared, so the normal G2 guard cannot apply.
    # Preserve stock validation; on a failed marker, keep the actual slot
    # and return A=26/V=1 to the dedicated BF0C completion hook.
    a.label('special_validate');save();a.emit('0f c4 0c c1 04');a.br(0x26,'special_stock')
    local_call('special_guard');a.br(0x24,'special_stock')
    restore();a.br(0x20,'special_check')
    a.label('special_stock');restore();jmp(0xbffc)
    a.label('special_check');a.emit('3c 18 3c 36 37');jsr(0x8edc);a.emit('c6 03')
    a.label('special_loop');jsr(0x87b9);a.emit('81 ff');a.br(0x26,'special_bad')
    a.emit('8f c3 00 ff 8f 5a');a.br(0x26,'special_loop')
    a.emit('0a 33 32 18 38 38 39')
    a.label('special_bad');a.emit('33 32 18 38 38 86 26 0b 39')
    a.label('special_complete');a.emit('81 26');a.br(0x26,'special_recover');jmp(0xbf1f)
    a.label('special_recover');a.emit('86 e4 97 d2');jsr(0x88c2);jmp(0xbf69)
    a.label('special_guard')
    for addr,val in [(0xd3,1),(0x82,3),(0xe3,0),(0xbe,0),(0x6b,2),(0xd2,0)]:
        a.emit(f'96 {addr:02x} 81 {val:02x}');a.br(0x26,'special_fail_early')
    for addr,val in [(0x0208,1),(0x047b,4)]:
        a.emit(f'b6 {addr:04x} 81 {val:02x}');a.br(0x26,'special_fail_early')
    for addr,mask in [(0xde,7),(0xd4,6),(0x83,0x40),(0x7c,0x10)]:
        a.emit(f'96 {addr:02x} 85 {mask:02x}');a.br(0x26,'special_fail_early')
    a.br(0x20,'special_guard_late')
    a.label('special_fail_early');a.emit('0c 39')
    a.label('special_guard_late')
    for addr,mask,val in [(0x51,0x84,0x04),(0x45,4,4),(0x81,5,1)]:
        a.emit(f'96 {addr:02x} 84 {mask:02x} 81 {val:02x}');a.br(0x26,'special_fail')
    for addr,val in [(0x89,0xbd34),(0x86,0xc027)]:
        a.emit(f'dc {addr:02x} 1a 83 {val:04x}');a.br(0x26,'special_fail')
    # Verify apparent full 20-bit successor, not just the stock low-word match.
    a.emit('dc e7 93 cc 1a 83 00 01');a.br(0x26,'special_fail')
    a.emit('96 ce 84 0f d6 e7');a.br(0x26,'special_high')
    a.emit('d6 e8');a.br(0x26,'special_high');a.emit('4c')
    a.label('special_high');a.emit('d6 e9 c4 0f 11');a.br(0x26,'special_fail')
    a.emit('0d 39');a.label('special_fail');a.emit('0c 39')
    for i,l in calls:a.b[i:i+2]=a.labels[l].to_bytes(2,'big')
    return a.finish(),a.labels


def build(rom):
    g2,m=build_g2(rom);out=bytearray(g2);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(label):return b'\xbd'+labels[label].to_bytes(2,'big')
    patch(BASE,b'\xff'*len(code),code,'G3 offline extension')
    patch(0xbd99,'bd ec c0',hook('good_long'),'supersede G1 long-gap hook')
    patch(0xbd94,'bd bd a7',hook('bad_long'),'retain suspect expected long block')
    for addr in (0xbdda,0xbe30,0xbece):
        # BEE7 immediately posts E4; deliberately not hooked.
        patch(addr,'bd 8e e8',hook('discard_checked'),'honor discard backpressure')
    patch(0xbf00,'bd bf fc',hook('special_validate'),'retain invalid long special-marker payload')
    patch(0xbf0c,'86 e4 97 d2 bd 88 c2 20 54',b'\x7e'+labels['special_complete'].to_bytes(2,'big')+b'\x01'*6,'report retained marker as suspect data')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; not complete ZR02 or ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g2_sha256=sha(g2),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
