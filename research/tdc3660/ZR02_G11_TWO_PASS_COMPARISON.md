# G11 two-pass comparison

December 4, 2026 (US Central). SS1 R2M0 volume 1 G0235. Pass 1 archive timestamp 20261204-174832; pass 2 20261204-204854. No firmware or capture utility change. Both archives verified (three SHA256SUMS entries each, 3083 + 3057 individual raw receive-buffer hashes). No original payload or ROM committed.

| Metric | Pass 1 | Pass 2 |
|---|---:|---:|
| READs | 3083 | 3057 |
| GOOD record READs | 2859 | 2866 |
| Good-status blocks, including filemark payload | 183326 | 183767 |
| Data-bearing FRU21 errors | 192 | 159 |
| Error-associated blocks | 4411 | 4035 |
| Total reported blocks | 187737 | 187802 |
| Filemarks | 24 | 24 |
| First error | 151 | 151 |
| EOV READ | 3075 | 3049 |
| Post-EOV FRU22 zero-data errors | 8 | 8 |

Both reached identical IBM label segments and EOV1/EOV2. Both exited status 3 position_no_progress; first terminal error took 97.048 / 96.627 seconds. Pass 2 required manual rewind to clear unit attention before capture. No clean SCSI EOD yet. Sum of READ durations 1301.011 / 1292.833 s. First 15924 reported blocks identical across passes. Pass 1 motion observed steady with normal reversals; pass 2 motion not independently reported here.

## Sequence alignment

Compare only sg_reported_bytes, not untransferred buffer tails. Divide at corresponding 24 filemarks, verify identical label segments; use blocks unique within both corresponding segments as candidate anchors, longest increasing subsequence of anchor positions, then exact SequenceMatcher alignment between anchors (autojunk for intervals >2000). This is a provisional alignment, not unique physical position proof. Repetitive blocks can give ambiguous edits. Exact aligned pairs 187699; pass1-only occurrences 32; pass2-only occurrences 97; six one-block replacement pairs. 73 pass2 occurrences (73 distinct contents) have no exact counterpart anywhere in pass1; 68 of those are among the 97 insertion occurrences. Provisional union 187834 positions including six conflicts, not original recorded length or a valid TAP. Both may miss the same blocks. No data fabricated.

| IBM file | Equal | Pass 1 only | Pass 2 only | Conflict pairs |
|---|---:|---:|---:|---:|
| QFILEIML | 11759 | 0 | 0 | 0 |
| QFILEMCD | 72665 | 15 | 38 | 2 |
| QFILEIPL | 136 | 0 | 0 | 0 |
| QFILEIN | 461 | 3 | 4 | 0 |
| QFILE | 48 | 0 | 0 | 0 |
| QSYS | 86291 | 6 | 29 | 3 |
| QSS1.L2924.A00 | 53 | 0 | 0 | 0 |
| QSS1.L2924.A01 | 16253 | 8 | 26 | 1 |

Pass1 medium-error payload: 4388/4411 exact aligned matches (876 matched GOOD record READ, 3512 medium-error READ); 190/192 terminal blocks match (31 GOOD, 159 medium-error). Pass2 error payload 3995/4035 matches (483 GOOD, 3512 medium-error). Agreement demonstrates reproducibility, not correctness if both have same defect. Five of six conflict pairs exhibit exact 509-byte overlap at shift +/-3, including two pairs reported GOOD in both passes. Remaining pair differs in 506 bytes at same offset. These are candidates for independent block alignment diagnosis, not automatic correction. Do not use status alone to select winning copy.

## Visual analysis and working hypothesis

![Two-pass serpentine comparison](images/G11_two_pass_serpentine.svg)

Pass 1 apparent transitions: 275,548,819,1096,1372,1647,1918,2191,2463,2740,3038. Pass 2: 275,547,815,1087,1364,1639,1909,2180,2450,2720,3012. Inferred from successful READs >2s, not measured track coordinates. Fold each segment by alternating direction; last segment only 38 READs and normalized separately, not full physical track length.

| Region (+/-30 READs of inferred transitions) | Pass 1 | Pass 2 |
|---|---:|---:|
| Odd transitions | 125/366 (34.2%) | 101/366 (27.6%) |
| Even transitions | 6/305 (2.0%) | 6/305 (2.0%) |
| Elsewhere through EOV | 61/2404 (2.5%) | 52/2378 (2.2%) |

Repeated concentration near same alternating set (65.1%, 63.5% of errors) independently supports localized or direction-dependent problem. Operator suspects brake-band adhesion near beginning of tape removed some magnetic coating while leaving partial signal. Plausible working hypothesis, not confirmed cause, not established which physical end from timing alone. Other possibilities include alignment, servo/transition behavior and firmware. See CONTENT_ANCHORED_TARGETED_RECOVERY.md. Keep visual map approximate and distinguish post-EOV errors.

## Decision

This is positive evidence for complementary acquisition. Recommend one more controlled full pass if mechanically sound, retain all captures and compare incremental novel data and conflict resolution before deciding targeted recovery. No new firmware or hardware experiments yet. Need validate logical record framing and label counts, exact alignment, persistent common gaps; no claim of complete recovery. Main unchanged.
