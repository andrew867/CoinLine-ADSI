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

All four runtime libraries retained identical sonames, versioned exported-symbol sets and `DT_NEEDED` sets. The `libkrb5.so.3` file changed from SHA-256 `47b51d738881cbab3825dfcf8eb69fc64922a60d67609bb55b3f46e69276d572` to `d331c46b0004e0b1a2358076d25e7bebf95e83aaf803b4681dd67cc881ccae76`. The built `libk5crypto.so.3`, `libkrb5support.so.0` and `libgssapi_krb5.so.2` bytes matched the baseline. Real PostgreSQL/libpq and application workflow checks remain pending.

| Retained report | SHA-256 |
| --- | --- |
| Package, behavior, fixture and ABI report | `c5438aefb88d01eeb4d98c3408b3577f5a4b6a1164986fb82e11f4e799eb064b` |
| Pre-check resolver/process/resource observation | `fb73ab15b7faa4acefb145d24276302adec8c4bb84105094cdb89809d15c3f69` |
| Actual upstream failure log | `0c49f39d502e3380b7f945f50dca5d0d69eb1c772cf2197569a73eeda4ee442f` |

The reports are retained under `build/kerberos-hardening/hosted-v2/`. The qualification report intentionally records `upstream_checks_passed: false` and `runtime_workflows_qualified: false`.

The upstream `t_cccol.py` case starts its test KDC and then fails `kinit` with `Resource temporarily unavailable`. Its generated realm configuration points at the container hostname. The resolver observation shows that name missing from `/etc/hosts` and returning `EAI_AGAIN` in the network-isolated container. The next experiment adds only an explicit test hostname and loopback hosts entry, retaining external-network isolation, capability restrictions, assertions and deadlines. Its complete upstream result is pending.

The first hosted failure and the intervening local probe compile failure remain preserved. The latter exposed a duplicate feature macro and warnings in upstream inline headers; the corrected probe keeps its own `-Werror` checks and uses system include paths for upstream headers. No runtime Dockerfile, service, bank ledger, protocol deadline or admission policy changed. No package, library or OCI binary was uploaded by these experiments.
