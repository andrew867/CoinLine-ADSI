# Alpha media tail qualification

**Status: server and standalone terminal verification passed; native graphical terminal retest pending.**

The external media channel previously stopped after rounding the signal up to a 20 ms boundary. The media adapter now appends one complete quiet PCM frame after that padding. The existing 100 ms preroll, frame bytes, FSK encoding, capability timeout, acknowledgment timeout and late-reply recovery policy are unchanged. The correlated media completion includes the additional frame.

`tests/test_media.py` checks aligned and unaligned signals, exact silence placement, WebSocket buffering and correlation of completion. The media test and all 11 protocol tests passed. `tests/live_media_postroll.py` used a separate synthetic emulator gateway, the standalone SIP terminal and an app image differing from the preceding demo app only in the media adapter. A real call selected News, returned to the welcome and exited by softkey in voice-between-screens mode. It decoded five valid SDC frames, the largest 211 bytes. A passive RTP metadata observer counted 422 PCMU packets and observed FSK signal runs of 12, 96, 84, 96 and 12 packets respectively, each followed by a contiguous complete silent 160-sample packet. No call media or caller information was retained by the observer.

The isolated integration demo app was then replaced while idle. Its gateway, database, published ports and runtime configuration remained unchanged; readiness returned healthy. The preceding image was retained for rollback. Native graphical firmware acceptance and the coordinated paid-call gate remain separate requirements. The earlier candidate digest is superseded and must not be used to qualify the new media adapter.
