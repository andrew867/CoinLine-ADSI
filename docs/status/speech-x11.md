# Speech and X11 observations

**Status: exact hosted speech, collection and restore checks passed for the recorded 9f candidate; disposition and release review remain open.** No CVE disposition, repair or distribution approval is recorded.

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

The earlier component report is `build/x11-review/speech-fixture-v5.json`, SHA-256 `cc44988bb806cd9777eb460c98ec2e7d4f65ad9c443de263988b165691dc8b8b`. Its test-only observer binary has SHA-256 `08d2d6bf098c75b30a4ddc60b295d6fcd2d3fe6f35156a3125cd8130cd0df14d`. Raw logs, compiler outputs and earlier reports remain local.

A qualifier follow-up checks actual executable resolution, uses a new private log directory per invocation and limits Unix-address recording to the meaningful pathname bytes. Its component run passed the same three PCM comparisons, loaded-file joins and real Xlib/display controls. Report `build/x11-review/speech-fixture-v6.json` has SHA-256 `87afb57f59bd1d6b7aedf8e6f2111310a62263572a28c8c4ec23ceadc5953e3e`; observer binary SHA-256 is `8a36ee11c0bd3ca7aeeb3035fcd7d83b2cfb73bd347623155f6cca3ff7eecfd3`. These later qualifier results do not change the earlier report identities or qualify the final running profile.

The [next required cases](../test/speech-x11.md) bind the actual running candidate's configuration and loaded files, then evaluate a narrowly supported input-path decision or compatible repair. Environment, mount, device, network, loader, native-library and caller changes invalidate any eventual limited-profile result. The current evidence does not approve arbitrary commands, every X11 caller, physical audibility or a public alpha.

The [running-service collector](../../tests/live_speech_x11.py) and candidate workflow stage are prepared for hosted qualification. They require the actual pinned app, standard mounts/environment, matching collection assets and the same healthy container after the probe. They compile the observer outside the runtime image and stage test files through the app's own user. The exact function and child execute inside that service container; the collector does not observe a customer request through the live PID 1 call controller. Actual process privilege fields are recorded without a privilege-absence inference. The first attempts failed as recorded below; the later exact hosted result is recorded separately. Component results did not qualify that workflow automatically.

The first hosted attempts, [46549868767](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46549868767) at PR head `20c1aef9ed128c5d27799cdfb8e845c28888cd47` and [46551109452](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46551109452) at `caabb75bf8b0db97ec9454061fbf7b42e94ca45a`, failed during observer compilation before the speech probe. Their install/verification, ordinary voice and collection steps passed; independent restore was skipped. The hosted artifact retained the categorical compiler failure, but not its stderr. These are failed workflows, not passing profile results.

A separate Linux filesystem control reproduced the denied write into a mode-755 directory owned by UID 1001 when the compiler container had all capabilities dropped. The corrected compiler writes into its private temporary filesystem and returns the actual ELF through stdout. It passed with the original capability, network, read-only filesystem and timeout restrictions. Its observer bytes remained identical to the recorded `8a36ee11c0bd3ca7aeeb3035fcd7d83b2cfb73bd347623155f6cca3ff7eecfd3` binary. This establishes the reproduced ownership boundary and its correction; it does not recover the missing original hosted diagnostic.

An independent collection control found that a default Syft scan of the older owned image listed native package files without measured digests. Under the same tool, image and digest settings, selecting all files emitted SHA-256 values matching the actual executable and library bytes. The release producer now requests that coverage explicitly. The actual probe rejected the original incomplete inventory and a changed executable digest, then passed against the fresh producer output in the same healthy older container. No digest was synthesized or substituted. These controls are tied to the older source `754cee1d87f1d8f1a31cf12148dbcce53d1fad3c`; the later corrected hosted result is recorded below.


## Exact hosted qualification

The corrected [candidate workflow](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46559780046) and [regular verification](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46559780116) passed at PR head `9f307d3802975776637092b4474be1acb2b3a63a`. Tested merge source is `0e9d2ecb74f16b09810f4e4d5963ed84ba52aa0e`; candidate manifest SHA-256 is `8fa241cf091443dcfee1e75462577c3f98d9789f46ad6a831b9d417e6708202b`. The app index is `sha256:83f53a3aa92356ef7ca1543a4c2f0131b65a7f7f3acfb4244dcd1dd76b492d17`. Earlier hosted compiler failures remain retained.

Bounded intake verified all 21 selected report hashes and their candidate/source/image links. It records 28 functional checks, seven external synthetic-bank stages, six recovery stages, the actual speech observation, exact loaded Kerberos hashes, six material rejection controls, five-image source-integrity reports and independent OCI restore with five outer and six install checks. The restore install uses the in-memory synthetic bank; it does not replace the separate external-service result. No complete source archive was downloaded again during this intake.

The actual speech function and child ran inside the same healthy app. All three PCM comparisons passed, actual Xlib sent 12 setup bytes in the positive control, and the default speech cases retained the failed Pulse connection. These observations do not claim a customer request through PID 1, a library repair, physical audibility or an approved advisory disposition.

| Report | SHA-256 |
| --- | --- |
| `candidate/speech-x11/public-report.json` | `e42546026dcc60ce61a2a9ac5dad1e7e30a19cc8185b49bbc091aa86bbba7fc8` |
| `candidate/verification.json` | `63f26b0380f7680d27b797428072983cb9a15e8ea53380ca6924af8b6af2fe3c` |
| `candidate/external-bank/report.json` | `8c21509972152072f36fd765e5632a77b4c25adf01566c7214c2fe28560b82b1` |
| `candidate/recovery/report.json` | `540f3b14f1c54cf5c1da66b9f27bef79447cd0dcfd95f218a3b49f4984a56fb0` |
| `candidate/distribution/review.json` | `15e84ecfe2b55b960adf03bf36dd85e914d7f2d43d5e248d2afa71bb83033366` |
| `candidate/distribution/kerberos-materials-check.json` | `c2a36cf99af5fe51ba23bd4091d0a7f1de7f9ab0cd7c3bc502f12fb68ee35661` |
| `candidate/distribution/debian-source-integrity.json` | `6335b2da32d5752a0b81ce78d32cdb0f694d266fa2333a72ce6fb9d9475dae0e` |
| `oci/rehearsal/report.json` | `866a679c7f7c138ffccc804f96686fa17b43415fb4851bc06087621acbe6eee4` |
| `oci/rehearsal/install-report.json` | `c0489095847739f828f72ca1e69834b7e6337818f01a3c69c81834f965a138bb` |
| `oci/rehearsal/restored/restore-report.json` | `18871f7346173b417f0bd929104b8ad6c84f47d1302948dfab887df0879dab87` |

Local intake `build/x11-review/ci-9f-intake-summary.json` has SHA-256 `a425297ee1ae72a9b054a41c29a66d49779afe6fdfb092a8682ac6d1a8419bde`. The subsequent finite-logging defaults change is a separate candidate delta and needs its own exact-source qualification. Source rights, supported-profile decisions and durable delivery approval remain open.
