# TDC 3660 continuous acquisition: agreed research charter

Agreed December 3, 2026. This charter governs subsequent ZR02 work and supersedes earlier experimental priority lists where they conflict.

## Primary objective

Test the hypothesis that multiple uninterrupted reads of a damaged QIC tape, with no error-triggered mechanical reverse/reread cycles, recover more independently corroborated original data with less unnecessary tape motion than conventional local recovery. Eliminate error-triggered reversal and restart in firmware, rather than merely issuing host READs after each error. Normal BOT acquisition, serpentine track changes, EOT, buffer backpressure and genuine transport protection are distinct and must remain correct.

## Agreed priorities, in order

1. Stop further ZR01 hardware experiments; keep installed EPROM in place until a justified next candidate is ready. No write/erase investigation as a prerequisite.
2. Reverse-engineer the error-triggered transport paths, prioritizing B8B9/AEC4, 9484 and BD34–BFFB. Establish state transitions, read-channel enable, buffer ownership, observed versus expected sequence and next-header synchronization. Distinguish error recovery from normal positioning.
3. Develop ZR02 to maintain forward acquisition through failed blocks, with honest error descriptors and resynchronization; do not globally disable shared transport routines, CRC checks or mechanical safeguards. Prefer one consolidated, statically reviewed candidate over incremental EPROM swaps. Preserve stock and ZR01 hashes and use a reproducible, hash-locked patch builder.
4. Adapt the fixed-block host acquisition tool so medium errors alone, including consecutive medium errors, do not end a pass. No automatic SPACE, rewind or retry of the same location. Preserve reported transfer, raw buffer, sense, residual and position; keep uncertain alignment separate from the verified TAP prefix. Bound actual no-progress/transport faults and end-of-data, and allow operator stop. Diagnostic first-error stopping must be opt-in rather than the experimental default.
5. With ZR02, perform complete independent passes on a mechanically sound damaged specimen (initial candidate SS1 R2M0 vol 1 of 3, G0235). Observe actual motion, distinguish track transitions and normal buffer stalls, and record any error-triggered reversals. No stock EPROM swap for comparison.
6. Compare cumulative recovery over passes: independently supported sector coverage, conflicts, alignment, gaps, time and observed reversals. Historical captures are indirect controls, not a controlled firmware A/B experiment.

## Evidence already sufficient to move on

ZR01 boots, reads fixed 512-byte blocks, handles normal labels/filemarks/residuals, and returns medium-error payloads. SS1 pass 1 stopped at READ 151 (9539 good-status blocks, 32 error-associated blocks). Pass 2 (256 reads) reported 15843 good-status blocks, 4 filemarks, 5 medium errors, 131 error-associated blocks; first three errors followed by successful reads of approximately 3.7 s and operator observed one reversal/restart per medium error. It stopped due to host consecutive-error policy, not established EOD. Raw pass 2 evidence needs alignment and integrity analysis; not a prerequisite to new firmware analysis. A successful status alone does not establish correct physical alignment. ZR01 has not achieved uninterrupted motion, and no controlled comparison proves it reduced physical retries. The known failed write experiments remain unresolved and out of scope.

## Drift prevention and acceptance

Every proposed experiment must state which unresolved question about eliminating error-triggered reversals or measuring cumulative recovery it answers. Do not repeat a demonstrated behavior merely to gather more examples. Prefer offline ROM tracing and saved evidence over additional physical motion or chip swaps. If an experiment is unrelated, defer it explicitly. Document any change to this charter before expanding scope.

ZR02 acceptance requires normal track/buffer/safety behavior, bounded forward resynchronization after errors, no error-triggered reversals during qualified passes, honest missing/suspect data reporting, and host continuation through consecutive medium errors. Measure the recovery hypothesis separately; the firmware need not improve yield to make the hypothesis test informative. A static patch is not evidence of hardware success. No original tape contents or firmware binaries in the public repository.

Current next action: static control-flow analysis toward ZR02. No additional ZR01 hardware commands requested.
