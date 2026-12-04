# First public alpha release program

The purpose of this program is to turn the working CoinLine ADSI laboratory into a repeatable public alpha that can be installed independently or used with matching CoinLine and CoinLine-emu releases. It is a delivery program, not a replacement for the existing [phased engineering plan](development.md).

- [Release specification and compatibility contract](../spec/alpha-release.md)
- [Acceptance test catalogue](../test/alpha-release.md)
- [Baseline readiness review, 29 November 2026](../status/alpha-readiness-2026-11-29.md)
- [Requirement-to-test and work-package traceability ledger (CSV)](alpha-traceability.csv)
- [Alpha feature freeze and coordination contract](alpha-feature-freeze.md)
- [Demo artifact, initialization and media intake contract](alpha-demo-intake.md)

## Release strategy

Use `v0.1.0-alpha.1` for the proposed first ADSI pre-release, subject to the release operator confirming the tag has not been used. The backend and emulator use their own versions. Publish one compatibility manifest that identifies the exact three tested artifacts, not a claim that arbitrary versions work together.

Keep the two release decisions separate:

1. **Standalone public alpha:** authenticated local SIP/InfoLine, standalone handset, console, deterministic fixtures and supported optional synthetic features. Requires all `M` requirements and all applicable `O` feature gates.
2. **Coordinated suite alpha:** the same standalone alpha plus the exact CoinLine and CoinLine-emu pairing. Requires every `M` and `C` requirement and all advertised `O` gates. Both the PCM playout and ordinary paid-call regression must be closed before describing it as integrated and interoperable. The projects may publish independently while the combined claim is held.

This is a local hobbyist/collector lab release, not public PSTN service. Do not make a public real-account banking, payment-network, production availability or physical handset claim. Live information providers remain operator-configured. Native mail, FDM and demo banking are isolated features; report only the portion that passes its own tests. This is explicit release classification, not removal of implemented code.

## Tranches and entry/exit gates

Each work package (WP) is a focused change with an owner role, requirements, tests and an evidence artifact. Sequence prerequisites before dependent work. Independent branches may proceed concurrently, but merge and gate order is preserved. Initial estimates are engineer-days of effort for planning only, not guaranteed elapsed dates or measured work. Hardware availability, upstream changes and fault diagnosis can extend them. Review actual work and adjust estimates at tranche exits.

| Tranche | Work packages | Planned effort | Dependency and exit criterion |
| --- | --- | ---: | --- |
| A0 Baseline and scope | WP01 | 0.5-1 day | Review current public commits and evidence; approve supported/experimental matrix, candidate IDs and acceptance ledger. |
| A1 Packaging and delivery | WP02-WP04 | 3-5 days | A0. Immutable profile images, license/source inventory, quickstart and gated candidate workflow; AT01-AT05 pass in rehearsal. |
| A2 Operational hardening | WP05-WP08 | 3-5 days | A0; can overlap A1, qualification uses A1 digests. Secure profiles, health/migration, recovery, admission/load and diagnostics tested; AT11-AT17 pass. |
| A3 Public app and optional service qualification | WP09-WP12 | 3-5 days | A0, A2 boundaries. AT06-AT10, AT18-AT20 and applicable AT21-AT23 pass. Fixture mode is fully usable with no external key. |
| A4 Integrated terminal and rating | WP13-WP15 | 4-8 days, diagnosis dependent | A1/A2 and companion candidates. AT24-AT27 pass against exact packaged versions. Physical badges AT28 only if corresponding hardware available. |
| A5 Candidate freeze and release | WP16-WP17 | 2-3 days | A1-A3 for standalone; A4 too for coordinated. All required tests rerun for frozen candidate, AT29 passes, owner signs off on the precise scope. |
| A6 Controlled adoption | WP18 | After alpha | Collect reproducible issue reports, maintain versioned support matrix, fix regressions with new pre-release; separate live/private and physical qualification pilots. |

Critical path for a coordinated alpha: A0, A1/A2, A4, A5. A3 can progress alongside A2/A4 once default scope is fixed. Neither additional live feed integration nor acquiring a physical telephone is on the critical path. Do not postpone an already identified mandatory regression into A6.

### A0: Establish the baseline

