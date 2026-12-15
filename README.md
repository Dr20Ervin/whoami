<!--suppress HtmlDeprecatedAttribute -->
<div align="center">

# whoami

**Personal Engineering Portfolio (`me.205hlab.com`)**

[![Build and Push](https://github.com/Dr20Ervin/whoami/actions/workflows/build-and-push.yml/badge.svg)](https://github.com/Dr20Ervin/whoami/actions/workflows/build-and-push.yml)
[![Secret Scan (Gitleaks)](https://github.com/Dr20Ervin/whoami/actions/workflows/security-gitleaks.yml/badge.svg)](https://github.com/Dr20Ervin/whoami/actions/workflows/security-gitleaks.yml)
[![Qodana](https://github.com/Dr20Ervin/whoami/actions/workflows/qodana_code_quality.yml/badge.svg)](https://github.com/Dr20Ervin/whoami/actions/workflows/qodana_code_quality.yml)
[![Sync 205hlab Docs](https://github.com/Dr20Ervin/whoami/actions/workflows/sync-205hlab-docs.yml/badge.svg)](https://github.com/Dr20Ervin/whoami/actions/workflows/sync-205hlab-docs.yml)

<br/>

[![License: All Rights Reserved](https://img.shields.io/badge/License-All%20Rights%20Reserved-0d1117?style=for-the-badge&labelColor=1f6feb&color=1f6feb)](LICENSE)
[![Nginx Unprivileged](https://img.shields.io/badge/Nginx%20Unprivileged-009639?style=for-the-badge&logo=nginx&logoColor=white)](nginx/default.conf)
[![HTML5 & CSS3](https://img.shields.io/badge/HTML5%20%26%20CSS3-0%20B%20App%20JS-E34F26?style=for-the-badge&logo=html5&logoColor=white)](site/styles.css)
[![Docker](https://img.shields.io/badge/Docker-Read--Only%20101%3A101-2496ED?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
[![GHCR](https://img.shields.io/badge/GHCR-ghcr.io%2Fdr20ervin%2Fwhoami-24292F?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Dr20Ervin/whoami/pkgs/container/whoami)
[![Traefik v3](https://img.shields.io/badge/Traefik%20v3-Edge%20Ingress-24A1C1?style=for-the-badge&logo=traefikproxy&logoColor=white)](https://github.com/Dr20Ervin/205hlab)

<br/>

**[Overview](#overview) · [Architecture](#architecture-and-hardening) · [Repository](#repository-layout) · [Local Run](#local-build-and-verification) · [CI/CD & Sync](#cicd-and-205hlab-sync) · [Author & License](#author-and-license)**

</div>

---

> [!NOTE]
> **On AI Assistance**
> My primary focus is systems, networking, and infrastructure rather than frontend development. The site layout, visual concept, and content are my own (not an existing template), and I learned HTML and CSS while building this project to make the interactive views work without application JavaScript. I used AI tools to help write and refine the CSS, assist with parts of the HTML structure, and help maintain documentation. All Nginx and container hardening, CI/CD workflows, sync scripts, and final code decisions are reviewed and maintained by me.

## Overview

`whoami` is the self-hosted static personal portfolio for **Vajda Ervin-Olivér**, deployed at [`https://me.205hlab.com`](https://me.205hlab.com) behind Cloudflare and Traefik v3 on the [`205hlab`](https://github.com/Dr20Ervin/205hlab) homelab.

The frontend ships with **0 B of application JavaScript** and zero external CDN requests. Interactive components (including the six-year engineering timeline, the 10-track Git-style stack evolution schematic, the interactive topology workbench, and the capability filter grid) run purely on semantic HTML5 and CSS `:has()`. Typography uses self-hosted, subsetted `.woff2` files (`IBM Plex Sans` and `JetBrains Mono`) under [`site/fonts/`](site/fonts/) with calibrated fallback metrics to prevent layout shift.

For visitor telemetry, cookieless **Umami** analytics runs via the self-hosted `205hlab` stealth collector (`https://analytics.205hlab.com/pulse.js` and `/api/collect`), with `UMAMI_WEBSITE_ID` injected at container startup and `data-umami-event` attributes tracking key outbound links without cookies or third-party trackers.

### Pages

| Page | Route | Purpose |
| :--- | :--- | :--- |
| [`site/index.html`](site/index.html) | `/` | Terminal introduction hero, WebP portrait, live telemetry profile links |
| [`site/about.html`](site/about.html) | `/about.html` | Engineering ledger, UTCN / Eliade education cards, 6-pillar filter grid |
| [`site/projects.html`](site/projects.html) | `/projects.html` | Interactive `205hlab` topology workbench, synced service marquee, synced ADRs & runbooks |
| [`site/journey.html`](site/journey.html) | `/journey.html` | Interactive 2021-2026 timeline diary and 10-track stack evolution schematic |
| [`site/404.html`](site/404.html) | `/404.html` | Hardened custom 404 handler (`no-store`, `noindex, nofollow`) |

## Architecture and Hardening

```mermaid
flowchart LR
    Browser["Browser"] --> CF["Cloudflare Edge<br/>Proxy / WAF / Cache"]
    CF --> OpenWrt["OpenWrt Firewall<br/>Cloudflare CIDR Allowlist"]
    OpenWrt --> Traefik["Traefik v3<br/>TLS / HSTS"]
    Traefik --> Nginx["whoami Container<br/>nginx-unprivileged :8080<br/>read-only, UID 101:101"]
```

| Layer | Implementation |
| :--- | :--- |
| **Multi-Stage Build (`Dockerfile`)** | `alpine:3.24` asset stage injects an 8-char SHA-256 hash (`styles.css?v=<sha8>`) into all HTML pages and pre-compresses CSS, SVG, XML, and TXT assets with `gzip -9` for `gzip_static on`. Final runtime image is `nginx/nginx-unprivileged:stable-alpine-slim` with `apk upgrade --no-cache`, `0444`/`0555` static permissions, `USER 101:101`, and `nginx/docker-entrypoint.sh` injecting optional `UMAMI_WEBSITE_ID` via `sub_filter`. |
| **Container Runtime (`compose.yaml`)** | `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, single `/tmp` `tmpfs` (`noexec,nosuid,nodev,size=16m,uid=101,gid=101,mode=0700`), resource limits (`0.50` CPU, `64M` RAM, `64` PIDs), `SIGQUIT` graceful shutdown, and `/healthz` healthcheck. |
| **Nginx Hardening (`nginx/nginx.conf`, `nginx/default.conf`)** | `server_tokens off`, `autoindex off`, `default_server` Host catch-all returning `444`, method restriction (`GET`/`HEAD` only, custom `405` with `Allow: GET, HEAD`), strict body/header/timeout caps (`client_max_body_size 1k`, `max_ranges 1`), JSON access logs to `stdout`, `/index.html` 301 redirect to `/`, hidden dotfiles blocked (`404`) except `/.well-known/` (`security.txt`), and public `/healthz` (`no-store`). |
| **Security Headers (`nginx/snippets/security-headers.conf`)** | Included at both server and location levels to avoid NGINX `add_header` inheritance drops. Enforces `default-src 'none'; script-src https://analytics.205hlab.com; connect-src https://analytics.205hlab.com; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`, alongside `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `COOP`, `CORP`, and `X-Permitted-Cross-Domain-Policies: none`. HSTS is owned by Traefik. |
| **Caching Strategy** | `public, max-age=0, must-revalidate` for HTML (`bfcache` + ETag `304`), `public, max-age=31536000, immutable` for `.woff2` fonts and `?v=<sha8>` hashed CSS, `public, max-age=86400, stale-while-revalidate=604800` for images/icons, and `no-store` with `X-Robots-Tag: noindex, nofollow` on `/healthz`, `404`, and `405`. |

## Repository Layout

```text
whoami/
├── .github/workflows/
│   ├── build-and-push.yml              # Single-build OCI tar, Trivy scan, read-only smoke tests, GHCR push
│   ├── qodana_code_quality.yml         # JetBrains Qodana static inspection
│   ├── security-gitleaks.yml           # Full-history secret scanning
│   └── sync-205hlab-docs.yml           # Daily/dispatch sync from Dr20Ervin/205hlab
├── nginx/
│   ├── snippets/
│   │   └── security-headers.conf       # Shared CSP and HTTP security headers
│   ├── default.conf                    # Host validation, caching maps, routing, error handlers
│   ├── docker-entrypoint.sh            # Runtime UMAMI_WEBSITE_ID validation and sub_filter config
│   └── nginx.conf                      # Worker tuning, /tmp PID/temp paths, JSON stdout logs
├── scripts/
│   ├── sync_205hlab_docs.py            # Syncs ADRs and runbooks into projects.html and journey.html
│   └── sync_205hlab_services.py        # Syncs compose counts, services, and icons from 205hlab
├── site/
│   ├── .well-known/security.txt        # RFC 9116 security contact metadata
│   ├── assets/
│   │   ├── icons/                      # Self-hosted UI, social, 205hlab, and evolution icons
│   │   └── images/                     # WebP portraits/crests and OpenGraph preview image
│   ├── fonts/                          # Subsetted IBM Plex Sans and JetBrains Mono WOFF2 files
│   ├── 404.html
│   ├── about.html
│   ├── index.html
│   ├── journey.html
│   ├── projects.html
│   ├── robots.txt
│   ├── sitemap.xml
│   └── styles.css                      # Design tokens and zero-JS interactive CSS
├── .dockerignore
├── .gitattributes
├── .gitignore
├── compose.yaml                        # Hardened local production-parity Compose stack
├── Dockerfile                          # Multi-stage asset hash + gzip build -> unprivileged Nginx
├── LICENSE                             # All Rights Reserved notice
├── qodana.yaml
├── README.md
└── SECURITY.md
```

## Local Build and Verification

Build and start the hardened container bound to `127.0.0.1:8080` (`UMAMI_WEBSITE_ID` is optional and empty by default):

```bash
docker compose up --build -d
```

Verify endpoints, security headers, caching rules, and edge cases:

```bash
# Health endpoint (200 OK, Cache-Control: no-store)
curl -i http://127.0.0.1:8080/healthz

# Homepage with pre-compressed gzip and strict CSP headers
curl -I -H 'Accept-Encoding: gzip' http://127.0.0.1:8080/

# Canonical root redirect from /index.html (301 -> /)
curl -I http://127.0.0.1:8080/index.html

# Disallowed HTTP method (405 Method Not Allowed, Allow: GET, HEAD)
curl -i -X POST http://127.0.0.1:8080/

# Unknown Host catch-all (drops connection with Nginx 444)
curl -I -H 'Host: evil.example' http://127.0.0.1:8080/

# RFC 9116 security metadata and custom 404 handler
curl -i http://127.0.0.1:8080/.well-known/security.txt
curl -i http://127.0.0.1:8080/nonexistent
```

Stop and clean up the local test stack:

```bash
docker compose down
```

## CI/CD and 205hlab Sync

| Workflow | Trigger | Purpose |
| :--- | :--- | :--- |
| [`build-and-push.yml`](.github/workflows/build-and-push.yml) | Push (`main`, `dev`, `v*.*.*`), PR, dispatch, `workflow_call` | Builds OCI tar once, scans with Trivy (`CRITICAL`/`HIGH` fail), runs `nginx -t` and hardened `--read-only` smoke tests, pushes to `ghcr.io/dr20ervin/whoami` (`latest`/`sha-<short>` on `main`, `dev` on `dev`, `vX.Y.Z`/`vX.Y` on semver tags). |
| [`sync-205hlab-docs.yml`](.github/workflows/sync-205hlab-docs.yml) | Daily `04:00 UTC`, `repository_dispatch`, manual | Pulls ADRs, runbooks, stack counts, and service icons from `Dr20Ervin/205hlab` via [`scripts/sync_205hlab_docs.py`](scripts/sync_205hlab_docs.py) and [`scripts/sync_205hlab_services.py`](scripts/sync_205hlab_services.py), commits changes to `main`, auto-bumps the next SemVer patch tag (`vX.Y.(Z+1)`), and calls `build-and-push.yml` to publish the new tag, `vX.Y`, and `latest` to GHCR. |
| [`security-gitleaks.yml`](.github/workflows/security-gitleaks.yml) | Push, PR, manual | Full-history Gitleaks secret scan (`fetch-depth: 0`). |
| [`qodana_code_quality.yml`](.github/workflows/qodana_code_quality.yml) | Push (`main`, `releases/*`), PR, manual | JetBrains Qodana static analysis configured via [`qodana.yaml`](qodana.yaml). |

In production, [`Dr20Ervin/205hlab`](https://github.com/Dr20Ervin/205hlab) deploys pinned `ghcr.io/dr20ervin/whoami` releases via Dockhand GitOps behind Traefik v3 and Cloudflare, monitoring `/healthz` and routing `https://me.205hlab.com` to port `8080`.

## Author and License

<!--suppress HtmlDeprecatedAttribute -->
<div align="center">

**Vajda Ervin-Olivér**  
*Infrastructure, Networking & Self-Hosted Systems · UTCN ETTI*

[![Portfolio](https://img.shields.io/badge/Portfolio-me.205hlab.com-0d1117?style=for-the-badge&labelColor=238636&color=238636)](https://me.205hlab.com)
[![205hlab](https://img.shields.io/badge/Homelab-Dr20Ervin%2F205hlab-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Dr20Ervin/205hlab)
[![GitHub](https://img.shields.io/badge/GitHub-Dr20Ervin-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Dr20Ervin)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-ervin--vajda-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/ervin-vajda-970436152)
[![Email](https://img.shields.io/badge/Email-dr20ervin%40outlook.com-0078D4?style=for-the-badge&logo=microsoftoutlook&logoColor=white)](mailto:dr20ervin@outlook.com)

<br/>

Copyright (c) 2026 Vajda Ervin-Olivér · **[All Rights Reserved](LICENSE)** · **[Security Policy](SECURITY.md)**

</div>
