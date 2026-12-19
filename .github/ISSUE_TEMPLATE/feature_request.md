---
name: Feature request
about: Suggest an enhancement for the containers, Unraid XML templates, TLS tooling, or CI/CD pipeline
title: "[Feature]: "
labels: ["enhancement"]
assignees: ""
---

> [!NOTE]
> - **Upstream App Features:** Feature requests for the proprietary **Beyond Compare 5** application itself (UI features, comparison rules, or built-in FTP/SFTP/S3 protocols) should be submitted directly to **[Scooter Software](https://www.scootersoftware.com/support)** rather than this container build repository.
> - **Security Guardrails:** Enhancements must preserve this project's core security posture (HTTPS-only WebUIs, Read-Only default comparison mounts, isolated `/config` directories, and private-registry EULA compliance).

## Problem or Homelab Use Case
Describe the Unraid workflow, operational friction, or pipeline limitation you are trying to solve (e.g., *"When comparing files with CJK filenames in `:novnc`, glyphs render as boxes..."*).

## Proposed Solution
Provide a clear, specific description of what you would like added or changed (e.g., packages, environment variables, Unraid XML `<Config>` fields, Let's Encrypt script options, or GitHub Actions workflow behavior).

## Target Component(s)
- [ ] **KasmVNC Container** (`:latest` / `:kasmvnc` — `kasmvnc/Dockerfile`)
- [ ] **noVNC Container** (`:novnc` — `novnc/Dockerfile`, ~300 MB lightweight variant)
- [ ] **Both Container Variants** (shared packages, fonts, or startup scripts)
- [ ] **Unraid XML Templates** (`templates/unraid-dockerMan-template*.xml`)
- [ ] **CI/CD & Supply-Chain Pipeline** (`.github/workflows/*`, `build-lock.json`, `pinact`, Trivy, or GHCR pruning)
- [ ] **Unraid Helper Scripts / Documentation** (Let's Encrypt TLS sync script, `README.md`, `SECURITY.md`)

## Footprint & Security Impact
- **Estimated Image Size Impact:** `[None / Minimal (<10 MB) / Moderate — note whether this should apply only to :kasmvnc to keep :novnc lightweight]`
- **Permissions / Mount / Network Impact:** `[None / Requires opt-in env var or mount — confirm default /storage remains Read-Only and plain HTTP stays disabled]`

## Alternatives or Workarounds Considered
Describe any existing workarounds you have tried (such as Unraid `ExtraParams`, custom `/custom-cont-init.d/` scripts, or reverse-proxy rules) and why native support would be cleaner.

## Testing & Contribution
- [ ] I can test this change on a non-production Unraid share if a preview branch/PR is opened.
- [ ] I am interested in submitting a Pull Request for this enhancement.

## Additional Context
Add any reference links (LinuxServer / `jlesage` base-image docs, Unraid DockerMan XML specs, or screenshots) that help illustrate the request.
