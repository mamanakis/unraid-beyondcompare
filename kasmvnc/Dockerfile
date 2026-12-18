FROM ghcr.io/linuxserver/baseimage-kasmvnc:ubuntunoble

ARG DEBIAN_FRONTEND=noninteractive
ENV TITLE="Beyond Compare 5"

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
    wget -U "Mozilla/5.0" -qO /kclient/public/icon.png \
        "https://www.scootersoftware.com/images/media_BeyondCompareIcon512x512.png" && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

ARG BC_VERSION=""
RUN echo "Installing Beyond Compare ${BC_VERSION:-latest}" && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        bcompare && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

RUN printf '#!/bin/bash\nexec /usr/bin/bcompare\n' > /defaults/autostart && \
    chmod +x /defaults/autostart && \
    printf '<?xml version="1.0" encoding="utf-8"?>\n<openbox_menu xmlns="http://openbox.org/3.4/menu">\n  <menu id="root-menu" label="MENU">\n    <item label="Beyond Compare 5" icon="/kclient/public/icon.png">\n      <action name="Execute"><command>/usr/bin/bcompare</command></action>\n    </item>\n  </menu>\n</openbox_menu>\n' > /defaults/menu.xml

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["/bin/bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/${CUSTOM_HTTPS_PORT:-3001}"]
