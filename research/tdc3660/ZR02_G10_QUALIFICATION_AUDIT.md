# G10 integrated qualification audit

Governed by CONTINUOUS_ACQUISITION_CHARTER.md. No additional ROM patches this checkpoint; the G10 image is unchanged (SHA-256 5c12556c5ac16feb7879a0fe1c25ace3cf267ed0ddf3fdf7538bbeb12b572d4d). No hardware tests, EPROM changes, capture utility changes, or binary commits.

## Direct control-flow audit

Rebuilt from exact original ROM SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. Decoded 36 overwritten stock ranges (62 original instructions, 76 replacements) and ten extension regions (1434 instructions), checked 420 explicit branch/call destinations and extension fallthrough boundaries, and all 21 vector words. Raw scan for direct absolute JMP/JSR, relative branch/BSR and bit-branch candidates into interiors of changed stock ranges found five candidates, all confirmed as operands using local instruction boundaries: 583D (583C BEQ), 58E2 (58E0 CLR extended), BC61 (BC60 CMPA immediate), BDCF (BDCE CMPA immediate), BE25 (BE24 CMPA immediate). No unresolved hits in this scan. This is not a complete stock ROM CFG or indirect-entry audit. Direct stock targets outside replaced regions not automatically verified as instruction starts. G10 correction B3AC -> F710 remains.

Abstract stack walk across 30 distinct extension entries reached from patched stock instructions: 3020 reachable abstract states, maximum local increment 11 bytes excluding stack within external stock subroutines. All exits have expected local stack delta, including stock PSHB recreated at B315 and 5E7D/5E88. Models balanced external calls and the BC32 RTS tail; does not prove hardware concurrency or arbitrary stock call chains.

## Native setup and interrupt audit

Extended the restricted interpreter to execute original 8721 (register 46 configuration) rather than trap its whole body. 192 modeled input combinations preserve A/B/X/Y, I-mask and stack, with register result (old & (~A & 3F)) | (B & A & 3F). 48 actual-layout integrated rearm cases execute 8721 and the existing BBED/8EE8 path, retain queue pointers and CC/CE sequence, restore stack and I mask. Maximum observed stack delta from 05FE including test return frame where appropriate is 15 bytes; 8721 standalone peak including return frame 8 bytes. Hardware register values modeled as RAM, timer 88C2 remains trapped. No full-cycle or DMA simulation.

Stock IRQ vector FFF2 -> 5585 dispatches via RAM 89 (BD34 for read); timer vector FFEA -> 555A via 86 (C027). Both wrappers increment/decrement 0100 and mask I before exit. Stock XIRQ vector FFF4 -> 564E invokes pointer 008D then RTI. Motorola M68HC11 reference manual describes nine-byte interrupt frame and separate XIRQ mask: SEI only masks I-bit IRQs, not XIRQ. Source https://www.bitsavers.org/components/motorola/68HC11/1991_M68HC11RM_Reference_Manual_Rev3.pdf . 008D is cleared by C5E0 initialization and assigned handlers in other routines (e.g. C863, C8B6, D375); no proof of XIRQ inactivity in all scoped read states. Do not claim atomicity against all hardware events based on SEI. Need verify actual ISR enable/state, DMA ownership, and timing on hardware; no blanket masking changes.

## Tests and artifacts

64 standard groups and 37 additional integrated groups passed (101 total; includes three new qualification tests). audit_control_flow.py SHA-256 111c378f5ebc165d48c6fc60cef8317a9fb4628eade218eabea7a354c8185239; test_qualification.py 46d20b431f08e77c71a9fe3aa1d29dd238dfb094e7ba212af54d7cfffdad1b4c; CONTROL_FLOW_AUDIT.json d1c2aeccf88c1a3a51cb8e9b25e50cc1d4b87f188dc4e76975e47c5618cefc24. Delivered in source/test package, not committed here. Main unchanged.

## Release gate

No new alternate-entry defect found. G10 unchanged. Remaining concrete gates: verify executable FF-tail mapping and integrity assumptions, actual interrupt/DMA interaction and worst-case timing, and classify residual fail-stop and stock retry paths for initial long-format scope. A physical full-pass experiment is ultimately necessary; offline tests cannot establish motor motion or recovery yield. Avoid endless feature additions or demanding impossible offline proof. Do not request new ZR01 captures or peripheral utility work. Consolidate a single experimental candidate only after documenting static risks and explicit hardware acceptance/abort criteria; do not claim universal recovery or physical validation from this audit.
