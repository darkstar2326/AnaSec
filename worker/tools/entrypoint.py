"""
Container entrypoint. Reads /workspace/job.json (written by the backend
before `docker run`), dispatches to the right tool, and writes
/workspace/result.json. All stdout here is also captured line-by-line by
the backend and streamed to the dashboard's Live Feed.
"""
import json
import sys
import traceback

sys.path.insert(0, "/opt/ana-tools")

from code_context import run as gather_code_context  # noqa: E402
from crypto_decode import decode_all  # noqa: E402
from nmap_scan import run_scan  # noqa: E402
from sandbox_guard import GuardError  # noqa: E402
from scan_repo import audit  # noqa: E402

JOB_PATH = "/workspace/job.json"
RESULT_PATH = "/workspace/result.json"


def log(msg: str) -> None:
    print(f"[Heavy Lifter] {msg}", flush=True)


def main() -> None:
    with open(JOB_PATH) as f:
        job = json.load(f)

    kind = job["kind"]
    result: dict = {"kind": kind}

    try:
        if kind == "ctf":
            target = job.get("remote_target")
            if target:
                log(f"Running nmap connect-scan on {target}...")
                result["nmap"] = run_scan(target)
            else:
                log("No remote target provided, skipping nmap.")

            for blob_name, blob in job.get("text_blobs", {}).items():
                log(f"Running crypto decoders on blob '{blob_name}'...")
                result.setdefault("decoded", {})[blob_name] = decode_all(blob)

            result["description_echo"] = job.get("description_md", "")

        elif kind == "repo_audit":
            repo_url = job["repo_url"]
            log(f"Cloning {repo_url} into sandbox...")
            log("Running Semgrep scan...")
            log("Running Bandit scan...")
            result.update(audit(repo_url))

        elif kind == "code_edit":
            repo_url = job["repo_url"]
            branch = job.get("base_branch", "main")
            log(f"Cloning {repo_url}@{branch} (read-only) for context...")
            result.update(gather_code_context(repo_url, branch))
            result["task_description"] = job.get("task_description", "")
            log(f"Gathered context from {result.get('file_count', 0)} files.")

        else:
            raise ValueError(f"Unknown job kind: {kind}")

        log("Worker run complete.")

    except GuardError as exc:
        log(f"BLOCKED by sandbox guard: {exc}")
        result["guard_blocked"] = str(exc)
    except Exception:
        log("Worker run failed with an exception:")
        log(traceback.format_exc())
        result["error"] = traceback.format_exc()

    with open(RESULT_PATH, "w") as f:
        json.dump(result, f, indent=2)


if __name__ == "__main__":
    main()