| WP | Owner role | Implementation and documentation | Acceptance |
| --- | --- | --- | --- |
| WP01 | Release lead | Adopt the release scope/manifest version; record exact public ADSI, backend and emulator commits, current CI, optional feature evidence and outstanding defects. Name the supported OS, Docker/Compose versions, media topologies and test environments. Establish a single gate ledger, no live-data prerequisites, and any separate feature decisions. | AR01, AR20; baseline review approved. Findings are assigned and each gate has an owner. |

The review included with this program is A0 evidence. It is not A1-A5 acceptance; no code is modified or released by the review itself.

### A1: Package and deliver immutable candidates

| WP | Owner role | Work and dependencies | Acceptance |
| --- | --- | --- | --- |
| WP02 | Build/release engineer | Extend `deploy/release.sh`, Compose release inputs and manifest schema. Build/test app, standard gateway, terminal, reference and enabled optional gateway variants by their exact digests; include a supported `--no-build` install path. Pin base/runtime and PostgreSQL image identities and resolved Python dependencies; preserve the current minimal Asterisk module allowlists. Verify Linux amd64, Docker Desktop quickstart, clean sources and source-build fallback. Depends on WP01. | AR01-AR04, AT02/AT04; build, pull and install candidate artifacts on a fresh host. |
| WP03 | Release lead / license reviewer | Review licenses and corresponding-source obligations for distributed Asterisk, PJPROJECT, SpanDSP, native reference, OS/sounds, eSpeak and frontend dependencies; inventory imported airport/CNA/GTFS and other data. Produce notices and source assets, check public artifact contents and secret/data hygiene; document any architecture/redistribution exclusions. Add automated dependency, image and secret scanning with reviewed actionable findings. Depends on WP02 artifact list. | AR03, AT03; distribution is permitted and every included artifact is attributable; no private inputs. |
| WP04 | CI/release engineer | Require exact full CI results for candidate SHA and candidate digest acceptance before publication, including optional profiles actually shipped, native Asterisk comparison, browser, LAN and capacity where required. Add artifact/test reports, pre-release marker, digest validation and appropriate branch/tag rules. Separate public verification from publish and self-hosted promotion; redesign promotion to consume pinned release config and terminal image. Rehearse success/failure in isolated namespace. Depends on WP02 and WP03. | AR04, AT01/AT05; failure cannot publish a release; complete manifest and pre-release assets generated in rehearsal. |

Implementation notes: the current CI already uses pinned GitHub action SHAs and checks module inventories. Keep these strengths; do not expand Asterisk indiscriminately. If a packaged component cannot meet the license or verification gate, resolve it before distributing that component. Do not quietly replace the approved binary alpha with untested source-only instructions.

### A2: Operational readiness and containment

| WP | Owner role | Work and dependencies | Acceptance |
| --- | --- | --- | --- |
| WP05 | Service/gateway engineer | Validate startup flags and incompatible overlays; ensure unique project, volume and credential scope, local defaults, exact SIP ingress and no accidental private/live routes. Add configuration status and useful preflight for conflicting binds and missing Docker services. Audit log/privacy, secret storage/permissions, bounded origin/session handling and release artifact redaction. Depends on WP01. | AR05, AR12, AT11/AT20; only intended routes/ports, no sensitive data via no-auth CO. |
| WP06 | Service/storage engineer | Add schema version/checksum tracking, startup and ongoing DB/ARI readiness, typed error/reconnect behavior, migration compatibility and safe upgrade of untouched sample versus user revisions. Ensure gateway task failure is observable; bound call cleanup and avoid stale resources after recovery. Depends on WP05. | AR09, AT12/AT13; actual failure/restart and retained custom config behavior verified. |
| WP07 | Operations engineer | Expand encrypted backup/restore and rollback procedure for supported persistence: DB, provider cache/quota, mailbox, resident slot and protected key/config recovery. Verify restore with actual app/SIP, not only SQL row counts. Align promotion with versioned configuration and schema compatibility; demonstrate failed canary, previous version recovery and use of backup when necessary. Depends on WP02/WP06. | AR10, AT14/AT15; measured RPO/RTO and recovered call. |
| WP08 | Verification engineer | Add a bounded workload matrix, clean/impairment/media fault tests and sanitized service metrics. Measure cached InfoLine as well as LAB, provider failures, concurrency, call resource cleanup, cache/session disk/memory limits and explicit latency bands. Add minimal operator troubleshooting with readiness vs liveness and diagnosable failures. Depends on WP05/WP06. | AR08, AR11, AR13, AT07/AT12/AT16/AT17/AT19; repeatable quantitative evidence and zero stranded calls. |

