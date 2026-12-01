# Kerberos disposition batch

This batch covers the 14 Kerberos advisory IDs attributed to the app and PostgreSQL in the [recorded standard candidate](alpha-dispositions-batch-1.md#recorded-tuple-and-evidence). It contains 28 per-image records: 20 narrowly proposed component-absence decisions and eight open shared-library/scope decisions. None is approved, and no source-package finding is removed.

Tested source is `73c80026c67a138246fa4fc104ced0589042e0e6`; candidate SHA-256 is `a20c5bba213c98c81f7c64dff8e7c7f3f58c4b52bae8fb593787e5e97554ac46`; collection SHA-256 is `97c997642b3be3eb35868f11fc759f21e2863561cdee0ea20b6424096e0b473d`. The exact app/PostgreSQL digests and presence hashes are in the linked tuple table. The joined batch report SHA-256 is `c0a0fa3cd37b4870cd1ae699955b030ee61aa043b763120986ebc64ba9eedd04`.

Both images contain `libgssapi-krb5-2`, `libk5crypto3`, `libkrb5-3` and `libkrb5support0`, source version `1.20.1-2+deb12u5`. Their exact hashed package/file inventories and SBOMs contain no selected GSS-RPC, kadm5, KDB, KDC or kadmind component match. This distinguishes `libgssapi-krb5` from `libgssrpc`; they are different library components. It does not establish absence of shared Kerberos/GSS APIs.

## Component-specific proposals

Every row below is proposed separately for the app and PostgreSQL, using the matching image/source/presence/SBOM records. Each requires final-image confirmation and an explicit decision. The listed implementation must be absent, rather than only its server executable.

| Advisory | Primary scope | Proposed comparison |
| --- | --- | --- |
| [CVE-2026-112315](https://security-tracker.debian.org/tracker/CVE-2026-112315) | RPCSEC_GSS decode cleanup in `lib/rpc/authgss_prot.c`. | No GSS-RPC library/package or kadmind match. |
| [CVE-2026-112316](https://security-tracker.debian.org/tracker/CVE-2026-112316) | Administration RPC decoding in `lib/kadm5/kadm_rpc_xdr.c`. | No kadm5 library/package or kadmind match. |
| [CVE-2026-112317](https://security-tracker.debian.org/tracker/CVE-2026-112317) | KDB keytab lookup in `lib/kdb/keytab.c`. | No KDB library/package or KDC/administration component match. |
| [CVE-2026-112318](https://security-tracker.debian.org/tracker/CVE-2026-112318) | Policy RPC stubs in `kadmin/server/server_stubs.c`. | No kadmind or administration package match. |
| [CVE-2026-112319](https://security-tracker.debian.org/tracker/CVE-2026-112319) | Unbounded GSS-RPC XDR data. | No GSS-RPC library/package or kadmind match. |
| [CVE-2026-112320](https://security-tracker.debian.org/tracker/CVE-2026-112320) | GSS-RPC transport authentication-context cleanup. | No GSS-RPC library/package or kadmind match. |
| [CVE-2026-112321](https://security-tracker.debian.org/tracker/CVE-2026-112321) | AUTH_GSSAPI decode cleanup in `lib/rpc/svc_auth_gssapi.c`. | No GSS-RPC library/package or kadmind match. |
| [CVE-2026-112322](https://security-tracker.debian.org/tracker/CVE-2026-112322) | AUTH_GSSAPI client-list cleanup cost in the RPC server. | No GSS-RPC library/package or kadmind match. |
| [CVE-2026-112323](https://security-tracker.debian.org/tracker/CVE-2026-112323) | AUTH_GSSAPI RPC client-state retention. | No GSS-RPC library/package or kadmind match. |
| [CVE-2026-118380](https://web.mit.edu/kerberos/advisories/MITKRB5-SA-2026-001.txt) | Unverified service type in GSS-RPC protection of RPC arguments/results; kadmind is the primary affected component. | No GSS-RPC library/package or kadmind match. |

These are proposals about the official installed components in the recorded standard images. Adding an RPC/KDC/admin service, copied/static implementation, plugin, authentication overlay or unreviewed host mount invalidates the relevant comparison. The earlier loader report confirms ordinary Kerberos/GSS consumers in libpq and PostgreSQL, not the presence of GSS-RPC. An absent KDC alone is insufficient.

## Shared-library and insufficient-scope records remain open

| Advisory | App and PostgreSQL state | Required next evidence |
| --- | --- | --- |
| [CVE-2026-107364](https://security-tracker.debian.org/tracker/CVE-2026-107364) | OPEN. The Debian entry does not itself identify the precise affected implementation. MIT groups it among denial-of-service issues. | Match the exact upstream fix to installed code and consumers. Do not transfer an RPC-only absence proposal. |
| [CVE-2026-119079](https://security-tracker.debian.org/tracker/CVE-2026-119079) | OPEN. The identified ASN.1 implementation is in `lib/krb5`, which the images contain. | Review the actual decoder and supported authentication inputs, or remediate. The described KDC attack does not prove all shared-library callers unaffected. |
| [CVE-2026-71199](https://security-tracker.debian.org/tracker/CVE-2026-71199) | OPEN. The record concerns CAMMAC verifier checks; the broader MIT advisory includes KDC authorization-indicator behavior. | Establish exact library/server attribution and active authentication path before proposing a limitation. |
| [CVE-2026-71200](https://security-tracker.debian.org/tracker/CVE-2026-71200) | OPEN. Installed Kerberos/GSS libraries remain; the Debian entry alone does not distinguish the affected implementation. | Resolve the upstream patch and consumer/input boundary, or remediate. |

[MIT's advisory](https://web.mit.edu/kerberos/advisories/MITKRB5-SA-2026-001.txt) explicitly includes GSS application servers as well as KDC and administration services. Consequently, PostgreSQL's internal network or absence of a KDC does not close these four rows. The read-only collection context is not evidence that the running service cannot negotiate GSS.

## Remediation and acceptance choices

The Debian records identify fixed Kerberos source version `1.21.3-5+deb13u2` for trixie security and `1.22.3-1` for the newer suite, while the recorded bookworm `1.20.1-2+deb12u5` remains affected. MIT identifies upstream 1.22.3 as the combined fix release. Those version facts do not authorize mixing suites inside the current image.

Choose a supported base/package update or a separately reviewed compatible backport for included affected code. A base change requires a clean build, exact source/notices/scans, database TLS/authentication and migration checks, external member banking, readiness loss/recovery, encrypted restore/rollback and gateway media/ARI qualification. A proposed limited-profile decision requires actual final PostgreSQL/libpq authentication and loaded-library evidence, including unsupported overlays that invalidate it. No such active-path limitation is approved in this batch.

AT03 remains open until each final image's proposal is approved or its included code is remediated and requalified. This document changes no service, package, authentication policy or deadline.

The rows above describe the original baseline review. A later [compatible backport and exact-image qualification](kerberos-image-results.md) verified the CVE-2026-71199 and CVE-2026-119079 fixes in the app and PostgreSQL images, including real consumers and source/material collection. Original scanner rows remain retained against project-version packages; individual disposition and release approval are still required. This result does not clear the other Kerberos IDs or establish their component absence.
