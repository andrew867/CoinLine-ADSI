# Alpha media tail qualification

**Status: server/standalone verification and one frozen native bench series have evidence; final packaged compatibility and physical qualification remain open.**

The external media channel previously stopped after rounding the signal up to a 20 ms boundary. The media adapter now appends one complete quiet PCM frame after that padding. The existing 100 ms preroll, frame bytes, FSK encoding, capability timeout, acknowledgment timeout and late-reply recovery policy are unchanged. The correlated media completion includes the additional frame.

`tests/test_media.py` checks aligned and unaligned signals, exact silence placement, WebSocket buffering and correlation of completion. The media test and all 11 protocol tests passed. `tests/live_media_postroll.py` used a separate synthetic emulator gateway, the standalone SIP terminal and an app image differing from the preceding demo app only in the media adapter. A real call selected News, returned to the welcome and exited by softkey in voice-between-screens mode. It decoded five valid SDC frames, the largest 211 bytes. A passive RTP metadata observer counted 422 PCMU packets and observed FSK signal runs of 12, 96, 84, 96 and 12 packets respectively, each followed by a contiguous complete silent 160-sample packet. No call media or caller information was retained by the observer.

The isolated integration demo app was then replaced while idle. Its gateway, database, published ports and runtime configuration remained unchanged; readiness returned healthy. The preceding image was retained for rollback. Native graphical firmware acceptance and the coordinated paid-call gate remain separate requirements. The earlier candidate digest is superseded and must not be used to qualify the new media adapter.

The coordinated native retest at a 480-sample playout cushion reported two complete long-frame exchanges in three calls. Successful exchanges decoded all 211 welcome bytes with zero framing errors and genuine A, D1 and B; the third call had an active media underrun and only 50 total bytes. The setting is therefore unstable and does not qualify the signal gate.

The native navigation trace showed a short loop transition while the terminal remained offhook. The test harness had treated that transition as immediate call teardown. Timestamped native evidence separated the subsequent return digits `1`, `0`, `0`; they accumulated in an untimestamped display after SIP teardown and did not constitute one `100` outpulse or route request. Read-only encoding from the exact welcome graph and voice profile produced 211 bytes with length octet `D0` and checksum `E5`. The News key parameter is `80 0C 10 4E 65 77 73 FF 4E 65 77 73 FF 31`; its return is the single ASCII digit `1`. The key map is `81 06 10 11 12 13 14 15`, followed by immediate voice transition `87 01 00`. The graph selects News within the current call. No `100` alias is required. A later 640-sample series passed three calls and failed the fourth with an active delivery gap, so that setting did not qualify reliability either.

## Isolated remote wire comparison, 30 November 2026

A separate remote gateway used the same nominated postroll app image and exact welcome bytes, while preserving the older service. This is a media comparison fixture, not the final release candidate. A passive capture used kernel receive timestamps and retained raw audio only in ignored local evidence.

The first call at `09:49:00.510673Z` decoded CONNECT but ended before its count acknowledgment. The estimated nonzero FSK end was `09:49:02.361880Z`; the final quiet packet's payload end was estimated at `09:49:02.395088Z`. The BYE at `09:49:03.402090Z` was 1.040210 seconds after the former and 1.007002 seconds after the latter. These estimates add the observed sample offset or payload duration to the packet's kernel timestamp. They do not measure terminal playout or the WebSocket completion event. D tone-bearing packets overlapped the BYE, and no count digit was captured before it. There is no demonstrated early acknowledgment clock in this capture.

After the companion receiver selected a smaller startup cushion, a call from `09:56:58.408136Z` through `09:57:37.794695Z` carried the complete dialogue. All 422 downlink RTP packets were sequence-continuous. The largest gap between packets with consecutive 160-sample timestamps was 20.214802 ms; the maximum kernel-to-capture read delay was 0.494893 ms. The offline decoder recovered these checksum-valid frames:

| Frame | Bytes | SHA-256 |
| --- | ---: | --- |
| CONNECT | 8 | `c57217db0c92701e906d6b151ab0d621a4649b3db3666c7ffb2e9d5a9b10d44b` |
| Welcome | 211 | `2ee129469116bb9886ca365650d4acfb8ea0ff419a0c1464cf197f80afcd24d9` |
| News | 181 | `47b6f7edfc5396a6d55f2ba3a8bc995cb5d06f174b3f3c1acfab350e45d9dfea` |
| Welcome again | 211 | `2ee129469116bb9886ca365650d4acfb8ea0ff419a0c1464cf197f80afcd24d9` |
| Release | 9 | `3db44a3ab12b36ed166a80b05c1b48050cf955b154104513ffba4ce562a8dfda` |

