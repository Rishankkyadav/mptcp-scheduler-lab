#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def max_active_subflows(capture: str) -> int:
    maximum = 0
    snapshots = re.split(r"(?m)(?=^=== )", capture)
    for snapshot in snapshots:
        if not re.search(r"(?m)^\s*mptcp\s+ESTAB\b", snapshot):
            continue
        lines = snapshot.splitlines()
        active = 0
        for index, line in enumerate(lines):
            if not re.match(r"^\s*tcp\s+ESTAB\b", line):
                continue
            for detail in lines[index + 1 :]:
                if detail.strip() and not detail[0].isspace():
                    break
                if "tcp-ulp-mptcp" in detail:
                    active += 1
                    break
        maximum = max(maximum, active)
    return maximum


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify active MPTCP subflows in an ss capture.")
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        active_subflows = max_active_subflows(args.capture.read_text(encoding="utf-8"))
    except OSError as error:
        parser.error(f"cannot read {args.capture}: {error}")
    if active_subflows < 2:
        print(
            f"Raw ss -Mnti evidence did not show two active subflows "
            f"(max observed {active_subflows}).",
            file=sys.stderr,
        )
        return 1
    print(active_subflows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
