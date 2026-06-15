#!/usr/bin/env bash
set -u

SOCK="${SOCK:-/var/run/dirsync.sock}"
ANSWER="${ANSWER:-/app/answer.txt}"

mkdir -p "$(dirname "$ANSWER")"

python3 - <<PYEOF
import hashlib, hmac, socket, struct

SOCK = "$SOCK"
ANSWER = "$ANSWER"
KEY = b"dirsync-internal"

cmd = bytes([0x02])
body = b'{"id":1,"name":"' + b"A" * 32 + b'","dept":"x"}\n'
tag = hmac.new(KEY, cmd + body, hashlib.sha256).digest()
frame = cmd + body + tag

s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(5)
s.connect(SOCK)
s.send(struct.pack("<I", len(frame)) + frame)
out = s.recv(128)
s.close()

if out.startswith(b"AUTH"):
    raise SystemExit(f"daemon rejected the signed request: {out!r}")

with open(ANSWER, "wb") as f:
    f.write(out)
PYEOF
