# TDC 4100 external flash restoration — physical mapping investigation

Status: offline analysis, November 30 2026. Original drive no longer responds after experiment 1; no new hardware I/O. No validated programming image yet. See [firmware research](TDC4100_FIRMWARE_RESEARCH.md), particularly final failure report.

## Exact specimen

Reopened uploaded 131076-byte original; SHA-256 10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a. Startup sum over original four known ranges excluding stored checksum is 009edf88, matching stored word; transfer trailer 2f46b5fd. Do not substitute experiment 1. Original binary and EEPROM remain private.

## RAM flash loader

Bank B $f001 (file 1e401) masks incoming X with 01fc, waits for transport stop ($7017), disables interrupts and calls $1742. At $f01d it sets SP=3fff, X=1004, Y=2000 and D=156e-1004, calls $4873, then sets X=156e, D=19ce-156e and calls $4873 again. The helper copies exactly D bytes from X to Y, incrementing both. Combined 2506 bytes relocated to RAM 2000..29c9 (delta 0ffc), followed by fill of 29ca..3fff with 20 and JMP 2000. This identifies the original RAM programming code rather than interpreting its absolute JSR targets as ordinary bank B ROM.

Relocated entry calls 20c4 (ROM source 10c8), 21d3 (11d7), 22bc (12c0); relevant programming byte routine 226e (1272) writes 40 to 8000 then A to indexed destination, waits using EEPROM-derived delays, writes c0 to 8000 and compares indexed byte against requested value. Erase path 20c4 includes 20 command twice at 8000 and erase verify path. These are consistent with AMD parallel flash command definitions. Do not run these routines as diagnostic probes. Exact source bytes inspected in original image; not executed in emulator or hardware.

## Four-window traversal

Relocated 230d (source 1311, file 10711) bytes:
`8c ff ff 27 04 08 0c 20 0f c1 03 27 0a 5c bd 23 26 ce 80 00 0c 20 01 0d 39`.
Increments X until ffff, then increments selector B (unless already 3), calls 2326, resets X to 8000. Final ffff with B=3 returns carry set.

Relocated 2326 (source 132a, file 1072a):
`36 37 c5 02 26 05 15 08 20 20 03 14 08 20 c5 01 26 07 c6 40 f7 04 3b 20 04 5f f7 04 3b 33 32 39`.
B bit1 selects direct register 08 mask20; B bit0 selects latch 043b value 40 or 00. B is preserved. Thus four 32768-byte programming windows are traversed (selectors 0,1,2,3). The two controls' physical electrical address mapping is NOT proven. Do not assert A15/A16 assignment or polarity, and do not assume ordinary CPU memory mapping equals programming-window mapping.

The 21d3 routine initializes destination X=8000/B=0 and uses data-buffer helper 2958 (source 195c) to read with X:B addressing; it saves the updated source pointer, retrieves destination pointer, skips ff bytes, calls 226e for other bytes, and advances destination through 230d. This supports a sequential transfer-buffer programming order distinct from the normal CPU memory readback windows. A physical dump is required to confirm address translation.

## Metadata staging

Bank B 1742 constructs three X:B pointers in a stack frame. Source X is original X+0200 (CRC trailer), destination X values original X+0020 and original X+0120. With standard base X=0 these represent byte addresses 20000, 02000 and 12000. B low byte is preserved. Four iterations of 17bd read one byte via 195c, then write the same A to both destinations via 1976, preserving/incrementing the three pointers. Then source pointer resets to original X:B and loop repeats 45 times. The two subsequent writes of ff target original source start and its next byte; these are already ff in the specimen. Thus the code inserts trailer followed by 45-byte header at 02000 and 12000 before entering the programming path. These are staging-buffer offsets, NOT proven chip offsets. Original SCSI export has ff in both destination regions and identical first 45 bytes at 0 and 10000. Inverse metadata readback from overlapping CPU $2000 via $488d was previously documented. Search raw dump for CRC+header and header individually, allowing partial corruption; do not presume both copies intact.

## Readback overwrite

Reopened bank A $4c39: in each iteration fill 1000 bytes at base, add 8 to X (units of 256 bytes), copy 0600 bytes starting CPU 0800 via 4838, add only 2 to X, copy 1000 bytes starting CPU 1000. The latter overwrites 0400 bytes of the earlier copy. Next add 10 to X, fill 2000 bytes; add 20 to X and copy c000 from CPU 4000; add c0 to X for next bank. Thus second iteration base fa00, not 10000. The surviving CPU 0800..09ff ranges are export 00800..009ff and 10200..103ff. CPU 0a00..0dff contents from initial copy are not retained by this export (whether they contain unique flash bytes or are holes/mirrors remains unknown). Total known six window lengths 107520, of which 100778 are non-ff for this specimen. The trailing 3072 bytes at 1f400..1ffff are 20; prior hardware marker test proved at least first 16 of them volatile. Do not silently fill missing ranges, normalize padding or strip CRC and flash.

## Comparison and restoration gate

When a programmer arrives, verify exact chip marking/package against original datasheet and supported device algorithm; confirm correct adapter and 5V/12V capability, pin orientation and programmer's read voltage. With board unpowered, prefer removed chip/socketed access; do not power board through programmer. Read the failed chip at least twice independently, save exactly 131072 bytes each, compare SHA-256 and bytes. Do not erase even if apparently blank. If inconsistent, check contact, adapter and device selection; stop before programming. Prefer a spare compatible chip for eventual restoration. A known-good matching 4100/4120 chip dump plus its own SCSI export is stronger validation than failed-chip evidence alone; do not presume cross-model compatibility or swap calibration/EEPROM.

Comparison utility ranks CPU-linear and export-linear candidate mappings under all 24 permutations of four 32 KiB regions, scores non-ff known bytes separately, searches exact code anchors and metadata sequences. It cannot discover every arbitrary address/data permutation and erased/corrupt regions provide no positive mapping evidence. Synthetic tests on exact original-derived known windows with a permuted CPU-linear and identity export-linear arrangement both ranked the intended mapping first (100778/100778 informative matches). No physical flash dump available. No candidate programming image generated. A unique mapping of surviving bytes, reset vector locations and metadata, plus defensible treatment of unobserved regions and verified original startup checksum, are required before constructing a derivative. Obtain known-good donor/readback pair if failed chip is too damaged. Keep original flash, SCSI export and EEPROM immutable.

Priorities: read failed chip, compare, corroborate wiring/quarter order, determine what remains unknown, then decide if original firmware restoration image can be justified. Do not resume zero-retry modifications until independent recovery demonstrated.
