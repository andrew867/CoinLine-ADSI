# Kerberos source applicability

The recorded Debian source `1.20.1-2+deb12u5` was unpacked in an isolated container. Its descriptor and all three descriptor assets matched their retained lengths and SHA-256 values. This check does not claim OpenPGP verification.

The [71199 publisher patch](https://github.com/krb5/krb5/commit/18142c9c3a3c2e16d8469aff342b02a28f0b468c) and [119079 publisher patch](https://github.com/krb5/krb5/commit/782e5ac4fb1496a79de0b87e1fc485f897e97d6d) both passed `patch --dry-run --fuzz=0 --forward --batch -p1` against that unpacked tree. The latter reported a negative 15-line offset, with matching context and no fuzz. The container exited 0. No runtime library or service changed.

| Evidence | SHA-256 |
| --- | --- |
| Source input and descriptor checks | `d341deeea5877363534dc260f9f1c40eccea9adca0bacd3456cf8997fd146ab7` |
| Actual unpack and strict dry-run report | `e9829a1bdad3d9cad04f6bf75bdbc62fd1d9ec7ef475481363607ae93c56d624` |
| Debian descriptor | `643c1e56f5d2022f7685f5d5490a4fc348adc68a4bb42adbc1780e4a5b1bb05e` |
| 71199 patch bytes | `16c45454b586c82f48578b86aca3927a7d6fbec88ba9f2c878e552c50b637367` |
| 119079 patch bytes | `41ff0cf5f47edd0144c5135125b2c24a71ca0204b78afb5a6844822fc084ad81` |

The private reports are `build/kerberos-hardening/source-inputs-r2.json` and `build/kerberos-hardening/applicability-v1.json`. The first extraction omitted a detached signature asset and failed; that attempt remains retained. The corrected extraction includes every descriptor asset.

This report establishes source identity/applicability only. The later [component results](kerberos-component-results.md) record input rejection controls and bounded baseline behavior. Package/caller qualification, the complete upstream suite and final source/notice packaging remain separate gates. Patch applicability alone does not establish a fixed release.
