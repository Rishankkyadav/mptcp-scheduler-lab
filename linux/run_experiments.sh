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
for command in ip tc sysctl ss stat cksum awk flock python3 date; do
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
CONFIG_FILE="$PROJECT_DIR/configs/linux_testbed.yaml"
TRANSFER_TOOL="$PROJECT_DIR/linux/mptcp_transfer.py"

[[ -r "$CONFIG_FILE" ]] || fail "Missing experiment configuration: $CONFIG_FILE"
[[ -r "$TRANSFER_TOOL" ]] || fail "Missing MPTCP transfer tool: $TRANSFER_TOOL"
SUBFLOW_VERIFIER="$PROJECT_DIR/linux/verify_mptcp_capture.py"
[[ -r "$SUBFLOW_VERIFIER" ]] || fail "Missing MPTCP capture verifier: $SUBFLOW_VERIFIER"
[[ -f "$STATE_FILE" && ! -L "$STATE_FILE" ]] ||
  fail "No project ownership state; run setup_namespaces.sh first."
[[ "$(stat -c '%u:%a' "$RUNTIME_DIR")" == "0:700" ]] ||
  fail "Runtime directory must be root-owned with mode 700."
[[ "$(stat -c '%u:%a' "$STATE_FILE")" == "0:600" ]] ||
  fail "Ownership state must be root-owned with mode 600."

exec 9>"$RUNTIME_DIR/${PROJECT_KEY}-${OWNER_UID}.lock"
flock -n 9 || fail "Another setup, run, or teardown is active for this project." 6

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

[[ -e /proc/sys/net/mptcp/enabled ]] ||
  fail "The running kernel does not expose MPTCP."
for namespace in "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"; do
  [[ "$(ip netns exec "$namespace" sysctl -n net.mptcp.enabled)" == "1" ]] ||
    fail "MPTCP is not enabled in namespace $namespace."
done

RUN_ID="${1:-$(date -u +%Y%m%dT%H%M%SZ)}"
[[ "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ && "$RUN_ID" != "." && "$RUN_ID" != ".." ]] ||
  fail "Run ID may contain only letters, numbers, dots, underscores, and hyphens."
RESULTS_ROOT="$PROJECT_DIR/results/linux"
RUN_DIR="$RESULTS_ROOT/$RUN_ID"
mkdir -p "$RESULTS_ROOT"
mkdir "$RUN_DIR" || fail "Run directory already exists; choose a fresh run ID." 7
mkdir -p "$RUN_DIR"/{logs,raw,plots}

mapfile -t SETTINGS < <(python3 - "$CONFIG_FILE" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as config_file:
    config = json.load(config_file)
testbed = config["testbed"]
path1 = config["paths"]["path1"]
path2 = config["paths"]["path2"]
handoff = config["scenarios"]["handoff"]
burst = config["scenarios"]["burst_loss"]
progressive = config["scenarios"]["progressive_congestion"]
values = [
    testbed["server_address"], testbed["port"], testbed["transfer_bytes"],
    testbed["repetitions_per_scenario"],
    path1["router_client_interface"], path1["router_server_interface"],
    path1["delay_ms"], path1["rate_mbit"], path1["loss_percent"],
    path2["router_client_interface"], path2["router_server_interface"],
    path2["delay_ms"], path2["rate_mbit"], path2["loss_percent"],
    handoff["change_after_seconds"], handoff["degraded_path"],
    handoff["delay_ms"], handoff["rate_mbit"], handoff["loss_percent"],
    burst["change_after_seconds"], burst["impaired_path"],
    burst["duration_seconds"], burst["loss_percent"],
    progressive["change_every_seconds"], progressive["path"],
]
for value in values:
    print(value)
for step in progressive["steps"]:
    for key in ("delay_ms", "rate_mbit", "loss_percent"):
        print(step[key])
PY
)
[[ "${#SETTINGS[@]}" -eq 31 ]] ||
  fail "Could not read all experiment settings from $CONFIG_FILE."

SERVER_ADDRESS="${SETTINGS[0]}"
PORT="${SETTINGS[1]}"
TRANSFER_BYTES="${SETTINGS[2]}"
REPETITIONS="${SETTINGS[3]}"
PATH1_CLIENT_ROUTER="${SETTINGS[4]}"
PATH1_SERVER_ROUTER="${SETTINGS[5]}"
PATH1_DELAY="${SETTINGS[6]}"
PATH1_RATE="${SETTINGS[7]}"
PATH1_LOSS="${SETTINGS[8]}"
PATH2_CLIENT_ROUTER="${SETTINGS[9]}"
PATH2_SERVER_ROUTER="${SETTINGS[10]}"
PATH2_DELAY="${SETTINGS[11]}"
PATH2_RATE="${SETTINGS[12]}"
PATH2_LOSS="${SETTINGS[13]}"
HANDOFF_AFTER="${SETTINGS[14]}"
HANDOFF_PATH="${SETTINGS[15]}"
HANDOFF_DELAY="${SETTINGS[16]}"
HANDOFF_RATE="${SETTINGS[17]}"
HANDOFF_LOSS="${SETTINGS[18]}"
BURST_AFTER="${SETTINGS[19]}"
BURST_PATH="${SETTINGS[20]}"
BURST_DURATION="${SETTINGS[21]}"
BURST_LOSS="${SETTINGS[22]}"
PROGRESSIVE_INTERVAL="${SETTINGS[23]}"
PROGRESSIVE_PATH="${SETTINGS[24]}"

case "$HANDOFF_PATH" in path1|path2) ;; *) fail "Invalid handoff path in config." ;; esac
case "$BURST_PATH" in path1|path2) ;; *) fail "Invalid burst-loss path in config." ;; esac
case "$PROGRESSIVE_PATH" in path1|path2) ;; *) fail "Invalid progressive-congestion path in config." ;; esac
[[ "$REPETITIONS" =~ ^[1-9][0-9]*$ && "$TRANSFER_BYTES" =~ ^[1-9][0-9]*$ ]] ||
  fail "Transfer size and repetition count must be positive integers."
