# PAY-01 ordinary voice peer readiness

**Status: the separate ordinary voice fixture passed standalone SIP, media, clear and admission checks. Native payment and final release pairing remain separate gates.**

The payment acceptance path needs an ordinary answered synthetic voice destination in a new isolated project. It must preserve the existing member bank, ADSI gateway, routes, credentials and ledger. A routing fixture must not grant free calling, manufacture payment authorization or substitute for the terminal's actual tariff/card admission.

## Existing behavior

The emulator's local CO can recognize one exact outpulse target, provide normal polarity answer, deliver 440 Hz when its receive queue is empty, and clear on the terminal's ordinary release. Its `COINLINE_OUTBOUND` selection identifies that exact transport target. The acceptance helper's `free_call` name does not change the telephone's tariff tables. This local mode provides analogue answer/audio evidence; it is not an echo server or SIP/PCMU peer qualification.

The existing private direct `LocalVoiceRoute` accepts exact numeric aliases and destinations of 1 through 15 digits, a loopback/private IPv4 address and port, and optional `username` plus `password_env`. It uses the native media worker and supports authenticated INVITE without registration. The route mapping is separate from payment/rating policy. The registration-based carrier path is a different media contract and cannot inherit this direct path's qualification.

The ADSI standard gateway supplies an existing PJSIP endpoint contract: generated Digest credentials, UDP SIP, PCMU/8000, in-band DTMF, symmetric RTP and no direct-media bypass. Registration is unsupported by that minimal profile. Its current dialplan routes to ADSI applications. Optional native routes provide voicemail/directory, not a paid voice sink. Neither `app_echo` nor `app_playback` is in the current selected module lists. The legacy loopback NCC SIP helper is also not an ordinary voice service.

## Required isolated SIP contract

| Boundary | Required contract |
| --- | --- |
| Instance | New private project, generated credentials and an unused explicit IPv4 /28. No published host ports or reuse of member 6508. The protected handoff records its actual network/address. |
| Dialled target | Prepared card selector input `13335550124`, expected normalized outpulse `3335550124`. Only those exact CO aliases map to SIP `3335550124`. Actual outpulse after natural authorization still requires native evidence. No number-pattern routing or public fallback. |
| SIP destination | Only `3335550124` on UDP 5060. The CO joins the private Docker network explicitly and uses the handoff's numeric gateway IPv4 address. Gateway RTP ports are 18000 through 18039. |
| Admission | A fresh generated endpoint credential referenced by environment name, not embedded in the route JSON or logs. Digest INVITE can reuse the existing direct bridge contract; do not require successful REGISTER from the minimal standard gateway. |
| Media | Negotiated PCMU/8000 with 160 samples per 20 ms packet, actual RTP in both directions, and a known nonzero synthetic voice/tone source. Ordinary voice behavior supplies no ADSI CAS, menus or generated terminal acknowledgments. |
| Answer | Actual SIP 200/ACK precedes the CO's ordinary answer supervision. The terminal and backend must independently show the authorized call state. No forced off-hook, answer or paid state. |
| Clear | Caller release produces the real SIP teardown, stops media, clears the fixture channel and restores the ordinary CO/terminal idle state. Record dialog and media identities before and after; retain failures. |

`tests/paid_voice/extensions.conf` now supplies the single destination. Its separate controller reuses the selected app/gateway's PJSIP, ARI bridge and WebSocket media facilities. It sends synthetic 440 Hz audio, never starts an ADSI session, and clears after a 60-second voice bound. Existing preroll/postroll and ADSI acknowledgment deadlines are unchanged. This is a release-bound test fixture, not an InfoLine application or merchant service.

The PJSUA2 probe uses PCMU and a null audio device, measures received 440 Hz, sends actual in-band digit 5 followed by synthetic 660 Hz, and exercises caller or server clear. The passive parser/capture sends no replies. No SIP stack is implemented by the fixture.

## Standalone reproduction and results

Use MSYS2 MINGW64 on Windows. Select an exact candidate manifest, unused project/output names and an unused private IPv4 /28 after checking Docker allocations and host routes. Set `PAID_VOICE_SUBNET` to that subnet. The first attempt failed before SIP because automatic Docker address pools were exhausted; no network was pruned or existing service replaced.

```sh
docker build -f tests/paid_voice/Dockerfile -t coinline-adsi-paid-voice-probe:qual .
python tests/live_paid_voice.py --candidate build/alpha/candidate.json \
  --project coinline-adsi-paid-voice-check --output build/alpha/paid-voice-check \
  --probe-image coinline-adsi-paid-voice-probe:qual --subnet "$PAID_VOICE_SUBNET"
python tests/live_paid_voice_wire.py --qualification build/alpha/paid-voice-check \
  --output build/alpha/paid-voice-check/wire --name coinline-adsi-paid-voice-wire-check
```

