# Ana Heavy-Lifter — sandboxed worker image.
# Runs semgrep/bandit/nmap/crypto-decoders as a non-root user, with no
# access to the host filesystem, API keys, or the Ana backend process.
# Everything it touches lives under /workspace, which is a per-job bind
# mount the orchestrator creates fresh and destroys after the run.

FROM python:3.12-slim

LABEL maintainer="ana-heavy-lifter"

# Base OS tools: nmap for CTF recon, git for repo audits, build-essential
# trimmed to the minimum semgrep/bandit actually need.
RUN apt-get update && apt-get install -y --no-install-recommends \
        nmap \
        git \
        netcat-openbsd \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# setuptools is pinned (not just present) because `pkg_resources` — which
# an opentelemetry dependency semgrep imports at startup needs — ships
# inside setuptools, not pip, and pip stopped auto-installing setuptools
# by default around Python 3.12's python:slim images. Worse, setuptools
# itself fully REMOVED pkg_resources as of ~v81 (deprecated, then dropped)
# — so a plain `pip install setuptools` (any version) silently pulls the
# latest and still crashes semgrep with "No module named 'pkg_resources'"
# before it scans anything, which looks like "zero findings" rather than
# an error. Pinned below <81 to keep the deprecated-but-present module.
RUN pip install --no-cache-dir \
        "setuptools==75.8.0" \
        semgrep==1.86.0 \
        bandit==1.7.10

# Non-root execution user. No sudo, no setuid binaries added beyond nmap's
# own capability bits (kept, since unprivileged nmap can't SYN-scan — this
# box only does connect-scans, which is intentional and fine for CTF recon).
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin lifter
RUN mkdir -p /workspace && chown lifter:lifter /workspace

COPY tools/ /opt/ana-tools/
RUN chown -R root:root /opt/ana-tools && chmod -R 555 /opt/ana-tools

WORKDIR /workspace
USER lifter

ENTRYPOINT ["python3", "/opt/ana-tools/entrypoint.py"]
