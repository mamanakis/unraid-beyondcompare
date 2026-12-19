#!/bin/bash
#description=Validate and install a matched TLS pair; verify the certificate served by the running BeyondCompare-noVNC container.
#arrayStarted=true
#name=Sync BeyondCompare-noVNC Let's Encrypt Certs

set -euo pipefail

# Set these on the Unraid host, or edit the defaults below. Use the DNS name clients use.
LE_LIVE_DIR=${LE_LIVE_DIR:-/mnt/user/appdata/swag/etc/letsencrypt/live/yourdomain.com}
TLS_HOSTNAME=${TLS_HOSTNAME:-${LE_LIVE_DIR##*/}}
TLS_CA_FILE=${TLS_CA_FILE:-}
TLS_MIN_VALIDITY=${TLS_MIN_VALIDITY:-86400}
TLS_LOCK_DIR=${TLS_LOCK_DIR:-/run/beyondcompare-tls}
NOVNC_APPDATA=${NOVNC_APPDATA:-/mnt/user/appdata/beyondcompare-novnc}
NOVNC_CONTAINER=${NOVNC_CONTAINER:-BeyondCompare-noVNC}
NOVNC_UID=${NOVNC_UID:-99}
NOVNC_GID=${NOVNC_GID:-100}
NOVNC_PORT=${NOVNC_PORT:-5800}
NOVNC_RELOAD_WAIT=${NOVNC_RELOAD_WAIT:-90}
# Set to monitor to rely solely on the image's certificate watcher.
NOVNC_RELOAD_MODE=${NOVNC_RELOAD_MODE:-graceful}
UNRAID_NOTIFY=${UNRAID_NOTIFY:-/usr/local/emhttp/webGui/scripts/notify}

notify_unraid() {
    local severity=$1 subject=$2 message=$3
    printf '[%s] %s: %s\n' "${severity^^}" "$subject" "$message" >&2
    if [[ -x $UNRAID_NOTIFY ]]; then
        "$UNRAID_NOTIFY" -e 'BeyondCompare TLS Sync' -s "$subject" -d "$message" -i "$severity" ||
            printf 'Unraid notification command failed.\n' >&2
    fi
}

validate_pair() {
    local chain=$1 key=$2 leaf=$3 cert_pub key_pub
    local -a verify_args=(-purpose sslserver -verify_hostname "$TLS_HOSTNAME" -untrusted "$chain")
    [[ -s $chain && -s $key ]] || return 1
    [[ -z $TLS_CA_FILE ]] || verify_args+=(-CAfile "$TLS_CA_FILE")
    openssl x509 -in "$chain" -out "$leaf" || return 1
    openssl x509 -in "$leaf" -noout -checkend "$TLS_MIN_VALIDITY" >/dev/null || return 1
    openssl verify "${verify_args[@]}" "$leaf" >/dev/null || return 1
    cert_pub=$(openssl x509 -in "$leaf" -noout -pubkey) || return 1
    key_pub=$(openssl pkey -in "$key" -passin pass: -pubout) || return 1
    [[ -n $cert_pub && $cert_pub == "$key_pub" ]]
}

atomic_link() {
    local target=$1 link=$2 tmp
    tmp=$(mktemp -d -- "${link%/*}/.link.XXXXXXXX") || return 1
    if ! ln -s -- "$target" "$tmp/link" || ! mv -fT -- "$tmp/link" "$link"; then
        rm -rf -- "$tmp"
        return 1
    fi
    rmdir -- "$tmp"
}

make_generation() {
    local state=$1 chain=$2 key=$3 uid=$4 gid=$5 verify=$6 gen
    gen=$(mktemp -d -- "$state/gen.XXXXXXXX") || return 1
    if ! install -m 0644 -o "$uid" -g "$gid" -- "$chain" "$gen/cert.pem" ||
       ! install -m 0600 -o "$uid" -g "$gid" -- "$key" "$gen/key.pem" ||
       { [[ $verify == true ]] && ! validate_pair "$gen/cert.pem" "$gen/key.pem" "$gen/leaf"; } ||
       ! rm -f -- "$gen/leaf" || ! chmod 0711 -- "$gen"; then
        rm -rf -- "$gen"
        return 1
    fi
    printf '%s\n' "${gen##*/}"
}

# Each service keeps its upstream filenames. After migration both point through
# one "current" symlink, so the selected generation is committed with one rename.
# Exit statuses: 0 = updated/migrated; 3 = already correct; 1 = failure.
sync_pair() {
    local chain=$1 key=$2 dest=$3 cert_name=$4 key_name=$5 uid=$6 gid=$7
    local cert="$dest/$cert_name" private="$dest/$key_name" state="$dest/.bc-tls-state"
    local cert_target='.bc-tls-state/current/cert.pem' key_target='.bc-tls-state/current/key.pem'
    local current next previous='' installed=false dir
    [[ $uid =~ ^[1-9][0-9]*$ && $gid =~ ^[0-9]+$ ]] || return 1
    [[ -d ${dest%/*} && ! -L ${dest%/*} && ! -L $dest && ! -L $state ]] || return 1
    if [[ ! -d $dest ]]; then install -d -m 0750 -o "$uid" -g "$gid" -- "$dest" || return 1; fi
    if [[ ! -d $state ]]; then mkdir -m 0711 -- "$state" || return 1; fi
    [[ $(stat -c '%u:%a' -- "$state") == "$EUID:711" ]] || return 1
    [[ ! -e "$state/current" || -L "$state/current" ]] || return 1
    [[ ! -e "$state/previous" || -L "$state/previous" ]] || return 1
    if [[ -L $cert ]]; then
        [[ $(readlink -- "$cert") == "$cert_target" ]] || return 1
    else
        [[ ! -e $cert || -f $cert ]] || return 1
    fi
    if [[ -L $private ]]; then
        [[ $(readlink -- "$private") == "$key_target" ]] || return 1
    else
        [[ ! -e $private || -f $private ]] || return 1
    fi
    if [[ -L "$state/current" ]]; then
        current=$(readlink -- "$state/current") || return 1
        [[ $current =~ ^gen\.[A-Za-z0-9]{8}$ && -d "$state/$current" && ! -L "$state/$current" ]] || return 1
        [[ -f "$state/$current/cert.pem" && ! -L "$state/$current/cert.pem" && -f "$state/$current/key.pem" && ! -L "$state/$current/key.pem" ]] || return 1
    else
        if [[ -f $cert && -f $private && ! -L $cert && ! -L $private ]]; then
            # Freeze the original pair for a lossless migration; it may be self-signed.
            current=$(make_generation "$state" "$cert" "$private" "$uid" "$gid" false) || return 1
        elif [[ ! -e $cert && ! -L $cert && ! -e $private && ! -L $private ]]; then
            current=$(make_generation "$state" "$chain" "$key" "$uid" "$gid" true) || return 1
        else
            echo 'AppData contains an incomplete or unmanaged certificate pair.' >&2
            return 1
        fi
        atomic_link "$current" "$state/current" || return 1
    fi
    # Conversion does not change the bytes observed by a service using the old pair.
    if [[ ! -L $cert ]]; then
        if [[ -e $cert ]] && ! cmp -s -- "$cert" "$state/$current/cert.pem"; then return 1; fi
        atomic_link "$cert_target" "$cert" || return 1
        installed=true
    fi
    if [[ ! -L $private ]]; then
        if [[ -e $private ]] && ! cmp -s -- "$private" "$state/$current/key.pem"; then return 1; fi
        atomic_link "$key_target" "$private" || return 1
        installed=true
    fi
    if ! cmp -s -- "$chain" "$cert" || ! cmp -s -- "$key" "$private" ||
       [[ $(stat -Lc '%u:%g:%a' -- "$cert") != "$uid:$gid:644" ]] ||
       [[ $(stat -Lc '%u:%g:%a' -- "$private") != "$uid:$gid:600" ]]; then
        next=$(make_generation "$state" "$chain" "$key" "$uid" "$gid" true) || return 1
        atomic_link "$current" "$state/previous" || return 1
        atomic_link "$next" "$state/current" || return 1
        current=$next
        installed=true
    fi
    if [[ -L "$state/previous" ]]; then
        previous=$(readlink -- "$state/previous") || return 1
        [[ $previous =~ ^gen\.[A-Za-z0-9]{8}$ && -d "$state/$previous" && ! -L "$state/$previous" ]] || return 1
    fi
    if [[ $installed == false ]]; then return 3; fi
    for dir in "$state"/gen.*; do
        [[ -d $dir && ! -L $dir && ${dir##*/} =~ ^gen\.[A-Za-z0-9]{8}$ ]] || continue
        [[ ${dir##*/} == "$current" || ${dir##*/} == "$previous" ]] || rm -rf -- "$dir" || return 1
    done
    if [[ -n $previous ]]; then printf '%s\n' "$state/previous"; fi
    return 0
}

leaf_fingerprint() {
    local result fp
    result=$(openssl x509 -noout -fingerprint -sha256 "$@") || return 1
    fp=${result##*=}
    [[ $fp =~ ^([0-9A-Fa-f]{2}:){31}[0-9A-Fa-f]{2}$ ]] || return 1
    printf '%s\n' "${fp^^}"
}

served_fingerprint() {
    local container=$1 port=$2 raw
    # Close stdin inside the container, after s_client has been invoked. Do not
    # mistake a failed TLS handshake that printed a certificate for success.
    # $1 and $2 are expanded by the container shell, not the host shell.
    # shellcheck disable=SC2016
    raw=$(timeout 6 docker exec "$container" sh -c \
        'exec openssl s_client -connect "$1" -servername "$2" -showcerts -no_ign_eof </dev/null' \
        sh "127.0.0.1:$port" "$TLS_HOSTNAME") || return 1
    # Only the first PEM block is the server leaf; do not hash a chain member.
    leaf_fingerprint <<<"$raw"
}

wait_for_cert() {
    local container=$1 port=$2 expected=$3 current deadline=$((SECONDS + $4))
    while :; do
        if current=$(served_fingerprint "$container" "$port" 2>/dev/null) && [[ $current == "$expected" ]]; then
            return 0
        fi
        if (( SECONDS >= deadline )); then
            printf 'Expected live leaf: %s\nLast observed live leaf: %s\n' \
                "$expected" "${current:-unavailable}" >&2
            # Run one diagnostic handshake with its error stream visible, but
            # never change a failed verification into success from diagnostics.
            if [[ -z $current ]]; then served_fingerprint "$container" "$port" >&2 || true; fi
            return 1
        fi
        sleep 3
    done
}

reload_novnc_nginx() {
    local container=$1
    local -a nginx=(/opt/base/sbin/nginx -c /opt/base/etc/nginx/nginx.conf -g 'daemon off;')
    # Match the existing noVNC Dockerfile's certsmonitor override. Test the
    # candidate configuration before signaling the already-running master.
    timeout 15 docker exec "$container" "${nginx[@]}" -t &&
        timeout 15 docker exec "$container" "${nginx[@]}" -s reload
}

sync_target() {
    local container=$1 port=$2 root=$3 uid=$4 gid=$5 status backup='' observed staged
    [[ -d $root ]] || return 0
    if backup=$(sync_pair "$snapshot/chain" "$snapshot/key" "$root/certs" web-fullchain.pem web-privkey.pem "$uid" "$gid"); then
        printf 'Installed a verified TLS pair for %s.\n' "$container"
    else
        status=$?
        if (( status != 3 )); then
            notify_unraid alert 'Certificate install failed' "No success recorded for $container. Inspect files and any retained backup."
            return 1
        fi
    fi
    if ! grep -Fxq -- "$container" <<<"$running"; then
        printf '%s is stopped or absent; installed files will be used on startup.\n' "$container"
    elif ! observed=$(served_fingerprint "$container" "$port" 2>/dev/null) || [[ $observed != "$expected" ]]; then
        # Check the container sees the exact staged leaf before signaling nginx.
        # Never print key contents or request a reload for a different mount.
        if ! staged=$(timeout 6 docker exec "$container" cat /config/certs/web-fullchain.pem | leaf_fingerprint) || [[ $staged != "$expected" ]]; then
            notify_unraid alert 'noVNC cannot see the staged certificate' "Expected: $expected; in container: ${staged:-unavailable}. Check the /config mount and paths. No reload requested."
            return 1
        fi
        if [[ $NOVNC_RELOAD_MODE == graceful ]] && ! reload_novnc_nginx "$container"; then
            notify_unraid warning 'noVNC nginx reload command failed' 'See nginx output above; checking whether the watcher can complete the reload. No container restart was attempted.'
        fi
        if ! wait_for_cert "$container" "$port" "$expected" "$NOVNC_RELOAD_WAIT"; then
            notify_unraid alert 'noVNC did not serve the renewed cert' "Check nginx output on $container; the next sync will retry verification. Backup: ${backup:-none created this run}. No container restart was attempted."
            return 1
        fi
        notify_unraid normal 'TLS certificate verified' "$container is serving the renewed certificate."
    fi
    return 0
}

main() {
    local snapshot running expected rc=0 lock_owner
    # Restrict this host operator tool to trusted, non-symlink AppData and lock locations.
    umask 077
    if [[ ! -d $NOVNC_APPDATA ]]; then
        echo 'No configured Beyond Compare AppData directories; nothing to sync.'
        return
    fi
    [[ -n $TLS_HOSTNAME && $TLS_MIN_VALIDITY =~ ^[0-9]+$ && $NOVNC_RELOAD_WAIT =~ ^[0-9]+$ &&
       $NOVNC_PORT =~ ^[0-9]+$ && ! -L $TLS_LOCK_DIR ]] || return 1
    case "$NOVNC_RELOAD_MODE" in
        graceful|monitor) ;;
        *) echo 'NOVNC_RELOAD_MODE must be graceful or monitor.' >&2; return 1 ;;
    esac
    if [[ ! -d $TLS_LOCK_DIR ]]; then mkdir -m 0700 -- "$TLS_LOCK_DIR"; fi
    lock_owner=$(stat -c '%u:%a' -- "$TLS_LOCK_DIR")
    [[ $lock_owner == "$EUID:700" && ! -L $TLS_LOCK_DIR/sync.lock ]] || return 1
    exec 9> "$TLS_LOCK_DIR/sync.lock"
    flock -x 9
    running=$(docker ps --format '{{.Names}}')
    snapshot=$(mktemp -d)
    # Subshell limits cleanup lifetime and preserves the original exit status.
    (
        trap 'rm -rf -- "$snapshot"' EXIT
        if ! cp -L -- "$LE_LIVE_DIR/fullchain.pem" "$snapshot/chain" ||
           ! cp -L -- "$LE_LIVE_DIR/privkey.pem" "$snapshot/key" ||
           ! validate_pair "$snapshot/chain" "$snapshot/key" "$snapshot/leaf"; then
            notify_unraid alert 'TLS source validation failed' 'Check the chain, hostname, validity and key. No destinations changed.'
            exit 1
        fi
        expected=$(leaf_fingerprint -in "$snapshot/leaf") || exit 1
        sync_target "$NOVNC_CONTAINER" "$NOVNC_PORT" "$NOVNC_APPDATA" "$NOVNC_UID" "$NOVNC_GID" || rc=1
        exit "$rc"
    )
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi
