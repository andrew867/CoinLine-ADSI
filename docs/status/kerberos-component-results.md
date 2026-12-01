# Kerberos component results

The [hosted experiment](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46520775331) tested source `4fda2b3f872781a5748490f062ad0a7364e77879`. The overall job failed its upstream integration suite. The completed component results below are separate from that failure and do not qualify an application image.

The exact Debian baseline was `1.20.1-2+deb12u5`. Source preparation and package construction passed with the two pinned publisher patches, producing project version `1.20.1-2+deb12u5+coinline1`. The probes loaded the original baseline and extracted candidate package libraries from separate, asserted paths.

| Actual CAMMAC validator input | Baseline | Backport |
| --- | --- | --- |
| Valid keyed checksum | Accepted | Accepted |
| Corrupted keyed checksum | Rejected with bad integrity | Rejected with bad integrity |
| Valid unkeyed checksum | Accepted | Rejected with bad integrity |

| Actual authorization-data decoder input | DER bytes | Baseline reallocations | Backport reallocations | Backport sequence-array allocation |
| --- | --- | --- | --- | --- |
| 128 elements | 1,796 | 129 | 1 | One calloc |
| 256 elements | 3,588 | 257 | 1 | One calloc |

Both decoders returned every expected element and rejected the truncated and incorrect-tag controls. All five CAMMAC/sequence inputs matched byte for byte between baseline and backport; their hashes are retained. The remaining reallocation appends the terminating pointer. This result does not claim that the entire decoder performs only one allocation.

All four runtime libraries retained identical sonames, versioned exported-symbol sets and `DT_NEEDED` sets. The `libkrb5.so.3` file changed from SHA-256 `47b51d738881cbab3825dfcf8eb69fc64922a60d67609bb55b3f46e69276d572` to `d331c46b0004e0b1a2358076d25e7bebf95e83aaf803b4681dd67cc881ccae76`. The built `libk5crypto.so.3`, `libkrb5support.so.0` and `libgssapi_krb5.so.2` bytes matched the baseline. Real consumers were untested at this component stage; the later [exact-image result](kerberos-image-results.md) records their actual qualification separately.

| Retained report | SHA-256 |
| --- | --- |
| Package, behavior, fixture and ABI report | `c5438aefb88d01eeb4d98c3408b3577f5a4b6a1164986fb82e11f4e799eb064b` |
| Pre-check resolver/process/resource observation | `fb73ab15b7faa4acefb145d24276302adec8c4bb84105094cdb89809d15c3f69` |
| Actual upstream failure log | `0c49f39d502e3380b7f945f50dca5d0d69eb1c772cf2197569a73eeda4ee442f` |

The reports are retained under `build/kerberos-hardening/hosted-v2/`. The qualification report intentionally records `upstream_checks_passed: false` and `runtime_workflows_qualified: false`.

The upstream `t_cccol.py` case started its test KDC and then failed `kinit` with `Resource temporarily unavailable`. Its generated realm configuration pointed at the container hostname. The resolver observation showed that name missing from `/etc/hosts` and returning `EAI_AGAIN` in the network-isolated container. The later [network-fixture result](kerberos-upstream-network.md) retains this failure and the subsequent propagation diagnosis.

The first hosted failure and the intervening local probe compile failure remain preserved. The latter exposed a duplicate feature macro and warnings in upstream inline headers; the corrected probe keeps its own `-Werror` checks and uses system include paths for upstream headers. These experiments changed no running service, bank ledger, protocol deadline or admission policy. No package, library or OCI binary was uploaded.

The [configured-fixture run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46527906328) subsequently passed at source `807b0bedb02b89f05ba337d4cf90f81462d0fe3e`. It ran the original propagation case first and then the full configured upstream suite with the original 900-second bound. All four package payloads and baseline/candidate library hashes matched the earlier tuple exactly. Final component report SHA-256 is `060bbbc536646feb5104f3029d12f6a542873a852eb343f1c410595a3424d5b5`; upstream log is `63f8fcaf200ed257e016bafa0889aed85606cc077e5ef3ccd9c760551dd6a772`.

The upstream suite reports its own skipped cases for keyrings, optional OTP, LDAP KDB, HTTP proxy and cmocka dependencies, plus DNS/canonicalization-dependent cases. This is a pass of that configured suite, not every upstream feature. The [measured library receipt](../../deploy/krb5/qualified-libraries.json) binds actual artifact identities and grants no runtime or distribution approval. App/database integration was subsequently qualified on the [recorded image tuple](kerberos-image-results.md).

The common-builder [run 46532063388](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46532063388) passed at `8bd14f34197f5179ec7d05378fbf6083a6021c29` after the [test-realm isolation correction](kerberos-upstream-network.md). Its qualification report remained byte-identical at `060bbbc536646feb5104f3029d12f6a542873a852eb343f1c410595a3424d5b5`, including all four package/library hashes, security controls, fixtures and ABI results. The serial full-suite log is `c608a929875bbf19e67a8f9b8dc6d835a74a651ba0d2b82eb86ea6d068a92fbc`. Its producer manifest is `0d2b660a976445d78035c299ea637e83b092d548fafd65a3114b5d51bfb911bf`. These are retained under `build/kerberos-hardening/hosted-v7/`; runtime qualification remains false in that component report.
