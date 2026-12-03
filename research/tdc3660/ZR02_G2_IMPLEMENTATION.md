# ZR02-G2 integrated recognition and timeout checkpoint

2026-12-03; follow CONTINUOUS_ACQUISITION_CHARTER.md. No hardware commands, utility updates or EPROM swaps requested. Offline prototype only.

Source: zr02_g2_patch.py (commit c8200cf, blob 3e9852181604b0c41232c6b2faa42376f4e1cf42, local and GitHub match), imports G1 builder. Exact stock ROM SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. G2 image SHA-256 487a14fe7440a6c68824d31694ea0111f54cfcbf0bc01584f39f9a61b2c6d978, 548 changed bytes vs stock, G2 extension ED80–EED6 (343 bytes). G1 ECC0–ED67 unchanged. B7FE integrity marker and vectors unchanged. Original BCD0 recovery decision retained for unimplemented cases; this builds from stock, not installed ZR01. No ROM binaries committed.

## New paths

- BDF5 and BE4B intercept recognition exhaustion after stock 8EE8 discard with X=0 and D5 cleared. Eligible active read continues without D2=E4 or D4:02. No invented payload or sequence advance. On V from 8EE8, use normal 81 stop status and D4=08, disable 51:84 and 22:01 as in BF36–BF44, but without sequence advance. Guard only permits established long format (6B=2).
- BAD2: before replacing expired E0 deadline, dispatch D2=81 or 83 in scoped read mode even if acquisition has already been disabled. Other pending events in eligible active read go to BAD5, not lost. Otherwise use current time from 88C2 plus 0737 in E0 and continue BAAC. E4 last observed time, D7, physical counters unchanged.
- BB2C: retain original E1 path to BB30; selected E0 with DA=3 and still in live in-track state extends E0 and rearms timer 22:01 using stock BAFE idiom. Pending events dispatched. Other events or ineligible states fall back to BB72. State4/1 and track-transition code unchanged.
- Guard: D3=1, 0208=1, 82=3, 047B=4, 6B=2, E3=0, BE=0, DE&07=0, D4&06=0, 83&40=0, 7C&10=0, 51&84=84, 45&04=04, 81&05=01, 89=BD34, 86=C027. No new RAM allocation. A293 with A3B6/A3D2/A3EE tables maps 82=3 to 047B=4 in both directions. A0BC–A0C1 sets 81:02 at physical position equality; it is not treated as a transport fault. 9073/9080/A293 unchanged. Software state is not proof of actual physical movement or hardware register semantics.

## Validation

11 offline unit groups passed, including 33,072 G1 producer guard cases, 12,288 recognition exhaustion, 552 deadline, 500 timer event executions (46,412 enumerated total), plus integrated tests. Actual patched hooks through stock BF1F/8EE8, BDA7/BDFD and consumer 585A/5864 (including real JSR return and NOP tail) exercised. Ring advance/no advance and buffer-full cases checked. 88C2/AE9E/A958 are trapped hardware-facing functions, not emulated. No DMA, interrupt scheduling, sensor or motor simulation. Corrected a timer hook register bug and pending-buffer status ordering during offline testing. Source/test package and manifest delivered separately; tests not committed in this step. Main unchanged.

## Remaining implementation gate

G1 ordinary long-address same-high-nibble gap only; +2 stock discard can lose a valid successor if no rewrite follows. Need resolve +2, short, rollover and control/filemark successors, actual invalid-header behavior and gap address provenance. Other E4 origins BF0E/BFB0, track-boundary recovery B8EF/B9E4 and non-tagged consumer paths still stock. Guard failure can enter stock retry loop. Need establish long no-header progress/boundary handling (software-state guard not a physical proof), ISR timing and stack headroom, executable mapping of FF tail and full integrity check. Not a consolidated zero-reversal ROM. Next firmware work should target residual recovery routes and successor preservation, not hardware tests or capture utility work.
