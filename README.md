# Unraid Beyond Compare 5

[![PR Verification](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/ci-pr-verify.yml/badge.svg)](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/ci-pr-verify.yml)
[![Release Container Images](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/cd-release.yml/badge.svg)](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/cd-release.yml)

This repository provides a hardened, lockfile-driven CI/CD pipeline to build, verify, sign, and maintain private, Unraid-compatible Docker with an **HTTPS-only published WebUI** containers for **Beyond Compare 5**.

The pipeline builds, smoke-tests, and vulnerability-scans two distinct container variants—each equipped with GPG-fingerprint + SHA-256 `.deb` verification, keyless SLSA provenance & Sigstore Cosign signing, Docker `HEALTHCHECK` probes, explicit Read-Only share mounts, isolated AppData directories, and Unraid v2 XML templates in `templates/`:

### Selkies Build (High Performance — Default)
* Wraps Beyond Compare 5 inside `ghcr.io/linuxserver/baseimage-selkies:debiantrixie` (digest-pinned in `build-lock.json`).
* **HTTPS WebUI (`3001`) & Password Required by Default:** Only port `3001` is published by default, and Selkies requires `CUSTOM_USER` / `PASSWORD`. For occasional trusted-LAN use, you can optionally set `ALLOW_NO_PASSWORD=true` (with an empty `PASSWORD`) for passwordless access, and/or set `ALLOW_HTTP=true` and map port `3000` for plain HTTP. Never expose HTTP or passwordless instances to untrusted networks or the internet.
* **Runtime defaults:** Hardening is enabled and passwordless `sudo`, Docker-in-Docker, and Pelorus are disabled by default. Use a dedicated bridge if other containers are untrusted. See the [LinuxServer.io Selkies docs](https://docs.linuxserver.io/selkies/) for browser and upstream runtime requirements.

### noVNC Build (Lightweight)
* Wraps Beyond Compare 5 inside `jlesage/baseimage-gui:ubuntu-26.04-v4` (digest-pinned in `build-lock.json`).
* **HTTPS (`5800`) & Password Required by Default:** Bakes `SECURE_CONNECTION=1`, `ALLOW_NO_PASSWORD=false`, and `VNC_LOCALHOST_ONLY=1` as image defaults. The default WebUI uses TLS with `VNC_PASSWORD` auth and blocks external raw VNC; supports hot-reloaded Let's Encrypt TLS certificates (`/config/certs/`) and automatic app-restart (`KEEP_APP_RUNNING=1`). For occasional trusted-LAN use, you can optionally set `SECURE_CONNECTION=0` for plain HTTP and/or `ALLOW_NO_PASSWORD=true` (with an empty `VNC_PASSWORD`) for passwordless access.
* Footprint: ~300 MB extracted.

### Supported Docker Tags & Safe Retention Policy
* `latest` or `selkies`: Rolling Selkies variant *(retained indefinitely)*.
* `kasmvnc`: Retired; existing tags are left untouched and do not receive updates. Pin the old image digest for a rollback.
* `novnc`: Rolling `jlesage` lightweight variant *(retained indefinitely)*.
* `<version>-selkies` / `<version>-novnc` (e.g., `5.2.8-33052-selkies`): Current release tags for a Beyond Compare version.
* Immutable rollback tags are `<version>-<64-hex-image-digest>-<variant>`. Older commit-SHA-based tags are historical. Publishing never retargets an immutable rollback tag; use `image@sha256:…` for digest-pinned rollback.
* **Per-variant retention:** Dry-run by default. Live deletion requires `GHCR_PRUNE_ENABLED=true`, protected `main` and the `registry-maintenance` environment. The policy protects active/rolling releases and at least two distinct historical releases per variant. It only considers recognized rollback records at least 365 days past their last update; stage-only or unexpected tags are not automatically deleted.

---

## 🛡️ Defense-in-Depth Security & Pipeline Architecture

| Workflow | Environment / Scope | Purpose |
|---|---|---|
| `ci-pr-verify.yml` -> `_reusable-verify.yml` | `development` (Read-Only) | Runs on PR/`merge_group` to `main`, with cancellation scoped to the same event and ref. Validates XML templates, runs Trivy IaC `Dockerfile` checks, verifies GPG fingerprint + `.deb` SHA-256, smoke-tests binaries + HTTPS-only config, and runs report-only image scans (`vuln,secret`) before merge. Release scans block on fixable high/critical findings or detected secrets. Reports a required **`PR verification gate`** check after lint and build verification. |
| `cd-release.yml` -> `_reusable-publish.yml` | `release` (`main` only) | Runs for build inputs, manual dispatch and daily reconciliation. Compares deployed inputs per variant, then builds a staging digest, boots and scans it, verifies required signatures/provenance, and promotes that same digest. |
| `update-lockfile.yml` | Scheduled (`Sun 03:21 UTC`) | Resolves vendor-signed `.deb` metadata and upstream image digests, validates the resulting lockfile, and opens a PR on the default branch. When the lock is current it requests release reconciliation. |
| `pinact.yml` | Scheduled (`Sun 02:30 UTC`) | Pins floating GitHub Action tags to 40-character commit SHAs with `# vX.Y.Z` reverse-lookup comments (`min_age: 7` in `.pinact.yaml`) via PR. |
| `dependabot.yml` + `dependabot-auto-merge.yml` | Scheduled (`Sun 03:00 UTC`) | Batches routine weekly GitHub Actions updates into **1 single PR** after a **7-day supply-chain cooldown** (`cooldown: default-days: 7`), while allowing verified CVE security updates through immediately. |
| `prune-ghcr.yml` | Scheduled (`1st of Month`) | Generates a per-variant retention table in `$GITHUB_STEP_SUMMARY` (Dry-Run by default until `vars.GHCR_PRUNE_ENABLED == 'true'`). |

---

## ⚙️ Setting Up Your Build Chain

### Step 1: Configure Environments, Ruleset & Secrets
1. **Fork** this repository and replace `@mamanakis` in `.github/CODEOWNERS` (and `mamanakis` in `templates/*.xml`) with your own GitHub username (`<your-github-username>`).
2. In **Settings → Environments** and **Settings → Rules → Rulesets**, set up:
   * **`development`:** No secrets and available to PR verification.
   * **`release`:** Restrict deployment to `main`.
   * **`registry-maintenance`:** Restrict deployment to `main`; consider required reviewers. Leave `GHCR_PRUNE_ENABLED` unset until you have validated the dry-run results.
   * **`main-branch-release-gate`:** Require PRs, linear history, code-owner review and the exact check-run name **`PR verification gate`** from GitHub Actions. Keep the existing rule during migration until the new check has appeared on a test PR. Committing ruleset JSON does not activate it.
3. For unattended lockfile/pinact PR creation, configure `AUTOMERGE_PAT` with repository-scoped **Contents**, **Pull requests**, and, for workflow edits, **Workflows** write access, or use an equivalent GitHub App token. With the built-in `GITHUB_TOKEN` fallback, GitHub may require approval of PR CI; a push using that token does not start another push-triggered workflow. Recovery uses the built-in token’s **Actions: write** to dispatch reconciliation explicitly.
4. GitHub Artifact Attestations are required by default. For a private source repository without Enterprise Cloud, opt out explicitly via `ENABLE_GITHUB_ATTESTATIONS=false`; Cosign remains required. Cosign also remains required for a Docker Hub mirror. The public-good Sigstore service can publish signing identity/digest metadata; assess that before enabling it for private builds.

### Step 2: Bootstrap `build-lock.json` & Publish Initial Images
1. Open the **Actions** tab, select **Update Build Lockfile**, and click **Run workflow**.
2. That run verifies Scooter Software's GPG fingerprint against [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR), writes the live `bcompare` version, `.deb` SHA-256, and upstream base-image digests into root `build-lock.json`, opens a PR, runs **`PR verification gate`** in `development`, and auto-merges into `main`.
3. Upon merge to `main`, **Release Container Images** reconciles and promotes both `:latest` / `:selkies` and `:novnc` to your `ghcr.io/<your-github-username>/beyondcompare` registry.
4. If GitHub Artifact Attestations are enabled, verify provenance by digest (replace the placeholder):
   ```bash
   gh attestation verify oci://ghcr.io/<your-github-username>/beyondcompare@sha256:<digest> --repo <your-github-username>/unraid-beyondcompare
   ```

A change to [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR) requires full PR verification and triggers release reconciliation after merger. `force_publish_all` requests a new staged build even if the deployments match. Rolling tags are moved individually, not as a multi-registry transaction. Only deploy approved rolling tags or verified digests; `candidate-*` tags are not a release channel.

---

## 🚀 Installing on Unraid (Home Network HTTPS Setup)

### 1. Add Your Chosen Template from `templates/`

Replacing an existing KasmVNC installation? See [migration and rollback](SELKIES-MIGRATION.md).
* **Selkies Variant (`latest` / `selkies`):** `templates/unraid-dockerMan-template.xml` (`PUID`/`PGID`, published HTTPS port `3001`, AppData `/mnt/user/appdata/beyondcompare-selkies`)
* **Lightweight Variant (`novnc`):** `templates/unraid-dockerMan-template-novnc.xml` (`USER_ID`/`GROUP_ID`, HTTPS-only port `5800`, AppData `/mnt/user/appdata/beyondcompare-novnc`)

1. Copy your chosen XML file(s) from `templates/` to `/boot/config/plugins/dockerMan/templates-user/`.
2. In Unraid **Docker -> Add Container**, select **`BeyondCompare`** or **`BeyondCompare-noVNC`**.
3. Set **Repository** to your published image (`ghcr.io/<owner>/beyondcompare:latest` or `:novnc`); use a lowercase registry owner. Connect to a bridge network and publish only that variant’s HTTPS port.
4. Enter a **WebUI Password** (`PASSWORD` on Selkies, or `VNC_PASSWORD` on noVNC). Passwords and HTTPS are enforced by default; for occasional trusted-LAN use, you can opt in to `ALLOW_NO_PASSWORD=true` or plain HTTP (`ALLOW_HTTP=true` + port `3000` on Selkies, or `SECURE_CONNECTION=0` on noVNC) under **Advanced** settings.
5. Select specific Unraid shares for **Primary Compare Share (`/storage`, Read-Only)** (and optional **Secondary Compare Share `/storage-2`**) rather than mounting `/mnt/user/` root so `appdata` remains isolated from the desktop session.
6. *(Optional)* Map a specific destination folder to **Writable Sync Target (`/storage-rw`)** only when actively merging or syncing files.

### 2. Home-LAN Let's Encrypt TLS & Remote Access
> **⚠️ Network Security Warning:** Built-in Selkies Basic Auth and `jlesage` VNC password auth (truncated at 8 characters by the RFB protocol) are strictly for **trusted home-LAN defense-in-depth**. Never port-forward `3001` or `5800` to the internet; use **WireGuard / Tailscale VPN** or an MFA-protected HTTPS reverse proxy (SWAG, Caddy, Traefik + Authelia/Authentik).

To eliminate self-signed browser warnings on your home LAN without opening router ports, issue a certificate via **ACME `DNS-01`**:

* **Selkies:** Terminate your managed certificate at an authenticated HTTPS reverse proxy, with WebSocket forwarding to `https://<selkies-backend>:3001`. Configure the proxy to trust the backend TLS certificate; keep the container ports private behind the proxy where practical. This repository does not copy certificates into Selkies AppData or reload its internal TLS service.
* **noVNC:** The Unraid **User Scripts** sync helper still validates and installs the chain and key in `/mnt/user/appdata/beyondcompare-novnc/certs/` (`web-fullchain.pem` and `web-privkey.pem`), then checks the served certificate. Set `LE_LIVE_DIR`, `TLS_HOSTNAME`, and any needed `NOVNC_*` overrides. It does not restart the container; on a failed reload, inspect the logs and rerun the sync after correcting the problem.

### Volume Mappings & Permissions

| Template Field | Container Path | Default Host Path | Access Mode | Purpose |
|---|---|---|---|---|
| **Primary Compare Share** | `/storage` | *(Explicit Share)* | `Read Only` (`ro`) | Required non-destructive share mount (avoids exposing `/mnt/user/appdata`). |
| **Secondary Compare Share** | `/storage-2` | *(Blank)* | `Read Only` (`ro`) | Optional second share for side-by-side Read-Only comparison. |
| **Writable Sync Target** | `/storage-rw` | *(Blank)* | `Read/Write` (`rw`) | Opt-in scoped share (e.g., `/mnt/user/backups/`) for active merges/syncs. |
| **Remote Shares** | `/remotes` | *(Blank)* | `Read Only - Slave` (`ro,slave`) | Optional `/mnt/remotes/` mount for **Unassigned Devices** SMB/NFS shares. |
| **AppData Config** | `/config` | Variant-specific `appdata` | `Read/Write` (`rw`) | Isolated per-variant runtime config, TLS certs, saved sessions, and `BC5Key.txt`. |

---

## 🔑 Licensing & Legal Disclaimer
No licenses are included. You must secure your own license from Scooter Software.
Open `https://<UNRAID-IP>:3001` (Selkies) or `https://<UNRAID-IP>:5800` (noVNC) and enter your key via **Help -> Enter Key...**.

**Build Recipes & Templates (MIT License):** All `Dockerfile`s, GitHub Actions workflows, lockfiles, and Unraid `XML` templates in this repository are released under the [MIT License](LICENSE).

**Beyond Compare 5 (Proprietary):** Container builds install the unmodified evaluation package of Beyond Compare 5 from official Scooter Software servers. Independent project; not affiliated with or endorsed by Scooter Software.
