# Contributing to Unraid Beyond Compare 5

Thank you for helping improve this container build chain, Unraid templates, and DevSecOps pipeline!

> [!IMPORTANT]
> - **Security Vulnerabilities:** Do **not** open public Issues or Pull Requests for undisclosed security flaws. Report them privately via **[GitHub Security Advisories](../../security/advisories/new)** per [`SECURITY.md`](SECURITY.md).
> - **Proprietary App Requests:** Feature requests or bug reports for the **Beyond Compare 5** application binary itself belong upstream with **[Scooter Software](https://www.scootersoftware.com/support)**.

---

## 🧭 Two Ways People Use Forks of This Repository

Because built container images contain proprietary Scooter Software binaries inside their OCI layers and should remain **Private** on `ghcr.io`, most users fork this repository to run their own build chain. Keep these two workflows separate if you plan to contribute upstream:

| Goal | Recommended Branch Strategy |
|---|---|
| **1. Running Your Own Private `ghcr.io` Build Chain** | Follow [`README.md`](README.md) on your fork's `main` branch (configure `development` & `release` environments, `main-branch-release-gate` ruleset, `AUTOMERGE_PAT`, and run **Update Build Lockfile**). |
| **2. Submitting an Upstream Pull Request** | Create a clean feature branch directly from `upstream/main` so personal edits to `@your-github-username` in `CODEOWNERS`, `README.md`, or `templates/*.xml` (and fork-specific `build-lock.json` timestamps) are **not** included in your PR. |

### Keeping a Personal Fork Clean for Upstream PRs

```bash
# 1. Clone your fork and add the upstream repository remote
git clone https://github.com/<your-github-username>/unraid-beyondcompare.git
cd unraid-beyondcompare
git remote add upstream https://github.com/<upstream-owner>/unraid-beyondcompare.git

# 2. Always branch off a fresh upstream/main (not a personalized fork main)
git fetch upstream
git checkout -b feat/your-short-topic upstream/main
```

---

## 🔄 Pull Request Lifecycle & CI/CD Environments

Every Pull Request targeting `main` is governed by the **`main-branch-release-gate`** repository ruleset:

1. **Read-Only `development` Verification (`ci-pr-verify.yml` -> `_reusable-verify.yml`):**
   * Runs automatically on every `pull_request` and `merge_group` with **zero registry write credentials**.
   * **Fast Path (~10s):** PRs touching only documentation, issue/PR templates, or `templates/*.xml` validate XML well-formedness (`xmllint`), template security assertions, `build-lock.json` schema, and Trivy IaC rules without building Docker images.
   * **Full Build Path:** PRs touching `build-lock.json`, `kasmvnc/**`, `novnc/**`, `.trivyignore`, [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR), or shared CI/build scripts and verification/release workflows build both variants locally (`push: false`, `load: true`), verify Scooter Software's GPG key fingerprint + `.deb` SHA-256, run post-build smoke tests, and scan both images with **Aqua Trivy** (PR reports are informational; releases separately gate fixable high/critical vulnerabilities and secrets).
   * Must pass the required status check **`PR verification gate`**.
2. **Code Owner Review & Squash Merge (`CODEOWNERS`):**
   * Linear history is enforced (`Squash and merge`).
   * Changes touching `/.github/`, `/kasmvnc/Dockerfile`, or `/novnc/Dockerfile` require maintainer review via `.github/CODEOWNERS`.
3. **Post-Merge `release` Publishing (`cd-release.yml` -> `_reusable-publish.yml`):**
   * Workflow-only, template-only, and documentation-only changes do not directly trigger the push workflow. Daily reconciliation may publish when the deployed build inputs have changed.
   * Build-input changes, manual dispatch and scheduled reconciliation can enter the protected `release` environment. Release checks are run against the exact staged OCI digest before promotion.

---

## 🛡️ Non-Negotiable Security & Design Guardrails

All contributions must preserve the following invariants enforced by CI:

1. **Clean Git Tree (EULA & Secrets):**
   * Never commit proprietary Scooter Software binaries (`.deb`), downloaded vendor icons, `BC5Key.txt` license keys, or credentials/tokens.
   * Keep generic `your-github-username` placeholders intact in `templates/*.xml`, `README.md`, and `.github/CODEOWNERS`.
2. **HTTPS-Only Desktop Surface:**
   * **KasmVNC (`kasmvnc/Dockerfile`):** Plain HTTP port `3000` must remain stripped from `/defaults/default.conf` and `/custom-cont-init.d/10-disable-http.sh`; only HTTPS `3001` may be exposed.
   * **noVNC (`novnc/Dockerfile`):** `ENV SECURE_CONNECTION="1"` and `ENV VNC_LOCALHOST_ONLY="1"` must remain baked into the image so port `5800` enforces TLS and external raw VNC (`5900`) stays closed.
3. **Safe Unraid XML Defaults (`templates/*.xml`):**
   * Default comparison mounts (`/storage`, `/storage-2`) must stay **Read-Only (`Mode="ro"`)** with a blank `Default=""` host path so `/mnt/user/` root (and `/mnt/user/appdata`) is never mounted by default.
   * Writable access (`/storage-rw`) must remain optional (`Required="false"`, `Default=""`).
   * Authentication variables (`PASSWORD` on KasmVNC; `VNC_PASSWORD` on noVNC) must remain `Required="true"` and `Mask="true"`.
   * Keep `/config` defaults isolated per variant (`/mnt/user/appdata/beyondcompare-kasmvnc` vs. `/mnt/user/appdata/beyondcompare-novnc`).
4. **Cryptographic Build Pinning & Variant Footprint:**
   * Maintain `Signed-By` APT keyring scoping and explicit verification of Scooter Software's 40-character GPG fingerprint from [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR) plus `.deb` SHA-256 verification.
   * Use `--no-install-recommends`, purge build-only tools where appropriate, clean `/var/lib/apt/lists/*`, and avoid adding heavy dependencies to `novnc/Dockerfile` (~300 MB target).
5. **Hardened GitHub Actions Workflows (`.github/workflows/*.yml`):**
   * **Zero Script Injection:** Never interpolate `${{ ... }}` directly inside `run:` blocks—bind all GitHub contexts, inputs, and step outputs through `env:` variables first.
   * **Least Privilege:** Set top-level `permissions: {}` and grant minimal job-level permissions.
   * **Action Pinning & 7-Day Cooldown:** Pin third-party GitHub Actions to 40-character commit SHAs with trailing `# vX.Y.Z` comments using [`pinact`](https://github.com/suzuki-shunsuke/pinact) respecting `.pinact.yaml` (`min_age: 7`).

---

## 🧪 Local Pre-Flight Checks Before Opening a PR

Run the relevant checks locally from the repository root so `PR verification gate` passes on the first push:

```bash
# 1. Validate Unraid XML templates & security invariants
xmllint --noout templates/*.xml
! grep -q 'Target="3000"' templates/*.xml
! grep -Eq 'Target="/storage"[^>]*Mode="rw"' templates/*.xml

# 2. Validate the lock, fingerprint, and regression tests
python3 .github/ci/lockfile.py validate
python3 -m unittest discover -s tests -v
shellcheck -x --severity=warning scripts/*.sh .github/ci/*.sh

# 3. Run Trivy IaC / Dockerfile misconfiguration scan (if Trivy is installed)
trivy config --ignorefile .trivyignore --severity CRITICAL,HIGH,MEDIUM --exit-code 1 .

# 4. Verify GitHub Actions SHA pinning & version comments (if editing workflows)
python3 .github/ci/check-workflows.py  # requires PyYAML
actionlint

# 5. Build & smoke-test container variants locally (if editing Dockerfiles or the fingerprint)
docker build --build-arg SCOOTER_GPG_FPR="$(cat .github/SCOOTER_GPG_FPR)" -t local/beyondcompare:kasmvnc ./kasmvnc
docker run --rm --entrypoint /bin/bash local/beyondcompare:kasmvnc -ec \
  'test -x /usr/bin/bcompare && test -x /defaults/autostart && test -x /custom-cont-init.d/10-disable-http.sh'

docker build --build-arg SCOOTER_GPG_FPR="$(cat .github/SCOOTER_GPG_FPR)" -t local/beyondcompare:novnc ./novnc
docker run --rm --entrypoint /bin/sh local/beyondcompare:novnc -ec \
  'test -x /usr/bin/bcompare && test -x /startapp.sh && [ "$SECURE_CONNECTION" = "1" ] && [ "$VNC_LOCALHOST_ONLY" = "1" ]'
```

---

## 📝 Commit Message Conventions

Use concise [Conventional Commits](https://www.conventionalcommits.org/) prefixes so squash-merged history on `main` matches automated bot commits:

* `feat(kasmvnc): ...` / `feat(novnc): ...` — Container capabilities or package additions
* `fix(templates): ...` — Unraid DockerMan XML fixes
* `ci(workflows): ...` / `ci(actions): ...` — GitHub Actions, Trivy, `pinact`, or Dependabot changes
* `chore(lock): ...` — `build-lock.json` pin updates
* `docs: ...` — `README.md`, `SECURITY.md`, `CONTRIBUTING.md`, or template documentation

---

## 📜 License

By submitting a contribution to this repository, you agree that your contributed build recipes, scripts, templates, and documentation will be licensed under the repository's [MIT License](LICENSE).
