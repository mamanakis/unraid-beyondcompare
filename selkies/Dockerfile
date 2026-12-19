ARG BASE_IMAGE=ghcr.io/linuxserver/baseimage-selkies:debiantrixie
FROM ${BASE_IMAGE}

ARG DEBIAN_FRONTEND=noninteractive
ARG SCOOTER_GPG_FPR=""
ENV TITLE="Beyond Compare 5" \
    PIXELFLUX_WAYLAND=false \
    HARDEN_DESKTOP=true \
    DISABLE_SUDO=true \
    START_DOCKER=false \
    PELORUS=false \
    CUSTOM_USER=bcadmin

RUN set -eux && \
    if [ -z "${SCOOTER_GPG_FPR:-}" ]; then \
        echo 'ERROR: SCOOTER_GPG_FPR is required. Build from the repository root with --build-arg SCOOTER_GPG_FPR=$(cat .github/SCOOTER_GPG_FPR)' >&2; \
        exit 1; \
    fi && \
    apt-get -o APT::Update::Error-Mode=any update && \
    apt-get -y --with-new-pkgs upgrade && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
        libxcb-cursor0 \
        openssl \
        procps \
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
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

ARG BC_VERSION=""
ARG BC_DEB_SHA256=""
RUN set -eu; \
    if [ -n "$BC_VERSION" ] || [ -n "$BC_DEB_SHA256" ]; then \
        if [ -z "$BC_VERSION" ] || [ "${#BC_DEB_SHA256}" -ne 64 ]; then echo 'Pass both BC_VERSION and a 64-character BC_DEB_SHA256.' >&2; exit 1; fi; \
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
        if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then echo 'Expected exactly one bcompare archive.' >&2; exit 1; fi; \
        printf '%s  %s\n' "$BC_DEB_SHA256" "$1" | sha256sum -c - || exit 1; \
        apt-get install -y --no-install-recommends "$1" || exit 1; \
        cd /; \
    else \
        apt-get install -y --no-install-recommends bcompare || exit 1; \
    fi; \
    apt-get clean; \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb /tmp/* /var/tmp/*

RUN set -eu; \
    if [ -d /usr/share/selkies/www ]; then \
        wget -U 'Mozilla/5.0' -qO /usr/share/selkies/www/icon.png \
            https://www.scootersoftware.com/images/media_BeyondCompareIcon512x512.png; \
    fi

COPY --chmod=0755 root/defaults/autostart /defaults/autostart
COPY --chmod=0755 root/defaults/autostart /defaults/autostart_wayland
COPY --chmod=0755 root/usr/local/bin/bc-selkies-init /usr/local/bin/bc-selkies-init
COPY --chmod=0755 root/usr/local/bin/bc-selkies-health /usr/local/bin/bc-selkies-health

VOLUME /config
EXPOSE 3001
ENTRYPOINT ["/usr/local/bin/bc-selkies-init"]
HEALTHCHECK --interval=15s --timeout=5s --start-period=45s --retries=4 \
    CMD ["/usr/local/bin/bc-selkies-health"]
