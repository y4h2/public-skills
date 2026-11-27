#!/bin/bash
# Run one command on a Runpod pod through the proxy SSH (ssh.runpod.io only gives a PTY, no exec/scp).
# usage: POD_SSH=<podid>-<hash>@ssh.runpod.io r.sh "command"
: "${POD_SSH:?set POD_SSH, e.g. <podid>-<hash>@ssh.runpod.io}"
printf '%s; echo; echo __END__; exit\n' "$1" | ssh -tt -o ConnectTimeout=15 -o LogLevel=ERROR -o StrictHostKeyChecking=accept-new -i ~/.ssh/id_ed25519 "$POD_SSH" 2>&1 \
  | sed -n '/^\x1b\[?2004l/,/__END__/p' | sed 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | grep -av __END__