Actual captured uplink audio contained A, D1, the voice-mode B replies, and separate `1`, Back `0` and Exit `0` selections followed by the corresponding next exchanges. Decoder-generated acknowledgments were excluded. Reconstruction represented only unsent, marked idle timestamp intervals as zeros; it retained the captured active samples. This establishes one successful wire dialogue. Consecutive native calls, terminal display/input evidence, packaged compatibility and paid control remain separate gates. The app, FSK waveform, postroll and acknowledgment deadlines were unchanged for both calls.

A subsequent repetition attempt failed on its second call. Its remote downlink remained continuous, with a maximum contiguous kernel gap of 20.086502 ms. The D tone-bearing uplink packets arrived after the BYE. A later scheduling variant completed five calls, then failed on call six at `10:16:20.756486Z`. The remote capture decoded CONNECT, welcome and News; all 232 downlink packets were continuous, with a maximum contiguous gap of 20.197958 ms. News ended before its complete quiet postroll. Every one of the 52 uplink packets from `10:16:38.952978Z` through `10:16:39.983721Z`, spanning the final postroll through teardown, decoded to exactly zero PCM. No News D reply reached the gateway in that interval. These are failed repetition gates, not a qualified native series. Terminal consumption and scheduling diagnosis remain with the companion implementation.

## Ten-call wire corroboration

The subsequent uninterrupted series on 30 November 2026 ran from the first captured INVITE at `13:08:30.522892Z` through the tenth gateway BYE at `13:20:35.350962Z`. The native implementation's retained report identifies ten completed calls, 6,200 actual guest reads, zero active underruns/framing errors and matching rendered Welcome/News/Back pages. That remains companion-owned native evidence. Its tuple JSON SHA-256 is `f348d3807b29e4f3a801565398ef4d5ebd4a1195c5df8afba294ffdc24e30954`; its summary JSON SHA-256 is `574f00214abff375e3d102d9169c0bce14d9bc9462b7443f3f3b7e135cc8ab27`. Both file hashes were independently checked.

The server-side analysis independently found ten SIP dialogs, 4,220 downlink RTP packets, 50 checksum-valid frames totaling 6,200 bytes, and 50 D1 pairs in actual uplink audio. Each call contained separate `1`, Back `0` and Exit `0` selections, the same five frame hashes listed above, continuous downlink sequence numbers and a gateway BYE. The maximum gap between packets with consecutive 160-sample timestamps was 22.906262 ms; the maximum kernel-to-capture read delay was 2.576479 ms.

| Retained identity | SHA-256 |
| --- | --- |
| Bench app image | `1cb33a810ac3e3260cf66f6376a59a14f913a2b2cba965b8b0d592b3ca1a4533` |
| Bench gateway image | `ee413e4b97c29207cf55a24ce09c695f5a14e1d6c1c2dbddace18db93155da11` |
| Kernel PCAP | `4d8658fee3859ab30dc3530bf639a85a3972df120d309e5545a7ccf6ffd26362` |
| Analysis source | `d1165daa7cd465add80c845c345cead2de50cd743575a26596b6520d2b9997ca` |
| Wire report JSON | `aea4a146b6eee50d602dcdf66e6e9828eff95474cbc845d9549aa2acb8544c79` |
| Offline decoder image | `95bc908f1f65730795d0fc3eada234c9459ffa1686bf41a404b148113918b44d` |

The retained analysis command was `python build/alpha-qualification/remote-ten-call-series-1307/analyze.py`, producing `wire-report.json` beside the ignored synthetic capture. It pins the offline decoder by image ID and records the script, capture and metadata hashes. The decoder CLI returned **1** for every call because its top-level `pcm` acceptance criterion requires the fixed `COINLINE LAB` scenario. It was not a passing InfoLine acceptance command. The supporting result uses its checksum-valid frame events together with independently classified actual uplink tones and captured SIP/RTP; decoder-generated replies were excluded. No CLI criterion was broadened or exit code replaced. Marked unsent idle intervals were represented by zeros only for offline decoding, with active captured samples unchanged.

This corroborates the exact frozen bench tuple. The extracted/default package, Linux runtime, authenticated external-bank route, final ADSI candidate, ordinary paid controls and physical handset badges retain their own gates. The bench app/gateway are not substituted for the final release images, and no ACK timing change was made.
