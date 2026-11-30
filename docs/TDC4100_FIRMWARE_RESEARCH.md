# TDC 4100 firmware research — revision 0801

Status: experimental, read-only firmware analysis; no firmware changes or RAM writes performed. Purpose: reduce unnecessary physical rereads and explore gentler tape transport for fragile QIC media. Findings apply to the tested TANDBERG TDC 4100 reporting SCSI-2 revision 0801, not every model or revision.

## Primary references

- [TDC 4100 Series Reference Manual, June 1991](https://www.bitsavers.org/pdf/tandbergData/TDC4100/6009-1_TDC-4100_Series_Reference_Manual_Jun1991.pdf), sections 3.6.4 and 7.3.
- [TDC 4100 SCSI-2 Interface Functional Specification, August 1991](https://ftpmirror.your.org/pub/misc/bitsavers/pdf/tandbergData/TDC4100/6047-1_TDC-4100_SCSI-2_Interface_Functional_Specification_Aug1991.pdf), section 15.3.
- [SLR (TDC 4000) SCSI-2 Functional Specifications, May 1997, publication 6047-6](https://bitsavers.trailing-edge.com/pdf/tandbergData/qic_tape/4000/423042_TDC_4000_Series_SCSI-2_Interface_Functional_Specifications_May97.pdf), sections 20 and 32. This edition explicitly covers firmware 8.06; the actual tested revision is 0801. Do not assume all commands or details are identical. PDF page image retrieval failed during the follow-up; the accessible text and hardware evidence are the basis here.

## Verified acquisition

Board photographs identified an AMD Am28F010 flash (128 KiB) and a Motorola MC68HC11F1 CPU. No removal of the chip was necessary. With the drive idle and empty, READ BUFFER (0x3c) mode 3 buffer 6 returned descriptor 00 02 00 04. Mode 2 returned 131076 bytes twice, identically. The first descriptor attempt reported Unit Attention after power-on; repeating it succeeded.

Full readback SHA-256: `10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a`. Last four bytes: 2f46b5fd. Treat as a firmware image with trailing checksum, not a validated restorable image. Keep original dumps and unit-specific data privately, immutable and independently backed up; do not commit them.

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

These are the only exact unprefixed extended CMPA $2013 byte-pattern hits in the 128 KiB image. An indexed or indirect reference could be missed. In the two unsigned comparisons, a counter equal to or greater than the limit takes BCC, so with limit zero even counter zero skips those increments. This is promising evidence against underflow at these specific sites, not proof that zero prevents all physical rereads. Earlier motion, alternate paths, $38ca equality and MODE SELECT validation remain unresolved. Do not patch on the basis of these findings alone.

## Firmware layout and integrity

Both 64 KiB halves begin with the same revision header (0801, 4200). There are 4200 identification strings at 0x03a00 and 0x13400. A common firmware family is plausible; exact role of halves and address mapping are unknown. A 64-byte table matches at 0x0f9c0 and 0x1f3c0; do not assume it is an interrupt vector table. The end of the first 64 KiB is erased and the end of the second contains spaces; neither provides a conventional reset vector as captured. A flat 64 KiB CPU mapping is therefore not established.

The previously identified candidate CRC polynomial is 0x140a0445 (normal representation). For the complete first 131072 bytes, unreflected CRC with initial zero produces d7b6c966, initial ffffffff produces dde97ecb; reflected variants produce 6345a011 and d6a85a41 respectively (no final XOR). Neither these nor their complements or byte reversals match the stored value. CRC implementation/coverage is open. This does not undermine the identical readbacks, but does prevent claiming a verified reinstallable image.

## Physical tape speed

The 1991 reference manual lists 96 IPS for QIC-24/120/150, 120 IPS for QIC-525, and 53.33 or 80 IPS for QIC-1000. Mode header byte 2 low nibble encodes the requested speed (0 no change, 1 low, 2 high). Baseline byte is 0x10; matching bytes occur at EEPROM offset 0x015d and external RAM offsets 0x092f and 0x0a4b. This does not prove physical speed changes for QIC-120. Capstan speed and read-channel clock must be compatible, and lower speed may reduce signal amplitude. A future physical comparison should use expendable write-protected media, controlled motion measurement, and the same density and error settings; never test first on irreplaceable cartridges.

## Next work and guardrails

1. Trace callers and control flow surrounding the three comparison sites, the counter reset sites and mode-page validation. Establish whether each recovery path performs motion before checking its limit.
2. Verify exact ROM address/bank selection and inspect actual startup/reset mapping. Determine CRC routine and coverage rather than guessing a replacement checksum.
3. Investigate documented WRITE BUFFER mode 2 restrictions in section 32.4 for this exact firmware family. READ BUFFER support does not imply arbitrary RAM-write support. No diagnostic writes, EEPROM writes or flash downloads are authorized by this research note.
4. Establish a recovery route independent of a functioning SCSI command dispatcher (hardware bootstrap or external flash programming), before any persistent change.
5. After these gates, consider a no-media, nonpersistent zero-limit experiment if a supported safe mechanism is established, followed by expendable write-protected test media. Verify actual motion and medium-error handling, not merely MODE SENSE acceptance. A zero limit must not alter normal reads, writes, error correction or positioning unexpectedly.
6. Only then investigate experimental speed control and read-channel timing.

No original firmware, EEPROM, RAM dumps, or tape contents are redistributed. No hardware test of zero retries or slower QIC-120 has yet occurred.
