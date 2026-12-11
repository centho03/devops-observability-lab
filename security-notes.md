# Security scan notes

What the pipeline scans, what it accepts, and why.

## Scanners on cicd

Installed and pinned by `ansible/safety.yml`.

| Tool | Version | Checks |
|---|---|---|
| Ruff | 0.11.12 | Python code quality |
| pytest | 8.3.5 | Backend tests |
| Bandit | 1.8.3 | Python security issues |
| npm audit | (with Node 24) | Frontend dependencies |
| Trivy | 0.71.2 | Repository files and container images |
| k6 | 2.4.0 | Load test after each deploy |

Mail is delivered locally on cicd (Postfix, "local only") to `/var/mail/devops`.

## Policy

The pipeline fails on any **CRITICAL** finding and only logs **HIGH** ones (see the `Security` and `Build` stages in `Jenkinsfile`).

- Bandit's `B101` (use of `assert`) is skipped in `bandit.yaml`, because pytest tests are written with `assert`.
- `.trivyignore` lists accepted CRITICAL findings. It is empty: none are accepted.

## Decisions

**Node 24 for the frontend build.** `node:20.19.0-alpine` had CRITICAL findings (OpenSSL, tar, brotli, and `cross-spawn` inside npm), and Node 20 is end-of-life. It was replaced by `node:24.23.0-alpine`, which scans with no CRITICAL findings.

**nginx image upgraded at build time.** `nginx:1.28.3-alpine` from Docker Hub ships Alpine nginx `1.28.3-r1`, which has CRITICAL findings. The frontend `Dockerfile` removes the unused nginx modules, runs `apk upgrade` and installs the newest 1.28.x nginx. It pins the series with `~=1.28` rather than one revision, because Alpine deletes old revisions. The built image scans with no CRITICAL or HIGH findings.

**Python base image.** `python:3.12.16-slim` has HIGH findings in Debian packages that have no upstream fix yet. They are logged, not failed. Check again when a new slim tag is published.

**Pinned backend dependencies.** `backend/requirements.txt` pins fastapi, uvicorn, psutil and prometheus-client, so every build uses the same versions.

**npm audit HIGH findings**, when last recorded, came from development-only packages (the Vite build chain). Those are not shipped: the final image contains only the built files and nginx.
