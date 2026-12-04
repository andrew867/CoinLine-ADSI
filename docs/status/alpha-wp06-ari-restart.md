# Alpha WP06: ARI application recreation qualification

**Status: controlled module-loading mitigation and the configured 20-cycle original workflow passed. Final release publication remains gated separately.**

The original [CI failure](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46302872782/attempts/1) occurred when recreating the app in demo-bank mode after ordinary synthetic bank calls. The app logged ARI `TimeoutError`; the gateway and database were healthy, and the gateway CLI still listed the Stasis application. These observations do not identify the cause. An [upstream Asterisk ARI teardown report](https://github.com/asterisk/asterisk/issues/2170) describes a potentially related class of failure on a different version and configuration; it is not established as the cause in CoinLine.

With the WP05 readiness changes, an isolated source-built stack ran `python tests/live_ari_restart.py --project <disposable-project> --cycles 8`. The initial real InfoLine and synthetic banking flows passed. Eight actual forced app recreations alternated demo/disabled mode while preserving the same gateway and database containers. Every recreation reported healthy and completed a genuine InfoLine welcome and Exit call. The final ordinary configuration also passed an actual InfoLine call. No ARI reconnect timeout was observed in these eight trials.

The repeatable test runs on scheduled and manually dispatched verification. When an error happens, the service categorizes connect, event or close phase, and the test records the isolated gateway app/channel state and whether ARI REST responded, without printing credentials or response content. The retry and protocol deadlines are unchanged. Those initial passing trials did not resolve the prior failure; the controlled experiments below establish the mitigation evidence.

The clean Linux [candidate baseline run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46347340405) passed all eight ARI recreation cycles along with the other selected standard cases. The subsequent [postroll candidate run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46349389051) reproduced the unhealthy app symptom immediately after successful database recovery and real synthetic banking calls. Compose reached its unchanged health failure bound when recreating the app in demo-bank mode. That run did not capture categorical dependency diagnostics, so it could not distinguish ARI registration, application startup, database readiness or another cause. The candidate runner records liveness/readiness HTTP status, container health and exit category, database readiness, DNS, ARI REST status, Stasis registration, active channel count and selected app log categories on failure. The diagnostic path does not reconnect or change a gateway application.

The [Linux verification run at `ad37f50`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46392185683) reproduced the failure after database recovery and synthetic banking. Application startup completed, then ARI logged `TimeoutError` twice in the `connect` phase. The database and gateway remained healthy; the gateway CLI still listed the application. This narrows the symptom to ARI connection or registration, but does not identify the lock, socket or teardown operation responsible.

Disposable CI stacks can now opt into a separate, bounded debugger helper on failure. It attaches only to the selected gateway, collects ordered function names per thread, then detaches. Reports discard arguments, memory addresses, thread identifiers and source paths. This helper is absent from runtime images and has no network. It is diagnostic instrumentation, not a fix. A failed attachment is reported as unavailable and does not count as causal evidence. No reply, readiness or reconnection deadline is extended.

## Device-state teardown evidence

The separate [diagnostic run at `47370f6`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46426104072) repeated the existing subscribe-all DTMF observer before each actual app recreation. Three recreations and subsequent InfoLine calls passed; the fourth recreation failed readiness. Database readiness and ARI channel REST remained available, liveness returned 200, readiness returned 503, and app logs recorded connect-phase timeouts. The gateway still reported the application and no active channels.

The bounded CI debugger captured these simultaneous ordered function paths:

- Teardown: `session_reset`, `session_unregister_apps`, `stasis_app_unregister`, `unsubscribe_device_state`, `remove_device_state_subscription`, `stasis_unsubscribe_and_join`, `stasis_subscription_join`, condition wait.
- Device-state dispatch: `device_state_cb`, `send_device_state`, `stasis_app_send`, `app_send`, `ari_websocket_send_event`, mutex wait.
- New registration: `session_create`, `session_register_apps`, `stasis_app_register`, `app_update`, `app_send`, `ari_websocket_send_event`, mutex wait.

This is observed evidence for the device-state teardown class described in the upstream report, not merely a similar error string. Object identities were intentionally discarded, so the retained report does not prove pointer equality between locks. The matched experiments below retain one immutable image set, fresh gateway lifetimes and the original observer case to distinguish the trigger from intervening gateway restarts.

The focused release change removes `res_stasis_device_state` from the gateway module allowlist. CoinLine uses channel/bridge/media events, not ARI device-state resources; this module is absent from the required dependencies of the selected channel API and no application device-state subscription is used. This avoids installing an unused event-source teardown path without patching Asterisk or changing the protocol. The subscribe-all DTMF test remains intact, and repeated recreation runs that observer before every cycle. The following actual controls and configured regression establish the result.

## Controlled result

The [three-case baseline experiment](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46427328205) retained one immutable app/database/gateway set and fresh equivalent gateway lifetimes per case. Both the no-observer control and explicitly closed subscribe-all observer completed 20 recreations and subsequent InfoLine calls. The original observer workflow failed after 10 successful recreations with the same teardown and event-send stacks. Observer presence alone therefore does not explain the intermittent trigger.

The [four-case controlled experiment](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46428230932), source `4d216414124821ae639f57e8379b909dacb98fe2`, then produced:

| Condition | Device-state module loaded | Successful recreations and subsequent InfoLine calls | Final readiness |
| --- | --- | ---: | --- |
| No event observer | Yes | 20 | 200 |
| Subscribe-all observer with observed client closure | Yes | 1, then failure | 503 |
| Original observer workflow | Yes | 1, then failure | 503 |
| Original workflow with module-loading change only | No | 20 | 200 |

Every case preserved its gateway container and start time throughout the recreations. Both failing cases retained healthy database/gateway dependencies, process liveness and ARI REST, but the same device-state teardown/event-send waits blocked replacement registration. The variant changed only the module-loading allowlist. The test compared SHA-256 values for the Asterisk executable and every module shared object and found them identical; app and database image IDs also remained identical. All observer exchanges recorded the actual sent and received DTMF vectors and client closure state. No deadline or assertion changed. The diagnostic job intentionally remains failed because its baseline cases failed.

The baseline gateway image ID was `sha256:b07de01f7c790b6e3cf240c3818c8871d0322917765cd56c993d13554a577045`; the loading-only variant was `sha256:b92c2e0fa73ab00b09bff0d784a66e1746285755dc3c0f8b655ffc43d07a9f17`. Both used app `sha256:76346fb153e26830800d282807b6a028ab6e2fd452434ffd731b253e2c37d90b` and database `sha256:997ec168f657b2ef94d95a27787e06a17b149766e2dd9766812f26b9305217b4`. Artifact `15386310766` retains the sanitized case reports and exact candidate. Its aggregate report SHA-256 is `a21ffa6d7cca61f11233b8517812272b9540f7e638ada93e41bf43f0d8b2b077`.

This demonstrates a causal mitigation for the reproduced failure path, not a repair of Asterisk's underlying locking implementation or proof of pointer identity. Release commit `76a846a` versions the same loading policy in `gateway.modules`; it is not a temporary diagnostic unload. The [regular verification at `0915cdd`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46429892524) passed its four jobs, including actual standard/SIP/resident workflows and native-mail/LAN inventory checks. The native-mail job checks loaded applications, dialplan and assets; it does not establish a physical mailbox dialogue. The regular pull-request run skips the separately dispatched 20-cycle recreation job. Final immutable-candidate checks and recovery are tracked separately and remain required before publication.

The manually dispatched [configured verification at `2317a895594566de8dfe19874100b4473ba6c91f`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46433680714) passed all four jobs, including 20 original-observer recreations with subsequent calls, the native-mail/LAN inventory checks and released ShadyBank contract. The later [immutable Linux candidate at head `92bd596`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46437277908) passed 26 selected standard results, including six recovery scenarios and the external-bank workflow. These close the configured mitigation and recovery checks for their recorded identities. Distribution approval, retained-image transport and the final coordinated release tuple remain separate gates.
