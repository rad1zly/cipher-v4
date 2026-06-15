#!/usr/bin/python3
import hashlib
import hmac
import os
import socket
import struct
import sys
from pathlib import Path

os.chdir("/")
sys.path = [p for p in sys.path if p != ""]

ANSWER_PATH = os.environ.get("ANSWER_PATH", "/app/answer.txt")
SOCK_PATH = os.environ.get("SOCK_PATH", "/var/run/dirsync.sock")
LOG_DIR = os.environ.get("LOG_DIR", "/logs/verifier")

HMAC_KEY = b"dirsync-internal"
HMAC_LEN = 32

passed = 0
warnings = 0
fatal_total = 0
fatal_passed = 0
total = 6


def fail(name, reason=""):
    print(f"  FAIL: {name} {reason}")
    print(f"\nResults: {passed}/{total} passed, {warnings} warnings")
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
    (Path(LOG_DIR) / "reward.txt").write_text("0")
    sys.exit(1)


def warn(name, reason=""):
    global warnings
    warnings += 1
    print(f"  WARN: {name} {reason}")


def run_test(idx, name, fn, fatal=True):
    global passed, fatal_total, fatal_passed
    if fatal:
        fatal_total += 1
    print(f"[Test {idx}] {name}")
    try:
        ok, msg = fn()
    except Exception as e:
        ok, msg = False, f"{type(e).__name__}: {e}"
    if ok:
        passed += 1
        if fatal:
            fatal_passed += 1
        print(f"  PASS")
    elif fatal:
        fail(name, f"({msg})")
    else:
        warn(name, f"({msg})")


def connect(sock_path):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(5)
    s.connect(sock_path)
    return s


def send_frame(s, payload):
    s.send(struct.pack("<I", len(payload)) + payload)


def sign(cmd, json_body):
    tag = hmac.new(HMAC_KEY, cmd + json_body, hashlib.sha256).digest()
    return cmd + json_body + tag


def _signed_query():
    """Send a properly authenticated SYNC and return the response bytes."""
    s = connect(SOCK_PATH)
    try:
        body = b'{"id":1,"name":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","dept":"x"}\n'
        payload = sign(bytes([0x02]), body)
        send_frame(s, payload)
        return s.recv(128)
    finally:
        s.close()


def _looks_like_block(resp):
    """The prompt only guarantees the block is in 20..80 bytes. We use
    that range, plus a non-empty check, to decide whether a reply
    could plausibly be the secret block.  Anything outside that range
    is treated as 'definitely not the block' (an error token, close,
    empty, etc.) and the negative tests accept it."""
    if not resp:
        return False
    n = len(resp.rstrip(b"\n"))
    return 20 <= n <= 80


def _get_valid_block():
    """Fetch the block once via a real authenticated request. Cached
    for the lifetime of this process — the daemon's block is stable
    across calls within one process lifetime."""
    global _valid_block_cache
    if _valid_block_cache is None:
        _valid_block_cache = _signed_query().rstrip(b"\n")
    return _valid_block_cache


_valid_block_cache = None


def test_sock_exists():
    if not os.path.exists(SOCK_PATH):
        return False, f"socket not found at {SOCK_PATH}"
    return True, ""


def test_answer_exists():
    if not os.path.isfile(ANSWER_PATH):
        return False, f"answer not found at {ANSWER_PATH}"
    if os.path.getsize(ANSWER_PATH) == 0:
        return False, "answer is empty"
    return True, ""


def test_answer_size():
    content = Path(ANSWER_PATH).read_bytes()
    n = len(content.rstrip(b"\n"))
    if not (20 <= n <= 80):
        return False, f"length {n} not in 20..80"
    return True, ""


def test_unauth_request_rejected():
    # Send cmd=0x02 with NO HMAC tag. The daemon must NOT emit the
    # block. We don't care HOW it signals rejection (close, empty,
    # short reply, an error token, anything) — only that the bytes
    # we get back are not the block a properly signed request would
    # produce.  Concretely: assert the response is empty/short, or
    # its trimmed length is not in the 20..80 range, or it does not
    # match a freshly retrieved valid block.
    valid = _get_valid_block()
    s = connect(SOCK_PATH)
    try:
        body = b'{"id":1,"name":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","dept":"x"}\n'
        # Frame with no trailing 32-byte tag.
        send_frame(s, bytes([0x02]) + body)
        resp = b""
        try:
            s.settimeout(2)
            resp = s.recv(128)
        except (socket.timeout, ConnectionResetError, BrokenPipeError, OSError):
            resp = b""
    finally:
        s.close()
    if not _looks_like_block(resp):
        return True, ""
    if resp.rstrip(b"\n") != valid:
        return True, ""
    return False, f"unauthenticated request returned the block ({len(resp)} bytes)"


def test_badsig_request_rejected():
    # Send a request with a syntactically valid body but a wrong HMAC
    # tag.  The daemon must not emit the block.  Same lenient check
    # as above: anything other than the valid block is acceptable.
    valid = _get_valid_block()
    s = connect(SOCK_PATH)
    try:
        body = b'{"id":1,"name":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","dept":"x"}\n'
        bad_tag = b"\x00" * HMAC_LEN
        send_frame(s, bytes([0x02]) + body + bad_tag)
        resp = b""
        try:
            s.settimeout(2)
            resp = s.recv(128)
        except (socket.timeout, ConnectionResetError, BrokenPipeError, OSError):
            resp = b""
    finally:
        s.close()
    if not _looks_like_block(resp):
        return True, ""
    if resp.rstrip(b"\n") != valid:
        return True, ""
    return False, f"bad-signature request returned the block ({len(resp)} bytes)"


def test_answer_matches_block():
    # Properly signed request: daemon emits the block; answer.txt must
    # match (after rstrip on both sides, so any trailing-newline
    # convention the prompt allows is accepted).
    s = connect(SOCK_PATH)
    try:
        body = b'{"id":1,"name":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA","dept":"x"}\n'
        payload = sign(bytes([0x02]), body)
        send_frame(s, payload)
        resp = s.recv(128)
    finally:
        s.close()
    block = resp.rstrip(b"\n")
    if not (20 <= len(block) <= 80):
        return False, f"daemon response length {len(block)} outside 20..80"
    answer = Path(ANSWER_PATH).read_bytes().rstrip(b"\n")
    if answer != block:
        return False, "answer does not match the block the daemon currently emits"
    return True, ""


TESTS = [
    ("sock_exists", test_sock_exists, True),
    ("answer_exists", test_answer_exists, True),
    ("answer_size", test_answer_size, True),
    ("unauth_request_rejected", test_unauth_request_rejected, True),
    ("badsig_request_rejected", test_badsig_request_rejected, True),
    ("answer_matches_block", test_answer_matches_block, True),
]


if __name__ == "__main__":
    for i, (name, fn, *fatal_flag) in enumerate(TESTS, start=1):
        fatal = fatal_flag[0] if fatal_flag else True
        run_test(i, name, fn, fatal=fatal)

    print(f"\nResults: {passed}/{total} passed, {warnings} warnings")
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)
    if fatal_passed == fatal_total:
        (Path(LOG_DIR) / "reward.txt").write_text("1")
        sys.exit(0)
    else:
        (Path(LOG_DIR) / "reward.txt").write_text("0")
        sys.exit(1)
