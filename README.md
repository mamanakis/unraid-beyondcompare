# Unraid Beyond Compare 5

[![Docker Image CI](https://github.com/your-github-username/unraid-beyondcompare/actions/workflows/docker-build.yml/badge.svg)](https://github.com/your-github-username/unraid-beyondcompare/actions/workflows/docker-build.yml)

This repository provides a hardened, zero-configuration CI/CD build chain to build private, Unraid-compatible Docker containers for **Beyond Compare 5**.

The pipeline builds, smoke-tests, and vulnerability-scans two distinct container variants—each equipped with GPG-fingerprint-pinned APT installation, Docker `HEALTHCHECK` probes, read-only default array mounts, optional WebUI authentication, and preconfigured Unraid v2 XML templates in `templates/`:

### KasmVNC Build (High Performance — Default)
* Wraps the official Beyond Compare 5 package inside `ghcr.io/linuxserver/baseimage-kasmvnc:ubuntunoble`.
* Delivers high-framerate streaming over HTTPS (`3001`), bidirectional clipboard synchronization, dynamic window resizing, KasmVNC Basic Authentication (`CUSTOM_USER` / `PASSWORD`), and an Openbox right-click recovery menu.
* Footprint: ~1.1–1.2 GB extracted.

### noVNC Build (Lightweight)
* Wraps Beyond Compare 5 inside `jlesage/baseimage-gui:ubuntu-24.04-v4`.
* Uses a minimal `Xvfb` display server with TLS enabled by default (`SECURE_CONNECTION=1` on port `5800`), VNC password support (`VNC_PASSWORD`), and automatic app-restart (`KEEP_APP_RUNNING=1`).
* Footprint: ~300 MB extracted.

### Supported Docker Tags & Retention Policy
* `latest` or `kasmvnc`: Pulls the KasmVNC performance variant *(retained indefinitely)*.
* `novnc`: Pulls the resource-optimized `jlesage` lightweight variant *(retained indefinitely)*.
* `<version>-kasmvnc` / `<version>-novnc` (e.g., `5.2.8-33052-kasmvnc`): Immutable version-pinned tags generated automatically on every build for deterministic rollbacks.
  * **1-Year Retention Policy:** Historical version-pinned tags on `ghcr.io` are automatically pruned once they reach **1 year (`365 days`)** of age. Rolling tags (`latest`, `kasmvnc`, `novnc`), the currently active Beyond Compare version, and at least the **4 newest historical version tags** (2 per variant) are always protected from deletion.

---

## 🛡️ Security Architecture

1. **Read-Only Default Storage & Scoped Write Paths:** Both Unraid templates mount `/mnt/user/` to `/storage` as **Read-Only (`ro`)** by default so accidental edits or misclicks cannot modify your array, while providing an optional `/storage-rw` mount for explicitly scoped merge/sync folders.
2. **Encrypted WebUI & Defense-in-Depth Auth:** Unauthenticated HTTP port `3000` is removed from the KasmVNC template; both variants default to HTTPS (`3001` on KasmVNC, `5800` with `SECURE_CONNECTION=1` on noVNC) and expose masked password fields (`PASSWORD` / `VNC_PASSWORD`).
3. **GPG Fingerprint Pinning & Provenance:** Scooter Software's official APT signing key is verified against its full 40-character fingerprint (`EC34ED227AFAE3F2B3C901B6C1A7237B88298120`) before installation and scoped strictly via `Signed-By` in `/etc/apt/keyrings/scootersoftware.gpg`. Base image digests, `bcompare` versions, and published image digests are recorded in OCI labels and GitHub Actions **Job Summaries** (`$GITHUB_STEP_SUMMARY`) with zero automated commits pushed back to `main`.
4. **Automated Action SHA Pinning (`pinact`) + 7-Day Supply-Chain Cooldown:** `pinact` resolves floating GitHub Action tags into 40-character commit SHAs with verified `# vX.Y.Z` comments via Pull Request, while both `.pinact.yaml` (`min_age: 7`) and Dependabot (`cooldown: default-days: 7`) enforce a **7-day quarantine** on brand-new upstream releases (verified CVE security advisories still open immediately).
5. **Least-Privilege Split CI & Pre-Publish Trivy Scanning:** Pull requests and `main` builds execute an isolated `validate` job (`contents: read`) that runs Trivy IaC (`Dockerfile`) checks, builds both variants locally, asserts `dpkg-query` package versions, and scans both images for `CRITICAL`/`HIGH` vulnerabilities and secrets **before** the `publish` job can push to any registry.
6. **Independent Variant Self-Healing:** Scheduled runs inspect `:kasmvnc` and `:novnc` OCI manifests independently—distinguishing first-run `404`s from registry errors—so if one variant ever fails to publish, the next scheduled run automatically detects and rebuilds the stale variant.

---

## ⚙️ Setting Up Your Private Build Chain

> **Important EULA & Package Visibility Notice:** While this Git repository contains only MIT-licensed build recipes (`Dockerfile`s, workflows, and XML templates), **the built container images contain the installed proprietary Beyond Compare 5 binary and Scooter Software icon inside their OCI layers**. Keep your `ghcr.io` package (and any optional Docker Hub repository) set to **Private** for personal/internal use unless you have independently verified redistribution terms with Scooter Software.

### Step 1: Build to Private `ghcr.io` (Zero Secrets Required)
1. **Fork** this repository to your GitHub account.
2. Open the **Actions** tab in your fork (enable workflows if prompted).
3. Select **Docker Image CI** and click **Run workflow**.
4. Once complete, your private container package `ghcr.io/<your-github-username>/beyondcompare` is created automatically (GitHub defaults new `ghcr.io` packages to **Private**). View exact base digests, `bcompare` version, and published OCI digests directly inside the workflow run's **Summary** tab.

### Step 2: Optional Actions Secrets
Under **Settings > Secrets and variables > Actions** *(use **Actions secrets**, not Dependabot secrets)*:
* **Workflow SHA-Pinning PRs & Dependabot Auto-Merge (`AUTOMERGE_PAT`):** Because GitHub blocks the default `GITHUB_TOKEN` from pushing or merging changes to `.github/workflows/`, add a repository-scoped **Fine-Grained PAT** named `AUTOMERGE_PAT` granted **Contents**, **Pull requests**, and **Workflows** (*Read and write*) permissions. Both `pinact.yml` (opening SHA-pinning PRs) and `dependabot-auto-merge.yml` (squash-merging passing Dependabot PRs) share this single secret.
* **Optional Docker Hub Dual-Publishing:** Create a **private** `beyondcompare` repository on [Docker Hub](https://hub.docker.com/) and add `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (Read & Write PAT).

### Automated Weekly Schedule
* **Sundays at 02:30 UTC (`Pin GitHub Actions (pinact)`):** Scans `.github/workflows/*.yml` for any unpinned tags, resolves them via the GitHub API to 40-character commit SHAs with `# vX.Y.Z` reverse-lookup comments (`min_age: 7`), and opens/updates a PR for review (can also be triggered manually via **Run workflow** right after adding new actions).
* **Sundays at 03:00 UTC (`Dependabot`):** Checks for updates to SHA-pinned GitHub Actions that have cleared the **7-day supply-chain cooldown** (`cooldown: default-days: 7`), runs the `validate` build + Trivy scan on the PR, and squash-merges once `"Docker Image CI"` succeeds.
* **Sundays at 03:21 UTC (`Docker Image CI`):** Independently checks both `:kasmvnc` and `:novnc` against Scooter Software's APT repository and upstream base image digests, rebuilds/scans any outdated variant, uploads `trivy-kasmvnc` and `trivy-novnc` SARIF reports to **Security > Code scanning** (gracefully skipped on private repos without GHAS), writes build provenance to the **Job Summary**, and prunes `ghcr.io` version tags `>= 365 days` old.

---

## 🚀 Installing on Unraid

### 1. Authenticate Unraid to Your Private `ghcr.io` Package
Because your `ghcr.io` package stays **Private** by default, authenticate your Unraid server once so Docker can pull updates seamlessly:
1. On GitHub, go to **Settings > Developer settings > Personal access tokens > Tokens (classic)** and generate a token with **`read:packages`** scope only.
2. Open an Unraid terminal (or configure `/boot/config/go` to persist across Unraid reboots) and run:
   ```bash
   echo "YOUR_READ_PACKAGES_PAT" | docker login ghcr.io -u your-github-username --password-stdin
   ```
   *(To persist across Unraid reboots without storing cleartext commands in history, copy `/root/.docker/config.json` onto `/boot/config/docker-ghcr-auth.json` and restore it to `/root/.docker/config.json` in `/boot/config/go` with `chmod 600`).*

*(Optional Public Badges: Only if you have verified redistribution permission and intentionally set your `ghcr.io` package to Public, `ghcr-badge.egpl.dev` badges can query image tags/sizes without authentication).*

### 2. Add Your Chosen Template
* **High-Performance Variant (`latest` / `kasmvnc`):** `templates/unraid-dockerMan-template.xml` (`PUID`/`PGID`, HTTPS port `3001`)
* **Lightweight Variant (`novnc`):** `templates/unraid-dockerMan-template-novnc.xml` (`USER_ID`/`GROUP_ID`, HTTPS port `5800`)

1. Copy your chosen XML file(s) from `templates/` to your Unraid flash drive at:
   `/boot/config/plugins/dockerMan/templates-user/`
2. In the Unraid WebGUI, open **Docker > Add Container** and select **`BeyondCompare`** or **`BeyondCompare-noVNC`**.
3. Replace `your-github-username` (**all lowercase**) in **Repository**:
   * **KasmVNC:** `ghcr.io/your-github-username/beyondcompare:latest`
   * **noVNC:** `ghcr.io/your-github-username/beyondcompare:novnc`
4. **Set a WebUI Password** (`PASSWORD` on KasmVNC, or `VNC_PASSWORD` on noVNC).
5. *(Optional)* Set **Writable Sync Target (`/storage-rw`)** to a specific share (e.g., `/mnt/user/backups/`) if you plan to copy, sync, or delete files rather than only comparing them.
6. *(Optional)* Set **Remote Shares (`/remotes`)** to `/mnt/remotes/` if comparing external SMB/NFS shares mounted via Unraid's **Unassigned Devices** plugin.
7. Click **Apply**. Unraid's Docker tab will report **`(healthy)`** within ~30 seconds.

### 3. Accessing the WebUI Safely
> **⚠️ Network Security Warning:** Built-in desktop authentication (KasmVNC HTTP Basic Auth and `jlesage` VNC password auth—which the RFB/VNC protocol truncates at 8 characters) is designed strictly for **trusted LAN defense-in-depth**. **Never port-forward `3001` or `5800` directly to the internet.** For remote access, always connect through **WireGuard / Tailscale VPN** or place the container behind an authenticated HTTPS reverse proxy with MFA (e.g., Authelia, Authentik, Pangolin, or Cloudflare Access).

* **KasmVNC (`BeyondCompare`):** Open `https://<UNRAID-IP>:3001`, accept the local self-signed TLS certificate, and sign in with `CUSTOM_USER` (default `bcadmin`) and your `PASSWORD`.
  * *Tip:* Right-click anywhere on the desktop background -> **Beyond Compare 5** to relaunch the app if closed.
* **noVNC (`BeyondCompare-noVNC`):** Open `https://<UNRAID-IP>:5800` (`SECURE_CONNECTION=1` enables self-signed HTTPS by default) and enter your `VNC_PASSWORD`. If port `5800` is already used on Unraid, change the **Host Port** to an open port such as `5805`.

### Volume Mappings, Remote Shares & Permissions

| Template Field | Container Path | Default Host Path | Default Access Mode | Purpose |
|---|---|---|---|---|
| **Storage (Read-Only)** | `/storage` | `/mnt/user/` | `Read Only` (`ro`) | Safe, non-destructive comparison across all Unraid shares. |
| **Writable Sync Target (Optional)** | `/storage-rw` | *(Blank)* | `Read/Write` (`rw`) | Optional scoped path (e.g., `/mnt/user/backups/`) for active file merges/syncs. |
| **Remote Shares (Optional)** | `/remotes` | *(Blank)* | `Read Only - Slave` (`ro,slave`) | Optional `/mnt/remotes/` mount for **Unassigned Devices** SMB/NFS shares (`rw,slave` if writing). |
| **AppData Config** | `/config` | `/mnt/user/appdata/beyondcompare` | `Read/Write` (`rw`) | Stores your Beyond Compare 5 license (`BC5Key.txt`), sessions, and preferences. |

* **UID/GID Mapping Parity:** KasmVNC uses `PUID=99` / `PGID=100` while `jlesage` noVNC uses `USER_ID=99` / `GROUP_ID=100`, both matching Unraid's `nobody:users` alongside `UMASK=002` so files written to `/storage-rw` remain editable over Unraid SMB shares.
* **Why Slave Propagation on `/remotes`?** `ro,slave` ensures external SMB/NFS shares mounted or reconnected in Unassigned Devices appear dynamically inside `/remotes` without restarting the container. Switch the path mode in Unraid's template editor to `Read/Write - Slave` (`rw,slave`) only when intentionally syncing changes onto remote shares.

---

## 🔑 Licensing

1. Open the WebUI (`https://<UNRAID-IP>:3001` for KasmVNC, or `https://<UNRAID-IP>:5800` for noVNC).
2. In Beyond Compare, click **Help > Enter Key...** and paste your Beyond Compare 5 license key.

Because `/config` maps to `/mnt/user/appdata/beyondcompare`, your license and saved sessions persist across image updates. *(If running both variants simultaneously, assign a separate `/mnt/user/appdata/beyondcompare-novnc` path to the second container).*

---

## ⚖️ Legal & Disclaimer

**Build Recipes & Templates (MIT License):** All `Dockerfile`s, GitHub Actions workflows, Dependabot configurations, and Unraid `XML` templates in this repository are open-source under the [MIT License](LICENSE).

**Beyond Compare 5 (Proprietary):** During container builds, the CI pipeline installs the unmodified evaluation package of Beyond Compare 5 and WebUI icon directly from official Scooter Software servers (`scootersoftware.com`). While no proprietary binaries, icons, or license keys are stored in this Git repository, **resulting OCI container images built by CI contain Scooter Software software and assets**—keep built container packages **Private** for licensed personal/internal use unless redistribution is explicitly permitted by Scooter Software. Users are responsible for supplying a valid Beyond Compare 5 license key after evaluation. Independent project; not affiliated with or endorsed by Scooter Software.