### A3: Complete the public application qualification

| WP | Owner role | Work and dependencies | Acceptance |
| --- | --- | --- | --- |
| WP09 | ADSI protocol/application engineer | Preserve existing T01-T09 and T04-A, add media-boundary negative tests for both supported profiles and expand actual SIP navigation coverage for all current InfoLine categories, pagination, softkey labels/slots, numeric input, voice equivalents and failure/exit. Never weaken acknowledgment policy for a transport issue. Depends on WP05 and WP08 harness. | AR06/AR07, AT06-AT08; native Asterisk comparison and complete standalone flows. |
| WP10 | Console/UX engineer | Extend browser tests for installation, Setup, graphical editor, keyboard alternatives, publish/rollback/revision pinning, validation, stale conflicts and simulator isolation. Test the standalone handset web controller, including errors, re-dial and private trace clearing with synthetic markers. Improve help and display instructions without duplicating button lists in the graphical display area. Depends on WP09. | AR08/AR12, AT09/AT10; actual browser plus SIP scenarios, no fabricated screen. |
| WP11 | Provider/data maintainer | Inventory all current providers and source modes, quotas, permitted use, freshness, regional limits and stale/error presentation. Add deterministic budget/retention and data contract tests, keep fixture default complete, and qualify only permitted live adapters. Address the bounded public cache and longer regional provider deadline; do not add scraping workarounds or live keys. Document unsupported OLG, other regional and territorial sources and ferry schedule gaps. Depends on WP05/WP08. | AR11/AR12, AT18/AT19; all advertised adapters have evidence; unavailable services gracefully labelled. |
| WP12 | Optional services maintainer | Qualify demo banking, ShadyBank demo, resident download and native synthetic mail/directory through actual standalone SIP calls. Pin the ShadyBank fork member contract and verify persistent PIN lockout and transaction behavior with synthetic ledgers. Review private route/approval/trace regression using synthetic data only; freeze live private balance/live transfer and physical resident claims outside public alpha. Explicitly mark native display or FDM tests pending unless observed. Depends on WP05/WP06/WP09. | AR12/AR17/AR18, AT20-AT23 as applicable. Optional feature evidence or clear experimental label, no actual accounts required. |

### A4: Cross-project integration and release blockers

| WP | Owner role | Work and dependencies | Acceptance |
| --- | --- | --- | --- |
| WP13 | Integration lead, CoinLine and emulator maintainers | Freeze one shared versioned route/profile contract and example configurations; address default 5060/8080 collisions, exact loopback/LAN targets, standard profile port overrides, caller ID treatment, CO media endpoints and no PSTN fallback. Each repo owns its own interface and test; no shared private configuration. Coordinate exact companion tags/commits and artifact digests. Depends on WP02/WP05. | AR14, AT24; actual clean simultaneous install and selected routing gates. |
| WP14 | Emulator/media engineer with ADSI protocol reviewer | Reproduce the complete-welcome-but-no-D1 native failure with current packaged emulator and exact gateway. Collect gateway and receiver/jack timing, PCM queue/underrun and decoder state; isolate LAN ingress vs host queue vs emulated ADC. Correct root cause in the responsible component and test both loopback and LAN using real firmware-generated replies and softkeys, GUI and headless, without changes to server ACK deadlines or injected replies. Depends on WP13 and WP09. | AR15, AT25; required consecutive interactive calls, no lost frame/underrun during FSK, clean release. Gateway-only, fixture-only and initial CONNECT are insufficient. |
| WP15 | CoinLine rating/provisioning engineer with emulator reviewer | Reproduce ordinary paid control that outpulsed before payment after free-table installation. Verify manager assignments, terminal normal install/restart and exact free aliases for both supported profiles, then isolate and correct the unpaid outpulse. Test ordinary paid hold/accept/route/accounting and unchanged NCC/standard SIP paths. Verify longer aliases and short-code restrictions explicitly. Coordinate with WP13/WP14; ADSI must not modify rate tables itself. | AR16, AT26/AT27; ordinary paid control passes in the same configuration as free ADSI. A failed control blocks coordinated alpha even if the gateway answers all routes. |

