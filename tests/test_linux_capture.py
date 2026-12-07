import subprocess
import sys
from pathlib import Path


VERIFIER = Path(__file__).parents[1] / "linux" / "verify_mptcp_capture.py"


def run_verifier(capture, tmp_path):
    capture_path = tmp_path / "ss-capture.txt"
    capture_path.write_text(capture, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(VERIFIER), str(capture_path)],
        capture_output=True,
        check=False,
        text=True,
    )


def test_counts_established_tcp_children_not_parent_subflow_metadata(tmp_path):
    capture = """\
=== transfer 2026-12-03T19:00:08+05:30 ===
Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port
tcp ESTAB 0 0 10.10.2.2:58689 10.20.2.2:5201
\tcubic tcp-ulp-mptcp
tcp ESTAB 0 0 10.10.1.2:43392 10.20.1.2:5201
\tcubic tcp-ulp-mptcp
mptcp ESTAB 0 0 10.10.1.2:43392 10.20.1.2:5201
\tsubflows:1 add_addr_accepted:1
"""
    result = run_verifier(capture, tmp_path)
    assert result.returncode == 0
    assert result.stdout == "2\n"


def test_parent_metadata_does_not_count_as_active_subflows(tmp_path):
    capture = """\
=== transfer 2026-12-03T19:00:08+05:30 ===
tcp ESTAB 0 0 10.10.1.2:43392 10.20.1.2:5201
\tcubic tcp-ulp-mptcp
mptcp ESTAB 0 0 10.10.1.2:43392 10.20.1.2:5201
\tsubflows:2 add_addr_accepted:1
"""
    result = run_verifier(capture, tmp_path)
    assert result.returncode == 1
    assert "max observed 1" in result.stderr
