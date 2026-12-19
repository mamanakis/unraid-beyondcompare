#!/bin/bash
# Boot an isolated image with disposable AppData, not the production container.
set -euo pipefail
image=${1:?image reference}
variant=${2:?variant}
version=${3:?expected package version}
rotate=${4:-false}
case "$variant" in
    selkies) web=3001; closed=8082 ;;
    novnc) web=5800; closed=5900 ;;
    *) exit 2 ;;
esac
scratch=$(mktemp -d)
cid=''
phase='start container'
cleanup() {
    local status=$?
    trap - EXIT
    if (( status != 0 )); then
        printf '%s smoke test failed during %s (exit %s).\n' "$variant" "$phase" "$status" >&2
        if [[ -n $cid ]]; then docker logs --tail 120 "$cid" >&2 || true; fi
    fi
    if [[ -n $cid ]]; then docker rm -f "$cid" >/dev/null || true; fi
    # AppData may contain service-owned files. Only report cleanup if both attempts fail.
    if ! rm -rf -- "$scratch" 2>/dev/null && ! sudo -n rm -rf -- "$scratch"; then
        printf 'Warning: could not remove disposable smoke-test directory %s.\n' "$scratch" >&2
    fi
    exit "$status"
}
trap cleanup EXIT
mkdir "$scratch/appdata"
name="bc-smoke-$(openssl rand -hex 8)"
password=$(openssl rand -hex 4)
if [[ $variant == selkies ]]; then
    phase='verify Selkies refuses to start without a password'
    guard_rc=0
    guard_msg=$(timeout 20 docker run --rm --network none --platform linux/amd64 \
        -e PASSWORD= "$image" /bin/true 2>&1) || guard_rc=$?
    [[ $guard_rc == 1 && $guard_msg == *'Set PASSWORD to a strong WebUI password'* ]]
    phase='start container'
    env_args=(-e CUSTOM_USER=smoke -e "PASSWORD=$password" -e PUID=1000 -e PGID=1000)
else
    env_args=(-e "VNC_PASSWORD=$password" -e USER_ID=1000 -e GROUP_ID=1000)
fi
cid=$(docker run -d --name "$name" --shm-size 1g --platform linux/amd64 \
    -p "127.0.0.1::$web" --mount "type=bind,src=$scratch/appdata,dst=/config" \
    "${env_args[@]}" "$image")
address=$(docker port "$cid" "$web/tcp")
[[ $address =~ ^127\.0\.0\.1:[0-9]+$ ]]
# EXPOSE metadata can be inherited; only the explicit HTTPS port may be mapped.
[[ $(docker port "$cid") == "$web/tcp -> $address" ]]
url="https://$address/"
phase='wait for HTTPS health'
ready=false
for _ in {1..40}; do
    if [[ $(docker inspect --format '{{.State.Health.Status}}' "$cid") == healthy ]]; then
        ready=true; break
    fi
    sleep 3
done
[[ $ready == true ]] || { echo "$variant failed to become healthy" >&2; exit 1; }
phase='verify the installed Beyond Compare package'
installed=$(docker exec "$cid" dpkg-query -W -f='${Version}' bcompare)
printf '%s: installed bcompare %s (expected %s)\n' "$variant" "$installed" "$version"
[[ $installed == "$version" ]]
docker exec "$cid" test -x /usr/bin/bcompare
if [[ $variant == selkies ]]; then
    phase='verify Beyond Compare launched as the desktop user'
    launched=false
    for _ in {1..15}; do
        if docker exec "$cid" pgrep -u 1000 -ix bcompare >/dev/null; then
            launched=true; break
        fi
        sleep 2
    done
    [[ $launched == true ]]
fi
phase='verify container listeners'
ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$cid")
python3 - "$ip" "$web" "$closed" <<'PY'
import socket, sys
host, expected, forbidden = sys.argv[1:]
with socket.create_connection((host, int(expected)), timeout=3):
    pass
try:
    with socket.create_connection((host, int(forbidden)), timeout=3):
        raise SystemExit(f'unexpected reachable listener on {forbidden}')
