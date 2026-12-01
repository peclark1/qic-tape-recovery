# TDC 4100 firmware research — revision 0801

## Consolidation status (2026-12-01)

The `scripts/audit_tdc4100_*.py` tools consume private files offline. They perform no SCSI I/O and publish no readback image. Run them with an ordinary, unoptimized Python interpreter so that every assertion in the historical research checks remains active.

The historical zero-retry MODE SELECT and scratch WRITE BUFFER probes change live drive state. They remain at their original research revision, outside the maintained acquisition and audit tools. Their empty-drive flag recorded the operator's assertion. Their in-process cleanup could verify only the sampled state and depended on a working host, process and responsive drive. Neither probe was run during consolidation.

Recorded firmware evidence includes the revision-scoped readback, startup checksum, controller loopback vectors and selected static control paths. Transfer CRC and rewriting safety remain undetermined. The November 30 mode-5 experiment timed out and the drive failed INQUIRY after power cycling. The actual flash contents and cause remain unknown. [External recovery case](TDC4100_EXTERNAL_FLASH_RECOVERY.md)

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

Region B, CPU $a72b, calls $7017 before checking $f4 bit 0x20 at $a72e. Correction from recalculating the relative branch targets against the exact image: BRCLR $f4,#$20,+8 at $a72e targets $a73a, the load immediately before the equality comparison, not $a742. If the bit is clear, the comparison is executed. Only if the bit is set AND the unsigned value at $38c3 exceeds $00d2 does the BHI at $a738 skip the comparison and target $a742. The later $38ca increment at $a755–$a75b additionally requires the post-call value at $38c3 to be <= $00d2. A zero limit cannot yet be assumed to prevent all motion, but the bypass is more constrained than originally reported. The increment also depends on the result of a later calculation. This directly establishes a bypass of the comparison; it does not establish the conditions under which it executes on real read errors. The role of $7017 and the flags must be traced before changing the validator.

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

## Follow-up: processor bootstrap, RAM-executed flash identification and lower code anchors

The original two READ BUFFER captures were reopened and compared byte for byte with the separately extracted 131076-byte specimen. The existing exact-image validator audit was rerun successfully (384/400 accepted combinations). No drive I/O or firmware changes occurred.

### Hardware recovery route

The June 1991 TDC 4100 reference manual, figure 4.3 and section 4.2.4, labels the J3 service connector BOOT, BRDIN, BRDOUT, RCLK, RDTST, TEST and GND among other signals. The serial lines are used by the TDT 4120 BIRD test system. The manual does not establish that BOOT invokes the CPU bootstrap ROM or specify the connection/voltage levels here. Some TEST strap combinations execute write/erase operations; never experiment with a cartridge loaded.