The driver generates SIP/ARI secrets and frozen controller/dialplan copies, rejects an existing project or overlapping Docker subnet, and leaves a successful fixture ready. Probe containers and failures are retained. `handoff.json` and `.env.native-co` stay private. The CO references `COINLINE_PAID_SIP_PASSWORD` by name, username `lab`, without REGISTER; do not embed its value in route JSON.

Candidate CI runs the fixture in its own new project against that run's exact images. Only `public-report.json` summaries are retained, omitting generated secrets, channel/network identities, SIP headers, captures and raw logs. Summary hashes use actual report-file bytes, including the host's newline encoding. The new hosted step needs its own passing run; the local results below do not substitute for it.

The probe uses the terminal's pinned PJPROJECT 2.16 archive/checksum. These app/gateway images are the recorded `0915cdd0a790d39668db5d03b30adc6c6e0e84e7` candidate, not a final approved alpha tuple. Docker's reported image ID, OCI index, platform manifest and config identities have distinct meanings. No fixture binary has been approved for public distribution.

| Actual case | Result |
| --- | --- |
| Caller answer/media/clear | Confirmed PCMU/8000, measured 440 Hz, nonzero uplink and detected in-band 5; caller hangup, disconnected dialog and no remaining ARI channels. |
| Unmatched `3335550125` | 404, no answer or controller admission. |
| Excluded member `6508` | 404, no answer or controller admission. |
| Changed Digest credential | 401, no answer or controller admission. |
| Voice watchdog | Server release 60.318 seconds after probe call initiation, no caller hangup, channels cleared. The configured 60 seconds starts when the controller is media-ready. |
| Independent packets | 134 downlink and 151 uplink RTP packets, all payload type 0 with 160 samples and continuous sequence numbers. Actual ACK/caller BYE; no REGISTER or server BYE. Maximum observed gaps were 40,172 and 20,606 microseconds, respectively. |

Standalone report SHA-256: `52f4b470dc0a65e437519b3dc6227f9c94086bd13e09b865d6ef52a997bb6c70`. Reproducible packet report SHA-256: `f93506541c0a6ea6833c6a9ca4c19052452935bbc11633a33e7b5be416f10182`. Captures remain private. The first parser assertion treated RTCP as RTP. Inspection identified the control packets; the corrected parser counts them separately and retains the RTP payload, length and continuity assertions.

## Hosted capture ownership

The [first hosted fixture run](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46486696018) passed all five voice cases, then failed the unchanged ten-second capture-ready check. A later run retained the same startup failure. This is a failed whole job, separate from its passing call cases.

The Linux ownership tuple was reproduced with an actual private volume: a UID 0 process with only `NET_RAW` opened its raw socket, then received `PermissionError` writing a UID 1001-owned `0700` directory. The Windows bind mount had not exposed this boundary. The capture now writes to its own fresh root-owned private volume on a read-only container root. After exit, Docker copies the evidence file into the caller-owned private output directory. No extra capability, widened directory permission or longer startup deadline is used. Capture startup also retains categorical failure state without publishing raw logs or packet contents.

The actual unchanged ready check, 15-second capture completion and stopped-volume file copy passed with UID 0, directory mode `0700`, effective capability mask `0x2000` (`NET_RAW` only) and a read-only root. This storage check generated no SIP traffic and produced an empty capture header; it does not substitute for the final hosted call/packet workflow. Report SHA-256: `dcb7be715b45c6047dd42d58e767db9cad4419a587542711236a19ce683ec0fb`. The initial audit compared Docker's `CAP_NET_RAW` spelling literally with `NET_RAW`; that failure is retained, and the corrected audit preserves the exact effective-capability assertion. Final hosted qualification remains required.

## Acceptance sequence

1. Freeze the new peer's source/image/configuration, generated-credential receipt, exact destination, private network and actual media addresses. Verify that other destinations and invalid credentials cannot create an answered call.
2. Run an actual component call through that endpoint. Capture signaling, negotiated PCMU, nonzero received audio, caller-originated clear and absence of a remaining channel. A hand-built expected response or local analogue tone is not this result.
3. After the backend's complete card-capable tariff/record set is qualified, have the emulator owner perform the native payment call. Correlate physical input, natural authorization, actual outpulse, real answer/audio, caller clear and the bank's actual operation/ledger result. Never repeat an ambiguous capture automatically.
4. Preserve the separate no-payment and adjacent-number controls and prove unchanged ordinary routing. Retain the member bank's state. The voice peer, merchant instrument, tariff delivery and native charged settlement each keep their own evidence and gate status.

Standalone voice readiness does not establish terminal authorization, merchant settlement or native clear. Those require the backend card-capable record set and actual terminal input. The [member TLS contract](alpha-member-tls-contract.md) covers only its qualified member service and does not provide a merchant/PAY-01 endpoint. Existing member services and ledger were not changed for this fixture.