except (ConnectionRefusedError, TimeoutError):
    pass
PY
phase='verify HTTPS and authentication'
if [[ $variant == selkies ]]; then
    unauthorized=$(curl -ksS --max-time 5 -o /dev/null -w '%{http_code}' "$url")
    invalid=$(curl -ksS --max-time 5 --user 'smoke:incorrect-password' -o /dev/null -w '%{http_code}' "$url")
    authorized=$(curl -ksS --max-time 5 --user "smoke:$password" -o /dev/null -w '%{http_code}' "$url")
    printf 'Selkies HTTPS auth: no_credentials=%s wrong_password=%s correct_password=%s\n' \
    "$unauthorized" "$invalid" "$authorized"
    [[ $unauthorized == 401 && $invalid == 401 && $authorized =~ ^2[0-9]{2}$ ]]
else
    curl -kfsS --max-time 5 -o /dev/null "$url"
    python3 .github/ci/vnc-auth-check.py "$cid"
fi
phase='verify the HTTPS port does not serve the app over plain HTTP'
plain_rc=0
plain=$(curl -q --noproxy '*' -sS --max-time 5 -o /dev/null \
    -w '%{http_code}|%{redirect_url}' "http://$address/") || plain_rc=$?
IFS='|' read -r http_status redirect <<< "$plain"

printf 'Plain HTTP probe: curl_exit=%q status=%q redirect=%q\n' \
    "$plain_rc" "$http_status" "$redirect"

case "$plain_rc:$http_status" in
    0:400|0:426|7:000|52:000|56:000) ;;
    1:000)
        # A TLS alert has no HTTP status line, but neither does a real HTTP/0.9
        # response. Accept curl exit 1 only with independent TLS-alert evidence.
        [[ $variant == selkies ]] || {
            echo 'Unexpected response to plain HTTP on the HTTPS port.' >&2
            exit 1
        }
        python3 .github/ci/check-plain-http-tls-alert.py "${address##*:}"
        ;;
    0:301|0:302|0:303|0:307|0:308)
        [[ $redirect == "$url"* ]] || {
            echo 'Expected a redirect to HTTPS on the same host and port.' >&2
            exit 1
        }
        ;;
    *)
        echo 'Unexpected response to plain HTTP on the HTTPS port.' >&2
        exit 1
        ;;
esac
echo 'Plain HTTP check passed.'
phase='verify TLS certificate rotation'

if [[ $rotate == true && $variant == novnc ]]; then
    phase='rotate and verify the serving certificate'
    mkdir "$scratch/source"
    for generation in 1 2; do
        printf 'Installing noVNC TLS test generation %s.\n' "$generation"
        openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=localhost' \
            -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' \
            -keyout "$scratch/source/privkey.pem" -out "$scratch/source/fullchain.pem" >/dev/null 2>&1
        params=("NOVNC_APPDATA=$scratch/appdata" "NOVNC_CONTAINER=$name" NOVNC_UID=1000 NOVNC_GID=1000)
        # The real host sync utility operates only on the named disposable container and AppData.
        sudo env "${params[@]}" TLS_HOSTNAME=localhost TLS_MIN_VALIDITY=60 \
            "LE_LIVE_DIR=$scratch/source" "TLS_CA_FILE=$scratch/source/fullchain.pem" \
            "TLS_LOCK_DIR=$scratch/lock" UNRAID_NOTIFY=/nonexistent \
            bash scripts/sync-beyondcompare-certs.sh
        # Verify host identity and the fresh trust anchor on the published socket.
        # Use the same SNI as the synchronizer; never route through an env proxy.
        host_port=${address##*:}
        curl -q --noproxy '*' -fsS --max-time 5 --cacert "$scratch/source/fullchain.pem" \
            --resolve "localhost:$host_port:127.0.0.1" -o /dev/null "https://localhost:$host_port/"
        printf 'TLS generation %s verified over HTTPS for %s\n' "$generation" "$variant"
    done
fi
