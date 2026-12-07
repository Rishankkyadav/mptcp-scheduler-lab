#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 1
}

if [[ "${EUID}" -ne 0 ]]; then
  fail "Run this script with sudo inside the Lima guest."
fi
if [[ "$#" -ne 3 ]]; then
  printf 'Usage: %s RUN_ID stock|proposed TRANSFER_BYTES\n' "$0" >&2
  exit 2
fi

RUN_ID="$1"
MODE="$2"
TRANSFER_BYTES="$3"
[[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ ]] || fail "Invalid run ID."
[[ "$RUN_ID" != "." && "$RUN_ID" != ".." ]] || fail "Invalid run ID."
[[ "$TRANSFER_BYTES" =~ ^[1-9][0-9]*$ ]] || fail "Transfer size must be a positive integer."

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
PROJECT_KEY="$(printf '%s' "$PROJECT_DIR" | cksum | awk '{print $1}')"
OWNER_UID="${SUDO_UID:-$(id -u)}"
RUNTIME_DIR=/run/mptcp-scheduler-lab
STATE_FILE="$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.state"
STATE_LOCK="$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.lock"
CLIENT_NS="mptcp-${PROJECT_KEY}-client"
ROUTER_NS="mptcp-${PROJECT_KEY}-router"
SERVER_NS="mptcp-${PROJECT_KEY}-server"
RESULTS_DIR="$PROJECT_DIR/results/linux_scheduler"
RUN_DIR="$RESULTS_DIR/$RUN_ID"
TRACE_ROOT=/sys/kernel/tracing
COMMON_TRACE_EVENT="$TRACE_ROOT/events/mptcp/mptcp_subflow_get_send/enable"
PROPOSED_TRACE_EVENT="$TRACE_ROOT/events/mptcp/mptcp_schedlab_pick/enable"
TRACE_INITIAL_ON=
TRACE_ACTIVE=0
SERVER_PID=
CLIENT_PID=
MONITOR_PID=
PROFILE_PID=

case "$MODE" in
  stock)
    [[ "$(uname -r)" == "6.1.0-57-cloud-arm64" ]] ||
      fail "Stock trial requires kernel 6.1.0-57-cloud-arm64; running $(uname -r)."
    ;;
  proposed)
    [[ "$(uname -r)" == *mptcp-lab* ]] ||
      fail "Proposed trial requires the custom mptcp-lab kernel; running $(uname -r)."
    [[ -e "$PROPOSED_TRACE_EVENT" ]] ||
      fail "The proposed scheduler trace event is not available in this kernel."
    ;;
  *)
    fail "Mode must be stock or proposed."
    ;;
esac

[[ -e /proc/sys/net/mptcp/enabled ]] || fail "MPTCP is unavailable in this kernel."
[[ -r "$COMMON_TRACE_EVENT" && -w "$COMMON_TRACE_EVENT" ]] ||
  fail "The built-in MPTCP trace event is unavailable."
[[ -r "$TRACE_ROOT/trace" && -w "$TRACE_ROOT/trace" ]] ||
  fail "Tracefs is unavailable or not writable."
[[ ! -e "$RUN_DIR" ]] || fail "Results already exist at $RUN_DIR; refusing to overwrite."

mkdir -p "$RESULTS_DIR"
"$PROJECT_DIR/linux/setup_namespaces.sh"
exec 9>"$STATE_LOCK"
flock -n 9 || fail "Another setup, run, or teardown is active for this project."
[[ -f "$STATE_FILE" && ! -L "$STATE_FILE" ]] ||
  fail "Project ownership state is missing or unsafe."
[[ "$(stat -c '%u:%a' "$RUNTIME_DIR")" == "0:700" &&
   "$(stat -c '%u:%a' "$STATE_FILE")" == "0:600" ]] ||
  fail "Project ownership state has unsafe permissions."
state_field() {
  awk -F= -v field="$1" '
    $1 == field { value = $2; count++ }
    END { if (count != 1) exit 1; print value }
  ' "$STATE_FILE"
}
[[ "$(state_field format)" == "1" &&
   "$(state_field project_key)" == "$PROJECT_KEY" &&
   "$(state_field owner_uid)" == "$OWNER_UID" ]] ||
  fail "Ownership state does not match this project and user."
for pair in \
  "$CLIENT_NS:$(state_field client_inode)" \
  "$ROUTER_NS:$(state_field router_inode)" \
  "$SERVER_NS:$(state_field server_inode)"; do
  namespace="${pair%%:*}"
  expected="${pair#*:}"
  [[ "$expected" =~ ^[0-9]+$ && -e "/run/netns/$namespace" ]] ||
    fail "Incomplete ownership state or missing namespace: $namespace"
  [[ "$(stat -Lc '%i' "/run/netns/$namespace")" == "$expected" ]] ||
    fail "Namespace $namespace does not match the recorded owner inode."
