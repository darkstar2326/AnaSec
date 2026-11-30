from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING_WORKER = "running_worker"
    THINKING = "thinking"
    VALIDATING = "validating"
    APPLYING = "applying"
    DONE = "done"
    FAILED = "failed"
    STOPPED = "stopped"


class JobKind(str, Enum):
    CTF = "ctf"
    REPO_AUDIT = "repo_audit"
    CODE_EDIT = "code_edit"


class CTFChallengeIn(BaseModel):
    name: str
    category: Literal["pwn", "crypto", "web", "forensics", "hardware", "osint"]
    points: int = 0
    type: Literal["jeopardy", "attack-defense"] = "jeopardy"
    remote_target: Optional[str] = None  # e.g. "nc chall.example.org 1337"
    file_urls: list[str] = Field(default_factory=list)
    description_md: str = ""
    retired: bool = True  # UI should default this on; see README scoping note


class RepoAuditIn(BaseModel):
    repo_url: str
    notes: str = ""
    # This track targets a repo's PUBLISHED source code via static analysis
    # (semgrep/bandit) — it never touches the maintainer's live infra, so it
    # doesn't require ownership. What it does require: intent to disclose any
    # real finding to the maintainer rather than publish/weaponize it.
    disclose_responsibly: bool = True


class CodeEditIn(BaseModel):
    repo_url: str
    base_branch: str = "main"
    task_description: str
    owner_confirmed: bool = True  # user attests they own/are authorized to push to this repo


class ChatMessageIn(BaseModel):
    job_id: str
    message: str


class Job(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    kind: JobKind
    status: JobStatus = JobStatus.QUEUED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    input: dict
    worker_output: Optional[str] = None
    think_tank_brief: Optional[str] = None
    validator_output: Optional[str] = None
    writeup_md: Optional[str] = None
    payloads: list[dict] = Field(default_factory=list)
    chat_history: list[dict] = Field(default_factory=list)
    pr_url: Optional[str] = None
    error: Optional[str] = None
