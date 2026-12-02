# Bounded service logs

New gateway, app, migration, PostgreSQL and reference containers use Docker's `json-file` driver with `max-size: "10m"` and `max-file: "3"`. The handset container keeps its intentional `none` driver. The emulator and private LAN Compose overlays inherit these defaults.

Docker rotates old service output as the configured files fill. This is operational retention, not permanent acceptance evidence. Preserve needed diagnostics in a separate capture with an explicit duration and byte limit, retain a compact result and hashes, and state any truncation. Rotation can discard the beginning of a fault. The default Asterisk console still records notice, warning and error; this change does not enable verbose tracing.

The policy applies when a container is created. It does not alter existing containers, logs or volumes. Adopt it during the next deliberate supported deployment; do not recreate a retained test service or erase its logs to apply this document. See [Docker's driver documentation](https://docs.docker.com/engine/logging/drivers/json-file/) for the option semantics. Use the supported `docker logs` API rather than accessing daemon log files directly.

`tests/live_logging.py --image <pinned-local-app-image> --project <isolated-project> --output <new-directory>` checks the rendered configuration and actual service settings. It creates one separate finite writer with a generated payload below 48 MiB, the actual `10m`/three-file policy, one CPU and 128 MiB memory. The body budget is 65 seconds, with cleanup reserved inside the declared 90-second bound. Its retained Docker log output must omit old fixture records and retain the final marker. The fixture has no network or writable host mount. It never changes the existing services being inspected.

The candidate workflow runs that check after bootstrap and reference startup and retains only the compact JSON report. A wait failure remains failed if a later cleanup also times out. Unknown cleanup state is explicit and requires reconciliation before a retry; it is not a passing rotation result.
