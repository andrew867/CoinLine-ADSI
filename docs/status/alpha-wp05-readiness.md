# Alpha WP05: PostgreSQL readiness and recovery

## Observed defect and corrections

The pre-fix application returned HTTP 200 and `{"ready":true}` when the dedicated PostgreSQL container was explicitly stopped (`exited`). The revised readiness endpoint uses a bounded fresh database connection, verifies access to the routes table, and returns 503 if the configured database is unavailable. `/live` remains independent from dependency readiness. Compose continues using `/health`.

An intermediate real recovery test reached healthy HTTP and Compose status, but the first database-backed application request failed with HTTP 500. The app log identified `psycopg.errors.AdminShutdown` from a stale pooled connection. The pool now checks connections on checkout and discards dead sockets before handing them to requests.

The local verification also encountered Docker Desktop observer and terminal startup delays. One `docker inspect` observer exceeded its original 10-second command timeout, and a subsequent interactive test had an empty terminal trace. The Docker event timestamps for that terminal showed 2.215 seconds from actual container start to cleanup. The test controller now waits for an opt-in terminal call-start marker before applying its original 12-second initial display bound. The Docker observer timeout was adjusted independently. No CAS, FSK, acknowledgment, call media or service health deadline changed.

## Verification

The source-built app and standalone terminal ran in a separate synthetic Compose project, with separate volumes and no public SIP or real-account access. The following final sequence completed successfully:

| Test | Result |
| --- | --- |
| `PYTHONPATH=service python -m unittest discover -s tests` | 91 tests passed, including 5 new readiness/pool/liveness tests. |
| `python tests/check_design.py` | Passed. |
| `docker compose build app`, `docker compose --profile verify build terminal-emu` | Passed. |
| `python tests/live_readiness.py --project <disposable-project>` | Passed. Real LAB call before stop, PostgreSQL explicitly stopped, HTTP readiness 503 with liveness 200, actual Compose unhealthy state, restored DB, healthy status, unchanged application container, real LAB call after recovery. |
| Database-backed workflows within that regression | Passed. `live_sip_app.py` verified revision pinning across two actual SIP calls and synthetic caller-ID/location selection; `live_balance_demo.py` verified valid code after wrong attempt, Finance Banking, synthetic activity and display clearing. |

This closes the PostgreSQL availability and stale-pool portion of AT12. It does not close gateway interruption, intermittent ARI recreation, migration compatibility, or coordinated native terminal acceptance. The prior failing runs remain documented, and no actual account or physical handset was involved.
