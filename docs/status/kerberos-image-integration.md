# Kerberos image integration

**Status: source implemented; exact-image qualification pending.**

The app and PostgreSQL build paths now use a common builder for the pinned Debian source and two publisher patches. Only the four existing Kerberos runtime libraries are installed. The installer verifies package hashes and refuses an unexpected baseline source version. It does not replace a newer vendor package silently. No extra build step or host compiler is required before the ordinary Compose build.

The producer compares actual library bytes with the [measured component receipt](../../deploy/krb5/qualified-libraries.json). The receipt records earlier executed tests and artifact identities; it grants no runtime, vulnerability-disposition or distribution approval. Changed compiler output requires fresh qualification. The component test still executes its behavioral assertions against actual baseline and package libraries.

Matching project source descriptors/assets, build information and a build-input/package/library manifest are retained in the images. The distribution collector uses these installed project sources and exports their build inputs. It does not ask Debian for an unavailable project-only version. Generated runtime packages and libraries are excluded from the corresponding-source export.

The new exact-image check validates actual package versions, source assets, build inputs and library hashes, then reads the running app/PostgreSQL process mappings under their own service users. It requires those processes to use the expected immutable image and measured library files. These checks precede the existing real SIP, readiness, banking, TLS and recovery workflows.

The integration working tree passed all 153 Python unit tests, documentation design checks and whitespace checks. Actual app/database image builds, process mappings, supported workflows and source/material collection remain unverified until their candidate results are recorded. The earlier [component and configured upstream result](kerberos-component-results.md) remains bound to its own tuple. No nominated service, retained bank ledger or release publication changed.
