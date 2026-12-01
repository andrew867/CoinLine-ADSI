# Speech and X11 observations

**Status: source identity and matched-component controls passed; final running-profile review remains open.** No CVE disposition, repair or distribution approval is recorded.

The [recorded candidate](kerberos-image-results.md), tested source `b264022772c28cfb4bb0e3bb560865f08f0046c6`, retains the app index `sha256:e73dfde3ce466780325b62593a44d55222723e76727fbde4a2fc16eeaeffec32`. Its verified package inventory and scan contain three CVE-2026-88806 rows: `libx11-6`, `libx11-data` and `libx11-xcb1`, source version `2:1.8.4-2+deb12u2`. The SPDX file record gives `libX11.so.6.4.0` SHA-256 `688d7edc1a02a0e7993722d57a42821b22435e249071554625a5ec4784787d3d`. These are collection observations, not proof of active loading or server reachability.

The exact [baseline descriptor](https://deb.debian.org/debian/pool/main/libx/libx11/libx11_1.8.4-2+deb12u2.dsc), SHA-256 `d7374ec568d895f9e5919ebdbd94301e2acb9e8b307a39ac8708082aa1757fa3`, and [fixed descriptor](https://deb.debian.org/debian/pool/main/libx/libx11/libx11_1.8.14-1.dsc), SHA-256 `caf77758cf76511d937b4f876d254f28ea05fd83a35f09fa09e597942094bbcc`, were fetched from the publisher. Every listed source asset matched its declared length and SHA-256. OpenPGP signatures were not verified.

The actual Debian baseline was unpacked and all 11 vendor patches applied with fuzz disabled. Its key-action parser lacks the complete reply-range check present in the fixed release. The fixed archive's changelog explicitly identifies upstream commit `6d4432b13c0b3b6a644c13de9c793a14db48d545`, CVE-2026-88806 and `_XkbReadKeyActions`. The observed fixed code checks the complete key-action range before descriptor allocation and indexing. The GitLab commit diff remained inaccessible; this is a released-source comparison, not a claim to have retrieved or tested that isolated patch.

Source identity report `build/x11-review/source-identity.json` has SHA-256 `5fb8066490bd90fe854353bc04d3ecc514e0071009ab029d5248aeb1720b7e8b`. The first unpack attempt lacked `quilt` and failed before applying the vendor series. The corrected run applied the original ordered series explicitly without fuzz; both logs remain retained. An initial Windows metadata reader failed to decode UTF-8 under the locale default; the corrected explicit UTF-8 reader completed the joins.

The caller experiment used a separate local image from source `754cee1d87f1d8f1a31cf12148dbcce53d1fad3c`, app index `sha256:7b7bb173eecf910986b2fa9bfe9b256fd46c79eb08c9746cebb93670385562d2`. It required exact equality with the final candidate's speech-function source and executable/dependency file hashes. The observer also recorded actual speech-child loaded objects and checked their bytes against that final inventory. The fixture used a read-only filesystem, no external network, dropped capabilities and no-new-privileges. Those fixture settings do not establish the standard service's actual privilege boundary.

| Control | Observed result |
| --- | --- |
| Three real speech inputs | Nonzero PCM lengths 30,816, 40,836 and 76,352 bytes. Each instrumented result matched its unobserved result byte for byte. |
| Native connection | Each default speech case attempted `/var/run/pulse/native` and received `ENOENT`. No `XOpenDisplay` call or TCP connection was observed in those cases. |
| Positive Xlib control | Actual Xlib called `XOpenDisplay`, connected over loopback TCP and sent 12 setup bytes. The observer recorded the call and connection. No XKB response was sent. |
| Changed display | Actual speech with an explicit loopback display still recorded only the failed Pulse socket attempt and produced the same PCM as the first input. This is a bounded changed-profile observation. |

The initial assertion that speech made no connections failed. Its log remains preserved; the observed Pulse connection led to address/result instrumentation and the specific caller controls above. No native connection was blocked or replaced to obtain a pass. The observer preserves the real call result and `errno`; all PCM comparisons passed. No host debugger was attached.

The final matched-component report is `build/x11-review/speech-fixture-v5.json`, SHA-256 `cc44988bb806cd9777eb460c98ec2e7d4f65ad9c443de263988b165691dc8b8b`. The test-only observer binary has SHA-256 `08d2d6bf098c75b30a4ddc60b295d6fcd2d3fe6f35156a3125cd8130cd0df14d`. Raw logs, compiler outputs and earlier reports remain local.

The [next required cases](../test/speech-x11.md) bind the actual running candidate's configuration and loaded files, then evaluate a narrowly supported input-path decision or compatible repair. Environment, mount, device, network, loader, native-library and caller changes invalidate any eventual limited-profile result. The current evidence does not approve arbitrary commands, every X11 caller, physical audibility or a public alpha.

The [running-service collector](../../tests/live_speech_x11.py) and candidate workflow stage are prepared for hosted qualification. They require the actual pinned app, standard mounts/environment, matching collection assets and the same healthy container after the probe. They compile the observer outside the runtime image and stage test files through the app's own user. Actual process privilege fields are recorded without a privilege-absence inference. This follow-up has not yet passed its hosted workflow; the matched-component report does not qualify it automatically.
