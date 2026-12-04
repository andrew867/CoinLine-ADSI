# Run the CoinLine ADSI lab

Use Docker with Compose 2.24.4 or later and Python 3.11 or later. On Windows run the commands from MSYS2 MINGW64 and make the Docker and Python executables available on its path. The first build compiles Asterisk 22.12.0 and the standalone SIP handset from source and takes a long time.

The one-command source bootstrap creates the ignored environment file, verifies the Compose configuration, builds the images and waits for a healthy app/gateway. It does not rotate existing credentials or reset volumes.

```sh
python deploy/bootstrap.py up
python deploy/bootstrap.py view
```

Run `view` in a separate shell. The default project uses `.env`; other named projects use a separate `.env.<project>`. For example, `python deploy/bootstrap.py up --project adsi-local --web-port 8082 --sip-port 5068` uses a different project, DB volume and source image tags. Repeat the same arguments with `view`. The `native`, `emu` and `co-lan` source profiles select their corresponding overlay. The no-auth emulator transport remains loopback-only; the LAN profile requires explicit `--bind` and `--peer` private IPv4 settings. The bootstrap does not enable live provider or banking modes. `config` checks the selected Compose configuration without printing environment values. Existing settings are preserved; choose a new environment file if changing the initial project or port selection.

The manual source-build commands below remain useful for protocol and CI testing.

```sh
python deploy/init_lab.py
docker compose --profile verify build
docker compose --profile verify up -d --no-build --wait app gateway reference
```

The initializer creates an ignored `.env` with generated lab credentials. The web console listens at `http://127.0.0.1:8080`. Use `sed -n 's/^ADSI_ADMIN_PASSWORD=//p' .env` to read only the console access code. `ADSI_WEB_PORT` changes the local HTTP port. The lab SIP endpoint uses identity `lab` and `ADSI_SIP_PASSWORD`. SIP and RTP bind to loopback by default, and `ADSI_SIP_PORT` changes the host SIP port. The SIP test client connects over the Compose network, which also avoids restrictions of host-to-container RTP NAT. A physical path requires a verified advertised address, codec, DTMF and FXS profile.

| Extension | Function |
| --- | --- |
| 6500 | Static ADSI interoperability exchange with the `Go` softkey and voice fallback |
| 6501 | Published application. The initial revision is CoinLine InfoLine. |
| 6502 | Synthetic balance demonstration, gated by `ADSI_DEMO_PIN` |
| 6503 | Resident feature lab route, enabled with `ADSI_FDM_ENABLE=1` and a one-shot approval |
| 6504 | Private local InfoLine test, enabled with `ADSI_LOCAL_PRIVATE_CALLS=1` and local banking enrollment |
| 6505 | Optional native Asterisk voicemail access |
| 6506 | Optional native Asterisk visual directory |
| 6507 | Leave a message in the optional native lab mailbox |
| 6508 | Optional ShadyBank member banking, authenticated lab SIP only; see [ShadyBank setup](shadybank.md) |
| 2374 | Public InfoLine in the separate [CoinLine-emu overlay](millennium-interop.md) |

```sh
sh tests/check-modules.sh
sh tests/smoke.sh
python tests/live_api.py
python tests/live_sip_app.py
python terminal-emu/view.py
```

Use `PYTHONPATH=service python -m coinline_adsi.pcm` to generate signed 16-bit little-endian mono PCM at 8 kHz. Pipe it through `docker compose --profile verify run --rm -T --no-deps terminal-emu pcm` for an independent SpanDSP decode without SIP.

Install the service requirements to run the Python verification scripts outside Docker. Use `PYTHONPATH=service python tests/check_pcm.py` for seeded noise, clipping and missing-frame checks. `python tests/load_lab.py` exercises the clean SIP profile with 100 calls and 10 persistent clients by default. `python tests/live_capacity.py` holds ten sessions to check that the next caller receives a controlled busy response. Keep the stack otherwise idle during these runs. Call traces from `tests/smoke.sh` are retained in its local ignored run directory.

