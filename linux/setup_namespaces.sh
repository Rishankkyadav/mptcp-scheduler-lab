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
  fail "Run with sudo in a disposable Linux VM or machine." 3
fi

for command in ip tc sysctl stat cksum awk flock; do
  command -v "$command" >/dev/null 2>&1 || fail "Missing required command: $command" 4
done
[[ -e /proc/sys/net/mptcp/enabled ]] ||
  fail "The running kernel was built without MPTCP support; no resources were changed." 5

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
PROJECT_KEY="$(printf '%s' "$PROJECT_DIR" | cksum | awk '{print $1}')"
OWNER_UID="${SUDO_UID:-$(id -u)}"
[[ "$OWNER_UID" =~ ^[0-9]+$ ]] || fail "Invalid invoking user ID." 4

RUNTIME_DIR=/run/mptcp-scheduler-lab
STATE_FILE="$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.state"
CLIENT_NS="mptcp-${PROJECT_KEY}-client"
ROUTER_NS="mptcp-${PROJECT_KEY}-router"
SERVER_NS="mptcp-${PROJECT_KEY}-server"
CLIENT_INODE=
ROUTER_INODE=
SERVER_INODE=
CREATED_NAMES=()
CREATED_INODES=()
STATE_CREATED=0

if [[ ! -e "$RUNTIME_DIR" ]]; then
  mkdir -m 700 "$RUNTIME_DIR"
fi
[[ -d "$RUNTIME_DIR" && ! -L "$RUNTIME_DIR" ]] ||
  fail "Unsafe runtime directory: $RUNTIME_DIR"
RUNTIME_OWNER_MODE="$(stat -c '%u:%a' "$RUNTIME_DIR")"
[[ "$RUNTIME_OWNER_MODE" == "0:700" ]] ||
  fail "Runtime directory must be root-owned with mode 700: $RUNTIME_DIR"

STATE_LOCK="$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.lock"
exec 9>"$STATE_LOCK"
flock -n 9 || fail "Another setup or teardown is active for this project." 6

namespace_inode() {
  local namespace="$1"
  [[ -e "/run/netns/$namespace" ]] || return 1
  stat -Lc '%i' "/run/netns/$namespace"
}

write_state() {
  local temporary
  temporary="$(mktemp "$STATE_FILE.XXXXXX")"
  chmod 600 "$temporary"
  {
    printf 'format=1\n'
    printf 'project_key=%s\n' "$PROJECT_KEY"
    printf 'owner_uid=%s\n' "$OWNER_UID"
    printf 'client_inode=%s\n' "$CLIENT_INODE"
    printf 'router_inode=%s\n' "$ROUTER_INODE"
    printf 'server_inode=%s\n' "$SERVER_INODE"
  } >"$temporary"
  mv -f "$temporary" "$STATE_FILE"
}

read_state() {
  [[ -f "$STATE_FILE" && ! -L "$STATE_FILE" ]] ||
    fail "Ownership state is not a regular file: $STATE_FILE"
  [[ "$(stat -c '%u:%a' "$STATE_FILE")" == "0:600" ]] ||
    fail "Ownership state must be root-owned with mode 600: $STATE_FILE"

  local key value
  local format= state_project= state_owner= state_client= state_router= state_server=
  while IFS='=' read -r key value; do
    case "$key" in
      format) [[ -z "$format" ]] || fail "Duplicate state field: $key"; format="$value" ;;
      project_key) [[ -z "$state_project" ]] || fail "Duplicate state field: $key"; state_project="$value" ;;
      owner_uid) [[ -z "$state_owner" ]] || fail "Duplicate state field: $key"; state_owner="$value" ;;
      client_inode) [[ -z "$state_client" ]] || fail "Duplicate state field: $key"; state_client="$value" ;;
      router_inode) [[ -z "$state_router" ]] || fail "Duplicate state field: $key"; state_router="$value" ;;
      server_inode) [[ -z "$state_server" ]] || fail "Duplicate state field: $key"; state_server="$value" ;;
      *) fail "Unknown ownership-state field: $key" ;;
    esac
  done <"$STATE_FILE"

  [[ "$format" == "1" && "$state_project" == "$PROJECT_KEY" && "$state_owner" == "$OWNER_UID" ]] ||
    fail "Ownership state does not match this project and user."
  [[ "$state_client" =~ ^[0-9]+$ && "$state_router" =~ ^[0-9]+$ && "$state_server" =~ ^[0-9]+$ ]] ||
    fail "Ownership state is incomplete; inspect resources manually and do not delete them automatically."
  CLIENT_INODE="$state_client"
  ROUTER_INODE="$state_router"
  SERVER_INODE="$state_server"
}

