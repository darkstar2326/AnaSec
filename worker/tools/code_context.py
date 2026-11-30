"""
Read-only context gathering for the code-editing track. Clones the repo
inside the sandbox (no push credentials ever enter this container — only
the backend holds the GitHub token) and dumps a capped tree + file
contents bundle for the think tank to reason over.
"""
import os
import subprocess

from sandbox_guard import guard_repo_url

MAX_FILES = 60
MAX_FILE_BYTES = 20_000
MAX_TOTAL_BYTES = 400_000
SKIP_DIRS = {".git", "node_modules", "dist", "build", "venv", ".venv", "__pycache__"}


def clone_repo(repo_url: str, branch: str, dest: str = "/workspace/repo") -> str:
    guard_repo_url(repo_url)
    proc = subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", branch, repo_url, dest],
        capture_output=True,
        text=True,
        timeout=180,
    )
    return proc.stdout + proc.stderr


def gather_context(dest: str = "/workspace/repo") -> dict:
    files = []
    total = 0
    for root, dirs, filenames in os.walk(dest):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in filenames:
            if len(files) >= MAX_FILES or total >= MAX_TOTAL_BYTES:
                break
            path = os.path.join(root, fname)
            try:
                size = os.path.getsize(path)
                if size > MAX_FILE_BYTES:
                    continue
                with open(path, "r", errors="ignore") as f:
                    content = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            rel = os.path.relpath(path, dest)
            files.append({"path": rel, "content": content})
            total += len(content)
    return {"file_count": len(files), "files": files}


def run(repo_url: str, branch: str) -> dict:
    clone_log = clone_repo(repo_url, branch)
    context = gather_context()
    return {"clone_log": clone_log, **context}
