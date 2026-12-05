# G11 pass 1: visual analysis, localized damage hypothesis, and future targeted recovery

December 4, 2026. This note supplements [the first G11 hardware result](ZR02_G11_FIRST_HARDWARE_RESULT.md), [the transport observation](ZR02_G11_TRANSPORT_OBSERVATION.md), and [the content-anchored recovery proposal](CONTENT_ANCHORED_TARGETED_RECOVERY.md). It records observations and a working media-damage hypothesis, not a decision to change firmware or the current capture procedure.

## Specimen and acquisition

SS1 System Programs R2M0 volume 1 of 3, G0235. Capture SS1-R2M0-1of3-TDC3660-ZR02-G11-pass1-20261204-174832. Experimental ZR02-G11 firmware, continuous acquisition utility v0.1.5, 64 requested 512-byte blocks per READ. The operator observed steady tape movement with normal serpentine reversals and no observed error-triggered reversals. The pass reached IBM EOV1/EOV2 at READ 3075; it ended on the utility's no-progress safeguard after eight zero-payload medium errors, not clean SCSI EOD.

| Measurement | Result |
|---|---:|
| Completed READ commands | 3,083 |
| GOOD record READs | 2,859 |
| Filemark READs | 24 |
| Data-bearing medium errors (FRU 21) | 192 |
| Post-EOV zero-payload errors (FRU 22) | 8 |
| Good-status blocks including label/filemark payloads | 183,326 |
| Error-associated blocks | 4,411 |
| Total reported blocks | 187,737 |
| First medium error | READ 151 |

The first 9,539 blocks agree byte-for-byte in sequence with the ZR01 reference. In the first five aligned error-bearing reads, 188 of 189 returned blocks agree with the earlier ZR01 pass; all 184 nonterminal blocks agree. This is evidence of reproducibility for the compared region, not proof of the integrity or completeness of all data-bearing errors.

## Visual maps

These GitHub-native SVGs reproduce the five earlier PNG analyses using values extracted from the original capture journal. The timing visualization is adapted: ordinary successful reads are displayed as minimum/median/maximum for non-overlapping 50-command windows instead of plotting each normal read individually; all errors, filemarks and eleven longer successful READs retain individual plotted times, rounded to milliseconds. Exact event indices and returned block counts are preserved in the supporting CSV. The original PNG renderings were delivered separately and are not stored as binary files here.

### 1. Overall acquisition map

![Returned block count by READ](visuals/g11-pass1/g11_pass1_map_blocks.svg)

Normal record READs return 64 blocks; medium errors frequently return partial payloads. The initial 150 commands contain no medium errors. The first error occurs at the same command number as in ZR01.

### 2. Clustering of medium errors

![Rolling error density](visuals/g11-pass1/g11_pass1_rolling_error_density.svg)

Approximate high-error regions: READs 250–320, 780–900, 1330–1420, 1870–1980, 2420–2490 and the final region around 2970–3083. The densest 50-READ window reaches about 60% errors near READ 3021. The graph includes the eight zero-payload errors following the final volume trailer; the alternating-end comparison below excludes them.

### 3. Returned data during errors

![Error-associated payload sizes](visuals/g11-pass1/g11_pass1_medium_error_payloads.svg)

A medium-error READ is not equivalent to losing all requested blocks. Many reported errors still return a large fraction of the 64-block request, occasionally all 64. The experimental FRU 21 indicates the remaining distant-forward-gap publication pathway; it is not a count of missing blocks or proof that the returned payload is corrupted. Preserve raw payloads and uncertainty, and align across independent passes.

### 4. Command timing

![Read duration](visuals/g11-pass1/g11_pass1_read_duration.svg)

Normal GOOD reads are tightly grouped near 0.396 seconds. Eleven longer successful READs (2.77–3.99 seconds) occur at 275, 548, 819, 1096, 1372, 1647, 1918, 2191, 2463, 2740 and 3038. Their periodicity and the operator's observed transport behavior make normal serpentine transitions plausible. The terminal 97-second medium-error command at READ 3076 follows the final EOV trailer; do not interpret it as normal streaming.

