# Alpha state recovery

This procedure covers an idle synthetic standard laboratory, including its PostgreSQL revisions/settings/PIN cooldowns, provider snapshot and quota volume, standalone resident feature volume and encrypted configuration. Native voicemail data and external bank ledgers require their own qualified procedures. The disposable ShadyBank demo ledger resets when the process restarts; the member contract uses the external bank ledger.

Install the host dependencies in `service/requirements.txt`. Use the same immutable candidate and Compose bytes for the first restore. The recovery tool authenticates the encrypted archive before creating resources and restores only to a new environment file, project and unused volumes. It keeps the existing app key so keyed PIN cooldowns and protected state retain their meaning. It generates no plaintext backup files. The standard alpha procedure is bounded to 128 MiB of uncompressed state and requires a separate procedure for larger deployments.

```sh
python deploy/recovery.py keygen --key-file /protected/location/recovery.key
python deploy/recovery.py backup --project <source-project> --env-file <source-env> --candidate <candidate.json> --key-file /protected/location/recovery.key --archive /backup/location/state.encrypted
python deploy/recovery.py restore --project <new-project> --env-file <new-env> --candidate <candidate.json> --key-file /protected/location/recovery.key --archive /backup/location/state.encrypted --web-port 8080 --sip-port 5060
```

Protect the recovery key separately from the archive. Restore on a host with the chosen SIP/RTP ports available, or stop the source services while keeping their data. The snapshot briefly stops the selected app after confirming no active gateway call. Other projects are not selected. Interrupted or rejected restores retain their new resources for inspection; do not delete original state as a recovery step.

After restore, check readiness, sign in to the console, inspect the active revision and run an actual handset call. Verify provider budgets and any configured resident slot. Upgrade only after the exact previous version is usable. An incompatible schema is recovered from the matching backup/version; swapping an image alone cannot reverse a migration.

`tests/live_recovery.py` prepares a custom revision, provider snapshot and request budget, a durable PIN cooldown and an actual FDM download in an isolated candidate. It backs up, restores to empty volumes, tests the console API/SIP and optional Chromium, then rejects a deliberately invalid app configuration and failing image and restores the prior usable configuration and image digests. It records backup age and measured restore elapsed time against the 24-hour recovery point and 4-hour recovery time objectives. Its result remains pending until an actual report is recorded.
