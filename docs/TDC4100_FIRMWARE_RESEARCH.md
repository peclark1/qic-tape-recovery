# TDC 4100 firmware research — revision 0801

Status: experimental, read-only firmware analysis; no firmware changes or RAM writes performed. Purpose: reduce unnecessary physical rereads and explore gentler tape transport for fragile QIC media. Findings apply to the tested TANDBERG TDC 4100 reporting SCSI-2 revision 0801, not every model or revision.

## Primary references

- [TDC 4100 Series Reference Manual, June 1991](https://www.bitsavers.org/pdf/tandbergData/TDC4100/6009-1_TDC-4100_Series_Reference_Manual_Jun1991.pdf), sections 3.6.4 and 7.3.
- [TDC 4100 SCSI-2 Interface Functional Specification, August 1991](https://ftpmirror.your.org/pub/misc/bitsavers/pdf/tandbergData/TDC4100/6047-1_TDC-4100_SCSI-2_Interface_Functional_Specification_Aug1991.pdf), section 15.3.
- [SLR (TDC 4000) SCSI-2 Functional Specifications, May 1997, publication 6047-6](https://bitsavers.trailing-edge.com/pdf/tandbergData/qic_tape/4000/423042_TDC_4000_Series_SCSI-2_Interface_Functional_Specifications_May97.pdf), sections 20 and 32. This edition explicitly covers firmware 8.06; the actual tested revision is 0801. Do not assume all commands or details are identical. PDF page image retrieval failed during the follow-up; the accessible text and hardware evidence are the basis here.

## Verified acquisition

Board photographs identified an AMD Am28F010 flash (128 KiB) and a Motorola MC68HC11F1 CPU. No removal of the chip was necessary. With the drive idle and empty, READ BUFFER (0x3c) mode 3 buffer 6 returned descriptor 00 02 00 04. Mode 2 returned 131076 bytes twice, identically. The first descriptor attempt reported Unit Attention after power-on; repeating it succeeded.

Full readback SHA-256: `10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a`. Last four bytes: 2f46b5fd. Treat as a firmware image with trailing checksum, not a validated restorable image. Keep original dumps and unit-specific data immutable and independently backed up. The original firmware specimen is intended for a separate archival directory, subject to redistribution rights; never commit unit-specific EEPROM or RAM dumps. The original binary has not yet been deposited.

Example read-only commands (verify device identity first; no tape, no active capture):

```sh
sudo sg_inq /dev/sg1
sudo sg_raw --readonly -r 4 /dev/sg1 3c 03 06 00 00 00 00 00 04 00
sudo sg_raw --readonly -r 131076 -o tdc4100-pass1.bin /dev/sg1 3c 02 06 00 00 00 02 00 04 00
sudo sg_raw --readonly -r 131076 -o tdc4100-pass2.bin /dev/sg1 3c 02 06 00 00 00 02 00 04 00
wc -c tdc4100-pass*.bin
sha256sum tdc4100-pass*.bin
cmp tdc4100-pass1.bin tdc4100-pass2.bin
```

All five additional descriptors and reads succeeded. READ BUFFER uses internal scratch space; do not run concurrently with tape acquisition.

| ID | Region | Size | Offset in combined dump |
|---|---|---:|---:|
| 01 | CPU diagnostic memory | 9784 | — |
| 02 | registers | 152 | 0x0000 |
| 03 | internal RAM | 928 | 0x0098 |
| 04 | EEPROM | 512 | 0x0438 |
| 05 | external RAM | 8192 | 0x0638 |
| 06 | microcode | 131076 | — |

Combined region boundaries independently matched the individual captures (139/152, 925/928, 512/512, 8138/8192 respectively); live registers and RAM may vary between commands. Mode Sense(6) all pages returned 100 bytes.

## Retry configuration and differential experiment

The 1991 specification defines read retry count range 1–24, default 24; write retry count range 1–16. The baseline page 01 has read retry count 24, write retry count 16. Page byte 3 is read retry; byte 8 is write retry.

With an empty drive, MODE SELECT(6), PF=1, SP=0, was used to set only page 01, retaining its other fields and buffered mode. No tape movement was requested. Counts 1, 2, 5, 10 and restored 24 were all verified by MODE SENSE. The 17 experiment files matched their SHA-256 manifest. All six captured EEPROM slices were identical; each changed mode response differed from baseline only at response offset 0x0f. The restored response was byte-identical to baseline.

Exactly three combined-dump offsets tracked the full sequence 24,1,2,5,10,24:

| Combined offset | External RAM relative offset | Inferred CPU address (base 0x2000) |
|---|---|---|
| 0x064b | 0x0013 | 0x2013 |
| 0x1090 | 0x0a58 | 0x2a58 |
| 0x1340 | 0x0d08 | 0x2d08 |

The saved mode-page copy remains at external RAM offset 0x093c (retry byte); EEPROM offset 0x016a holds the saved count. EEPROM base 0x0e00 is corroborated by firmware accesses. Do not label the other RAM copies definitively as command buffers without tracing their producers.

## Firmware cross-references

Offsets below are offsets in the flat captured image, not necessarily executable CPU addresses. Local opcode decoding is not a full control-flow disassembly.

- 0x0a9d7: loads page byte 3 indexed by X and stores it to $2013; loads page byte 8 and stores it to $2014; returns. This directly corroborates the inferred working read/write limits.
- 0x03ac8 and 0x134c8: load $0f6a and store to $2013; load $0f6f and store to $2014. This corroborates the EEPROM offsets and inferred base.
- 0x07bb0–0x07c1b: transfers between a group of working fields ($2002, $2013, $2014, etc.) and a saved RAM group ($29d5–$29da). The read retry byte is saved at $29d6 and restored from there. This suggests a temporary context save/restore mechanism; its callers and purpose are not established.
- 0x19b3d: CMPA $2013 followed by BEQ. The preceding load is from $38ca; branch semantics alone do not identify this counter or operation.
- 0x1a944: CMPA $2013 after LDAA $390c, followed by PULB, PULA and BCC. The fall-through increments $390c at 0x1a94b. The taken branch skips the increment and clears bit 0x20 of direct-page $72.
- 0x1ac3c: another comparison of $390c against $2013, followed by PULA and BCC. The fall-through stores D to $390d and increments $390c at 0x1ac45; the taken branch skips both and clears the same bit of $72.
- Candidate counter $390c is cleared at 0x1962f, 0x19729 and 0x1ac8f.

These are the only exact unprefixed extended CMPA $2013 byte-pattern hits in the 128 KiB image. An indexed or indirect reference could be missed. In the two unsigned comparisons, a counter equal to or greater than the limit takes BCC, so with limit zero even counter zero skips those increments. This is promising evidence against underflow at these specific sites, not proof that zero prevents all physical rereads. Earlier motion, alternate paths and $38ca equality remain unresolved; the MODE SELECT validator is now identified below. Do not patch on the basis of these findings alone.

## Firmware layout and integrity

Both 64 KiB halves begin with the same revision header (0801, 4200). There are 4200 identification strings at 0x03a00 and 0x13400. A common firmware family is plausible. Subsequent examination established a strongly corroborated mapping for two 48 KiB executable regions (not yet the physical bank-switch mechanism):

| Region | File offsets, inclusive | CPU addresses |
|---|---|---|
| A | 0x03a00–0x0f9ff | 0x4000–0xffff (file offset + 0x0600) |
| B | 0x13400–0x1f3ff | 0x4000–0xffff (file offset − 0x0f400) |

The matching 64-byte tables at 0x0f9c0 and 0x1f3c0 now map exactly to CPU $ffc0–$ffff, consistent with the HC11 vector table. Both end with reset vector $40fd. It resolves to file 0x03afd and 0x134fd, both beginning with LDS #$0363 and the same three JSR addresses ($417b, $4cdc, $41cc). Multiple other vector destinations resolve to plausible interrupt handlers including RTI. The common mapping also resolves the page-01 handler pointers below and the branches into the second-region recovery table. This supersedes the earlier tentative vector interpretation. The remainder of the image, selection mechanism, execution relationship between regions, and physical flash address layout are still unknown. The final file bytes are padding, not CPU reset vectors.

### Mode page 01 validation located

The page descriptor table at file 0x0afb6 (CPU $b5b6 in region A) begins with page code 01, length 0a, followed by pointers $2a55, $b54b, $2939, $0f67, $addd, $afc5, $0000 and $b15e. The current, saved and EEPROM page pointers $2a55, $2939, $0f67 agree with the diagnostic captures. The $addd and $afc5 pointers resolve to file 0x0a7dd and 0x0a9c5. The latter copies read and write retry limits to $2013 and $2014; the former validates the exact documented limits.

Local decode of the validator at $addd:

- Advance X by 3; load the read count; branch to invalid if zero (file 0x0a7e2), or if unsigned greater than 24.
- Advance X by 5 more (page byte 8); load the write count; reject zero (file 0x0a7ed), or unsigned greater than 16.
- Invalid return at file 0x0a7f3 sets carry; valid return at 0x0a7f8 clears carry. Both clear V and return. No writes to working retry variables occur in this validator.

This is corroborated by the page-01 pointer table, exact byte offsets and documented limits. It is now a concrete candidate for enabling zero read retries while retaining the upper limit and the separate write validation. Do not apply a patch until the full recovery behavior, integrity and restoration gates are met.

### Mapped recovery comparisons

Region B mapping gives CPU $a73d (file 0x19b3d, counter $38ca), $b544 (0x1a944, counter $390c) and $b83c (0x1ac3c, counter $390c). The equality branch at $a740 goes to $a792 when the limit is reached; the branch skips the subsequent increment of $38ca. Unlike the other two sites, it checks equality rather than >=; callers, counter initialization and whether a nonzero count can already exist must be resolved. The other branches go to $b550 and $b84a respectively, where they clear bit 0x20 at direct-page $72. This flag's meaning is not established; the snippets are not proof of zero physical rereads. A preceding JSR $7017 occurs before the $38ca comparison, so further control-flow work is required.

### Firmware/RAM overlap evidence

Using the separately captured baseline RAM buffers, a search for nontrivial 16-byte matches, extended in both directions, identified the following maximal matching spans:

| RAM buffer | Relative offset | Firmware offset | Length |
|---|---|---|---:|
| Internal | 0x028d | 0x016d5 | 64 |
| External | 0x171c | 0x16c7d | 94 |
| External | 0x199f | 0x1d167 | 39 |

The external addresses $371c and $399f are referenced by firmware instructions, supporting their runtime use. The internal matching span contains plausible HC11 instructions, including memory-mapped accesses to $8000 and $8001. It is evidence for a copied code/data span, not yet proof of an executable flash-programming routine or its internal RAM address. Investigate its origin and callers before generalizing.

### Documented WRITE BUFFER limitations and restoration risk

May 1997 specification sections 32.2, 32.4–32.8 restrict mode 2 WRITE BUFFER to ID 0 (tape data buffer). Diagnostic READ BUFFER IDs 1–5 do not have documented corresponding write operations. Mode 4 stages microcode only; mode 5 validates and saves to flash before it takes effect. It does not offer volatile execution. The manual warns that an interrupted or failed flash save can leave the drive inaccessible over SCSI. These details are documented for 8.06, not yet independently exercised on 0801. No diagnostic writes have been performed. A working drive and original readback alone are not an independent recovery plan.

The later manual also requires the update header Product ID to match standard INQUIRY. Our original readback contains ASCII 4200, whereas the actual drive reports TDC 4100. The older firmware's handling of this discrepancy is unknown; do not assume an otherwise identical image will be accepted for restoration.

The previously identified candidate CRC polynomial is 0x140a0445 (normal representation). For the complete first 131072 bytes, unreflected CRC with initial zero produces d7b6c966, initial ffffffff produces dde97ecb; reflected variants produce 6345a011 and d6a85a41 respectively (no final XOR). Neither these nor their complements or byte reversals match the stored value. Additional offline checks of augmented CRC (four appended zero bytes), swapped 16-bit byte order, reversed byte order, per-byte bit reversal, swapped 64 KiB halves, header-excluded data and each half separately also failed to match the stored checksum using the same polynomial, initial zero/all ones, both shift directions, and common output transforms. Standard CRC-32 of the full payload is b68fd6af; the byte sum is 00f12a13. No CRC variant is accepted based on this single specimen. CRC implementation/coverage remains open. This does not undermine the identical readbacks, but does prevent claiming a verified reinstallable image.

## Physical tape speed

The 1991 reference manual lists 96 IPS for QIC-24/120/150, 120 IPS for QIC-525, and 53.33 or 80 IPS for QIC-1000. Mode header byte 2 low nibble encodes the requested speed (0 no change, 1 low, 2 high). Baseline byte is 0x10; matching bytes occur at EEPROM offset 0x015d and external RAM offsets 0x092f and 0x0a4b. This does not prove physical speed changes for QIC-120. Capstan speed and read-channel clock must be compatible, and lower speed may reduce signal amplitude. A future physical comparison should use expendable write-protected media, controlled motion measurement, and the same density and error settings; never test first on irreplaceable cartridges.

## Next work and guardrails

1. Trace callers and control flow surrounding the three mapped comparison sites, counter reset sites and page-01 validator. Establish whether each path performs motion before checking its limit. Trace $72 bit 0x20 and $38ca.
2. The two executable windows are mapped; resolve lower sections, physical flash layout and selection mechanism. Determine CRC routine and coverage rather than guessing a replacement checksum.
3. Documented direct RAM writes and temporary microcode execution are unavailable in the 8.06 specification; investigate independent bootstrap/recovery options instead. No diagnostic writes, EEPROM writes or flash downloads are authorized by this research note.
4. Establish a recovery route independent of a functioning SCSI command dispatcher (hardware bootstrap or external flash programming), before any persistent change.
5. After these gates, consider a no-media, nonpersistent zero-limit experiment if a supported safe mechanism is established, followed by expendable write-protected test media. Verify actual motion and medium-error handling, not merely MODE SENSE acceptance. A zero limit must not alter normal reads, writes, error correction or positioning unexpectedly.
6. Only then investigate experimental speed control and read-channel timing.

The original firmware is a proposed separately attributed archival specimen; the repository does not claim a license to it. EEPROM, RAM dumps and tape contents remain excluded. No hardware test of zero retries or slower QIC-120 has yet occurred.

## Follow-up: bounded validator execution and recovery-path caveats

The [offline audit](../scripts/audit_tdc4100_0801.py) checks the exact 131076-byte specimen SHA-256, vector values, descriptor and comparison instruction anchors. It executes the original 30-byte validator through a deliberately bounded HC11 instruction interpreter. The hypothetical model leaves the first BEQ at file 0x0a7e2 untaken without altering the input bytes or writing an output image. All 65536 read/write byte combinations were checked in each model on the actual original specimen:

- Original: 384 accepted (read 1..24, write 1..16).
- Hypothetical: 400 accepted (read 0..24, write 1..16).
- All 131072 evaluations matched the expected ranges. The only change is acceptance of zero read retries for valid write counts. This is not full CPU emulation, a firmware patch, or validation of recovery behavior.

Run from the repository root: `python3 scripts/audit_tdc4100_0801.py /path/to/tdc4100-0801-pass1.bin`. It must refuse other revisions or modified images. The exact binary was rechecked against both original readbacks before this audit.

### Retry execution is not equivalent to the validator

Region B, CPU $a72b, calls $7017 before checking $f4 bit 0x20 at $a72e. If that bit is clear or the unsigned value at $38c3 exceeds $00d2, control skips the equality comparison at $a73d. Both skip paths go to $a742, not the exit at $a792. The later $38ca increment at $a755–$a75b is therefore not unconditionally prevented by a zero limit. The increment also depends on the result of a later calculation. This directly establishes a bypass of the comparison; it does not establish the conditions under which it executes on real read errors. The role of $7017 and the flags must be traced before changing the validator.

The $390c comparisons at $b544 and $b83c both clear $72 bit 0x20 on reaching the limit. In the first path control rejoins at $b553, bounds Y against $01a4 and continues with a nontrivial command preparation sequence. In the second, it rejoins at $b84d and branches on another flag/quantity. Neither is an immediate return. Region A sets $72 bit 0x20 at file offsets 0x0686f and 0x075a6; these sites are potential producers of the flag. The flag is not yet named. A host-selected zero count may therefore still permit transport positioning or other recovery operations.

### Future validation without conflating ECC and rereads

The May 1997 specification sections 7.5, 14.3.4 and 15.3.3 describe recoverable error reporting and separate log counters. LOG SENSE page 03 parameter 0001 counts blocks requiring at least one reread, not every individual retry. Parameter 0004 counts ECC correction events. Keep ECC enabled; disabling it can force more rereads. PER reports recovered errors but changes command status and can complicate capture software. Do not enable it for production archival reads without adapting the reader.

With no capture running, confirm device identity, then query supported log pages and page 03 (read-only, PPC=0, SP=0, current cumulative values):
```sh
sudo sg_inq /dev/sg1
sudo sg_raw --readonly -r 255 /dev/sg1 4d 00 40 00 00 00 00 00 ff 00
sudo sg_raw --readonly -r 255 /dev/sg1 4d 00 43 00 00 00 00 00 ff 00
```
These exact commands have not yet been exercised on revision 0801 in this experiment. Use before/after snapshots on expendable write-protected media, keeping ECC active and all other settings constant. Counter changes are useful corroboration, but zero delta cannot prove zero physical retries on failed blocks. Direct motion observations and capture error/status/residual comparisons remain necessary.

### Additional checksum eliminations

On the complete 128 KiB payload, additive sums of 16-bit words (big/little endian: 78fc9d1c/791e9ff7) and 32-bit words (83365678/0a67d209) do not match the trailing 2f46b5fd. These tests are negative evidence only; no firmware CRC or reinstall procedure is validated. The public manual's available text index did not expose section 32.7 during this follow-up; rendered pages could not be fetched. The previously noted candidate polynomial is not independently reconfirmed by that retrieval.

### Preservation

See [firmware specimen provenance](../firmware/tandberg/tdc4100/0801/README.md) and expected SHA256SUMS. The original capture is distinct from any future modified firmware. Neither the original nor any derivative is represented as open source or as a validated flash restoration image.
