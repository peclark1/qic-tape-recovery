# Experimental media analysis

`python3 scripts/scan_displaced_sectors.py IMAGE.tap > signature-report.json`

The scanner reads the existing validated SIMH frame/IBM label inventory, then
reports equal windows separated by 1,024 stored bytes (512-byte sectors by
default). It does not alter the tape or assert that a hit is damage. Blank and
low-diversity windows are counted separately; clusters are marked as candidates
for periodic data. Every hit has exact TAP payload and file offsets, one-based
data block, zero-based record byte offset and sector if record-aligned,
SHA-256, and the original record error flag. Variable-length records do not
shift reported offsets. Sectors spanning records are excluded explicitly.
File-label identity and count discrepancies are reported, not silently fixed.

Options: `--sector-bytes`, `--displacement`, `--min-distinct`.
Only labelled stored payload is scanned; compressed data is not expanded.
A signature without independent physical or structural evidence is unclassified.
Use known-good controls, repeated captures and same-module comparisons before
proposing a replacement. Absence of the signature is not evidence of integrity.

Run regression tests with:
`python3 -m unittest discover -s tests -p test_scan_displaced_sectors.py`.

## Experimental deltas

`schemas/experimental-functional-delta-v1.json` is a separate, deliberately
non-archival schema for candidate changes to labelled tape payloads. Use it for
cross-release donors, relocated code, synthesized structures and other unverified
candidates. Record the complete base/output hashes, before/after window hashes,
offset and length, changed byte count, method and limitations. Include the exact
donor hash when known. The schema describes a delta, not the full physical
coverage ledger. A validator must separately verify bounds, non-overlap, the
hashes, actual byte differences, and unchanged bytes outside listed windows.
Do not substitute it for the same-cartridge reconstruction manifest.

Runtime success is additional functional evidence only. Keep original acquisitions,
archival reconstruction and experimental images separately. Investigate both
media integrity and machine fidelity before changing emulator semantics.
