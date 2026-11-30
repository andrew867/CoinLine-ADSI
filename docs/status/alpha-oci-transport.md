# Retained-image restoration qualification

**Status: protected local export, independent restoration and actual installation passed. CI for this packaging change and final approved release delivery remain open.**

The [WP02 transport contract](../plan/alpha-oci-transport.md) was exercised against source `0915cdd0a790d39668db5d03b30adc6c6e0e84e7`, candidate SHA-256 `b0a19140f16685929ac3eeaaf303f0df6c0e73979ef142a0d2a8ef9390a88bac`. The five-component archive SHA-256 is `664eac79c039623ab626b02d2da2eb508f0804963f5606104fddf348289b3979`. No image archive was uploaded to a public artifact service.

Pinned Skopeo 1.25.1 exported and imported all image content using `--all --preserve-digests`. Validation covered every reachable index, manifest, configuration, layer and attestation, the exact candidate/source/inventory sidecars, archive paths/types, lengths and hashes. Five unit tests include malformed paths, links, duplicate case, corrupt/missing/orphaned blobs and altered archive/sidecar bytes. A missing descriptor blob prevents both the source-registry-stop callback and any copier invocation.

The independent environment used a new Docker 29.10.1 daemon with an empty image cache, fresh data/work/run volumes, no host Docker socket and `--network none`. Only the registry tool was loaded before the product import. The original source registry was stopped after complete archive validation. Skopeo imported the retained bytes through loopback into the new registry; the original registry remained stopped through installation and calls. No source build or candidate-cache fallback supplied the images.

The actual supported bootstrap pulled the restored references and generated its own secrets, database roles, migrations and seed data on new volumes. Readiness and an actual console login passed. Real standalone SIP calls completed InfoLine Weather/Back/Exit, followed by the existing synthetic banking test covering Cancel, Confirm, both balances, history, holds and cross-call PIN lockout. The final running app/gateway/database references matched the restored candidate, revision labels matched source, and no active channels remained. Banking here was the in-memory synthetic application; the released external-bank and native-terminal gates remain separate.

All image index digests were unchanged:

| Component | Index SHA-256 | Verified blobs |
| --- | --- | ---: |
| App | `6153ef7f1bd4317b1903d0093434306f5324d6c9b64b7f86848abaa113bf317b` | 20 |
| Gateway | `fbc2b51f0ed8a6a2ba2b3eb136f25eedb8ffda1d273ceabf69606b4e0f914f1d` | 17 |
| PostgreSQL | `19aa2315005f44df5ff0582c43bb91c1dae277190eceba4e408fe79c9db76435` | 23 |
| Reference | `ed32cf2b346ad34a051fd0f0cf7dd80b9e4077990e4bfa9b08602488d0077f16` | 17 |
| Terminal | `ffd658081484aa3f4f9e0bf43e74e6326b565fe436222eda28a8ec028f656ed2` | 11 |

For example, app index `6153ef7f...` references Linux amd64 manifest `07b7a0f57df2d4474d7dea53259af5e406a859b622e2292f231d51c6ec322cfd`, whose configuration is `03129a532c95a6acdf4a6b24b3c6b0e7b59f821ef588b91a42feb73fbd42a15c`. The nested classic Docker store reported that configuration digest as its running image ID. Those are three distinct identities, not three conflicting checksums.

The final rehearsal ended at `2026-11-30T15:37:09.527329Z`, with all five outer stages and all six installation stages passing, `complete: true` and no cleanup errors. Both qualification helpers stopped and the source registry restarted. Existing external-bank and media-bench services were unchanged. Failed preliminary helper runs were retained: tool manifest/config ID handling, stdin attachment, volume copy-up and source-archive prefix handling were corrected without changing product deadlines or assertions.

| Evidence | SHA-256 |
| --- | --- |
| Rehearsal report | `6b1f3c4e9247cd285455d1d359ff0015617c3d74332a4fc4e7a3b11e8e3ac7fa` |
| Actual installation/workflow report | `99bf678aabfa82b140c757cc266e07519323b2efaca2a7d3dc1e08ee016b82d3` |
| Restoration and full component identities | `f1e25b8d560b1fc2647a8ecb2533ef88711a1616df55b010c26d9225b5905e4c` |

The full Python suite passed 132 tests. Design and whitespace checks passed; the final path-validation additions also passed the five targeted tests. The candidate workflow now exercises the same restoration and uploads only sanitized reports, with binary archives excluded. Its actual result remains pending. This rehearsal does not establish hosted private artifact transport, a durable public release channel, distribution approval, or native/physical support.
