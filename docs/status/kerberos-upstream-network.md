# Upstream propagation fixture

The hostname-corrected [run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46521528647), source `0fa017b67e01340b526943eb262f616152ebe32b`, completed the original credential-cache case. All four rebuilt package files and baseline/candidate library hashes matched the [preceding component tuple](kerberos-component-results.md). Its component report remained exactly `c5438aefb88d01eeb4d98c3408b3577f5a4b6a1164986fb82e11f4e799eb064b`. The complete suite subsequently reached its unchanged 900-second bound while `t_iprop.py` was active. That was an incomplete result, not a full-suite pass.

A bounded diagnostic then ran the original `t_iprop.py -v` with unbuffered output against a new copy of the retained build; the original volume remained read-only. Its first full resynchronization printed `getaddrinfo: Name or service not known`, received the resynchronization grant and waited for the absent listener. The diagnostic stopped at its declared 120-second observation bound. It did not replace the original full-suite gate.

The unchanged source routine `get_wildcard_addr()` in `src/kprop/kpropd.c` uses `AI_PASSIVE | AI_ADDRCONFIG`, trying IPv6 then IPv4. Its error path exits the listener child before binding. The exact corresponding calls in a network-none container returned `EAI_NONAME` for both families. That container had only `lo`; removing `AI_ADDRCONFIG` in the diagnostic control returned wildcard addresses. No flag was removed from the upstream source. The [Linux man-pages description](https://man7.org/linux/man-pages/man3/getaddrinfo.3.html) explicitly excludes loopback when deciding whether an address family is configured for this flag.

| Retained evidence | SHA-256 |
| --- | --- |
| Actual narrow verbose output | `b631580fdb7a163d7370ff0c20c81acdef92b3b3ee5acf9ccd052c041bf5f6c4` |
| Narrow diagnostic source/library/process/socket report | `da3218c039dd659040a9445bebe97b31378ca3e837fc2e727ed55cc1074536fc` |
| Exact address-configuration primitive/control | `c09c2bed59b62ab364bb8b27145b38a16f8e7045f637e1b7eecc173c5699991e` |
| Original credential-cache success after hostname correction | `a48b1205ef174106009bb3b67469ca30f6b49b112d808ce2760f275f39be0a85` |

The private files are under `build/kerberos-hardening/`, with names `iprop-local-r2-verbose.log`, `iprop-local-r2-diagnostic.json`, `addrconfig-network-none.json` and `hosted-v3/candidate-source-build-lib-krb5-ccache-testlog`. The narrow case used linked build-tree libraries, recorded separately from the stripped package payloads. The first narrow attempt lacked upstream's generated `runenv.py` and failed before running a realm; it remains retained as invalid setup evidence.

The next fixture uses a new internal-only Docker bridge with a sole test container, no published ports, loopback-only configured DNS and no outbound default route. It retains capabilities, assertions and the original full-suite bound. The internal bridge still has a host-gateway boundary; it is not network-none or absolute host isolation. Actual interfaces, routes, network configuration and listener lookup results must be retained.

The original propagation case ran first with verbose diagnostics in [run 46527906328](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46527906328), source `807b0bedb02b89f05ba337d4cf90f81462d0fe3e`. It passed, then the unchanged full configured suite passed. Both the original assertions and full-suite bound were retained. Package/library hashes matched the preceding tuple exactly. The [component result](kerberos-component-results.md) records final report identities and configured skips. This closes the observed network-fixture failure; actual app/database callers, distribution review and release publication remain separate. No upstream/library change was made for the fixture defect.
