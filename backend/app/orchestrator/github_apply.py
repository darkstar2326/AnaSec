"""
Applies a validated diff to a fresh clone and opens a pull request.

Runs on the BACKEND host, never inside the sandboxed worker container —
the GitHub push token must never enter the sandbox that also runs
untrusted repo content / scan tools. This step only ever pushes to a new
branch and opens a PR; it never pushes to the base branch directly, so a
bad diff is always reviewable/revertable before merge.
"""
import logging
import os
import re
import shutil
import subprocess
import tempfile
import uuid

import httpx

from ..config import settings

logger = logging.getLogger("ana.github_apply")


class GithubApplyError(Exception):
    pass


def _parse_owner_repo(repo_url: str) -> tuple[str, str]:
    m = re.search(r"github\.com[/:]([^/]+)/([^/.]+)", repo_url)
    if not m:
        raise GithubApplyError(f"Could not parse owner/repo from {repo_url!r}")
    return m.group(1), m.group(2)


def _authed_url(repo_url: str) -> str:
    if not settings.GITHUB_TOKEN:
        raise GithubApplyError("GITHUB_TOKEN not configured")
    owner, repo = _parse_owner_repo(repo_url)
    return f"https://{settings.GITHUB_USERNAME or 'x-access-token'}:{settings.GITHUB_TOKEN}@github.com/{owner}/{repo}.git"


def _run(cmd: list[str], cwd: str) -> str:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise GithubApplyError(f"{' '.join(cmd)} failed:\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout + proc.stderr


async def apply_and_open_pr(
    repo_url: str,
    base_branch: str,
    diff_text: str,
    commit_message: str,
    pr_title: str,
    pr_body: str,
    log_cb,
) -> str:
    """Returns the opened PR's URL."""
    if not diff_text.strip():
        raise GithubApplyError("Validator produced an empty diff; nothing to apply.")

    owner, repo = _parse_owner_repo(repo_url)
    tmp_dir = tempfile.mkdtemp(prefix="ana-codeedit-")
    branch_name = f"ana/auto-edit-{uuid.uuid4().hex[:8]}"

    try:
        await log_cb(f"Cloning {repo_url}@{base_branch} for patch application...")
        _run(["git", "clone", "--depth", "1", "--branch", base_branch, repo_url, tmp_dir], cwd=tempfile.gettempdir())
        _run(["git", "config", "user.email", settings.GITHUB_COMMIT_EMAIL], cwd=tmp_dir)
        _run(["git", "config", "user.name", settings.GITHUB_USERNAME or "ana-agent"], cwd=tmp_dir)
        _run(["git", "checkout", "-b", branch_name], cwd=tmp_dir)

        patch_path = os.path.join(tmp_dir, "ana_auto.patch")
        with open(patch_path, "w", newline="\n") as f:
            f.write(diff_text)

        await log_cb("Applying validated diff...")
        _run(["git", "apply", "--whitespace=fix", patch_path], cwd=tmp_dir)
        os.remove(patch_path)

        _run(["git", "add", "-A"], cwd=tmp_dir)
        _run(["git", "commit", "-m", commit_message or "Ana automated edit"], cwd=tmp_dir)

        await log_cb(f"Pushing branch {branch_name}...")
        push_url = _authed_url(repo_url)
        _run(["git", "push", push_url, f"HEAD:{branch_name}"], cwd=tmp_dir)

        await log_cb("Opening pull request via GitHub API...")
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"https://api.github.com/repos/{owner}/{repo}/pulls",
                headers={
                    "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
                    "Accept": "application/vnd.github+json",
                },
                json={
                    "title": pr_title or "Ana automated edit",
                    "body": pr_body or "",
                    "head": branch_name,
                    "base": base_branch,
                },
            )
            if resp.status_code >= 300:
                raise GithubApplyError(f"GitHub PR creation failed: {resp.status_code} {resp.text}")
            pr_url = resp.json()["html_url"]

        return pr_url
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
