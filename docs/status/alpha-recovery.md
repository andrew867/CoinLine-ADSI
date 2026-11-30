# Standard candidate recovery rehearsal

**Status: encrypted restore and configuration rollback passed; final image rollback and remediated candidate rerun pending.**

The isolated `ccefe4d8c350c87886397de227925731581452a8` candidate was installed with new generated credentials and volumes. A custom published InfoLine revision, provider settings, cached snapshot and request budget, durable card PIN cooldown and a real standalone FDM resident download were prepared. The archive included the configuration and data key, PostgreSQL dump, provider state and resident volume. It was authenticated and encrypted in memory; the work directory contained no plaintext dump, SQL or state tar file.

Restore into a new project and empty volumes preserved the custom revision, routing/settings, provider budget and snapshot, keyed cooldown and resident display/version. The restored service completed a real SIP call displaying `RECOVERED ALPHA`, then passed Chromium console authoring and simulation. A deliberately invalid ARI credential caused the disposable app canary to fail readiness. Restoring the prior configuration preserved the database and completed another actual SIP call.

The measured restore operation took 78.015 seconds. At the completed drill, the backup was 234.581 seconds old. Both measurements used the report's actual monotonic interval and recorded UTC creation timestamp, and met the 4-hour recovery time and 24-hour recovery point objectives. The encrypted archive SHA-256 was `f044f96c5184657c65230de1b6a0340911d0515851c8e606e0e963ce4eb09789`; the separate key, configuration and archive remain ignored local evidence.

The first test setup attempted FDM approval while the feature was disabled and correctly received HTTP 409. The setup was corrected to enable the feature before seeking approval, and the complete rehearsal then passed. The next exact-candidate run also checks an intentionally failing image and restoration of the preceding image digests. A changing dependency or schema requires its affected recovery checks to run again. Native mailbox state and external bank ledgers are not included in this standard synthetic scope.
