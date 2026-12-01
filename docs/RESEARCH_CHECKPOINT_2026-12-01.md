# QIC Tape Recovery research checkpoint

The annotated `research-checkpoint-2026-12-01` tag records the validated default-branch commit and its AS/400 companion commit. This checkpoint records recovery research and test coverage.

## Reproduce the toolkit tests

Use Python 3.11 or newer. The standard-library suite creates its own labels, payloads and journals. It needs neither private files nor a tape device.

```sh
python3 -m unittest discover -s tests -v
```

The integration ran 37 synthetic tests locally and in GitHub Actions. Coverage includes SIMH framing, repeated IBM file identifiers, ambiguous fragment boundaries, retained flags, strict SCB parsing, copied-input rejection, validated acquisition journals, shifted-tail evidence, donor ambiguity and offline firmware primitives. [Workflow](../.github/workflows/recovery-tests.yml)

## Toolkit and research scope

| Area | Entry point |
| --- | --- |
| Acquisition and immutable capture journals | [Recovery process](RECOVERY_PROCESS.md) |
| Framing, reblocking and manifests | [Offline toolkit](RECOVERY_TOOLKIT.md) · [Fragment reblocking](FRAGMENT_REBLOCKING.md) |
| IBM SCB and save-object inspection | [SCB tools](IBM_SCB.md) |
| Don's contributed recovery methodology and independent Python implementations | [Evidence classes and controls](CONTRIBUTED_RECOVERY_METHODOLOGY.md) |
| TDC 4100 | [Read-only firmware audits and historical live experiments](TDC4100_FIRMWARE_RESEARCH.md) |
| SLR5 | [Provisional qualification procedure](SLR5_RECOVERY_PROCEDURE.md) |
| Dependencies | [Python, Linux acquisition tools and historical Hercules build](SOFTWARE_DEPENDENCIES.md) |
| Case-specific reconstruction and next research | [AS/400 checkpoint (project access)](https://github.com/peclark1/tape-recovery/blob/main/docs/RESEARCH_CHECKPOINT_2026-12-01.md) |

The firmware audits use a revision-specific private image. The ordinary tests exercise synthetic checksum and CRC behavior and foreign image rejection. Transfer CRC and independent restoration remain unverified. The live MODE SELECT and scratch WRITE BUFFER probes are retained at their historical revision. The SLR5 requires qualification before archival use.

## Starting references

| Remote reference | Commit before consolidation |
| --- | --- |
| `main` | `1f07d85e0449e235756715d9b181425d3f1c6ca5` |
| `feature/fragment-reblocking` | `76113deaebaf1088487fe89203132dbe182dc91a` |
| `research/tdc4100-firmware` | `08504dd815d6b6d01c3284693245161db1ef9168` |
| `research/slr5-recovery` | `7b76470583569aac06e1387b5f7c4c93021a40fb` |
| `feature/ibm-scb` | `a7060f63502cb08234f7b595c50706753ab7993b` |

The fragment and firmware PRs and the SCB promotion shared README conflicts. The integration retained the current project history and linked the promoted documentation. Existing research branch histories and the contributed-sector merge were preserved. [PR #2](https://github.com/peclark1/qic-tape-recovery/pull/2) · [PR #3](https://github.com/peclark1/qic-tape-recovery/pull/3) · [PR #4](https://github.com/peclark1/qic-tape-recovery/pull/4) · [PR #5](https://github.com/peclark1/qic-tape-recovery/pull/5)
