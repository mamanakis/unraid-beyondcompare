ARG BASE_IMAGE=ghcr.io/linuxserver/baseimage-kasmvnc:ubuntunoble
FROM ${BASE_IMAGE}

ARG DEBIAN_FRONTEND=noninteractive
ARG SCOOTER_GPG_FPR=""
ENV TITLE="Beyond Compare 5"

RUN set -eux && \
    if [ -z "${SCOOTER_GPG_FPR:-}" ]; then \
        echo 'ERROR: SCOOTER_GPG_FPR is required. Build from the repository root with --build-arg SCOOTER_GPG_FPR=$(cat .github/SCOOTER_GPG_FPR)' >&2; \
        exit 1; \
    fi && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get purge -y docker-compose-plugin && \
    apt-get -y --with-new-pkgs upgrade && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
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
    echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/scootersoftware.gpg] https://www.scootersoftware.com/debian/ bcompare5 non-free" \
        > /etc/apt/sources.list.d/scootersoftware.list && \
    wget -U "Mozilla/5.0" -qO /kclient/public/icon.png \
        "https://www.scootersoftware.com/images/media_BeyondCompareIcon512x512.png" && \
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
    apt-get clean; \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb /tmp/* /var/tmp/*

# Configure Openbox launch & disable plain-HTTP listener on port 3000 (HTTPS 3001 only)
RUN set -eux && \
    printf '#!/bin/bash\nexec /usr/bin/bcompare\n' > /defaults/autostart && \
    chmod +x /defaults/autostart && \
    printf '<?xml version="1.0" encoding="utf-8"?>\n<openbox_menu xmlns="http://openbox.org/3.4/menu">\n  <menu id="root-menu" label="MENU">\n    <item label="Beyond Compare 5" icon="/kclient/public/icon.png">\n      <action name="Execute"><command>/usr/bin/bcompare</command></action>\n    </item>\n  </menu>\n</openbox_menu>\n' > /defaults/menu.xml && \
    if [ -f /defaults/default.conf ]; then \
        sed -ri '/listen (\[::\]:)?3000/d' /defaults/default.conf; \
    fi && \
    mkdir -p /custom-cont-init.d && \
    printf '#!/bin/bash\nif [ -f /config/nginx/site-confs/default.conf ]; then\n  sed -ri "/listen (\\[::\\]:)?3000/d" /config/nginx/site-confs/default.conf\nfi\n' > /custom-cont-init.d/10-disable-http.sh && \
    chmod +x /custom-cont-init.d/10-disable-http.sh

EXPOSE 3001

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/bin/sh", "-c", "code=$(curl -ksS --max-time 3 -o /dev/null -w '%{http_code}' https://127.0.0.1:${CUSTOM_HTTPS_PORT:-3001}/) && [ -n \"${PASSWORD:-}\" ] && [ \"$code\" = 401 ]"]