The root cause of a cross-project failure is owned by the component with the failing behavior. A UI-only slowdown or a successful host quote does not explain away an observed firmware failure. Changes in another repository must land and be pinned before the integration gate is rerun. See [the current audit](../status/alpha-readiness-2026-11-29.md) for independently observed baseline evidence.

#### Companion release handoff

The reviewed CoinLine backend alpha proposal, [PR 224](https://github.com/andrew867/CoinLine/pull/224), proposes `v0.2.0-alpha.1` for the backend, independently of the proposed first ADSI version. Its [test plan at the reviewed draft commit](https://github.com/andrew867/CoinLine/blob/624072a390516fb14e8997eb8ef753e3950c3327/docs/implementation/alpha-release-test-plan.md) already specifies native install, free/paid rating and accounting gates. It is a draft, not a released or passing test report. Reuse companion evidence in the combined release decision only if the exact terminal profiles, versions, route assignments and media configuration match.

| ADSI gate | Companion owner and related acceptance | Shared handoff, not duplicated implementation |
| --- | --- | --- |
| AT24 version and direct route | Both companion maintainers; CoinLine backend release T26/T27, [CoinLine-emu CI and release](https://github.com/andrew867/CoinLine-emu/blob/b3dfafd6c724cf51acb4baf7b78e6f4db7bd7d59/docs/ci-and-release.md) | Record actual packaged versions and route configuration; verify clean simultaneous installation and exact selected targets. |
| AT25 interactive media | CoinLine-emu CO/media maintainer; ADSI protocol maintainer | Share bounded gateway and native receive observations, complete displayed menu/selection/release evidence and profile versions. The backend does not implement ADSI media. |
| AT26 provisioning and classification | CoinLine backend NATIVE-01/NATIVE-02 with T12-T14; NATIVE-04 with T16/T18 | Share exact cold/warm installation receipts, free alias assignment and normal terminal paid controls, with the ADSI-specific route checks appended. |
| AT27 ordinary paid/coin/accounting regression | CoinLine backend NATIVE-04/NATIVE-05/NATIVE-06, T16/T17/T19/T20; emulator ordinary voice/control acceptance | Reuse the actual ordinary local test call, coin and accounting observations on matching configuration. Do not run an unrelated paid quote and call it a terminal result. |
| AT29 frozen distribution | All three release operators | Link the same compatibility tuple and evidence report from each release; standalone/bundled qualification and per-device badges stay distinct. |

The independent backend and emulator alpha schedules do not depend on releasing optional InfoLine providers or private banking. Conversely, a backend or emulator release passing its own criteria does not automatically qualify the combined ADSI integration. Resolve differences in scope in the shared version manifest before a coordinated label is published.

### A5: Freeze, qualify and release

| WP | Owner role | Work and dependencies | Acceptance |
| --- | --- | --- | --- |
| WP16 | Verification/release lead | Freeze the candidate commits, profile availability, versions, schema and immutable candidate manifest after A1-A3; A4 also required for a coordinated claim. Rebuild/retest the exact candidate or promote previously qualified identical digests. Run all mandatory and applicable conditional gates, especially T09, T04-A, AT16, AT24-AT27 for integrated. Run AT28 if any physical badge is intended. Resolve failed evidence before tagging; if a dependency changes, invalidate and rerun affected gates. | All applicable AR/AT statuses PASS, with sanitized result report and reviewed risks/limitations. |
| WP17 | Release operator and independent installer | Follow packaged docs on fresh machine, verify digests/source/notice assets, issue/report path, release metadata, no default live keys, rollback and support matrix. Confirm prior release/no predecessor explicitly. Approve and publish a GitHub pre-release with exact digests and immutable manifest; verify as ordinary reader. Update compatible companion release notes with the same tuple. | AR01/AR20, AT29; recorded sign-off and publicly downloadable verified artifacts. |

### A6: Controlled adoption after first public alpha

| WP | Owner role | Work | Acceptance |
| --- | --- | --- | --- |
| WP18 | Maintainers | Monitor issue reports, provide a minimal reproducible synthetic scenario, classify regressions vs enhancements, publish fixes as incremented alpha tags with updated manifests and rerun affected gates. Maintain support matrix and deprecation/update guidance. Separately qualify physical handsets, OIDC/private financial pilots and additional data providers as requested. | No silent republishing of a released digest. Each supported badge has evidence; old unsupported combinations remain documented. |

## Change and gate management

- Use focused topic branches and milestone commits with descriptive subjects, linked AR/AT/WP IDs in commit or PR body, and actual tests. Keep code, fixtures and docs in sync. No release or promotion from a dirty tree.
- Work packages close only after their implementation acceptance and evidence are reviewed. Mark open, blocked, failed and partial explicitly; never infer a pass from a previous successful call, a compile or another profile. Keep detailed run files private; retain small sanitized result reports and hashes.
- A new release-affecting dependency, graph schema, migration, media profile or route contract invalidates affected tests. Document the impact and rerun them; do not reuse a green CI badge for another commit.
- Mandatory release holds: unresolved critical functional/data-loss/privacy/access issue, missing or failing T09/T04-A, absent exact artifact identity/permissions/notices, broken fresh install or recovery, failed supported core path, incomplete release evidence. For coordinated approval, any failed exact routing, native interactive media or ordinary paid-call control also holds release. Physical support and optional services are conditional, not silent waivers of mandatory tests.
- The release operator makes the final publication decision based on the recorded gates. Do not tag or deploy real provider accounts as a side effect of completing documentation or a development PR.

## Release deliverables and project coordination

| Deliverable | Responsible role | Required content |
| --- | --- | --- |
| GitHub pre-release and manifest | Release operator | Version, source SHA, OCI digests, supported architecture/profile, test report hash, companion versions and prior compatible rollback identity |
| Install bundle and notices | Build/release engineer | Compose files, generated/no-build image selection, quickstart, deterministic source path, license/notice and applicable corresponding-source assets, checksums |
| User documentation | Documentation maintainer | README first-call quickstart, exact extensions/aliases, simulator vs actual SIP distinction, configuration/ports, supported platforms and profile badges, limitations and troubleshooting |
| Operations handoff | Operations engineer | Recovery, secret management, backup/restore, capacity constraints, upgrade/rollback, support and sanitized diagnostics |
| Companion integration contract | CoinLine + CoinLine-emu + ADSI maintainers | Exact tested version tuple; separate network/DB; alias/rating rules and transport behavior; native acceptance evidence; paid-call control and no-PSTN-fallback checks |
| Feature and data matrix | Application/data maintainers | Demo/live/conditional state for each feature/provider, qualification version and date, unsupported sources and devices |

For release notes, open with purpose, known supported modes, version tuple and installation link. Include new changes, confirmed features, explicitly unqualified combinations, host conflicts and remedies, data/provider caveats, security/privacy reporting and upgrade/rollback instructions. Do not describe live services, physical badge or payment behavior beyond the evidence.

## Gate ledger

Use the following ledger at each tranche exit. The initial status is the baseline review, not an execution claim.

| Gate | Mandatory for | Initial decision |
| --- | --- | --- |
| G0 Scope and baseline | All | Feature scope frozen; the final release classification and immutable component tuple remain to be qualified |
| G1 Artifacts and delivery (AT01-AT05) | All | Open; no published qualified alpha package observed |
| G2 Operations and security (AT11-AT17) | All | [PostgreSQL availability/recovery portion of AT12 passed](../status/alpha-wp05-readiness.md); remaining candidate recovery, ARI, migration and resource gates open |
| G3 Standalone application (AT06-AT10, AT18-AT20) | All | Prior SIP and CI passes; expanded candidate traversal and no-live-data acceptance open |
| G4 Optional features (AT21-AT23, AT28) | As advertised | Prior synthetic evidence, separate conditional qualification open; physical handsets unqualified |
| G5 Coordinated integration (AT24-AT27) | Coordinated | Partial routing, failed native playout, failed paid control; hold integrated claim |
| G6 Frozen candidate and release decision (AT29) | All | Not run; requires all applicable preceding gates |

Record the date, commit/digest, outcome and linked evidence for each gate. Update the [readiness report](../status/alpha-readiness-2026-11-29.md) with a new dated record rather than editing historical results into a different outcome.
