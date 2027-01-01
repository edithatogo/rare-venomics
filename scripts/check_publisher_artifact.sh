#!/usr/bin/env bash
# Bind the producer's immutable ZIP to this workflow run before downloading by ID.
set -euo pipefail

test "$GITHUB_REPOSITORY" = edithatogo/rare-venomics
test "$GITHUB_REPOSITORY_ID" = 1467227964
test "$GITHUB_REF" = refs/heads/main
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ && "$GITHUB_SHA" != 0000000000000000000000000000000000000000 ]]
checked_out_revision=$(git rev-parse HEAD)
test "$checked_out_revision" = "$GITHUB_SHA"
[[ "$GITHUB_RUN_ID" =~ ^[1-9][0-9]*$ && "$GITHUB_RUN_ATTEMPT" =~ ^[1-9][0-9]*$ ]]
[[ "$ARTIFACT_ID" =~ ^[1-9][0-9]*$ && "$ARTIFACT_DIGEST" =~ ^[0-9a-f]{64}$ ]]

# A failed-job rerun may receive an earlier successful producer attempt.
case "$1" in
  catalogue) prefix=searchright-catalogue ;;
  assurance) prefix=assurance-metadata-replay ;;
  *) exit 1 ;;
esac
base="$prefix-$GITHUB_SHA-$GITHUB_RUN_ID-"
attempt=${ARTIFACT_NAME#"$base"}
[[ "$attempt" =~ ^[1-9][0-9]*$ && "$ARTIFACT_NAME" == "$base$attempt" ]]
test "$attempt" -le "$GITHUB_RUN_ATTEMPT"

gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$ARTIFACT_ID" |
  jq -e --arg id "$ARTIFACT_ID" --arg name "$ARTIFACT_NAME" \
    --arg digest "sha256:$ARTIFACT_DIGEST" --arg source "$GITHUB_SHA" --arg run "$GITHUB_RUN_ID" '
    .id == ($id | tonumber) and .name == $name and .expired == false and .digest == $digest
    and .workflow_run.id == ($run | tonumber) and .workflow_run.head_sha == $source
    and .workflow_run.head_branch == "main"
    and .workflow_run.repository_id == 1467227964
    and .workflow_run.head_repository_id == 1467227964
  ' >/dev/null
