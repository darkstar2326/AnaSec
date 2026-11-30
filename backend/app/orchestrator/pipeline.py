"""
The orchestrator loop: UI input -> Docker Heavy-Lifter -> Think Tank (free
pool) -> final stage -> back to the UI. Every stage streams into the
WebSocket feed so Component B shows exactly what's happening live. The
final stage differs by job kind: CTF and Code-Edit use the real
Claude/free-pool-fallback validator (validator.validate_and_report /
validate_code_edit); Repo Audit deliberately skips Claude entirely and
uses the free pool for a compact findings list only — see
validator.summarize_findings_only.
"""
import asyncio
import json
import logging
import os
import shutil

from ..config import settings
from ..db import job_store
from ..models import Job, JobKind, JobStatus
from ..websocket_manager import ws_manager
from . import github_apply, think_tank, validator

logger = logging.getLogger("ana.pipeline")

# Tracks the in-flight asyncio.Task and (while the worker stage is active)
# the docker-run subprocess for each running job, so a stop request can
# actually cancel both — cancelling only the Task would leave an orphaned
# `docker run` container running unattended in the background.
_active_tasks: dict[str, asyncio.Task] = {}
_active_procs: dict[str, asyncio.subprocess.Process] = {}


async def _run_worker_container(job: Job) -> dict:
    workspace = os.path.abspath(os.path.join(settings.WORKSPACE_ROOT, job.id))
    os.makedirs(workspace, exist_ok=True)

    job_payload = {"kind": job.kind.value, **job.input}
    with open(os.path.join(workspace, "job.json"), "w") as f:
        json.dump(job_payload, f)

    cmd = [
        "docker", "run", "--rm",
        "--network", "bridge",          # CTF recon needs egress; repo audit only needs it for the clone
        "--cpus", "2.0",
        # 512m was too tight for semgrep: `--cpus` only throttles CPU TIME,
        # it doesn't change how many cores the container sees, so semgrep
        # auto-detected the HOST's full core count (e.g. 12) for its `-j`
        # parallelism and got OOM-SIGKILL'd well before hitting any real
        # finding. 2g gives real headroom; scan_repo.py also now pins
        # semgrep's own --jobs/--max-memory to match these limits instead
        # of trusting its host-core auto-detection.
        "--memory", "2g",
        "--pids-limit", "256",
        "--security-opt", "no-new-privileges",
        "--cap-drop", "ALL",
        "--cap-add", "NET_RAW",          # required for nmap connect-scan internals on some kernels
        "-v", f"{workspace}:/workspace",
        settings.WORKER_IMAGE,
    ]

    await ws_manager.emit(job.id, "system", f"Starting sandbox: {' '.join(cmd)}")

    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    _active_procs[job.id] = proc

    try:
        assert proc.stdout is not None
        async for raw_line in proc.stdout:
            line = raw_line.decode(errors="replace").rstrip()
            if line:
                await ws_manager.emit(job.id, "stdout", line)

        await proc.wait()
    finally:
        # Reached on normal completion (no-op, proc already exited) AND on
        # cancellation (stop request) — in the latter case proc.returncode
        # is still None, so we actually terminate the container here.
        # `docker run` in foreground mode forwards SIGTERM to the
        # container, so terminate() stops the container itself, not just
        # the CLI process; --rm then cleans up the container on exit.
        _active_procs.pop(job.id, None)
        if proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=5)
            except asyncio.TimeoutError:
                proc.kill()

    result_path = os.path.join(workspace, "result.json")
    if os.path.exists(result_path):
        with open(result_path) as f:
            result = json.load(f)
    else:
        result = {"error": "worker produced no result.json"}

    # workspace is wiped after read — nothing lingers on disk between jobs.
    shutil.rmtree(workspace, ignore_errors=True)
    return result


