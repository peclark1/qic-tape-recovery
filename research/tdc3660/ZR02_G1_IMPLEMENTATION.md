# ZR02-G1: offline forward-gap firmware prototype

2026-12-03. Governed by CONTINUOUS_ACQUISITION_CHARTER.md. Actual HC11 machine code now implemented in zr02_gap_patch.py, not a burnable release. No hardware or capture-utility changes requested.

Exact stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Offline prototype SHA-256 560297bd186f018b5daf76d8b3fb0b85adb934308474ada64e1d77aa4db2e563. 185 changed bytes, 168-byte extension ECC0–ED67 in all-FF tail. Builder source commit 32978eb; local Git blob hash verified against GitHub b22557edf7a31da9bd7074a25a66b090b567c3e8. No ROM binaries committed.

## Implemented
- BD99 replaces JSR BE82 with JSR ECC0. Guard state1/D3=1, 82=3, D2/E3=0, DE&07=0, D4&06=0, sampled B&0C=0, ordinary E9 control nibble, same high address nibble as CE, observed low word >= previous+3. Restore all original A/B/X/CCR on fallback. Preserve normal +1 and +2 rewrite-search cases. Header authenticity and register meanings still inferred. A distant successor is not proof that skipped data cannot be found later.
- Accepted forward gap: set CC to observed X-1; A=26, JMP BF1F. Reuse normal descriptor posting, buffer-full V check, successful-sequence and timing updates. Actual successor slot marked suspect with 0x20 tag in addition to existing error bits; no synthetic slot for missing interval. SCSI count describes returned slots, not missing block count.
- 5DB8 hook distinguishes descriptor tag in saved original A; state1 tagged case sets 020C=FE and clears 020B rather than requesting new acquisition. Stock error classification stays FF/FF.
- 585D accepts FE or FF. 5864 hook emits internal 21 with V set for tagged state1 error, without 5685; otherwise clears 020C, calls stock 5685 and returns 22. Existing 21 translation is medium error 11/01, FRU 21, useful distinction in experiment, not proven otherwise unused.
- B312 has its own buffer backpressure restart: B381/B3A2 handles status 81, loops at B313, waits for capacity via 8F26, calls B82D again. This supports removing redundant tagged-error host request while preserving actual full-buffer restart. No global queue/reset or transport suppression.

## Verified tests
Four offline test groups passed: 33,072 producer guard/sequence executions with stock fallback register and CCR checks; 16 classification cases; 8 completion cases; hash, exact changed range, marker/vectors and wrong-ROM rejection. Local interpreter executes emitted instruction subset; original routine destinations are traps, with 5685 state effect modeled. Not a full HC11 emulator or hardware test. Test harness and manifest delivered in ZR02-G1-offline-source.zip, not committed in this step.

## Remaining firmware work
Not a complete ZR02. Stock base deliberately retained in unimplemented cases including original BCD0 retry loop; this isolates the new component and is not intended to replace installed ZR01. Same-high-nibble distant ordinary long-address successor only. Missing/unreadable headers, D5=32 recognition exhaustion, short addresses, low-word rollover, control/filemark successors and timing recoveries remain unimplemented. No established full ROM checksum, executable mapping of the unused FF tail, or stack headroom measurement. Need integrate all paths before burnable candidate.

A293 samples physical sensor 52:60, updates 047B through A3B6 and 82 via direction-dependent A3D2/A3EE. BAAC checks BE faults via 9073, state1, deadline E0 at BACB–BAD2 for state3. C027 posts E0/E1 and disables 22:01. BAAC BC33/D7 paths decide rearm, track transition, or BB72 recovery. Next concrete task: implement bounded forward search for recognition exhaustion and missing header/timeouts, keeping physical sensor/transport faults and actual boundaries intact, then integrate the producer/consumer changes. No hardware experiment or EPROM swap before consolidated candidate. Main unchanged.
