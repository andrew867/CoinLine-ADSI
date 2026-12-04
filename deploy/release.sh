#!/usr/bin/env bash
set -euo pipefail
manifest=${1:?Supply the approved manifest from the release approval workflow}
namespace="ghcr.io/$(printf '%s' "$GITHUB_REPOSITORY" | tr '[:upper:]' '[:lower:]')"
python deploy/validate_release.py "$manifest" --commit "$GITHUB_SHA" --tag "$GITHUB_REF_NAME" --namespace "$namespace"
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

gh release create "$GITHUB_REF_NAME" --verify-tag --prerelease --generate-notes "$(dirname "$manifest")"/*
