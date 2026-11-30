# Exact-image distribution review

AT03 requires reviewed evidence for the actual release tuple. Package inventory, successful source download and functioning calls are separate observations.

| Case | Procedure | Required result |
| --- | --- | --- |
| AT03-P1 | Collect runtime package/source versions and relevant component files from each digest-pinned candidate image. Use no network, writable filesystem, capabilities, host mounts or implicit image pull. | Report binds source, image reference, probe hash and raw-output hash. Missing/truncated/empty evidence fails collection. |
| AT03-P2 | Compare the exact scan finding with its vendor advisory, package source and observed component. | An absent executable never clears an affected shared library. An absent subcomponent clears only the specific advisory and image for which the evidence supports it. |
| AT03-P3 | Compare source/notice archives with the candidate review hashes and source descriptors. Inspect embedded native dependencies and license obligations. | Every distributed component has applicable notices and corresponding source/build materials. Missing coverage remains unresolved. |
| AT03-P4 | Review remediations or bounded profile-specific dispositions against the final component set. Preserve original scan findings and evidence. | No automatic ignore based on severity, unavailable vendor patch, scanner/source-package attribution, or a passing functional test. |
| AT03-P5 | Run the existing final release validator with exact source, component and reviewed-asset identities. | Unapproved review, nonempty unresolved findings or mismatched identities reject publication. |

`deploy/runtime_presence.py` collects P1 evidence. The distribution collector retains it as a hashed per-image asset. It checks the image's actual revision label and Linux amd64 platform before execution, and always reports `collection_only: true` and `distribution_approved: false`; it grants no vulnerability exception. Five unit cases cover incomplete evidence, preserved library observations despite absent executables, rejection of mutable image references, source mismatch before container execution, and a failed file walk. The shell regression reaches the file-walk stage and requires failure to propagate rather than becoming an empty successful component list. Actual image execution is required in addition to those tests.

For P3, notice collection must stop if its Python license-file walk fails. The real-shell regression requires a missing walk to return failure with no archive output. Actual image fault injection and normal collection are separate checks. The notice collector permits only a bounded temporary path manifest while keeping the image filesystem read-only, with no network or added capabilities. A successful tar invocation cannot substitute for a completed preceding file walk.

The [current finding review](../status/alpha-vulnerability-review.md) records the observed advisory set and outstanding decisions. Recheck the final images; evidence for an earlier digest is not automatically transferable.