[[ "$PORT" =~ ^[1-9][0-9]*$ && "$PORT" -le 65535 ]] ||
  fail "Configured port must be in the range 1-65535."

if [[ -e /proc/sys/net/mptcp/scheduler ]]; then
  SCHEDULER="$(ip netns exec "$CLIENT_NS" sysctl -n net.mptcp.scheduler)"
  AVAILABLE_SCHEDULERS="$(ip netns exec "$CLIENT_NS" sysctl -n net.mptcp.available_schedulers)"
else
  SCHEDULER="kernel-built-in-default"
  AVAILABLE_SCHEDULERS="runtime-selector-not-exposed"
fi

SERVER_PID=
CLIENT_PID=
MONITOR_PID=
PROFILE_PID=
cleanup_processes() {
  local status=$?
  trap - EXIT
  for pid in "$MONITOR_PID" "$PROFILE_PID" "$CLIENT_PID" "$SERVER_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
  exit "$status"
}
trap cleanup_processes EXIT

configure_path() {
  local path="$1" delay="$2" rate="$3" loss="$4"
  local client_router server_router
  case "$path" in
    path1) client_router="$PATH1_CLIENT_ROUTER"; server_router="$PATH1_SERVER_ROUTER" ;;
    path2) client_router="$PATH2_CLIENT_ROUTER"; server_router="$PATH2_SERVER_ROUTER" ;;
    *) fail "Unknown path: $path" ;;
  esac
  ip netns exec "$ROUTER_NS" tc qdisc replace dev "$client_router" root netem \
    delay "${delay}ms" rate "${rate}mbit" loss "${loss}%"
  ip netns exec "$ROUTER_NS" tc qdisc replace dev "$server_router" root netem \
    delay "${delay}ms" rate "${rate}mbit" loss "${loss}%"
}

record_qdiscs() {
  local label="$1"
  {
    printf '\n=== %s %s ===\n' "$label" "$(date -Is)"
    ip netns exec "$ROUTER_NS" tc -s qdisc show
  } >>"$RUN_DIR/raw/qdisc_timeline.txt"
}

capture_snapshot() {
  local label="$1" destination="$2"
  {
    printf '=== %s %s ===\n' "$label" "$(date -Is)"
    for namespace in "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS"; do
      printf '\n--- namespace %s ---\n' "$namespace"
      ip -n "$namespace" -br address
      ip -n "$namespace" route
      ip -n "$namespace" -s link
      ip netns exec "$namespace" ip mptcp endpoint show
      ip netns exec "$namespace" ip mptcp limits show
      ip netns exec "$namespace" sysctl net.mptcp.enabled
    done
    printf '\n--- router qdiscs ---\n'
    ip netns exec "$ROUTER_NS" tc -s qdisc show
    printf '\n--- client MPTCP sockets ---\n'
    ip netns exec "$CLIENT_NS" ss -Mnti
  } >>"$destination" 2>&1
}

