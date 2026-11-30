# Kerberos remediation acceptance

Every result must identify the source, package and image actually tested. Keep failures and partial runs. The [plan](../plan/kerberos-backport.md) defines the four exit gates; these cases do not grant distribution approval.

| Case | Procedure and required result |
| --- | --- |
| KBT01 | Join the installed source version to retained Debian descriptor assets and their checksums. Reject missing, changed or mismatched input. Check both exact publisher patches against the unpacked Debian tree without fuzz; report a genuine conflict or already-applied fix. |
| KBT02 | Compare actual old/new library sonames and sorted versioned exported symbols. Resolve every removed/changed interface. Exercise the installed libpq and PostgreSQL loaders; no missing library or accidental use of the baseline library. |
| KBT03 | Against actual built code, test a synthetic unkeyed CAMMAC verifier and valid keyed/invalid-checksum controls. Establish the real baseline behavior first. The candidate must reject the affected unkeyed case while preserving legitimate verification. Do not substitute a direct test of the newly added condition for the real validator. |
| KBT04 | Decode a bounded ASN.1 sequence through the actual built decoder. Verify all decoded elements and cleanup, and use deterministic allocation instrumentation or a justified bounded complexity check to detect repeated array growth. Keep the input and assertion unchanged across baseline/candidate. Do not relax a wall-time limit to obtain a pass. |
| KBT05 | Run actual standard startup, application-role connection, database stop/restore and gateway recovery, followed by real SIP calls. Preserve the selected authentication policy, application-role restrictions and readiness behavior. |
| KBT06 | Use a new released-source synthetic external-bank stack. Verify trusted TLS success, wrong-CA/hostname rejection, scoped client authentication, actual member login/balance/history/Cancel/Confirm and retained state. Do not reuse or reset the nominated ledger. |
| KBT07 | Run supported restart, encrypted backup/restore and failed-candidate rollback with actual post-recovery application/SIP behavior. Preserve valid MAC requirements and original negative controls. Distinguish each tested recovery scope. |
| KBT08 | Collect exact sources/notices, package/runtime inventories, SBOM and scans for changed images. Verify publisher patch/source coverage and retain original scanner rows with narrow reviewed fix evidence. Qualify the final immutable candidate before promotion. |

KBT01 has verified descriptor assets and strict patch-applicability evidence in the [source-check result](../status/kerberos-source-applicability.md). Its negative input controls remain pending. KBT02 through KBT08 are pending. A source-level hypothesis or a passing older candidate cannot be recorded as a result for the remediation candidate. Browser audio, physical handset qualification and other dependency advisories retain their existing separate gates.
