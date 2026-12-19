# Security Policy

## Supported Versions & Container Variants

Security updates are applied continuously to the `main` branch and published to the active **Beyond Compare 5 (`5.x`)** rolling container tags after passing automated verification in the `development` environment.

| Variant / Artifact | Tag / Branch | Supported | Notes |
|---|---|---|---|
| **Repository Build Chain & Templates** | `main` | ✅ Yes | Active `Dockerfile`s, GitHub Actions workflows, `build-lock.json`, and `templates/*.xml` |
| **Beyond Compare 5 — KasmVNC** | `:latest`, `:kasmvnc`, `:<active-5.x>-kasmvnc` | ✅ Yes | Rebuilt automatically on Beyond Compare `5.x` or `linuxserver/baseimage-kasmvnc:ubuntunoble` updates |
| **Beyond Compare 5 — noVNC** | `:novnc`, `:<active-5.x>-novnc` | ✅ Yes | Rebuilt automatically on Beyond Compare `5.x` or `jlesage/baseimage-gui:ubuntu-24.04-v4` updates |
| **Immutable Historical Rollback Tags** | `:<ver>-<git_sha>-(kasmvnc\|novnc)` | ⚠️ Rollback Only | Retained up to 365 days for deterministic rollback; **not** rebuilt with new OS/base-image patches |
| **Beyond Compare 4.x and older** | `< 5.0` | ❌ No | End of support in this build chain |

---

## Scope of This Policy

### In Scope (Report to This Repository)
* Container hardening regressions in `kasmvnc/Dockerfile`, `novnc/Dockerfile`, or startup scripts (`/custom-cont-init.d/10-disable-http.sh`, `/startapp.sh`)—such as unintended plain-HTTP exposure or privilege-drop failures.
* Unsafe defaults in `templates/unraid-dockerMan-template.xml` or `templates/unraid-dockerMan-template-novnc.xml` (e.g., overly broad volume mounts, missing authentication flags, or exposed unencrypted ports).
* CI/CD supply-chain weaknesses in `.github/workflows/*.yml`, `.github/dependabot.yml`, `.pinact.yaml`, or `build-lock.json` verification (GPG fingerprint checking, `.deb` SHA-256 validation, script injection, or excessive token permissions).
* Certificate handling bugs in the Unraid Let's Encrypt certificate sync helper script.

