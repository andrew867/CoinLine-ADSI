# Compatible Kerberos remediation

Prepare a separate candidate for CVE-2026-71199 and CVE-2026-119079 without changing the frozen baseline or nominated services. Actual negotiation in the baseline accepted a GSS encryption request, so ordinary SCRAM authentication does not establish GSS absence. The change is limited to the affected dependency and its source/notice packaging.

| Tranche | Work | Exit gate |
| --- | --- | --- |
| K01, source and baseline | Retain the exact installed Debian source version and descriptor inputs. Compare publisher fixes with the patched Debian tree. Check strict patch applicability and reproduce the relevant baseline behavior where feasible. | Exact source/input hashes and before-state evidence; no guessed compatibility. If already fixed, record that evidence rather than manufacturing a vulnerable baseline. |
| K02, package and ABI | Build the compatible backport separately. Preserve the installed library interfaces and dependency roles. Compare sonames and versioned exported symbols, then exercise real consumers. | Package/source identity, ABI comparison and loader checks pass. A conflict remains a recorded failure until resolved; no mixed-suite binary substitution. |
| K03, security and callers | Run the bounded component regressions, actual PostgreSQL/libpq authentication, verified TLS/external synthetic banking and startup/recovery cases. | Original assertions and deadlines pass on exact remediated images; negative controls remain effective. |
| K04, release binding | Retain corresponding Debian/publisher source, patches, build inputs, notices and exact image/package inventories. Recollect scans and bind narrowly supported fix dispositions. | The complete affected candidate workflow and source/notice checks pass. Original findings remain retained; no automatic approval or public binary publication. |

K01 passed its recorded source/input controls and bounded baseline behavioral reproduction. See the [source-check result](../status/kerberos-source-applicability.md) and [component results](../status/kerberos-component-results.md). K02 is partial: actual packages built and four-library interface checks passed, while real PostgreSQL/libpq callers and the complete upstream suite remain open. K03 and K04 are pending. The overall hosted component job failed; no runtime workflow or release promotion is qualified by these results.

If the narrow path fails, report the actual source/ABI conflict and evaluate the next supported option. A distribution migration is not the default response. No new application/provider, SIP admission change, acknowledgment deadline change, bank contract change or retained-ledger mutation belongs in this work.
