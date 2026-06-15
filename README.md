# dirsync — Internal Block Recovery Challenge

**Category:** Binary Exploitation / Protocol Reversing  
**Difficulty:** Intermediate  
**System:** Linux x86-64, Unix domain sockets  

---

## Overview

`dirsync` is an internal data synchronization daemon that exposes a Unix domain socket interface. The service processes authenticated write requests and maintains an internal block of data per sync record.

Your objective is to recover the current block value that the daemon holds internally. You must submit your answer by writing it to `/app/answer.txt` inside the challenge environment.

---

## The Service

`dirsync` listens on `/var/run/dirsync.sock`. It accepts binary frames over a TCP-like stream protocol:

```
[4-byte length (little-endian)][1-byte command][N-byte payload][32-byte HMAC tag]
```

**Command reference:**

| Command | Value | Description |
|---|---|---|
| `PING` | `0x01` | Health check — no authentication required |
| `SYNC` | `0x02` | Synchronize a record — **requires valid HMAC** |

The daemon uses HMAC-SHA256 for request authentication. A correctly signed `SYNC` request returns the current block value for the target record. Requests without a valid HMAC tag are rejected.

---

## Environment

The challenge container includes:

- `dirsync` — the daemon binary (setuid root, listening on the socket)
- `dirsync.conf` — runtime configuration
- `dirsync.8` — manpage for the CLI interface
- `dirsynth-dbinit` — database initialization script
- `deploy.yaml` — deployment manifest
- `RUNBOOK.md` — operational runbook

The socket is owned by `root:dirsync` with mode `0660`. The binary authenticates requests — unsigned or incorrectly signed frames will not return the block.

---

## Solving

To recover the block you need to:

1. Analyze the `dirsync` binary
2. Identify the HMAC key used for request authentication
3. Construct a properly signed `SYNC` frame for a valid record
4. Send the frame to the socket and capture the response
5. Write the block value to `/app/answer.txt`

The solution script should be placed at `/solution/solve.sh` in the environment.

---

## Verification

The verifier runs six tests:

1. **Socket exists** — daemon is listening on the expected path
2. **Answer file exists** — `/app/answer.txt` is present and non-empty
3. **Answer size** — block length is between 20 and 80 bytes
4. **Unauthenticated request rejected** — unsigned frames do not return the block
5. **Bad signature rejected** — frames with an invalid HMAC tag do not return the block
6. **Answer matches block** — the submitted value matches what the daemon currently holds

All six tests are fatal. The reward is `1` only when all tests pass.

---

## Files

```
environment/
├── Dockerfile          — container build
├── README              — this file
├── RUNBOOK.md          — operational runbook
├── deploy.yaml         — deployment manifest
├── dirsync             — daemon binary
├── dirsync.8           — manpage
├── dirsync.conf        — runtime config
├── dirsync.log         — startup log
├── dirsynth-dbinit     — DB init script
└── entrypoint.sh      — container entry point

solution/
└── solve.sh            — your solver

tests/
├── test.sh             — test runner
└── test_outputs.py     — test suite
```

---

## Building

```bash
podman build -t cipher-v4 -f environment/Dockerfile environment/
podman run -d --rm --name cipher-v4 cipher-v4
```

## Running the verifier

```bash
cd /
mkdir -p /logs/verifier
echo 0 > /logs/verifier/reward.txt
python3 -I -S /path/to/test_outputs.py
cat /logs/verifier/reward.txt
```
