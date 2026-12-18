# Unraid Beyond Compare 5

[![Docker Image CI](https://github.com/your-github-username/unraid-beyondcompare/actions/workflows/docker-build.yml/badge.svg)](https://github.com/your-github-username/unraid-beyondcompare/actions/workflows/docker-build.yml)
[![Beyond Compare Version](https://ghcr-badge.egpl.dev/your-github-username/beyondcompare/latest_tag?ignore=latest,kasmvnc,novnc,*-novnc,sha256*&label=beyond%20compare&color=%23f58220)](https://github.com/your-github-username/unraid-beyondcompare/pkgs/container/beyondcompare)
[![KasmVNC Image Size](https://ghcr-badge.egpl.dev/your-github-username/beyondcompare/size?tag=latest&label=kasmvnc%20size&color=%230db7ed)](https://github.com/your-github-username/unraid-beyondcompare/pkgs/container/beyondcompare)
[![noVNC Image Size](https://ghcr-badge.egpl.dev/your-github-username/beyondcompare/size?tag=novnc&label=novnc%20size&color=%232ea44f)](https://github.com/your-github-username/unraid-beyondcompare/pkgs/container/beyondcompare)

This repository provides an automated, zero-configuration build chain to create modern, Unraid-compatible Docker containers for **Beyond Compare 5**.

The deployment builds two distinct base image variants—both equipped with built-in Docker healthchecks, automated Trivy vulnerability scanning, SMB-safe permissions, and preconfigured Unraid XML templates:

### KasmVNC Build (High Performance — Default)
* Wraps the official Beyond Compare 5 package inside `ghcr.io/linuxserver/baseimage-kasmvnc:ubuntunoble`.
* Delivers a high-framerate streaming experience with bidirectional HTTPS clipboard synchronization, dynamic window resizing, and an Openbox right-click recovery menu.
* Lean footprint (~1.1–1.2 GB extracted) with unnecessary desktop/hardware bloat stripped out.

### noVNC Build (Lightweight)
* Wraps the application inside `jlesage/baseimage-gui:ubuntu-24.04-v4`.
* Utilizes a minimal `Xvfb` display server with automatic app-restart support (`KEEP_APP_RUNNING=1`) to strictly conserve Unraid cache drive space and system RAM.
* Requires approximately 300 MB of extracted disk space.

### Supported Docker Tags & Retention Policy
* `latest` or `kasmvnc`: Pulls the feature-rich KasmVNC performance variant *(retained indefinitely)*.
* `novnc`: Pulls the resource-optimized `jlesage` lightweight variant *(retained indefinitely)*.
* `<version>-kasmvnc` / `<version>-novnc` (e.g., `5.2.8-33052-kasmvnc`): Immutable version-pinned tags generated automatically on every build for safe rollbacks.
  * **1-Year Retention Policy:** Historical version-pinned tags on `ghcr.io` are automatically pruned once they reach **1 year (`365 days`)** of age. Rolling tags (`latest`, `kasmvnc`, `novnc`), the currently active Beyond Compare version, and at least the **4 newest historical version tags** (2 per variant) are always protected from deletion.

[📖 View Build History & Changelog](CHANGELOG.md)

---

## Why build it this way?
1. **100% Clean & EULA-Compliant:** Hosts **no proprietary code, binaries, or copyrighted image assets** in git.
2. **Scoped Security, Trivy Scanning & Self-Maintaining CI:** Configures Scooter Software's official APT repository using modern dearmored GPG keyrings (`signed-by`), scans every built image with SHA-pinned **Aqua Trivy** (`CRITICAL`/`HIGH` SARIF reports uploaded to GitHub Code Scanning), and uses **Dependabot** + auto-merge to keep GitHub Actions updated automatically.
3. **Fast Smart-Diff CI & BuildKit Caching:** Weekly checks inspect remote OCI version labels and upstream APT package indices in seconds—rebuilding **only** when Beyond Compare or a base image updates, accelerated by scoped GitHub Actions BuildKit layer caching (`type=gha`).
4. **Zero-Config Registry Publishing & Automated Cleanup:** Publishes straight to **GitHub Container Registry (`ghcr.io`)** out of the box using GitHub's built-in `GITHUB_TOKEN` (with optional dual-publishing to Docker Hub) and automatically prunes stale version tags older than 1 year.
5. **Native Unraid Health Monitoring & Persistence:** Includes lightweight container `HEALTHCHECK` probes visible directly in Unraid's Docker tab and stores your license key persistently in `appdata`.

---

## ⚙️ Setting Up the Automated Build Chain

### Option A: Zero-Config GitHub Container Registry (`ghcr.io` — Recommended)
No external accounts, tokens, or repository secrets are required to build, scan, publish, and prune images!

1. **Fork** this repository to your own GitHub account (and replace `your-github-username` in `README.md` and the XML templates if desired).
2. Go to the **Actions** tab in your forked repository (enable workflows if prompted by GitHub).
3. Select **Docker Image CI** on the left and click **Run workflow**.
4. Once the first build completes, check the **Packages** section on your repository's main page (`beyondcompare`):
   * If GitHub created the package as *Private*, open the package -> **Package settings** -> **Change visibility** -> set to **Public** so Unraid and the `README.md` version/size badges can read `ghcr.io/<your-github-username>/beyondcompare` without credentials.

### Option B: Optional Actions Secrets (Docker Hub Dual-Publish & Hands-Free Dependabot Merges)
In your GitHub repository under **Settings > Secrets and variables > Actions** *(use **Actions secrets**, not Dependabot secrets)*, you can optionally configure:
* **Docker Hub Dual-Publishing:** Create a public `beyondcompare` repo on [Docker Hub](https://hub.docker.com/) and add `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (Read & Write PAT) to push to both registries simultaneously.
* **Hands-Free Workflow Auto-Merging (`AUTOMERGE_PAT`):** Because GitHub prevents the default `GITHUB_TOKEN` from merging PRs that edit `.github/workflows/` files, add a repository-scoped **Fine-Grained PAT** named `AUTOMERGE_PAT` in **Actions secrets** granted **Contents**, **Pull requests**, and **Workflows** (*Read and write*) permissions so passing Dependabot PRs squash-merge automatically.

**Automated Weekly Schedule & Security Scanning:**
* **Sundays at 03:00 UTC:** Dependabot checks for updated GitHub Actions versions (including SHA-pinned security actions), triggers a full PR test build and local Trivy scan, and squash-merges once `"Docker Image CI"` passes.
* **Sundays at 03:21 UTC:** The CI workflow checks for new Beyond Compare 5 releases or updated upstream base images, rebuilds and scans affected variants, uploads SARIF reports (`trivy-kasmvnc` and `trivy-novnc`) to the repository's **Security > Code scanning** tab, logs updates to `CHANGELOG.md`, and prunes `ghcr.io` version tags **1 year (`365 days`) or older**.
* **Managing Upstream Advisories:** Trivy scans focus on fixable `CRITICAL` and `HIGH` vulnerabilities (`ignore-unfixed: true`) in non-blocking audit mode so upstream Ubuntu base-image patch delays never interrupt Beyond Compare updates. Accepted upstream CVEs can be suppressed via a root `.trivyignore` file, and SARIF uploads skip gracefully on private forks without GitHub Advanced Security.

---

## 🚀 Installing on Unraid

Dedicated Unraid v2 XML templates are provided for **both** variants, defaulting to `ghcr.io` with icons, ports, healthcheck support, optional remote-share mounts, and SMB-friendly permissions (`UMASK=002`).

### 1. Choose Your Template
* **High-Performance Variant (`latest` / `kasmvnc`):** Download `unraid-dockerMan-template.xml`
* **Lightweight Variant (`novnc`):** Download `unraid-dockerMan-template-novnc.xml`

### 2. Add to Unraid
1. Copy your chosen XML file(s) onto your Unraid flash drive at:
   `/boot/config/plugins/dockerMan/templates-user/`
2. In the Unraid WebGUI, open the **Docker** tab and click **Add Container**.
3. Select **`BeyondCompare`** (KasmVNC) or **`BeyondCompare-noVNC`** (Lightweight) from the **Template** dropdown.
4. **Update the Repository field** by replacing `your-github-username` (must be **all lowercase**) with your GitHub handle:
   * **KasmVNC (`ghcr.io`):** `ghcr.io/your-github-username/beyondcompare:latest`
   * **noVNC (`ghcr.io`):** `ghcr.io/your-github-username/beyondcompare:novnc`
   * *(Or `your-dockerhub-username/beyondcompare:latest` / `:novnc` if pulling from Docker Hub).*
5. *(Optional)* If you use Unraid's **Unassigned Devices** plugin to mount external NAS or Windows SMB/NFS shares, fill in **`/mnt/remotes/`** in the **Remote Shares (Optional)** field (leave blank if unused).
6. Click **Apply**. Once started, Unraid's Docker tab will report the container status as **`(healthy)`** within ~30 seconds.

### 3. Accessing the WebUI
* **KasmVNC (`BeyondCompare`):** Open `https://<UNRAID-IP>:3001` (accept the self-signed certificate warning; HTTPS is required by modern browsers for seamless clipboard sync) or `http://<UNRAID-IP>:3000`.
  > **Tip:** If you close Beyond Compare inside KasmVNC, **right-click** anywhere on the desktop background and click **Beyond Compare 5** to relaunch it.
* **noVNC (`BeyondCompare-noVNC`):** Open `http://<UNRAID-IP>:5800` (if port `5800` is already bound by another container on Unraid, change the **Host Port** in the template UI to an open port like `5805`). Beyond Compare automatically relaunches if closed (`KEEP_APP_RUNNING=1`).

### Volume Mappings, Remote Shares & Permissions

| Template Field | Container Path | Default Host Path | Access Mode | Purpose |
|---|---|---|---|---|
| **Storage** | `/storage` | `/mnt/user/` | `Read/Write` | Grants access to your local Unraid array and user shares. |
| **Remote Shares (Optional)** | `/remotes` | *(Blank)* | `Read/Write - Slave` | Set to `/mnt/remotes/` to compare external SMB/NFS shares mounted via Unraid's **Unassigned Devices** plugin. Leave blank if unused. |
| **AppData Config** | `/config` | `/mnt/user/appdata/beyondcompare` | `Read/Write` | Stores your Beyond Compare 5 license (`BC5Key.txt`), saved sessions, and preferences. |

* **Built-In Remote Protocols:** Beyond Compare 5 natively supports **FTP, FTPS, SFTP, WebDAV, Amazon S3, Dropbox, OneDrive, and Subversion** directly inside the app (Pro edition required for SFTP/Cloud profiles).
* **Why `Read/Write - Slave` on `/remotes`?** Slave mount propagation ensures remote SMB/NFS shares mounted or reconnected in Unassigned Devices appear dynamically inside `/remotes` without restarting the container, while leaving the default blank prevents Docker mount errors on servers without Unassigned Devices installed.
* **`UMASK=002`:** Preconfigured in both templates so files copied or merged onto `/storage` or `/remotes` retain group write permissions (`nobody:users`), preventing "Permission Denied" errors over Unraid SMB shares.

---

## 🔑 Licensing

Once the container is running:
1. Open the WebUI (`https://<UNRAID-IP>:3001` for KasmVNC, or `http://<UNRAID-IP>:5800` for noVNC).
2. Inside Beyond Compare, click **Help > Enter Key...**
3. Paste your valid Beyond Compare 5 license key (on noVNC over HTTP, use the slide-out clipboard panel on the left edge of the browser window).

Because `/config` is mapped to `/mnt/user/appdata/beyondcompare`, your license key and sessions persist across container updates and even when switching between `:latest` and `:novnc` (if running both variants *simultaneously*, assign a separate `/mnt/user/appdata/beyondcompare-novnc` folder to the second container).

---

## ⚖️ Legal & Disclaimer

**Code & Templates (MIT License):** The `Dockerfile`s, GitHub Actions workflows, Dependabot config, and Unraid `XML` templates provided in this repository are open-source and released under the [MIT License](LICENSE).

**Beyond Compare (Proprietary):** This build chain installs the stock, unactivated evaluation version of Beyond Compare 5 directly from official Scooter Software repositories. During the build process, the official Beyond Compare icon is downloaded from Scooter Software's servers to brand the WebUI. In compliance with the Beyond Compare 5 EULA, **no license keys, proprietary binaries, or copyrighted assets are hosted or distributed within this repository**. Users are solely responsible for supplying their own valid license key via the WebUI after evaluation. This repository is independent and not affiliated with or endorsed by Scooter Software.
