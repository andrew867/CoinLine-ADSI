# Included parser and system dependency batch

All 69 per-image records in this batch remain OPEN. They cover the remaining 22 advisory IDs in the recorded standard candidate, with exact installed binary/source versions joined to the original findings and hashed runtime-presence/SBOM records. The [tuple and per-image bindings](alpha-dispositions-batch-1.md#recorded-tuple-and-evidence) use tested source `73c80026c67a138246fa4fc104ced0589042e0e6`. Batch report SHA-256 is `6fa5fb4c7d7b28fd9e662d8a887b542aa295b2b4292624a31b3bd9a08f23b6cc`. No source-package match is treated as a proved exploit, and no input-path assumption is approved.

## Exact included source versions

| Source | Images with these findings | Recorded source version |
| --- | --- | --- |
| OpenLDAP | App, PostgreSQL | `2.5.13+dfsg-5` |
| TIFF | Terminal | `4.5.0-6+deb12u4` |
| SQLite | App, gateway, reference, PostgreSQL | `3.40.1-2+deb12u2` |
| libsndfile | App | `1.2.0-1+deb12u1` |
| gzip | All five | `1.12-1` |
| util-linux | All five | `2.38.1-5+deb12u3` |
| libxml2 | Gateway, reference, PostgreSQL | `2.9.14+dfsg-1.3~deb12u6` |
| libX11 | App | `2:1.8.4-2+deb12u2` |

## Primary scope and decisions required

| Advisory | Specific affected path or precondition | Required decision/evidence |
| --- | --- | --- |
| [CVE-2023-2953](https://security-tracker.debian.org/tracker/CVE-2023-2953) | OpenLDAP `ber_memalloc_x()` allocation/error handling. | App and PostgreSQL retain the library. Inspect actual libpq/server LDAP consumers and authentication configuration, or choose a supported fixed OpenLDAP package/backport. The record identifies fixed `2.5.16+dfsg-1` and later supported-suite packages. An internal database URL alone is not library absence. |
| [CVE-2023-52355](https://security-tracker.debian.org/tracker/CVE-2023-52355) | TIFF raster/scanline sizing can exhaust memory for a crafted image. | Terminal remains OPEN. Establish whether TIFF input can reach the actual decoder and enforce caller/resource limits where applicable. The vendor resolution includes documentation rather than a general code fix; a version bump alone does not prove bounded decoding. |
| [CVE-2026-12912](https://security-tracker.debian.org/tracker/CVE-2026-12912) | PixarLog decoding with particular output format and stride. | Terminal remains OPEN. Confirm compiled codec and caller inputs or remediate; the record identifies fixed trixie source `4.7.0-3+deb13u3` and newer `4.7.2-1`. PCMU negotiation does not remove a linked TIFF decoder. |
| [CVE-2026-36849](https://security-tracker.debian.org/tracker/CVE-2026-36849) | Large TIFF SamplesPerPixel tag. | Terminal remains OPEN. Review actual tag limits/decoder exposure or a supported fix; trixie remains affected in this record, unlike the preceding PixarLog row. |
| [CVE-2025-7458](https://security-tracker.debian.org/tracker/CVE-2025-7458) | Crafted arbitrary SQL with many ORDER BY expressions. | Four included SQLite images remain OPEN. Confirm every actual SQL entry point and library/build identity. Bound cache statements support only a specific source observation; do not transfer it to Asterisk or database tools. |
| [CVE-2026-11822](https://security-tracker.debian.org/tracker/CVE-2026-11822) | Malformed FTS5 leaf page during MATCH, with FTS5 enabled. | Check exact build options, FTS schemas and database/import inputs in each included image, or remediate. |
| [CVE-2026-11824](https://security-tracker.debian.org/tracker/CVE-2026-11824) | FTS5 continuation-page metadata underflow during MATCH. | Keep separate from the leaf-page case; check actual implementation/build and corrupted-database admission, or remediate. |
| [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | FTS5 detail=none row-list merge with negative rowids and prefix MATCH. | Establish whether that implementation and schema/input path exist; retain OPEN until verified or repaired. |
| [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | FTS5 secure deletion of a corrupted index. | Check build, secure-delete behavior, persisted/imported database inputs and actual callers. A parameterized query alone does not prove the database file trusted. |
| [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | Session-extension changeset application. | Check actual session-extension code/API and changeset entry points. Do not infer the extension absent from another feature's configuration. |
| [CVE-2026-37555](https://security-tracker.debian.org/tracker/CVE-2026-37555) | WAV IMA ADPCM frame arithmetic, including close paths. | App remains OPEN. Identify actual eSpeak/native file-decoding paths and accepted data. The tracker lists an upstream fix commit but no fixed Debian version in its table; evaluate that exact patch/backport rather than inventing a fixed package. |
| [CVE-2026-41992](https://security-tracker.debian.org/tracker/CVE-2026-41992) | GNU gzip processes crafted LZW then LZH inputs in one decompression invocation. | All five remain OPEN. Inventory actual gzip invocations/formats and administrative/import inputs, or use a supported fix. Python's gzip implementation is not GNU gzip, but its use does not establish the executable absent. |
| [CVE-2026-53613](https://security-tracker.debian.org/tracker/CVE-2026-53613) | Restricted fstab mount target race, with separate modern/legacy API and `/proc` conditions. | All five remain OPEN. Observe actual mount binary/privileges, fstab, writable ancestors, API and `/proc` behavior. Preserve the vendor's fallback caveat when choosing a fixed package. |
| [CVE-2026-53615](https://security-tracker.debian.org/tracker/CVE-2026-53615) | libblkid parses crafted DOS extended-partition metadata. | All five remain OPEN. Confirm actual block/image probing inputs and downstream users, or remediate. This is not the same path as restricted mount. |
| [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | Restricted bind source replacement and X-mount ownership/mode options. | All five remain OPEN. Inspect actual fstab/options/privileges and source path controls, or remediate. The recorded trixie package still needs this separate fix. |
| [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) | Internal DTD/entity parsing use-after-free. | Gateway, reference and PostgreSQL remain OPEN. Inspect actual native XML callers and entity handling or remediate. Debian notes reverted source versions, so the apparent version number alone is insufficient. |
| [CVE-2026-86138](https://security-tracker.debian.org/tracker/CVE-2026-86138) | XML dictionary QName allocation overflow. | All three included libxml2 images remain OPEN pending caller/build review or remediation. |
| [CVE-2026-86140](https://security-tracker.debian.org/tracker/CVE-2026-86140) | XML validation string formatting overflow. | Inspect actual validation callers and bounds, or remediate; a Python parser choice does not qualify native consumers. |
| [CVE-2026-86142](https://security-tracker.debian.org/tracker/CVE-2026-86142) | XPointer length saturation. | Establish actual XPointer implementation and caller/input boundary, or remediate. |
| [CVE-2026-86143](https://security-tracker.debian.org/tracker/CVE-2026-86143) | XML output callbacks receive negative lengths after overflow. | Inspect native serialization/callback paths as well as parser input, or remediate. |
| [CVE-2026-86144](https://security-tracker.debian.org/tracker/CVE-2026-86144) | XInclude fails to propagate parsing flags to a custom loader. | Check actual XInclude and loader/network behavior, including NONET propagation, or remediate. No generic XML-library exemption. |
| [CVE-2026-88806](https://security-tracker.debian.org/tracker/CVE-2026-88806) | Malicious X server response to XkbGetMap. | App remains OPEN. Establish actual X11 client/display/socket configuration and whether the consumer reaches this function, or choose the recorded 1.8.14 fix/backport. A container without a desktop screenshot is not absence evidence. |

## Supported-profile observations and remaining tranche

At project source `edb304c6f17facbe0f1e317a1a83357a6503028b`, the provider cache opens SQLite with fixed schema/statements and bound values. Public feed adapters use defusedxml. Speech passes text on standard input to `espeak-ng --stdout --stdin` and reads its generated WAV through Python. Recovery authenticates and bounds its archive before Python extraction. These are source observations, not observations of every installed library consumer in the older tuple. The earlier loader evidence establishes native SQLite/XML, TIFF, libsndfile and authentication dependencies; it does not prove the vulnerable function reached or unreachable.

The next runtime evidence must bind each actual caller, build option, import/restore input and active privilege/network boundary to the final candidate. Keep automatic collection flags unapproved. If a supported-profile limitation is proposed, identify the exact allowed inputs and changes that invalidate it, including new SQL/import functions, codecs, XML loaders, authentication, operator mounts and administrative utilities.

For remediation, use the per-advisory vendor records. SQLite `3.54.1-2` and libxml2 `2.15.4+dfsg-1` are recorded fixed sources for their listed groups, but trixie does not fix every newer SQLite, XML, TIFF or mount row. A broad base update therefore needs an individual result for each ID and complete build/source, database/cache/recovery and SIP/media/ARI qualification. The [dependency plan](../plan/alpha-dependency-dispositions.md) defines that acceptance. No replacement library, mixed-suite package or undocumented risk acceptance is authorized by this batch.
