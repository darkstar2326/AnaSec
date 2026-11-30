# Ana — AI Hacking, Repo Audit & CTF Orchestration Workspace

Dark-themed dashboard with three independent, simultaneously-running tracks:

- **CTF Automation** — for CTF challenges that are already finished/retired (practice targets).
- **CVE / Repo Audit** — for scanning a **public** repo's published source (static
  analysis only, no interaction with the maintainer's live infra) to find bugs worth
  reporting — built for finding and responsibly disclosing CVEs to small/indie devs
  who maintain the repo, not for auditing something you personally own.
- **Code Edit Agent** — for making an actual code change on a GitHub repo you own:
  clones it, drafts a diff, and opens a pull request on a new branch (never pushes
  to the base branch directly) for you to review and merge yourself.

All three tracks share the same pipeline shape but run as fully separate, concurrent
jobs — each is backed by its own `asyncio` task and its own job id in the backend, so
a CTF solve, a repo audit, and a code edit can all be in flight at once without any
of them blocking the others.

## Architecture

```
UI (Next.js)
  │  REST (/api/jobs/*) + WebSocket (/ws/jobs/{id})
  ▼
Backend (FastAPI)
  │  docker run --rm (per job, sandboxed, non-root)
  ▼
Heavy Lifter (Docker) ── semgrep / bandit / nmap / crypto decoders
  │  raw dump
  ▼
Think Tank (free pool: FreeLLMAPI DeepSeek-R1 ⇄ OmniRoute Llama 3.3 70B)
  │  condensed brief (tiny, high-signal)
  ▼
Validator Architect (Claude)
  │  writeup.md + payload(s)
  ▼
UI — Payload Vault (copy / download)
```

- `backend/app/orchestrator/pipeline.py` is the loop: launches the sandbox, streams
  its stdout into the WebSocket feed, hands the dump to the think tank, then the
  think tank's brief to Claude.
- `backend/app/orchestrator/free_pool.py` round-robins and fails over between
  FreeLLMAPI and OmniRoute so your 9B free-token allowance is spread across both.
- `worker/` is the sandboxed image: non-root user, capabilities dropped, memory/CPU/PID
  limits applied by the backend at `docker run` time, workspace wiped after every job.
- `worker/tools/sandbox_guard.py` blocks obviously-wrong targets (loopback/RFC1918
  hosts) as a tripwire — it is **not** a substitute for only running this against
  targets you're actually authorized on.

## Running it

**Start FreeLLMAPI and OmniRoute first** — they're local, self-hosted gateways, not
hosted APIs:

- [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) — needs an `ENCRYPTION_KEY`
  to start (it encrypts your stored provider keys):
  ```bash
  git clone https://github.com/tashfeenahmed/freellmapi.git && cd freellmapi
  printf "ENCRYPTION_KEY=%s\nPORT=3001\n" "$(openssl rand -hex 32)" > .env
  docker compose up -d
  ```
  Local API: `http://localhost:3001/v1`. Binds to `127.0.0.1` only by default.
