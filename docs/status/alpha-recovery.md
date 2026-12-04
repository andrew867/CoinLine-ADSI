# Standard candidate recovery rehearsal

**Status: all six standard recovery scenarios passed on the remediated CI candidate; final release approval remains separate.**

The isolated `ccefe4d8c350c87886397de227925731581452a8` candidate was installed with new generated credentials and volumes. A custom published InfoLine revision, provider settings, cached snapshot and request budget, durable card PIN cooldown and a real standalone FDM resident download were prepared. The archive included the configuration and data key, PostgreSQL dump, provider state and resident volume. It was authenticated and encrypted in memory; the work directory contained no plaintext dump, SQL or state tar file.

Restore into a new project and empty volumes preserved the custom revision, routing/settings, provider budget and snapshot, keyed cooldown and resident display/version. The restored service completed a real SIP call displaying `RECOVERED ALPHA`, then passed Chromium console authoring and simulation. A deliberately invalid ARI credential caused the disposable app canary to fail readiness. Restoring the prior configuration preserved the database and completed another actual SIP call.

The measured restore operation took 78.015 seconds. At the completed drill, the backup was 234.581 seconds old. Both measurements used the report's actual monotonic interval and recorded UTC creation timestamp, and met the 4-hour recovery time and 24-hour recovery point objectives. The encrypted archive SHA-256 was `f044f96c5184657c65230de1b6a0340911d0515851c8e606e0e963ce4eb09789`; the separate key, configuration and archive remain ignored local evidence.

The first test setup attempted FDM approval while the feature was disabled and correctly received HTTP 409. The setup was corrected to enable the feature before seeking approval, and the complete rehearsal then passed.

The [remediated candidate CI run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46392185692) passed all six recovery scenarios at its tested merge revision `dfbcf6baf76afc6ed0cdf1dc47b38e21b0d940b2`. Its candidate JSON SHA-256 is `4e5539798da3205fac9b27c5b7013e76013565955e064f317d5b1533d32c358c`. In addition to encrypted restore, recovered objects, actual SIP and Chromium, it rejected an intentionally failing app image and restored the preceding exact image digests, then completed another actual SIP call. The measured restore took 13.693 seconds and the completed drill's backup age was 91.589 seconds. The encrypted archive checksum was `7bbe96a8589aa7f6945abc3f7b529ef617327506cf2d051333b92e6d54057623`. The downloaded recovery and standard verification reports match the candidate's source and component identities.

A changing dependency or schema requires its affected recovery checks to run again. Native mailbox state and external bank ledgers are not included in this standard synthetic scope. Passing this drill does not grant distribution or publication approval.
