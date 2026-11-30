# Public alpha release contract

Status: proposed requirements for the first coordinated public alpha. These supplement the existing [product requirements](requirements.md), [ADSI protocol](adsi-protocol.md), [data and access contract](data-and-access.md) and [verification plan](../test/verification.md). They do not certify an implementation or authorize a deployment.

## 1. Release boundary

CoinLine ADSI is an independently installable information service. CoinLine manages terminal provisioning, local call classification and billing; CoinLine-emu supplies a terminal and its central office (CO) simulator. ADSI exchanges display, control and keypad data over ordinary voice media. The ADSI app is not the NCC management listener, does not set rates, and does not originate a public call. None of the three repositories needs to share a database, secrets or a writable source tree.

The proposed first ADSI tag is `v0.1.0-alpha.1`. Each companion project may use its own version. A coordinated release is a tested tuple of exact commits and published artifact digests, not three matching version strings. Do not treat a passing headless telephone client, a graphical terminal in an emulator and a physical telephone as interchangeable evidence.

| Capability | Proposed alpha status | Required qualification |
| --- | --- | --- |
| Authenticated standard SIP lab, standalone handset/browser, operator console, synthetic English InfoLine, voice alternatives | Supported core | All mandatory standalone gates in the alpha test plan |
| Canadian public information providers | Optional, off by default | Per-provider source, permission, freshness, failure and budget evidence; unqualified sources remain labelled experimental or unavailable |
| Loopback CO InfoLine 2374 | Supported integration after qualification | Exact route, no PSTN fallback, terminal profile and coordinated acceptance |
| Private-LAN CO service extensions | Optional integrated lab profile after qualification | Source restriction, correct media advertisement, exact routes, terminal playout, rate controls and coordinated acceptance |
| Synthetic banking at 6502; ShadyBank at 6508 | Synthetic only; 6508 separately enabled | PIN/display privacy, durable lockout and transfer confirmation/recovery. Distinguish the disposable in-memory bank from the actual released external service with isolated synthetic seeded accounts. |
| Resident FDM test, 6503 | Opt-in disposable-terminal experiment | T21/T22 plus one-use approval, abort and persistence; no device support badge without corresponding qualification |
| Native Asterisk 6505, 6506, 6507 | Opt-in synthetic mailbox; voice qualification first | Actual call, mailbox persistence and directory tests; native display and resident behavior labelled separately |
| SimpleFIN live accounts, transfers involving real bank accounts, OIDC subscriber deployment, model services | Not part of the supported public alpha; separate explicitly enabled pilot profiles | Existing private-service requirements and additional applicable gates below; no real-account test required for the public synthetic package. External-client mode with a synthetic released bank is a separate qualification slice. |
| Vista 350, other ADSI phones and physical Millennium; graphics | Targets for testing, not qualified devices | T20 for each physical model and ATA/media profile; T22 for physical FDM and T23 for graphics before claiming either |
| Public PSTN ingress, emergency calls, payment-network cards, production service commitments | Out of release scope | A separate design and deployment program, not an alpha toggle |

The base alpha can be independently released once its standalone gates pass. It must not be described as a coordinated or fully interoperable CoinLine suite release until the mandatory cross-project gates pass. Experimental capabilities remain documented and off by default; their status cannot substitute for a required gate or imply physical handset qualification.

## 2. Requirements and gates

The IDs below are stable. The [alpha verification plan](../test/alpha-release.md) defines evidence and acceptance for each. Priority `M` is mandatory for the standalone public alpha; `C` is mandatory for a coordinated suite alpha in addition to `M`; `O` is conditional on advertising the named optional capability as supported. A failed mandatory check blocks that release classification. A conditional capability that fails stays explicitly experimental or disabled. No discretionary waiver may turn an observed failure into a pass.

