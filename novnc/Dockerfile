FROM jlesage/baseimage-gui:ubuntu-24.04-v4

ARG DEBIAN_FRONTEND=noninteractive
ENV APP_NAME="Beyond Compare 5"

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        gnupg2 \
        wget && \
    install -m 0755 -d /etc/apt/keyrings && \
    wget -U "Mozilla/5.0" -qO- "https://www.scootersoftware.com/DEB-GPG-KEY-scootersoftware.asc" \
        | gpg --dearmor -o /etc/apt/keyrings/scootersoftware.gpg && \
    chmod a+r /etc/apt/keyrings/scootersoftware.gpg && \
    echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/scootersoftware.gpg] https://www.scootersoftware.com/ bcompare4 non-free" \
        > /etc/apt/sources.list.d/scootersoftware.list && \
    wget -U "Mozilla/5.0" -qO /tmp/icon.png \
        "https://www.scootersoftware.com/images/media_BeyondCompareIcon512x512.png" && \
    install_app_icon.sh /tmp/icon.png && \
    apt-get purge -y --auto-remove wget gnupg2 && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

ARG BC_VERSION=""
RUN echo "Installing Beyond Compare ${BC_VERSION:-latest}" && \
    apt-get update && \
    # jlesage baseimage restricts /var/log symlinks/permissions; temporarily swap /var/log so bcompare postinst succeeds
    mv /var/log /var/log.bak && mkdir /var/log && \
    apt-get install -y --no-install-recommends bcompare && \
    rm -rf /var/log && mv /var/log.bak /var/log && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

RUN printf '#!/bin/sh\nexport HOME=/config\nmkdir -p /config/.config/bcompare5\nexec /usr/bin/bcompare\n' > /startapp.sh && \
    chmod +x /startapp.sh

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/bin/bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/${WEB_LISTENING_PORT:-5800}"]