async def run_pipeline(job_id: str) -> None:
    job = await job_store.get(job_id)
    if job is None:
        return

    try:
        job.status = JobStatus.RUNNING_WORKER
        await job_store.update(job)
        await ws_manager.emit(job.id, "system", "Launching Heavy Lifter worker...")

        worker_result = await _run_worker_container(job)
        job.worker_output = json.dumps(worker_result, indent=2)
        await job_store.update(job)
        await ws_manager.emit(job.id, "system", "Worker finished. Handing off to think tank.")

        if worker_result.get("guard_blocked"):
            job.status = JobStatus.FAILED
            job.error = f"Blocked by sandbox guard: {worker_result['guard_blocked']}"
            await job_store.update(job)
            await ws_manager.emit(job.id, "system", f"[BLOCKED] {job.error}")
            return

        job.status = JobStatus.THINKING
        await job_store.update(job)
        context_label = f"{job.kind.value} job {job.id}"
        think_result = await think_tank.reason_over_dump(context_label, job.worker_output)
        job.think_tank_brief = think_result["brief"]
        await job_store.update(job)
        await ws_manager.emit(
            job.id, "system", f"Think tank ({think_result['provider']}) produced brief."
        )
        await ws_manager.emit(job.id, "reasoning", think_result["reasoning"])

        job.status = JobStatus.VALIDATING
        await job_store.update(job)

        if job.kind == JobKind.REPO_AUDIT:
            # By design: no Claude, no full writeup — just a compact
            # name/severity/exploitable list, straight from the free pool.
            # See validator.summarize_findings_only's docstring.
            await ws_manager.emit(job.id, "system", "Summarizing findings (severity + exploitability only)...")
            report = await validator.summarize_findings_only(context_label, job.think_tank_brief)
            job.writeup_md = report.get("writeup_md", "")
            job.payloads = []
            job.status = JobStatus.DONE
            await job_store.update(job)
            await ws_manager.emit(job.id, "system", "Findings summary ready in the Vault.")

        elif job.kind == JobKind.CODE_EDIT:
            await ws_manager.emit(job.id, "system", "Validating and drafting diff...")
            report = await validator.validate_code_edit(context_label, job.think_tank_brief)
            job.writeup_md = report.get("writeup_md", "")
            diff_text = report.get("diff", "")
            job.payloads = [{"label": "Proposed diff", "language": "diff", "code": diff_text}]
            await job_store.update(job)

            if not diff_text.strip():
                job.status = JobStatus.FAILED
                job.error = "Validator could not produce a diff from the available context."
                await job_store.update(job)
                await ws_manager.emit(job.id, "system", f"[ERROR] {job.error}")
                return

            job.status = JobStatus.APPLYING
            await job_store.update(job)

            async def _log(msg: str) -> None:
                await ws_manager.emit(job.id, "system", msg)

            pr_url = await github_apply.apply_and_open_pr(
                repo_url=job.input["repo_url"],
                base_branch=job.input.get("base_branch", "main"),
                diff_text=diff_text,
                commit_message=report.get("commit_message", ""),
                pr_title=report.get("pr_title", ""),
                pr_body=report.get("pr_body", ""),
                log_cb=_log,
            )
            job.pr_url = pr_url
            job.status = JobStatus.DONE
            await job_store.update(job)
            await ws_manager.emit(job.id, "system", f"Pull request opened: {pr_url}")
        else:
            await ws_manager.emit(job.id, "system", "Validating and writing up findings...")
            report = await validator.validate_and_report(context_label, job.think_tank_brief)
            job.writeup_md = report.get("writeup_md", "")
            job.payloads = report.get("payloads", [])
            job.status = JobStatus.DONE
            await job_store.update(job)
            await ws_manager.emit(job.id, "system", "Validation complete. Report ready in the Vault.")

    except asyncio.CancelledError:
        # Stop was requested. _run_worker_container's own finally already
        # terminated the docker container if the worker stage was active;
        # here we just record the terminal state. Deliberately swallowed
        # (not re-raised) so the task completes normally rather than
        # ending up in asyncio's "cancelled" bookkeeping — job_store is
        # our single source of truth for job state, not task introspection.
        logger.info("pipeline stopped by user for job %s", job_id)
        job.status = JobStatus.STOPPED
        job.error = "Stopped by user"
        await job_store.update(job)
        await ws_manager.emit(job.id, "system", "[STOPPED] Job stopped by user.")

    except Exception as exc:  # noqa: BLE001
        logger.exception("pipeline failed for job %s", job_id)
        job.status = JobStatus.FAILED
        job.error = str(exc)
        await job_store.update(job)
        await ws_manager.emit(job.id, "system", f"[ERROR] Pipeline failed: {exc}")


def launch(job_id: str) -> None:
    task = asyncio.create_task(run_pipeline(job_id))
    _active_tasks[job_id] = task
    task.add_done_callback(lambda _t: _active_tasks.pop(job_id, None))


async def stop_job(job_id: str) -> bool:
    """
    Cancels a running job. Returns True if a running job was found and a
    stop was requested, False if there was nothing running for that id
    (already finished, or unknown job) — the caller turns False into a
    404/400 rather than silently no-opping.
    """
    task = _active_tasks.get(job_id)
    if task is None or task.done():
        return False
    task.cancel()
    return True
