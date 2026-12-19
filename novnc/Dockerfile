ARG BASE_IMAGE=jlesage/baseimage-gui:ubuntu-24.04-v4
FROM ${BASE_IMAGE}

ARG DEBIAN_FRONTEND=noninteractive
ARG SCOOTER_GPG_FPR=""

# Enforce TLS on port 5800 and block unauthenticated external raw VNC (5900) by default
ENV APP_NAME="Beyond Compare 5" \
    SECURE_CONNECTION="1" \
    VNC_LOCALHOST_ONLY="1"

RUN set -eux && \
    if [ -z "${SCOOTER_GPG_FPR:-}" ]; then \
        echo 'ERROR: SCOOTER_GPG_FPR is required. Build from the repository root with --build-arg SCOOTER_GPG_FPR=$(cat .github/SCOOTER_GPG_FPR)' >&2; \
        exit 1; \
    fi && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        gnupg \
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
    echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/scootersoftware.gpg] https://www.scootersoftware.com/ bcompare4 non-free" \
        > /etc/apt/sources.list.d/scootersoftware.list && \
    wget -U "Mozilla/5.0" -qO /tmp/icon.png \
        "https://www.scootersoftware.com/images/media_BeyondCompareIcon512x512.png" && \
    install_app_icon.sh /tmp/icon.png && \
    apt-get purge -y --auto-remove wget gnupg && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

ARG BC_VERSION=""
ARG BC_DEB_SHA256=""
RUN set -eux && \
    apt-get update && \
    mv /var/log /var/log.bak && mkdir /var/log && \
    if [ -n "$BC_VERSION" ]; then \
        apt-get install -y --download-only --no-install-recommends "bcompare=${BC_VERSION}"; \
        DEB_FILE="$(ls /var/cache/apt/archives/bcompare_*.deb)"; \
        if [ -n "$BC_DEB_SHA256" ]; then \
            echo "${BC_DEB_SHA256}  ${DEB_FILE}" | sha256sum -c -; \
        fi; \
        apt-get install -y --no-install-recommends "$DEB_FILE"; \
    else \
        apt-get install -y --no-install-recommends bcompare; \
    fi && \
    rm -rf /var/log && mv /var/log.bak /var/log && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb /tmp/* /var/tmp/*

RUN printf '#!/bin/sh\nexport HOME=/config\nmkdir -p /config/.config/bcompare5\nexec /usr/bin/bcompare\n' > /startapp.sh && \
    chmod +x /startapp.sh

EXPOSE 5800

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/bin/bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/${WEB_LISTENING_PORT:-5800}"]