| ID | Priority | Requirement |
| --- | --- | --- |
| AR01 | M | Freeze an immutable input tuple, record source revisions, toolchain and dependency identities, and publish a versioned pre-release with only approved artifacts. |
| AR02 | M | Deliver runnable Linux containers and a verified quickstart from an empty checkout; include the standalone terminal and supported profiles without requiring a fresh Asterisk source build on every installation. |
| AR03 | M | Verify the artifact inventory, third-party licenses and accompanying notices, corresponding source as applicable, SBOM, provenance, immutable digests and public credential/data-sanitization status before publishing. Include native code embedded in language-package wheels and preserve unresolved coverage as a release blocker. |
| AR04 | M | Enforce release gates against the exact tagged commit and candidate image digests. Separate read-only verification from publishing and deployment; an unsuccessful candidate must not become a release. |
| AR05 | M | Provide secure local defaults, authenticated standard SIP, internal-only management and database services, validated configuration, unique deployment credentials, scoped isolation and no public call routing. |
| AR06 | M | Preserve T01-T09, especially real native-Asterisk comparison T09 and stale D1 T04-A; disarm unconfirmed input, terminate safely, and retain separate profile evidence. |
| AR07 | M | Verify complete fixture InfoLine navigation, source/age/demo labels, pagination and numeric/softkey equivalence on the actual standalone SIP terminal, not just the simulator. |
| AR08 | M | Verify the console and handset setup, accessible controls, revision isolation/rollback, error handling, simulator isolation and bounded resource use. |
| AR09 | M | Make database/schema readiness and gateway recovery observable. Provide bounded teardown, safe restart, recovery and supported upgrade behavior. |
| AR10 | M | Rehearse encrypted backup, isolated restore, failed promotion and recovery with all supported persistent state and a functioning SIP post-restore test. |
| AR11 | M | Gate supported provider data by source permission, bounded request budgets, validated content, provenance, time and privacy. Default demo behavior must not require network credentials. |
| AR12 | M | Protect credentials and private data throughout local operating modes. Sensitive services default disabled; no live financial account or transaction capability is advertised in public alpha. |
| AR13 | M | Establish quantitative clean-profile capability, fault-path cleanup and health/resource baselines; report the actual measured topology and sample counts. |
| AR14 | C | Ship a single cross-project version and routing contract, nonoverlapping host ports, exact route aliases, and a documented setup independent of private site configuration. |
| AR15 | C | Qualify native emulator playout, interactive SDC and real firmware-generated key input on the supported loopback and LAN profiles. Do not widen the ACK timing window to mask transport failures. |
| AR16 | C | Demonstrate freshly provisioned and retained terminal configurations, exact free-call routing and correct paid-call controls through CoinLine and CoinLine-emu without changing ordinary calls. |
| AR17 | O | Qualify the synthetic resident feature transaction and voice-only/native visual services independently, including device-specific support boundaries. |
| AR18 | O | Qualify synthetic ShadyBank PIN/ledger behavior and pin the released member API. Demo integration requires actual authenticated 6508 SIP calls through the existing external client to the released bank with PostgreSQL/Redis and synthetic seeded accounts, including TLS, balance, transfer, history and persistence. The in-memory bank and client/handler contract test do not substitute for that workflow. Real-account operations require a separate pilot. |
| AR19 | O | Validate each physical handset/ATA combination before making its claim, and record SDC, FDM and graphics separately. |
| AR20 | M | Publish a release-specific support matrix, limitations, installation/recovery guide, privacy/issue reporting guidance, compatibility manifest, checksums and sanitized test report; document how to reproduce and retire the alpha. |

## 3. Artifact and version contract

Produce a machine-readable release manifest, versioned independently of application graph version and database schema. The current `coinline-release.json` is a digest pair; expand it compatibly or introduce a documented manifest version. Validate it before any image promotion against the proposed [manifest JSON Schema](alpha-manifest.schema.json). The schema defines structural and basic gate constraints; the release runner must also check that each artifact, test report, CI run, profile, companion and digest corresponds to actual evidence. A valid JSON document is not a release approval. The following is a field contract, not a generated release record:

| Field | Required contents |
| --- | --- |
| `manifest_version`, `release_tag`, `release_class`, `source_commit`, `created_utc` | Supported manifest version, immutable tag and full commit, standalone/coordinated classification, recorded UTC timestamp |
| `components` | For every supported image: OCI repository, manifest digest and platform-specific digest, platform, version/revision, profile and module inventory digest if applicable |
| `compose` | Source and install bundle hash, exact runtime Compose/profile and PostgreSQL initializer file hashes, supported Compose/Python versions; pinned PostgreSQL image digest; schema/graph compatibility version |
| `verification` | Exact CI run and candidate test report hash, evidence IDs/outcomes, platform, required gate status and limitations |
| `supply_chain` | SBOM and provenance/attestation references, their digests and verification result, third-party notice and corresponding-source asset references if required |
| `companions` | For coordinated alpha, CoinLine backend and CoinLine-emu tag, full commit, artifact identity and contract version; ShadyBank fork commit for enabled demo contract verification |
| `profiles` | Declared availability, tested transport/profile combination, extension allowlist/routing contract version, explicit unsupported capabilities |
| `previous_release` | Last usable compatible manifest identity or explicit first-install/no-predecessor state; schema rollback method |