Run `sh tests/rtp-impairments.sh` on an idle, isolated reference service with Linux traffic-control support. Its helper applies seeded jitter and deterministic spill packet drops to the reference container's outgoing RTP port range, then restores its default queue. The helper needs `NET_ADMIN` in the reference container's network namespace.

Run `python terminal-emu/view.py` from the checkout and open `http://127.0.0.1:8091` for the separate SIP terminal UI. Dialing starts a `terminal-emu` container and its PJSUA2 call. The authoring console simulator instead exercises the graph with fixed fixtures. In Applications, save a valid draft and publish it to apply the revision for new calls on extension 6501. Application history provides rollback to an older revision. The graph editor supports focusable nodes and explicit transition fields.

For extension 6501, enter an optional synthetic ten-digit caller ID in the terminal UI to exercise Canadian NPA-NXX routing; leave it blank for manual location selection. The SIP endpoint still uses the generated lab credential. The caller ID is never used as private banking authorization.

## Provider configuration

Set `ADSI_REGIONAL_ENABLE=1` in `.env` for the Canadian provider catalogue and assign local values to `ADSI_HEADLINEFEED_KEY`, `ADSI_TWELVE_DATA_KEY` and `ADSI_ALPHA_VANTAGE_KEY` to activate the corresponding services. Recreate the app container after changing the environment. The [regional configuration reference](../spec/regional-providers.md) describes all endpoints, stock sectors, Canadian lottery routing, quotas and current gaps. The public-provider cache uses a named Docker volume. The sample application migrates automatically only if its original draft and published route are untouched; user-authored revisions are preserved.

Fixture content is labeled `DEMO`. In Setup, an operator may define ECCC Datamart sites using `place`, `province`, `code` and `zone`. The `prefixes` map keys six-digit CNA assignments to site identifiers. The caller can confirm or change the suggested city. The optional `manual` catalogue accepts attributed news, quotes and draw results after the operator confirms the intended use is permitted. See the [data contract](../spec/data-and-access.md) for field and freshness rules.