The [MC68HC11F1 technical data](https://www.nxp.com/docs/en/data-sheet/MC68HC11F1.pdf), sections 4.1 and 4.2, documents a 256-byte internal bootstrap ROM at $bf00–$bfff in special bootstrap mode (MODA=MODB=0 at reset) and serial loading of code into internal RAM. This is a plausible independent recovery path, conditional on board-level verification of BOOT, MODA/MODB, SCI RxD/TxD, GND and signal levels. No jumper settings or serial commands are proposed yet. First map continuity with power disconnected and confirm the actual connector orientation/board revision. Do not attach an RS-232 adapter to unverified logic-level signals. A minimal non-writing bootstrap test and independent flash readback should precede any erase or programming operation.

### Runtime processor map corroboration

Both reset paths call $417b, which begins at file 0x03b7b / 0x1357b with PSHA; LDAA #0; STAA $103d. INIT is at default $103d before remapping. The register snapshot has INIT=00 (offset 0x3d), CONFIG=0f (offset 0x3f). The HC11F1 data sheet specifies 1 KiB RAM and 96 registers, with registers taking priority when overlapped; this independently explains the exact 928-byte internal-RAM diagnostic length. Normal CPU registers are $0000–$005f and visible internal RAM $0060–$03ff. EEPROM base $0e00 is consistent with CONFIG and earlier cross-references. External RAM base $2000 is corroborated for normal execution. These are runtime addresses, not raw flash offsets.

Lower code anchors (not complete contiguous mappings):
- Region A $082c/$0833/$0854/$0857/$085a/$085d/$0868/$0873 are the eight big-endian pointers at file 0x00800; each resolves to plausible code at the identical file offset. $0a54 and $09e3 also resolve to plausible routines at identical offsets.
- Region A $125f/$12e6/$132f resolve to file 0x00c5f/0x00ce6/0x00d2f, each beginning with JSR $4c1e, LDAA immediate (22/23/24), JSR $4bca; these destinations appear together in the pointer table near 0x00b3a. $1c8b and $1cc0 resolve at 0x0168b and 0x016c0, corroborating the +0x600 mapping in this portion.
- Region B startup JSR $09a9 resolves at file 0x103a9 (offset −0xfa00), not at 0x109a9 or via the high-window mapping. $08cf similarly resolves at 0x102cf. The frequently called $1d22/$1d2a/$1d85/$1d99 resolve to plausible entries at 0x11122/0x1112a/0x11185/0x11199 (offset −0xf400). Exact region transitions and any overlay/RAM-loading relationship are not established. Do not assume a flat chip image or concatenate these spans into a programming image.

### The 85-byte RAM routine

At file 0x016c3 (CPU $1cc3), LDY #$0055; LDX #$1d2a is followed by a loop loading a byte at X, pushing it, decrementing X and Y, and branching back until Y is zero. TSX; CLI; JMP 0,X follows. This copies the inclusive file range 0x016d6–0x0172a (85 bytes) onto the internal stack and executes it. In the independent internal-RAM diagnostic, bytes 0x028e–0x02cc (CPU $02ee–$032c, 63 bytes) exactly match the initial 63 bytes of the copied code. One preceding matching byte explains the previously reported 64-byte span; the final 22 bytes differ in the captured live stack. This is direct evidence of RAM execution, not a claim that the complete routine is preserved live.

The copied code sets mask 0x40 in RAM shadow $28b2, writes it to external latch $043b, then selects one of two paths based on direct register $08 bit 0x20. Both paths issue 0x90 at $8000, read $8000/$8001 and issue 0x00 at $8000; one toggles the direct register bit around the access. It clears mask 0x40 in $28b2 and writes the shadow back to $043b before returning to CPU $1d2b. The [AMD Am28F010 data sheet](https://www.eliptor.pl/pub/pdf/Amd/Am28F010.pdf), command definitions, identifies 0x90 as autoselect and 0x00 as read-array mode; manufacturer and device IDs are read from addresses 0/1 (AMD 01/a7). Together with the physical Am28F010 chip photograph, this strongly identifies the routine as a flash identification helper rather than an erase/program routine. The actual latch wiring and VPP control remain unverified. A separate sequence at file 0x10857 calls $2326 and issues the same flash commands, testing manufacturer 0x1c; the identity of that alternative chip and execution mapping are not inferred. Region B also contains routines modifying $28b2 masks 0x80 and 0x20 and writing to $043b (0x18fbc/0x18fcf and 0x1900d/0x19020 vicinity). The normal diagnostic shadow byte was 0. These are hardware-control candidates, not established ROM bank-select bits.

### Recovery path refinement

At region B CPU $7017 (file 0x16417), JSR $748a is followed by BRSET $7a,#$08,-4, CLV, RTS. Thus this routine invokes $748a and polls a flag until clear. At $748a, the routine calls $74f9 with A=5, manipulates flags, installs addresses in $357d/$357b and calls $7279/$7390 before returning. We have not yet identified the operation being scheduled. The call before the $38ca retry-limit comparison is not a no-op; whether it moves tape remains open. This keeps the earlier zero-limit bypass finding a genuine blocker.

### Separate two firmware integrity checks

Section 10.2.1 of the June 1991 reference manual describes a power-up additive 32-bit flash checksum; the same manual's WRITE BUFFER description (chapter 9) separately specifies a 131076-byte download including four CRC bytes. Do not equate the two checks. The 1997 reference manual section 6.5.1.5 gives the previously investigated polynomial 0x140a0445 for *recorded tape blocks*. It is not sufficient evidence that the microcode transport checksum uses it. Neither checksum routine/coverage nor a raw physical-chip layout has been validated. Prior CRC searches are useful negative evidence, not proof of the transfer algorithm.

The 1997 reference manual section 2.3 also distinguishes CRC/reread recovery on QIC-24/120/150 from frame ECC in higher-density formats. Keep ECC settings unchanged, but do not imply that QIC-120 has the higher-density frame ECC capability.

Scanned PDF rendering of the 1997 SCSI specification failed; the manual text and independently checked firmware bytes underpin these findings. No public firmware binary has been deposited, no original diagnostic files were added, and no firmware write, bootstrap entry, or physical-speed test was performed.

## Follow-up: speed selection and candidate transport profiles

Both original offline audit scripts were rerun against the preserved image and baseline diagnostics; both passed. SHA-256 remains unchanged.

The August 1991 SCSI-2 specification §§15.3.1 and 16.3.1 defines MODE SELECT header byte 2 low nibble: 0 leaves speed unchanged, 1 selects low, 2 selects high. MODE SENSE may report zero for default/low and 2 for high. For QIC-24/120/150 the documented speed is 96 IPS; QIC-1000 is 53/80 IPS. A successful MODE SELECT with an empty drive does not establish a speed change on QIC-120. The PDF screenshot retrieval failed; the indexed section text was accessible. The August 1997 reference manual §3.6.8 describes a brushless capstan motor and crystal-controlled digital reference feeding an analog servo; the tachometer provides 48 transitions/revolution.

The following exact-image instruction sequences independently link the host selection to internal state:

| File offset | CPU mapping | Evidence |
|---|---|---|
| 0x03a95 | A $4095 | Read EEPROM $0f5d, mask low nibble, map zero to 1, store $201b |
| 0x13495 | B $4095 | Same startup logic |
| 0x0a8f4 | A $aef4 | Load header byte 2 indexed by X; mask 0x0f; skip store if zero; map 0x0f to 1; store $201b |
| 0x0b1f2 | A $b7f2 | Load $201b, map 1 to 0, clear low nibble of indexed byte 2 and merge selection |
| 0x184b5 | B $90b5 | Load $201b into B; A=7 unless bit 1 is clear, then A=4; store $288e; compare $201a; if different store $201a and clear bit 0x10 of direct-page $7d |

Exact bytes, in the order above:
- ce0f5dbd4d4025fb840f4d26028601b7201b
- ce0f5dbd09a925fb840f4d26028601b7201b
- a602840f2709810f26028601b7201b
- b6201b810126014f1d020faa02a702
- f6201b8607c50226028604b7288eb1201a2706b7201a157d1039

Baseline EEPROM offset 0x15d (CPU $0f5d) is 0x10; external RAM offsets 0x001b, 0x001a, 0x088e, 0x1587 contain 1, 4, 9, 0 respectively. Current/saved mode header bytes in RAM are both 0x10. Therefore $201b is strongly corroborated as the working speed request; the baseline's reported zero is not the internal value. The observed $288e=9 shows that it is not simply a permanent copy of $201a or a speed measured in IPS.

The $90b5 routine maps selections 1 and 2 to candidate profile selectors 4 and 7, respectively; these values are **not** measured speeds. Other Region B code uses $288e in format-dependent profile selection (file 0x1511b, 0x1517e, 0x15211, 0x157b6) and compares it with $3587 at 0x167ab, updating $3587 at 0x167ca. These are useful targets for tracing motor timing, read-clock configuration and operation-dependent overrides. Their physical meanings and the caller conditions of $90b5 remain unresolved. In particular, $201a and $288e must not be changed directly.

### Proposed next hardware experiment (empty drive, no firmware changes)

The next experiment is the speed-request analogue of the retry differential test: capture baseline MODE SENSE, combined CPU memory, and EEPROM; issue a header-only MODE SELECT(6), PF=1, SP=0, buffered mode preserved, no block descriptor and no pages, requesting speed 2; capture again; select speed 1 and capture; verify original EEPROM and mode settings. Do not send speed zero to restore a previous speed. If baseline is default/low, explicit low selects internal 1; confirm actual MODE SENSE and CPU memory. Do not proceed if the baseline is unexpected or the drive has a cartridge or active job. Power-cycle if a temporary configuration cannot be restored, after checking saved settings. Header-only acceptance on this exact revision is not yet tested. No tape movement is requested and no inference about actual QIC-120 motion is warranted. Compare CPU dump offset 0x0653 ($201b), 0x0652 ($201a), 0x0ec6 ($288e), and 0x1bbf ($3587), plus all other bytes with repeated captures to account for live-state noise. This test remains pending.

No new result on the firmware transfer checksum or physical bootstrap wiring. No firmware or raw diagnostic upload in this commit.

### Additional header-validator cross-reference

Region A file 0x0a59b (CPU $ab9b) checks the two leading header bytes, reserved bit 7 and buffered-mode field, followed by:
```asm
; file 0x0a5b9
LDAB  0,X
ANDB  #$0f
CMPB  #$02
BLS   accepted_speed
CMPB  #$0f
BNE   invalid
accepted_speed:
INX
LDAA  0,X
BEQ   accepted_descriptor_length
CMPA  #$08
BNE   invalid
```
Bytes at 0x0a5b9: e600c40fc1022304c10f261508a60027048108260b. This corroborates the host-side speed field and the block-descriptor-length zero path. The local validator explicitly permits 0x0f as an additional value, unlike the 1991 documented 0–2 range; the handler maps it to 1. It is not necessary to test that undocumented value, and this local branch alone does not prove end-to-end acceptance. The proposed hardware experiment uses only documented 1 and 2.

The header validator calls from the surrounding MODE SELECT path are corroborated by a JSR $ab91 at file 0x0a565 (entry begins with the parameter-length handling). No hardware acceptance test has been run yet.

## Follow-up: zero-retry priority and completed speed-request experiment

Primary goal: zero physical error-recovery rereads on normal READ commands, particularly for fragile QIC-120 cartridges. Speed research is secondary and deferred until this goal is demonstrated. Do not conflate error recovery with ordinary streaming backhitch, reference-track acquisition or tape positioning. Retain the initial read, partial returned data, residual and sense, and existing ECC behavior where applicable.

The new speed-experiment ZIP was read directly. All four CPU dumps are 9784 bytes and all MODE SENSE responses are 100 bytes. Baseline/high/high-repeat/restored values:

| Field | Baseline | High | High repeat | Restored |
|---|---:|---:|---:|---:|
| Reported speed | 0 | 2 | 2 | 0 |
| $201b | 1 | 2 | 2 | 1 |
| $201a | 4 | 4 | 4 | 4 |
| $288e | 9 | 9 | 9 | 9 |
| $3587 | 0 | 0 | 0 | 0 |

The only MODE SENSE change was byte 2 (0x10 to 0x12). All four EEPROM slices are identical. The restored MODE SENSE response matches baseline exactly. Across both high-speed samples, exactly two CPU dump offsets differ from both equal baseline/restored values: 0x0653 (1 to 2) and 0x1333 (0x10 to 0x12). No tape motion or actual speed change was tested. This supersedes the pending status of the earlier speed experiment; no more speed tests are requested now.

### Why one configured retry is not necessarily one physical reread

The August 1997 [reference manual](https://manualzz.com/doc/7797170/430508_tdc_4000_series_reference_manual_aug97.pdf), section 7.3.6, describes a cycle of two rereads each at centered and two quarter-track-offset head positions. It says that the cycle may be repeated according to the MODE SELECT count. This is evidence that a setting of one can entail multiple physical rereads, not a measured count on revision 0801. The 1991 and 1997 SCSI error-recovery page specifications separately document a minimum read retry count of one. Disabling ECC (DCR) is not a zero-retry control.

### Additional direct setter and callers

Exact-image scanning of unprefixed extended STAA $2013 reveals a separate leaf routine at file 0x07c3d (region A CPU $823d), bytes b7201339. It does not validate its input. Two exact JSR $823d occurrences:
- File 0x00e50: 2aa617bd823d (the relevant instruction starts at 0x00e51, LDAA $17,X; JSR $823d at 0x00e53). Before this, the surrounding routine accesses a parameter structure via LDX $2845 at 0x00dcc and checks several fields. The routine also overrides other drive configuration. It is a candidate test/diagnostic path; input provenance, command mapping, range checks upstream and cleanup remain to be determined.
- File 0x00edf: 8618bd823d (LDAA #24; JSR $823d at 0x00ee1), followed by other configuration calls. Do not assume the setter is publicly callable or that a temporary zero survives a return to ordinary READ.

Both sites are in the partially mapped lower region; call target is corroborated by the established high-window mapping. No diagnostic command will be sent based only on these snippets. Some diagnostic operations overwrite media.

### Corrected control-flow and remaining gates

Exact bytes at file 0x19b2b–0x19b5b:
`bd701713f42008fe38c38c00d22208b638cab120132750fc38c3bd9c3b29632000fc38c31a8300d22256f638ca5cf738ca`.
The three relative branch destinations are $a73a (BRCLR), $a742 (BHI), and $a792 (BEQ). The branch at $a753 goes to $a7ab when the post-call value at $38c3 exceeds 210. This corrects the earlier erroneous BRCLR target. The two unsigned $390c comparison sites still skip the increments at zero, but join subsequent code rather than immediately returning. No physical no-reread claim yet.

Next: trace the direct setter's callers and $2845 producer; identify the operation behind $7017/$748a and $9c3b; verify the actual zero MODE SELECT rejection on empty hardware if not already logged; establish an independent recovery path and the firmware integrity algorithm before persistent changes. Both offline audit programs passed again on the actual 0801 capture and original diagnostic ZIP. Exact image SHA-256 unchanged. No firmware image, EEPROM or RAM bytes deposited publicly; no new firmware or RAM writes performed.

## Follow-up: exact startup checksum solved; alternative retry setter dispatch

The original image was reopened and all existing offline audits rerun successfully. The checksum and dispatch findings below were independently tested using the new [offline startup checksum audit](../scripts/audit_tdc4100_checksum.py). No firmware derivative was written and no hardware commands were issued.

### Startup checksum (distinct from firmware-transfer CRC)

Both copies of CPU $4b2f (file offsets 0x0452f and 0x13f2f) contain the same routine. It initializes D and Y to zero, clears direct register $08 bit 0x20, adds each unsigned byte in $1004..$1fff and $4000..$ffff, sets bit 0x20 and adds $1000..$1fff and $4000..$ffff in the other bank, then clears bit 0x20 again. ADDB and ADCA propagate carry through D, with INY on overflow; Y:D holds the 32-bit sum. It compares Y and D with the two big-endian words at $1000 and $1002, returns carry clear for a match, carry set otherwise. The wrapper at file 0x044db (CPU $4adb, other copy 0x13edb) preserves the original bank selection and calls this check at 0x044e6 or 0x044f0 depending on bit 0x20; it collects the checksum words for diagnostic reporting. This corroborates the role of $08 bit 0x20 as a bank selection in this routine; exact electrical wiring and physical-chip layout remain unverified.

The following inclusive file ranges reconstruct the CPU windows:

| Bank | CPU addresses | File offsets | Byte count | Partial sum |
|---|---|---|---:|---|
| A (bit clear) | $1004–$1fff | 0x00a04–0x019ff | 4092 | 0x00058a54 |
| A | $4000–$ffff | 0x03a00–0x0f9ff | 49152 | 0x00484685 |
| B (bit set) | $1000–$1fff | 0x10400–0x113ff | 4096 | 0x00057a04 |
| B | $4000–$ffff | 0x13400–0x1f3ff | 49152 | 0x004b94ab |

Total: 106492 unsigned bytes, sum **0x009edf88**. Stored big-endian value at file 0x00a00–0x00a03 is exactly **0x009edf88**. This also independently corroborates the lower-window mappings (+0x600 for A; −0xf400 for B) across the whole $1000–$1fff interval, and confirms that the initial $1000 word pair is checksum data, not executable code. The earlier lower $0800–$0fff anchors are outside this checksum coverage. The duplicated startup checksum verification is now reproducible on the exact image; it supersedes earlier statements that the power-up algorithm is unknown. The trailing SCSI transfer CRC at 0x20000–0x20003 remains unresolved. Neither a flash restoration method nor a usable modified image has been validated.

The audit tests eight single-byte mutations in temporary in-memory copies (four included and four excluded positions) and confirms the expected linearity/exclusion of the derived formula. These are tests of the offline formula, not executions of the real drive or a full CPU emulator. Run from repository root: `python3 scripts/audit_tdc4100_checksum.py /path/to/tdc4100-0801.bin`. It refuses other image hashes and verifies exact opcode anchors.

### Direct setter is part of a wider test dispatcher

At file 0x00bb6 (CPU $11b6) the dispatcher loads X from $2845, reads byte 8, rejects values >=0x56, doubles the value and indexes a 16-bit pointer table at CPU $10f8 (file 0x00af8). The JSR 0,X at file 0x00bc6 invokes the selected routine. The exact table entries at 0x00b30 and 0x00b42 are $13ad and $14a3, corresponding to selector 0x1c and 0x25 respectively. These are internal dispatch selectors, NOT established SCSI opcodes or SEND DIAGNOSTIC page numbers.

- Selector 0x1c leads to file 0x00dad (CPU $13ad). It saves $2019 and $2062, calls several setup routines, checks several bytes of the parameter structure, and conditionally changes multiple working fields including $201b and $2019. At file 0x00e51 it loads parameter byte 0x17 and calls the direct setter $823d. Immediately afterward it tests parameter byte 0x14, selects carry state, calls $821e, $7fa7 and $176f, and continues further operations and cleanup. The direct setter is not an isolated public configuration endpoint.
- Selector 0x25 leads to file 0x00ea3 (CPU $14a3). At 0x00edf it loads 24 and calls $823d, then executes several additional calls. Other routines also call $14a3 directly (file 0x00a7b and 0x00ae3).
- The baseline diagnostic RAM pointer $2845 holds $0e91, within EEPROM. This does not prove the parameter structure always resides in EEPROM; another routine sets $2845 to $4ad3 (file 0x00a68). Host reachability and parameter provenance remain unresolved. No diagnostic command based on these selectors should be sent. The 1991 reference manual section 10.2 documents destructive write/erase and EEPROM test operations, which makes indiscriminate testing inappropriate.

This weakens the case for a safe direct-setter shortcut via the normal host interface. Further static work should establish the diagnostic caller and cleanup paths, but the primary zero-retry route remains the known MODE SELECT validator and verified recovery-path behavior. Continue resolving transfer CRC and independent restoration before flashing, and measure actual physical rereads on sacrificial write-protected media only after the safety gates. Speed work remains deferred. PDF screenshot retrieval failed again (cache miss); indexed manual text and original firmware evidence were used. No original firmware or diagnostic captures published.

## Follow-up: exact candidate bytes and stock-drive baseline

All three existing offline audits passed again on the original 0801 specimen and baseline diagnostics. The original SHA-256 is unchanged. Zero physical rereads remains the primary goal.

### Concrete validator candidate (offline only)

The new [candidate audit](../scripts/audit_tdc4100_zero_candidate.py) verifies the exact input SHA-256 and runs the existing bounded HC11 interpreter against an actual in-memory byte change, without using the earlier hypothetical branch-bypass switch. At file 0x0a7e2 (CPU $ade2 in bank A), change instruction 27 0f (BEQ +15) to 27 00 (BEQ +0). Taken and not-taken paths both continue at the next instruction; no instruction length, code placement, or subsequent range checks change. The only instruction byte changed is 0x0a7e3 from 0f to 00. Every one of the 65536 read/write input combinations was checked; 400 accepted, exactly read 0..24 and write 1..16, with no mismatches. The same interpreter in the prior audit accepted 384 combinations on the original.

The original startup sum 009edf88 minus 0x0f is 009edf79; recalculation of the in-memory candidate independently matched. The big-endian checksum word at 0x00a00 therefore changes only its last byte at 0x00a03, 88 to 79. Audit confirms exactly these two byte differences. The transfer trailer remains unchanged and unvalidated. This is NOT a loadable image or a complete physical recovery patch; no modified firmware was written to disk. Run the audit from repository root: `python3 scripts/audit_tdc4100_zero_candidate.py /path/to/original.bin`.

### Transfer CRC search

An additional offline sweep against the trailer 2f46b5fd found no matches among 23232 combinations. The eleven normal-representation polynomials were 04c11db7, 1edc6f41, 741b8cd7, 814141ab, 000000af, a833982b, 32583499, 8001801b, f4acfb13, 140a0445, 00210801. For each, tested normal and reflected shifts, initial 0/all ones, forward/adjacent-byte-swap/reverse order, optional four appended zero bytes, optional final complement, and identity/byte reversal/bit reversal/both on the output. Eleven coverage choices: full 128KiB, each half, skipping first 0x40 or 0x100 bytes, contiguous 0xa00..0xf9ff, first and second 48KiB executable regions, 0..0x1f3ff, concatenation of the four startup checksum windows both including and excluding the stored four-byte checksum. No candidate CRC is validated. The sweep is not exhaustive over arbitrary polynomials, seeds or coverage. The 1997 specification text available from the public index again truncated before §32.7, and PDF screenshot retrieval failed. The later SLR product-line specification uses a different six-byte ECC format, not evidence for this older specimen. The 1997 reference manual Appendix A lists E$FEP_CRC_FAIL (0x17) for data-buffer CRC failure and E$FEP_HEADER_FAIL (0x1a) for microcode header failure; these may guide future tracing but do not establish the CRC implementation. Do not use a save-mode WRITE BUFFER as a checksum oracle; a successful validation can initiate flash erase/program.

### Remaining retry path work

Exact pattern scan finds three extended CMPA $2013 sites and five extended STAA $2013 sites, already documented. Indexed/indirect or implicit accesses may be missed. In region B, file 0x1962c and 0x19726 clear both $38ca and $390c; the third reset at 0x1ac8f clears $390c alone. At 0x19b40, the equality path can still be bypassed as previously corrected, so an increment from zero under that condition is a risk for the subsequent equality test. The two $390c sites use unsigned >= and clear a flag rather than returning directly. The validator candidate has not been shown to eliminate physical retries. Do not patch the recovery branches without establishing the surrounding operations and error return behavior.

### Next hardware action: baseline zero MODE SELECT on original firmware

The [stock-drive zero probe](https://github.com/peclark1/qic-tape-recovery/blob/08504dd815d6b6d01c3284693245161db1ef9168/scripts/probe_tdc4100_zero.py) uses the same nonpersistent MODE SELECT mechanism as the successful 1/2/5/10 experiment. With no cartridge and no active capture, verifies TANDBERG TDC 4100 revision 0801 via INQUIRY, captures mode/CPU baseline, sends only page 01 with read count 0 and PF=1/SP=0, captures status/sense and immediate readback including $2013, restores original legal count in finally, verifies mode response, working value and EEPROM, and hashes binary files. No firmware, EEPROM save, tape READ, manufacturing diagnostic, or motion command is issued. The user must confirm an empty idle drive; the flag is an assertion, not hardware verification. Python compilation and the page parser on all six actual prior mode captures passed locally. No live hardware execution has occurred yet. It is expected to reject zero with invalid parameter sense, but actual behavior must be captured before any change. Keep returned archive private; it contains unit-specific diagnostic data. This provides a known-good stock reference for eventual comparisons. No further speed tests requested.

## Stock firmware zero-retry baseline — hardware confirmed

The physical TDC 4100 revision 0801 completed the empty-drive probe. The returned archive was independently read and all nine binary files verified against its SHA256SUMS manifest. The standard INQUIRY response identifies TANDBERG TDC 4100 0801.

- MODE SELECT(6) PF=1/SP=0 with zero read retries returned CHECK CONDITION; sg_raw exit status 19.
- Fixed-format current sense: Illegal Request, Invalid field in parameter list; sense-key-specific field pointer identifies data parameter byte 7.
- Exact parameter list (16 bytes): `00 00 10 00 01 0a 28 00 00 00 00 00 10 00 00 00`. Byte 7 is page 01 byte 3, the read retry count. The restore payload differs only at byte 7 (18 hex, decimal 24).
- Baseline, immediate post-rejection and restored MODE SENSE responses are byte-identical (100 bytes each). All three 9784-byte CPU snapshots have 24 at dump offsets 0x064b, 0x1090, and 0x1340. The EEPROM slices are identical across all three snapshots and match the previous EEPROM SHA-256 (6cc9596e80778d5c846838e32d9e86625a90a7c8126813cf4671e05fec547f1f).
- Restore MODE SELECT returned GOOD status. No tape READ, movement, flash or EEPROM-save command was issued.

This confirms the stock minimum-value restriction on actual hardware, including identification of the exact parameter byte. It corroborates but does not independently prove the specific validator instruction address. The archive is kept private; no live RAM or EEPROM contents are deposited. The earlier pending baseline-test milestone is complete.

### Further recovery-path evidence: signed offset calculation

Bank B CPU $a755 increments candidate counter $38ca, then branches according to direct-page $64 bit 0x01 and compares the count with 2. In the path at $a764 it initializes Y to $a7ae, adds the count in B using ABY, compares Y against $a7c2 and subtracts 20 from B to wrap if necessary. The alternate path at $a774 initializes Y to $a7c2, adds B, compares with $a7c8 and subtracts 6 to wrap. At $a784, LDAA 0,Y; JSR $79c8; LDAA $66; JSR $7a3e follows. Exact table bytes at file 0x19bae (CPU $a7ae) through 0x19bc7: `00 00 fc 04 fe 02 fa 06 f8 08 fd 03 ff 01 fb 05 f9 07 f7 09 00 00 fc fc 04 04`. Interpreted as signed bytes, the first table alternates positive and negative values with two initial zeros; the second contains 0,0,-4,-4,+4,+4.

The $79c8 routine uses the selected nonzero signed byte's magnitude, multiplies it by the unsigned byte at $371d (MUL), stores the 16-bit product at $371a, and negates the word if the original sign was negative. For zero, CLRB has already made D=0 and the BEQ at $79cc targets the STD $371a at $79e3: the routine explicitly stores zero. The nonnegative branch at $79db instead targets the register-restoration sequence at $79e6. $7a3e reads/adds $371a to another word and calls further routines, including $779f and $95d7. Exact bytes at file 0x16dc8 (CPU $79c8) are `37 36 5f 4d 27 15 36 2a 01 40 f6 37 1d 3d fd 37 1a 32 4d 2a 09 cc 00 00 b3 37 1a fd 37 1a 32 33 39`.

This is a plausible numerical head-offset sequence, consistent with the documented reread head repositioning, but the units and physical actuator routine are not established. Do not label the table entries quarter tracks or treat the table as a confirmed motion count. The zero-limit BEQ at $a740 skips the table-selection path under its normal condition. The earlier conditional bypass and preceding calls remain unresolved. The exact validator candidate and startup checksum audits were rerun successfully on the original 0801 specimen; no transfer CRC match or modified image is claimed. Speed research remains deferred.

## Follow-up: documented transfer polynomial and reconstructed READ BUFFER image

All four previously published audits were rerun locally against the exact original specimen (and the original diagnostics for the RAM audit); all passed. No drive commands were sent from this environment.

The complete indexed text of the [May 1997 SCSI-2 specification](https://bitsavers.trailing-edge.com/pdf/tandbergData/qic_tape/4000/423042_TDC_4000_Series_SCSI-2_Interface_Functional_Specifications_May97.pdf), printed page 32-6 (§32.7, PDF page index 293), was finally accessible. It explicitly defines the CRC over the complete 131072-byte header+data payload and gives the polynomial x^32+x^28+x^26+x^19+x^17+x^10+x^6+x^2+1 (normal 0x140a0445). This supersedes the previous qualification that the polynomial was only confirmed for tape blocks. The CRC initial register state and output convention are not specified in that section. It describes version 8.06, not necessarily every detail of 0801. Screenshot retrieval failed (cache miss). Section 20.4.7 confirms the use of the data buffer to assemble the returned microcode.

### Exact readback dispatch

At file 0x0bff3 (bank A CPU $c5f3), seven 7-byte descriptor entries contain the buffer ID, big-endian handler address and 32-bit capacity:

| ID | Handler | Capacity |
|---|---|---:|
| 0 | $c796 | 262144 |
| 1 | $c7ac | 9784 |
| 2 | $c7ac | 152 |
| 3 | $c7ac | 928 |
| 4 | $c7ac | 512 |
| 5 | $c7ac | 8192 |
| 6 | $c7d7 | 131076 |

The $c7d7 handler bounds the requested offset and calls $8dd9, then LDX #0; JSR $4c39 at file 0x0c1f2. Afterward it prepares the requested transfer. $4c39 (file 0x04639) clears $08 bit 0x20 and loops twice, filling with FF and copying CPU windows $0800 (0x600 bytes), $1000 (0x1000 bytes), $4000 (0xc000 bytes) into the data buffer; it sets the bank bit between iterations. At the end it clears the bank bit, restores X and calls $4f02 at file 0x046b3. The $4f02 trampoline (file 0x04902) loads X with $f050 and jumps to $4cf0, the cross-bank call mechanism. This is a reconstruction routine, not a straight linear chip read.

The bank B $f050 routine at file 0x1e450 has two loops: Y begins at $2000, B counts four bytes with X advanced by $0200, then 45 bytes with original X and X+$0100. It calls $488d to fetch a byte and $5082 to send it through a data-buffer controller access. $488d (file 0x13c8d) saves and restores direct register $5d, temporarily clears bit 0x08, reads the byte at Y, and returns it in A. The MC68HC11F1 data sheet §4.5 identifies $5d after remapping as CSCTL; bit 3 GCSPR changes priority between program and general-purpose chip selects. Thus the routine deliberately fetches the header/trailer from an overlapping memory selection, not the normal working RAM seen in buffer 05. The actual physical source is not established. $5082 (file 0x14482) calls $48a8, then stores A at $0418 and calls $48f7 and $48ee. $48a8 writes X to $0428 and B to $042a. The X:B addressing and loop lengths strongly support the interpretation that four bytes are copied to buffer offset 0x20000 and 45 duplicated header bytes to offsets 0 and 0x10000. There is no demonstrated CRC calculation in this copy path.

The captured payload tail 0x1f400..0x1ffff is exactly 3072 ASCII spaces. The high-window copies end at 0x1f400 exclusive in bank B. The observed copy/fill path does not obviously initialize that final padding, suggesting a possible stale scratch-buffer area; this is a hypothesis, not a measured fact. Testing alternative substitutions (tail FF or zero; gaps zero or spaces; both header regions all FF or zero; unchanged choices included) under normal/reflected polynomial, zero/all-ones seed and common output transforms did not reproduce 2f46b5fd. This does not establish the original padding or CRC seed. The stored trailer may be copied from metadata for a different original byte representation.

### Guarded hardware discriminator

New [probe_tdc4100_readback_padding.py](https://github.com/peclark1/qic-tape-recovery/blob/08504dd815d6b6d01c3284693245161db1ef9168/scripts/probe_tdc4100_readback_padding.py) uses an empty idle revision-0801 drive only. It reads buffer 6 and checks the corresponding two ranges in volatile buffer 0. It writes 16 distinctive bytes at buffer 0 offset 0x1f400 and 4 at 0x20000, verifying each through READ BUFFER ID0, then reads buffer 6 again and reports whether each marker survives. It restores and verifies the two original scratch slices in a finally block. **Only WRITE BUFFER mode 2 ID 0 is allowed**, never mode 4 or 5, no tape commands, no settings changes. The script intentionally alters volatile data-buffer contents, which is why no tape or active job is allowed. Section 32.4 documents mode 2 as data-buffer writes; the original firmware's write handler also recognizes mode 2 ($c284 onwards). Hardware acceptance has not yet been tested. If either marker cannot be verified or baseline ID0 does not match ID6, stop and preserve logs. Do not use the probe during archival reads. Python compilation, exact CDB tests and a simulated sg_raw test (padding survives, trailer restored, cleanup verified) passed locally. Simulation is not hardware validation.

Interpretation: a surviving padding marker with original trailer restored would directly demonstrate that exported padding is not reconstructed and trailer is independently copied. If both markers disappear, the proposed padding hypothesis is weakened. If trailer marker survives, the readback does not necessarily retrieve an authentic trailer. Compare all bytes, not just those markers. No flash-save command should be used to test CRC acceptance. The original firmware specimen remains immutable.

### Recovery limit exit refinement

At bank B $a792 (file 0x19b92), exact bytes `12 f4 20 07 b7 38 be 86 0b 20 0b bd b8 be ce b6 d6 ff 38 bc 86 0c 0d 20 01 0c 0a 39` show two paths from the retry-limit equality branch: if $f4 bit 0x20 is clear, store A to $38be and return A=0x0b; if set, call $b8be, store $b6d6 to $38bc and return A=0x0c. Both go through SEC at $a7a8, CLV and RTS. The alternate $a7ab exit clears carry. These are internal status codes; their host sense translation is still unresolved. This confirms the normal equality-limit path is a distinct exit with carry set, rather than only skipping an increment. It does not prove that earlier calls are motion-free, or establish the safety of forcing that exit in the special bypass path. No change to recovery logic or firmware was produced. Speed work remains deferred.

## Readback padding experiment — hardware confirmed

The physical 0801 drive completed the volatile ID0 buffer probe. All 15 binary files match SHA256SUMS; all 15 command logs report SCSI GOOD. The baseline firmware is byte-identical to the archived 131076-byte specimen (SHA-256 10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a).

| Offset | Before | Marker verified in ID0 | Subsequent ID6 and ID0 |
|---|---|---|---|
| 0x1f400 | 16 bytes of 20 hex | a55a123456789abcdef0112233445566 | a55a123456789abcdef0112233445566 |
| 0x20000 | 2f46b5fd | fedcba98 | 2f46b5fd |

Full comparison: precisely offsets 0x1f400–0x1f40f differ; all other bytes are identical. Modified readback SHA-256 f6fef8e10cd6470994a92cbae9f925ed1f0760ed521ca0487bc91e5275d7c95f. Both original scratch slices were written back and verified via ID0. No flash, saved settings, or tape motion commands were sent. This confirms the tested 16 padding bytes are inherited from the volatile data buffer, and that the original trailer is restored independently rather than recalculated over the returned payload. The entire 3072-byte tail at 0x1f400–0x1ffff is suspected to be unpopulated by the construction routine; only the first 16 bytes have been experimentally tested. The original vendor distribution's actual padding remains unknown.

The archived binary is a verified SCSI readback specimen, not a verified vendor download or direct physical flash image. Its whole-file digest remains a useful identifier for that particular capture, not a universal signature for all 0801 readbacks. For comparison only, the SHA-256 of the observed unchanged prefix [0,0x1f400) is a4c5741a381007c5146f4519c79e7c90471a0a9d4c5ca85726964f4e2aae4e8a; the prefix concatenated with the four-byte trailer hashes to ee906b0f412487377e0d7be03de819d0bc8b7d9cb711bc400a25c94d74fdfb15. These are comparison fingerprints, not validated normalization rules for other drives. Keep the original file immutable; do not silently normalize padding.

### Expanded tail CRC search

Using polynomial 0x140a0445, tested every uniform tail fill byte (0–255) over the complete 3072-byte candidate tail, with the second 45-byte header either unchanged, FF or zero. For each, tested both bit-shift directions, initial zero/all ones, optional four appended zero bytes, optional final complement, byte order reversal and full output bit reversal. 49,152 parameter combinations; no match to 2f46b5fd. This is negative evidence only, not exhaustive over possible original padding or conventions. No firmware derivative was written. Startup sum and exact validator candidate audits passed again using the original specimen. A literal byte scan for the polynomial in normal/reflected form and both byte orders found no hits; this does not rule out split constants, lookup tables, or hardware CRC generation.

A preliminary public search for a vendor 0801/8.01 or 8.06 image found manual archives and references to the older TDKit/FlashIt utilities but no verified original firmware package. A genuine matching distribution file would be preferable to guessing unused bytes. Next static target: the WRITE BUFFER mode-4/5 validation and data-buffer/EDC controller path (no hardware save command). An independent restoration route and physical zero-reread behavior are still prerequisites to deployment. No additional hardware action is required from this result. Speed work remains deferred. Original firmware public deposition remains pending.

## Follow-up: WRITE BUFFER save dispatch and hardware CRC verifier

The preserved 0801 image was reopened. All four preceding offline audits (original validator, RAM/flash, startup checksum, exact candidate validator) passed again against the original image and diagnostics. The new [transfer-path audit](../scripts/audit_tdc4100_transfer_path.py) was run locally and passed against the same image. It checks instruction anchors and calculated relative branch targets; it does not emulate the controller or issue SCSI commands.

### Save path versus staging

Bank A WRITE BUFFER handler begins at CPU $c1dd (file 0x0bbdd); mode validator $c284 (0x0bc84) distinguishes 0, 2, 4, 5. At $c243 it reads the mode again, branches to $c250 for mode 0, to $c258 for mode 5, and otherwise branches to cleanup $c25f. The zero-length handling at $c1f1 also selects the save call only for mode 5. $c258 calls $c4d9. The observed mode 4 staging route bypasses the header/CRC verification in $c4d9; no successful mode 4 response can be interpreted as proving a firmware image's CRC is valid.

### Correct cross-bank calls

| CPU (bank A) | File offset | Bank B target | File offset |
|---|---|---|---|
| $531c | 0x04d1c | $156e (header validator) | 0x1096e |
| $530d | 0x04d0d | $163a (hardware CRC verifier) | 0x10a3a |
| $52d1 | 0x04cd1 | $f001 (subsequent update path) | 0x1e401 |

The stubs are 15 bytes each and jump to the common cross-bank helper $4cf0. At $c4d9 the save handler calls $531c first; BVS at $c4e1 branches to $c527 on header failure. After additional state checks it calls $530d at $c4f6; BVS at $c4f9 branches to $c524 on CRC failure. On success, subsequent calls include $52d1 at $c51f and an infinite branch after it; do not exercise mode 5 as a CRC oracle. The separate caller at file 0x07b65 also calls header then CRC verifier with X=$0038 and leads to $52d1. Neither call site establishes a safe host-accessible CRC-only endpoint.

The header verifier $156e calls a helper with B=0x24; then checks zero bytes at header offsets 4..7 and 0x10..0x17, compares offset 0x20 against bank B memory $4033 (both are 0x3d in the original specimen), and continues with additional header checks. This is not a complete decode of the header validation, and does not establish acceptance of the captured 4200 identification on a 4100 drive.

### CRC calculation and comparison

Bank B $163a saves processor state and controller register values ($0412, $0413, $041f, $041a), writes 0x58 to $0413, configures registers addressed via Y=$0410 and Y=$0417, sets $0420, sets B=0x80, writes 0x1d to $0411 and initiates a loop polling controller status, advancing X by two each iteration. The exact DMA address units and register semantics are not yet fully decoded. At $16bb it reserves a four-byte stack window; $16c2 tests $0414 mask 0x80 and the loop at $16c6 shifts the previous window left by one byte and appends another byte read from $0411. Thus the result is collected from a byte stream at $0411, not from four consecutive memory-mapped result registers.

At $16da it loads the saved original X, adds 0x0200, transfers D to X and clears B; four calls to $195c read successive trailer bytes, with direct comparisons against result bytes 0..3 in the stack window. $195c writes X to $0428 and B to $042a, reads $0417, waits on $041e mask 1, reads $0417 again, increments B, and increments X on B overflow. This corroborates byte-addressing as X:B in this helper (for the standard save call starting X=0, trailer offset 0x20000). The CRC comparison uses the controller's output byte order unchanged.

On mismatch, branches at $16e8/$16f0/$16f8 all reach $1702; the final equality branch at $1700 reaches $1717 on success. At $1702 the routine sets mask 2 in the saved CCR (V), places 0x7d in the saved A, and copies the four computed bytes into the saved Y:X values (high 16 in Y, low 16 in X). This establishes a potential internal diagnostic result, not a public SCSI result. The save handler branches to $c524 on V set, explicitly clears X and Y before the host error handler, and returns A=0x28 on that path. Thus the ordinary error response is not demonstrated to expose the computed CRC. No intentional failed-save experiment is proposed.

These instructions strongly support hardware-assisted transfer CRC processing. The June 1991 [reference manual](https://www.bitsavers.org/pdf/tandbergData/TDC4100/6009-1_TDC-4100_Series_Reference_Manual_Jun1991.pdf) §2.4 identifies a custom buffer/DMA/ECC controller in the original drive; the 1997 [reference manual](https://manualzz.com/doc/7797170/430508_tdc_4000_series_reference_manual_aug97.pdf) §2.4 and §10.2 likewise describe the EDC controller and buffer tests. Exact ASIC register semantics for revision 0801, CRC seed, clock/bit order and final transformation remain unknown. The 1991 PDF screenshot failed to retrieve; indexed text and exact firmware bytes were available.

Next priority: trace controller power-up tests and known data/check patterns to establish a reproducible hardware CRC reference without entering the save path. In parallel, map an independent processor bootstrap/recovery route and continue tracing physical rereads. The mode-4 staging path is not a CRC oracle and mode 5 is not safe to use as one. The original specimen remains unchanged, public binary deposition pending, and speed research deferred. No hardware operations or firmware derivative were produced in this follow-up.

## TDkit Drive Emulation Tool package (2008) — archival lead

A user-supplied ZIP, `tdkit_drive_emulation_tool-setup.zip`, was examined without executing any Windows program. ZIP SHA-256: ab377e7487e31cec18b0db9d41b7fcbb1121ce25559b0b9f584736b2c60f97c2. Its sole member is `TDkit Drive Emulation Tool-Setup.exe` (10,513,583 bytes; ZIP member timestamp 2008-09-04 04:32; SHA-256 af0d3b2bebc5829df075a40c50c5a0a0242b147a75040d0a43c98541fcf724b8). Inno Setup 5.2.3 metadata and LZMA payloads were unpacked statically. The installer and executable have no PE certificate-table entry, so historical origin is supported by internal evidence, not authenticated by a digital signature. No malware-cleanliness claim is made.

- `TDkit.exe`: 7,165,440 bytes, SHA-256 91aae842e91934e9c8f627d9b32ebc7d2d6606ccc6354da48de3beb0fee243e2. Embedded version string at file offset 0xc3444 is `4.7a TE040208/TE200608/`. Executable strings include QIC120/QIC150/QIC525/QIC1000, Read Retry setting, ReadBuffer command, Flash image CRC error, and other legacy-device references. No exact ASCII or UTF-16LE string TDC 4100, TDC4100, TDC 4200 or TDC4200 was found. These string observations do not establish the actual device dispatch or CRC implementation. The documented polynomial 0x140a0445, reflected representation 0xa2205028 and initial eight entries of their normal/reflected CRC lookup tables were not found as literal 32-bit values/sequences in either byte order. That is negative evidence only.
- Bundled 12-page User's Guide, publication 43 33 28-06 (PDF creation date 2008-08-12), SHA-256 fcce41d0056ced4fc60b4c8adc4b8f79bfd2596d3014cf7a4d01312704c5179f. Page 3 lists TDC 3500/3700, SLR2/3/4/4DC/5, later SLR and LTO drives. TDC 4100 is not explicitly listed. Page 3 was rendered and visually inspected. The guide documents an ASCII memory dump over SCSI, history log, transient RAM configuration versus EEPROM Save, firmware update, and SCSI buffer connection test. Its tape I/O and device self-tests can overwrite media. ReadMe.txt (2008-07-17) also reports potential blue screens with SCSI/SAS RAID systems.
- Installer metadata identifies ten firmware files, two emulation stages for each of LTO-2 HH SCSI, LTO-3 HH SCSI/SAS, and LTO-4 HH SCSI/SAS. All extracted firmware payload sizes are 842872–1390432 bytes. None is a 131076-byte 0801/4100 distribution image. Do not send any of these LTO files to the TDC 4100.
- EULA section 2 permits exact unmodified redistribution of TDkit with its EULA under stated conditions. Section 3 restricts reverse engineering except where expressly allowed by applicable law. This is not an open-source license or evidence that a separately recovered TDC 4100 ROM may be redistributed. No installer, firmware package, or extracted executable was published in this commit.

External archival leads: the [August 1997 Tandberg reference manual](https://manualzz.com/doc/7797170/430508_tdc_4000_series_reference_manual_aug97.pdf) identifies SLR3 as TDC 4120, SLR4 as TDC 4220/4222. The [May 1997 SCSI-2 specification](https://bitsavers.trailing-edge.com/pdf/tandbergData/qic_tape/4000/423042_TDC_4000_Series_SCSI-2_Interface_Functional_Specifications_May97.pdf) lists TDC 4100 and TDC 4200 among INQUIRY identifiers, so investigate SLR3 as a related family without assuming interchangeable firmware. [Tandberg's SLR installation guide](https://m.media-amazon.com/images/I/A17X7qT09zL.pdf) describes the older FlashIt utility, including DOS and Windows releases. An [archival third-party listing for SLR3 TDkit 4.0](https://drivers.softpedia.com/get/Other-DRIVERS-TOOLS/Others/Tandberg-Data-SLR3-tdkit-40-Utility.shtml) was located but not downloaded or authenticated. Prefer a genuine original SLR3/TDC 4100 distribution image or period utility disk for further CRC comparison. No working zero-retry mechanism, transfer CRC or emergency restore capability was established by this package. Zero physical rereads remain the primary goal.

## TDTool Linux x86 (2010) — evaluated, no TDC 4100 support

User-supplied `tdtoollinux86.tar.gz` (2,533,812 bytes, SHA-256 4ac789d07f95561f7274b0d6ca2e9e19539c9de692b51fdf57da7f7dec06ff18) contains TDTool.jar, readme.txt, tdtool.sh, and lib/libScsiCommJni.so. The README's latest version entry is 1.10 (2010-06-28); JAR and README tar timestamps are July 15, 2010. It documents DAT72/160/320 and LTO-2 through LTO-5 models. No firmware payload is included. Static inspection only; no vendor program or native library was executed.

JAR SHA-256 36db7206792c903b3316abe3a517e411fa2ccfe8dd69b047547855e955745585; native library SHA-256 40f9c2b721f343de8f3b4b4e7f88ee38f100ed85d43b136f492df2b8603ab81a. The library is a 32-bit i386 ELF JNI shared object, not stripped, importing ioctl. A 64-bit JVM cannot directly load it.

Using javap -p -c on the Tandberg classes, TDTool.create_devObj explicitly rejects VXA and instantiates only TapeLTOIBM (IBM/ULTRIUM), TapeLTOHP (HP/ULTRIUM or TANDBERG/LTO), or TapeDAT (HP/C7438A or DAT). For the observed TANDBERG/TDC 4100 inquiry the method returns null. No SLR or QIC handler exists among the packaged device classes. DevGen.validate_fwfile checks existence/readability, not CRC. The three download_firmware implementations read the selected file using 32768-byte buffers and pass the bytes to scsi_writebuf without calculating a firmware CRC in those methods: HP LTO stages mode 4 followed by zero-length mode 5, IBM LTO sends the last chunk in mode 5 with accumulated offsets, and DAT uses mode 4/5 with offset zero. These are observations about later drives, not instructions for the 4100. No host CRC reference vector, original 0801 distribution image, or zero-retry workaround was found. Do not attempt to bypass device selection or apply these later-drive update routines to the 4100. The earlier TDkit, DOS FlashIt, and period SLR3/TDC 4100 firmware packages remain higher-priority archival leads.

## Controller self-test CRC vectors — all four reproduced

After the vendor-utility search yielded no suitable distribution image, investigation returned to the original firmware. All five existing offline audits passed again; original SHA-256 remains 10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a.

The 1991 TDC 4100 Reference Manual §10.2.1 and 1997 SLR reference manual §§6.5.1.5, 6.5.2.5 and 10.2.1 describe the digital loopback drive-controller test and MSB-first tape CRC generation with an all-ones initial state. The 1997 manual gives polynomials 0x140a0445 (32-bit) and 0x1021 (16-bit). PDF page screenshot retrieval failed; indexed text was available.

Bank B contains three identical 20-byte test tables at file 0x1c2bd, 0x1c35f and 0x1c471 (CPU $cebd, $cf5f, $d071). A 16-byte table at 0x1c3ea (CPU $cfea) contains the corresponding 16-bit patterns:

```text
32-bit:
00 55 11 22 44 88 f0 5d 19 24
00 aa 11 22 44 88 a1 81 02 4f
16-bit:
00 55 11 22 44 88 10 bc
00 aa 11 22 44 88 0c 8b
```

Cross-reference anchors at file 0x1c2f5, 0x1c397, 0x1c4a9 load the respective 32-bit tables and call $d0fc; 0x1c41e loads the 16-bit table and calls $d1ff. Both routines load table byte 1, call the setup helper $d83f (with Y=4 or Y=2), issue command 0x1d to register $0411, then write table byte 0 to $0411 three times. After toggling a control bit and a delay, they write bytes 2 through 5 to $0411. Exact repeated write sequences begin at file 0x1c550 and 0x1c64f. The receive paths at $d1a0 and $d29f compare the returned byte stream against the test table, including the data/control bytes and CRC; the former compares eight bytes after a matching fill byte, the latter six. The complete DMA register semantics are still not decoded.

Initially, the XOR of the two expected 32-bit CRCs (0x51dc1b6b) matched the XOR of normal-polynomial results for a 1024-byte repeated fill followed by four identical control bytes, but the absolute CRCs did not match. The analogous 16-bit XOR (0x1c37) matched 512-byte fills and four common bytes. Reversing the polynomial recurrence from the four expected CRC values implied starting states 0x9d3344ad and 0xcc9c respectively, which independently equal the all-ones state after 24 zero bits. This is corroborated by the three explicit zero-byte writes.

The following model reproduces all four values exactly:

- CRC input: three zero bytes, 512 or 1024 bytes of the selected fill (0x55 or 0xaa), then 11 22 44 88.
- Direct MSB-first CRC (unreflected input/output), initial register all ones, no final XOR, no appended augmentation bytes.
- 16-bit polynomial 0x1021: 55 -> 10bc, aa -> 0c8b.
- 32-bit polynomial 0x140a0445: 55 -> f05d1924, aa -> a181024f.

New [offline controller CRC audit](../scripts/audit_tdc4100_controller_crc.py) verifies the exact image hash, tables, call anchors and three-byte-write sequences, and reproduces all four vectors. Local execution and Python compilation passed. Run from repository root: `python3 scripts/audit_tdc4100_controller_crc.py /path/to/tdc4100-0801.bin`.

### Transfer CRC is a separate validation gate

The transfer verifier at bank B $163a also sends command 0x1d to $0411, but does not contain the same three explicit zero-byte writes. It has different hardware setup and DMA processing. The self-test results validate a controller loopback CRC model, not the transfer initialization/coverage convention. On the complete captured 128 KiB payload, that polynomial with all-ones initialization gives 0xdde97ecb without the prefix and 0x29453466 with three leading zero bytes; neither equals the retained trailer 0x2f46b5fd. An additional search of all 256 uniform final-3072-byte fills, three second-header alternatives (original, FF, zero), and 0..8 zero prefix bytes found no match for either the direct result or its complement. The previously measured volatile padding discrepancy remains relevant. Do not infer a valid transfer CRC from these test vectors alone. No flash or hardware commands issued; no firmware derivative generated.

Next: compare register initialization and DMA framing at $163a versus $d0fc/$d1ff, identify the actual data-buffer stream fed into the controller, and establish independent hardware recovery before any save-mode firmware experiment. Zero physical rereads remains primary; physical-speed research stays deferred.

## Transfer DMA addressing and conditional CRC delta

The original firmware was reopened and its SHA-256 rechecked. The controller loopback, transfer-path and exact validator candidate audits were rerun and passed.

At file 0x10a43 (bank B CPU $1643), XGDX; ANDA #1; ANDB #$fc; XGDX aligns the starting coordinate. At file 0x10a74 (CPU $1674), XGDX; LSRD; XGDX; SEI; STX $0420 converts that coordinate by dividing it by two before programming the DMA register. The exact sequence XGDX; LSRD; XGDX; STX $0420 also occurs at 0x10fcf and 0x11138. The transfer loop at 0x10a8f loads B=0x80 and writes command 0x1d to $0411; it starts the controller, delays, decrements B, waits for $041d mask 1, advances X by two, and restarts the controller until the 128 operations finish. The prior X:B byte access helper $195c treats X as the upper 16 bits and B as the low eight bits of the byte coordinate. Taken together, the division by two supports 512-byte DMA address units and a 1024-byte advance per operation, spanning the 128 KiB transfer payload. This interpretation is consistent with the manufacturer specification; actual DMA byte order and control-register semantics are not independently measured. Unlike the two loopback tests, the transfer path has no explicit three-zero-byte or four-control-byte writes. It sets $0413 to 0x58 and restores the saved register values after processing. The setup differs from the self-test and the transfer initialization cannot be assumed identical.

A further exact JSR $163a occurs at file 0x14ee3 (CPU $5ae3). Starting X=0, this call checks V with BVS $5afa, and on the non-error path calls $098e with X=$0ffb, A=$f7, then calls $f001 with X=0, B=3. Thus it also enters the previously identified update path, not an isolated safe host CRC endpoint. Host reachability and the $098e side effects are not established. No new diagnostic selector or save-mode command is proposed.

### CRC difference, not a loadable-image CRC

New [CRC delta audit](../scripts/audit_tdc4100_crc_delta.py) verifies the above opcode anchors and computes the conditional CRC change for the two previously tested zero-validator candidate bytes. For the direct MSB-first polynomial 0x140a0445 over the full 131072-byte payload, CRC linearity means that the XOR of two CRCs for equal-length payloads differing only in those bytes is the zero-seeded CRC of their XOR mask, regardless of a common initial state or common final XOR. The individual contributions are:

| Offset | Original | Candidate | CRC XOR contribution |
|---|---|---|---|
| 0x00a03 | 88 | 79 | d75b072b |
| 0x0a7e3 | 0f | 00 | 989d29d6 |

Combined delta 0x4fc62efd. Independent full-payload tests with initial 0, ffffffff, and 9d3344ad each produce that difference (original/candidate CRC pairs d7b6c966/9870e79b, dde97ecb/922f5036, and 29453466/66831a9b). If the original distribution payload were available and the transfer convention were exactly this model, its original trailer 2f46b5fd XOR delta would be 60809b00. This is a conditional mathematical result, NOT a validated candidate transfer checksum for the captured readback. The observed stale padding means the original distribution and reconstructed payload may differ. It does not recover those bytes or verify the transfer's input/output ordering. No firmware derivative was emitted. Local audit execution passed after correcting two initial opcode anchor offsets by one byte; the committed script contains the corrected offsets.

Next priority is a genuinely independent restoration path and a safe way to obtain actual transfer-controller reference results without programming flash. A direct physical flash dump would establish physical storage provenance but would not necessarily reconstruct every original distribution padding byte. Remaining physical retry branches must still be resolved; no physical zero-reread behavior is claimed. No device commands issued and original image unchanged.

## Independent recovery: MC68HC11F1 bootstrap feasibility and board-mapping gate

Reopened the original board photographs IMG_0638 and IMG_0644 (the latter shows MC68HC11F1FN4, mask marking 0F43V) and original diagnostic archives. The original firmware hash is unchanged; all seven offline audits passed again. The rear double-row header between the SCSI connector and power connector is the candidate service port; there is also a smaller header near the capacitors, so do not conflate the two. The photos do not establish the electrical net mapping or unambiguous pin-1 orientation on the CPU.

The [MC68HC11F1 data sheet](https://www.nxp.com/docs/en/data-sheet/MC68HC11F1.pdf) §§2, 4.1, 4.3 and Fig. B-1 identify these 68-pin PLCC signals: pin 2 MODB/VSTBY, 3 MODA/LIR, 4 E, 17 RESET, 28 PD0/RxD, 29 PD1/TxD, 34 VDD, 1 VSS, 35 PA7/PAI/OC1. Confirm pin numbering against the actual package index and original manufacturer's drawing, not the orientation of the lettering in the photo. [TDC 4100 reference manual](https://www.bitsavers.org/pdf/tandbergData/TDC4100/6009-1_TDC-4100_Series_Reference_Manual_Jun1991.pdf) Fig. 4.3 and §§4.2.4–5 identify J3 BOOT, BRDIN*, BRDOUT*, GND and TEST, among other signals, and identify the serial service application as BIRD. They do not establish a BOOT strap procedure or electrical connection to the MCU SCI. PDF screenshot calls failed; indexed manual text and manufacturer pin tables were available.

| MODB | MODA | Processor operating mode |
|---|---|---|
| 1 | 1 | Normal expanded |
| 0 | 0 | Special bootstrap |
| 1 | 0 | Normal single-chip |
| 0 | 1 | Special test |

Bootstrap is an internal ROM facility at $bf00–$bfff, loading up to 1024 bytes into RAM $0000–$03ff; the default register block is at $1000. In special modes MDA is writable, enabling expanded bus operation without a permanent CONFIG change in principle. The boot ROM can be unmapped through HPRIO RBOOT. This does not establish safe external hardware initialization, nor a path to patch an already running drive's volatile state: entering bootstrap resets the MCU and normal firmware is not executing.

The earlier 1990 [AN1060, Listing 6](https://manualzz.com/doc/7081184/motorola-mc68hc11-bootstrap-mode-application-note) includes the F1-specific boot ROM listing (revision B, May 4 1990). It sets stack to $03ff, X=$1000, enables wired-OR serial mode and waits for RX transition; it selects baud from a synchronization byte, echoes downloaded bytes, and jumps to $0000 after the download timeout or full RAM. Importantly a received initial zero jumps to EEPROM instead: do not send a serial BREAK or zero as an exploratory sync. The published F1 ROM path does not include the EEPROM erase sequence found on some other HC11 variants, and F1 CONFIG has no NOSEC bit (bits 3 and 1 unimplemented). Exact internal ROM revision on our 0F43V part remains unverified. No assumption of 9600 baud: AN1060 lists five supported rates as functions of E-clock and synchronization character. Need measure clock and electrical levels first. The bootstrap's wired-OR TX requires a suitable pull-up; verify whether one exists on the board. Do not apply RS-232 bipolar voltage or USB power to the header.

Re-examination of register dumps (separate registers.bin, original combined CPU dump and all three zero-retry experiment snapshots) gives identical selected values: SPCR=$5c, BAUD=$12, SCCR2=$2c, PPROG=$00, HPRIO=$38, INIT=$00, CONFIG=$0f, CSCTL=$8c. HPRIO MDA=1, SMOD=0, RBOOT=0 is consistent with normal expanded mode. INIT=00 maps the registers at $0000, unlike the bootloader's $1000. CONFIG=0f specifies EEPROM at $0e00–$0fff in expanded mode, EEPROM enabled and COP disabled. EEPROM data is separately preserved; the CONFIG register byte was also captured. In bootstrap EEPROM is forced to $fe00–$ffff. A RAM diagnostic must not use the normal-firmware register addresses before establishing its map. Original startup code at both file offsets 0x03b7b/0x1357b writes zero to $103d to remap INIT; no invocation of that routine is proposed.

### Next hardware gate: power-off continuity only

Remove cartridge, shut off drive and disconnect both power and SCSI (including potential terminator power). Allow supply capacitors to discharge. Photograph rear header square-on, including key and existing straps, and CPU package index. Preserve strap positions. Use a multimeter in continuity/resistance mode, with known board ground as reference. Label header pins by physical position from a fixed viewpoint without assuming J3 numbering. Determine whether candidate J3 BOOT/BRDIN/BRDOUT correspond directly or through resistors/buffers to MODA, MODB, PD0 and PD1. Record actual resistance, not just beeps; semiconductor junction paths are not proof of a direct net. Use safe accessible vias/pads if possible. Do not bridge adjacent MCU leads, remove components, move straps, or connect a powered serial interface. If MOD inputs are tied to VDD or actively driven, do not ground them. A later powered high-impedance observation of reset/clock/idle levels requires review of this map first.

First future RAM payload should only emit a fixed signature using the SCI at its documented bootstrap register base, then loop; no external-bus enable, motor, flash or EEPROM accesses. No such payload was run or issued as a hardware command. Only after the link is demonstrated, consider read-only boot ROM identity and EEPROM comparison, then map external address windows with independently verified chip-select and bank controls. A true independent restore still requires proving physical flash layout, erase/program voltage/algorithm, and verified recovery; a read-only serial signature alone is not a restore test. Do not invoke firmware save mode 5. No board modifications, commands or firmware derivatives were made in this round. Zero physical rereads is still primary; speed deferred.

## Firmware-first continuation: zero-limit recovery execution

User direction: defer active bootstrap/independent restoration investigation for now and focus on the firmware modification. This is a research-priority change, not validation of a flash-install procedure. No hardware commands, flash writes or modified firmware image produced.

Reopened the exact archived 0801 image; original validator, concrete validator candidate and startup checksum audits passed. The two-byte candidate still accepts zero and retains the original write retry bounds; it is not yet a verified zero-physical-reread implementation.

Bank B CPU $a6f4 (file 0x19af4) begins TAB, LDX #$0412, BCLR 0,X,#$84, CMPB #$fd, BNE $a72b. For the internal input $fd, the path instead loads $38c3, sets $f5 mask 2, calls $9cbc, tests V/C, then may call $9c3b with D=$0064 or set $f5 mask 1 and call $9c7a. This path returns through $a7ab/$a7ad without reading $2013 in this local routine. Direct callers at $a45e and $a4c2 are verified; $a45e explicitly loads A=$fe, while the latter can be reached from a dispatch testing A=$fd or $fe. Do not assume the $fd path is a physical reread; it may be necessary repositioning or cleanup. Preserve until classified.

For the non-$fd path, $a72b calls $7017, which calls $748a and polls direct $7a bit 8. The role of that call is not sufficiently established to remove it. $a72e BRCLR $f4,#$20 targets $a73a. If $f4 bit 0x20 is set, $a732 loads X from $38c3 and compares X with 210; $a738 BHI $a742 bypasses the counter comparison. Otherwise $a73a loads $38ca, $a73d CMPA $2013 and $a740 BEQ $a792. At $a742 the routine loads D from $38c3, calls $9c3b, exits directly on V at $a748, otherwise reloads $38c3 and compares D with 210 at $a74f; BHI $a7ab skips the increment. At $a755 it increments $38ca modulo 256, then selects the previously documented offset table depending on $64 bit 1 and the signed BLE following CMPB #2. That last branch also skips the offset path when B is 128..255. $a787 and $a78d call $79c8 and $7a3e. No physical meanings assigned to the distance threshold or calls beyond existing evidence.

Concrete local counterexamples when the validator is modified to permit limit=0:
- Counter=1, $f4 bit clear, pre/post $38c3=0, no V from $9c3b, $64 bit 1 clear: equality fails, reaches counter increment and offset path.
- Counter=0, $f4 bit set, pre $38c3=211, post $38c3=210, no V, profile bit clear: comparison skipped, reaches increment and offset path.

These are feasible inputs to the local branch model, not proven reachable states during real tape operation. The other two comparison sites at $b544/$b83c use BCC after CMPA, hence any unsigned counter with limit zero skips increment and clears $72 mask 0x20. That is not an immediate return: e.g. $b553 continues through CPD #420 and can select A=$11 and later call $bd36. The surrounding motion/cleanup semantics remain unresolved.

New [retry-path audit](../scripts/audit_tdc4100_retry_paths.py) verifies exact firmware anchors and calculated branch targets and models the local branch decisions following $7017. It checks 819200 combinations (limits 0..24, all 256 counter values, two flag states, pre/post values 0/210/211/65535, V state and profile state). A hypothetical explicit zero guard before $a72e selects the existing limit-exit branch for all zero cases, and leaves all positive-limit branch decisions unchanged in the model. This is a bounded high-level model with abstract callee outcomes; it does not execute machine code or establish correct register state at a patched exit, caller cleanup, state reachability or physical motion. Local run passed after correcting initial opcode anchor offsets. A guard is a design candidate, not yet an executable patch. In particular $a796 stores A to $38be on the flag-clear exit, and $a79d calls $b8be on the flag-set exit; a future implementation must preserve required register values and status behavior, not just redirect PC. Do not blanket-change BEQ to BCC, eliminate the special branch for all limits, or replace $7017 without understanding those side effects.

Next firmware-first task: trace $a6f4 caller dispatch and $9c3b/$9cbc/$9c7a, classify actual reread vs required positioning/cleanup, and choose a verified insertion point for a zero-specific guard that leaves positive settings unchanged. Transfer CRC still unvalidated (original padding discrepancy and controller initialization), and recovery procedure remains an unresolved deployment risk. Speed deferred.

## Concrete zero-guard candidate, tested in memory only

Reopened original specimen; SHA-256 unchanged. Original validator, startup checksum, exact zero-validator candidate and prior retry-path audit rerun successfully. Bank B CPU $f385–$ffbf (file 0x1e785–0x1f3bf) is 3131 contiguous FF bytes, immediately after RTS at $f384 and before the interrupt vector area at $ffc0. A whole-file literal scan found no big-endian $f385 address reference. This is a candidate code cave, NOT proof of unused space or absence of indexed references. It lies inside the verified startup checksum coverage.

Candidate hook replaces the four bytes at bank B $a72e (file 0x19b2e), original 13 f4 20 08 (BRCLR $f4,#$20,$a73a), with 7e f3 85 01 (JMP $f385; NOP). The existing JSR $7017 at $a72b and the special FD path are unchanged. Proposed 32-byte stub:

```asm
f385 PSHA
f386 TPA
f387 PSHA
f388 TST $2013
f38b BEQ $f39a
f38d PULA
f38e TAP
f38f PULA
f390 BRCLR $f4,#$20,$f397
f394 JMP $a732
f397 JMP $a73a
f39a PULA
f39b TAP
f39c PULA
f39d LDAA #0
f39f CMPA $2013
f3a2 JMP $a792
```

For positive limits the stub restores A and CCR, reproduces the displaced branch, and resumes at exactly the original continuation address. For zero it reproduces A=0 and the CMPA flags from the stock equality path with count zero, even if the actual counter is nonzero, before transferring to the existing limit exit. It does not modify B/X/Y or the net stack pointer; it does temporarily use two stack bytes. Interrupt timing, concurrent changes to limit/flags, stack headroom and downstream exit state beyond A/CCR have not been validated. The guard addresses the local post-$7017 counterexamples, not all physical error recovery.

New [audit_tdc4100_zero_guard.py](../scripts/audit_tdc4100_zero_guard.py) executes actual candidate instruction bytes using a small bounded interpreter of the relevant HC11 opcodes. It tests 38400 cases (25 limits, all 256 initial CCR byte values, two control flag states, three accumulator values), comparing positive-limit continuation PC/A/CCR against original BRCLR and zero PC/A/CCR against the original equality path with zero counter. Another 512 zero-limit cases cover all counter values with both flag states. All 38912 passed locally; balanced modeled stack checked at each stop. This is not a full HC11 emulator and does not simulate interrupts or called routines. The candidate is constructed in RAM only and never emitted.

Combined with prior validator byte modification, the revised candidate changes 39 bytes including the four-byte stored startup checksum field (only two of those checksum bytes differ). Recomputed startup sum 0x009ec98d. Conditional MSB-first full-payload CRC XOR delta is 0xc8edf8e9; applied to the original trailer under that unverified transfer model would give 0xe7ab4d14. Neither is a validated transfer CRC; original distribution padding remains unknown.

Further direct-call scan confirms $a6f4 only has exact JSR anchors at $a45e and $a4c2 within the high window. $9c3b also has six other direct JSR anchors ($a07f,$a38c,$a57b,$a670,$a712,$a95f). $9cbc also called at $a686, $9c7a at $a6c0,$a964,$af3f,$b2ec,$b3d5. Their broader usage argues against indiscriminately bypassing those helpers; no assertion of their physical meaning. Next firmware-first priority: classify special FD path, upstream $7017 and later $b544/$b83c continuation, establish whether cave is safe and verify actual exit state including caller cleanup. Independent restoration investigation deferred by user; remains a deployment risk. No hardware commands, image file, or flash modification produced.

## Transport stop, special FD event provenance, and caller-level continuation

Reopened original firmware (SHA-256 unchanged) and reran the 38912-case concrete guard audit successfully: startup sum 009ec98d, conditional CRC delta c8edf8e9. The existing candidate bytes are unchanged. This round examines actual surrounding instruction bytes rather than assuming the guard is a global read-error exit.

### FD origin
Bank B $a2ab tests A=0e. On that path, BRCLR at $a2af bypasses JMP $a338 only if $f5 mask 04 is clear; BRSET at $a2b6 and $a2ba go to $a338 if $f5 mask 01 or $64 mask 10 is set. CPX #$03e8 at $a2be and BCS $a338 at $a2c1 require unsigned X >=1000. Then LDAA #$fd at $a2c3 and BRA $a314 at $a2c5 store A to pending event $38c5, bypassing the LDAA #7 at $a312. The earlier STX $38c3 at $a2a4 records the same coordinate. Its units and the meaning of internal status 0e are not established. The dispatcher at $a405 consumes $38c5, clears the pending event and enables interrupts; comparisons at $a410/$a417 dispatch FE and FD to $a4c2. The FD path in $a6f4 calls $9cbc and then $9c3b or $9c7a; these use common transport state helpers $9dc1, $9d99 or $9e71, with calls to $6fa5/$7008 that lead to $712e/$7175 according to direction-related flag $66. Thus FD is a distinct transport event, not necessarily a redundant reread. No guard added to FD.

### Preserve $7017 stop sequence
$7017 calls $748a, then BRSET $7a,#8 back to itself until the flag clears, and returns with V clear. $748a saves A/B/X/Y, logs operation 5 via $74f9, disables interrupts and (when $7a bit 1 is set) clears $7b mask 20 and $7a mask 05, loads the 58-byte table at $6e09..$6e42 (nonincreasing aa..23), sets its pointers at $357b/$357d and schedules callback $71b4 with interval $041f via $7279. The callback compares table and end pointers; in its update branch writes a lower table value to $043e and shadow $289e, advances the pointer, and reschedules. On end it clears both output/shadow, establishes state $3581/$356b and schedules $75b3. The latter calls $6692 and clears $7a mask 08 at $75e8 onward when its completion conditions are met. Together these are strong evidence for a controlled deceleration/stop, though precise electrical register and mechanical behavior are not measured. Preserve this operation before the zero-only guard; do not shortcut the stop wait.

### Important additional continuation after existing limit exit
The two direct callers of $a6f4 treat C=1,V=0 differently:
- $a4c2 checks V at $a4c5, then C at $a4c7; C clear loops to $a3d5. C set reaches $a4cc; A=0b calls $b5a6 (via $a4d0) with A/CCR saved; A=0c goes directly to $a4db and returns. This is consistent with the earlier distinction between limit-exit codes.
- $a45e (explicit A=FE, reached when $f4 mask 80 is clear at $a458) checks V only at $a461. For either stock limit-exit code 0b/0c with V clear, it still invokes $aa7b at $a463. $aa7b initializes 31 bytes at $38e1, applies signed offset f1 via $79c8/$7a3e, calls $7008 (common transport start/control helper), then samples up to 31 events via $38e0/$38e1. It eventually clears a controller mask and applies zero offset. After returning, $a45e's continuation updates $38ab, calls $9d15 and jumps to $a3d5. This is a separate potential motion path even with the new guard. The current guard is therefore not a complete global zero-reread patch. No evidence yet establishes whether $aa7b is rereading the failed block, repositioning, or a mandatory alignment/measurement sequence; do not bypass it or invent a different return code without checking the caller contract.

New [transport path audit](../scripts/audit_tdc4100_transport_paths.py) verifies exact anchors, relative branch destinations, monotonic 58-byte table and bounded caller continuation cases. Local execution passed after correcting the completion-anchor address to $75e8. It is static verification plus a local branch model, not full processor execution or measured tape motion. Next firmware-first priority is tracing $aa7b/$a3d5 and the status propagation from $a23b into the higher read command handler; classify FD and the sampling path before expanding the concrete patch. No new firmware file, hardware command or flash action. Transfer CRC and cave safety remain unresolved; independent recovery and speed work remain deferred.

## AA7B measurement routine and AAFB midpoint calculation

Original specimen SHA-256 reverified. Existing zero-guard and transport-path audits rerun successfully; no candidate bytes changed.

Bank B $aa7b clears 31 bytes at $38e1..$38ff, installs callback $a34b into $38a9, sets signed offset -15 via $79c8/$7a3e, starts transport through $7008 and calls $85c3/$b3de. $9ec3 tests controller $0414 bit 0x40 and calls the indirect routine from $38a9. $a34b reads $0414 and $041d and calls $b3de or $b4a4 based on status bits. After $b4a4, A=12 hex returns without increment; A=13 hex queues the pending event in $38c5; the other results reach INC $38e0. Exact event semantics not yet established. The $aa7b routine clears $38e0 once, before the sample loop, not on each sample. It loads 11 into $28a0, waits through $9689 and tests the pending event and timer. The decrement of nonzero $28a0 is at $6f46. Each completed sample copies $38e0 into $38e1+B, increments B, calls $7779 (which calls $774a with X=1), and repeats until B=31. The stored counts are therefore cumulative modulo 256 with respect to the observed counter updates; they are not established to be individual independent window counts. No explicit successive head-offset commands are present in this local sampling loop, so do not label the signed sample indices as actual head positions or assign time/distance units yet. Error or pending-event branches can leave the loop before completion.

The completed loop calls $aafb at $aadd. The exact instructions at $aafb search from index -15 toward +15 for the first sample >=5 (default +15), and from +15 toward -15 for the last sample >=5 (default -15). The two signed indices are stored at $3900 and $3901, respectively. ADDA $3900; ASRA calculates the signed floor midpoint and STAA $3902 records it before clipping the returned A to -9..9. All-zero samples produce stored bounds +15/-15 and midpoint zero. Immediately after return, $aae0 branches to $aae6 (CLRA), then clears controller $0412 mask 84 and invokes $79c8/$7a3e with zero offset. Thus the numerical return is discarded in this caller, but the RAM results are retained. Literal scans did not locate direct LDAA $3900/$3901/$3902 elsewhere; this is not proof that indexed consumers or diagnostic readers do not exist. The calculation and dedicated event-counting callback support a measurement interpretation rather than ordinary recovered-data copying, but do not establish whether the transport revisits a failed block or whether the measurement is mandatory.

There are three exact direct JSR $aa7b references in bank B's high window, at $a463, $a474 and $a8d6. The first follows $a6f4 (explicit FE) when $f4 bit 80 is clear, and ignores carry at the first caller's return; the second is selected instead when that bit is set and later branches on $64 bit 40. The third follows $a8c9's $64 bit 01 test, $f5 bit 08 test and $99e6 result, then sets $f5 bit 08 and returns to the loop at $a880. Do not globally disable AA7B based solely on the retry-limit setting, given these distinct call contexts.

New [sampling audit](../scripts/audit_tdc4100_sampling.py) verifies exact image hash, event handler, sample loop, timer anchor, three direct call anchors and executes the original AAFB midpoint instructions in a bounded interpreter. It compares all 496 possible nonempty first/last threshold-index pairs (sparse samples), an empty table, every byte value at every individual sample position (7936 cases), and three additional dense/ramp inputs. Total 8436 cases passed locally after correcting the initial timer anchor by one byte. This tests arithmetic and branch behavior, not controller timing or mechanical movement. Next investigate the higher read handler and actual read initiation versus measurement/event paths, with zero guard unchanged until a justified additional patch is identified. No new firmware image, hardware command, or flash write; transfer CRC, cave safety and zero physical rereads still unverified. Independent restoration investigation and tape-speed research remain deferred.

## SCSI READ dispatch and transport restart (firmware-first continuation)

Original specimen verified by SHA-256 in the zero-guard, transport-path, sampling and new read-dispatch audits, all of which passed locally. No candidate changes.

Bank A $d5e3 reads the CDB at $2cef; if the group bits (mask e0) are clear, it uses X=$d49b, multiplies the opcode by eight, loads the 16-bit handler address from entry +6, saves it at $2bd7 and selects CDB length six. At $d669 it reloads that pointer, calls $d747 and invokes JSR 0,X. Verified entries include opcode 08 at $d4db (READ, handler $9e50), 0a at $d4eb (WRITE, handler $1dc2), 15 at $d543 (MODE SELECT, handler $aade), 1a at $d56b (MODE SENSE, handler $b64e). Group-0 opcode 08 has entry bytes 00 1c 00 00 00 3c 9e 50.

READ handler $9e50 calls $d6d9, which tests bit 0 of CDB byte 1 at $2cf0 and returns it as carry. BCC $9e91 selects variable mode; fixed path calls $d72b, then LDAA #1; JSR $8098 at $9e64, followed by $db24/$9ed0. Variable path calls $db30/$d72b then LDAA #1; JSR $8098 at $9e9b, followed by $9f23. $8098 indexes a 54-byte-per-operation table starting at $7cf5, with three-byte entries selected by state byte $29c4. For internal operation 1 and state 0, entry $7d2b is 86 c9 01 (handler $86c9, next state 1). $8098 calls the handler and updates the state on its non-V path. Do not assume all states invoke the same handler.

Separately, bank B $9f92 masks $38af with 1f and searches the 3-byte selector/address entries at $9faa. Selectors 02 -> $a05f and 04 -> $a0fb (which invokes $a05f); selector 03 has a separate handler $a0ec. These are internal selectors, not SCSI opcodes. $a05f eventually calls $a1f3 at $a098, which clears pending event and recovery flags and sets $38bc=$b4b2; clears $38ca/$390c; sets $390d to ffff; calls $a7c8, $a3d5 and $a924. These findings are separately verified in the two banks: the complete bridge from bank A READ to bank B internal dispatch has not yet been established. No claim that all of these bank B operations are READ-only.

At $a3d5, JSR $a7fb clears pending event $38c5, conditionally calls $70ff, calls $85c3, installs callback $a242 at $38a9 and calls $7008 at $a811. $7008 selects $712e or $7175 based on $66 bit 0. After transport startup and state checks, $a7fb calls $b3de and registers further callbacks through $aa5b. The event-loop continuation at $a3dd waits through $9689 and uses $b6b2 and $38c5 to determine subsequent paths. Crucially the $a45e recovery caller ignores carry at $a461, calls $aa7b, updates $38ab and calls $9d15, then jumps to $a3d5. Thus, even after the zero-only guard returns C=1,V=0, subsequent control flow may reenter a transport-start path if the intervening calls succeed. This is not proof that the failed data block is reread. In contrast the other caller $a4c2 explicitly checks carry and routes a limit return to $a4cc. A zero-specific caller guard redirecting $a461 to the existing $a4cc path is a possible design direction, but is NOT implemented: must first determine whether skipped measurement, $38ab update and $9d15 are necessary and whether downstream cleanup contract is compatible.

Status propagation: after $a1f3 returns V clear, $a0a5 compares the internal status, and the exact instruction slice maps 05 to 18 with V set, 06 to 1a with V set, 07 to loop $a065, 09 to 18 with V set (also clearing $38b2/$38b3), 0b to 1b with V set, and 0c to unchanged 0c with V clear. This is local return-code translation, not established host sense mapping. $a924 (called by $a1f3 after $a3d5) contains controller-disable operations and a conditional stop or positioning path; do not assume it preserves all status semantics without further analysis. The distinction between 0b and 0c reinforces the need to preserve Tandberg's existing error paths rather than invent a universal return status.

New [read-dispatch audit](../scripts/audit_tdc4100_read_dispatch.py) verifies these exact instruction anchors and branch destinations, four Group 0 entries, both fixed/variable paths, bank B internal dispatch and transport-start continuation. A bounded interpreter executes the six selected return-code cases directly from original instructions. All passed locally. The prior 38912 guard tests, 8436 midpoint cases and transport audit also passed. No hardware operations, firmware image output, or candidate change. Next trace the bank-A request producer and bank-B consumer to establish the end-to-end READ linkage, and trace $b3de controller arming and $a924 cleanup before deciding on the caller-level guard. Original padding/transfer CRC and code-cave safety remain unresolved; independent hardware recovery and speed research remain deferred.

## Read-loop completion and controller gating

Continued the READ dispatch investigation after the interrupted prior turn. The already committed read-dispatch audit was rerun against the original specimen and passed, as did all 38912 bounded guard cases (unchanged candidate startup sum 009ec98d, conditional CRC delta c8edf8e9).

Bank B $a23b calls $a3d5 and then $a924 before returning. $a924 saves X, A and CCR, waits on $7e mask 08, clears $22 mask 10, sets $23=10, clears $041a mask 01 and $0412 mask 84, then restores the saved CCR. BVC at $a941 selects the non-overflow path at $a948. If incoming V is set, it calls $7017 and branches to $a970, sets V and restores the saved A and X. If V is clear, it tests $f4 mask 02. When set, $b46c clears $72 mask 04, tests $73 mask 80 and returns X=0 or X=$01e0 (also sets $72 mask 04 in the latter case); cleanup chooses $9c7a for zero or XGDX then $9c3b otherwise. When $f4 mask 02 is clear, it tests $66, calls $9c7a for zero or calls $7a0c followed by $9c3b with D=$0028 otherwise. At $a967 BVC $a96c selects successful cleanup, restores the original A and clears V. If the positioning helper instead returns V set, the routine discards the saved A with INS and returns the helper's error A/flags. Carry is not the deciding condition and should not be assumed preserved. The actual motion and units of these helper calls remain unverified.

Consequently, both limit returns 0b/0c (C set, V clear) can take the non-overflow cleanup path and make additional transport calls. The new guard must not be assumed to prevent all movement. Do not force V set to bypass cleanup: doing so could change normal status translation and necessary positioning. Preserve $a924 until its contract is established.

Controller setup $b3de, called at $a833 after $a7fb starts transport and performs state checks, saves X/A/B. If $73 mask 01 is set it clears $041a mask 01 and $0412 mask 84, then can skip DMA address calculation when $72 mask 01 is set. Otherwise at $b3f5 it loads $208f, masks the high nibble with ANDA #0f, shifts D right once, and shifts again if $64 mask 0e is nonzero. It writes D to $0420. If $73 mask 01 is set it then sets $041a mask 01; the alternate branch from $b3f1 goes directly to the $0412 mask-84 set sequence. If $73 mask 01 is clear, the final enable sequence is bypassed. These are exact controller register operations; ASIC bit-level meanings and whether a given call causes a physical data reread remain unverified. $b3de is also used by the sampling callback and several other paths, so globally disabling it would be unjustified.

New [read-cleanup audit](../scripts/audit_tdc4100_read_cleanup.py) verifies exact original bytes and 15 branch targets, and checks 64 combinations of a local high-level model (two status values, incoming V, relevant flag states and abstract helper result). This is an anchor-checked branch model, not instruction emulation or measured mechanics; all passed locally. No new executable guard or firmware derivative produced. Next trace request producer/consumer bridge and host sense/residual handling, then decide on a specific caller-level exit that prevents repeat acquisition without removing required positioning. Independent recovery and reduced tape speed remain deferred; CRC and code-cave verification remain blockers to installation.

## Pragmatic firmware experiment gate: CRC identifiability and minimal candidate

Following the user's agreement to stop expanding transport disassembly, freeze the 39-byte guard candidate and return to the two-byte validator-only experiment. Original image hash remains 10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a. Reran the concrete minimal-validator, controller CRC and transfer-path audits; all passed. The minimal candidate changes only 0x00a03 88->79 and 0x0a7e3 0f->00, startup checksum 009edf79. Its conditional transfer delta remains 4fc62efd, not a validated transfer trailer. Zero physical rereads are not established by the validator change. Use expendable write-protected media for any eventual physical test.

New [CRC identifiability audit](../scripts/audit_tdc4100_crc_identifiability.py) constructs a GF(2) basis from the 32 individual bit changes in offsets 0x1f400..0x1f403, which lie within the 16 bytes proven volatile by the actual hardware readback experiment. For the full-length MSB-first polynomial 140a0445, the influence matrix has rank 32. Thus every target CRC can be attained by a unique substitution of those four bytes for any fixed initial state in that model. The script demonstrates this for initial states 0, ffffffff and 9d3344ad, independently checking the reconstructed CRC with a table-driven and original bitwise implementation and checking the startup checksum remains unchanged. All three reproduce the stored 2f46b5fd with distinct four-byte substitutions. Local execution passed. No reconstructed image is emitted. This is a proof of underdetermination, not recovery of original padding or a recommended way to fabricate an installable image. A matching CRC on a manufactured payload is not an independent transfer reference. Stop brute-force CRC/padding searches without new evidence.

### Practical experimental routes

We need a known-input output from the actual transfer CRC controller (ideally several vectors), or an independently verified original distribution. The existing transfer comparator returns computed Y:X on mismatch internally; the save command handler discards these registers and can enter update code on success. Mode 4 staging does not validate CRC. Neither is a safe oracle on the unprotected drive.

Reopened physical flash photograph: Am28F010-120JC soldered PLCC. AMD [Am28F010 datasheet](https://media.digikey.com/pdf/Data%20Sheets/AMD/AM28F010.pdf), printed p.3 pin drawing (visually inspected), pp.6–10 read-only/program operation, states VPP pin 1, VCC pin 32, WE# pin 31, VSS pin 16. Nominal erase/program voltage 12 V ±5%; the array cannot be altered while VPP is at or below VCC+2 V. A correctly engineered, independently verified VPP write inhibit could protect the flash array during a validation experiment, but board wiring and firmware-controlled voltage switching are not yet mapped. Do not ground VPP, disconnect the 12 V drive supply, or alter any jumper based on this alone. Flash inhibition also does not guarantee EEPROM safety, successful reset, or exposure of a computed CRC. The success path of the save routine includes $c539/$52fe before $52d1, and $52fe reaches bank B $098e (an EEPROM-related helper, not fully classified here). Do not issue mode 5 even with assumed flash inhibit. No board modification or powered measurement performed.

The preferred direct measurement is a short read-only RAM diagnostic invoking the controller computation without entering the firmware-save wrapper, using the previously documented F1 bootstrap path once its physical interface is verified. The initial practical hardware gate is still a powered-off continuity map of the service connector to MCU MODA/MODB/RxD/TxD, or identification of a genuinely independent external programmer path. This is now justified by the lack of an independently verifiable transfer reference, rather than broad recovery research for its own sake. If the user wants to keep the only drive untouched, a spare matching board is a reasonable alternative. No further mechanical recovery disassembly or speed research is scheduled as part of the minimal candidate. No firmware output or hardware commands issued; PR remains open.

## General-purpose TDkit 4.7 installer (April 2008)

User supplied `tdkit.exe`, 6209828 bytes, SHA-256 dde7aa4384a63ab8ecc50174ac4aaf209610fca332d5a1fb61c894e287d37fe0. Static inspection identifies an unsigned Inno Setup 5.2.3 installer, not a standalone diagnostic executable. Five LZMA chunk signatures were located and decoded: the main PE application, a 12-page TDkit manual, the April 4 2008 last-minute readme, RTF license text, and a Vista/Server 2008 administrator note. No standalone firmware image was identified. Main raw decompressed PE is 6939648 bytes, SHA-256 77289d3449338a6446204ff76627d0e8fe81f61ae809c03d1e6cc5c61a197058, version string at raw offset 0xb8ac0 `4.7 TE040208/`. These are raw decompression fingerprints; Inno's x86 call-address transformation has not been reversed and the installer file-list/checksums have not been independently reconstructed. Do not treat the raw PE as an installable or executable artifact. The original installer was not run. The manual (43 33 28-06, p.3 visually inspected) lists SLR2/3/4/4DC/5 and later products, but not the 4100 by its numeric designation.

Crucial correction to earlier 4.7a inspection: the application does not require the full literal string TDC 4100. Delphi length-prefixed strings at raw PE offsets 0xc2f34 (4100), 0xc2f44 (4200), 0xc2f54 (4222) are explicitly referenced in the model-classification instruction sequence at raw offsets 0xc254e, 0xc256b, and 0xc2588, respectively. Conditional paths assign model codes 06, 07, and 09 to the same byte at [eax-0xa]. The previous 4.7a raw PE also has the 4100 and 4200 strings at 0xbb66c and 0xbb67c. The new finding supersedes the earlier negative inference based on searching only full product identifiers. This is strong static evidence for recognition of the 4100 model number, not yet confirmation of successful runtime support or the exact class instantiated. Relative CALL/JMP displacements in the raw extracted code are transformed by the installer, so their apparent targets in objdump are unreliable. The model string and assignment instructions themselves are not affected by this issue.

The application contains distinct TSLR2, TSLR3, TSLR4, TSLR4DC and TSLR5 class names, QIC120/QIC1000 strings, Read Retry setting, ReadBuffer command, Flash image CRC error, Microcode Download, memory dump and EEPROM diagnostics. The literal 0x140a0445/0xa2205028 and first eight entries of normal/reflected 32-bit CRC tables were not found in either endian representation; the apparent 0x00020004 matches do not establish a 131076-byte firmware size check (several cross instruction or data boundaries). Selected exact 32-byte chunks from the original drive readback header, checksum region and both executable banks were absent. None of this excludes a differently implemented checksum or embedded compressed data, but no firmware distribution or verified transfer CRC reference was recovered.

The most useful next task is targeted inspection of the 4100 model's firmware transfer and diagnostic dispatch (after proper reversal of the installer's executable filter), especially whether it exposes a read-only hardware CRC result or a diagnostic command unavailable in our current workflow. If testing the original installer on a Windows machine, use an isolated legacy system with an empty drive, no concurrent host access, and initially only device detection/configuration display. Do not invoke Flash, Save or media tests. The included readme warns of blue screens in SCSI/SAS RAID environments; this unsigned historical software's safety is unverified. No vendor binary was published, no hardware command was issued, no candidate firmware change. The minimal two-byte validator remains the first proposed experiment, transfer CRC and deployment safety remain unresolved.

## TDkit 4.7 restored executable analysis: legacy class, flash and memdump

Reopened the exact uploaded installer and previously decompressed PE; installer SHA-256 dde7aa4384a63ab8ecc50174ac4aaf209610fca332d5a1fb61c894e287d37fe0. Used the Inno 5.2.0–5.3.8 filter described in [innoextract exefilter.hpp](https://github.com/dscharrer/innoextract/blob/master/src/stream/exefilter.hpp) and version selection in [data.cpp](https://github.com/dscharrer/innoextract/blob/master/src/setup/data.cpp): scan from file start, for E8/E9 with four following bytes within the same 64 KiB block, consume the four bytes; if the high byte is 00 or FF, subtract the next-instruction file offset modulo 2^24 from the low 24 bits, leaving the high byte unchanged. No 5.3.9+ high-byte inversion. 22004 candidate operands processed; decoded PE SHA-256 57d45abcd74ec19053571e65b8cacfae1b79565ebe481364187bc083cd8a25bb. This restores coherent cross-references, e.g. the three model string calls target the same function at 0x4057ac. This is a locally decoded specimen, not a fully verified installer extraction; installer metadata file checksum still not checked. No vendor executable was run or published. Addresses below are PE virtual addresses unless otherwise stated (.text VA = file offset + 0x400c00; .data has a different mapping).

### Exact class selection

The model classifier at 0x4c314b–0x4c31a2 assigns 6 to 4100 and 7 to 4200. The switch at 0x4c32fd uses the identifier as index into 32 dwords at 0x4c3304; entries 6 and 7 point to 0x4c3492 and 0x4c34c8. Each invokes constructor 0x4aeab4 with a class reference from 0x4a9c94 or 0x4a9ee0 respectively. These resolve to VMTs 0x4a9ce0 (TSLR3) and 0x4a9f2c (TSLR4); VMT-44 points to the length-prefixed class name, and VMT-76 is the self-pointer. This establishes intentional 4100 support in the static application, not tested device communication.

### Flash file transfer

Delphi method table binds FlashExecute to 0x4d5444. It schedules callback 0x4d4fe8, which passes the chosen filename to 0x4ba488 at 0x4d5053. The latter selects modes 6/7 only for TIBMLTO (class reference 0x4ac21c -> VMT 0x4ac268); otherwise selects modes 4/5 at 0x4ba563. The file loop uses EDI=0x10000 at 0x4ba5a4, reads via 0x403654 into object+0x1e0, passes buffer, actual count and accumulated offset to 0x4bb854, increments offset by actual count, and loops while a full chunk was read. The short final chunk is sent via the final mode at 0x4ba677. The WRITE BUFFER builder 0x4bb854 copies the 10-byte template at 0x4dd580 (3b followed by nine zero bytes; .data file offset 0xdb980), sets mode, buffer ID, three-byte big-endian offset and length, then calls 0x4c2544 -> 0x4c1e00. For the 131076-byte image, non-IBM-LTO path would stage 65536 bytes at offset 0, 65536 at 0x10000, and send the last 4 bytes at 0x20000 with mode 5. This is an inferred trace of existing code, not a hardware test or an instruction to execute it. No checksum generation or trailer insertion in the traced file-transfer loop. There is a pre-transfer reservation helper 0x4bb604 and post-transfer release; do not assume the routine is a safe diagnostic.

The text Flash image CRC error at 0x4a7518 is referenced by 0x4a7439 in status formatting routine 0x4a73c8. The routine shifts input ESI right four bits, then maps the resulting 0x3f89 case to this string (subtraction chain 0xe01, decrement, 0x3186, decrement). This is status-message decoding rather than CRC computation. Exact relationship of that encoded status to raw SCSI sense has not been established.

### Memory dump and limitations

MemDumpExecute at 0x4d49dc schedules 0x4d4958; that callback invokes VMT slot +0x1c8 at 0x4d49a3 with the chosen filename. Both TSLR3 and TSLR4 VMT slots resolve to 0x4b5960. That routine passes the string memdump (0x4b59a0) to 0x4bb050, whose conditional path constructs an unsupported-operation message (does not support) rather than issuing SCSI commands. Thus this UI facility appears unsupported for these classes; the existing raw READ BUFFER captures remain more useful. A generic Read Retry setting string also references the unsupported-operation helper at 0x4bf974, so string hits alone cannot establish an alternate retry setting. Other class-specific diagnostic paths have not been exhaustively traced.

Outcome: TDkit confirms exact model support and ordinary firmware download modes, but this targeted examination did not reveal a safe transfer-CRC query, host CRC generation, or new zero-retry setting. Do not expand into a full application reverse engineering project absent a specific lead. The minimal two-byte validator remains frozen for the first experimental test; transfer CRC and safe deployment remain open. No hardware commands, firmware modifications, or vendor binary publication. The user previously requested a pragmatic path; the direct hardware controller reference remains the highest-value next step unless a new relevant diagnostic lead emerges.

## Hardware gate after TDkit analysis — corrected processor pin map

Rechecked original IMG_0638/IMG_0644 board photos and visually inspected MC68HC11F1 data sheet Figure 2-1 (printed page 2-1, PDF index 14). Important correction to earlier notes: pin 34 is VDD, pin 35 is PA7/PAI/OC1, and pin 1 is VSS. MODB=2, MODA=3, E=4, RESET=17, PD0/RxD=28 and PD1/TxD=29 are confirmed. Use the manufacturer's top-view figure and actual pin-1 index; discard earlier schematic if inconsistent. [MC68HC11F1 data sheet](https://www.nxp.com/docs/en/data-sheet/MC68HC11F1.pdf#page=15).

The TDC 4100 June 1991 reference manual Figures 4.2–4.4 and §4.2.4 identify the rear multifunction connector as service/test port J3 with BOOT and BRDIN/BRDOUT labels. The archived manual is accessible in indexed text via [mirror](https://ftpmirror.your.org/pub/misc/bitsavers/pdf/tandbergData/TDC4100/6009-1_TDC-4100_Series_Reference_Manual_Jun1991.pdf#page=38); screenshot retrieval failed. Therefore do not assert a physical J3 pin number or orientation from the flattened text. IMG_0638 shows the black double-row header between the wide SCSI connector and white four-pin power connector; use this header for initial inspection, not the smaller interior header. Exact revision-specific signal mapping remains unverified.

Next action is a powered-off continuity/resistance survey only, with no cartridge, both power/SCSI disconnected, and capacitors discharged. Identify header positions with a square-on rear photo showing existing jumpers/key and fixed orientation. Use a known signal ground (DC power return, not unverified chassis ground). Check header-to-MCU pin 2, 3, 28 and 29 for direct or resistive connections, and record measured resistance; if a probe risks bridging adjacent leads, stop and use an accessible via instead. Do not remove or add straps, ground BOOT, or attach serial equipment. This is the smallest useful hardware step toward obtaining an actual controller CRC reference, not a broad recovery project. No hardware performed or candidate changed in this round. Minimal two-byte validator remains frozen and transfer CRC remains unverified.

## Experimental image 1 — minimal validator, actual transfer attempt authorized

The user agreed to proceed with a controlled experimental firmware update despite unresolved independent restoration and transfer CRC validation. Built the first private experimental artifact from the exact archived specimen (original SHA-256 10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a). Re-ran the concrete validator, transfer-path and controller self-test audits successfully. No larger guard or header changes. The only payload changes are 0x00a03:88->79 and 0x0a7e3:0f->00. Startup checksum 009edf79. Selected experimental transfer convention: direct MSB-first 140a0445, seed ffffffff, no prefix, final XOR or appended augmentation, over all 131072 actual candidate payload bytes including captured padding. Independent bitwise and table calculations match 922f5036; trailer changed from 2f46b5fd to 922f5036. Exactly six file bytes differ. Candidate SHA-256 e19c0bf5022389ec1f58b1fc5d4ca1bc2789fd0cb51ccf82327addd11e7946fd, size 131076. This is not the conditional delta-derived CRC from the unknown vendor distribution. This convention is a hypothesis, not a validated transfer CRC.

Private experiment bundle includes candidate image, SHA256SUMS and standalone Python script tdc4100_experiment1.py. Script reconstructs the exact candidate independently from the hash-verified original; checks drive INQUIRY and captures EEPROM and complete firmware baseline; aborts on any mismatch, including volatile padding; sends two 65536-byte mode-4 stages and verifies each via ID0 READ BUFFER. Only --allow-save plus interactive explicit FLASH 0801 permits a single mode-5 command with final four bytes at offset 0x20000. No automatic retry, reset or post-save command. sg_raw timeout 600s; host/kernel timeout behavior is outside script control. Seven mocked SCSI scenarios passed (stage only, single save, declined confirmation, stage failure, verification failure, wrong device, mismatched original), plus exact CDB and independent checksum tests. No actual device command has been issued in this environment. Hardware acceptance of staging and readback still untested. A header rejection is possible since the preserved header includes 4200, not changed. Rejected CRC expected to bypass flash update, but unexpected side effects possible; accepted CRC may initiate irreversible programming and an unusable drive. Independent restoration deferred, not proven. Review actual status and sense before any additional command or power cycle. No vendor binary or modified firmware uploaded to public repository.

## Experimental update failure and newly located original TDC4X00 utility

On 2026-11-30, the user ran experiment 1 on the actual TDC 4100. INQUIRY, EEPROM/firmware baseline, both 64 KiB mode-4 stages and both readbacks succeeded. After explicit confirmation, final mode-5 CDB 3b 05 00 02 00 00 00 00 04 00 timed out after 600 seconds (sg_raw exit 99, DID_TIME_OUT). The aic7xxx driver reported a disconnected SCB, attempted ABORT, and completed its recovery SCB; this is not firmware recovery or proof of accepted CRC. After power cycle the target failed INQUIRY with DID_NO_CONNECT. Windows XP/TDkit also failed detection; LED states varied (red, off, orange and briefly green) with host initialization/scan. Actual flash contents and failure mechanism unknown. No further write attempts recommended. Priority is original firmware restoration, not zero retries. The lack of proven independent restoration and compatibility of the final save command were material deficiencies in the experiment.

User subsequently located maintenance manual 6028-1 documenting J3 pin 6 BOOTUP* as a flash reprogramming service line and BIRD serial service signals (pins 1,3); do not change straps until electrical function and board revision are verified. The new archive `tdc4x00.zip` is SHA-256 e60ce2ee2d3e410355ae1ad5f009c83b160db778d8fd6605362edc9c2e5591e9. It contains `TDC4X00.EXE` (DOS MZ, configuration utility ver. 2.3 TD, 65576 bytes, SHA-256 d4f471c3f8b81728763f2ad28139537c07692766aa8a03251aff24238a51640a), English/German readme files and seven 131076-byte firmware files. Archive timestamps indicate 1992–1993 binary dates, not independently authenticated provenance. The readme describes ASPI DOS operation, configuration/emulation settings and automatic programming, explicitly warns against interruption, and says interrupted programming requires Tandberg reinitialization. No documented emergency recovery mode.

All seven images independently pass both table-driven and bitwise MSB-first CRC32 (poly 140a0445, initial ffffffff, no prefix or final XOR), over the actual first 131072 bytes, matching the big-endian trailer. Full-file residue is zero for each:
| Image | CRC | Header revision |
|---|---|---|
| WEP.BIN | bd630f33 | 04X8 |
| S104_08.BIN | bd60f515 | 0408 |
| S105_10.BIN | 7b15d646 | 0510 |
| S105_17.BIN | b87b2e35 | 0517 |
| S204_08.BIN | 15f170fd | 0408 |
| S205_10.BIN | 2908fe4f | 0510 |
| S205_17.BIN | a865fb7f | 0517 |

These provide the independent vendor-image CRC reference previously missing. They validate the convention used for experiment 1 on these distributions, not acceptance by revision 0801 or completeness of its logical readback. Their last payload bytes are populated, not uniform spaces; do not copy older firmware tail into 0801. There is no 0801 distribution here. Do not treat old firmware as electrically compatible with current board revision without evidence.

Static disassembly of the original 16-bit MZ executable (load image begins file 0x200, CS=0, IP=0; addresses here are code offsets) reveals a crucial alternative protocol. MICRO_UPLOAD at 0x5a1 uses four DOS reads of 0x8001 bytes into the same buffer and four mode-4 WRITE BUFFER submissions, offsets 0, 0x8001, 0x10002, 0x18003 (call sites 0x5d7, 0x614, 0x647, 0x67a). It then displays a programming message (approximately 20 sec) and sends mode 5 with zero offset and zero transfer length (0x691–0x6a5). Builder 0x133f sets opcode 3b, mode BH&7, ID zero, offset BL:CH:CL, length 00:AH:AL; ASPI submitter 0x11c5 sets transfer length AX. Thus all 131076 bytes including the trailer are already staged before save. This is different from both the early documented single mode-5 transfer and the newer TDkit final four-byte mode-5 transfer used in experiment 1. Older utility's staged procedure proves that staging alone is not inherently incompatible. Whether zero-length save vs four-byte save caused the hang is unresolved.

Main entry calls REQUEST SENSE, TEST UNIT READY, INQUIRY and MODE SENSE before first upload; error paths can bypass upload. At 0xa3–0xb3, passes filename DS:80cd (DS load offset 0x16d0+0x200=0x18d0; DS:80cd -> file 0x999d, wep.bin) to MICRO_UPLOAD before configuring and loading the selected standard firmware. WEP.BIN differs from S104_08.BIN at 9575 bytes; likely preliminary configuration microcode, exact function not established. No evidence that it is a standalone boot/recovery loader. Do not run the utility or its WEP stage on the nonresponding drive. Its ordinary flow requires working SCSI communication. No vendor binaries published, no executable run, no new device commands. Preserve archive privately and investigate BOOTUP read-only recovery first.