The minimum distribution set is the service app (including compiled console), standard gateway, standalone terminal, and matching source/Compose bundle. Include independent native reference image or a reproducible reference build for T09. For a coordinated distribution, include the `gateway-emu` and `gateway-co-lan` variants as independently verified immutable artifacts. The native-mail variant is included only when offered as supported, with its own module inventory and manifest. Do not reuse a standard gateway digest for a differently configured build target. Qualify Linux amd64 first; additional architectures/platforms require the same image and workflow checks on those architectures. Host OS support for Docker/CO UI is separate from OCI CPU support. Do not imply arm64 or a native Windows gateway until tested.

Provide a checked-in or generated release Compose configuration that selects the manifest digests rather than mutable image tags; it must preserve an explicit source-build path. The terminal UI must work with the distributed terminal image as well as the source-build profile. A release may not require a registry write, live-provider credentials, device images or a remote host belonging to the developer. No private environment files, real caller/card details, firmware images, captured audio, recordings, raw provider results or local paths belong in the release.

The unqualified candidate record is distinct from the approved release manifest. `deploy/build_candidate.py` creates `candidate_version: 1`, `candidate_only: true`, the committed source identity, component registry/platform digests, module inventory hashes and Compose input hashes in a loopback-only staging registry. It contains no release tag or asserted successful verification. `bootstrap.py --candidate` can install this set by digest in a synthetic lab; `bootstrap.py --manifest` accepts only a separately approved release record. Neither path changes existing generated project credentials. Candidate validation and exact-image tests precede release approval.

