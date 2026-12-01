# Kerberos backport requirements

The recorded standard images include Kerberos source version `1.20.1-2+deb12u5`. Confirm that exact version in the selected candidate before using these requirements. The baseline and remediated candidate must retain separate source, package, image and report identities.

| Requirement | Acceptance |
| --- | --- |
| KB01, publisher identity | Retain the exact Debian descriptor/original/packaging inputs and verify their hashes and version. Pin each publisher patch by commit, URL and file hash. Retain existing Debian patches. |
| KB02, strict applicability | Check against the unpacked published Debian source, not a guessed upstream tag. Record clean application, offsets, conflicts or already-present fixes. Do not enable patch fuzz or suppress a rejected hunk. |
| KB03, narrow delta | Backport only the justified fixes and required packaging metadata. Preserve the runtime library sonames, exported versioned symbol set and used consumer interfaces unless an explicit reviewed compatibility change is necessary. |
| KB04, real behavior | Exercise the actual baseline/candidate decoder and checksum validation plus PostgreSQL/libpq and ADSI banking workflows. Compilation, source inspection or a mock does not establish repaired behavior. |
| KB05, exact artifacts | Record package versions, compiler/build inputs, source/patch hashes, image index/platform/config identities and actual execution reports. Identify project-built packages accurately; do not label them as an official Debian update. |
| KB06, protection and recovery | Preserve verified CA/hostname checks, scoped client credentials, durable PIN controls, generated-secret startup, dependency readiness, restart, backup/restore and rollback. Keep protocol and test deadlines unchanged. |
| KB07, distribution | Export the complete corresponding source/build materials and applicable notices. Retain scanner findings with individual backport evidence; never silently rewrite a finding as vendor-fixed. Publication still requires reviewed distribution and release gates. |

The [71199 publisher fix](https://github.com/krb5/krb5/commit/18142c9c3a3c2e16d8469aff342b02a28f0b468c) rejects unkeyed CAMMAC verifier checksums in the shared library's `check_svcver()` and the KDC check. The [119079 publisher fix](https://github.com/krb5/krb5/commit/782e5ac4fb1496a79de0b87e1fc485f897e97d6d) counts and validates ASN.1 sequence elements before allocating their array. Its scope includes application servers, as stated in the [1.22.3 release change](https://github.com/krb5/krb5/commit/205832663330da308d9d031a17326b68a16715fd). Neither is cleared by an absent KDC executable.

Use synthetic keys, records and accounts in isolated tests. Preserve the existing member ledger and paid voice fixture. No real account data, bank setup token, service credential or raw capture belongs in tracked evidence.

## Container packaging contract

The candidate integration must build the backport during ordinary app/database image builds, without a manually created image, host compiler or bootstrap pre-step. Keep build tools outside the runtime images. Install only the four Kerberos libraries already used by those images, retaining normal library paths and sonames. Refuse an unexpected installed source version rather than downgrading a newer publisher update.

Retain the generated project descriptor and every matching original/packaging asset under `/usr/share/coinline-krb5/source`, build information under `/usr/share/coinline-krb5/build-info`, and the source/package/library/input manifest under `/usr/share/doc/coinline-krb5/build-manifest.json`. The source collector must use these exact project-source assets; Debian's repository cannot supply a project-only version. Continue verifying descriptor lengths/hashes and joins to the installed source version.

The separate source export must retain publisher archives, exact patches, build scripts, license and build information, with no generated package/library payload. Extract the build information and source manifest from each actual app/database image, then verify source assets and project build inputs against that manifest. A rebuild is separate reproducibility evidence and cannot replace the original image's build record. Actual runtime package versions, library/source bytes and build inputs must match their manifests. Compare those library hashes with the qualified component tuple before approval. The [recorded candidate](../status/kerberos-image-results.md) passed this technical contract and its supported workflows. Distribution and release approval remain separate.
