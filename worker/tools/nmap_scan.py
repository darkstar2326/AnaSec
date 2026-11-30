"""
Parameterized, connect-scan-only nmap wrapper for CTF recon against a
single host:port the operator already named in the UI. No sweep/range
scanning, no raw-socket SYN scans (container runs unprivileged).
"""
import re
import subprocess

from sandbox_guard import GuardError, guard_remote_target


def parse_target(target: str) -> tuple[str, str]:
    """'nc chall.example.org 1337' -> ('chall.example.org', '1337')"""
    m = re.search(r"([A-Za-z0-9.\-]+)\s+(\d+)", target)
    if not m:
        raise ValueError(f"Could not parse target: {target!r}")
    return m.group(1), m.group(2)


def run_scan(target: str) -> str:
    guard_remote_target(target)  # raises GuardError on private/loopback hosts
    host, port = parse_target(target)
    cmd = ["nmap", "-sT", "-sV", "-Pn", "-p", port, host]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return proc.stdout + proc.stderr


if __name__ == "__main__":
    import sys

    try:
        print(run_scan(sys.argv[1]))
    except GuardError as exc:
        print(f"[guard] blocked: {exc}")