Review actual included package licenses and notices, including [Asterisk licensing](https://docs.asterisk.org/About-the-Project/License-Information/), [Asterisk 22.12.0 license text](https://github.com/asterisk/asterisk/blob/22.12.0/COPYING), [PJPROJECT 2.16 license text](https://github.com/pjsip/pjproject/blob/2.16/COPYING), and [SpanDSP upstream license information](https://github.com/freeswitch/spandsp). The repository MIT license covers project-owned source, not all binaries in the images. Work from exact distributed versions, including the reference module, bundled sound assets, base OS, synthesis runtime, browser dependencies and imported datasets. Determine and satisfy applicable notices/source distribution terms before binary distribution; record the decision and asset list. Do not take an SBOM as a substitute for this review.

## 4. Cross-project integration contract

The coordinated quickstart must run all selected projects on one host or across an explicitly configured trusted LAN. The recommended single-host configuration leaves CoinLine's published SIP 5060, API 5006, console 8080, NCC TCP 4000 and RTP 40000-40007 intact. These are existing backend defaults, not a requirement to reuse its endpoint. Run ADSI through the independent Compose loopback overlay:

| Service | Proposed host endpoint | Rule |
| --- | --- | --- |
| CoinLine backend | as above | Manager controls exact free/paid assignments; preserve ordinary call behavior |
| ADSI standard lab, if additionally used | alternative explicitly selected host web and SIP ports | Never assume standard defaults 8080/5060 can coexist. Use an isolated profile and verify the negotiated media path when remapped. |
| ADSI loopback CO | UDP 5069; RTP 18100-18139; loopback HTTP 8089 | 2374 only; no registration, `co`, PCMU, in-band DTMF |
| ADSI private-LAN CO | UDP 5070; RTP 18200-18239; loopback HTTP 8090 | Exact configured private IPv4 host and CO source; no real accounts; only permitted service routes |
| Standalone handset controller | loopback HTTP 8091 | Local browser and standalone terminal; separate from the backend and ADSI operator console |

Bind the private LAN listener to its intended private address and verify actual PJSIP admission and advertised SIP Contact, SDP and RTP source. Never advertise a Docker bridge address to a host terminal. Docker on Windows/macOS and native Linux can behave differently; qualify each claimed topology. Do not publish unauthenticated services to arbitrary interfaces or make public route fallback a configuration option.

### Exact local dial contract

| Dialled extension | Reserved synthetic 10-digit alias | Loopback overlay | Private LAN overlay |
| --- | --- | --- | --- |
| 2374 | 7095550174 | InfoLine | InfoLine |
| 6500 | 7095550160 | Denied | LAB |
| 6501 | 7095550161 | Denied | InfoLine |
| 6502 | 7095550162 | Denied | Balance demo |
| 6503 | 7095550163 | Denied | Resident lab, approved attempt only |
| 6505 | 7095550165 | Denied | Synthetic voicemail access |
| 6506 | 7095550166 | Denied | Synthetic directory |
| 6507 | 7095550167 | Denied | Synthetic message deposit |
| 6508 | 7095550168 | Denied | ShadyBank demo only |

The eleven-digit form prefixes `1` to each reserved alias. The CO maps only the exact configured short, ten-digit and eleven-digit forms to the corresponding service SIP extension; it does not send a long alias to the ADSI gateway as an extension. In the loopback profile configure only the forms for 2374. In the LAN profile the nine extensions yield 27 exact forms. The backend must publish exact free rules for these forms to each supported terminal configuration. The default applies no wildcard-free prefix. 6504, arbitrary destinations and the reserved NCC dial destination are never CO ADSI routes. Decline or unavailability terminates locally and never invokes the ordinary carrier path. A real payable test destination remains separately rated, requests payment and cannot outpulse until the required payment is accepted. For a paid ADSI experiment after alpha, use a separately provisioned test route; do not change the free-route contract.

### Media and qualification

Use G.711 PCMU, 8 kHz, negotiated RTP endpoints, normally 20 ms packets and real in-band DTMF. Use the existing ADSI timing and acknowledgment policy, including T04-A. The graphical terminal profile requires the tested `voice-between-screens` behavior; the loopback default is currently `continuous-data`, so explicitly configure the qualified interaction profile before graphical testing. Preserve existing behavior for other terminals. CO voice, NCC and payment/rating remain distinct interfaces.

Required acceptance observes actual keypad/softkey behavior, display, CAS/A, valid FSK, genuine D1, fresh alert where required, user selection and clean release in a single call. Capture at the gateway and host receive/jack boundary when diagnosing playout, with synchronized recorded timestamps and RTP sequence/clock continuity. A correct gateway waveform alone is insufficient. A physical handset support claim additionally requires T20 for its hardware and adapter settings; an emulator result cannot satisfy that test.

## 5. Operational and data contract

- Fresh install has no live provider or bank enrollment, generated per-instance credentials, and only synthetic public data. Shared private service requires its independent OIDC/TLS pilot and explicitly qualified media; caller ID is a suggestion, not an authentication factor. In public alpha, keep operator console and handset UI local, and never enable real financial data in a no-auth CO profile.
- Readiness reflects a usable schema, DB connection, ARI connection and required route/media configuration; health endpoints expose only coarse state. Keep structured, sanitized call outcomes, provider availability, quota, resource and migration results with versioned profile labels. Collect no private digits, balance/card data, caller identifiers or raw recordings by default. Keep diagnostics bounded.
- Define and document maximum request/graph/import sizes, session and concurrency bounds, cache retention and disk limits, and provider request deadlines. Adopt existing targets from [requirements](requirements.md): 100 clean calls, 10 concurrent, controlled excess call; p95 dispatch at most 2 seconds for cached responses, clean call cleanup at most 2 seconds after hangup event. Measure actual app and native media separately. Review the longer regional timeout and distinguish fetch latency from cached dispatch; budget differences must be explicit.
- Keep immutable graph revision behavior; an edited application stays edited after upgrade. Track applied migration versions/checksums, schema readiness and supported upgrade paths. Refuse incompatible application/schema combinations. Do not silently reset persistent state. Qualify migration and rollback on a backup copy first.
- Backup/restore includes PostgreSQL revisions/settings and lockout state, active provider cache/quota state, configured native mailbox and resident-state data when supported, and a separate protected means to recover the deployment key/configuration. Distinguish disposable demo ledger from durable external ledger. Verify recovery in an isolated stack by actual app/browser and SIP behavior, not row counts alone. Never copy live credentials into testing or CI.
- Public provider activation is per adapter. Maintain source/licence/permission, attribution, retention, TTL, quotas, timestamps/time zones, supported regions and availability. Use official permitted endpoints, operator-supplied keys and published terms. A missing key, malformed response or exhausted quota yields a bounded unavailable/stale response, never unlabelled synthetic data. Protect sensitive tracking and financial data from shared caches and model context; no provider API credentials in images, fixtures or releases.

The [alpha verification catalogue](../test/alpha-release.md) defines the required evidence. The [delivery plan](../plan/alpha-release.md) defines work order, decision authority and the release hold criteria.
