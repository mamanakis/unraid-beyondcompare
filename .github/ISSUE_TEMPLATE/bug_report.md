---
name: Bug report
about: Report a bug in the containers, Unraid XML templates, or CI/CD workflows
title: "[Bug]: "
labels: ["bug"]
assignees: ""
---

> [!IMPORTANT]
> - **Security Vulnerabilities:** Do **not** report undisclosed security issues here. Please use **[Private Vulnerability Reporting](../../security/advisories/new)** per [`SECURITY.md`](../../SECURITY.md).
> - **Redact Secrets First:** Before pasting logs or Unraid `docker run` output, scrub `PASSWORD`, `VNC_PASSWORD`, `BC5Key.txt` license keys, and GitHub PATs.

## Bug Summary
A clear and concise description of what is failing (container runtime, WebUI/TLS, file permissions, Unraid XML template, or GitHub Actions workflow).

## Component Affected
- [ ] **Selkies Container** (`:latest` / `:selkies` — HTTPS port `3001`)
- [ ] **noVNC Container** (`:novnc` — HTTPS port `5800`)
- [ ] **Unraid XML Templates** (`templates/unraid-dockerMan-template*.xml`)
- [ ] **CI/CD Workflows / Lockfile** (`.github/workflows/*` or `build-lock.json`)
- [ ] **Unraid Let's Encrypt TLS Sync Script**

## Steps to Reproduce
1. Deploy / run '...'
2. Configure mount or variable '...'
3. Open / execute '...'
4. Observe error '...'

## Expected Behavior
A clear description of what you expected to happen instead.

## Environment & Deployment Details
- **Unraid OS Version:** `[e.g., 7.0.1]`
- **Image Tag & OCI Digest:** `[e.g., ghcr.io/<owner>/beyondcompare:latest @ sha256:...]`
- **Beyond Compare Version (`dpkg-query` / `build-lock.json`):** `[e.g., 5.2.8.33052]`
- **Access Method:** `[e.g., Direct LAN HTTPS, WireGuard/Tailscale VPN, or Reverse Proxy (SWAG/Caddy/Traefik)]`
- **TLS Certificate Type:** `[e.g., Default self-signed or synced Let's Encrypt PEM]`
- **Volume Mount Modes:**
  - `/storage`: `[e.g., ro — specific share]`
  - `/storage-rw`: `[e.g., not set / rw — specific share]`
  - `/remotes`: `[e.g., not set / ro,slave / rw,slave]`
- **UID / GID / UMASK:** `[e.g., 99 / 100 / 002]`
- **Client OS & Browser (for WebUI/clipboard issues):** `[e.g., Windows 11 — Firefox 135 / macOS — Chrome 134]`

## Sanitized Logs / Diagnostic Output
Paste relevant Unraid container logs, GitHub Actions step output, or healthcheck status below *(ensure passwords and keys are removed)*:

```text
Paste logs or error messages here
```

If reporting a container startup or permission issue on Unraid, run the following in the Unraid terminal and paste the output:

```bash
# Replace BeyondCompare with BeyondCompare-noVNC if using the lightweight variant
docker inspect --format='Status={{.State.Status}} Health={{if .State.Health}}{{.State.Health.Status}}{{else}}n/a{{end}} Image={{.Image}}' BeyondCompare
```

## Screenshots
If applicable, attach screenshots of the Unraid Docker template settings or WebUI error (blurring any sensitive hostnames or keys).

## Additional Context
Add any other context, recent changes (e.g., Unassigned Devices SMB/NFS reconnects, base-image updates), or workarounds tested.
