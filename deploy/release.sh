#!/usr/bin/env bash
set -euo pipefail
manifest=${1:?Supply the approved manifest from the release approval workflow}
receipt=${2:?Supply the approval receipt from the same authority run}
python deploy/approval_inputs.py environment --repository "$GITHUB_REPOSITORY"
namespace="ghcr.io/$(printf '%s' "$GITHUB_REPOSITORY" | tr '[:upper:]' '[:lower:]')"
python deploy/validate_release.py "$manifest" --commit "$GITHUB_SHA" --tag "$GITHUB_REF_NAME" --namespace "$namespace"
[[ "${COINLINE_APPROVED_DRAFT_ID:?Supply the exact approval receipt draft ID}" =~ ^[1-9][0-9]*$ ]]
[[ "${COINLINE_APPROVAL_RUN_ID:?Supply the exact authority run ID}" =~ ^[1-9][0-9]*$ ]]
approval=(--repository "$GITHUB_REPOSITORY" --manifest "$manifest" --receipt "$receipt" --commit "$GITHUB_SHA" --tag "$GITHUB_REF_NAME" --approval-run-id "$COINLINE_APPROVAL_RUN_ID")
actual_draft=$(python deploy/approval_inputs.py receipt "${approval[@]}")
test "$actual_draft" = "$COINLINE_APPROVED_DRAFT_ID"
python deploy/approval_inputs.py draft "${approval[@]}"
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin

# Never rebuild here. Verify all staged registry digests before assigning tags.
while IFS=$'\t' read -r repository digest; do
    actual=$(docker buildx imagetools inspect "$repository@$digest" --format '{{json .Manifest}}' | jq -er '.digest')
    test "$actual" = "$digest"
done < <(jq -er '.components | to_entries[] | [.value.repository,.value.digest] | @tsv' "$manifest")

while IFS=$'\t' read -r repository digest; do
    docker buildx imagetools create --prefer-index=false --tag "$repository:$GITHUB_REF_NAME" "$repository@$digest"
    actual=$(docker buildx imagetools inspect "$repository:$GITHUB_REF_NAME" --format '{{json .Manifest}}' | jq -er '.digest')
    test "$actual" = "$digest"
done < <(jq -er '.components | to_entries[] | select(.key != "postgres") | [.value.repository,.value.digest] | @tsv' "$manifest")

# Publish the reviewed draft instead of creating a second release.
mkdir -p build/publication
python deploy/approval_inputs.py publish "${approval[@]}" > build/publication/receipt.json
