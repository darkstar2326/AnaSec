"""
Central configuration for Ana.

Everything here is overridable via environment variables / .env so secrets
never get hardcoded into source. See .env.example at the repo root.
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# .env lives at the project root (Ana/.env, alongside .env.example), not
# inside backend/. A plain "env_file=".env"" resolves relative to the
# process's CURRENT WORKING DIRECTORY at launch, not this file's location —
# so running `uvicorn app.main:app` from inside backend/ (a totally normal
# way to launch it) would silently miss the real .env and fall back to
# every field's default (ANA_ADMIN_USERNAME="admin", password hash="",
# etc.), with no error — just always-rejected logins. Resolve it from this
# file's own path instead so it works regardless of cwd.
_ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, extra="ignore")

    # --- Auth / session ---
    ANA_SECRET_KEY: str = "CHANGE_ME_INSECURE_DEFAULT"
    ANA_ADMIN_USERNAME: str = "admin"
    # bcrypt hash of the admin password. Generate with:
    #   python -c "from passlib.hash import bcrypt; print(bcrypt.hash('yourpassword'))"
    ANA_ADMIN_PASSWORD_HASH: str = ""
    ANA_SESSION_TTL_MINUTES: int = 480

    # --- Free thinking-tank pool ---
    # Both are LOCAL self-hosted gateways (not hosted APIs) — start them
    # yourself before launching Ana. See README for setup links.
    #   FreeLLMAPI: https://github.com/tashfeenahmed/freellmapi  -> localhost:3001/v1
    #   OmniRoute:  https://github.com/cheaper-inference/OmniRoute -> localhost:20128/v1
    #
    # If the backend runs directly on the host (`uvicorn`, no Docker for
    # the backend itself), `localhost` is correct. If it runs inside
    # docker-compose instead, point these at `host.docker.internal` —
    # "localhost" inside that container means the container, not your
    # machine where the gateways are actually listening.
    #
    # FREELLMAPI_API_KEY / OMNIROUTE_API_KEY are each gateway's OWN issued
    # key (from its dashboard/Keys page), NOT your underlying provider
    # keys — those get connected through each tool's own setup first
    # (e.g. `npx freellmapi keys add <platform>`, or OmniRoute's
    # `configure`/dashboard) before either gateway can actually route
    # anything.
    #
    # MODEL values use each gateway's routing-profile syntax rather than a
    # fixed model id, since the real free endpoint behind "DeepSeek-R1" or
    # "Llama 3.3 70B" depends on which providers you've connected. Pin an
    # exact id instead (check each gateway's /v1/models) once you know
    # which free endpoint you want.
    FREELLMAPI_BASE_URL: str = "http://localhost:3001/v1"
    FREELLMAPI_API_KEY: str = ""
    FREELLMAPI_MODEL: str = "auto:smart"

    OMNIROUTE_BASE_URL: str = "http://localhost:20128/v1"
    OMNIROUTE_API_KEY: str = ""
    OMNIROUTE_MODEL: str = "auto/best-reasoning"

    # --- Claude (The Validator Architect) ---
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-5-5"

    # --- GitHub (code-editing track) ---
    # Fine-grained PAT with Contents: write + Pull requests: write, scoped to
    # only the repos you want Ana able to push branches/PRs to.
    GITHUB_TOKEN: str = ""
    GITHUB_USERNAME: str = ""
    GITHUB_COMMIT_EMAIL: str = "ana-agent@localhost"

    # --- Sandbox / worker ---
    WORKER_IMAGE: str = "ana-heavy-lifter:latest"
    WORKSPACE_ROOT: str = "./workspaces"
    DOCKER_SOCKET: str = "unix:///var/run/docker.sock"

    # --- Token budget tracking (Component B token bar) ---
    # This is YOUR stated target for the free pool, not a number either
    # gateway enforces or reports as a hard ceiling — free-tier capacity
    # varies by which providers you've connected and resets monthly per
    # provider. Treat the resulting bar as "progress against your own
    # budget," not an authoritative remaining-balance figure.
    ANA_TOKEN_BUDGET: int = 9_000_000_000

    # --- Misc ---
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]


settings = Settings()
