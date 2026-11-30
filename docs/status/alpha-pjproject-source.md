# Bundled PJPROJECT source retrieval

**Status: exact-input prefetch and actual source configuration passed locally. A clean hosted build and final source export remain required.**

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

Negative controls cover publisher admission, dependency-version mismatch, replacement of the original checksum, corrupt downloaded bytes and independent enforcement of length/SHA-256/MD5. The clean hosted candidate must still compile the runtime images, run the selected workflows and verify the resulting source inventory. No native or physical capability follows from a successful source configuration.
