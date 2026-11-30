"""
Component A endpoints (CTF + repo audit submission) and Component D reads
(fetching the validator's final output). All job kinds share the same
Job model/status lifecycle so the frontend can poll/subscribe uniformly.
"""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import require_user
from ..db import job_store
from ..models import CodeEditIn, CTFChallengeIn, Job, JobKind, RepoAuditIn
from ..orchestrator.pipeline import launch, stop_job

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("/ctf")
async def submit_ctf(body: CTFChallengeIn, user: str = Depends(require_user)):
    job = Job(
        kind=JobKind.CTF,
        input={
            "remote_target": body.remote_target,
            "description_md": body.description_md,
            "text_blobs": {"challenge_description": body.description_md},
            "meta": {
                "name": body.name,
                "category": body.category,
                "points": body.points,
                "type": body.type,
                "file_urls": body.file_urls,
                "retired": body.retired,
            },
        },
    )
    await job_store.create(job)
    launch(job.id)
    return {"job_id": job.id}


@router.post("/repo")
async def submit_repo(body: RepoAuditIn, user: str = Depends(require_user)):
    if not body.disclose_responsibly:
        raise HTTPException(
            status_code=400,
            detail="Please confirm you intend to responsibly disclose any findings "
            "to the repo's maintainers rather than publish or weaponize them.",
        )
    job = Job(
        kind=JobKind.REPO_AUDIT,
        input={"repo_url": body.repo_url, "notes": body.notes},
    )
    await job_store.create(job)
    launch(job.id)
    return {"job_id": job.id}


@router.post("/code-edit")
async def submit_code_edit(body: CodeEditIn, user: str = Depends(require_user)):
    if not body.owner_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Please confirm you own or are authorized to push to this repository.",
        )
    job = Job(
        kind=JobKind.CODE_EDIT,
        input={
            "repo_url": body.repo_url,
            "base_branch": body.base_branch,
            "task_description": body.task_description,
        },
    )
    await job_store.create(job)
    launch(job.id)
    return {"job_id": job.id}


@router.post("/{job_id}/stop")
async def stop(job_id: str, user: str = Depends(require_user)):
    job = await job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    stopped = await stop_job(job_id)
    if not stopped:
        raise HTTPException(
            status_code=400,
            detail=f"Job is not running (status: {job.status.value}); nothing to stop.",
        )
    return {"ok": True}


@router.get("")
async def list_jobs(user: str = Depends(require_user)):
    jobs = await job_store.list()
    return [j.model_dump(mode="json") for j in jobs]


@router.get("/{job_id}")
async def get_job(job_id: str, user: str = Depends(require_user)):
    job = await job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.model_dump(mode="json")
