# ADSI alpha qualification ledger

The feature freeze remains in effect. The proposed version is `v0.1.0-alpha.1`; publication requires the applicable release gates to pass on the immutable candidate. The [release program](alpha-release.md), [requirements](../spec/alpha-release.md) and [acceptance catalogue](../test/alpha-release.md) define the scope.

| Required outcome | Acceptance and evidence | Current state |
| --- | --- | --- |
| WP06 ARI recreation | Preserve current deadlines; collect categorical evidence for repeated real configuration changes and recovery calls. Explain the observed failure or record a reproducible blocker with diagnostics. | OPEN. [Linux recreation reproduced a connect-phase timeout](../status/alpha-wp06-ari-restart.md) while the gateway retained registration. Failure-only stack diagnostics are staged; root cause remains unresolved. |
| WP03 distribution | Inventory every distributed component; collect exact licenses/notices, matching source/build materials, SBOM, provenance, scans and reviewed findings. Verify hashes against the tested image set. | PARTIAL. Pinned image/runtime/module inventory and project source archive exist. Dependency corresponding sources and final scan review remain open. |
| Recovery | Encrypted state backup and restore to new volumes, including revisions, provider cache/budgets and PIN cooldown. Verify browser/SIP after restore and failed candidate rollback; record measured recovery time and backup age. | PARTIAL. [Actual standard-state restore and configuration canary passed](../status/alpha-recovery.md); final image rollback and remediated candidate rerun remain. |
| ShadyBank | Pin the released member API commit and release metadata; run the actual ADSI client contract against that source. | PASS. [Released contract pinned and actual HTTPS test passed](../status/alpha-shadybank-contract.md). |
| Final candidate | All selected checks run against exact immutable component digests; verify report, source and artifact hashes, publication gates and support matrix. | PARTIAL. Prior standard candidates passed; qualification changes require a fresh candidate. |
| Native graphical media and paid control | Companion-owned native and rating evidence for the exact coordinated tuple. | OPEN. Owned by CoinLine-emu and CoinLine; tracked independently from server qualification. |

Preserve the 20 ms server postroll and existing acknowledgment uncertainty safeguards. Native emulator changes and tests are outside this qualification run. Record each focused commit, actual command/run, observed result and remaining limitation before moving a gate.
