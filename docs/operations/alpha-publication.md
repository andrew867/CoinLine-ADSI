# Alpha publication

Keep the candidate, OCI archive and review assets private until the release operator authorizes publication of the exact bytes and scope. Passing tests does not approve findings, licences, platform claims or publication. The approval tools consume existing decisions; they do not create approval flags.

Before that decision, retain the clean source commit, candidate and image digests, corresponding source and notices, all required gate reports, the OCI archive hash, proposed support matrix and per-finding decisions. Complete the applicable Docker Desktop check or record an explicit scope decision. Keep native and combined-release evidence separate from standalone evidence.

The final operator decision covers the source commit, image indexes, OCI archive hash, manifest and accompanying asset hashes, supported profiles, remaining risks and destinations. After that authorization, use the approved directory containing `coinline-release.json` and exactly its referenced files. Its existing gate report must contain the actual evidence, and its distribution review must contain the decisions and `oci_archive_sha256`. Do not change a failed or untested gate to `PASS` to prepare this directory.

Use the existing `alpha-release` GitHub environment with Required reviewers enabled and at least one valid user or team reviewer selected by the release operator. Both approval and publication have a prerequisite job that reads this configuration before a job references the environment. Missing, unreadable, empty or malformed reviewer protection stops the workflow. The approval helper and publication script recheck it before processing or publishing approved bytes. They do not create an environment, choose reviewers, approve a deployment, or change self-review and administrator-bypass settings. Those policy choices remain with the repository owner. The precheck establishes the observed configuration; GitHub enforces the environment review on each protected job.

## Stage approved bytes

Stage on Linux from the exact release checkout with Docker, the pinned Skopeo helper and the approved registry credentials. This publication helper is separate from the Windows Docker Desktop installation check. Keep the Skopeo auth file private, owned by the staging user, outside the approved directory and out of artifacts. The copy helper runs with that user's UID and GID so it can read the private auth file and write its owned output without extra filesystem capabilities.

```sh
export COINLINE_RELEASE_AUTHORIZATION="approve:$source_commit:$manifest_sha256"
python deploy/stage_approved.py \
  --manifest "$approved/coinline-release.json" \
  --archive "$retained/candidate.tar" --sha256 "$archive_sha256" \
  --authfile "$private_authfile" \
  --namespace "ghcr.io/$repository_lowercase" \
  --output build/approved-staging
```

This command requires the existing approved manifest and review, validates every retained OCI blob before copying, compares the exact candidate source and images, and uses `--all --preserve-digests`. A changed digest fails staging. It uses new bounded helper containers and retains its report. It does not rebuild images or create the release tag.

Verify the destination index, platform and configuration identities and perform the declared fresh-reader installation before publication. A transport copy alone does not prove startup, sign-in or SIP behavior. Retain that result with the exact destination digests.

Create an unpublished prerelease draft in the same repository, targeting the full source commit and the approved alpha tag. Upload only the approved directory's files, including the manifest. Keep the draft unpublished. Record the numeric draft release ID and manifest SHA-256. Creating a tag or staging these assets requires the final authorization described above; these are not pre-approval preparation steps.

## Verify approval inputs and publish

Dispatch `Approve alpha release` on that exact tag with the draft release ID, manifest hash and the exact `approve:SOURCE_COMMIT:MANIFEST_SHA256` authorization value. It resolves lightweight or annotated tags to the source commit before and after retrieval. It downloads assets by their GitHub API IDs, verifies their actual lengths and hashes, rejects unlisted or changed assets, and runs `deploy/validate_release.py`. Download credentials are not forwarded to asset-storage redirects. It produces `coinline-approved-alpha` and a separate receipt binding the repository, source, tag, draft ID, manifest, approval run and every asset's ID, name, digest and size.

