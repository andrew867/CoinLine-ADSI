# External synthetic ShadyBank qualification

**Status: complete standalone service workflow passed on the recorded candidate. Native bridge and final release pairing remain open.**

The actual released bank ran from clean source with fresh PostgreSQL and Redis volumes, its opt-in synthetic seed and its existing salted-PIN provisioner. The ADSI app used its external HTTPS client, called `live` mode in configuration, against that synthetic ledger. The member-only TLS fixture exposed no merchant or portal endpoints and published no bank API host port. No real account, production provider or physical terminal was used.

| Identity | Value |
| --- | --- |
| ADSI source | `0915cdd0a790d39668db5d03b30adc6c6e0e84e7` |
| Candidate JSON SHA-256 | `b0a19140f16685929ac3eeaaf303f0df6c0e73979ef142a0d2a8ef9390a88bac` |
| App image index | `sha256:6153ef7f1bd4317b1903d0093434306f5324d6c9b64b7f86848abaa113bf317b` |
| Gateway image index | `sha256:fbc2b51f0ed8a6a2ba2b3eb136f25eedb8ffda1d273ceabf69606b4e0f914f1d` |
| PostgreSQL image index | `sha256:19aa2315005f44df5ff0582c43bb91c1dae277190eceba4e408fe79c9db76435` |
| Standalone terminal image index | `sha256:ffd658081484aa3f4f9e0bf43e74e6326b565fe436222eda28a8ec028f656ed2` |
| Released bank | `v0.1.0-alpha.1`, source `4fb8fc3f78c2ae60e5cd8ffec0a097ee1feed910` |
| Locally built bank API image ID | `sha256:8791254839fdbbef53acc5727f22064bae3d00338d2a3b0cf4e0386982bc29a8` |
| Sanitized report SHA-256 | `c7a83ec81bd18d340e6cb4e148d4df36adfab7caa9f0456b1f262b9204b9d863` |

The selected runner and source checkout were clean and matched the candidate. The command completed with exit 0:

```sh
PYTHONPATH=service python tests/live_shadybank_external.py \
  --candidate build/candidate/candidate.json \
  --project <dedicated-standard-project> \
  --env-file build/private/.env.candidate \
  --bank-source build/released-bank \
  --output build/private/external-bank
```

The parent output directory must exist. Use a new bank project and output directory; the test rejects existing bank state. Start the selected standard candidate with `deploy/bootstrap.py` first. Windows execution uses MSYS2 MINGW64 and the configured Git for Windows executable, so checkout cleanliness is interpreted consistently with its line-ending settings.

All six reported stages passed:

1. The released provisioners created the synthetic seed and recipient accounts in actual PostgreSQL, with Redis running.
2. The actual ADSI HTTP client rejected the untrusted test CA, then reached the member API after the explicit CA bundle was mounted. TLS verification remained enabled.
3. Real authenticated SIP calls to 6508 displayed balances, cancelled a transfer without a debit, confirmed a transfer, displayed signed activity for both accounts and reached pending holds. The database witness agreed with both account changes and exactly one posted member transfer. Call traces contained neither full card numbers nor PINs.
4. Enrolled and unenrolled login failures produced identical prompts. Wrong PINs across separate calls triggered the durable ADSI cooldown, and the correct PIN did not bypass it.
5. Bank and ADSI app restarts retained the actual ledger and PIN gate. Subsequent authenticated calls verified that state.
6. Restoring the original standard app configuration completed readiness and an actual ordinary InfoLine call.

The final report has `complete: true`, all six results `PASS`, no active stage and no cleanup errors. The dedicated bank was stopped after qualification. Its volumes, credentials and private receipts remain outside version control; the ordinary ADSI candidate was restored. Only the sanitized report is eligible for CI upload.

The supported container target is `sip:6508@gateway:5060` on the ADSI lab network, using SIP user `lab` and the generated secret for authenticated INVITE, PCMU at 8 kHz and in-band DTMF. The card/PIN login is a second, independent application gate. REGISTER remains unsupported. This test does not qualify an external host's SIP/SDP addresses or the native CO's authenticated media path. Do not substitute the LAN overlay's in-memory bank for this external ledger. The final immutable release must repeat its applicable checks and include the separately qualified native integration before making that combined claim.

The subsequent [native graphical banking slice](alpha-native-bank.md) completed two authenticated calls against this retained external ledger, including one actual transfer and a same-process read-only second call, with independent wire and operation audit agreement. The retained bank/app restart and subsequent read-only native warm call also passed. Final assigned routing and release pairing remain separate gates.
