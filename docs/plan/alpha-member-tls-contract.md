# External synthetic member TLS contract

This is the already qualified standalone member-client fixture contract for the released synthetic ShadyBank service. It supplies the HTTPS boundary required by the standard authenticated 6508 client. It does not expose merchant/PAY01 routes or establish that a Demo initialization wrapper has been qualified.

## Existing source and materials

| Material | Existing implementation and contract |
| --- | --- |
| Certificate generation | `tests/live_shadybank_external.py`, `certificates(directory)`. Uses cryptography to generate an RSA CA and server key, signed server certificate and CA certificate. The caller creates the private directory first. |
| TLS termination | `tests/external_bank_fixture.py`, `serve()`. Runs in the selected ADSI app image as UID 0, loading `/tls/server.pem` and `/tls/server.key`, with the TLS directory mounted read-only. Listens on 8443 in the private container network. |
| Released bank target | Plain internal HTTP to `api-endpoint:8080`. The proxy forwards only `/api/member/login`, `logout`, `balance`, `transactions`, `authorizations` and `transfer`. Other paths return 404. No API host port is required. |
| DNS and certificate names | Network alias `bank-member`; app URL `https://bank-member:8443`. The generated leaf SAN contains `bank-member` and `localhost`, with server-auth extended key usage. An arbitrary container name or IP is not covered. |
| Private key | `server.key` uses the existing private-file writer, mode 0600. The fixture directory is mode 0700 and owned by the initializer/TLS process. Keep it in protected persistent storage. No key or generated configuration belongs in a release artifact or log. |
| Public certificates | `server.pem` is the leaf certificate and `ca.pem` is the generated CA certificate. They accompany the private TLS configuration; the app receives only the composed trust bundle. |
| App trust | Discover `certifi.where()` inside the exact ADSI app image, read those original roots, append `ca.pem`, and create `trusted-roots.pem` mode 0644. Mount that file read-only over the discovered certifi path so the app's normal user can read it. |

The qualified Python 3.13 image reports `/usr/local/lib/python3.13/site-packages/certifi/cacert.pem`. Treat the image query as authoritative for another digest. Do not assume the operating system bundle and certifi are the same file. The shared Providers client sets `trust_env=False`; setting `SSL_CERT_FILE` alone does not establish this trust relationship.

The generation function and proxy source can be supplied from the exact released ADSI source bundle to a Demo initialization/TLS container. The function requires cryptography and its existing helper imports. The current fixture driver invokes it from Python; automatic Docker-contained invocation, volume ownership and restart behavior remain Demo wrapper acceptance requirements. No host CA installation or verification-disabled client is part of this contract.

## Startup and retained state

1. On a fresh isolated deployment, initialize private settings, TLS files and the released bank's opt-in synthetic seed/scoped member key. Preserve those settings and the actual ledger on later starts. Do not rerun fresh-fixture provisioning against a retained bank.
2. Start PostgreSQL, Redis and the released bank API. Attach the member TLS service to both the private bank network and the ADSI lab network, with the `bank-member` alias on the latter. The proxy's read-only `/fixture` mount supplies the released helper; its read-only `/tls` mount supplies the private materials.
3. Require the TLS health check to validate `https://localhost:8443/api/member/balance` with `/tls/ca.pem` and receive HTTP 401. That observes the TLS and authentication boundary without disclosing member data or treating an unauthenticated request as a successful balance query.
4. Configure the ADSI app's existing external client, scoped member key and composed certifi bundle. Start or recreate that app with the read-only trust mount before member login. Keep the generated SIP credential, data-encryption key, durable PIN gate and bank volumes unchanged across ordinary restart.

In the standalone qualification, the actual Providers client rejected the generated server before its CA was trusted and reached the expected HTTP 401 after the composed roots were mounted. The real TLS tests in `tests/test_external_bank_tls.py` also require strict chain verification and reject a wrong hostname despite trusting the CA. A Demo wrapper must repeat trusted, wrong-CA and wrong-hostname controls using its actual service addresses and client mount; a successful low-level unit test alone does not qualify that wrapper.

## Certificate lifetime and scope

The existing fixture certificates are valid from five minutes before generation through two days after generation. The CA signing key is kept only in memory and discarded; it is not a retained issuing service. The fixture therefore cannot silently renew a leaf under that same CA later.

A Demo lifecycle must account for this bounded lifetime. Reissuing through this helper creates a new CA as well as a server certificate, requiring the corresponding client trust material to be replaced and reloaded while preserving bank state and credentials. Automatic initialization, expiry/renewal behavior and Docker-only recovery are not established by the standalone test. Keep those wrapper gates open until actually exercised, or document an explicitly bounded supported lifetime.

The recorded service and native evidence is linked from [Demo intake](alpha-demo-intake.md) and [native banking](../status/alpha-native-bank.md). These results use a synthetic ledger and do not qualify real-account access, merchant charging or public ingress.
