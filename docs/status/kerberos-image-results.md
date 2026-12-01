# Kerberos candidate results

The [exact candidate workflow](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46538990196) passed for PR head `2639f51cfed57258622560fae338ce2f0c45d313`. It tested merge commit `b264022772c28cfb4bb0e3bb560865f08f0046c6`, candidate SHA-256 `b77da591a8bfb4ec69e2dd8957ed99ab09c8ee5b8212a94fee9cf4a70d64f23f`, on `linux/amd64`. The [regular verification workflow](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46538989874) passed separately. This records the tested candidate, not a release approval or a result for later image bytes.

| Component | Tested image index digest |
| --- | --- |
| App | `sha256:e73dfde3ce466780325b62593a44d55222723e76727fbde4a2fc16eeaeffec32` |
| Gateway | `sha256:c100b534618ed2fdf8064a771228b6a9cddd937c584af4a5efb8bc764db57e06` |
| PostgreSQL | `sha256:4b8fa0f93be02dd60e20e723591d2a5c040953c32771523367d535a86936657a` |
| Reference gateway | `sha256:fd65ad4d25430fd801885dc0a9442b249ad8f39bfd8c4e2ad90cba2b9dd7fc70` |
| Test terminal | `sha256:6e16f939c783db18d89140af38490577f07f03563cad91873d51c73a00e01ad4` |

The candidate records each platform manifest separately. Docker daemon image IDs are opaque store identifiers; they are not assumed to be OCI configuration digests or equal across source and restored stores. The restore validates the retained descriptor graph and every referenced blob before import, then installs the preserved digest references.

| Executed check | Result |
| --- | --- |
| Standard candidate | All 28 cases passed, including generated-secret bootstrap, real SIP/navigation, dependency stop/restore, ARI recreation, concurrent calls, resident persistence and handset process cleanup. |
| Running consumers | App and PostgreSQL PID 1 mapped all four measured library files. Actual package versions, source assets, build inputs and library hashes matched their retained manifests and the component receipt. |
| External synthetic bank | All seven stages passed against released ShadyBank `v0.1.0-alpha.1`, commit `4fb8fc3f78c2ae60e5cd8ffec0a097ee1feed910`, using actual PostgreSQL and Redis. |
| TLS rejection | The actual client rejected an untrusted CA. With the trusted CA, the normal request succeeded through TLS, while a request to the same peer's IP failed specifically for certificate hostname mismatch. |
| Member workflow | Actual SIP login, balance/history, transfer Cancel/Confirm, generic rejection, cross-call cooldown and bank/app restart persistence passed. This used a separate synthetic ledger. |
| Recovery | All six stages passed: actual FDM fixture, encrypted backup, restored objects/SIP/console, failed configuration recovery and failed image rollback. |
| Actual-image source collection | Both consumer images' retained descriptors, source assets, build information and manifests joined the selected build inputs. All six changed-source, changed-build-information and changed-input controls were rejected for their expected reasons. |
| Independent restoration | Five transport/isolation checks and six fresh-install checks passed in an initially empty daemon with the original registry stopped. Digest installation, console login, SIP navigation and cleanup passed. Its banking case used the in-memory synthetic application; the released external bank was qualified separately above. |

Both consumer images installed project version `1.20.1-2+deb12u5+coinline1`. Their four package payload hashes and actual loaded library hashes match the [executed component tuple](kerberos-component-results.md), including the CAMMAC and ASN.1 controls and configured upstream suite. This joins the repaired library bytes to real consumers; it does not claim a complete Kerberos realm or every authentication mode was exercised.

The retained artifact is [15437668262](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46538990196/artifacts/15437668262), containing source, notices and reports. It contains no retained OCI transport archive. Local intake rechecked 29 downloaded collection-asset hashes and downloaded the two actual-image Kerberos source archives separately. Each archive had exactly 16 expected outer files, with matching source/input/build-information/manifest hashes and no direct compiled payload. This is not a recursive absence claim about fixtures inside publisher source archives or an OpenPGP signature-verification result.

| Retained report | SHA-256 |
| --- | --- |
| `candidate/verification.json` | `876611bdc881109208280bc2ab482ba79815688b93273d890503e67e80a9cb7a` |
| `candidate/kerberos-runtime.json` | `2d95c90e0cca74afe4639f4242e98d9c565fad195b8850086999573823d37f79` |
| `candidate/external-bank/report.json` | `f5c2cf530e0194d05b507c6d2d5120c30c3335a3ed0da6750675e97de18e2386` |
| `candidate/recovery/report.json` | `712b1f676c362826cd60d0c5f2fba93d3210bbbb92612133b813e2077a0290c5` |
| `candidate/distribution/review.json` | `6ed077e2a6a5cf0ec24b6f32569a8722c16c9ec99d6b90876baed4478f7c8eb3` |
| `candidate/distribution/debian-source-integrity.json` | `9de39fc5ca838ad164acacdb44d3448e62ce2ddb2a3e8cd0306cef7bc5339c6f` |
| `candidate/distribution/kerberos-materials-check.json` | `385c50d0db2f03f9778662fa805d213bb3f797030309a50bf7643c188ca3a547` |
| `oci/rehearsal/report.json` | `9395d13a3b33c596e78776ab943ade3dce12a6baae288ab2b74b9cb9010cff65` |
| `oci/rehearsal/install-report.json` | `621d3ceedbfa9500ffbaf3b47d578dc054763107bed0a72cb59ca6a8ab931e91` |
| `oci/rehearsal/restored/restore-report.json` | `1f10034310c610821a509a5b2bc9c8e9e9e05749088b3fa4ad85d3d8f660fa4f` |

Local report intake is `build/kerberos-hardening/ci-263-evidence/intake-summary.json`, SHA-256 `7dac665cf24894dc8ccfebc5410257cd14bd99fde66308280a314d6c4346ca10`. Archive intake is `build/kerberos-hardening/ci-263-materials/kerberos-archive-intake.json`, SHA-256 `31ef07f50b9a065cf41db91a84605bd957e96aba03f1963132ce494d4262655b`.

| Actual-image source archive | SHA-256 |
| --- | --- |
| `app.kerberos-build-source.tar.gz` | `d7b97bd5d5185646c90e70b9f8045a737426465c111fc56804786e0b640fa4cd` |
| `postgres.kerberos-build-source.tar.gz` | `d105d98c673e8d4bd1e4a01ec85acac448b63affa389dc9eb206ae160139faa7` |

The earlier [component failures](kerberos-component-results.md), [network/parallel-realm failures](kerberos-upstream-network.md), older six-stage bank reports and rebuilt build-information attribution limitation remain historical evidence. This final collection uses the actual images' records. No assertion, protocol deadline, selected module or admission control was relaxed.

The final scans retain 343 high/critical package findings, 127 unique image/advisory pairs and 44 unique advisory IDs. These are different counts. The scans still report both backported IDs against the project-version packages; the verified fixes require their own recorded review rather than deleting scanner rows. Other component findings, licensing/source review, approved durable image/source delivery and release approval remain open. Native, physical, companion-release and other-platform gates are separate. No nominated service or retained ledger was replaced, and no alpha tag or public OCI/package/library asset was published.
