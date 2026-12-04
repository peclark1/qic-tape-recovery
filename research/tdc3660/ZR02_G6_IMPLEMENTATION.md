# ZR02-G6: guarded native acquisition reinitialization

Offline development checkpoint, December 3, 2026. Follow CONTINUOUS_ACQUISITION_CHARTER.md. Do not burn or install. No hardware tests, capture utility changes, or EPROM replacements requested.

Stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Integrated G6 SHA-256 e725d835b1a17244ac7263dead724819f1dd3dafbfe3317a44cd2f0351c1b05b, 2214 changed bytes relative to stock. Extension F400–F54F, 336 bytes. Original B7FE marker and vectors unchanged. Source commit 6621558, blob f94550d60eb94edd2fb24d3c7f5c332660317725 verified against local tested copy. No ROM binary committed.

## Implemented
- BBE8: after BBBC original checks and BC33 C-clear branch, qualified moving long READ can initialize through BBED rather than return A=15/V. Stock fallback returns through BC32.
- BCCD: after BCA7 acquisition disable and last-track check, eligible residual path uses stock BBED, reports internal A=82/V-clear rather than G5 latch. BB7B recognizes scoped marker and skips duplicate BBBC initialization even if a producer event has occurred. B97A can continue on V-clear/non-83. Unqualified paths return to G5.
- B8A9: eligible disabled-channel new-track E3 path uses BBED and returns to B879. No change to EB or previously accepted CC/CE; otherwise G5 behavior.
- Guard checks existing scope, sensor-derived in-track state, no pending D2/BE, read handlers, both acquisition bits and timer disabled, active transport status, other flags. Checks BA within descriptor ring, aligned, zero word, more than ten bytes free by native distance arithmetic, and B2 inside command ring, aligned, empty. Assumes valid stock ring configuration; not proof of DMA ownership. Does not consume commands through 8EAD. No new RAM.
- Interrupts masked across guard and BBED; restore incoming I bit and stack. Native setup calls 8721, 8EE8, installs BD34/C027, refreshes E4/E0, enables acquisition. No explicit positioning call. IRQ latency, DMA quiescence, physical movement not tested.

## Validation
37 standard unittest groups and 16 integrated regression groups passed. G6-specific: 1024 native setup executions, 264 guard rejections, 288 duplicate setup arbitration cases, 256 new-track rearm cases plus three pending-event fallbacks, four BCA7 tests with modeled last-track result, two BCCD-to-BB75 chains and manifest replay. Actual BBED/8EE8 instructions execute. 8721 hardware-facing setup, time and C09E boundary result trapped/modeled. Integrated tests exercise applicable G2 consumer, G3 producer/marker, G4 event and G5 stop/terminal behavior on actual G6 image. Superseded expectations tested on original revisions. Test harness and manifest delivered in source package, not committed in this step.

## Transport audit and remaining gate
AEC4 calls 9C35, A87C, A114, 9A0F, A231; A231 clears 81:01 and waits for stop status in applicable cases. 9BB6 contains correction attempts with direction/position checks, AEC4 and own 042F counter. Both serve genuine positioning/backpressure as well as recovery; do not globally disable. BBED has no explicit positioning call. Normal 93DD and C09E last-track path preserved.

B920 can call AEC4 on an unqualified startup timeout before B8A9 sees E3; B8B9 still calls AEC4 for 81/83, which may correspond to legitimate flow control or internal command termination. Audit error-specific paths, not physical safeguards. Guard rejection retains G5 fail-stop or stock fallback as applicable; neither meets full-pass objective. Scope ordinary long-format READ. DMA ownership, IRQ latency and stack depth, ROM execution mapping/integrity, untagged consumer errors, latch lifecycle and exact gap/address provenance remain unresolved. Offline branch success is not physical proof. No more ZR01 captures or utility changes. Main unchanged.