For example, set `sites` to `{"st-johns":{"place":"St. John's","province":"NL","code":"s0000280","zone":"America/St_Johns"}}` to add the verified ECCC catalogue site to the location menu. [ECCC site catalogue](https://dd.weather.gc.ca/today/citypage_weather/docs/site_list_en.csv)

Download a CO-code CSV or ZIP from the Canadian Numbering Administrator. Supply a curated exchange-area map such as `{"NL":{"St. John's":"st-johns"}}` to `python deploy/import_cna.py <snapshot.csv> <exchange-map.json>`. The output contains the `prefixes` object for Setup and a CSV checksum for the import record. [CNA assignments](https://www.cnac.ca/co_codes/co_code_status.htm)

Use `feeds` to enable individual approved operations. Supply the corresponding HTTPS `ADSI_FEED_NEWS_URL`, `ADSI_FEED_MARKET_URL` or `ADSI_FEED_LOTTERY_URL` to the app container, with an optional matching `_KEY` for bearer authentication. The news adapter accepts RSS. The market and lottery adapters accept a JSON object keyed by the configured instrument or game, using the manual catalogue fields for each record.

The glossary is enabled by setting `assistant` to true. An optional HTTPS Chat Completions endpoint can be supplied with `ADSI_MODEL_URL`, `ADSI_MODEL_NAME` and `ADSI_MODEL_KEY` in the app container environment. It receives a question from the public glossary and public reference text. The available deployment modes and source constraints are in the [data contract](../spec/data-and-access.md).

## Controlled resident and private labs

For a single-operator local SimpleFIN connection test, set `ADSI_LOCAL_BANK_ENROLLMENT=1` in the ignored `.env` and recreate the app. The initializer supplies `ADSI_DATA_KEY`, which must remain stable. Sign in to the console using the existing access code and open `/bank` on the same loopback web origin. Create a dedicated SimpleFIN connection and Setup Token for InfoLine; do not reuse an Access URL or token from another application. Paste the Setup Token into the password field and claim it once. The returned Access URL is encrypted in PostgreSQL before account discovery runs. A reload or failed account request uses **Resume saved setup**, without another claim. Choose an account, an alias and the intended line number, then use **Test read-only connection** to verify the balance and recent transaction retrieval. The line number is stored as a keyed index.

To exercise the enrolled account from the local standalone terminal, set `ADSI_LOCAL_PRIVATE_CALLS=1` and retain the loopback SIP bind. Dial 6504 using the enrolled ten-digit caller ID, then choose Finance, Banking and Private account. Enter the challenge shown on the display into `/bank` and key the returned eight-digit approval code into the terminal. Use the Trans softkey to view up to ten most recent posted transactions, Next to page and Exit to clear the display. The local extension requires the authenticated lab SIP endpoint and console approval. The emulator suppresses private signal traces and clears its display on hangup. Production private routes retain OIDC and physical endpoint qualification requirements.

An uncertain claim result requires checking or revoking the connection in SimpleFIN Bridge before discarding the pending setup and generating another token. The app reserves a persistent limit of 24 account-list requests per UTC day and 24 requests per enrolled account per UTC day. A balance and transaction verification consumes two account requests. The connection test reports the source balance timestamp and flags stale or future-dated data. Telephone balance presentation still requires a timestamp within the preceding 48 hours. No setup token is saved in a configuration file or source artifact. [SimpleFIN developer guide](https://beta-bridge.simplefin.org/info/developers) and [protocol](https://www.simplefin.org/protocol.html).

Resident download uses the optional 6503 route. Enable it on an isolated lab deployment, then save a printable display and version in the authenticated `/api/v1/features` endpoint using its current ETag. Set `approved` to true to allow one attempt. The standalone terminal accepts the disposable slot only in its `fdm` scenario and persists the committed active display. Run `terminal-emu resident` with the same state file to read it after a restart. With this route enabled and no pending approval, run `python tests/live_resident.py` for the verification exchange. The synthetic balance check uses `python tests/live_balance_demo.py`.

Private enrollment requires a HTTPS origin, a configured OIDC provider and a deployment-specific encrypted data key. Set `ADSI_WEB_ORIGIN`, `ADSI_OIDC_DISCOVERY`, `ADSI_OIDC_CLIENT`, `ADSI_OIDC_SECRET` and `ADSI_DATA_KEY` in the app environment. The callback is `/auth/callback` and the enrollment page is `/bank`. A private, authenticated SIP route mapped by the administrator to `private-balance` is required. Enable `ADSI_PRIVATE_BALANCES=1` only after the route, endpoint display retention and institution pass their qualification. The lab dialplan offers the synthetic balance route by default. For an enabled private route, eligible, unlinked and ineligible callers see the same approval prompt and failed-code flow. Caller ID is only a lookup hint; an unlinked call never creates a real approval or reads financial information.

An OIDC-enabled console uses `ADSI_OIDC_OPERATOR_SUBJECTS` as a JSON map of provider subjects to `administrator`, `publisher`, `author` or `viewer`. Authors manage their own drafts. Publishers control active revisions and administrators control provider and resident-feature configuration.

## Recovery and GitHub

Use the [alpha recovery procedure](alpha-recovery.md) for a consistent encrypted snapshot of the standard laboratory and a fresh-volume restore, including configuration, provider quotas and resident state. Protect its recovery key separately. The older `backup.sh` and `restore-check.sh` commands cover PostgreSQL only and do not establish complete application recovery.

Run `python tests/live_recovery.py --candidate <candidate.json> --project <idle-synthetic-project> --env-file <project-env> --output <new-ignored-directory> --browser` for the isolated recovery and failed-canary rehearsal. It uses the selected immutable image set, restores into unused volumes, checks an actual call and browser, and verifies recovery after invalid configuration and a deliberately failing image. Automated shared-environment promotion remains held pending the release decision.

The workflows in `.github/workflows/` verify changes, build release images with SBOM and provenance, and qualify those exact digests in the lab. The release workflow attaches the qualified digest pair to the GitHub release. Promotion selects that release and expects a dedicated Linux deployment runner with Docker, GitHub CLI, jq, a provisioned lab smoke client and environment protection. See [delivery requirements](operations.md).