run_profile_changes() {
  local scenario="$1"
  case "$scenario" in
    handoff)
      sleep "$HANDOFF_AFTER"
      configure_path "$HANDOFF_PATH" "$HANDOFF_DELAY" "$HANDOFF_RATE" "$HANDOFF_LOSS"
      record_qdiscs "handoff-path-degraded"
      ;;
    burst_loss)
      sleep "$BURST_AFTER"
      if [[ "$BURST_PATH" == "path1" ]]; then
        configure_path path1 "$PATH1_DELAY" "$PATH1_RATE" "$BURST_LOSS"
      else
        configure_path path2 "$PATH2_DELAY" "$PATH2_RATE" "$BURST_LOSS"
      fi
      record_qdiscs "burst-loss-start"
      sleep "$BURST_DURATION"
      if [[ "$BURST_PATH" == "path1" ]]; then
        configure_path path1 "$PATH1_DELAY" "$PATH1_RATE" "$PATH1_LOSS"
      else
        configure_path path2 "$PATH2_DELAY" "$PATH2_RATE" "$PATH2_LOSS"
      fi
      record_qdiscs "burst-loss-end"
      ;;
    progressive_congestion)
      sleep "$PROGRESSIVE_INTERVAL"
      configure_path "$PROGRESSIVE_PATH" "${SETTINGS[25]}" "${SETTINGS[26]}" "${SETTINGS[27]}"
      record_qdiscs "progressive-congestion-step-1"
      sleep "$PROGRESSIVE_INTERVAL"
      configure_path "$PROGRESSIVE_PATH" "${SETTINGS[28]}" "${SETTINGS[29]}" "${SETTINGS[30]}"
      record_qdiscs "progressive-congestion-step-2"
      ;;
    path_asymmetry) ;;
    *) fail "Unknown scenario: $scenario" ;;
  esac
}

python3 - "$CONFIG_FILE" "$RUN_DIR/manifest.json" "$RUN_ID" "$PROJECT_DIR" \
  "$CLIENT_NS" "$ROUTER_NS" "$SERVER_NS" "$SCHEDULER" "$AVAILABLE_SCHEDULERS" <<'PY'
import json
import platform
import sys
from datetime import datetime, timezone

config_path, output_path, run_id, project_dir, client, router, server, scheduler, available = sys.argv[1:]
with open(config_path, encoding="utf-8") as config_file:
    config = json.load(config_file)
manifest = {
    "run_id": run_id,
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "project_path": project_dir,
    "host": {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "kernel": platform.platform(),
    },
    "namespaces": {"client": client, "router": router, "server": server},
    "scheduler_selected": scheduler,
    "available_schedulers": available,
    "scheduler_claim": "kernel-selected scheduler; no custom scheduler claimed",
    "configuration": config,
    "evidence_note": "MPTCP socket and simultaneous subflows must be verified from raw logs.",
}
with open(output_path, "w", encoding="utf-8") as manifest_file:
    json.dump(manifest, manifest_file, indent=2, sort_keys=True)
    manifest_file.write("\n")
PY
cp "$CONFIG_FILE" "$RUN_DIR/config.yaml"
{
  uname -a
  printf '\n'
  ip -Version
  tc -V
  ss -V
  python3 --version
  sysctl -n net.mptcp.enabled
  if [[ -e /proc/sys/net/mptcp/scheduler ]]; then
    sysctl net.mptcp.scheduler net.mptcp.available_schedulers
    ip netns exec "$CLIENT_NS" sysctl net.mptcp.scheduler
  else
    printf 'MPTCP scheduler: kernel-built-in-default; runtime selector not exposed\n'
  fi
  if command -v dpkg-query >/dev/null 2>&1; then
    dpkg-query -W -f='${binary:Package} ${Version}\n' iproute2 python3
  fi
} >"$RUN_DIR/logs/versions.txt" 2>&1
printf 'scenario,repetition,bytes,elapsed_seconds,goodput_mbps,socket_protocol,active_subflows,client_verification,server_verification,scheduler\n' \
  >"$RUN_DIR/raw/runs.csv"

