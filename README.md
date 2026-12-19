# Unraid Beyond Compare 5

[![PR Verification](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/ci-pr-verify.yml/badge.svg)](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/ci-pr-verify.yml)
[![Release Container Images](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/cd-release.yml/badge.svg)](https://github.com/mamanakis/unraid-beyondcompare/actions/workflows/cd-release.yml)

This repository provides a hardened, lockfile-driven CI/CD pipeline to build, verify, sign, and maintain private, Unraid-compatible **HTTPS-only** Docker containers for **Beyond Compare 5**.

The pipeline builds, smoke-tests, and vulnerability-scans two distinct container variants—each equipped with GPG-fingerprint + SHA-256 `.deb` verification, keyless SLSA provenance & Sigstore Cosign signing, Docker `HEALTHCHECK` probes, explicit Read-Only share mounts, isolated AppData directories, and Unraid v2 XML templates in `templates/`:

### KasmVNC Build (High Performance — Default)
* Wraps Beyond Compare 5 inside `ghcr.io/linuxserver/baseimage-kasmvnc:ubuntunoble` (digest-pinned in `build-lock.json`).
* **HTTPS-Only (`3001`):** Plain HTTP port `3000` is stripped inside the container image and at startup; supports bidirectional HTTPS clipboard sync, required Basic Authentication (`CUSTOM_USER` / `PASSWORD`), custom Let's Encrypt TLS certificates (`/config/ssl/`), and an Openbox right-click recovery menu.
* Footprint: ~1.1–1.2 GB extracted.

### noVNC Build (Lightweight)
* Wraps Beyond Compare 5 inside `jlesage/baseimage-gui:ubuntu-24.04-v4` (digest-pinned in `build-lock.json`).
* **HTTPS-Only (`5800`):** Bakes `SECURE_CONNECTION=1` and `VNC_LOCALHOST_ONLY=1` directly into the image so external unencrypted HTTP and raw VNC (`5900`) are disabled; supports required `VNC_PASSWORD` auth, hot-reloaded Let's Encrypt TLS certificates (`/config/certs/`), and automatic app-restart (`KEEP_APP_RUNNING=1`).
* Footprint: ~300 MB extracted.

### Supported Docker Tags & Safe Retention Policy
* `latest` or `kasmvnc`: Rolling KasmVNC variant *(retained indefinitely)*.
* `novnc`: Rolling `jlesage` lightweight variant *(retained indefinitely)*.
* `<version>-kasmvnc` / `<version>-novnc` (e.g., `5.2.8-33052-kasmvnc`): Current release tags for a Beyond Compare version.
* `<version>-<git_sha>-kasmvnc` / `<version>-<git_sha>-novnc` (e.g., `5.2.8-33052-a1b2c3d-kasmvnc`): **Truly immutable build-specific rollback tags** that are never overwritten when upstream base images rebuild.
* **Safe Per-Variant Retention (`prune-ghcr.yml`):** Defaults to **Dry-Run mode** (previewing candidates in the Job Summary). When live deletion is enabled (`GHCR_PRUNE_ENABLED=true`), it strictly allowlists `<version>-*-(kasmvnc|novnc)` tags, protects rolling/active tags plus at least the **2 newest historical versions per variant**, and prunes historical tags `>= 365 days` old.

---

## 🛡️ Defense-in-Depth Security & Pipeline Architecture

| Workflow | Environment / Scope | Purpose |
|---|---|---|
| `ci-pr-verify.yml` -> `_reusable-verify.yml` | `development` (Read-Only) | Runs on every PR/`merge_group` to `main`. Validates XML templates, runs Trivy IaC `Dockerfile` checks, verifies GPG fingerprint + `.deb` SHA-256, smoke-tests binaries + HTTPS-only config, and scans built images (`vuln,secret`) before merge. Reports **`gate / Build verification`**. |
| `cd-release.yml` -> `_reusable-publish.yml` | `release` (`main` Only) | Triggers **only** when `build-lock.json`, `kasmvnc/**`, or `novnc/**` changes on `main` (routine Dependabot/workflow updates **never** rebuild or push images). Publishes outdated/missing variants independently and signs digests keylessly via GitHub SLSA Provenance + Sigstore Cosign. |
| `update-lockfile.yml` | Scheduled (`Sun 03:21 UTC`) | Resolves GPG-signed Scooter Software APT `.deb` version + SHA-256 and upstream base-image `sha256` digests into root `build-lock.json` via PR (with native auto-merge), and triggers recovery if `:kasmvnc` or `:novnc` is missing in `ghcr.io`. |
| `pinact.yml` | Scheduled (`Sun 02:30 UTC`) | Pins floating GitHub Action tags to 40-character commit SHAs with `# vX.Y.Z` reverse-lookup comments (`min_age: 7` in `.pinact.yaml`) via PR. |
| `dependabot.yml` + `dependabot-auto-merge.yml` | Scheduled (`Sun 03:00 UTC`) | Batches routine weekly GitHub Actions updates into **1 single PR** after a **7-day supply-chain cooldown** (`cooldown: default-days: 7`), while allowing verified CVE security updates through immediately. |
| `prune-ghcr.yml` | Scheduled (`1st of Month`) | Generates a per-variant retention table in `$GITHUB_STEP_SUMMARY` (Dry-Run by default until `vars.GHCR_PRUNE_ENABLED == 'true'`). |

---

## ⚙️ Setting Up Your Private Build Chain

> **Important EULA & Package Visibility Notice:** While this Git repository contains only MIT-licensed build recipes (`Dockerfile`s, workflows, lockfiles, and XML templates), **the built container images contain the installed proprietary Beyond Compare 5 binary and Scooter Software icon inside their OCI layers**. Keep your `ghcr.io` package (and any optional Docker Hub repository) set to **Private** for personal/internal home-network use unless you have independently verified redistribution terms with Scooter Software.

### Step 1: Configure Environments, Ruleset & Secrets
1. **Fork** this repository and update `@mamanakis` in `.github/CODEOWNERS` (and `mamanakis` in `templates/*.xml`).
2. Run the repository's `gh` CLI bootstrap commands (or configure `Settings -> Environments` + `Settings -> Rules -> Rulesets`) to create:
   * **`development` environment:** Open to PR branches; zero secrets.
   * **`release` environment:** Restricted strictly to branch `main` (optional `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` secrets live here).
   * **`main-branch-release-gate` ruleset:** Requires PRs, linear history, `CODEOWNERS` review on `.github/` & `Dockerfile`s, and passing **`gate / Build verification`**.
3. *(Recommended)* Under **Settings -> Secrets and variables -> Actions**, add a repository-scoped Fine-Grained PAT named **`AUTOMERGE_PAT`** (**Contents**, **Pull requests**, and **Workflows**: *Read and write*) so `update-lockfile.yml` and `pinact.yml` PRs automatically trigger `PR Verification`.

### Step 2: Bootstrap `build-lock.json` & Publish Initial Images
1. Open the **Actions** tab, select **Update Build Lockfile**, and click **Run workflow**.
2. That run verifies Scooter Software's GPG fingerprint against [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR), writes the live `bcompare` version, `.deb` SHA-256, and upstream base-image digests into root `build-lock.json`, opens a PR, runs **`gate / Build verification`** in `development`, and auto-merges into `main`.
3. Upon merge to `main`, **Release Container Images** automatically publishes and signs both `:latest` (`:kasmvnc`) and `:novnc` in your private `ghcr.io/mamanakis/beyondcompare` registry.
4. Verify SLSA build provenance at any time with:
   ```bash
   gh attestation verify oci://ghcr.io/mamanakis/beyondcompare:latest --owner mamanakis
   ```

A change to [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR) alone triggers a full verification build for both variants, but does not trigger publishing. To republish both images after merging a fingerprint-only change, run **Release Container Images** on `main` with `force_publish_all` enabled.

---

## 🚀 Installing on Unraid (Home Network HTTPS Setup)

### 1. Authenticate Unraid to Your Private `ghcr.io` Package
1. Create a GitHub Personal Access Token (classic) with **`read:packages`** scope only.
2. On Unraid, log in via `--password-stdin` (and persist `/root/.docker/config.json` via `/boot/config/go` with `chmod 600`):
   ```bash
   echo "YOUR_READ_PACKAGES_PAT" | docker login ghcr.io -u mamanakis --password-stdin
   ```

### 2. Add Your Chosen Template from `templates/`
* **High-Performance Variant (`latest` / `kasmvnc`):** `templates/unraid-dockerMan-template.xml` (`PUID`/`PGID`, HTTPS-only port `3001`, AppData `/mnt/user/appdata/beyondcompare-kasmvnc`)
* **Lightweight Variant (`novnc`):** `templates/unraid-dockerMan-template-novnc.xml` (`USER_ID`/`GROUP_ID`, HTTPS-only port `5800`, AppData `/mnt/user/appdata/beyondcompare-novnc`)

1. Copy your chosen XML file(s) from `templates/` to `/boot/config/plugins/dockerMan/templates-user/`.
2. In Unraid **Docker -> Add Container**, select **`BeyondCompare`** or **`BeyondCompare-noVNC`**.
3. Replace `mamanakis` (**all lowercase**) in **Repository**.
4. Enter a required **WebUI Password** (`PASSWORD` on KasmVNC, or `VNC_PASSWORD` on noVNC).
5. Select specific Unraid shares for **Primary Compare Share (`/storage`, Read-Only)** (and optional **Secondary Compare Share `/storage-2`**) rather than mounting `/mnt/user/` root so `appdata` remains isolated from the desktop session.
6. *(Optional)* Map a specific destination folder to **Writable Sync Target (`/storage-rw`)** only when actively merging or syncing files.

### 3. Home-LAN Let's Encrypt TLS & Remote Access
> **⚠️ Network Security Warning:** Built-in KasmVNC Basic Auth and `jlesage` VNC password auth (truncated at 8 characters by the RFB protocol) are strictly for **trusted home-LAN defense-in-depth**. Never port-forward `3001` or `5800` to the internet; use **WireGuard / Tailscale VPN** or an MFA-protected HTTPS reverse proxy (SWAG, Caddy, Traefik + Authelia/Authentik).

To eliminate self-signed browser warnings on your home LAN without opening router ports, issue a certificate via **ACME `DNS-01`** (e.g., SWAG, Nginx Proxy Manager, or `acme.sh`) and either proxy to the container or sync `fullchain.pem` + `privkey.pem` directly into AppData using the Unraid **User Scripts** sync job:
* **KasmVNC native cert paths:** `/mnt/user/appdata/beyondcompare-kasmvnc/ssl/cert.pem` & `cert.key`
* **noVNC native cert paths:** `/mnt/user/appdata/beyondcompare-novnc/certs/web-fullchain.pem` & `web-privkey.pem` *(auto-reloaded every 60s)*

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

Open `https://<UNRAID-IP>:3001` (KasmVNC) or `https://<UNRAID-IP>:5800` (noVNC) and enter your key via **Help -> Enter Key...**.

**Build Recipes & Templates (MIT License):** All `Dockerfile`s, GitHub Actions workflows, lockfiles, and Unraid `XML` templates in this repository are released under the [MIT License](LICENSE).

**Beyond Compare 5 (Proprietary):** Container builds install the unmodified evaluation package of Beyond Compare 5 and WebUI icon from official Scooter Software servers (`scootersoftware.com`). Because **built OCI container images contain Scooter Software binaries and assets**, keep published container packages **Private** for licensed internal use unless redistribution is explicitly authorized by Scooter Software. Independent project; not affiliated with or endorsed by Scooter Software.