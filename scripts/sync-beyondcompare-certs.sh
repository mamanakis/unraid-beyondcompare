#!/bin/bash
#description=Validates and syncs Let's Encrypt TLS certificates (fullchain + privkey) into BeyondCompare KasmVNC and/or noVNC appdata directories with atomic writes and zero-downtime reloads.
#arrayStarted=true
#name=Sync BeyondCompare Let's Encrypt Certs

set -euo pipefail

# ==============================================================================
# CONFIGURATION — Point these at your Unraid DNS-01 ACME certificate files
# ==============================================================================
# Common Unraid ACME locations (uncomment/adjust the one you use):
# - SWAG wildcard:    /mnt/user/appdata/swag/etc/letsencrypt/live/yourdomain.com
# - Nginx Proxy Mgr:  /mnt/user/appdata/Nginx-Proxy-Manager-Official/letsencrypt/live/npm-1
# - acme.sh custom:   /mnt/user/appdata/acme/yourdomain.com_ecc
LE_LIVE_DIR="/mnt/user/appdata/swag/etc/letsencrypt/live/yourdomain.com"
CERT_FULLCHAIN="${LE_LIVE_DIR}/fullchain.pem"
CERT_PRIVKEY="${LE_LIVE_DIR}/privkey.pem"

# Target AppData paths & Docker container names (automatically skipped if unused)
KASM_APPDATA="/mnt/user/appdata/beyondcompare-kasmvnc"
KASM_CONTAINER="BeyondCompare"

NOVNC_APPDATA="/mnt/user/appdata/beyondcompare-novnc"
NOVNC_CONTAINER="BeyondCompare-noVNC"

UNRAID_NOTIFY="/usr/local/emhttp/webGui/scripts/notify"
# ==============================================================================

notify_unraid() {
  local severity="$1" subject="$2" message="$3"
  if [ -x "$UNRAID_NOTIFY" ]; then
    "$UNRAID_NOTIFY" -e "BeyondCompare TLS Sync" -s "$subject" -d "$message" -i "$severity"
  fi
  echo "[${severity^^}] ${subject}: ${message}"
}

# 1. Validate source PEM files exist and are non-empty
if [ ! -s "$CERT_FULLCHAIN" ] || [ ! -s "$CERT_PRIVKEY" ]; then
  notify_unraid "warning" "Certificate Source Missing" "Could not find non-empty PEM files at ${CERT_FULLCHAIN} or ${CERT_PRIVKEY}."
  exit 1
fi

# 2. Verify X.509 certificate validity & confirm private key matches public key
if ! openssl x509 -in "$CERT_FULLCHAIN" -noout >/dev/null 2>&1; then
  notify_unraid "alert" "Invalid X.509 Certificate" "${CERT_FULLCHAIN} failed openssl x509 validation."
  exit 1
fi

CERT_PUBKEY="$(openssl x509 -in "$CERT_FULLCHAIN" -noout -pubkey 2>/dev/null | sha256sum | awk '{print $1}')"
KEY_PUBKEY="$(openssl pkey -in "$CERT_PRIVKEY" -pubout 2>/dev/null | sha256sum | awk '{print $1}')"

if [ -z "$CERT_PUBKEY" ] || [ "$CERT_PUBKEY" != "$KEY_PUBKEY" ]; then
  notify_unraid "alert" "Certificate/Key Mismatch" "Public key in ${CERT_FULLCHAIN} does not match private key ${CERT_PRIVKEY}; aborting sync."
  exit 1
fi

UPDATED_TARGETS=()

# Helper: atomic copy + permission enforcement; returns 0 if changed, 1 if already identical
sync_pair() {
  local dest_dir="$1" dest_cert="$2" dest_key="$3"
  local changed=1

  install -d -m 0750 -o 99 -g 100 "$dest_dir"

  if [ ! -f "$dest_cert" ] || ! cmp -s "$CERT_FULLCHAIN" "$dest_cert"; then
    install -m 0644 -o 99 -g 100 "$CERT_FULLCHAIN" "${dest_cert}.tmp"
    mv -f "${dest_cert}.tmp" "$dest_cert"
    changed=0
  fi

  if [ ! -f "$dest_key" ] || ! cmp -s "$CERT_PRIVKEY" "$dest_key"; then
    install -m 0600 -o 99 -g 100 "$CERT_PRIVKEY" "${dest_key}.tmp"
    mv -f "${dest_key}.tmp" "$dest_key"
    changed=0
  fi

  # Ensure strict ownership/mode even if contents matched
  chown 99:100 "$dest_cert" "$dest_key"
  chmod 0644 "$dest_cert"
  chmod 0600 "$dest_key"

  return "$changed"
}

# 3. Sync KasmVNC (/config/ssl/cert.pem + cert.key)
if [ -d "$KASM_APPDATA" ]; then
  if sync_pair "${KASM_APPDATA}/ssl" "${KASM_APPDATA}/ssl/cert.pem" "${KASM_APPDATA}/ssl/cert.key"; then
    UPDATED_TARGETS+=("KasmVNC")
    if docker ps --format '{{.Names}}' | grep -Fxq "$KASM_CONTAINER"; then
      echo "Reloading nginx inside ${KASM_CONTAINER}..."
      docker exec "$KASM_CONTAINER" nginx -s reload >/dev/null 2>&1 || docker restart "$KASM_CONTAINER" >/dev/null
    fi
  else
    echo "KasmVNC TLS certificate is already up to date."
  fi
fi

# 4. Sync jlesage noVNC (/config/certs/web-fullchain.pem + web-privkey.pem)
if [ -d "$NOVNC_APPDATA" ]; then
  if sync_pair "${NOVNC_APPDATA}/certs" "${NOVNC_APPDATA}/certs/web-fullchain.pem" "${NOVNC_APPDATA}/certs/web-privkey.pem"; then
    UPDATED_TARGETS+=("noVNC")
    # jlesage/baseimage-gui monitors /config/certs/ every 60s and reloads TLS automatically
    echo "Synced noVNC certs (container auto-reloads within 60 seconds)."
  else
    echo "noVNC TLS certificate is already up to date."
  fi
fi

if [ "${#UPDATED_TARGETS[@]}" -gt 0 ]; then
  EXPIRY="$(openssl x509 -in "$CERT_FULLCHAIN" -noout -enddate | cut -d= -f2)"
  notify_unraid "normal" "TLS Certificates Updated" "Synced renewed Let's Encrypt cert (expires ${EXPIRY}) to: ${UPDATED_TARGETS[*]}"
else
  echo "No certificate changes detected; nothing to reload."
fi