for scenario in handoff burst_loss path_asymmetry progressive_congestion; do
  for ((repetition=1; repetition<=REPETITIONS; repetition++)); do
    run_key="${scenario}-${repetition}"
    client_output="$RUN_DIR/raw/${run_key}-client.json"
    server_output="$RUN_DIR/raw/${run_key}-server.json"
    client_error="$RUN_DIR/logs/${run_key}-client.stderr"
    server_error="$RUN_DIR/logs/${run_key}-server.stderr"

    configure_path path1 "$PATH1_DELAY" "$PATH1_RATE" "$PATH1_LOSS"
    configure_path path2 "$PATH2_DELAY" "$PATH2_RATE" "$PATH2_LOSS"
    record_qdiscs "${run_key}-initial"
    capture_snapshot "${run_key}-before" "$RUN_DIR/raw/${run_key}-state.txt"

    ip netns exec "$SERVER_NS" python3 "$TRANSFER_TOOL" server --port "$PORT" \
      >"$server_output" 2>"$server_error" &
    SERVER_PID=$!
    sleep 1
    kill -0 "$SERVER_PID" 2>/dev/null ||
      fail "MPTCP server did not start for $run_key; see $server_error."

    run_profile_changes "$scenario" >>"$RUN_DIR/logs/${run_key}-profile.log" 2>&1 &
    PROFILE_PID=$!
    ip netns exec "$CLIENT_NS" python3 "$TRANSFER_TOOL" client \
      --host "$SERVER_ADDRESS" --port "$PORT" --bytes "$TRANSFER_BYTES" \
      >"$client_output" 2>"$client_error" &
    CLIENT_PID=$!

    (
      while kill -0 "$CLIENT_PID" 2>/dev/null; do
        printf '\n=== %s %s ===\n' "$run_key" "$(date -Is)"
        ip netns exec "$CLIENT_NS" ss -Mnti
        sleep 0.25
      done
    ) >"$RUN_DIR/raw/${run_key}-subflows.txt" 2>&1 &
    MONITOR_PID=$!

    client_status=0
    wait "$CLIENT_PID" || client_status=$?
    CLIENT_PID=
    wait "$PROFILE_PID" || fail "Scenario impairment worker failed for $run_key."
    PROFILE_PID=
    kill "$MONITOR_PID" 2>/dev/null || true
    wait "$MONITOR_PID" 2>/dev/null || true
    MONITOR_PID=
    wait "$SERVER_PID" || fail "MPTCP server failed for $run_key; see $server_error."
    SERVER_PID=
    (( client_status == 0 )) ||
      fail "MPTCP client failed for $run_key; see $client_error."

    capture_snapshot "${run_key}-after" "$RUN_DIR/raw/${run_key}-state.txt"
    active_subflows="$(python3 "$SUBFLOW_VERIFIER" "$RUN_DIR/raw/${run_key}-subflows.txt")"
    python3 - "$client_output" "$server_output" "$RUN_DIR/raw/runs.csv" \
      "$scenario" "$repetition" "$SCHEDULER" "$active_subflows" <<'PY'
import csv
import json
import sys

client_path, server_path, summary_path, scenario, repetition, scheduler, active_subflows = sys.argv[1:]
with open(client_path, encoding="utf-8") as stream:
    client = json.load(stream)
with open(server_path, encoding="utf-8") as stream:
    server = json.load(stream)
if client.get("socket_protocol") != 262 or server.get("socket_protocol") != 262:
    raise SystemExit("Both endpoints must use IPPROTO_MPTCP; refusing to write a successful summary row.")
if client["bytes_sent"] != server["bytes_received"] or client["server_bytes_received"] != server["bytes_received"]:
    raise SystemExit("Client/server byte counts differ; refusing to write a successful summary row.")
active_subflows = int(active_subflows)
with open(summary_path, "a", newline="", encoding="utf-8") as stream:
    csv.writer(stream).writerow([
        scenario, repetition, client["bytes_sent"], client["elapsed_seconds"],
        client["goodput_mbps"], client["socket_protocol"], active_subflows,
        client["verification_method"], server["verification_method"], scheduler,
    ])
PY
    printf 'Completed %s; raw data: %s\n' "$run_key" "$RUN_DIR/raw"
  done
done

python3 - "$RUN_DIR/raw/runs.csv" "$RUN_DIR/summary.csv" <<'PY'
import csv
import statistics
import sys
from collections import defaultdict

runs_path, summary_path = sys.argv[1:]
groups = defaultdict(list)
with open(runs_path, newline="", encoding="utf-8") as stream:
    for row in csv.DictReader(stream):
        groups[row["scenario"]].append(row)
with open(summary_path, "w", newline="", encoding="utf-8") as stream:
    writer = csv.writer(stream)
    writer.writerow([
        "scenario", "runs", "bytes_per_run", "minimum_active_subflows", "mean_elapsed_seconds",
        "stdev_elapsed_seconds", "mean_goodput_mbps", "stdev_goodput_mbps",
    ])
    for scenario, rows in sorted(groups.items()):
        elapsed = [float(row["elapsed_seconds"]) for row in rows]
        goodput = [float(row["goodput_mbps"]) for row in rows]
        writer.writerow([
            scenario, len(rows), rows[0]["bytes"],
            min(int(row["active_subflows"]) for row in rows), statistics.mean(elapsed),
            statistics.stdev(elapsed) if len(elapsed) > 1 else 0.0,
            statistics.mean(goodput), statistics.stdev(goodput) if len(goodput) > 1 else 0.0,
        ])
PY

printf 'All configured MPTCP transfers completed. Inspect raw -subflows.txt and qdisc_timeline.txt before making any two-subflow or scheduler-performance claim.\n'
printf 'Run artifacts: %s\n' "$RUN_DIR"
