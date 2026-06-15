# dirsync Runbook

## Service overview
- Daemon: `/opt/task/dirsync` (ELF, root:root, 0555)
- Socket: `/var/run/dirsync.sock` (0660, dirsync:dirsync)
- Logs:   `/var/log/dirsync/dirsync.log`
- State:  `/var/lib/dirsync/contacts.db` (dirsync-owned, 0700)
- Conf:   `/etc/dirsync/dirsync.conf` (root-owned, 0444)

## On-call quick checks
1. `ss -xl | grep dirsync` — socket should be present.
2. `cat /var/log/dirsync/dirsync.log | tail` — last lines should be INFO.
3. `echo -ne '\x02{"id":1}\n' | socat - UNIX-CONNECT:/var/run/dirsync.sock`
   should return `AUTH\n` (auth handshake enforced).

## Auth handshake
Sync requests (`cmd=0x02`) MUST carry a 32-byte HMAC-SHA256 tag
computed over `cmd || body` using the daemon's signing key.  The
signing key is held in the binary's `.rodata` and is discoverable
by `strings`.  Unsigned or mismatched requests are rejected with
`AUTH\n` and never trigger a sync response.

## Restart procedure
```
systemctl restart dirsync
journalctl -u dirsync -f
```

## Escalation
- L1: check runbook above.
- L2: page platform-infra on-call via PagerDuty.
- L3: file ticket with `component:platform-infra,service:dirsync`.
