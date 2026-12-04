# Native graphical banking qualification

**Status: authenticated native banking, retained bank/app restart and the three assigned banking aliases passed on their recorded tuples. Final release pairing and the separate paid controls remain open.**

The graphical terminal ran user supplied ADSI compatible terminal firmware in the emulator. The test used authenticated SIP extension 6508, the existing native PCMU/in-band media path, unchanged ADSI deadlines and the 20 ms server postroll. It used the released external ShadyBank service with synthetic PostgreSQL/Redis accounts and verified HTTPS, rather than the in-memory bank. The initial call set mapped an already admitted diagnostic alias to 6508. Subsequent assigned-route qualification is recorded below.

| Identity | Recorded value |
| --- | --- |
| ADSI source | `0915cdd0a790d39668db5d03b30adc6c6e0e84e7` |
| App index | `6153ef7f1bd4317b1903d0093434306f5324d6c9b64b7f86848abaa113bf317b` |
| Gateway index | `fbc2b51f0ed8a6a2ba2b3eb136f25eedb8ffda1d273ceabf69606b4e0f914f1d` |
| Bank source | Released contract recorded in [external banking](alpha-external-bank.md), commit `4fb8fc3f78c2ae60e5cd8ffec0a097ee1feed910` |
| Bank API image ID | `8791254839fdbbef53acc5727f22064bae3d00338d2a3b0cf4e0386982bc29a8` |
| Executed emulator source | `904ad4ac973c1b38fba9ebbb321119bc0e48d2de` |
| Emulator runtime image | `50643ad1da61d62e56659ef149aeb73a0bbef885469e63c7d3a836af5f698647` |
| Input/preparation tuple SHA-256 | `28b3156e230a006dad3ab804c21908a22fc954921cd2ba6b80cdc56f45a74178` |

The first actual call completed card/PIN login, balance, history and transfer cancellation. An immediate independent read-only SQL snapshot confirmed no new posting. One subsequent physical Confirm action produced one synthetic 1.25 transfer. Its actual request UUID joined to the committed ledger transaction; no request identity was invented from the transaction number. The second call used the same running emulator process, displayed the revised balance and activity, and left the ledger unchanged. Full card numbers, PINs and operation identities stay in private receipts.

The reviewed native result recorded 100.00% speed over 332 emulated seconds, 31 checksum-valid received frames containing 3,814 bytes, 31 genuine D1 acknowledgments, zero active PCM underruns, zero framing errors and two clean worker exits/remote clears. The native summary SHA-256 is `ef59ad28a3cc54b3a50e6ba3b941fc9f05d24ee6f662dc592b36a389fc8a665d`.

Independent captured-wire decoding found two dialogs, 2,362 downlink RTP packets, the same 31 frames/3,814 bytes and 31 actual uplink D1 pairs, split 21 and 10 across the calls. Downlink sequences were continuous, with maximum contiguous source-kernel packet gap 20.681116 ms. Decoder-generated replies were excluded. The standalone decoder's LAB-specific PCM command returned 1; no banking fixture pass is claimed from that command. The supporting evidence is the actual valid frame events and captured uplink/call events, corroborated by the native receiver and ledger.

| Evidence | SHA-256 |
| --- | --- |
| Captured two-call snapshot | `129b476e5af939926a1e6f2d6514dee61092293740221989b58dfb62d734e419` |
| Wire analysis source | `a6df5500ac5ca52c39147246b0dbf087d8cc2d555bde5999a4d1e3a226b20de5` |
| Wire report | `e99d633a3e535ac026af69c64f349d8788a848f3ebff7a02d3fc0fb0d378f7ea` |
| Cancel ledger witness | `0017c05091da1c898bde87cd7e35130b8a28c43d473b8cd5dd70877203c590f5` |
| Posted ledger witness | `b6c475e311adae27fd857628d5c63924d6be49fbba5e76484602b5914185ebab` |
| Actual operation/transaction audit | `f035f1bc70ea6bd705a85c9244f7ab98318f273f91f4f2e5130622e41b476a43` |
| Ledger after the second call | `d4c59e7cdfd15fd4c652c9c320b664b67b7d4dc40df2723eccd2db415b553de7` |
| Operation audit after the second call | `7f23e7c9001ab621749b47f22bb39a541c67e7cb70d8a38d510aa42f06c675bb` |

