# Don’s contributed AS/400 tape recovery methodology

December 1, 2026

Don contributed two private research archives and worked examples from the recovery of early OS/400 software. His **tape-restore** research combines imperfect physical reads of one cartridge. His **tape-repair** research starts with a damaged recording and evaluates other saves, releases, duplicate objects and installed disks. Don identified the recurring displaced-sector signature and developed a fragment-tail inventory, two-sided donor checks and tape-to-disk matching. This project’s implementation was written independently. The contributed source, example media and detailed diagnostics are held privately.

## Align physical acquisitions before interpreting flags

Keep original captures, SCSI journals, sense, residuals and suspect payloads together. Confirm physical cartridge identity, IBM volume and file labels, filemarks and declared block counts. Record drive model, firmware, SCSI mode, request size and retries.

Use unique byte-identical successful reads as anchors in both acquisitions. They must occur in the same order within a labelled file. Repeated zero-filled or formatted blocks can occur at many positions. Bracket the affected runs and reconcile fragments against observed lengths and declared counts. A complete alternate read can establish an original compressed length, while strict SCB expansion can test a candidate boundary. A damaged SCB block can still pass and a damaged raw block can have exactly the expected length.

Retain gaps, surplus bytes, overlaps, and conflicting successful reads. The project’s existing journal-aware G1749 alignment admits separately located exact fragments and exact good-status prefixes through a recognized block boundary. Unplaced payload has its own provenance. Compare fragments with independent successful reads at the corresponding logical coordinates. Whole-fragment statistics require complete independent byte coverage.

## Characterize the Tandberg TDC 4100 read failures

Don observed that a medium-error fragment often contains a valid prefix and wrong data confined to the final 512 bytes. This tail frequently equals stored data exactly 1,024 bytes farther along the original stream. The internal firmware mechanism is unresolved. A stale buffer or drive recovery behavior is a hypothesis. Different capture geometry, drive firmware and tape formats need independent validation.

The private reference replay reproduced Don’s three-read G1749 example. In its chosen cohort all **198** flagged fragments were wrong, with changes confined to their tails. It assigned **173** tails to +1,024 and found **0 / 2,498** control matches on this run. All **153** tested unflagged fragments agreed. The reference draws 20 pseudorandom positions per eligible anchor bracket, then requires an in-range comparison and nine or more distinct bytes in the first window. It seeds the generator after the draws, so the sample is unpinned. Its histogram selects the first occurrence in a local search window, which can differ from checking the exact +1,024 position.

The independent journal audit used agreeing good-status bytes from other passes and compared the configured displacement directly. Of **230** fully comparable flagged fragments, **215** differed and **192** had confirmed +1,024 signatures. All 215 changes fell inside the final 512 bytes. Fifteen flagged fragments agreed at their aligned coordinates, including eleven whose contents also equaled the displaced window. The remaining cases included an extra overlapping read in QFILEIML. All **12,921** fully compared good-status reads agreed. Ninety-five flagged reads lacked full independent truth and six could not be fully placed.

Deterministic controls compared independently supported 512-byte windows on a file-relative grid at +1,024. **123 / 139,747** higher-diversity pairs and **40,918 / 43,060** low-diversity pairs matched. Repetitive physical data can produce an exact displaced copy. Classify a model match in an unresolved tail as a candidate. Confirming that signature requires independent original bytes at the target and later coordinates and an actual difference at the target. Track unavailable shifted windows separately. The 512-byte tail and 1,024-byte displacement are configurable.

## Report physical coverage, damage and repairs

G1749 has **93,638,190 / 94,007,938** original stored payload bytes supported by successful reads, leaving **369,748** without that support. Don’s **33** entries represent modeled tail windows in his chosen merge. He classified **seven** as patched in M2 and **26** as remaining, including suspect windows carried forward as experimentally replaced compressed blocks. A single compressed tail can affect a much larger expanded range.

| Evidence | Reporting unit |
| --- | --- |
| Directly supported original | Original stored byte ranges, read identifiers and hashes. Record any conflicts separately. |
| Unverified bytes in a flagged fragment | Original stored ranges, including prefixes when independent successful reads are absent. |
| Confirmed corruption or displacement | Stored ranges with independent proof of a different original value. Record evidence for the displaced copy separately. |
| Suspected tail damage | Model-derived stored windows, including unavailable displacement checks and low-information contents. Retain variants at the same logical coordinate. |
| Donor-supported replacement | Source image, object or module, coordinates, flank evidence, alternatives and before/after hashes. Keep successful original-read coverage as a separate measurement. |
| Speculative reconstruction | Inferred fields, grammar edits or cross-build substitutions and their holdout results. |
| Synthetic data | Explicit inserted ranges and purpose. |
| Unresolved original | Missing coordinates or ranges where the historical original remains unknown, including after a patch. |
| Functional result | Media identity, machine or emulator build, starting state, transfer and restore frontiers, exact exceptions and successful IPL or application tests where observed. |

