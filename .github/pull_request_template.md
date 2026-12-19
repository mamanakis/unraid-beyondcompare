## Summary
Briefly describe **what** changed and **why**.

Fixes / Closes: #<!-- issue number, or "N/A" -->

## Change Scope & Release Impact
> [!NOTE]
> Build inputs can trigger **`Release Container Images`** after merge to main. PRs use `development` without registry write access. Maintainers may also reconcile by dispatch or schedule.

- [ ] **Container Image / Lockfile (`Triggers GHCR Publish`):** `build-lock.json`, `selkies/**`, or `novnc/**`
- [ ] **APT Signing Key (`Full Verification; CODEOWNERS Review Required; Release Reconciliation`):** [`SCOOTER_GPG_FPR`](SCOOTER_GPG_FPR)
- [ ] **Unraid XML Templates (`No Image Rebuild`):** `templates/unraid-dockerMan-template*.xml`
- [ ] **CI/CD & Governance (`CODEOWNERS Review Required`):** `.github/workflows/*`, `.github/dependabot.yml`, `.pinact.yaml`, or rulesets
- [ ] **Documentation / Helper Scripts (`Fast-Path Verify`):** `README.md`, `SECURITY.md`, or Unraid scripts

## Security & Quality Checklist

### General & EULA Hygiene (All PRs)
- [ ] **Clean Git Tree (EULA):** No proprietary Beyond Compare binaries, vendor icons, `BC5Key.txt` license keys, or secrets/PATs are committed.
- [ ] **Documentation Parity:** If ports, environment variables, mounts, or schedules changed, `README.md` and `SECURITY.md` are updated to match 100%.

### If Modifying `Dockerfile`s, `build-lock.json`, or `.github/SCOOTER_GPG_FPR`
- [ ] **HTTPS-Only Host Mapping:** The Selkies template publishes only `3001` and startup rejects a missing password. Keep `SECURE_CONNECTION="1"` and `VNC_LOCALHOST_ONLY="1"` in `novnc/Dockerfile`. Do not publish all inherited ports.
- [ ] **Cryptographic Pinning:** Base images use `@sha256` digests, the downloaded Scooter Software APT signing key matches the fingerprint in [`SCOOTER_GPG_FPR`](SCOOTER_GPG_FPR) before it is exported to the `Signed-By` keyring, and `bcompare` `.deb` SHA-256 verification remains intact.
- [ ] **Footprint Discipline:** Added packages use `--no-install-recommends`, clean `/var/lib/apt/lists/*`, and avoid bloating the lightweight `:novnc` (~300 MB) variant.

### If Modifying `templates/*.xml`
- [ ] **XML Well-Formedness:** Verified with `xmllint --noout templates/*.xml`.
- [ ] **Safe Defaults:** `/storage` defaults to `Mode="ro"` with a blank host path (never mounting `/mnt/user/` root or exposing `appdata`), `PASSWORD` / `VNC_PASSWORD` have `Required="true"` + `Mask="true"`, and `/config` paths stay isolated per variant (`beyondcompare-selkies` vs. `beyondcompare-novnc`).

### If Modifying `.github/workflows/*`
- [ ] **Script-Injection Safe:** Zero `${{ ... }}` expressions interpolated directly inside `run:` blocks (all GitHub contexts/inputs passed strictly via `env:`).
- [ ] **Least Privilege & Action Pinning:** Top-level `permissions: {}` with minimal job-level scopes; all remote actions are SHA-pinned with `# vX.Y.Z` comments.

## Verification & Testing Performed
Describe how you tested these changes (e.g., `PR verification gate` CI run, local `docker build`, `xmllint`, or testing on a disposable Unraid share):

```text
Paste test commands, image size delta, or verification notes here
```
