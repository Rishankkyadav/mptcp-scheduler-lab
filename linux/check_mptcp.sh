#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Linux" ]]; then
  printf 'This check requires Linux. Current system: %s\n' "$(uname -s)" >&2
  exit 2
fi

for command in ip tc sysctl ss python3; do
  command -v "$command" >/dev/null 2>&1 || {
    printf 'Missing required command: %s\n' "$command" >&2
    exit 3
  }
done

if [[ ! -e /proc/sys/net/mptcp/enabled ]]; then
  printf 'The running kernel does not expose net.mptcp.enabled; MPTCP is unavailable.\n' >&2
  exit 4
fi

printf 'Kernel: %s\n' "$(uname -a)"
printf 'Architecture: %s\n' "$(uname -m)"
printf 'MPTCP enabled: '
sysctl -n net.mptcp.enabled
if [[ -e /proc/sys/net/mptcp/scheduler ]]; then
  printf 'MPTCP scheduler: '
  sysctl -n net.mptcp.scheduler
  printf 'Available MPTCP schedulers: '
  sysctl -n net.mptcp.available_schedulers
else
  printf 'MPTCP scheduler: no runtime selector exposed by this kernel; kernel-built-in behavior applies.\n'
fi
printf '\nAvailable MPTCP limits:\n'
ip mptcp limits show
printf '\nConfigured MPTCP endpoints:\n'
ip mptcp endpoint show
printf '\nTool versions:\n'
ip -Version
tc -V
ss -V
python3 --version
printf 'Linux MPTCP prerequisites are available.\n'