The SIMH flag records a read observation or a derivative’s framing decision. Structural validity and a cleared flag supply no physical coverage by themselves.

## Find donors while preserving recording-specific content

Search successful rereads first, then repeated LIC modules, the same object saved twice, repeated structures, other SAVSYS cartridges and installed disks. Match diverse, independently supported sectors on both sides at one displacement. Check the donor center and both flanks, restrict the search to the appropriate object or module where the format allows, and retain every candidate in the search domain. Group identical replacements by digest and report disagreements.

Object name, class, size, code build and verified extent help identify candidates. Preserve valid per-save segment references, object headers, changed message text and release-specific fields. Don’s initial 1988 repair overwrote legitimate differences in the language file. His generic displaced-fragment heuristic also picked up repetitive headers. His OS/400 profile used object identity to reduce those mistakes.

Recheck previous experiments when new physical evidence becomes available. Compare in the original stored domain for physical coverage and the expanded domain for the intended functional effect. G1749’s November 28 reread tested twelve prior SCB replacements and the earlier QSYS 11 directory reconstruction. An exact result can grade that particular experiment. Arithmetic patterns such as a 0x10 change need independently decoded IMPI field context and clean holdouts before they can justify additional repair.

## Map tape evidence to installed disk pages

Don’s diskpatch.py found 512-byte pages by content and neighboring sectors. His 1988 example described 28 differing tape sectors and 36 planned writes, including two LIC copies. The reference code can also plan a unique hit without flank evidence. Such matches are search leads.

The B10 ZuluSCSI images use 520-byte sectors. LBA n starts at n × 520 and its data starts eight bytes later. Compare expanded pages at the verified disk stride and use consistent displacement, segment maps, object identity and contextual bytes to find each resident copy. Relocation and per-invocation differences can change the page. Compressed tape tails need a verified expansion before page correlation.

For any later controlled patch, pin source and output disk hashes, geometry, originating tape manifests, LBA, object, context and header hashes, exact old and new data hashes and privately retained rollback data. Verify all preconditions read-only. Reject ambiguous identity, conflicting edits, overlap and geometry mismatches. A disposable copy can then be checked for the expected postimage, intact headers, unchanged ranges and complete rollback to the original hash. The present tools report matches and hashes.

## Separate functional and archival outcomes

An installer can read ahead of the object being restored and can write damaged bytes without a media error. Correlate guest exception evidence, command traces, transfer frontiers and disk contents. Compare the same starting state and configuration with a known-good control. Don’s Solstice investigation traced its stop to ordering between the **#RIINSF** request and the **#RIINSRV** task-ended notification. Debugger watches and pauses affected the result. The physical B10’s **QINSTALL 0619 / MCH1210** is a separate observation. The earlier pre-QSYS Solstice QINITT exception is separate as well. Don’s 1988 worked example also identified a restore-ordering problem after document indexes were restored with QUSRSYS.

## Utility inventory and project integration

| Contributed utilities | Role and project counterpart |
| --- | --- |
| simh.py in both archives | SIMH I/O. The project retains its strict length, pad, trailer and journal checks in recovery_toolkit.py. |
| profiles.py in both archives | Format profiles and object recognition. Use ibm_save_objects.py and retain explicit evidence for per-save exceptions. |
| inventory.py and tapescan.py | Integrity checks and label, fragment, object and difference inventories. Use recovery_toolkit.py, reblock.py and the case audits for project coordinates. |
| blocks.py | Assembly and fixed, mixed and SCB formats. Use the project’s strict SCB parser and established bracket lengths. |
| merge.py and tapemerge.py | Anchor and merge physical passes, then evaluate cross-recording substitutions. Reuse the journal-aware alignment and conservative provenance rules. |
| failmode.py and ledger.py | Characterize flagged tails and estimate remaining damage. The project measures original-byte coverage separately and applies deterministic controls. |
| donors.py and patch.py | Search and apply candidate replacements. The independent matcher retains multiple candidates and disagreement, and reports locations and hashes. |
| diskpatch.py | Locate installed pages and plan changes. The local B10 audit reports content-only and context-supported hits at the correct stride. |

The [toolkit guide](RECOVERY_TOOLKIT.md) has commands and regression coverage. The [recovery process](RECOVERY_PROCESS.md) covers acquisition. The [SCB guide](IBM_SCB.md) records the zero-count decision.
