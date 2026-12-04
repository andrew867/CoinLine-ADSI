# Alpha dependency dispositions

WP03 remains open. The [finding ledger](../status/alpha-vulnerability-review.md) identifies the retained 44-advisory baseline. Complete this work for the chosen immutable candidate; an earlier image observation or scanner count is not an approval for another image.

## Tranche D1, exact component and source records

For each image, join its original scan entries to the installed binary/source package version, runtime-presence report, applicable vendor record and retained source/notice assets. Review MiniZip, PackageIndex, homed/homework, the libxml2 Python binding, Archive::Tar, tiffcrop and GSS-RPC separately from their parent packages. Record an absent component only for the specific advisory and image it explains. Keep included libraries and other advisories unresolved.

Acceptance: AT03-P1 through P3 pass for that tuple. Each disposition identifies the image digest, advisory, affected component, evidence hashes, rationale and limitations. Original scanner findings remain retained. No entry becomes approved merely because an executable was absent.

## Tranche D2, actual input paths

The current source establishes these narrower observations:

| Surface | Source observation | Remaining evidence |
| --- | --- | --- |
| Provider cache | `service/coinline_adsi/provider_cache.py` opens SQLite, creates snapshots/budgets and uses fixed statements with bound data. | Confirm the final library/build options, actual database schema and supported recovery/import paths. Review arbitrary SQL, FTS5 and session-extension triggers separately. SQLite is used. |
| Public feeds | `livefeeds.py` and `providers.py` import defusedxml ElementTree. | Review other native libxml2 consumers, bindings and enabled gateway modules. The Python parser choice does not clear a shared library. |
| Speech | `audio.py` gives text to eSpeak NG on standard input and reads its output through Python's wave module. | Identify the final eSpeak/native decoder dependencies and any file or markup input paths. Do not infer that all audio-parser findings are unreachable. |
| Standalone SIP terminal | `terminal-emu/main.cpp` gives PCMU/8000/1 the only nonzero codec priority. | Confirm the final linked libraries and negotiated media. An audio-only application does not establish that every dependency lacks image-decoder code. |
| Database | Compose keeps PostgreSQL on the internal data network; bootstrap creates an application role without superuser, role-creation or database-creation rights. | Inspect actual server authentication, GSS negotiation, loaded libraries, credentials and network exposure. An absent KDC or password authentication alone is insufficient to clear shared Kerberos code. |
| Archive and filesystem helpers | Recovery uses Python tarfile; the images also contain OS tools and libraries. | Review actual privileged callers, archive formats, mounted paths and startup/restore commands. Missing setfacl does not clear libacl; Python tarfile does not establish whether PostgreSQL invokes Perl Archive::Tar. |

Acceptance: AT03-P2 and P4 record the actual configured profile and its input boundaries. A source search or one successful normal input is partial evidence. A profile-specific disposition must state which changes invalidate it, including provider activation, new media formats, authentication changes, module loading, database imports or added host mounts.

## Tranche D3, supported remediation and requalification

Prioritize fixes for included code with reachable inputs. The following vendor records identify concrete remediation targets, but these are not instructions to mix Debian suites or replace shared libraries without their consumers:

| Component and scope | Published fix information | Required requalification |
| --- | --- | --- |
| Kerberos advisory cluster | [MIT's advisory](https://web.mit.edu/kerberos/advisories/MITKRB5-SA-2026-001.txt) identifies 1.22.3 fixes across KDC, administration/RPC and GSS application paths. Select a supported package or reviewed backport for each included affected component. | App/database TLS and authentication, migrations, health loss/recovery, external banking and encrypted restore/rollback on the changed images. Review clients as well as servers. |
| SQLite | Debian records fixed versions for the [SQL-expression issue](https://security-tracker.debian.org/tracker/CVE-2025-7458), [FTS5 page parsing](https://security-tracker.debian.org/tracker/CVE-2026-11824), [FTS5 row-list merge](https://security-tracker.debian.org/tracker/CVE-2026-119373), [secure deletion](https://security-tracker.debian.org/tracker/CVE-2026-119374) and [session changesets](https://security-tracker.debian.org/tracker/CVE-2026-119379). Its 3.54.1-2 source record is fixed for these entries; the selected bookworm package remains affected. | Actual Python SQLite linkage, cache/quota persistence, concurrent requests, restart, backup/restore and any Asterisk-linked consumers. Recollect sources/notices and scans. |
| Five libxml2 86138/86140/86142/86143/86144 findings | Debian links upstream 2.15.4 fixes for [dictionary allocation](https://security-tracker.debian.org/tracker/CVE-2026-86138), [validation](https://security-tracker.debian.org/tracker/CVE-2026-86140), [XPointer](https://security-tracker.debian.org/tracker/CVE-2026-86142), [output callbacks](https://security-tracker.debian.org/tracker/CVE-2026-86143) and [XInclude flags](https://security-tracker.debian.org/tracker/CVE-2026-86144). Other libxml2 findings need their own comparison. | Rebuild affected native consumers, confirm module/configuration compatibility, then run native-Asterisk comparison, actual SIP/media and configuration-recreation checks. |
| libacl pathname operations | [Debian's record](https://security-tracker.debian.org/tracker/CVE-2026-54369) identifies 2.4.0 and new `acl_*_at()` interfaces. It explicitly warns that the change is not individually backportable. | Review and change affected callers where necessary. A library-only version bump does not prove migration from pathname operations. Qualify startup privileges, ownership, backup/restore and source/license coverage. |
| util-linux partition and bind-mount paths | [The partition parser record](https://security-tracker.debian.org/tracker/CVE-2026-53615) identifies the 2.41.4 fix. [The bind-mount record](https://security-tracker.debian.org/tracker/CVE-2026-78410) identifies 2.42.3 and specific fstab/privilege preconditions. These are separate fixes. | Confirm the actual tools, privileges, fstab and mounted inputs. Any package replacement requires fresh bootstrap, volume/recovery and restart checks. |

Acceptance: the selected remediation retains exact version, publisher/source and hash records, resolves the affected finding on the rebuilt image, and passes its relevant workflows. A changed gateway/media dependency also needs comparison and timing evidence with the current deadlines. A broad base-distribution change requires the complete candidate suite rather than a package-count comparison.

## Tranche D4, release binding

Finish the remaining component-specific reviews in the finding ledger, including OpenLDAP, TIFF, ncurses, libsndfile, gzip, libX11 and Perl. Record any bounded risk decision individually with its evidence and supported-profile limits. Do not convert a missing vendor fix or low-priority distribution classification into an implicit exception.

Run AT03-P5 only after all source/license coverage and finding dispositions have been reviewed. Bind the approved source, images and assets to the release manifest, independently restore/install those bytes, and publish them through the approved durable channel. Keep the review unapproved and publication blocked until then. Existing native and companion results retain their own recorded tuples and do not substitute for this gate.
