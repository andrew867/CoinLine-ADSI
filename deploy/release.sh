#!/usr/bin/env bash
set -euo pipefail
manifest=${1:?Supply the approved manifest from the release approval workflow}
python deploy/approval_inputs.py environment --repository "$GITHUB_REPOSITORY"
namespace="ghcr.io/$(printf '%s' "$GITHUB_REPOSITORY" | tr '[:upper:]' '[:lower:]')"
python deploy/validate_release.py "$manifest" --commit "$GITHUB_SHA" --tag "$GITHUB_REF_NAME" --namespace "$namespace"
[[ "${COINLINE_APPROVED_DRAFT_ID:?Supply the exact approval receipt draft ID}" =~ ^[1-9][0-9]*$ ]]
python deploy/approval_inputs.py draft --repository "$GITHUB_REPOSITORY" --draft-release-id "$COINLINE_APPROVED_DRAFT_ID" --manifest "$manifest" --commit "$GITHUB_SHA" --tag "$GITHUB_REF_NAME"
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
python deploy/approval_inputs.py draft --repository "$GITHUB_REPOSITORY" --draft-release-id "$COINLINE_APPROVED_DRAFT_ID" --manifest "$manifest" --commit "$GITHUB_SHA" --tag "$GITHUB_REF_NAME"
printf '{"draft":false,"prerelease":true,"make_latest":"false"}\n' | gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$COINLINE_APPROVED_DRAFT_ID" --input - | jq -e --arg tag "$GITHUB_REF_NAME" '.draft == false and .prerelease == true and .tag_name == $tag' >/dev/null
