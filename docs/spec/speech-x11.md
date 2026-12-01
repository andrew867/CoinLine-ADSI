# Speech and X11 review requirements

Review only the app image's [CVE-2026-88806](https://security-tracker.debian.org/tracker/CVE-2026-88806) finding. The publisher identifies an out-of-range XkbGetMap key-action response. Installed library presence, an absent display variable and a successful speech call are separate facts. None alone establishes an approved disposition.

| Requirement | Acceptance |
| --- | --- |
| SX01, exact source | Join the candidate, collected file/package records and original scanner rows. Retain exact publisher descriptors/assets and their lengths/hashes. Apply the recorded Debian vendor patch series before comparing source. Distinguish a released-source comparison from an independently retrieved commit patch. |
| SX02, actual caller | Observe the real `coinline_adsi.audio.speech()` subprocess and its native loaded objects, input format, network attempts and generated PCM. Retain exact source/library hashes and every unexpected observation. |
| SX03, observer validity | Forward intercepted calls to their real implementations. Compare observed and unobserved PCM. A positive control must observe a genuine Xlib connection and setup bytes; an empty log is insufficient. No host debugger attachment or blocked/replaced native call. |
| SX04, supported profile | Record the actual running candidate image, process user, environment, mounts, devices, networks and privilege settings. Check the supported Compose configuration, not a hardened replacement container. Nonroot execution does not prove absence of setuid helpers or possible privilege changes. |
| SX05, decision | Either substantiate one narrowly stated caller/profile limitation or qualify a compatible repair with real valid/invalid input controls, interfaces and consumers. Keep original scanner rows and require explicit review. No library-wide absence claim. |
| SX06, final binding | Bind actual image/source/observer/report hashes and the applicable candidate checks. Later images and changed callers/configuration need fresh applicable evidence. Keep distribution, native and physical approval separate. |
| SX07, measured inventory | Require actual SHA-256 measurements for every compared native file. Missing, malformed, zero or unequal digests fail qualification. The release collection recipe must explicitly request the required file coverage. |

Any proposed profile limitation is invalidated by changes to speech arguments or implementation, native library bytes, executable search paths, loader injection, display/Pulse configuration, X11 or audio socket mounts, devices, networking, helper commands or the consumers that load these libraries. An operator-added shell command or overlay cannot inherit the standard profile's result. The review must identify the affected condition and required requalification without treating unrelated runtime privileges as proof of safety.