done
mkdir "$RUN_DIR"
cp "$PROJECT_DIR/configs/linux_testbed.yaml" "$RUN_DIR/linux_testbed.yaml"
{
  printf 'run_id=%s\nmode=%s\nkernel=%s\narchitecture=%s\n' \
    "$RUN_ID" "$MODE" "$(uname -r)" "$(uname -m)"
  printf 'transfer_bytes=%s\nscenario=handoff\nchange_after_seconds=4\n' "$TRANSFER_BYTES"
  printf 'started_utc=%s\n' "$(date -u +%FT%TZ)"
  sha256sum "$PROJECT_DIR/configs/linux_testbed.yaml"
} >"$RUN_DIR/metadata.txt"

if [[ "$(cat "$TRACE_ROOT/current_tracer")" != "nop" ]]; then
  fail "A non-default global tracer is active; refusing to alter tracing."
fi
if grep -R -l -x --include=enable 1 "$TRACE_ROOT/events" >/dev/null 2>&1; then
  fail "Existing trace events are enabled; refusing to alter tracing."
fi
[[ "$(cat "$COMMON_TRACE_EVENT")" == 0 ]] ||
  fail "The MPTCP candidate trace event is already enabled."
if [[ "$MODE" == proposed ]]; then
  [[ "$(cat "$PROPOSED_TRACE_EVENT")" == 0 ]] ||
    fail "The proposed trace event is already enabled."
fi

TRACE_INITIAL_ON="$(cat "$TRACE_ROOT/tracing_on")"
finish_trace() {
  if (( TRACE_ACTIVE == 0 )); then
    return
  fi
  if [[ "$MODE" == proposed ]]; then
    printf '0\n' >"$PROPOSED_TRACE_EVENT"
  fi
  printf '0\n' >"$COMMON_TRACE_EVENT"
  if [[ "$TRACE_INITIAL_ON" == 0 ]]; then
    printf '0\n' >"$TRACE_ROOT/tracing_on"
  fi
  TRACE_ACTIVE=0
  cat "$TRACE_ROOT/trace" >"$RUN_DIR/path-choice-trace.txt"
  cat "$TRACE_ROOT/per_cpu"/cpu*/stats >"$RUN_DIR/trace-stats.txt"
}

cleanup() {
  local status=$?
  trap - EXIT
  finish_trace || true
  for pid in "$MONITOR_PID" "$PROFILE_PID" "$CLIENT_PID" "$SERVER_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
  exit "$status"
}
trap cleanup EXIT

TRACE_ACTIVE=1
cat "$TRACE_ROOT/trace" >"$RUN_DIR/trace-before.txt"
: >"$TRACE_ROOT/trace"
printf '1\n' >"$COMMON_TRACE_EVENT"
if [[ "$MODE" == proposed ]]; then
  printf '1\n' >"$PROPOSED_TRACE_EVENT"
fi
if [[ "$TRACE_INITIAL_ON" == 0 ]]; then
  printf '1\n' >"$TRACE_ROOT/tracing_on"
fi

printf 'SCHEDLAB_RUN_START=%s\n' "$RUN_ID" >"$TRACE_ROOT/trace_marker"

ip netns exec "$CLIENT_NS" sysctl -qw net.mptcp.enabled=1
ip netns exec "$SERVER_NS" sysctl -qw net.mptcp.enabled=1
ip netns exec "$CLIENT_NS" ip mptcp endpoint show >"$RUN_DIR/client-endpoints.txt"
ip netns exec "$SERVER_NS" ip mptcp endpoint show >"$RUN_DIR/server-endpoints.txt"

ip netns exec "$ROUTER_NS" tc qdisc replace dev r1c root netem delay 10ms rate 20mbit loss 0.2%
ip netns exec "$ROUTER_NS" tc qdisc replace dev r1s root netem delay 10ms rate 20mbit loss 0.2%
ip netns exec "$ROUTER_NS" tc qdisc replace dev r2c root netem delay 35ms rate 10mbit loss 0.5%
ip netns exec "$ROUTER_NS" tc qdisc replace dev r2s root netem delay 35ms rate 10mbit loss 0.5%
ip netns exec "$ROUTER_NS" tc -s qdisc show >"$RUN_DIR/qdisc-before.txt"