cleanup_partial_setup() {
  local status=$?
  trap - EXIT
  if (( status != 0 )); then
    local index namespace expected actual
    for ((index=${#CREATED_NAMES[@]}-1; index>=0; index--)); do
      namespace="${CREATED_NAMES[index]}"
      expected="${CREATED_INODES[index]:-}"
      if [[ -n "$expected" ]] && actual="$(namespace_inode "$namespace")" && [[ "$actual" == "$expected" ]]; then
        ip netns del "$namespace" || printf 'WARNING: could not remove owned namespace %s\n' "$namespace" >&2
      fi
    done
    if (( STATE_CREATED == 1 )) && [[ -e "$STATE_FILE" ]]; then
      rm -f "$STATE_FILE"
    fi
    printf 'Setup failed; any namespace without a matching recorded inode was left untouched.\n' >&2
  fi
}
trap cleanup_partial_setup EXIT

if [[ -e "$STATE_FILE" ]]; then
  read_state
  [[ "$(namespace_inode "$CLIENT_NS" || true)" == "$CLIENT_INODE" &&
     "$(namespace_inode "$ROUTER_NS" || true)" == "$ROUTER_INODE" &&
     "$(namespace_inode "$SERVER_NS" || true)" == "$SERVER_INODE" ]] ||
    fail "Ownership state does not match all namespaces; refusing to alter resources."
  printf 'The project-owned MPTCP namespaces already exist and are intact.\n'
  exit 0
fi

for namespace in "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"; do
  [[ ! -e "/run/netns/$namespace" ]] ||
    fail "Namespace name collision: $namespace exists without this project's ownership state."
done

STATE_CREATED=1
write_state

create_namespace() {
  local namespace="$1"
  ip netns add "$namespace"
  CREATED_NAMES+=("$namespace")
  local inode
  inode="$(namespace_inode "$namespace")" ||
    fail "Could not record the new namespace inode for $namespace; it was left untouched."
  CREATED_INODES+=("$inode")
  case "$namespace" in
    "$CLIENT_NS") CLIENT_INODE="$inode" ;;
    "$ROUTER_NS") ROUTER_INODE="$inode" ;;
    "$SERVER_NS") SERVER_INODE="$inode" ;;
  esac
  write_state
}

create_namespace "$CLIENT_NS"
create_namespace "$ROUTER_NS"
create_namespace "$SERVER_NS"

ip -n "$ROUTER_NS" link add r1c type veth peer name c1
ip -n "$ROUTER_NS" link add r2c type veth peer name c2
ip -n "$ROUTER_NS" link add r1s type veth peer name s1
ip -n "$ROUTER_NS" link add r2s type veth peer name s2
ip -n "$ROUTER_NS" link set c1 netns "$CLIENT_NS"
ip -n "$ROUTER_NS" link set c2 netns "$CLIENT_NS"
ip -n "$ROUTER_NS" link set s1 netns "$SERVER_NS"
ip -n "$ROUTER_NS" link set s2 netns "$SERVER_NS"

ip -n "$CLIENT_NS" addr add 10.10.1.2/24 dev c1
ip -n "$CLIENT_NS" addr add 10.10.2.2/24 dev c2
ip -n "$ROUTER_NS" addr add 10.10.1.1/24 dev r1c
ip -n "$ROUTER_NS" addr add 10.10.2.1/24 dev r2c
ip -n "$ROUTER_NS" addr add 10.20.1.1/24 dev r1s
ip -n "$ROUTER_NS" addr add 10.20.2.1/24 dev r2s
ip -n "$SERVER_NS" addr add 10.20.1.2/24 dev s1
ip -n "$SERVER_NS" addr add 10.20.2.2/24 dev s2

for namespace in "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"; do
  ip -n "$namespace" link set lo up
done
for interface in c1 c2; do ip -n "$CLIENT_NS" link set "$interface" up; done
for interface in s1 s2; do ip -n "$SERVER_NS" link set "$interface" up; done
for interface in r1c r2c r1s r2s; do ip -n "$ROUTER_NS" link set "$interface" up; done

ip -n "$CLIENT_NS" route add 10.20.1.0/24 via 10.10.1.1 dev c1
ip -n "$CLIENT_NS" route add 10.20.2.0/24 via 10.10.2.1 dev c2
ip -n "$SERVER_NS" route add 10.10.1.0/24 via 10.20.1.1 dev s1
ip -n "$SERVER_NS" route add 10.10.2.0/24 via 10.20.2.1 dev s2

for namespace in "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"; do
  ip netns exec "$namespace" sysctl -qw net.mptcp.enabled=1
done
ip netns exec "$ROUTER_NS" sysctl -qw net.ipv4.ip_forward=1

ip netns exec "$CLIENT_NS" ip mptcp limits set subflows 2 add_addr_accepted 2
ip netns exec "$CLIENT_NS" ip mptcp endpoint add 10.10.2.2 dev c2 subflow
ip netns exec "$SERVER_NS" ip mptcp limits set subflows 2 add_addr_accepted 2
ip netns exec "$SERVER_NS" ip mptcp endpoint add 10.20.2.2 dev s2 signal

ip netns exec "$ROUTER_NS" tc qdisc add dev r1c root netem delay 10ms rate 20mbit loss 0.2%
ip netns exec "$ROUTER_NS" tc qdisc add dev r2c root netem delay 35ms rate 10mbit loss 0.5%
ip netns exec "$ROUTER_NS" tc qdisc add dev r1s root netem delay 10ms rate 20mbit loss 0.2%
ip netns exec "$ROUTER_NS" tc qdisc add dev r2s root netem delay 35ms rate 10mbit loss 0.5%

printf 'Created project-owned namespaces:\n  client: %s\n  router: %s\n  server: %s\n' \
  "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"
printf 'Ownership state: %s\n' "$STATE_FILE"
printf 'The topology is configured; verify two active subflows before claiming testbed success.\n'
