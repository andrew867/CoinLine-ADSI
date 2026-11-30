# PAY-01 ordinary voice peer readiness

**Status: no qualified ordinary paid SIP voice sink is supplied by the current ADSI profiles. This is a contract and gap record, not a ready endpoint or native acceptance result.**

The payment acceptance path needs an ordinary answered synthetic voice destination in a new isolated project. It must preserve the existing member bank, ADSI gateway, routes, credentials and ledger. A routing fixture must not grant free calling, manufacture payment authorization or substitute for the terminal's actual tariff/card admission.

## Existing behavior

The emulator's local CO can recognize one exact outpulse target, provide normal polarity answer, deliver 440 Hz when its receive queue is empty, and clear on the terminal's ordinary release. Its `COINLINE_OUTBOUND` selection identifies that exact transport target. The acceptance helper's `free_call` name does not change the telephone's tariff tables. This local mode provides analogue answer/audio evidence; it is not an echo server or SIP/PCMU peer qualification.

The existing private direct `LocalVoiceRoute` accepts exact numeric aliases and destinations of 1 through 15 digits, a loopback/private IPv4 address and port, and optional `username` plus `password_env`. It uses the native media worker and supports authenticated INVITE without registration. The route mapping is separate from payment/rating policy. The registration-based carrier path is a different media contract and cannot inherit this direct path's qualification.

The ADSI standard gateway supplies an existing PJSIP endpoint contract: generated Digest credentials, UDP SIP, PCMU/8000, in-band DTMF, symmetric RTP and no direct-media bypass. Registration is unsupported by that minimal profile. Its current dialplan routes to ADSI applications. Optional native routes provide voicemail/directory, not a paid voice sink. Neither `app_echo` nor `app_playback` is in the current selected module lists. The legacy loopback NCC SIP helper is also not an ordinary voice service.

## Required isolated SIP contract

| Boundary | Required contract |
| --- | --- |
| Instance | A newly named private payment voice fixture, with its own generated credentials, network/address and retained evidence. No reuse of the member 6508 route or its services. No current listening address or port allocation is claimed here. |
| Dialled target | Bind only the actual outpulse observed after the terminal's natural authorization. The prepared payment input and its expected normalized form must be confirmed by native/CO evidence before freezing the exact aliases. No number-pattern routing or public fallback. |
| SIP destination | One exact numeric destination on the new fixture. The existing standard transport uses internal UDP 5060, but its new address and actual SDP/RTP reachability must be recorded before dialing. Private direct-route host validation requires a numeric IPv4 address. |
| Admission | A fresh generated endpoint credential referenced by environment name, not embedded in the route JSON or logs. Digest INVITE can reuse the existing direct bridge contract; do not require successful REGISTER from the minimal standard gateway. |
| Media | Negotiated PCMU/8000 with 160 samples per 20 ms packet, actual RTP in both directions, and a known nonzero synthetic voice/tone source. Ordinary voice behavior supplies no ADSI CAS, menus or generated terminal acknowledgments. |
| Answer | Actual SIP 200/ACK precedes the CO's ordinary answer supervision. The terminal and backend must independently show the authorized call state. No forced off-hook, answer or paid state. |
| Clear | Caller release produces the real SIP teardown, stops media, clears the fixture channel and restores the ordinary CO/terminal idle state. Record dialog and media identities before and after; retain failures. |

The existing PJSIP plus ARI/WebSocket media facilities are possible building blocks for that isolated test peer. They do not establish that a dedicated voice-only dialplan/controller already exists. Implementation and qualification of that fixture are the concrete readiness gap. SIP must continue to use the existing open-source stack.

## Acceptance sequence

1. Freeze the new peer's source/image/configuration, generated-credential receipt, exact destination, private network and actual media addresses. Verify that other destinations and invalid credentials cannot create an answered call.
2. Run an actual component call through that endpoint. Capture signaling, negotiated PCMU, nonzero received audio, caller-originated clear and absence of a remaining channel. A hand-built expected response or local analogue tone is not this result.
3. After the backend's complete card-capable tariff/record set is qualified, have the emulator owner perform the native payment call. Correlate physical input, natural authorization, actual outpulse, real answer/audio, caller clear and the bank's actual operation/ledger result. Never repeat an ambiguous capture automatically.
4. Preserve the separate no-payment and adjacent-number controls and prove unchanged ordinary routing. Retain the member bank's state. The voice peer, merchant instrument, tariff delivery and native charged settlement each keep their own evidence and gate status.

No new native launch, live route, merchant proxy, payment instrument or changed ADSI service follows from this plan. The [member TLS contract](alpha-member-tls-contract.md) covers only its qualified member service and does not provide a merchant/PAY-01 endpoint.
