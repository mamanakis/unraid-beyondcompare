#!/bin/bash
# Sourced by the release driver. Return 3 only for a manifest explicitly missing.
registry_digest() {
    local ref=$1 tmp error sum
    tmp=$(mktemp -d) || return 1
    if skopeo inspect --raw "docker://$ref" > "$tmp/manifest" 2> "$tmp/error"; then
        if ! jq -e 'type == "object" and .schemaVersion == 2' "$tmp/manifest" >/dev/null; then
            rm -rf -- "$tmp"
            echo "Invalid manifest for $ref" >&2
            return 1
        fi
        sum=$(sha256sum < "$tmp/manifest") || { rm -rf -- "$tmp"; return 1; }
        rm -rf -- "$tmp" || return 1
        printf 'sha256:%s\n' "${sum%% *}"
        return
    fi
    error=$(cat "$tmp/error") || { rm -rf -- "$tmp"; return 1; }
    rm -rf -- "$tmp" || return 1
    # A generic 404, network error, or authorization failure is not a missing tag.
    if grep -Eqi 'manifest unknown:|name unknown:|manifest unknown$|name unknown$' <<< "$error" &&
       ! grep -Eqi 'unauthorized|denied|forbidden|no basic auth|credentials|authentication required' <<< "$error"; then
        return 3
    fi
    printf 'Registry lookup failed for %s: %s\n' "$ref" "$error" >&2
    return 1
}

copy_digest() {
    local source=$1 destination=$2 expected=$3 got
    skopeo copy --all --preserve-digests "docker://$source" "docker://$destination" || return 1
    got=$(registry_digest "$destination") || return 1
    [[ $got == "$expected" ]] || { echo "Unexpected digest at $destination" >&2; return 1; }
}

# Existing rollback tags are never retargeted by this workflow.
immutable_copy() {
    local source=$1 destination=$2 expected=$3 current rc
    if current=$(registry_digest "$destination"); then
        [[ $current == "$expected" ]] || { echo "Refusing to overwrite rollback tag $destination" >&2; return 1; }
    else
        rc=$?
        [[ $rc == 3 ]] || return 1
        copy_digest "$source" "$destination" "$expected" || return 1
    fi
}
