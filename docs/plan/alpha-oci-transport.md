# Retained candidate image transport

Status: local O1 through O3 and the hosted O4 CI rehearsal passed on their recorded candidates. Final approved delivery remains open. This does not approve publication. See the [actual restoration results](../status/alpha-oci-transport.md).

Candidate CI currently records an ephemeral loopback registry. Once that runner ends, its digest records do not provide the image bytes needed for independent review or installation. Retain the tested content as a protected transport bundle, preserving each original image index, all manifests, configuration/layers and included attestations by digest. Use the pinned upstream Skopeo copier with `--all --preserve-digests`; do not implement a second registry protocol or convert manifests to obtain a pass.

## Contract

- Package one standard OCI layout per component, the original candidate JSON and its referenced source/inventory sidecars, and a checksum/length inventory in a tar archive. Record the archive's external SHA-256 separately. Each component layout follows the [OCI image layout specification](https://github.com/opencontainers/image-spec/blob/v1.1.1/image-layout.md); preserve the original index as its root descriptor.
- Before import, validate the entire archive, member names/types, duplicate paths, declared lengths/hashes, candidate/source identity and the complete reachable descriptor graph. Reject missing, corrupt, rewritten or orphaned blobs. Never follow archive links or write outside a new destination. A failed validation must perform no registry import.
- Import into a new empty registry. Repository addresses may change, but image index/platform digests and attestation bytes must remain identical. The resulting descriptor remains candidate-only and cannot satisfy release approval by itself.
- The copier runs in a disposable container with a pinned image. Any unencrypted registry access is limited to loopback in the selected owned registry namespace. Member-bank HTTPS verification is unrelated and remains enabled.
- Public Actions artifacts are publicly downloadable by authenticated repository readers. Do not upload unapproved binary image archives there. Local protected retention is the initial rehearsal channel. Hosted private artifact delivery is not qualified by that rehearsal. A release still requires approved, accessible image/source/notice assets and exact operator instructions.

## Phases and acceptance

| Phase | Required evidence | Gate |
| --- | --- | --- |
| O1, validation | Unit negative cases for path traversal, duplicate/link members, changed length/hash and missing descriptor content. Run actual pinned Skopeo export and inspect the original root and attestation graph. | AT03; no import side effect on invalid input. |
| O2, complete retention | Export every selected candidate component and sidecar. Validate the archive and record source/candidate, archive and complete content identities. | AT01/AT03; no digest rewriting or missing referenced bytes. |
| O3, independent restoration | Stop the original source registry. Use a fresh isolated Docker daemon with no candidate image cache and no path to that registry, import the retained bytes into a new registry, then execute supported digest bootstrap and actual InfoLine/synthetic banking calls on new volumes. Preserve logs/state and original services. | AT02/AT05; restored identities and functioning workflow, not only a successful copy. |
| O4, CI and delivery | Exercise the same export/import checks in CI without public binary uploads. Record the tested retention boundary and remaining approved release transport requirement. | Final candidate qualification; no public tag or image push while review is open. |

Use separate helper, registry and volume names. Nested Docker, when used for the fresh environment proof, is confined to the owned disposable qualification helper, receives no host Docker socket and retains its own data volume. Pause heavy qualification for native timing windows. The active authenticated bank and existing media comparison bench are not part of this transport experiment.

## Commands

The input is an existing candidate directory with its recorded source and inventory sidecars. The output directory and archive must be new. Keep the archive private until distribution review permits a public binary channel.

```sh
python deploy/oci_bundle.py export \
  --candidate build/candidate/candidate.json \
  --registry-container coinline-adsi-alpha-candidate-registry \
  --output build/oci/layouts --archive build/oci/candidate.tar
docker build -f deploy/oci-rehearsal/Dockerfile \
  -t coinline-adsi-oci-driver:qualification .
python tests/oci_rehearsal.py \
  --archive build/oci/candidate.tar --sha256 <recorded-archive-sha256> \
  --source-registry-container coinline-adsi-alpha-candidate-registry \
  --driver-image coinline-adsi-oci-driver:qualification \
  --output build/oci/rehearsal
```

The rehearsal creates uniquely named retained volumes and a privileged, network-isolated nested Docker daemon. It requires Docker permission to start that qualification helper. It stops only the named owned source registry after full bundle validation, restores that registry in cleanup, and stops its own helpers. It never mounts the host Docker socket or removes volumes. The helper initializes the product through the existing `deploy/bootstrap.py`, using the verified source archive in daemon-visible storage; it supplies no environment file or database pre-step. The separately qualified external bank is not used by this installation rehearsal.

An OCI index digest, a platform manifest digest and a configuration digest identify different objects. Registry references retain the index digest. The platform manifest identifies its configuration and layers. The pinned classic nested Docker store reports that configuration digest as its image ID. Compare the corresponding objects; a differing representation of an image ID is not permission to rewrite the registry index.
