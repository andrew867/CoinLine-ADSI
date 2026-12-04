# Bundled PJPROJECT source retrieval

**Status: exact-input prefetch, a clean hosted runtime build and the exported inputs passed verification for the recorded candidate. Final release qualification remains separate.**

The [candidate build at `b027431`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46457519089) failed Asterisk's bundled PJPROJECT verification twice. Asterisk's expected checksum was retained. The failed response body was not exported from the build, so its exact contents and the cause of that mismatch are unknown. A later valid download does not explain the earlier failure.

The verified Asterisk 22.12.0 source selects [PJPROJECT 2.17](https://github.com/asterisk/asterisk/blob/22.12.0/third-party/versions.mak) and publishes the [original archive checksum](https://github.com/asterisk/asterisk/blob/22.12.0/third-party/pjproject/pjproject-2.17.tar.bz2.md5). A fresh official download matched that checksum. The archive's upstream history identifies immutable revision `4d3b9cfdf9fe4f68d3674191707415faceec0ec6`.

| Input | Verified identity |
| --- | --- |
| Archive | `pjproject-2.17.tar.bz2`, 8,975,382 bytes |
| Original upstream MD5 | `baacc87418a95107657039269bc71538` |
| Additional SHA-256 | `04b2eb1f0f01aa0ad1945b167171843448a51aa6b7c3e806496d434f13a112b7` |
| Publisher revision | [Asterisk third-party archive at `4d3b9cf`](https://github.com/asterisk/third-party/tree/4d3b9cfdf9fe4f68d3674191707415faceec0ec6/pjproject/2.17) |

The builder now prefetches those same bytes from the immutable publisher revision. The metadata must match Asterisk's original version and checksum files. Three bounded attempts enforce HTTP success, exact length and both digests; an invalid response never becomes the expected archive. Failure diagnostics retain HTTP status, content type, byte count and digests without printing response content. Asterisk then performs its original verification against the cached archive. Version, patches, module selection and configure flags remain unchanged. The source-export definition includes the input manifest, fetch code and original archive for final inventory review.

The actual `source-configured` build completed with exit 0. Its first retrieval returned HTTP 200, `application/octet-stream`, the exact length and both expected digests. Asterisk reported `Verify successful` and completed configuration. The qualification image index was `c385728063c993f48125e0ed5cefba7076b500750463c96a17fb7bf0ca7f9d13`; its configuration digest was `0f8c0f54599038d433dd7cf8f95bbd91847d02e6a58200ea42616ecc356f4473`. This is a build-input check, not a replacement runtime image or a release qualification result.

Negative controls cover publisher admission, dependency-version mismatch, replacement of the original checksum, corrupt downloaded bytes and independent enforcement of length/SHA-256/MD5. No native or physical capability follows from a successful source configuration.

## Hosted build and retained-input review

The [candidate workflow at head `48403f0`](https://github.com/andrew867/CoinLine-ADSI/actions/runs/46461945961) completed the clean runtime build, selected standard workflows, source/notice collection and independent OCI restore/install. Tested source was `d2c50ae980ba4a94b8c2e932c7f13eabb86e76c1`. The corresponding regular verification run also passed.

The downloaded project source bundle and Asterisk build-source archive matched their recorded hashes. Review confirmed that the build archive contains the same fetch code and input manifest as that exact project source bundle, Asterisk's original `PJPROJECT_VERSION=2.17` and MD5 file, and the original 8,975,382-byte PJPROJECT archive with both expected digests. Bundled PJPROJECT notice files were also retained. This checks actual exported bytes rather than relying on a Dockerfile statement.

| Hosted evidence | SHA-256 |
| --- | --- |
| Candidate record | `8bb6e3181c07d439c31793654b3650155620b7bb9a5b84575263b7ea64a08d2f` |
| Standard functional report | `b32797bba336aadb7b2243075d9d4bfb7a401bee63b37a0762731398a269ee17` |
| Source/notice collection record | `294dc68da32b79a0eeb87ae7e8cd45acb2bc27d408996456828a23baf009eab0` |
| Project source bundle | `c207068ac6ff1917988f2ba4651b5967179f686a7160db8080dc8da8b416359d` |
| Asterisk build-source archive | `82683dd13726c10e27514e79801fa4528848a6343c5ef20286201a0394ad9539` |
| Retained-input integrity review | `240389a51f6cc3bb87f8f3413429419c9703f0fc160c21df33ab58c556085d99` |
| Independent restore/install report | `a91378524bde41eea3493f307542e8b98920dfc06b9067f827b18fc12f732bde` |

This closes the same-byte retrieval/export check for that candidate. It does not explain the earlier unretained bad response, approve complete redistribution or qualify later notice-collection/launcher changes. Keep final source/image and release gates tied to their own results.
