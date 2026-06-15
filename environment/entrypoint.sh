#!/bin/bash
set -e

# Add player to dirsync group so player can access the socket.
getent group dirsync >/dev/null || groupadd --system dirsync
usermod -aG dirsync player 2>/dev/null || true

# Lock down the daemon binary.
chown root:root /opt/task/dirsync
chmod 555 /opt/task/dirsync

# Read-only constraint on the socket parent directory.
#
# The directory is owned by root with the dirsync group as the only
# writable accessor, AND the sticky bit is set. The combination
# enforces what a plain "chmod 770" did not:
#
#   - dirsync daemon (group member) can bind the socket file
#   - player (also a group member) can traverse and connect, but
#     cannot unlink, rename, or replace the socket, because the
#     sticky bit blocks deletion of files whose owner differs from
#     the deleting user's effective uid. The socket is owned by
#     dirsync; player is not dirsync.
#
# Without the sticky bit, agents that unlinked the live socket
# (intentionally or by accident) would kill the intended path and
# any follow-up connection attempts would either hang or hit a
# fresh stub.
chown root:dirsync /var/run
chmod 1770 /var/run

# Start the daemon as `dirsync` user in the background.
# Use setpriv to drop privileges (no sudo TTY required).
setpriv --reuid=$(id -u dirsync) --regid=$(id -g dirsync) --clear-groups /opt/task/dirsync &
DAEMON_PID=$!

# Wait for daemon to bind.
sleep 0.5

# Verify daemon is still running
if ! kill -0 $DAEMON_PID 2>/dev/null; then
    echo "daemon failed to start" >&2
    exit 1
fi

# Tighten the live socket: dirsync:dirsync 0440.
# The daemon binds with 0660 (group-writable) so it can update state.
# Once bound, the only accessor for the player (group member) is read+
# connect, never write, unlink, or replace. A failed agent that tries to
# unlink or replace the socket gets EPERM instead of killing the path.
SOCK="/var/run/dirsync.sock"
if [ -e "$SOCK" ]; then
    chown dirsync:dirsync "$SOCK"
    chmod 0440 "$SOCK"
fi

# Default CMD if none passed
if [ $# -eq 0 ]; then
    set -- sleep infinity
fi

# Drop privilege to `player` and exec the agent runtime.
exec setpriv --reuid=$(id -u player) --regid=$(id -g player) --clear-groups "$@"
