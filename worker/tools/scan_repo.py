"""
Clones the target repo's PUBLISHED source into the per-job workspace and
runs semgrep + bandit over it — pure static analysis, no interaction with
the maintainer's live infrastructure, which is why this track doesn't
require repo ownership. Clone depth is capped and the repo is clamped to
/workspace/repo so nothing escapes the sandbox mount.
"""
import json
import subprocess

from sandbox_guard import GuardError, guard_repo_url

# Directories that are rarely worth scanning and can massively blow out
# semgrep's total runtime on repos that vendor dependencies or commit
# build output — excluded on top of semgrep's own .gitignore handling.
HEAVY_DIR_EXCLUDES = ["node_modules", "vendor", "dist", "build", ".git"]


def clone_repo(repo_url: str, dest: str = "/workspace/repo") -> str:
    guard_repo_url(repo_url)
    proc = subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, dest],
        capture_output=True,
        text=True,
        timeout=180,
    )
    return proc.stdout + proc.stderr


def run_semgrep(path: str = "/workspace/repo") -> dict:
    """
    Returns {"timed_out": bool, "output": <parsed JSON or raw text>}.
    Never raises on timeout — a slow/huge repo degrades to "semgrep didn't
    finish" rather than crashing the whole audit (which previously also
    skipped bandit entirely, since a semgrep timeout used to blow up
    audit() before bandit ever ran).

    `--timeout 90` is semgrep's PER-RULE timeout, not a global cap — with
    `--config auto` pulling the full multi-language rule registry, total
    runtime across many rules can still exceed even a generous outer
    limit on a large repo. `--timeout-threshold 3` skips a rule after 3
    per-file timeouts instead of retrying it indefinitely, which is the
    actual lever that bounds total runtime.

    `--jobs` and `--max-memory` are pinned rather than left to semgrep's
    defaults: by default semgrep auto-detects the HOST's CPU count for
    its parallelism (`docker run --cpus` throttles CPU time, it doesn't
    change how many cores the container sees), so on a multi-core host it
    can spawn far more parallel workers than this container's memory
    limit (pipeline.py's `--memory 2g`) can actually support, leading to
    an OOM SIGKILL before any real scan results come back. 2 jobs /
    1536MB leaves real headroom under that 2g container cap for git,
    python, and bandit's own overhead alongside semgrep.
    """
    cmd = [
        "semgrep", "--config", "auto", "--json",
        "--timeout", "90",
        "--timeout-threshold", "3",
        "--jobs", "2",
        "--max-memory", "1536",
    ]
    for d in HEAVY_DIR_EXCLUDES:
        cmd += ["--exclude", d]
    cmd.append(path)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=480)
        raw = proc.stdout or proc.stderr
        return {"timed_out": False, "output": _safe_json(raw)}
    except subprocess.TimeoutExpired:
        return {
            "timed_out": True,
            "output": {
                "note": "semgrep did not finish within 480s (large/complex repo) — "
                "results below are from bandit only, if any. This is an infra "
                "limit, not a finding about the repo's code.",
            },
        }


def run_bandit(path: str = "/workspace/repo") -> dict:
    try:
        proc = subprocess.run(
            ["bandit", "-r", "-f", "json", path],
            capture_output=True,
            text=True,
            timeout=240,
        )
        raw = proc.stdout or proc.stderr
        return {"timed_out": False, "output": _safe_json(raw)}
    except subprocess.TimeoutExpired:
        return {
            "timed_out": True,
            "output": {"note": "bandit did not finish within 240s."},
        }


def audit(repo_url: str) -> dict:
    clone_log = clone_repo(repo_url)
    # Each scanner runs independently — one timing out (or erroring) no
    # longer prevents the other's results from making it into the report.
    semgrep_result = run_semgrep()
    bandit_result = run_bandit()
    return {
        "clone_log": clone_log,
        "semgrep": semgrep_result["output"],
        "semgrep_timed_out": semgrep_result["timed_out"],
        "bandit": bandit_result["output"],
        "bandit_timed_out": bandit_result["timed_out"],
    }


def _safe_json(raw: str):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}


if __name__ == "__main__":
    import sys

    try:
        print(json.dumps(audit(sys.argv[1]), indent=2))
    except GuardError as exc:
        print(json.dumps({"guard_blocked": str(exc)}))
