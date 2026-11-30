# Kerberos image integration

**Status: source implemented; exact-image qualification pending.**

The app and PostgreSQL build paths now use a common builder for the pinned Debian source and two publisher patches. Only the four existing Kerberos runtime libraries are installed. The installer verifies package hashes and refuses an unexpected baseline source version. It does not replace a newer vendor package silently. No extra build step or host compiler is required before the ordinary Compose build.

The producer compares actual library bytes with the [measured component receipt](../../deploy/krb5/qualified-libraries.json). The receipt records earlier executed tests and artifact identities; it grants no runtime, vulnerability-disposition or distribution approval. Changed compiler output requires fresh qualification. The component test still executes its behavioral assertions against actual baseline and package libraries.

Matching project source descriptors/assets, build information and a build-input/package/library manifest are retained in the images. The distribution collector uses these installed project sources and exports their build inputs. It does not ask Debian for an unavailable project-only version. Generated runtime packages and libraries are excluded from the corresponding-source export.

Collection extracts each actual app/database image's source, build information and manifest. It checks their hashes against the manifest and joins the exact project build inputs before exporting them. Independent producer builds can have identical library bytes but different build-information records; rebuilt metadata is not substituted for the original image's record. The extraction path and its tamper controls require qualification on the final candidate.

The new exact-image check validates actual package versions, source assets, build inputs and library hashes, then reads the running app/PostgreSQL process mappings under their own service users. It requires those processes to use the expected immutable image and measured library files. These checks precede the existing real SIP, readiness, banking, TLS and recovery workflows.

The external-bank workflow retains its original untrusted-CA and trusted-request controls. It now also requests the same trusted peer by its resolved IP, which is absent from the certificate's DNS-only subject alternatives, and requires a certificate hostname-mismatch rejection from the actual client. The earlier six-stage bank reports do not establish this added explicit control. Its hosted result remains pending.

The collection integration working tree passed all 157 Python unit tests, documentation design checks and whitespace checks. The added controls reject changed source assets, build information, expected project inputs and unsafe extraction paths. Actual-image material joins and their negative controls remain required in the hosted workflow. App/database process mappings, supported workflows and source/material collection are not qualified until their exact candidate results are recorded. The earlier [component and configured upstream results](kerberos-component-results.md) remain bound to their own tuples. No nominated service, retained bank ledger or release publication changed.
