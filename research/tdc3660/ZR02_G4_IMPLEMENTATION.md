# ZR02-G4 integrated firmware checkpoint

Offline only; governed by CONTINUOUS_ACQUISITION_CHARTER.md. No hardware tests, EPROM swaps or capture utility changes requested. Exact stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. G4 SHA-256 ed7510b14f47af288393e03b58b3b8a3c9c8af96becbe1704ddb958b7bdd2acb. Source commit 389a16d, blob 4d4d7a322b46306378f0384b3ff70519264d7ef5 verified against local tested source. 1474 changed bytes, new 478-byte extension F0A0–F27D. Original B7FE marker and vectors unchanged. Builds from stock via G1–G3, not from ZR01.

## Implemented
- BAE4 explicit E4 dispatch: guarded active long READ clears D4:02, refreshes E0 using 88C2 + 0737 and rearms 22:01, resumes BAAC. No change to E4 last-block timestamp, D7, physical counters. Pending event dispatched rather than erased.
- BB30 E1 with saved DA=3 and live 82=3/047B=4: bypass +2 recovery heuristic while still in-track. Outside guard reproduce stock INCB/compare and go BB36.
- B97A new-track deadline/E4 and B96F new-track E0/E1: qualified active read resumes B932, pending events dispatched at B94A; fallback reproduces stock JSR BCA7/B996 and return locations. Normal 93DD track transition and actual boundary sensor checks unchanged.
- B93E: preserve original CD==DB exit, also accept CD != DB-1 as producer advancement in guarded active read with no pending event, allowing gap successor to satisfy new-track acquisition. Eight-bit DB means exact multiples of 256 remain ambiguous and continue searching. Not exact physical position evidence.
- EE93 shared G2 guard DE mask 07 -> 05, permitting DE:02 new-track search and enabling G3 tagged posts and G2 recognition exhaustion; excludes DE:01/04. Separate special-marker guard unchanged.
- Foreground hooks save A/B/CCR, mask interrupts around check/update, restore. Live guard checks D3=1, 0208=1, 6B=2, 82=3, 047B=4, E3=0, BE=0, DE&05=0, D4&04=0, existing channel/handler/fault constraints. Pending 81/83 prioritized even with disabled acquisition, scoped to READ state and handler. No new RAM allocated.

## Offline validation
23 groups passed, including 5280 G4 event dispatch cases, 6144 new-track progress cases, seven other timer fallback cases, eight actual descriptor post/new-track cases, four recognition exhaustion/backpressure cases, manifest replay. Earlier G1–G3 tests use their corresponding images. Test exposed TPA overwriting A before E0/E1 check; fixed by retrieving original saved A from stack. Restricted HC11 interpreter, hardware/time calls trapped; no physical transport, DMA, ISR timing or interrupt scheduling validation. Test package and manifest delivered separately, not committed here. No ROM binary committed.

## Remaining work
- B8A9 -> B9E4 -> 9484 and BBA0 -> 9484 explicitly backtrack after B8EF returns E3/80. Trace B927/B9AC/B9DD status selection and continuation on new track without skipping EOD or filemarks. G4 only covers active in-track conditions, not failed startup or absent sync across a full track.
- BCA7 and original BCD0 retry path still reachable on guard failure, including boundary states. Consolidate explicit no-retry policy for eligible READ, preserving writes/spacing. A terminal fault is preferable to silent mechanical retries, but stopping a pass is not the experiment's objective.
- Audit B8B9/AEC4, B312/9BB6 on backpressure and host command exits; distinguish required flow control from error-induced motion. Other untagged consumer paths and short addresses remain. Full gap provenance, native rewrites, ISR budget/stack, ROM mapping/integrity, physical behavior unverified.
- Next firmware task: resolve explicit backward positioning paths and scope residual no-retry policy, then integrated static audit. No additional ZR01 pass or utility changes. Main unchanged.