Dispatch `Publish approved alpha` on the same tag with that approval run ID. A pull-request rehearsal is not an approval run. Publication checks the exact workflow path, event, source and successful conclusion, then validates the approved files and receipt again. The script checks destination digests, resolves the current tag and compares the draft's complete asset inventory with the approval receipt before publishing that same draft as a prerelease. A replacement asset is refused even if its name and content are identical. After publication it checks the response, then independently reads the release and tag again to verify the same release ID, source, prerelease state and asset identities. The successful observation is retained in `coinline-alpha-publication-receipt`. It does not create a second release or substitute rebuilt bytes. These checks record observed identities; they do not lock future repository changes. If publication succeeds but the final check fails, reconcile the actual release state before any retry.

The durable destinations are the approved GHCR component repositories and that GitHub prerelease's exact assets. Actions artifacts carry the approval handoff, not the sole durable image channel. The separate `Promote approved alpha` workflow remains held; standalone publication does not enable a deployment or alter a running installation.

A local helper rehearsal does not establish actual GitHub environment authorization, registry permissions or published-reader acceptance. Record those outcomes when performed. No workflow or helper is permission to approve its own findings or bypass the operator decision.

## Candidate build provenance

`deploy/build_candidate.py` builds each selected project image, including the PostgreSQL overlay, with the pinned BuildKit image and direct export to its private loopback registry. It explicitly requests SLSA v1 minimal provenance rather than loading the build into classic Docker image storage before pushing. Run it against an isolated Docker daemon: the Linux BuildKit helper is privileged and uses host networking to reach that daemon's loopback registry. The helper has finite CPU/memory/log bounds and a unique ownership label. Each build command has a 3600-second limit; an enclosing qualification may impose a shorter remaining budget. Cleanup checks ownership and stops the helper on success or failure.

The full builder report, stopped container, state volume and buildx instance are intentionally retained for diagnosis. They are not automatically removed, and they are not durable hosted-run storage. The hosted artifact contains a public builder report with whitelisted fields and the per-image provenance statements; private runs additionally retain the full report and helper state. The producer does not change the selected default builder or delete prior containers or volumes. Disposal of retained evidence is a separate explicit operator action.

Before recording a candidate, the producer verifies the exported registry root, pulls that exact root, checks its runtime revision and requires attached build provenance for every declared platform. It checks the actual Git revision and clean status before and after each build and explicitly enables Buildx dirty-check detection. The collector requires matching subjects, source-revision records and the expected project repository; a generic in-toto document or SBOM is insufficient. A Buildx dirty revision suffix cannot match the candidate revision. These observations detect changed inputs; they do not lock the checkout against concurrent edits. Minimal mode avoids publishing build-argument values.

Builds use a new detached Git worktree containing the selected tracked source. Reports, caches and other qualification outputs remain outside that context. The context checks include ignored files, matching Buildx's dirty-check boundary; generated ignored outputs in the caller's checkout do not enter the build. Existing outputs and the new worktree are retained. Failed producer reports include a stage, refusal code and whitelisted revision/comparison fields without raw repository credentials or exception text.

These are unsigned BuildKit statements with verified byte, platform and source linkage. They do not authenticate a builder identity or establish a SLSA assurance level. A project statement describes the actual new project image build, including its pinned upstream inputs; it does not become publisher provenance for an unbuilt upstream image. Any upstream-only manifest mode needs its own truthful provenance and distribution decision. Earlier candidates without attached provenance remain historical results and cannot receive retrospective build-attestation badges.

The OCI copy helper uses the digest selected from the publisher's `quay.io/containers/skopeo:v1.25.1-immutable` image. Commands use that digest, not the tag. The [publisher's image policy](https://github.com/podman-container-tools/image_build#podman--buildah--skopeo) says immutable version tags are not overwritten, while allowing removal for exceptional security problems. Preserve the exact qualified tool input privately with the qualification evidence; publisher retention is not a permanent availability guarantee. A different tool digest needs its own actual permission and transport checks plus final candidate export and independent restore results.
