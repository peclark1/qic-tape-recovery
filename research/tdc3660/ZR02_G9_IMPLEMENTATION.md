# ZR02-G9: queue geometry and rearm audit

Offline checkpoint. Governed by CONTINUOUS_ACQUISITION_CHARTER.md. Do not burn or install. No hardware or capture utility changes.

Stock SHA-256 94db7bead17538a87b6f1b300b3111cb6ff0ec280cd4ad0de8a1453582b44fae. G9 SHA-256 0f1b490cff889bc7d380e973667bdda28fffee2177c30a7f7d9198def3fc95fa. 2652 changed bytes. Extension F6A0–F702 (99 bytes). Source commit 6ccc6e3; GitHub blob 980e24608d3ca30b3fb26e8b62dbd26a6898c5c6 verified against local tested source. No ROM binary committed.

## Changes
Four existing G6/G7 rearm guard calls at F405/F430/F458/F555 redirected through G9 wrapper. Reject 04CA=FE, 83:20, ring length outside even 12–240 bytes or above configured 0060, inconsistent inclusive last-slot boundaries for either ring, A4 outside data ring or odd, B2 != AC. Existing G6 guard still checks scope, current free descriptor, space, and zero command slot. X preserved, no new RAM, existing interrupt mask. No proof of DMA ownership. Corrects missing guard constraints; does not add a new forward recovery path.

## Native buffer capacity
Stock B600–B603 = 0040 0040, loaded into 0060/0062 at 53A2–53AD. Stored configuration, not actual hardware measurement. 54BB clamps both to 00F0; 8DCA sets active 0062 to twice requested count capped by 0060. 8D8B initializes descriptor/command ring bases 0600/0700, last slot base+length-2. 8EE8 publishes D and advances when X nonzero; returns V on occupied next slot or modular distance to A4 <=10 bytes. In initially empty default ring it posts 27 descriptors before V set: nominal 13.5 KiB, ~166 ms at measured 81.48 KiB/s command-only baseline. Actual headroom depends on occupancy, control slots and hardware. 8F26 checks B8 slot and distance >10, advances B8 on success; B312 calls it before restart. No arbitrary capacity increase, no global backpressure bypass.

## Validation
55 standard unittest groups and 33 integrated regression groups passed. G9: 18470 stock descriptor posts across rotations of five hypothetical ring lengths; 32 actual G3 producer-full and stock 8F26 sequences at default layout (consumer A4 advance modeled); 240 malformed geometry/pending state rejections; 48 native rearm cases with actual ring bases and reset SP=05FE. Prior rearm fixture now initializes AC and 0060; added TST indexed to restricted interpreter. Fixed new test inputs after initial failures: descriptor is D, not X alone; B status must be freshly sampled for each producer event. No physical motion, DMA or interrupt concurrency simulation. Test harness and manifest delivered in source package, not committed here.

## ROM and stack
5052 LDS #05FE, earlier harness used 1FFF. G9 local observed maximum stack delta 15 bytes in 48 tested rearm cases, hardware-facing routines trapped; not worst-case stack proof. E94F checks A55A at B7FE, not demonstrated full-ROM checksum. Original FF run ECA5–FFD5; unused contiguous tail F703–FFD5 (2259 bytes). Original vectors and marker preserved. Executable mapping on physical hardware remains unqualified.

## Remaining gates
G5 fail-stop and stock fallback reachable. B8B9/AEC4 remains valid flow control, no demonstration full-buffer recovery avoids reverse motion. Next firmware task trace 81 restart through B312/B82D/9BB6 and quantify IRQ/stack/DMA constraints. Actual ROM mapping, gap address provenance and exact alignment remain unresolved. Do not increase buffer capacity without evidence or expand peripheral scope. No new ZR01 capture or utility work. Main unchanged.
