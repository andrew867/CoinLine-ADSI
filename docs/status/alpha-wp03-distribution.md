# Alpha distribution inventory and limitations

**Status: source, notice and scan collection passed; final coverage review and finding dispositions remain open.**

The [current advisory ledger](alpha-vulnerability-review.md) records the exact 44-ID high/critical set from the later `92bd596` collection, the reviewed component distinctions and remaining final-image checks. The [distribution acceptance cases](../test/alpha-distribution-review.md) require actual image presence evidence and preserve unresolved findings as publication blockers.

The [bundled PJPROJECT input record](alpha-pjproject-source.md) preserves the original Asterisk version/checksum while pinning the same source archive to an immutable publisher revision and SHA-256. Actual local configuration passed; its clean hosted build and resulting source-export inventory remain required.

The standard candidate builder records SHA-256 image references, Linux amd64 platform digests, Asterisk module inventories and runtime Debian package lists for app, gateway, reference, terminal and PostgreSQL. For the app it additionally records the installed Python distributions. The build pins the observed Node, Python, Debian and PostgreSQL base identities, the application dependency resolution, the Asterisk and PJPROJECT archive checksums and the SpanDSP Debian package version. The npm lockfile defines the browser build inputs. This is an inventory, not a verified software bill of materials or a promise that a subsequent Debian package download produces identical bytes.