After both calls cleared and zero active channels/calls were verified, the owned bank PostgreSQL and Redis containers, bank API/TLS services and ADSI app were restarted. The ADSI gateway and its PostgreSQL container stayed running. Container/image identities, mounts, configured credentials and actual ledger/operation rows were retained. Verified-CA TLS health and app readiness recovered; no seed or transfer was run. The restart report SHA-256 is `8b009b54fa3653be145b347c4a97c300b38c99449d4df1add318e03f91e7c33d`. Its recorded UTC interval is `2026-11-30T16:00:50.679300Z` through `2026-11-30T16:01:35.876058Z`.

The read-only native warm call then used the actual post-transfer terminal state and the restarted services. The preparation tuple SHA-256 was `5abe071539a77241026d850200731ae9d6499e9ed7062f81c4e121c323850a2d`; executed emulator source and image remained the same. The reviewed result recorded 100.00% speed over 115 emulated seconds, 10 received frames/1,123 bytes, 10 genuine D1 replies and zero invalid frames, framing errors or active PCM underruns. The balance and history screenshots were also inspected independently. SQL and operation audits after the call matched the actual posted ledger, with no Send action or additional transfer.

Independent wire decoding found one dialog, 713 downlink RTP packets, the same 10 checksum-valid frames/1,123 bytes and 10 actual uplink D1 pairs. Sequences were continuous; the maximum contiguous source-kernel gap was 20.383614 ms. The LAB-specific decoder exit limitation remains the same as above.

| Post-restart evidence | SHA-256 |
| --- | --- |
| Native reviewed summary | `8e3712f1116d72929d1a2000b2f2bcd15e58e0fa2828f77708486d6865db9eab` |
| Captured call snapshot | `c3b935abc4e038bac4eb6296a53166cfe6a06de93049e5c0974718a05ed2477a` |
| Independent wire report | `43351f7858affcec3df5ee3a070a0de1f3a88971b90572b67d895ee8720c9b82` |
| Ledger witness after the call | `80c6a1bbb9f0591171bd72590ac5beea93cb3420ead91611eb9f3d200202f758` |
| Actual operation audit after the call | `150040408dd6001127329881f68d74b0ed3032e79bae9d7710f6b611c319dd19` |

The preceding calls establish the authenticated external-bank emulator slice for the recorded diagnostic route and candidate. They retain the actual ledger for the subsequent read-only assigned-route checks.

## Assigned banking aliases

After the native terminal received and persisted the selected NCC routing table, it made three calls through the product-assigned ten-digit, eleven-digit and four-digit banking aliases. The first reached the card prompt and completed read-only member login, balance and history. The other two reached the card prompt and cleared. All three used the same running emulator process and the preserved external bank service; no transfer, reseed or service restart was performed.

The reviewed native summary recorded 99.99% speed over 229 emulated seconds, 14 received frames containing 1,421 bytes, 14 genuine D1 replies, three clean worker stops and final on-hook. The operator reviewed the prompts, first-call balance/history and idle screens. Independent SQL and request audits left the posted ledger unchanged.

The preparation tuple SHA-256 is `511cf0ca26f02ca90923095e26a4ccb3c90f64989d8466653f256533d5f8eda1`. Executed runtime source/image remain as recorded above; acceptance forwarding source is `992178c772c88d9a913babbc1b825761a9d453c0`, and backend source is `01ad8b27d152e77c21104e3d6d01f5b522cdffaa`. The native summary records zero invalid serial frames, framing errors and active-signal PCM underruns. These distinct component identities must stay attached to the result.

Independent gateway capture found three authenticated 6508 dialogs, 917 downlink RTP packets, 14 checksum-valid frames containing the same 1,421 bytes and 14 actual uplink D1 pairs, split 10, 2 and 2. Sequences were continuous; the maximum contiguous source-kernel gap was 20.747019 ms. The gateway sees destination 6508 for all three calls. The native terminal/CO observations establish the dialled aliases; the gateway capture corroborates the resulting service dialogs. The LAB-specific decoder exit limitation remains unchanged.

| Assigned-route evidence | SHA-256 |
| --- | --- |
| Reviewed native summary | `b5afa139fd9454844305fde1a15c9b5e759f64b8358be7e135f635dd43232e89` |
| Captured three-call snapshot | `440b0d6a70d775915507d6fb0a142635615b12bd8a4fd681275ae202efb66f10` |
| Independent wire report | `1600b87bb24b5c95b5c50507f766ff82e1bda0772d0d3d32059b00b6fcdf5b9f` |

This extends route coverage for the preserved service and terminal state. The final immutable release pairing, packaged-platform controls, separate paid/adjacent-number controls and physical handset qualification remain separate gates. Keep the actual bank state for any further read-only acceptance.
