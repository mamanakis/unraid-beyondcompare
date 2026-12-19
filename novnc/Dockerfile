ARG BASE_IMAGE=jlesage/baseimage-gui:ubuntu-26.04-v4
FROM ${BASE_IMAGE}

ARG DEBIAN_FRONTEND=noninteractive
ARG SCOOTER_GPG_FPR=""

# Enforce TLS on port 5800 and block unauthenticated external raw VNC (5900) by default
ENV APP_NAME="Beyond Compare 5" \
    SECURE_CONNECTION="1" \
    VNC_LOCALHOST_ONLY="1" \
    VNC_LISTENING_PORT="-1"

RUN set -eux && \
    if [ -z "${SCOOTER_GPG_FPR:-}" ]; then \
        echo 'ERROR: SCOOTER_GPG_FPR is required. Build from the repository root with --build-arg SCOOTER_GPG_FPR=$(cat .github/SCOOTER_GPG_FPR)' >&2; \
        exit 1; \
    fi && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
        netcat-openbsd \
        wget && \
    GNUPGHOME="$(mktemp -d)" && \
    export GNUPGHOME && \
    chmod 0700 "$GNUPGHOME" && \
    wget -U "Mozilla/5.0" -qO /tmp/scooter.asc \
        "https://www.scootersoftware.com/DEB-GPG-KEY-scootersoftware.asc" && \
    gpg --batch --quiet --import /tmp/scooter.asc && \
    ACTUAL_FPR="$(gpg --batch --with-colons --fingerprint | awk -F: '/^fpr:/ {print $10; exit}')" && \
    if [ "$ACTUAL_FPR" != "$SCOOTER_GPG_FPR" ]; then \
        echo "ERROR: Scooter Software GPG fingerprint mismatch! Expected ${SCOOTER_GPG_FPR}, got ${ACTUAL_FPR}" >&2; \
        exit 1; \
    fi && \
    install -m 0755 -d /etc/apt/keyrings && \
    gpg --batch --yes --export "$SCOOTER_GPG_FPR" > /etc/apt/keyrings/scootersoftware.gpg && \
    chmod 0644 /etc/apt/keyrings/scootersoftware.gpg && \
    rm -rf "$GNUPGHOME" /tmp/scooter.asc && \
    echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/scootersoftware.gpg] https://www.scootersoftware.com/debian/ bcompare5 non-free" \
        > /etc/apt/sources.list.d/scootersoftware.list && \
    wget -U "Mozilla/5.0" -qO /tmp/icon.png \
        "https://www.scootersoftware.com/images/media_BeyondCompareIcon512x512.png" && \
    install_app_icon.sh /tmp/icon.png && \
    apt-get purge -y --auto-remove wget gnupg && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

ARG BC_VERSION=""
ARG BC_DEB_SHA256=""
RUN set -eu; \
    if [ -n "$BC_VERSION" ] || [ -n "$BC_DEB_SHA256" ]; then \
        [ -n "$BC_VERSION" ] && [ "${#BC_DEB_SHA256}" -eq 64 ] || { echo 'Pass both BC_VERSION and a 64-character BC_DEB_SHA256.' >&2; exit 1; }; \
        case "$BC_DEB_SHA256" in *[!0-9a-f]*) echo 'BC_DEB_SHA256 must be lowercase hexadecimal.' >&2; exit 1 ;; esac; \
    fi; \
    apt-get -o APT::Update::Error-Mode=any update; \
    test ! -e /var/log.bak && test ! -L /var/log.bak || { echo "Unexpected /var/log.bak in base image." >&2; exit 1; }; \
    mv /var/log /var/log.bak; mkdir /var/log; \
    apt-get -o APT::Update::Error-Mode=any upgrade -y --no-install-recommends; \
    touch /etc/default/bcompare; \
    if [ -n "$BC_VERSION" ]; then \
        work="$(mktemp -d)"; \
        trap 'rm -rf -- "$work"' EXIT; \
        cd "$work"; \
        apt-get download "bcompare=${BC_VERSION}" || exit 1; \
        set -- ./bcompare_*.deb; \
        [ "$#" -eq 1 ] && [ -f "$1" ] || { echo 'Expected exactly one bcompare archive.' >&2; exit 1; }; \
        printf '%s  %s\n' "$BC_DEB_SHA256" "$1" | sha256sum -c - || exit 1; \
        apt-get install -y --no-install-recommends "$1" || exit 1; \
        cd /; \
    else \
        apt-get install -y --no-install-recommends bcompare || exit 1; \
    fi; \
    rm -rf /var/log; mv /var/log.bak /var/log; \
    apt-get clean; \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb /tmp/* /var/tmp/*

RUN printf '#!/bin/sh\nexport HOME=/config\nmkdir -p /config/.config/bcompare5\nexec /usr/bin/bcompare\n' > /startapp.sh && \
    chmod +x /startapp.sh

# Work around a stale nginx path in the base image's certificate monitor.
RUN set -eu; \
    monitor=/etc/services.d/certsmonitor/run; \
    grep -Eq '^[[:space:]]*/(usr/sbin|opt/base/sbin)/nginx -s reload[[:space:]]*$' "$monitor" \
        || { echo "Unexpected nginx reload command in $monitor" >&2; exit 1; }; \
    sed -Ei "s~^([[:space:]]*)/(usr/sbin|opt/base/sbin)/nginx -s reload[[:space:]]*$~\1/opt/base/sbin/nginx -c /opt/base/etc/nginx/nginx.conf -g 'daemon off;' -s reload~" "$monitor"

EXPOSE 5800

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/bin/sh", "-c", "[ -n \"${VNC_PASSWORD:-}\" ] && curl -kfsS --max-time 3 -o /dev/null https://127.0.0.1:${WEB_LISTENING_PORT:-5800}/"]
