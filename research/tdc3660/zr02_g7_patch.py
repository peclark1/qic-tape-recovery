#!/usr/bin/env python3
"""Offline G7: propagate native rearm status through remaining callers.
Not qualified for installation. No hardware access.
"""
import argparse,json
from pathlib import Path
from zr02_gap_patch import Asm,sha
from zr02_g6_patch import build as build_g6,build_code as g6_code
from zr02_g5_patch import build_code as g5_code
BASE=0xf550

def build_code():
    a=Asm(BASE);g6=g6_code()[1];g5=g5_code()[1]
    def jsr(p):a.emit(f'bd {p:04x}')
    def jmp(p):a.emit(f'7e {p:04x}')
    def save():a.emit('36 37 07 36 0f')
    def restore():a.emit('32 06 33 32')
    # B920: startup failed, before motor stop. Retry *channel setup only*
    # if state now qualifies. Original AEC4 retained on guard rejection.
    a.label('startup_before_stop');save();jsr(g6['rearm_guard']);a.br(0x24,'startup_stock')
    restore();jsr(g6['startup_timeout']);a.br(0x29,'startup_failed');jmp(0xb932)
    a.label('startup_stock');restore()
    a.label('startup_failed');jsr(0xaec4);jmp(0xb923)
    # B9D3 after BCA7. Preserve G6 A=82/V-clear, instead of converting it
    # into E2/V-set. B9D0 is inside B996, so RTS returns to B972.
    a.label('timer_rearm_return');a.br(0x29,'timer_error');save();a.emit('3c 30 a6 04 38 81 82');a.br(0x26,'timer_stock')
    jsr(g5['scope']);a.br(0x24,'timer_stock');restore();a.emit('39')
    a.label('timer_stock');restore();a.emit('81 83');jmp(0xb9d7)
    a.label('timer_error');jmp(0xb9e2)
    # B972: rearm marker means keep searching on current track, not exit
    # the new-track loop. Preserve stock V branch and normal completion.
    a.label('timer_caller');a.br(0x29,'caller_error');save();a.emit('3c 30 a6 04 38 81 82');a.br(0x26,'caller_stock')
    jsr(g5['scope']);a.br(0x24,'caller_stock');restore();jmp(0xb932)
    a.label('caller_stock');restore();jmp(0xb991)
    a.label('caller_error');a.emit('81 e2');jmp(0xb976)
    return a.finish(),a.labels

def build(rom):
    g6,m=build_g6(rom);out=bytearray(g6);code,labels=build_code();edits=[]
    def patch(addr,old,new,name):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        if len(old)!=len(new) or out[addr:addr+len(old)]!=old:raise ValueError((name,hex(addr)))
        out[addr:addr+len(new)]=new;edits.append(dict(name=name,address=f'{addr:04X}',old=old.hex(),new=new.hex()))
    def hook(l,n):return b'\x7e'+labels[l].to_bytes(2,'big')+b'\x01'*(n-3)
    patch(BASE,b'\xff'*len(code),code,'G7 offline extension')
    patch(0xb920,'bd ae c4',hook('startup_before_stop',3),'native rearm opportunity before transport stop')
    patch(0xb9d3,'29 0d 81 83',hook('timer_rearm_return',4),'preserve successful rearm result')
    patch(0xb972,'28 1d 81 e2',hook('timer_caller',4),'resume new-track search after rearm')
    patch(0xba00,'bd bb bc',b'\xbd'+g6_code()[1]['skip_duplicate_init'].to_bytes(2,'big'),'avoid duplicate rearm in remaining caller')
    assert out[0xb7fe:0xb800]==rom[0xb7fe:0xb800] and out[0xffd6:]==rom[0xffd6:]
    return bytes(out),dict(status='OFFLINE ONLY; G7 scoped prototype; not ready to burn',stock_sha256=sha(rom),prototype_sha256=sha(out),g6_sha256=sha(g6),labels={k:f'{v:04X}' for k,v in labels.items()},edits=m['edits']+edits,changed_bytes=sum(x!=y for x,y in zip(rom,out)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stock',type=Path);p.add_argument('--offline-output',type=Path,required=True);args=p.parse_args()
    data,manifest=build(args.stock.read_bytes());args.offline_output.mkdir()
    (args.offline_output/'prototype.offline-rom').write_bytes(data)
    (args.offline_output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='edits'},indent=2))
