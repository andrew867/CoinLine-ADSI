# Shared graphical and rating fixtures

**Status: independent long-frame decoder and route contract verification passed; native terminal and paid-call acceptance remain open.**

`tests/alpha_pcm_fixture.py --output <new-ignored-directory> --verify` generates a 252-byte SDC frame with four 20-character display lines, six physical softkey definitions and a voice transition. The clean and damaged 8 kHz signed little-endian PCM vectors contain 47,134 samples each. The damaged control replaces 160 samples beginning at zero-based sample 23,454 with silence; it does not shorten the stream or change subsequent sample positions. The generator records exact frame bytes, expected display, keys, voice state, sample count and waveform hashes. Generated PCM remains outside Git.

The standalone terminal decoded the clean CONNECT, long display and release frames, preserving all four lines and six softkey labels. The damaged vector did not accept the long display. This is a deterministic decoder fixture, not evidence of native graphical firmware behavior or a physical handset.

The [route fixture](../../fixtures/scenarios/alpha-co-route-contract.json) declares the nine exact ADSI targets, 27 synthetic free aliases, the loopback subset and excluded route examples. It also defines a separate 25-cent synthetic ordinary voice-sink control. The unit checks confirm exact alias uniqueness, zero free cost and absence of the paid number from the ADSI route set. The paid cost is an input for a controlled qualification, not an observed quote or payment. The companion manager and central-office tests must provision and exercise the fixture before AT26 and AT27 can pass. No ordinary carrier or public PSTN route is specified.
