#!/bin/bash
set -euo pipefail
# shellcheck source-path=SCRIPTDIR
source "$(dirname -- "${BASH_SOURCE[0]}")/registry.sh"

mode=${1:?refs, plan, mirror, or promote}
variant=${VARIANT:?}
[[ $variant == kasmvnc || $variant == novnc ]]
[[ ${BC_VER:?} =~ ^[0-9]+(\.[0-9]+)+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]]
[[ ${BUILD_INPUTS:?} =~ ^[0-9a-f]{64}$ ]]
repo="ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/beyondcompare"
aliases=("$BC_VER-$variant" "$variant")
if [[ $variant == kasmvnc ]]; then aliases+=(latest); fi
mirror=${MIRROR_REPO:-}
if [[ -n $mirror ]]; then [[ $mirror =~ ^docker\.io/[a-z0-9][a-z0-9_-]*/beyondcompare$ ]]; fi
stage="candidate-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}-$variant"

repo_current() {
    local name=$1 digest=$2 tag got rc
    for tag in "${aliases[@]}"; do
        if got=$(registry_digest "$name:$tag"); then
            [[ $got == "$digest" ]] || return 3
        else
            rc=$?
            return "$rc"
        fi
    done
}

case "$mode" in
    refs)
        printf 'repo=%s\nstage=%s\n' "$repo" "$stage" >> "$GITHUB_OUTPUT"
        ;;
    plan)
        publish=false
        if current=$(registry_digest "$repo:$variant"); then
            current_key=$(skopeo --override-arch amd64 --override-os linux inspect --config "docker://$repo@$current" |
                jq -er '.config.Labels["io.unraid-beyondcompare.build-inputs"] // "absent"')
            [[ $current_key == "$BUILD_INPUTS" ]] || publish=true
            targets=("$repo")
            if [[ -n $mirror ]]; then targets+=("$mirror"); fi
            for target in "${targets[@]}"; do
                if repo_current "$target" "$current"; then
                    continue
                else
                    rc=$?
                    [[ $rc == 3 ]] || exit "$rc"
                    publish=true
                fi
            done
        else
            rc=$?
            [[ $rc == 3 ]] || exit "$rc"
            publish=true
            # Even bootstrap must surface an optional registry's authorization failures.
            if [[ -n $mirror ]]; then
                if registry_digest "$mirror:$variant" >/dev/null; then :; else [[ $? == 3 ]] || exit 1; fi
            fi
        fi
        if [[ ${FORCE_ALL:-false} == true ]]; then publish=true; fi
        printf 'publish=%s\n' "$publish" >> "$GITHUB_OUTPUT"
        ;;
    mirror|promote)
        digest=${IMAGE_DIGEST:?}
        [[ $digest =~ ^sha256:[0-9a-f]{64}$ ]]
        source_ref="$repo@$digest"
        rollback="$BC_VER-${digest#sha256:}-$variant"
        if [[ $mode == mirror ]]; then
            [[ -n $mirror ]]
            copy_digest "$source_ref" "$mirror:$stage" "$digest"
            exit
        fi
        # Never promote a commit superseded on the protected branch. Scheduled reconciliation
        # handles a run superseded by a push that did not itself request a release.
        current_main=$(gh api "repos/${GITHUB_REPOSITORY:?}/git/ref/heads/main" --jq '.object.sha')
        [[ $current_main == "${GITHUB_SHA:?}" ]] || { echo 'main advanced; refusing stale promotion.' >&2; exit 1; }
        targets=("$repo")
        if [[ -n $mirror ]]; then targets+=("$mirror"); fi
        for target in "${targets[@]}"; do
            immutable_copy "$target@$digest" "$target:$rollback" "$digest"
        done
        for target in "${targets[@]}"; do
            for tag in "${aliases[@]}"; do
                copy_digest "$target@$digest" "$target:$tag" "$digest"
            done
        done
        printf '### Released %s\n\n- Digest: `%s@%s`\n- Rollback: `%s:%s`\n' "$variant" "$repo" "$digest" "$repo" "$rollback" >> "$GITHUB_STEP_SUMMARY"
        ;;
    *) echo "Unknown release command: $mode" >&2; exit 2 ;;
esac