### Out of Scope / Upstream Components
* **Beyond Compare 5 Application Binary (`bcompare`):** Beyond Compare is proprietary software developed by [Scooter Software](https://www.scootersoftware.com/). Report vulnerabilities in the `bcompare` application itself directly to Scooter Software (`support@scootersoftware.com`). Once an updated `.deb` is published to Scooter Software's signed APT repository, `update-lockfile.yml` ingests it automatically.
* **Unfixed Upstream Ubuntu / Base-Image CVEs:** Upstream OS packages in `ghcr.io/linuxserver/baseimage-kasmvnc` and `jlesage/baseimage-gui` are scanned on every build with **Aqua Trivy** (`CRITICAL`/`HIGH`, `vuln,secret`). Upstream CVEs awaiting canonical Ubuntu or base-image patches are ingested automatically as soon as upstream base digests update.
* **Direct WAN Exposure Without VPN / Reverse Proxy Auth:** Built-in KasmVNC HTTP Basic Auth (`PASSWORD`) and `jlesage` RFB/VNC password authentication (`VNC_PASSWORD`, truncated to 8 characters by the VNC protocol) are designed strictly for **trusted home-LAN defense-in-depth**. Exposing ports `3001` or `5800` directly to the public internet without WireGuard/Tailscale VPN or an MFA-authenticated HTTPS reverse proxy (e.g., Authelia, Authentik, Pangolin) is an unsupported deployment configuration.

---

## Reporting a Vulnerability

**Please do NOT report undisclosed security vulnerabilities through public GitHub Issues, Discussions, or Pull Requests.**

### How to Submit a Report
1. Navigate to this repository's **[Security Advisories](../../security/advisories/new)** page and click **Report a vulnerability** to open a confidential GitHub Private Vulnerability Report.
2. Include as much of the following detail as possible to help reproduce and triage the issue quickly:
   * Affected file(s), workflow(s), Unraid XML template, or container variant (`kasmvnc` vs. `novnc`).
   * Step-by-step reproduction instructions or proof-of-concept configuration.
   * Concrete security impact (e.g., authentication bypass, unintended host filesystem write access, CI privilege escalation, or signature verification bypass).
   * Suggested remediation, if you already have one in mind.

### What to Expect After Reporting
* **Initial Acknowledgment:** Within **72 hours** (3 days) of submission.
* **Triage & Assessment Update:** Within **7 days**, confirming whether the report is accepted as an in-scope vulnerability, its severity assessment, and the planned fix approach (or a clear technical explanation if declined/out-of-scope).
* **Remediation & Coordinated Disclosure:**
  * **Accepted Findings:** Fixes are developed inside a private temporary fork associated with the GitHub Security Advisory, validated against the `development` environment checks, and merged to `main` within **14–30 days** (faster for critical template or CI exposures). Once patched images/templates are published, the advisory will be disclosed publicly with reporter credit (unless anonymity is requested).
  * **Declined Findings:** If an issue stems from an unsupported external configuration (such as WAN port-forwarding) or upstream vendor code, we will close the private report with guidance on upstream reporting or documentation clarifications where helpful.

---

## Built-In Supply-Chain & Runtime Controls

Consumers deploying this repository can rely on and independently verify the following controls:

1. **HTTPS-Only Container Listeners:** Plain HTTP (`3000` on KasmVNC; unencrypted `5800` and external raw VNC `5900` on noVNC) is checked with both images booted under their supported defaults. The Unraid templates and Docker examples must supply the variant password and retain the secure networking settings. Do not expose test staging tags or override the TLS and loopback controls.
2. **Cryptographically Locked Inputs:**
   * **Scooter Software APT Signing Key Fingerprint:** Pinned in the code-owner-protected [`.github/SCOOTER_GPG_FPR`](.github/SCOOTER_GPG_FPR). The downloaded key is verified against that fingerprint before export to the APT keyring scoped by `Signed-By` (`/etc/apt/keyrings/scootersoftware.gpg`).
   * **Package & Base Integrity:** Exact `bcompare` version, `.deb` SHA-256 checksum, and upstream base-image `@sha256` digests are locked in `build-lock.json`. The package must match the lock before installation; the release smoke test checks the installed version and exercises the actual staged digest.
3. **Hardened CI/CD & 7-Day Dependency Cooldown:**
   * GitHub Actions are pinned to full 40-character commit SHAs via `pinact` (`.pinact.yaml` `min_age: 7`) and updated weekly by Dependabot with a **7-day supply-chain cooldown** (`cooldown: default-days: 7`) while verified CVE advisories bypass cooldown immediately.
   * PR verification uses no registry write credentials and is enforced through the aggregate `PR verification gate`. Publishing is restricted to the protected `main` branch and the `release` environment. Production promotion is blocked on detected secrets or fixable high/critical vulnerabilities.
4. **Verifying Published Container Signatures & SLSA Provenance:**
   Rolling tags are moved only after the staged digest has been tested and required verification has passed. GitHub provenance and Cosign are required by default; private source repositories without Enterprise Cloud must explicitly disable GitHub attestations and keep Cosign enabled. Docker Hub, when configured, stores the same digest with its own verified Cosign signature. Verify by digest:
   ```bash
   # Verify GitHub SLSA Build Provenance (replace <owner> with your GitHub username)
   gh attestation verify oci://ghcr.io/<owner>/beyondcompare@sha256:<digest> --repo <owner>/unraid-beyondcompare

   # Verify Sigstore Cosign OIDC Signature (if ENABLE_KEYLESS_COSIGN != false)
   cosign verify \
     --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
     --certificate-identity-regexp "^https://github.com/<owner>/unraid-beyondcompare/\.github/workflows/_reusable-publish\.yml@refs/heads/main$" \
     ghcr.io/<owner>/beyondcompare@sha256:<digest>
   ```