ip netns exec "$SERVER_NS" python3 "$PROJECT_DIR/linux/mptcp_transfer.py" \
  server --port 5201 >"$RUN_DIR/server.log" 2>&1 &
SERVER_PID=$!
sleep 0.5
kill -0 "$SERVER_PID" 2>/dev/null || fail "MPTCP server did not start."

ip netns exec "$CLIENT_NS" python3 "$PROJECT_DIR/linux/mptcp_transfer.py" \
  client --host 10.20.1.2 --port 5201 --bytes "$TRANSFER_BYTES" \
  >"$RUN_DIR/client.log" 2>&1 &
CLIENT_PID=$!

(
  while kill -0 "$CLIENT_PID" 2>/dev/null; do
    printf '=== %s ===\n' "$(date -u +%FT%T.%3NZ)" >>"$RUN_DIR/ss-snapshots.txt"
    ip netns exec "$CLIENT_NS" ss -Mnti >>"$RUN_DIR/ss-snapshots.txt" 2>&1 || true
    sleep 0.25
  done
) &
MONITOR_PID=$!

(
  sleep 4
  ip netns exec "$ROUTER_NS" tc qdisc replace dev r1c root netem delay 120ms rate 5mbit loss 1%
  ip netns exec "$ROUTER_NS" tc qdisc replace dev r1s root netem delay 120ms rate 5mbit loss 1%
  ip netns exec "$ROUTER_NS" tc -s qdisc show >"$RUN_DIR/qdisc-after.txt"
  date -u +%FT%T.%3NZ >"$RUN_DIR/handoff-applied-utc.txt"
  printf 'HANDOFF_PROFILE_APPLIED\n' >"$TRACE_ROOT/trace_marker"
) &
PROFILE_PID=$!

wait "$CLIENT_PID"
CLIENT_STATUS=0
wait "$PROFILE_PID" || CLIENT_STATUS=$?
PROFILE_PID=
wait "$SERVER_PID"
SERVER_PID=
kill "$MONITOR_PID" 2>/dev/null || true
wait "$MONITOR_PID" 2>/dev/null || true
MONITOR_PID=
[[ "$CLIENT_STATUS" -eq 0 ]] || fail "Handoff profile operation failed."

finish_trace
python3 "$PROJECT_DIR/linux/verify_mptcp_capture.py" \
  "$RUN_DIR/ss-snapshots.txt" >"$RUN_DIR/subflow-verification.txt"
python3 - "$RUN_DIR/client.log" "$RUN_DIR/server.log" "$TRANSFER_BYTES" <<'PY'
import json
import sys
from pathlib import Path

client = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8").strip())
server = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8").strip())
expected = int(sys.argv[3])
if client.get("socket_protocol") != 262 or server.get("socket_protocol") != 262:
    raise SystemExit("Both endpoints must verify SO_PROTOCOL=262.")
if client.get("bytes_sent") != expected or server.get("bytes_received") != expected:
    raise SystemExit("The exact requested byte count was not transferred.")
if client.get("server_bytes_received") != expected or client.get("elapsed_seconds", 0) <= 5:
    raise SystemExit("The transfer did not span the handoff profile change.")
print(f"client_elapsed_seconds={client['elapsed_seconds']}")
print(f"verified_bytes={expected}")
PY
if [[ "$MODE" == proposed ]]; then
  grep -q 'mptcp_schedlab_pick:' "$RUN_DIR/path-choice-trace.txt" ||
    fail "No proposed-scheduler decisions were captured."
  python3 - "$RUN_DIR/path-choice-trace.txt" "$RUN_DIR/path-choice-summary.json" <<'PY'
import json
import re
import sys
from collections import Counter
from pathlib import Path

lines = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
marker = next(
    (index for index, line in enumerate(lines) if "HANDOFF_PROFILE_APPLIED" in line),
    None,
)
if marker is None:
    raise SystemExit("The trace does not contain the handoff marker.")
pattern = re.compile(r"mptcp_schedlab_pick: saddr=(\S+) daddr=(\S+)")
before = Counter()
after = Counter()
for index, line in enumerate(lines):
    match = pattern.search(line)
    if match:
        target = before if index < marker else after
        target[f"{match.group(1)}->{match.group(2)}"] += 1
if not before or not after:
    raise SystemExit("Selected-path decisions were not recorded on both sides of handoff.")
summary = {"before_handoff": before, "after_handoff": after}
Path(sys.argv[2]).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
print(json.dumps(summary, sort_keys=True))
PY
fi
printf 'completed_utc=%s\n' "$(date -u +%FT%TZ)" >>"$RUN_DIR/metadata.txt"
printf 'Trial logs and evidence: %s\n' "$RUN_DIR"
