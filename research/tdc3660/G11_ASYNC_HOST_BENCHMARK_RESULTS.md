# G11: asynchronous persistence host benchmark

December 5, 2026. Same tape-archiving host and local SSD filesystem as December 4 baseline. Synthetic archives SYNTHETIC-async-20261205-074639.zip (v0.1.7, async, 512 slots) and SYNTHETIC-host-20261204-215355.zip (v0.1.6 sync). Both 800 simulated 64-block READs with 390ms READ and 8ms position delay and intentional error at 151. No tape access.

| Metric | Sync | Async |
|---|---:|---:|
| Mean inter-READ gap (ms) | 592.680 | 8.164 |
| Median (ms) | 14.295 | 8.155 |
| p95 (ms) | 1747.850 | 8.227 |
| p99 (ms) | 2757.189 | 8.322 |
| Maximum (ms) | 3223.639 | 9.172 |
| Gaps >50ms | 329 | 0 |
| Gaps >166ms | 318 | 0 |
| Elapsed first READ to last persistence/console (s) | 785.679 | 318.658 |

All 800 completed and durable; 0 undurable. Summary peak outstanding 2 (includes reserved in-flight slot), all 800 enqueue observations had one outstanding. No persistence failure. Enqueue-to-durable median 5.650ms, maximum 42.514ms at READ 20. Worker position journal persistence max 36.803ms. Max producer gap at READ 259, corresponding to max position command 9.069ms. All four async manifest checksums and 800 individual buffer hashes verified. Both ZIP CRC checks pass. Raw 26214400 bytes and TAP 4992000 bytes are byte-identical across benchmarks, every non-timing READ/position journal field equal. Expected summary read_limit exit_status 3 (synthetic benchmark wrapper treats completion as success). TAP remains trusted prefix only.

Important confound: SSD persistence in this morning's test was already fast (raw sync median 1.932ms, max 7.251ms); yesterday's multi-second latency condition did not recur. Do not attribute the whole cross-day improvement to architecture. The prior controlled 24-read injected 80ms-per-fsync comparison (development machine) isolates the software improvement: 333.610 vs 8.139ms median, all 24 persisted, peak outstanding 22. Recommend repeat paired synthetic stress on actual host using --inject-sync-delay .15 and --reads 800 (async only first; .15 per fsync intentionally slower than acquisition); queue capacity 512, expected backlog under capacity, verify gaps and full durability. Synthetic results do not prove pass3 cause or physical streaming. Prefer mechanically sound expendable write-protected media for first real v0.1.7 test, unchanged G11, manual rewind and --current-position --timing --async-persistence --blocks 64. Stop on abnormal transport; no further ROM changes warranted at this checkpoint.

v0.1.7 source and tests remain in previously delivered ZIP, not committed by this report. Main unchanged.
