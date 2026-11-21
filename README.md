# whoami (`me.205hlab.com`)

Self-hosted static personal portfolio website for **Vajda Ervin-Olivér**, served at [`https://me.205hlab.com`](https://me.205hlab.com) behind **Traefik v3** and **Cloudflare** on the **`205hlab`** homelab.

## Architecture & Hardening

- **Base Image:** `nginx/nginx-unprivileged:stable-alpine-slim` running strictly as non-root UID/GID `101:101` on port `8080`.
- **Read-Only Container Compatible:** Built to run with `--read-only`, `--cap-drop=ALL`, `--security-opt=no-new-privileges:true`, and ephemeral `tmpfs` mounts for `/tmp`, `/var/cache/nginx`, and `/var/run`.
- **Hardened Nginx Configuration (`nginx/default.conf`):**
  - Disables `server_tokens` and directory listings (`autoindex off`).
  - Restricts HTTP methods to `GET` and `HEAD` (returns `405` otherwise).
  - Enforces strict security headers (`Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`).
  - Serves `/healthz` (`200 OK`, `access_log off`) for container and orchestrator health checks.
  - Configures `no-cache, no-store, must-revalidate` for HTML, immutable long-term caching for static assets, and custom `404.html` error handling.

## Repository Layout

```text
.
├── .github/workflows/
│   ├── build-and-push.yml      # Docker build, Trivy scan, and GHCR push on main
│   └── security-gitleaks.yml   # Gitleaks secret scanning on push/PR
├── nginx/
│   └── default.conf            # Hardened unprivileged Nginx server configuration
├── site/
│   ├── 404.html                # Custom 404 error page
│   ├── index.html              # Portfolio placeholder page
│   ├── robots.txt              # Crawler policy
│   └── styles.css              # Minimal stylesheet
├── .dockerignore
├── .gitattributes
├── .gitignore
├── Dockerfile
└── README.md
```

## Local Build & Hardened Container Verification

Build the container image locally:

```bash
docker build -t whoami:local .
```

Run the container with the same hardened security flags used in production (`--read-only`, `--cap-drop=ALL`, no privilege escalation, and `tmpfs` mounts):

```bash
docker run --rm -d \
  --name whoami-test \
  -p 127.0.0.1:8080:8080 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --tmpfs /var/cache/nginx:rw,noexec,nosuid,size=16m \
  --tmpfs /var/run:rw,noexec,nosuid,size=16m \
  whoami:local
```

Verify endpoints and headers:

```bash
curl -i http://127.0.0.1:8080/healthz
curl -I http://127.0.0.1:8080/
curl -I http://127.0.0.1:8080/styles.css
curl -i http://127.0.0.1:8080/nonexistent
curl -i -X POST http://127.0.0.1:8080/
```

Stop the test container when finished:

```bash
docker stop whoami-test
```

## CI/CD & `Dr20Ervin/205hlab` Integration

- **Pull Requests (`main`, `dev`):** `.github/workflows/build-and-push.yml` builds the image and scans it with Trivy (`CRITICAL` / `HIGH` severities fail the build) without pushing.
- **Pushes to `main`:** Builds, scans with Trivy, and pushes to `ghcr.io/dr20ervin/whoami` tagged with `latest` and `sha-<short>`.
- **Pushes to `dev`:** Builds, scans with Trivy, and pushes to `ghcr.io/dr20ervin/whoami` tagged with `dev` and `sha-<short>`.
- **Version Tags (`v*.*.*`):** Builds, scans with Trivy, and pushes to `ghcr.io/dr20ervin/whoami` tagged with `vX.Y.Z`, `vX.Y`, `latest` (for stable releases), and `sha-<short>`.
- **Homelab Deployment (`Dr20Ervin/205hlab`):** The `205hlab` infrastructure repository deploys `ghcr.io/dr20ervin/whoami` behind **Traefik v3** and **Cloudflare**, routing `https://me.205hlab.com` to container port `8080` and monitoring `/healthz` with hardened container constraints (`read_only: true`, `cap_drop: [ALL]`).

## Copyright & License — All Rights Reserved

&copy; 2026 Vajda Ervin-Olivér. **All Rights Reserved.**

This repository is made publicly visible for reference and inspection purposes only. No open-source license is granted. Without prior written permission from the copyright holder, you may **not** copy, modify, redistribute, sublicense, sell, or re-host any part of this repository's source code, configuration, or content.
