# ZR02-G8: preserve active READ producer across ordinary errors

Offline checkpoint, December 3, 2026. Governed by CONTINUOUS_ACQUISITION_CHARTER.md. Do not burn or install. No hardware experiments, utility changes or EPROM replacement requested.

Stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Integrated G8 SHA-256 e2f30b9f06a7d80028ac2d66a4c82a7a8f1945c7ee2b0396473bdb44129b6727, 2553 changed bytes, new 215-byte extension F5C0–F696. Source commit 03bdf74, blob 0db6bbb6461d719f116458ff23e5f88e671c4fd7 verified against locally tested copy. Stock B7FE marker and vectors unchanged. No ROM binary committed.

## Host restart analysis and changes

- Stock 5DB8 sets 020C=FF and 020B=FF for ordinary error descriptors. 020B can cause the host to issue internal 02/04 at 61CE or 61EB via 8C91. BAAC consumes a pending command through 8EAD, exits with 83, and B8B9 can stop the transport. Separately, 5836/5867 calls 5685, moving READ state 1 to 5; next 5E78 reaches 8CEE and resets queues. Both mechanisms need addressing. G1 already handles its own tagged FE errors.
- ED3D (G1 ordinary-classification fallback): when live_no_command passes, set 020C=FD, clear 020B, preserve original ordinary-error classification result A=FF and stack; otherwise reproduce G1/stock fallback. Existing FE tagged classification unchanged.
- 585D/5864: accept FD as well as FE/FF. FD with scope D3=1, 6B=2, 0208=1, no 04CA=FE latch and no 020B request reports original internal medium-error code 22/V, skips 5685. A later full-buffer event does not in itself require resetting queued data. Other cases go to prior G1 completion; FE retains code 21, ordinary FF retains code 22 and stock state transition.
- 61CE/61EB: only suppress 02/04 if 020B and 020C are both FF and live_no_command passes. Mark FD and return V clear; original callers clear 020B and wait/continue. First READ/setup without error marker stays stock even if apparent producer state is live. Guard failure jumps to 8C91 preserving original registers/flags.
- live_no_command uses G4 live guard plus D2=0, D4&06=0, timer enabled, 83:20 clear, no FE stop latch, B2 valid/even within command ring, B2=AC and zero consumer slot. 8CEE initializes AC and B2 to B6; 8C91 advances AC and 8EAD advances B2. Pointer equality alone would be insufficient; require zero slot. Check and policy update with interrupts masked, restore incoming mask. These are software indicators, not proof of physical motor movement/DMA ownership. No new RAM allocation. Existing 81/83 handling, explicit reset and other non-read commands unchanged.

## Offline validation

50 standard unittest groups plus 27 integrated regression groups passed. G8-specific 7168 ordinary classification cases, 1344 enqueue arbitration cases, 90 completion cases, actual caller flag clearing/wait, tagged classification and six ordinary/tagged error-to-next-READ chains (including intervening 81/83 events). Actual 5E78 next-READ entry returns without 8CEE in these qualified chains. Prior applicable G2–G7 behavior rerun on actual G8. Stock enqueue fallback tests verify branch and exact inputs at 8C91 entry, not complete command queue hardware behavior. Restricted interpreter, no DMA, interrupt concurrency, motor or SCSI bus timing model. Harness, manifest and test output in delivered source package, not committed this step.

## Backpressure baseline from existing SS1 pass 2, no new tape motion

244 successful 32768-byte READs lasting <1 s: median 0.3927225 s, mean 0.393024 s, range 0.383226–0.423574 s; median command-only payload rate 81.48 KiB/s. 257 READ POSITION calls median 0.008273 s. Sum of medians implies about 79.80 KiB/s excluding journaling, other host overhead and stalls. This is a derived rough baseline, not an actual sustained physical streaming rate or proof of available buffer headroom. No new capture needed. Need trace ring configuration/capacity and 81 handling, quantify time budget, distinguish host-induced flow control from media recovery. Do not disable genuine backpressure.

## Remaining gates

G5 fail-stop and out-of-scope stock recovery remain reachable; ordinary-error guard rejection deliberately retains stock handling, B920 and B8B9 can still stop. Need prove no error-triggered mechanical restart in actual long-format acquisition; guard conditions and SCSI error propagation are not physically qualified. Exact gap position, native rewrites, interrupt latency/stack, DMA and ROM mapping/integrity remain open. Next task is integrated buffer capacity/backpressure and release-blocker audit, not further ZR01 tests or utility installation. Main unchanged.
