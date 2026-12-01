# Offline recovery toolkit (initial release)

Requires Python 3.11 or newer; no third-party Python packages or tape hardware are needed. The acquisition script is unchanged.

Run from the repository root:

```sh
python3 scripts/recovery_toolkit.py validate /path/to/capture-directory
python3 scripts/recovery_toolkit.py inventory /path/to/capture.tap > inventory.json
python3 scripts/recovery_toolkit.py compare pass1.tap pass2.tap --same-tape > comparison.json
python3 scripts/recovery_toolkit.py compare 1988.tap 1994.tap > cross-tape.json
python3 scripts/recovery_toolkit.py reconstruct pass1.tap pass2.tap derivative.tap manifest.json --same-tape
python3 -m unittest discover -s tests -v
```

Use fresh output paths. Validate both source capture directories first. Do not run against actively growing captures. The same-tape switch is an explicit operator assertion about physical cartridge identity, not a fact the software can prove.

| Command | Scope |
|---|---|
| validate | Checks capture TAP checksum, framing, journal positions, read ordinals, file numbers and suspect sidecar correspondence. Reports witnessed EOD separately. Does not independently decode all SCSI sense semantics or certify original completeness. |
| inventory | Decodes 80-byte ASCII/EBCDIC labels and lists observed data frames, offsets, lengths, hashes, flags and trailer count/identity checks. Observed frames are not necessarily original logical blocks. |
| compare | Reports equal-length interior records between unique, ordered, matching good anchors; reports conflicts and candidate replacements. Cross-recording comparisons are read-only; absent rows mean no supported comparison, not agreement. |
| reconstruct | Creates a separate same-tape derivative with a versioned manifest. Requires matching observed/declared counts and label identities and EOD on both inputs. Replaces only equal-length flagged records with anchored good donor candidates; retains error flags for review. |

The original donor-replacement command intentionally does not join fragments, resolve zero-byte gaps, infer volume joins, insert cross-tape donor bytes, or establish byte-exact restoration. In particular, some of the historical captures from this effort will require manual reconciliation before this simple reconstruction path can be used. A matching count does not prove the original block boundaries. The inventory is a basic parser for the observed label layout, not a complete OS/400 save-stream decoder.

The [manifest schema](../schemas/reconstruction-manifest-v1.json) records source and output image hashes, target and donor TAP offsets, lengths and payload hashes, file identity, anchor hashes and remaining error flags. Offsets point to TAP leading markers. Original capture journals are the source of read ordinals and gap evidence; retain them with the source images. The v1 manifest does not yet embed all journal evidence or per-byte fragment provenance. Keep a separate unresolved-gap ledger and independently verify any derivative. No claim of historical fidelity follows from the manifest alone.

Synthetic tests generate entirely invented EBCDIC labels and payloads in temporary directories; no original IBM data is included. Tests cover odd record padding, invalid trailers, label counts, suspect sidecars, a zero-byte gap, same-tape replacement, conflicting good reads, unequal-length candidates and rejection of cross-tape writes. GitHub Actions runs the suite on pushes and pull requests.

## Fragment boundary recovery

See [fragment reblocking](FRAGMENT_REBLOCKING.md) for the new separate audit/reblock command, confidence policy, manifest and limitations.

## Next extensions

- Extend the fragment tool with journal-backed fragment spans and independently verified original block lengths.
- Report unmatched intervals explicitly, including leading/trailing gaps and reordered anchors.
- Add per-read and per-byte provenance, multiple donors, and independently validated cross-tape substitution proposals.
- Expand label/volume validation using synthetic multi-volume fixtures, and validate manifests in CI.
- Evaluate against archived captures privately before recommending production use.

## Drive characterization and donor evidence

Run the report-only comparison on two independent reads of the same cartridge. Use directories with SG journals when available. TAP-only input uses its recorded flags and carries weaker acquisition evidence.

    python3 scripts/compare_capture_tails.py CAPTURE_A CAPTURE_B --tail 512 --displacement 1024 > private-tail-audit.json

Both captures must share the complete IBM VOL1 and compared HDR1 labels. The command compares interior flagged fragments against clean, equal-length brackets under unique ordered anchors. It skips possible gaps, unequal spans, and crossed anchors. Run both directions to obtain two source cohorts. Use the journal-aware case audit when more than two passes contribute to successful-read coverage or when independent evidence can establish some bytes in otherwise unresolved brackets. A comparison without admitted samples establishes no failure rate.

The reusable sector_evidence.py APIs classify tails and missing displacement evidence, and search qualified flanks, donor intervals and donor coverage. They return every matching center for each proposed value within the selected radius and eligible flanks. The matching primitive can also account for a 520-byte disk stride and data starting eight bytes into each sector. The [methodology](CONTRIBUTED_RECOVERY_METHODOLOGY.md) describes evidence classes, controls and cross-build comparison.

The synthetic cases cover repeated anchors, crossed alignment, repetitive displacement matches, unavailable original bytes, earlier corruption, conflicting centers within a single donor, object-range refusal and disk offsets. The G1749 case tests conflict and placement handling with synthetic reads.

Comparison results list file groups in on-tape order and retain each complete HDR1, its encoding, file set, volume sequence and IBM file sequence. Repeated file names remain separate. Image or journal copies do not add independent evidence. The tool refuses identical image digests by default. Use the explicit `--attest-separate-acquisitions` option only after checking independent acquisition records, and supply two capture directories with distinct validated journals. Different journal hashes by themselves cannot prove that two physical reads took place. If genuine rereads also have identical journals, record the independent acquisition evidence separately and do not use the comparator to count them twice. For distinct TAP-only inputs, the result identifies the weaker evidence level.