| Material | Distribution review |
| --- | --- |
| Project-owned source | MIT license in `LICENSE`. The source bundle must preserve the license. |
| Asterisk 22.12.0 and reference module | Asterisk's published terms describe GPL version 2 and requirements for loadable modules. Supply the exact corresponding sources, project module source, build flags and scripts for the gateway and reference binaries. [Asterisk license](https://docs.asterisk.org/About-the-Project/License-Information/) and [versioned license text](https://github.com/asterisk/asterisk/blob/22.12.0/COPYING). |
| PJPROJECT | The terminal statically links 2.16; Asterisk 22.12.0 selects bundled 2.17. Public GPL and alternative license options are documented. Confirm the exact combined distribution terms and corresponding-source materials for both resulting executables and their bundled dependencies. [PJPROJECT licensing](https://docs.pjsip.org/en/latest/overview/license_pjsip.html), [terminal versioned license](https://github.com/pjsip/pjproject/blob/2.16/COPYING) and [Asterisk bundled input](alpha-pjproject-source.md). |
| SpanDSP | Debian `libspandsp2` and `libspandsp-dev` are selected at `0.0.6+dfsg-2+b1`. Use the versioned Debian copyright file and source package, including patches, for the runtime distribution review. [Debian package and source](https://packages.debian.org/bookworm/libspandsp2). |
| OS, PostgreSQL, eSpeak NG, Python and web dependencies | Review each installed package and embedded dependency against the actual runtime inventory and software bill of materials. Preserve applicable notice files and corresponding source. The upstream [eSpeak NG license](https://github.com/espeak-ng/espeak-ng/blob/master/COPYING) is not a substitute for the exact packaged version's notice. |
| Optional Asterisk sounds | The optional native-mail gateway selects English sounds. Asterisk identifies separate Creative Commons attribution/share-alike terms for voice prompts and hold music. Check actual audio asset inventory and required attribution before enabling distribution of that profile. [Sound license](https://docs.asterisk.org/About-the-Project/License-Information/Voice-Prompts-and-Music-on-Hold-License/). |
| Airport index | The bundled index is derived from OurAirports. Its import source, snapshot date, CSV checksum and refresh command are documented in [extra services](../plan/extra-services.md). [Dataset repository](https://github.com/davidmegginson/ourairports-data). |
| CNA and Metrobus datasets | The CNA assignment ZIP and Metrobus GTFS archive are runtime inputs, not tracked fixture archives. Keep downloaded snapshots and caches out of the release images and source bundle. Metrobus requires an operator's acceptance, attribution and other conditions, including possible additional paid-use terms. [Metrobus terms](https://www.metrobus.com/gtfs.asp). |
| Live information and private integrations | Provider access is disabled or synthetic by default. Do not package credentials, account data, tracking responses, private cache snapshots, terminal firmware or raw call captures. Provider-specific redistribution and activation remain separate gates. |

Initial tracked-source inspection found no environment file, firmware image, database, packet capture, audio recording or archive with the inspected extensions. The candidate workflow now runs a nonprinting preflight for selected private artifact types and credential markers. Its synthetic detection tests passed. The builder also archives the exact tracked project source and records the archive checksum. Those checks do not establish full history, binary layer or secret-scanner coverage, and the project source archive alone is not corresponding source for every distributed dependency.

Before AT03 can pass, collect and verify the actual image SBOM and provenance records, annotated notices, exact corresponding-source/build materials, dependency/image scan results and a reviewed disposition of findings. Verify the release artifact contents and scan the staged distribution, not just the Git checkout. No binary release approval or third-party redistribution clearance follows from this inventory alone.

## Actual initial image review

Candidate `ccefe4d8c350c87886397de227925731581452a8` was examined using checksum-verified Syft 1.57.2 and Trivy 0.76.2. SPDX reports, runtime notice archives, platform-subject-verified build provenance for the project images and vulnerability/license/secret scan reports were collected. These are package findings from the scanner; exploitability and vendor status require review.

| Image | SBOM packages | High/critical package findings | Findings with an available fix | Secret matches |
| --- | ---: | ---: | ---: | ---: |
| App | 167 | 62 | 18 | 0 |
| Gateway | 103 | 65 | 19 | 0 |
| Reference | 103 | 65 | 19 | 0 |
| Terminal | 101 | 56 | 19 | 0 |
| PostgreSQL | 169 | 145 | 33 | 1 |

The PostgreSQL match is the upstream image's demonstration snakeoil TLS key. No user credential was found in that match. The reviewed packaging change removes those exact demonstration key/certificate files from the derived image, applies available Debian runtime updates and pins remediated Authlib/cryptography and packaging tools. The app gains console license texts, and the gateway/terminal gain their explicit upstream license files. These new images must be rebuilt and rescanned before the table can be replaced with their results.

The [third-party distribution notes](../../THIRD-PARTY.md) describe the source and notice materials. A release cannot pass using a collector report that still says `distribution_approved: false`; the full release validator checks that the reviewed source/digest set matches and contains no unresolved findings. Final Debian/Python/native source coverage and dispositions remain open until their exact artifacts are collected and reviewed.

## Remediated candidate collection

The [clean Linux candidate run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46392185692) completed all collection stages at tested merge revision `dfbcf6baf76afc6ed0cdf1dc47b38e21b0d940b2`. Its 25 selected standard checks passed, including six recovery scenarios and actual rollback from a failing app image. The downloaded candidate JSON, verification report and component identities agree; 15 downloaded SBOM, provenance and scan assets match their recorded review hashes. Larger source archives and notice coverage still require review, so collection success is not distribution approval.

| Image | SBOM packages | High/critical package findings | Findings with an available fix | Secret matches | Missing Debian source versions |
| --- | ---: | ---: | ---: | ---: | ---: |
| App | 184 | 45 | 1 | 0 | 0 |
| Gateway | 98 | 46 | 0 | 0 | 0 |
| Reference | 98 | 46 | 0 | 0 | 0 |
| Terminal | 97 | 37 | 0 | 0 | 0 |
| PostgreSQL | 160 | 138 | 26 | 0 | 0 |

The collector reports corresponding Debian source downloads for every installed source-package version and exported Asterisk/terminal build trees. It collected 34 published Python/runtime source archives, but could not identify a unique source distribution for `psycopg-binary` 3.3.3. That binary wheel and its bundled native dependencies need an explicit source/notice resolution; the missing entry is not waived.

The app's remaining fixable match is an older setuptools record analyzed from SBOM material, while the filesystem package record and independent SPDX inventory identify installed setuptools 84.2.1. This discrepancy needs a recorded source/file disposition, not an automatic ignore. The PostgreSQL fixable matches are attributed to the Go standard library in the inherited `gosu` executable. Review actual code reachability or rebuild the same helper with a remediated pinned toolchain and corresponding notices/source, then rerun the image and recovery gates. No exploitability conclusion or approved vulnerability exception has been recorded. All five collector records remain unapproved.

The next packaging change selects psycopg's Python implementation with Debian libpq for the Linux app, while retaining the optional binary dependency for host development. It also rebuilds the same checksum-verified gosu 1.19 source with pinned Go 1.27.3, preserves its dependency notices and adds its source export. The source archive checksum and Go image identity were verified; source/design checks passed. Actual image builds, driver/database workflows, scan results and recovery remain pending on that new candidate. The preceding table is not replaced with assumed improvements.

## Runtime notice coverage correction

Inspection of the collected app notice archive found that its top-level package pattern omitted CPython's `LICENSE.txt` and licenses nested inside Python packages. The files were present in the runtime image. The collector now preserves Debian notices and recursively finds license, copying, notice and author files under the installed Python tree, including vendored dependencies.

The corrected command was executed against the actual local `0915cdd` app and gateway images. The app archive contains 371 entries, including CPython's license and 53 vendored license files; the gateway archive contains 210 entries and requires no Python tree. Both archives retain Debian notices. This verifies the collection correction only. It does not approve the candidate, establish complete license coverage, or resolve the remaining source and vulnerability review.

## Setuptools finding attribution

The remaining fixable high-severity app match, `CVE-2025-47273`, is attributed by Trivy's SBOM analyzer to setuptools 70.3.0. Actual inspection of local `0915cdd` app digest `sha256:6153ef7f1bd4317b1903d0093434306f5324d6c9b64b7f86848abaa113bf317b` found its record in `pip/_vendor/bom.cdx.json`, SHA-256 `5c78ac0296d2e95805bdad6b8dfbdaa292eab2506bf0e519f4a4c1a6fc4310e8`. Pip 26.3 retains a vendored `pkg_resources` directory, but no vendored `setuptools` directory. Installed setuptools is 84.2.1. No `package_index.py` exists under that image's installed Python packages.

This is a vendored subset attribution, not evidence that the full older setuptools package is installed. The [upstream advisory](https://github.com/pypa/setuptools/security/advisories/GHSA-5rjg-fvgr-3xxf) identifies the vulnerable `PackageIndex` download implementation; [pip's versioned vendor inventory](https://github.com/pypa/pip/blob/26.3/src/pip/_vendor/vendor.txt) identifies the older vendored component. For this inspected image, the advisory's affected implementation is absent. Retain the SBOM and scanner finding, with this narrow component-absence disposition. Recheck the files and versions on the final candidate before applying that disposition to it. Other setuptools advisories and the remaining Debian findings are not resolved by this result.

## Embedded native dependency collection

Actual wheel inspection found Rust SBOMs with 39, 101 and 17 entries in cryptography, pydantic-core and rpds, plus a separate OpenSSL record. Those counts are upstream inventory entries, including duplicates and declared build/other-target dependencies, not counts of Linux-linked runtime components. Python source distributions alone did not cover the external native sources and notices.

`deploy/python_sources.py` now invokes the native collector after retaining the Python/runtime sources. It validates exact wheel SBOM checksums for publisher archives, matches local Rust package names and versions against Cargo manifests in the already verified Python archive, and retains source notice texts with hashes. It records upstream scope without silently dropping excluded entries. Unsupported sources, hash changes and missing notices stop successful collection. Six negative/integrity tests cover publisher admission, exact hashes, path traversal, workspace identities, altered downloads and mismatched supplement revisions.

An actual run against local `0915cdd` app image `sha256:6153ef7f1bd4317b1903d0093434306f5324d6c9b64b7f86848abaa113bf317b` collected 34 Python/runtime source archives, then 154 distinct native identities: 146 registry crates, one OpenSSL archive and seven local Rust components matched in the cryptography source. It retained 268 native notice files. The initial run correctly failed because `wit-bindgen-rt` 0.39.0 had no notice files in its published crate. Inspection of that exact archive identified its publisher repository and commit. The reviewed supplement now pins the crate hash, publisher commit and all three publisher license-text hashes; changed identities are rejected. The subsequent actual native collection completed with no missing notices. Its source-manifest SHA-256 is `b75f41d4e49083ca6acabae306fa1a4b508e4102dffd1b011faebb3c7606facc`. All 127 Python tests passed, including the six new collection tests, and design/whitespace checks passed.

The retained older Linux candidate's Debian app and gateway archives were also downloaded and checked against their review hashes and every source descriptor's file sizes and SHA-256 entries: 93 source packages/208 descriptor assets for app, 71/159 for gateway. This is archive integrity evidence, not a substitute for complete license review. Remaining images and final-candidate archives still require the same review. Native collection changes do not alter the app runtime; the final configured image set, delivered notice/source bundle and remaining vulnerability dispositions must still pass AT03 before publication.

## Later exact candidate collection

The [collection at head `92bd596`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46437277908) completed 26 selected standard results and all source/notice collection stages at tested source `5a56ed610ef06519b99847e6c11aa15637f76fd8`. Candidate SHA-256 is `009f504d7cf33b852c2fd59741461740e1eff4ad64170099761e29da115ddbdb`; functional report SHA-256 is `c1765026d10088b4b0e47884eb7e9695867bfa1da144f1fba7d971563ae3ce78`. Artifact `15389964342` contains source, notices and evidence, with no binary image archive.

| Image | SBOM packages | High/critical package findings | Findings with an available fix | Secret matches | Missing Debian source versions |
| --- | ---: | ---: | ---: | ---: | ---: |
| App | 192 | 102 | 1 | 0 | 0 |
| Gateway | 98 | 46 | 0 | 0 | 0 |
| Reference | 98 | 46 | 0 | 0 | 0 |
| Terminal | 97 | 37 | 0 | 0 | 0 |
| PostgreSQL | 160 | 112 | 0 | 0 | 0 |

These are scanner package findings, including repeated source advisories across related binary packages. The [44 distinct advisory IDs](alpha-vulnerability-review.md) require their own component and input-path review. The native source manifest SHA-256 is `2606e282ad35e481112fdd64c1756c83df43efac866a5cb9265fb5242d9a8e21`. Collection success and zero missing download versions do not approve licenses, source completeness or vulnerability exceptions. All five distribution records remain unapproved.

Older source archive integrity review subsequently completed for all five images: app 93 source packages/208 descriptor assets, gateway and reference 71/159 each, terminal 71/158, and PostgreSQL 99/218. Their archive hashes and every recorded source descriptor size/hash matched. The Asterisk, terminal and Go build-source archives and all 34 Python/runtime archive hashes also matched their recorded inputs. This extends the older-tuple integrity evidence; it does not transfer approval to the later images or replace final notice/source review.

## Shared Debian license texts

Debian copyright files can refer to full texts under `/usr/share/common-licenses`. Those files were present in the images but omitted from the standalone notice archive. The collector now includes the common-license directory alongside package, project, CPython and Python-vendor notices.

The actual corrected command was run against all five local `0915cdd` images. Every archive contains regular full-text files for GPL-2, GPL-3, LGPL-2.1 and Apache-2.0. The app also retains CPython's license and pip's vendor notices. App, gateway, PostgreSQL, reference and terminal archives contain 389, 228, 358, 228 and 216 entries respectively. This verifies the collected materials, not the interpretation of every package's license obligations or final distribution approval. The final candidate's notice hashes and source coverage still require review.

## Bundled native source notices

The retained earlier terminal and Asterisk source archives were inspected without extracting their contents. Each includes 17 PJPROJECT-related license/copyright/author files, including bundled resampler, Speex, GSM, WebRTC, SRTP and other third-party notices. The terminal archive SHA-256 is `df175e27621cc59a44f9c22cd99be86fca02081823ae8d41c64fa7772f0d2770`; the Asterisk archive SHA-256 is `e6247d78ca08ab0d7b4bad100744e9e5b6330007413fbc18b9d3ccf7da0f4938`.

This confirms retained notice files in those source archives. It does not identify every statically linked component, approve combined license terms or qualify a later archive. The final source/notice package must preserve the applicable bundled notices alongside the exact image and build materials. The repository's MIT license does not replace them.

## Interrupted notice collection

An actual isolated check on the local `0915cdd` app injected a file-walk failure while collecting installed Python notices. The previous pipeline returned exit 0 and a 297-entry archive despite that failure. This was an error-propagation defect in collection, not a change to the runtime's license files.

The collector now completes a checked NUL-delimited path manifest before starting tar. Its image filesystem is read-only; a bounded 8 MiB temporary filesystem holds that manifest. Network access, additional capabilities and implicit image pulls are disabled. The same injected failure now exits 73 and produces no archive bytes. A real-shell unit regression also requires an unavailable walk to fail before any archive output.

Actual normal collection then completed for all five local images. Entry counts and archive hashes matched the preceding successful common-license collection, including the full Debian texts and app Python/vendor notices. This fix preserves the original finding records and does not grant distribution approval.

## Later configured candidate collection

The [platform-corrected candidate run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46476657737) completed functional, collection and retained-image install checks. Tested source is `73c80026c67a138246fa4fc104ced0589042e0e6`; candidate manifest SHA-256 is `a20c5bba213c98c81f7c64dff8e7c7f3f58c4b52bae8fb593787e5e97554ac46`; collection report SHA-256 is `97c997642b3be3eb35868f11fc759f21e2863561cdee0ea20b6424096e0b473d`.

Downloaded metadata, SBOM, provenance, scan, runtime-presence and notice archives were checked against the collection's recorded hashes and exact source/image bindings for all five components. Notice counts are 389 for app, 228 gateway, 358 PostgreSQL, 228 reference and 216 terminal. Full common GPL-2/GPL-3/LGPL-2.1/Apache-2.0 texts and the app's CPython/pip-vendor notices are present. The metadata/notice audit report SHA-256 is `74482fc839a69db7183d00c0b8a79e1ac53a54bc0c49a33265300b29d9d091c3`.

That bounded download did not retrieve the five large Debian source archives, which remain explicitly unreviewed in this later audit. The artifact contains source, notices and reports, not retained OCI binaries. Forty-four distinct high/critical advisory IDs still require individual disposition; no blanket exception, final source/license approval or durable public image delivery follows from collection success. The earlier tuple's complete archive checks remain historical evidence.

The archive/descriptor check is now part of candidate CI through `deploy/source_integrity.py`, including exact installed source-version matching. Four unit methods, covering valid input and negative controls, and the actual earlier 93-package app archive passed locally; the new hosted exact-candidate result remains pending. This moves the large integrity work to the build runner without loading the native timing host. Archive integrity is one part of source review and grants no license or advisory exception.

For the same later candidate, 34 Python/runtime source archives and all 154 native source components were matched against actual retained bytes using that candidate's manifests and application image binding. All 268 recorded native notice hashes matched. Previously downloaded files were reused only after their hash matched the later manifest; no older image approval was transferred. The report SHA-256 is `a8072fb692cc11359954e152f52009185e8fb61253d2fea0f1e76030473b26ee`.

Three notices for one crate are retained publisher supplements rather than files inside its crate archive. Their hashes, immutable publisher URLs, crate VCS revision and Cargo package identity were checked separately. The initial audit helper assumed every notice was inside the crate and failed; that failure is retained alongside the corrected check. These file-level checks establish source/notice integrity, not combined-license interpretation or vulnerability approval. The five later Debian bundle checks and individual finding dispositions remain open until their actual results are recorded.

## Native runtime notices and filtered build source

Inspection found that an earlier terminal build-source bundle contained 44 generated ELF executables. It also contained the bundled GSM copyright text, while the later runtime notice archive retained only PJPROJECT's root `COPYING`. The original artifacts and finding report remain preserved. Describing those artifacts as source/notices rather than OCI images was insufficient to establish their executable contents or complete runtime notices.

The native-material collector now retains bundled license, copyright, notice, author and README files in the runtime image with paths and hashes. The source exporters omit generated executables, objects and libraries while preserving source, configuration, build scripts and exact compressed publisher inputs. No codec, module, protocol deadline or nominated service configuration changed. The initial tool-stage build failed because `python3-minimal` lacked `json`; using full Python in the build-only stage corrected that failure without adding Python to the terminal or probe runtime.

Actual local image/export checks passed on the packaging working tree. These are file and inventory checks, not a new SIP acceptance result:

| Check | Observed result | Report SHA-256 |
| --- | --- | --- |
| Terminal runtime | 37 native notice files; GSM notice matches the 2.16 publisher input. Executable unchanged, SHA-256 `2f20bc9c71de174437d2c2f4870fb1f45c5dd536c19e89baf1e564430e464aa2`; build Python absent. | `a28650394fddc3d4dc3daba7f0ae010e12bff57c9db3d14fc70519096c26c723` |
| Voice probe runtime | 37 native notice files; exact 2.16 GSM notice. Executable unchanged, SHA-256 `c65a1fdc938199b7d94bb8e7447771be551564cb3c5cdac3355460f40bf268d1`; build Python absent. | `c4cabaa7bc83e3617dea5b3d10919186730bb39b9907780aab176ad42c338818` |
| Gateway runtime | 68 native notice files; exact 2.17 GSM notice. Existing 33-module inventory unchanged, SHA-256 `23a81620059dc7fe0a0053000c04be5c2cc13d3ab225f20696ca347acfce671e`; excluded device-state module remains absent. | `5d0afc0a94c70ba75e90a3156cbcc10033fc66eb617013eeaff79d0fbf308ea7` |
| Terminal source export | 3,351 retained entries, 614 compiled-file exclusions; no direct ELF/PE/ar payloads. Project source, configure/configuration output, original 2.16 archive and GSM notice retained. | `ff9f08594603cd7917853dbae4496063e54482d2514fbd7b74149cab3e46bdf0` |
| Gateway source export | 6,895 retained entries, 572 compiled-file exclusions; no direct ELF/PE/ar payloads. Reference source, configuration, build scripts, pinned Asterisk/PJPROJECT inputs and matching GSM notice retained. | `8658eb120d575114b42fdcde461a94c6ee39b52480cf84a3ce2688bc7bee17d7` |

The terminal source archive SHA-256 is `01a4a0d9262fd306429602ebcd9f3bdc65975979358daa9e00f72c3e372a72eb`; gateway source archive SHA-256 is `6b40477930d0b2acf3ea418948293576620e64fd480b19eeecce90c795762de5`. The original compressed publisher inputs were checked by hash and remain verbatim, including any upstream fixtures they contain. Generated-file filtering is not a claim about every nested publisher entry.

Commands used the existing Dockerfiles with targets `gateway`, terminal runtime, voice-probe runtime and the two `source-export` targets, followed by actual container file reads and archive/hash inspection. All 149 local Python unit tests passed with this packaging correction in the working tree. Final committed-source candidate testing, complete license interpretation, individual advisory dispositions and durable approved delivery remain open. None of these local images replaces the retained native bench services or authorizes public binary release.

## Exact native-material candidate collection

The [packaging candidate run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46501868548) succeeded at branch head `edb304c6f17facbe0f1e317a1a83357a6503028b`, tested merge source `751403641ac20c6ba85576261bcf9a90610dd60c`. Candidate SHA-256 is `69625c58f7b14b71086deb4051c2fd8a3f2568caca6fa08db1fb520d72c8894a`. Its 27 functional results passed, as did the separate five-case ordinary voice suite, independent packet check, distribution collection and empty-environment OCI restoration/install. The retained source/notice/report artifact is `15423330628`; it contains no retained OCI image archive.

| Retained report | SHA-256 |
| --- | --- |
| Functional verification | `82e2ded6b8640d4eec312656a609a3ce32de87e0b4ef20c5f55bb3ff767966b0` |
| Distribution collection | `afa20d81d6fc231345e28761bc46c4da77604cefe6765563289aa78c1ea682a1` |
| Debian source/installed-version integrity | `c86d53b5813c9102abae78cac393787b72670afb62780c86c161879696d687c4` |
| Downloaded metadata/notice audit | `75b0a74f8dac55e103957dda5c33a2e2b37bb2ace2cf1b052feb8e1502fee0ec` |
| Native source/runtime-notice join | `51bfdae3ecaf6e117eec87414541aa85adba7d6aa0078e087e5dcfd53552a435` |
| Independent OCI restoration | `f5b58ce36f2345f9b96ae74657156e767885a79593693fd6f3ce4e8b7ec4661a` |
| Restored-image installation | `07cb0473586f11d00266548b3d1d918990345e974969c6979cc2f7c2e0588592` |

The downloaded native archives were inspected directly. All 68 gateway notices, 68 reference notices and 37 terminal notices matched their manifest hashes and exact source-export bytes. The Asterisk source export contains 6,895 retained entries and 572 compiled exclusions; the terminal export contains 3,351 and 614. No direct compiled payload was found. Their archive hashes are `2ec9d3ae2864ac41f9a364e88f7644f177c3d289d07c6146d5f1d11861e0bacf` and `a3023da5e75157d184f80c2ad9dcce5090494fc6d0c252cb69f7ea84ffd9b8f2`, respectively. The whole notice archives contain 362 gateway/reference entries and 286 terminal entries, including directories and other notices; these are not counts of linked components.

The runner also completed all five Debian source/installed-version checks: app 93 packages/208 descriptor assets, gateway/reference 71/159 each, PostgreSQL 99/218, terminal 71/158. The downloaded report and bindings were checked locally; the five large Debian bundles were not downloaded again in this intake. This distinguishes runner execution from a second local archive inspection.

This closes the identified native notice/export integrity defect for this tuple. It does not approve all combined-license obligations or the 44 retained advisory IDs. The [scoped finding batches](alpha-vulnerability-review.md) retain individual proposals and open input-path decisions. Later local caller/remediation images have separate identities and cannot inherit this candidate's functional or distribution approval. Durable approved image/source delivery and final publication remain open.