- [OmniRoute](https://github.com/cheaper-inference/OmniRoute) — the **Docker image
  (`diegosouzapw/omniroute`) is the easier path**: it ships with Playwright/Chromium
  already set up for the `cloudflare-playground` keyless provider pool (see warning
  below). If you install via npm instead:
  ```bash
  npm i -g omniroute
  omniroute
  ```
  Local API: `http://localhost:20128/v1`.

  ⚠️ **If you go the npm route**, OmniRoute has a genuinely keyless, no-signup provider
  pool (`cloudflare-playground`) — `model: "auto"` can route to it with zero provider
  keys connected. But it needs Playwright's Chromium, and OmniRoute bundles its **own
  pinned `playwright` version** nested in its global install — a plain
  `npm i -g playwright && npx playwright install chromium` downloads a *different*
  Chromium build that won't match, and you'll keep seeing "Cloudflare Playground needs
  Playwright" errors. Install it from OmniRoute's own copy instead:
  ```bash
  cd "$(npm root -g)/omniroute" && node_modules/.bin/playwright install chromium
  ```
  (Stop any running `omniroute` process first — Windows locks its files while running,
  and a global `npm install -g omniroute` re-run will fail with `EBUSY` otherwise.)

Both are OpenAI-compatible (`/v1/chat/completions`, `Authorization: Bearer <key>`), but
they report routing differently — our client (`free_pool.py`) already accounts for this:
- FreeLLMAPI sets `X-Routed-Via: <platform>/<model>` on success, and returns `429` with
  `Retry-After` + `error.code: "quota_exceeded"` once its connected providers are exhausted.
- OmniRoute sets `X-OmniRoute-Provider` / `X-OmniRoute-Model` (and a combined
  `X-OmniRoute-Decision: strategy=...; provider=...; latency_ms=...` header) instead —
  it has no `X-Routed-Via` header.

Ana's live feed shows the real route either way, e.g. "Think tank
(freellmapi (groq/deepseek-r1-distill-llama-70b)) produced brief."

⚠️ **Each gateway needs its own provider connected first**: the `FREELLMAPI_API_KEY`
/ `OMNIROUTE_API_KEY` in `.env` are each gateway's own issued key (from its
dashboard/Keys page), not your underlying free-tier provider keys. Before either
gateway can route anything, go through its own setup to connect at least one actual
provider (e.g. `npx freellmapi keys add <platform>` for Groq/Gemini/Cerebras/etc.,
or OmniRoute's `configure`/dashboard).

⚠️ **Docker host resolution**: if the backend runs via `docker compose up`, `localhost`
inside that container means the container itself — point `.env`'s `FREELLMAPI_BASE_URL`
/ `OMNIROUTE_BASE_URL` at `host.docker.internal` instead (compose already adds the
Linux-compatibility entry for this). If you instead run the backend directly with
`uvicorn` on your host (no Docker for the backend itself), `localhost` is correct as-is.

```bash
cp .env.example .env    # fill in the values below
docker compose build
docker compose up
```

Frontend: http://localhost:3000 — Backend: http://localhost:8000

Running without Docker Compose (e.g. local dev):

```bash
# backend
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload

# worker image (build once)
cd worker && docker build -t ana-heavy-lifter:latest .

# frontend
cd frontend && npm install && npm run dev
```

The backend needs the Docker CLI and access to a Docker daemon (socket mount
in compose, or just a local Docker install for `uvicorn --reload` dev mode) to
launch heavy-lifter containers.

## Security notes (read before pointing this at anything)

- The CTF track defaults "Retired / practice target" to checked — this tool is
  scoped for post-competition / practice use, not live-competition automation.
- The repo-audit track runs static analysis only (Semgrep/Bandit over a clone of
  published source) — it never touches the maintainer's live infrastructure, so it
  doesn't require ownership. It does require you to tick "I'll report real findings
  to the maintainer, not publish or exploit them" before it will submit — the
  backend rejects the request otherwise. Treat any real finding as you would any
  coordinated disclosure: report it privately (GitHub Security Advisories, a
  SECURITY.md contact, etc.) and give the maintainer time to fix it before any
  public writeup.
- `sandbox_guard.py` refuses targets/repos that resolve to loopback or private
  (RFC1918) addresses, so a pasted internal IP can't turn this into a pivot
  against your own host or LAN.
- The worker container never sees your Anthropic/FreeLLMAPI/OmniRoute/GitHub keys —
  those live only in the backend process. The container only gets the job
  payload and network egress for the scan/clone/nc it's asked to run.
- Nothing is executed against a target automatically beyond recon/scan/decode —
  the final exploit/payload code Claude produces is handed to you to review and
  run yourself.
- The Code Edit track is the one place ownership *does* matter — it pushes a real
  branch and opens a PR, so it requires an "I own this repo or am authorized to push
  to it" checkbox before it will submit. The GitHub push/PR step
  (`backend/app/orchestrator/github_apply.py`) runs on the **backend host**, not
  inside the sandbox — your `GITHUB_TOKEN` never enters the same container that
  clones/scans arbitrary repo content. It always pushes to a fresh `ana/auto-edit-*`
  branch and opens a PR; it never force-pushes or merges.

## Inputs you still need to provide

Everything is implemented and wired up. Before it will actually run, you need to supply:

1. **`.env` file** (copy from `.env.example`):
   - `ANA_SECRET_KEY` — any long random string (session signing key).
   - `ANA_ADMIN_USERNAME` / `ANA_ADMIN_PASSWORD_HASH` — your login. Generate the hash with:
     `python -c "from passlib.hash import bcrypt; print(bcrypt.hash('yourpassword'))"`
   - `FREELLMAPI_API_KEY` — the unified key from FreeLLMAPI's dashboard Keys page
     (after you've started it and connected at least one provider there).
   - `OMNIROUTE_API_KEY` — the equivalent key from OmniRoute's own dashboard/CLI.
     (`FREELLMAPI_BASE_URL` / `OMNIROUTE_BASE_URL` already default correctly for a
     bare `uvicorn` run — only change them to `host.docker.internal` if running the
     backend via `docker compose`, per the note above.)
   - `ANTHROPIC_API_KEY` — your Claude API key.
   - `GITHUB_TOKEN` — a fine-grained GitHub PAT, scoped to only the repo(s) you want
     the Code Edit track to touch, with **Contents: write** + **Pull requests: write**.
     `GITHUB_USERNAME` is whatever account owns that token.
2. **Docker** installed and running on whatever machine runs the backend.
3. If deploying beyond localhost: a reverse proxy/TLS in front of both services, and
   `CORS_ORIGINS` in `backend/app/config.py` / `NEXT_PUBLIC_WS_HOST` updated to match
   your real host.
