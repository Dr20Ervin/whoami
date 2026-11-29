# Security Policy

## Supported Versions

This repository backs the `whoami` portfolio at `https://me.205hlab.com`. Only the latest commit on `main` is actively maintained.

| Branch / Tag | Supported |
| :--- | :--- |
| `main` (latest) | Actively maintained |
| `v*.*.*` tagged releases | Point-in-time snapshots, not patched retroactively |

## Reporting a Vulnerability

If you discover a security issue in this repository or on `me.205hlab.com` (such as a hardening gap, container misconfiguration, header/CSP bypass, or an exposed secret), please do not open a public GitHub issue.

### How to Report

Send a private email to:

> **dr20ervin@outlook.com**

Also published in [`site/.well-known/security.txt`](site/.well-known/security.txt).

Please include:

- A clear description of the vulnerability or concern.
- The specific file(s), line number(s), or endpoint involved.
- Potential impact.
- Steps to reproduce or verify the issue.

### What to Expect

- Acknowledgment of your report within 72 hours.
- Prompt remediation on `main` if the issue is confirmed.
- Optional credit in commit messages or release notes (or anonymity if preferred).

## Scope

This policy covers the source code, static site assets, Nginx configuration, Dockerfile, Compose stack, sync scripts, and workflows in this repository, as well as the `me.205hlab.com` container runtime configuration.

It does not cover:

- Third-party upstream base images or software (please report those upstream).
- Cloudflare edge services or external vendor infrastructure.

For details on container and Nginx hardening, see [Architecture and Hardening](README.md#architecture-and-hardening).

---

*Copyright (c) 2026 Vajda Ervin-Olivér. All Rights Reserved.*
