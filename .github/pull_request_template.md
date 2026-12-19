## Summary
Briefly describe **what** changed and **why**.

Fixes / Closes: #<!-- issue number, or "N/A" -->

## Change Scope & Release Impact
> [!NOTE]
> Only changes touching `build-lock.json`, `kasmvnc/**`, or `novnc/**` trigger **`Release Container Images`** (`cd-release.yml`) after merge. Workflow, template, and documentation PRs validate in `development` without pushing new container images.

- [ ] **Container Image / Lockfile (`Triggers GHCR Publish`):** `build-lock.json`, `kasmvnc/**`, or `novnc/**`
- [ ] **APT Signing Key (`Full Verification; CODEOWNERS Review Required`):** [`SCOOTER_GPG_FPR`](SCOOTER_GPG_FPR)
- [ ] **Unraid XML Templates (`No Image Rebuild`):** `templates/unraid-dockerMan-template*.xml`
- [ ] **CI/CD & Governance (`CODEOWNERS Review Required`):** `.github/workflows/*`, `.github/dependabot.yml`, `.pinact.yaml`, or rulesets
- [ ] **Documentation / Helper Scripts (`Fast-Path Verify`):** `README.md`, `SECURITY.md`, or Unraid scripts

## Security & Quality Checklist

### General & EULA Hygiene (All PRs)
- [ ] **Clean Git Tree (EULA):** No proprietary Beyond Compare binaries, vendor icons, `BC5Key.txt` license keys, or secrets/PATs are committed.
- [ ] **Documentation Parity:** If ports, environment variables, mounts, or schedules changed, `README.md` and `SECURITY.md` are updated to match 100%.

### If Modifying `Dockerfile`s, `build-lock.json`, or `.github/SCOOTER_GPG_FPR`
- [ ] **HTTPS-Only Enforced:** Plain HTTP port `3000` remains stripped in `kasmvnc/Dockerfile`, and `SECURE_CONNECTION="1"` + `VNC_LOCALHOST_ONLY="1"` remain enforced in `novnc/Dockerfile`.
- [ ] **Cryptographic Pinning:** Base images use `@sha256` digests, the downloaded Scooter Software APT signing key matches the fingerprint in [`SCOOTER_GPG_FPR`](SCOOTER_GPG_FPR) before it is exported to the `Signed-By` keyring, and `bcompare` `.deb` SHA-256 verification remains intact.
- [ ] **Footprint Discipline:** Added packages use `--no-install-recommends`, clean `/var/lib/apt/lists/*`, and avoid bloating the lightweight `:novnc` (~300 MB) variant.

### If Modifying `templates/*.xml`
- [ ] **XML Well-Formedness:** Verified with `xmllint --noout templates/*.xml`.
- [ ] **Safe Defaults:** `/storage` defaults to `Mode="ro"` with a blank host path (never mounting `/mnt/user/` root or exposing `appdata`), `PASSWORD` / `VNC_PASSWORD` have `Required="true"` + `Mask="true"`, and `/config` paths stay isolated per variant (`beyondcompare-kasmvnc` vs. `beyondcompare-novnc`).

### If Modifying `.github/workflows/*`
- [ ] **Script-Injection Safe:** Zero `${{ ... }}` expressions interpolated directly inside `run:` blocks (all GitHub contexts/inputs passed strictly via `env:`).
- [ ] **Least Privilege & Action Pinning:** Top-level `permissions: {}` with minimal job-level scopes; newly added Actions are SHA-pinned with `# vX.Y.Z` comments (or ready for `pinact.yml`).

## Verification & Testing Performed
Describe how you tested these changes (e.g., `gate / Build verification` CI run, local `docker build`, `xmllint`, or testing on a disposable Unraid share):

```text
Paste test commands, image size delta, or verification notes here
```