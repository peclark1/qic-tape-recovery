# Tandberg TDC 4100 revision 0801 — original firmware specimen

**Status:** provenance and expected digest recorded; binary deposit pending.

This specimen is intended to preserve the unmodified SCSI READ BUFFER (mode 2, ID 6) readback from a physical Tandberg TDC 4100 identifying itself as revision 0801. Two independent 131076-byte captures were byte-for-byte identical. The first 131072 bytes represent the reported microcode payload; the last four bytes are 2f46b5fd. The internal header identifies product 4200, revision 0801; the host inquiry reports 4100. Do not assume the file is a direct chip-programmer image or that it can be reinstalled through SCSI.

- Expected filename: `tdc4100-0801.bin`
- Size: 131076 bytes
- SHA-256: `10cf1a1d5dff53c74dfe91f17b88d26bcd27c1c78eb174ec207f331a9f41ed3a`
- Capture date: 2026-11-30 (archive timestamps).
- Source: physical drive, not a vendor-distributed download.
- Original firmware attribution: Tandberg Data; embedded third-party notices are preserved unchanged. Age and product discontinuation do not establish public-domain status. No redistribution license has been verified, and the project does not claim ownership or an open-source license for the binary. Confirm rights before public deposition.
- No device-specific EEPROM, RAM, or tape contents belong in this directory.

See [research notes](../../../../docs/TDC4100_FIRMWARE_RESEARCH.md) for the acquisition commands, limitations and restoration gates. Once a lawfully shareable original is placed here, use `sha256sum -c SHA256SUMS` in this directory and `python3 scripts/audit_tdc4100_0801.py firmware/tandberg/tdc4100/0801/tdc4100-0801.bin` from the repository root. Neither check validates the firmware's internal checksum or authorizes reflashing.

Keep the original file immutable. Any experimental derivative must be separately identified with its parent hash, exact changes, validation results and safety warnings.