### 5. Inferred serpentine map

![Inferred serpentine error distribution](visuals/g11-pass1/g11_pass1_serpentine_map.svg)

The folded view makes the asymmetric clustering visible. The plotted horizontal coordinate is normalized READ progress within inferred track segments, not measured longitudinal distance. Partial READs, gaps, filemarks and track changes complicate exact positioning. The final segment is shown as partial using a nominal 275-command full segment. Orientation is schematic: the affected alternating end has not been independently identified as physical BOT or EOT.

## Quantitative asymmetry

Using windows of +/-30 READs around the eleven apparent transitions, restricting the comparison to READs 1–3075:

| Region | READs | Data-bearing medium errors | Error rate |
|---|---:|---:|---:|
| Odd-numbered apparent transitions (1, 3, 5, 7, 9, 11) | 366 | 125 | 34.2% |
| Even-numbered apparent transitions (2, 4, 6, 8, 10) | 305 | 6 | 2.0% |
| Outside both window sets | 2,404 | 61 | 2.5% |

125/192 (65.1%) of data-bearing errors occur near just one alternating end in the inferred serpentine map, compared with six at the other. The windows were selected after seeing the pattern; this is exploratory evidence, not a prespecified statistical test or a verified physical damage map.

## Working hypothesis: brake-band adhesion and localized coating loss

The operator suspects that the brake band adhered to the tape near its beginning and pulled off part of the magnetic coating. Enough coating may remain in some parts of the affected region to permit successful reading, while other blocks remain marginal or unreadable.

This hypothesis is worth investigating because:

- A localized longitudinal region could be encountered on multiple adjacent tracks during serpentine acquisition, producing repeated error clusters near the same physical end.
- Partial coating loss or disturbed coating could yield a mixture of recoverable and unrecoverable blocks.
- Observed clustering is markedly asymmetric rather than uniform across the recording.

Neither the graph nor the available data alone identifies the physical end or establishes the damage mechanism. A direction-dependent head alignment or read-channel issue, tension or servo behavior near a reversal, or other localized media defects could also contribute. The next independent pass can distinguish a repeatable spatial pattern from a variable read outcome. Do not open or stress archival media merely to test the hypothesis; if physical inspection is warranted, use established preservation precautions.

## Implications for future recovery

If the controlled multiple-pass experiment yields useful complementary data, the first uninterrupted pass could also serve as the initial logical tape map. Align later captures to unique, independently corroborated multiblock content anchors on either side of unresolved regions, rather than relying solely on drive position counters that may be unreliable across errors. Confirm both anchors, surrounding context and file/track association; reject ambiguous matches caused by repetitive or padded data. Targeted acquisition could subsequently revisit groups of unresolved intervals with fewer unnecessary traversals.

Possible later experiments include repeated normal-speed reads, bounded native head-position offsets, or other verified read-channel/transport adjustments. Reduced speed is a research question, not an established capability: clock recovery, tension and servo constraints must be understood first. Use expendable media, bounded attempts, a single changed variable, and mechanical stop criteria. Record the provenance and confidence of recovered data. See [the detailed content-anchored recovery proposal](CONTENT_ANCHORED_TARGETED_RECOVERY.md).

The immediate priority is to finish the controlled G11 multiple-pass experiment, compare alignment and data quality, and quantify complementary recovery before changing the capture methodology or firmware.

## Supporting data and limitations

- [Per-READ event and payload data](visuals/g11-pass1/plot-data.csv): 3,083 rows, with individual duration in rounded milliseconds for error, filemark and exceptional successful READs; ordinary GOOD duration cells intentionally blank because their timings are summarized separately.
- [Normal-read timing bins](visuals/g11-pass1/normal-read-timing-bins.csv): minimum, median and maximum rounded milliseconds among ordinary GOOD READs below two seconds in each 50-command window.
- Event counts and aggregate returned-block counts checked against the original capture journal. The original archive remains the authoritative source for raw bytes, precise timings, sense data and position information.

No original tape data, ROM binaries, new firmware changes, or new capture software are included in this documentation update. The main branch remains unchanged.
