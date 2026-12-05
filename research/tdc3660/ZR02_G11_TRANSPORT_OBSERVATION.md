
# G11 transport observation — December 4, 2026

Supplement to ZR02_G11_FIRST_HARDWARE_RESULT.md. The operator reported: "The drive read forward to the end of the tape and reversed as expected multiple times. No evidence of reversing for error recovery".

Combined with 192 nonzero-payload FRU 21 medium errors before the volume trailer, normal next-READ timings at the three previously observed error locations, and recovery of EOV1/EOV2, this is the first observed full logical-volume pass meeting the project's continuous-acquisition transport objective. Normal serpentine direction changes were preserved. This is an operator observation, not an instrumented motor trace or proof of behavior on every cartridge. Terminal no-progress errors after EOV remain unresolved, and payload completeness and accuracy beyond the verified reference prefix require independent comparison.

Freeze G11 for the next independent pass on the same cartridge if mechanically sound. Retain raw buffers, journal and sense/position records. Compare and align payloads using independently corroborated data and IBM labels; distinguish missing, conflicting and unverified blocks from confirmed data. No new firmware changes, EPROM swaps, or public ROM binary commits at this checkpoint. Main unchanged.
