# Alpha immutable standard candidate rehearsal

**Status: standard candidate workflow passed its complete suite; superseded by the media-tail change.**

At source revision `2ee3b09`, the builder staged app, gateway, reference and standalone terminal images in a private loopback registry and pulled the pinned PostgreSQL image. It verified the component revision labels, registry and Linux amd64 manifest identities, module inventories, Debian package inventories and resolved Python dependencies. The fresh-volume digest installation used no source build or manual credential initialization. The app, gateway and database started from the recorded immutable references, the browser handset completed a genuine InfoLine call, and the stack restarted with identical credential bytes and route records. The handset call passed a second time.

The exact same candidate then passed these actual service checks in the isolated lab:

- Reference and gateway loaded module inventories.
- Deterministic noisy PCM decode, checksum and missing-frame rejection.
- Native Asterisk and CoinLine SIP/RTP comparison, including voice recovery.
- SIP destination and credential rejection, all 16 DTMF symbols, and channel cleanup.
- Console API revision publish, conflict rejection, rollback and simulator isolation.
- Published revision pinning across real calls and synthetic caller location.
- Database stop and restore, liveness, readiness, Compose health, post-recovery InfoLine and demo balance/transactions.
- Synthetic ShadyBank lockout, authentication, transfer, balance, history, holds and release.

The local run was intentionally stopped during the subsequent extra-services test to free resources for the coordinated native retest. No successful result is recorded for that incomplete step or subsequent resident, capacity, ARI or Chromium steps on this run. The media-tail change supersedes these digests, so final qualification must run against the new exact candidate. The private registry, prior images, database volumes and test evidence were preserved.

The separate clean Linux [candidate CI run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46347340405) completed successfully on its pull-request merge source commit `43e7168accbf57fdafea9edac3c45a91b637f149`. Its downloaded unqualified report records every selected standard test as passed, including extra-services navigation, resident persistence, 100-call workload, ten-call capacity, eight ARI recreations and Chromium. The candidate JSON SHA-256, source identity, component digests and runtime inventory hashes were checked against the report. This is evidence for that CI candidate only, not a diagnosis of the historical ARI timeout or a pass of the coordinated hardware/rating gates.

The release script also rejected the real unqualified candidate before registry login; the promotion script refused to proceed while the recovery gate is open. A positive approval and publication rehearsal remains pending, as do distribution materials, optional-profile and coordinated native qualification. No release tag, public binary publication or approved manifest was produced.
