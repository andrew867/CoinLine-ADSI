# CoinLine ADSI and InfoLine alpha feature freeze

**Status: feature scope frozen, alpha release not yet qualified.**

The first public alpha will qualify the existing feature set described in the [alpha release contract](../spec/alpha-release.md). The frozen implementation baseline is public ADSI `main` commit `94681f7db33fe112038226e6f0f33e332f8574c7` (merged LAN gateway PR 11). The `release/alpha` branch is the qualification work line. Release hardening commits may advance that branch; the baseline identifies the feature inventory, not a final release candidate. `v0.1.0-alpha.1` remains the proposed version; no release tag has been created.

## Scope

- Preserve authenticated local SIP, the standalone SIP handset and console, current InfoLine travel graph and synthetic data, the existing CO loopback and exact private LAN route profiles, and voice fallback.
- Preserve the existing optional synthetic balance, ShadyBank demo, resident FDM and native mail/directory capabilities at their documented experimental or conditional status. No new public support claim is made by this freeze.
- Keep real account enrollment, live financial activity, new provider integrations, new content categories, additional handset support badges and graphics outside alpha acceptance unless their existing applicable gate is explicitly qualified and the scope is approved. Existing opt-in code and operator configurations are not deleted or enabled by the freeze.
- Preserve the exact route contract, private 6504 exclusion from no-auth CO profiles, minimal gateway module inventories, existing ACK timing/uncertainty safeguards and independent physical handset gates.

## Permitted changes during the freeze

Release-blocking bug fixes, regression tests, dependency and license corrections, reproducible packaging, schema and recovery hardening, accessibility/usability corrections to existing flows, source/provider reliability and privacy corrections, documentation, and the already specified cross-project integration work are in scope. A compatibility-only change needed for an existing CoinLine Demo or ShadyBank scenario requires a reviewed contract and synthetic acceptance evidence. A new feature, public data source, payment capability or expanded service claim is deferred to the post-alpha backlog unless the release coordination owner approves a change to scope.

Each change must reference the relevant work package and acceptance tests from the [release program](alpha-release.md) and [verification catalogue](../test/alpha-release.md). Retain and rerun affected tests, including T09, T04-A and T20 where applicable. Do not relax acceptance criteria, extend acknowledgment timings to hide media failures, or bypass paid-call controls. Do not tag, publish or deploy an unqualified candidate.

## Coordination and next gates

CoinLine Demo coordinates sequencing and cross-project dependencies. CoinLine ADSI owns gateway, application, packaging and service-level qualification; CoinLine-emu owns native terminal media and CO behavior; CoinLine owns rate, provisioning and accounting controls. ShadyBank owns its member-service contract and independent alpha. Freeze exceptions and the final release classification are agreed through the release coordination process.

The current engineering holds are recorded in the [readiness review](../status/alpha-readiness-2026-11-29.md). The first recommended ADSI changes are WP05/WP06, particularly database/schema readiness and reproducible ARI reconnect behavior, and WP02-WP04 for immutable packaging and qualification. In parallel, coordinate WP13-WP15 with the companion projects. The native LAN long-frame playout and ordinary paid-call regression remain separate coordinated release holds. The standby work list remains the existing 18 work packages, not a new feature backlog.

The freeze changes scope and repository documentation only. Actual release approval remains separate: all mandatory and applicable conditional gates must pass on the final immutable candidate and the exact companion tuple before an alpha release is identified as coordinated. Existing running labs and their data remain untouched.
