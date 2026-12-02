# TDC 3660 ZR01 — experimental early exhaustion patch

December 2, 2026. **Not a validated zero-physical-retry firmware.** Supervised bench qualification only; no archival media. Retain the original EPROM unmodified. No firmware binaries or private device data are committed.

## Evidence and scope

Original 65,536-byte address-space image SHA-256: 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Firmware ID =08:15CREATED011593. HC11 addresses equal file offsets. Fixed block limits are 512 bytes.

- BCA7 clears flags and D5; it contains a conditional C09E/AEC4 path before the retry decision. BCCD sets D4 bit 1.
- BCD0 checks E3 against 25; BCE9 calls AEC4, BCF0 increments E3, BD03–BD30 select head-positioning routines 91E0, 91E8, 920D.
- At the original limit, mode D3=1 calls BE53; other modes clear E3 and return A=22 with V set. Mode 1 is shared by positioning flows, not proven exclusive to SCSI READ. C206 initializes E3 to 20 in another mode. Do not globally change the count or its comparisons.
- BE53 posts buffer metadata via 8EE8 (A=07 or 0F, B=CD+1, X=1), increments CC, clears D4 and D5, sets D2=83, and clears E3.
- Original consumer 5D7D marks a bad-read condition (020B/020C=FF for entry flags 06); 5836 can report internal error 22. The table at 6AB0 (22 11 01 03) and copies at 693F–6948 establish sense key 03 and ASC/ASCQ 11/01.
- Some callers already invoke mechanical recovery before BCA7: B9EA calls 9484, for example. No physical retry or uninterrupted streaming claim is justified.

## Local patch

At BCD0–BCDB:

    stock: 96 e3 81 19 26 13 96 d3 81 01 27 08
    ZR01:  96 d3 81 01 27 0e 96 e3 81 19 26 0d

The patch reorders the mode and count tests, branching directly to the existing exhaustion path BCE4 for mode 1 regardless of count. All other modes retain the stock local decision and exit state. BCDC–BCE8 are unchanged. Eight bytes differ, with no code cave, vector edits or SCSI identity spoofing.

Reset calls E94F, which tests the A55A word at B7FE; that word and the vectors are unchanged. A full ROM integrity algorithm has not been established; no checksum compensation or integrity bypass. Verify actual EPROM mapping, electrical compatibility and physical readback before programming.

## Reproduction and validation

    python3 research/tdc3660/patch_tdc3660_zr01.py --audit-only
    python3 research/tdc3660/patch_tdc3660_zr01.py ORIGINAL.bin ZR01-EXPERIMENTAL.bin --experimental

The builder verifies exact input SHA-256 and bytes, refuses overwrite, checks all bytes outside the patch range, and creates a manifest. The local interpreter exercises all 256 modes × 256 counts × four incoming CCR patterns (262,144 cases): 261,124 unchanged local exit states and 1,020 intentional changes. For mode 1 the destination, accumulator and flags equal those of the original exhausted branch, without modifying E3 before entering BE53. This is a local control-flow test, not a full HC11 emulator or physical drive test.

Candidate SHA-256: ee2d3075afbbde9a2d8126201c5f4245e510e46ca286bedc15803b6cf010fc64.

Offline checks performed on original specimen: original/candidate size, exact eight-byte diff, all other bytes identical, marker and vectors unchanged, wrong-size/wrong-hash/candidate input rejected. Actual hardware not tested.

## Qualification gates

1. Preserve original physical chip, independently verify original readback and exact part, pinout, orientation, voltage, mapping. First program a compatible stock spare, verify full readback, cold-boot empty and compare INQUIRY, TUR, block limits and MODE SENSE. If stock duplicate differs, stop.
2. Program another compatible spare with candidate, verify full readback. Swap chips with power off. Cold-boot empty; stop and restore stock for unexpected LED/motion, missing INQUIRY or other deviations. Do not force boot or bypass integrity checks. Do not attach to AS/400 during experiments.
3. Only after empty-drive validation, use expendable known-good physically write-protected QIC media with stock comparison. Read fixed 512-byte blocks using direct SCSI, initially one block per command. Do not use TDC 4100-specific variable read or retry-page configuration. Log CDB, status, sense, residual, actual payload, filemarks, EOD; require verified stock equality before advancing.
4. Test mechanically sound expendable tape with known errors, comparing stock vs candidate; observe actual transport motion. Stop on first ambiguous error, preserve all data, establish next logical position before continuing. Never treat an error as a good block or assume physical forward progress. Stop for slippage, shedding, unusual motion or persistent failures. No write, erase, format or retension.
5. True zero-physical-retry validation requires checking upstream and downstream recovery paths, including C09E/AEC4 and 9484. Uninterrupted streaming also requires buffer and host continuation validation. No unique tapes until qualified. Leave exhausted 1989 SAVSYS vol 1 alone.

Compare unique verified sector coverage, independent agreement, actual motion, residuals, elapsed time and conflicting data; never use good-read count alone. Preserve stock and experimental captures separately.

No hardware tests, archival use or integration into the stock acquisition workflow have occurred. Main is unchanged.
