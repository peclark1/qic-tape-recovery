# ZR02-G7 native rearm caller integration

Offline checkpoint, December 3, 2026. Governed by CONTINUOUS_ACQUISITION_CHARTER.md. Do not burn or install. No hardware experiments or capture utility changes.

Stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Integrated G7 SHA-256 dbd5799e47316c2868039b26ddbb9a9dc9e7d9e90108682867c06ec991bf1e04, 2337 changed bytes, new extension F550–F5BD (110 bytes). Source commit fd1bc35, blob 22af4aa0a0100a6d3dcf9f518db578c2fe24da1b verified against local tested source. Stock B7FE marker and vectors unchanged. No firmware binary committed.

## Implemented
- B9D3: after B9D0 calls BCA7, G6 rearm success A=82/V clear would otherwise be converted to E2/V set. G7 preserves scoped marker and returns to B972. B972 resumes B932 new-track search rather than prematurely completing. Non-marker and V-set paths retain stock.
- BA00: remaining BCA7 caller uses G6 duplicate initialization guard, as BB7B already did. Mostly unreachable in scope following G5 suppression of previous-track path.
- B920: before AEC4 recheck G6 guard and reuse native rearm when eligible; resume B932. Otherwise invoke stock AEC4. Uses same conditions as earlier BBE8, so after a BBE8 rejection it only helps if relevant state changed. No claim of removing all startup stops.
- B8B9 deliberately unchanged: 81 is posted on ring exhaustion at BF36, 83 also returned by BAAC/8EAD/BB6B when pending internal command consumed. B312 handles 81 via 8F26 ring-space check and acquisition start. AEC4 and 9C35 provide legitimate stop/flow-control functions. Do not bypass without distinguishing error-driven commands from required stops.

## Validation
43 standard unittest groups plus 22 integrated regression groups passed. G7-specific 512 startup native setups, 132 rejected startup states, 768 timer return/caller dispatches, eight original B9D0 -> BCA7 -> BBED -> B972 -> B932 paths, six duplicate setup cases and manifest replay. Applicable G2–G6 behavioral tests run on actual G7. Hardware-facing setup, time and boundary result modeled; no DMA, concurrency or actual physical motion simulation. Complete test harness delivered in source package, not committed.

## Remaining gates
G5 fail-stop and stock fallbacks still reachable. B920 fallback and B8B9 unchanged in unqualified conditions. Audit host command lifecycle and actual cause of producer starvation or full buffer; distinguish tagged and untagged error-induced requests. Investigate whether true full-buffer handling requires mechanical restart and quantify sustainable uninterrupted read throughput. DMA ownership, ISR cycles/stack, executable FF-tail mapping and full-ROM integrity remain unqualified. G3 first-observation policy may skip native rewrites, and tag does not convey exact missing interval. No claim of successful continuous full pass. No new ZR01 experiments; continue toward consolidated firmware. Main unchanged.
