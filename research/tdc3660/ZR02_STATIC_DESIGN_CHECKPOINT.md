# ZR02 static design checkpoint — 2026-12-03

Read CONTINUOUS_ACQUISITION_CHARTER.md first. No hardware experiments requested. Exact stock ROM independently hash-verified (94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae). Direct instruction decoding; hardware register functions remain inferred.

## Newly established control-flow constraints

* BCA7 begins with bytes 15 51 84 / 15 22 01, clearing the same acquisition-control bits that BBBC sets at BC09 and BC2E. This occurs BEFORE the ZR01 decision at BCD0. Simply bypassing B8B9 AEC4 would leave this engine disabled on that path. B8E3 also clears 45:04 and calls 8721 on exit.
* BAAC processes D2 statuses. BAE0 routes E4 to BB72 -> BCA7; BAE7–BAF2 return 81 and 83 via BB84. BB77 exits on 83; otherwise BB7B invokes BBBC. B87C–B885 and B8AE–B8B4 route 83 and 81 to B8B6 (disable), B8B9 (AEC4), B8BE (9C35). Status 83 is not unique to read errors: BB6B–BB70 can produce it after 8EAD succeeds. Do NOT globally redirect every 83 or 81.
* BD34 samples register 53; BD50/BD83 take distinct short/long identifier paths. Both branch on saved status bit 08: BD6E -> BDFD, BD94 -> BDA7. The alternatives BF72 and BE82 process normal sequence recognition. Exact meaning of 53:08 not proven, so call it the error/recognition branch, not definitively CRC failure.
* BDA7–BDB6 validates full sequence X=CC+1 before BE53, but only when E3=25. BDFD–BE0C does analogous low-byte check. Otherwise both discard entries via 8EE8 with X=0; D5 reaches 32, then E4 requests recovery or BE53 posts exhausted descriptor. This suggests a targeted policy BEFORE BCA7 disables the acquisition engine, rather than a transport NOP after it. Distinguish full verified successor header from short/ambiguous identifier; do not assume a sequence from a corrupt header.
* 8EE8 writes descriptor at BA, advances BA/B8 if incoming X nonzero, tests occupancy and distance to A4 (minimum >10 descriptor bytes), returns V set if insufficient space. Normal BEF3/BF28 path tests V at BF2B, uses BF36–BF44 to disable acquisition and set D2=81 if full. BE53 does not branch on V and instead sets D2=83 unconditionally; do not reuse it blindly for continuous acquisition. Need a dedicated error descriptor posting path that honors V and preserves normal buffer ownership/flow control. BF69 updates timer E0 and clears DE:02; successful BF46–BF67 updates CC, CE and E4. Missing-header search and timing must remain bounded and preserve legitimate end-of-track behavior.
* C027 timer routine computes E0/E1 events from timing, stores D2 at C07A, clears 22:01 at C096; other recovery can still occur even if the 53:08 case is handled. Must trace this separately.
* 5D7D sets host flags 020B/020C on bad descriptor; 6149 can enqueue internal 02/04 at 61CA when no descriptor available. B312 may call B82D via B34A. Preserve honest CHECK CONDITION reporting, but establish whether host consumer restarts physical acquisition even with producer left running. 5836 returns 22 via 586A. Distinguish host command completion from physical motion.

## Hardware evidence relevant to this design

Rechecked pass 2 archive: all three archive SHA-256 entries and all 256 receive-buffer hashes agree. Pass 1 and pass 2 capture.tap are identical. First medium-error READ 151: first 31 of 32 reported blocks match between passes; final block differs in 12 bytes. This is direct evidence of changing payload at one failed transfer, not proof that any particular version is correct. Five pass 2 errors all 03/11/01, FRU 22. Subsequent successful READ times 3.708812, 3.690895, 3.681617 s. Raw READ POSITION advances at each error, but not a verified physical sector index. No user tape data committed.

## Candidate design (not executable patch yet)

1. Handle a positively identified next-sequence error in the producer before BCA7, retaining acquisition state. Post a distinct error-marked descriptor using existing consumer semantics, advance expected sequence only with justified evidence, preserve payload uncertainty.
2. Honor buffer full (V from 8EE8); preserve normal stopping and restart on genuine backpressure, boundary or transport conditions. Investigate timer and sequence-resynchronization paths for missing/unusable headers; no fabricated data or guessed sequence.
3. Trace host command completion/new READ state and producer enable to prevent unnecessary restarts from CHECK CONDITION. Determine safe interaction with modes other than read.
4. Only after tracing these paths and checking local execution/branch targets, generate consolidated hash-locked ZR02 candidate. No blanket NOP of AEC4, no new EPROM binary yet.

## Host-side readiness

Local capture v0.1.5 removes default consecutive and total medium-error count ceilings; optional diagnostic limit retained. Read-only allowlist unchanged. Stops on actual transport/status failures, EOD/EOM, position failure, optional filemark/max reads, operator stop, or unchanged known raw position over eight successive medium-error transitions (configurable provisional liveness proxy, not proof of physical position). Unknown raw position has no stall signal. Preflight TUR retries recognized 28/00 or 29/00 unit attention at most twice. Preserves full buffer, residual, sense, timing and independent TAP prefix; later data is not silently joined. 20 offline tests passed, including 12 consecutive advancing errors then good data and EOD. No hardware tests requested. Package delivered separately; source package not yet committed. READ POSITION and synchronous logging overhead remain open for true streaming optimization.

Next: continue static producer/consumer and timer analysis; the user should not perform further ZR01 experiments. Do not resume write troubleshooting.
