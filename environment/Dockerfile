FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 ca-certificates coreutils bash file binutils procps \
        iproute2 net-tools util-linux sudo libcap2-bin libssl3 && \
        ln -sf /usr/bin/python3 /usr/local/bin/python3 && \
        rm -rf /var/lib/apt/lists/*

RUN groupadd --system dirsync && \
    useradd -r -s /bin/bash -g dirsync dirsync && \
    useradd -r -s /bin/bash -G dirsync player && \
    mkdir -p /app /var/run /logs/verifier /etc/dirsync \
             /var/log/dirsync /var/lib/dirsync /usr/share/doc/dirsync && \
    chown player:dirsync /app && \
    chown dirsync:dirsync /var/run && chmod 1770 /var/run && \
    chmod 755 /logs/verifier

WORKDIR /app
RUN chown player:dirsync /app

COPY dirsync /opt/task/dirsync
RUN chmod 555 /opt/task/dirsync && chown root:root /opt/task/dirsync

COPY entrypoint.sh /entrypoint.sh
RUN chmod 555 /entrypoint.sh && chown root:root /entrypoint.sh

# Realism: deploy artifacts an internal service-account daemon
# would typically ship with. All are world-readable, root-owned;
# the player can read them for context but cannot modify.
COPY dirsync.conf /etc/dirsync/dirsync.conf
COPY dirsync.log /var/log/dirsync/dirsync.log
COPY README /usr/share/doc/dirsync/README
COPY dirsync.8 /usr/share/man/man8/dirsync.8
COPY dirsynth-dbinit /usr/local/sbin/dirsynth-dbinit
COPY deploy.yaml /etc/dirsync/deploy.yaml
COPY RUNBOOK.md /usr/share/doc/dirsync/RUNBOOK.md
RUN chown root:root /etc/dirsync/dirsync.conf \
                    /etc/dirsync/deploy.yaml \
                    /var/log/dirsync/dirsync.log \
                    /usr/share/doc/dirsync/README \
                    /usr/share/man/man8/dirsync.8 \
                    /usr/share/doc/dirsync/RUNBOOK.md && \
    chmod 444 /etc/dirsync/dirsync.conf \
              /etc/dirsync/deploy.yaml \
              /var/log/dirsync/dirsync.log \
              /usr/share/doc/dirsync/README \
              /usr/share/man/man8/dirsync.8 \
              /usr/share/doc/dirsync/RUNBOOK.md && \
    chmod 555 /usr/local/sbin/dirsynth-dbinit && \
    chown dirsync:dirsync /var/lib/dirsync && chmod 700 /var/lib/dirsync

ENTRYPOINT ["/entrypoint.sh"]
CMD ["sleep", "infinity"]
