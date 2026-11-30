# Released ShadyBank member contract

**Status: released contract pinned and actual client/API test passed.**

The `v0.1.0-alpha.1` annotated tag resolves through tag object `8b3621db31d9b87926aa338d74b2245b1a7ee9da` to source commit `4fb8fc3f78c2ae60e5cd8ffec0a097ee1feed910`. The downloaded `release-manifest.json` SHA-256 is `8d7bd0663f60d9570bfce5562548f4e6ac74ee7c2513932c6ffb10dc0f711673`. The [contract lock](../../deploy/shadybank-contract.json) records these identities; CI checks out that commit and no longer follows a branch or substitutes a pre-release API candidate.

The actual ADSI `LiveBank` client passed `test_adsi_contract.py` from that exact bank source over locally verified HTTPS. The test exercised generic login rejection, valid login, balance, pending holds, transfer, idempotent duplicate, sender debit and activity, logout rejection and recipient credit/activity. The bank test uses synthetic in-memory database and Redis fixtures; this result qualifies the HTTP client/handler contract, while the independent ADSI SIP and bank database tests remain separate evidence.

The [bank release](https://github.com/andrew867/shadybank/releases/tag/v0.1.0-alpha.1) declares no new redistribution grant. ADSI references the released contract and does not include bank source or bank images in its distribution. No live bank or physical terminal claim follows from this test.

The [external synthetic service plan](../plan/alpha-external-bank.md) and candidate workflow now exercise the released bank with actual PostgreSQL/Redis, its existing seed/PIN provisioners, trusted TLS and authenticated 6508 SIP. This remains a pending service gate. Its first CI attempt failed during fixture startup before member calls; the bank and candidate were retained as a failed result. The test certificates were then corrected for strict CA/leaf verification and three real TLS tests passed, including untrusted-root and hostname rejection. Those TLS tests do not establish the banking workflow. Real-account access and the native authentication/media bridge remain separate from the synthetic service.
