# Tandberg SLR5 external — qualification and draft tape recovery procedure

Status: purchased, not yet received or tested (2026-11-30). This is a proposed procedure, not a validated SLR5 capture method. Keep the existing TDC 4100 research separate.

## Specimen identification

Seller photographs show TANDBERG DATA, TANDBERG SLR5 EXT, Made in Norway, firmware label `FW: =09:38`, SCSI SE, two external 50-pin Centronics-style SCSI connectors, ID selector 0–7 (shown at 1), and an "Internally Terminated" sticker. AC label 100–250 VAC, 0.6–0.3 A, 50–60 Hz; grounded mains required. Rear fan and power switch visible. Firmware label likely means revision 0938; verify by INQUIRY. Actual internal mechanism, board revision, termination state and health are unknown. Preserve seller photos and full serial privately; record specimen as SLR5-01 in public notes. No seller photographs reproduced here.

## Compatibility and references

Tandberg [SLR (TDC 4000) Series Reference Manual, August 1997, 430508](https://bitsavers.org/pdf/tandbergData/430508_TDC_4000_Series_Reference_manual_Aug97.pdf), chapter 6, documents SLR5 read/write support for QIC-120, QIC-150, QIC-525, QIC-1000, QIC-2GB and QIC-4GB; compressed formats depend on model. SLR5 explicitly does not read QIC-24. Thus this is a promising alternate reader for our QIC-120 AS/400 media, not a universal replacement for older drives. Verify recorded format, not just cartridge shell or nominal capacity; never attempt QIC-24 on this drive. See also [IBM cartridge compatibility](https://www.ibm.com/docs/en/i/7.4.0?topic=solution-quarter-inch-cartridge-tape-unit-compatibility) and [Tandberg SCSI-2 functional specification, May 1997, 423042](https://www.bitsavers.org/pdf/tandbergData/423042_TDC_4000_Series_SCSI-2_Interface_Functional_Specifications_May97.pdf). Manufacturer table was available as indexed text; direct PDF retrieval failed. Exact revision 0938 behavior remains unverified.

## Stage 1 — arrival and empty-drive checks

- Inspect shipping damage, connector pins, rollers, head path and fan. Do not insert archival media before mechanical qualification. Clean per manufacturer instructions if necessary; avoid indiscriminate solvents or lubricants. Do not open the mains power supply.
- With host and drive powered off, connect to a compatible narrow single-ended SCSI bus. Use unique target ID; put internally terminated unit at physical bus end and verify termination at both ends only, with no extra terminator on this unit if internal termination is confirmed. Initially use one tape target, avoiding the failed 4100 and any duplicate ID.
- Start drive and host, record LED behavior and kernel discovery. No tape inserted, no concurrent backup service. On tape-archiving Ubuntu host:

```sh
lsscsi -g
sudo journalctl -k -b | tail -n 100
```

Identify the matching sg and nst nodes by H:C:T:L and sysfs; do not assume /dev/sg1 or /dev/nst0. Set these variables only after checking discovery, and save outputs in a fresh private qualification directory. Example placeholders:

```sh
SG=/dev/sgX
NST=/dev/nstX
sudo sg_inq "$SG"
sudo sg_turs "$SG"
sudo sg_read_block_limits "$SG"
sudo sg_modes --all --hex "$SG"
sudo sg_modes --page=1 --control=0 --hex "$SG"
sudo sg_modes --page=1 --control=1 --hex "$SG"
sudo sg_modes --page=1 --control=2 --hex "$SG"
sudo sg_modes --page=1 --control=3 --hex "$SG"
```

Check local sg3_utils availability (READ BLOCK LIMITS can alternatively use read-only sg_raw with the six-byte 05 00 00 00 00 00 CDB and six-byte allocation). Empty-drive TEST UNIT READY may legitimately return no media; unsupported pages/controls are evidence, not a reason to force them. If INQUIRY fails, stop and diagnose bus, power and termination. Save actual status, sense, timestamps, model/revision and kernel log. Do not issue vendor commands or firmware writes. Optional firmware/EEPROM readback is a separate later read-only investigation, only after checking exact model documentation; never assume the 4100 diagnostic buffer map.

## Stage 2 — qualify with expendable media

Use a mechanically sound, physically write-protected QIC-120 cartridge with a known-good independent capture, preferably AS/400-style variable records. Inspect belt, tape pack, leader and shell. Do not use unique SAVSYS volumes to test the mechanism. Observe loading and format recognition; stop if squeal, slippage, shedding, stuck transport or other abnormal motion. Do not automatically retension, erase, initialize or write. Record detected density and block mode with mt status and MODE SENSE. A cartridge label is not proof of recorded density.

The existing direct SG reader requests 32768 bytes, variable READ(6), SILI=1. The old 32 KiB limitation is verified only on the TDC 4100. Start with this request for comparison, provided block limits and known record sizes allow it. If the drive rejects it, or returns ILI, unexpected sense or inconsistent residuals, stop and investigate; do not truncate or assume next block alignment. Some older MULIC media contain fixed 512-byte records; treat those as a separate qualified workflow rather than forcing all tapes into variable mode.

### Retry control gate

The current scripts/tape2tap-sg.py explicitly restricts --read-retries to INQUIRY product TDC 4100. Do NOT pass that option to SLR5 or spoof its identity. Inspect current/changeable/default/saved error recovery page 01 and compare with the correct specification. A future small model-scoped helper should validate exact identity and page layout, require the retry field to be changeable, preserve every unrelated field, use volatile MODE SELECT PF=1/SP=0, verify full relevant readback and restore the original settings after tests. No firmware download or saved MODE SELECT. Probe minimum legal value with empty drive first only after establishing documented bounds; zero is not assumed supported and a configured retry is not a physical reread count. Record before/after page bytes and actual sense. Keep ECC and other recovery flags unchanged. If no safe low retry control is established, do not proceed to fragile media at unknown/default retry behavior.

## Stage 3 — first capture (healthy expendable tape only until qualified)

From a pinned checkout of the recovery repository, create a fresh output path; check node identity again after any reboot. Example assumes SG and NST are correctly set and the known test tape supports variable blocks.

```sh
cd ~/src/qic-tape-recovery
git rev-parse HEAD
mkdir -p "$HOME/tape-archives"
out="$HOME/tape-archives/SLR5-qualification-pass1-$(date +%Y%m%d-%H%M%S)"
if [ -e "$out" ]; then
    echo "Archive exists; choose a new path"
elif sudo mt -f "$NST" rewind && sudo mt -f "$NST" setblk 0; then
    sudo python3 -u scripts/tape2tap-sg.py "$out" --device "$SG"
    rc=$?
    printf 'Capture exit status: %s\nArchive: %s\n' "$rc" "$out"
fi
```

The reader opens the generic device read-only when no retry option is supplied. Rewind and block mode selection affect the drive and are not data writes. Verify configuration before capture; keep physically write-protected. Script exits 0 for observed EOD without medium errors, 3 for EOD with medium errors, 1 for other failure, 130 for interruption; its three-consecutive-empty-medium-error stop is not a spacing algorithm. It does not automatically space or restore drive retry settings. Preserve partial archives; do not automatically restart, rewind or issue SPACE after uncertain errors. Existing sense classifier expects certain fixed-format responses; new drive behavior may require extension with synthetic fixtures before use on rare tapes. A host timeout can also result in driver recovery; stop rather than reset/retry repeatedly. The existing script has a per-command timeout of 180 seconds, not a physical motion limit.

In another terminal, observe only the journal (no concurrent SCSI commands):

```sh
sudo tail -f /actual/capture/directory/capture.jsonl
```

After capture, validate offline (use sudo or appropriate read access if root-owned):

```sh
sudo python3 scripts/recovery_toolkit.py validate "$out"
sudo python3 scripts/recovery_toolkit.py inventory "$out/capture.tap" > "$out.inventory.json"
```

Preserve TAP, JSONL, suspect sidecars, original SHA256SUMS and separate configuration/log manifest. Hash all archived files after capture and record script commit, cartridge ID, density, read retry setting, duration, stop reason, any physical observations and exact device identification. Never publish private tape contents or unit-specific diagnostic dumps.

## Stage 4 — controlled damaged-media comparison

Advance only after the healthy test matches known logical records and filemarks, no unexplained residual/sense/framing discrepancies remain, and the low-retry method is validated. Next use an expendable tape with known read errors to verify preservation of partial payloads, post-error positioning, filemarks and EOD behavior. Document actual motion, including repeats within a configured retry cycle, using observation/video without disturbing the tape.

Then choose the least fragile previously captured damaged cartridge with a meaningful recovery target. Start with one supervised pass, minimum verified legal retry count, no automatic continuation. Do not initially use the mechanically exhausted 1989 SAVSYS volume 1. Stop on physical distress, persistent unexpected sense, transport errors, uncertain positioning, or three successive zero-byte medium errors; stop earlier if condition warrants. Preserve any output even when incomplete. Additional targeted reads need explicit review of the first pass and media condition. No blind repeated full passes. For targeted SPACE/continuation, validate drive-specific positioning and label anchors on expendable media first.

Compare with the original 4100 and 3660 archives using the same physical cartridge and logical file/record anchors, not raw read ordinal alone. Record good records, suspect records/bytes, zero-byte gaps, filemarks, EOD, elapsed time, retry settings, new verified payload bytes, conflicts and observed physical distress. A better good-record count does not establish completeness. Use recovery_toolkit compare --same-tape only with verified cartridge identity and validated input; reconstruct separately only where its conservative matching rules apply. See [toolkit limitations](RECOVERY_TOOLKIT.md) and [existing recovery process](RECOVERY_PROCESS.md).

## Qualification ledger

| Gate | Status |
|---|---|
| Seller identification and documented QIC-120 compatibility | Recorded |
| Arrival, board/mechanism identification and electrical setup | Pending |
| Empty-drive identity and supported mode pages | Pending |
| Known-good expendable variable-record capture and comparison | Pending |
| Safe volatile low-retry configuration | Pending |
| Damaged expendable media sense/residual and position validation | Pending |
| First archival recovery pass and offline comparison | Pending |

No hardware tests, configuration changes, firmware changes or recovery claims made for this specimen. Keep the SLR5 stock during qualification; the failed 4100 firmware experiment belongs to its own recovery branch.
