# ZR02-G3 offline firmware checkpoint

Governed by CONTINUOUS_ACQUISITION_CHARTER.md. No hardware tests, EPROM changes or capture utility changes requested. Not ready to burn.

Source zr02_g3_patch.py commit 075176c, blob 12dff8846b4e7b92146a1f78d5e0beb352e3678b verified against local tested copy. Stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Integrated G3 SHA-256 b51b3df6f309e6296deadd3cf4b340cf7df20d1c8869abcb48d31767ff4e1339. New extension EF00–F099 (410 bytes); cumulative 975 changed bytes. Original vectors and integrity marker unchanged; stock BCD0 retry decision remains on unimplemented paths.

## Implemented
- BD99: stronger G2 in-track guard plus pending-event check and positive full-address comparison. Ordinary forward delta 2–65535, including low-word rollover. Delta 1 remains stock. Backward/duplicate, larger jump, unknown mode and control successors fall back. No 20-bit wrap.
- BD94: B&0C=08 ordinary suspect recognition, apparent expected full address only. Retain actual slot through BF1F as tagged data. Header and payload are not authenticated; status-bit meaning inferred.
- BDDA/BE30/BECE: on V from 8EE8, eligible active read uses normal buffer-full status 81 rather than continuing into insufficient space; no advancement on discard. BEE7 unchanged because following E4 store would overwrite status 81.
- BF00/BF0C: guarded long special-marker check preserves successful stock marker processing. BFFC reads three bytes spaced 255 apart via 87B9 and expects FF. Invalid marker at apparent expected full address retains original slot and returns A=26/V=1, then routes to tagged BF1F rather than E4. Does not assert filemark for invalid marker. Ineligible cases use stock validation and recovery. Short BFA9/BFB0 unchanged.

Design tradeoff: first-observation policy can skip later native rewrites of a previously damaged or missing block on that pass. No fabricated missing blocks; tagged payload alignment remains uncertain. This is an experimental policy, not demonstrated increased recovery.

## Offline validation
17 unittest groups passed. G3-specific executions: 15,888 address/status, 12,288 guard failure, 48 special marker full-path cases, eight actual descriptor post and twelve discard/backpressure cases, sequential manifest replay. G1/G2 groups execute their own images. The restricted instruction interpreter traps hardware-facing routines and uses supplied marker bytes for 87B9. Actual 8EDC and descriptor code execute. No DMA, physical motion, interrupt scheduling or hardware validation. Corrected missing D2 guard and branch-range overflow before final run. Source and tests packaged separately; test harness not committed here. No ROM binary committed.

## Remaining gate
BAE4/BB72 still route unhandled E4 into BCA7. BB30–BB62 E1 path includes +2 check at BB36 and stop/reposition at BB5F; G2 only handles selected E0. B8EF/B9E4 are track-boundary/reacquisition routines; B97A, B9D0, B9F7, BA22, BA41 can re-enter recovery, including backward positioning at B9EA. Preserve real track transitions and EOD. Isolate error-specific paths from physical-boundary handling; consider explicit failure/stop rather than automatic mechanical retries in unsupported cases. Verify consumer paths beyond tagged completion. Short-format scope, gap address provenance, ISR cycles/stack, DMA behavior, ROM mapping/integrity remain open. Next action: static track-transition and E1/recovery-exit analysis toward consolidated experimental firmware. No additional ZR01 passes.
