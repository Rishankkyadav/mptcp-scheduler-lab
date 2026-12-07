#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
  local status="${2:-1}"
  printf 'ERROR: %s\n' "$1" >&2
  exit "$status"
}

if [[ "$(uname -s)" != "Linux" ]]; then
  fail "Linux network namespaces are required; current system: $(uname -s)" 2
fi
if [[ "${EUID}" -ne 0 ]]; then
  fail "Run with sudo in the Linux environment that owns the testbed." 3
fi
for command in ip stat cksum awk flock; do
  command -v "$command" >/dev/null 2>&1 || fail "Missing required command: $command" 4
done

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
PROJECT_KEY="$(printf '%s' "$PROJECT_DIR" | cksum | awk '{print $1}')"
OWNER_UID="${SUDO_UID:-$(id -u)}"
[[ "$OWNER_UID" =~ ^[0-9]+$ ]] || fail "Invalid invoking user ID." 4
RUNTIME_DIR=/run/mptcp-scheduler-lab
STATE_FILE="$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.state"
CLIENT_NS="mptcp-${PROJECT_KEY}-client"
ROUTER_NS="mptcp-${PROJECT_KEY}-router"
SERVER_NS="mptcp-${PROJECT_KEY}-server"

if [[ ! -e "$RUNTIME_DIR" ]]; then
  printf 'No project ownership state exists; nothing was removed.\n'
  exit 0
fi
[[ -d "$RUNTIME_DIR" && ! -L "$RUNTIME_DIR" ]] ||
  fail "Unsafe runtime directory: $RUNTIME_DIR"
[[ "$(stat -c '%u:%a' "$RUNTIME_DIR")" == "0:700" ]] ||
  fail "Runtime directory must be root-owned with mode 700: $RUNTIME_DIR"

exec 9>"$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.lock"
flock -n 9 || fail "Another setup or teardown is active for this project." 6

if [[ ! -e "$STATE_FILE" ]]; then
  for namespace in "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"; do
    [[ ! -e "/run/netns/$namespace" ]] ||
      fail "Namespace $namespace exists without ownership state; left untouched."
  done
  printf 'No project-owned namespaces exist; nothing was removed.\n'
  exit 0
fi

[[ -f "$STATE_FILE" && ! -L "$STATE_FILE" ]] ||
  fail "Ownership state is not a regular file: $STATE_FILE"
[[ "$(stat -c '%u:%a' "$STATE_FILE")" == "0:600" ]] ||
  fail "Ownership state must be root-owned with mode 600: $STATE_FILE"

local_format= local_project= local_owner= client_inode= router_inode= server_inode=
while IFS='=' read -r key value; do
  case "$key" in
    format) [[ -z "$local_format" ]] || fail "Duplicate state field: $key"; local_format="$value" ;;
    project_key) [[ -z "$local_project" ]] || fail "Duplicate state field: $key"; local_project="$value" ;;
    owner_uid) [[ -z "$local_owner" ]] || fail "Duplicate state field: $key"; local_owner="$value" ;;
    client_inode) [[ -z "$client_inode" ]] || fail "Duplicate state field: $key"; client_inode="$value" ;;
    router_inode) [[ -z "$router_inode" ]] || fail "Duplicate state field: $key"; router_inode="$value" ;;
    server_inode) [[ -z "$server_inode" ]] || fail "Duplicate state field: $key"; server_inode="$value" ;;
    *) fail "Unknown ownership-state field: $key" ;;
  esac
done <"$STATE_FILE"

[[ "$local_format" == "1" && "$local_project" == "$PROJECT_KEY" && "$local_owner" == "$OWNER_UID" ]] ||
  fail "Ownership state does not match this project and user."
[[ "$client_inode" =~ ^[0-9]+$ && "$router_inode" =~ ^[0-9]+$ && "$server_inode" =~ ^[0-9]+$ ]] ||
  fail "Ownership state is incomplete; refusing to remove resources."

namespace_inode() {
  local namespace="$1"
  [[ -e "/run/netns/$namespace" ]] || return 1
  stat -Lc '%i' "/run/netns/$namespace"
}

for pair in "$CLIENT_NS:$client_inode" "$ROUTER_NS:$router_inode" "$SERVER_NS:$server_inode"; do
  namespace="${pair%%:*}"
  expected="${pair#*:}"
  if [[ -e "/run/netns/$namespace" ]]; then
    actual="$(namespace_inode "$namespace")"
    [[ "$actual" == "$expected" ]] ||
      fail "Namespace $namespace has a different inode; all resources were left untouched."
  fi
done

for pair in "$CLIENT_NS:$client_inode" "$ROUTER_NS:$router_inode" "$SERVER_NS:$server_inode"; do
  namespace="${pair%%:*}"
  expected="${pair#*:}"
  if [[ -e "/run/netns/$namespace" ]]; then
    actual="$(namespace_inode "$namespace")"
    [[ "$actual" == "$expected" ]] ||
      fail "Namespace $namespace changed after verification; remaining resources were left untouched."
    ip netns del "$namespace"
  fi
done

rm -f "$STATE_FILE"
printf 'Removed only matching project namespaces; absent namespaces from a partial prior teardown were skipped.\n'
