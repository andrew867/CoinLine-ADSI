# Alpha migration and upgrade rehearsal

**Status: legacy schema upgrade and incompatible history recovery verified.**

The migration runner applies an ordered SHA-256 ledger under a transaction and advisory lock. Existing pre-ledger installations replay the additive, idempotent baseline scripts once. A changed, missing or future ledger entry prevents migration and readiness rather than silently accepting an incompatible schema.

The isolated `tests/live_upgrade.py` rehearsal prepared a custom published InfoLine revision on the pre-ledger source stack, then upgraded it using the generated configuration and existing database container. The credential file, application revision, published routes and provider settings remained unchanged. Repeated migration preserved the same checksums. A synthetic future schema marker caused migration to fail and readiness to return HTTP 503 while liveness remained available. Removing only the synthetic marker restored readiness without recreating the app. A real SIP call displayed the retained custom screen and exited successfully.

Python unit verification: 102 tests passed, including four migration inventory/history cases. This establishes the legacy upgrade path for the tested schema. Backup restoration, rollback across incompatible schema changes and independent release artifact qualification remain separate acceptance gates.
