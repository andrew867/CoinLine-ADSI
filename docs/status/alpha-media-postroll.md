# Alpha media tail qualification

**Status: server and standalone terminal verification passed; native signal and navigation qualification remain open.**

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
