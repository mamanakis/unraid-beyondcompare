# Changelog

## Unreleased
- Replace the default KasmVNC variant with LinuxServer.io Selkies on Debian Trixie (`:latest`, `:selkies`). The noVNC image and its Unraid template are unchanged.
- Use fresh Selkies AppData and HTTPS `3001`. The host TLS sync job now targets noVNC only; use an authenticated reverse proxy for a managed Selkies certificate.
- Retire KasmVNC publishing, preserve its historical tags, and remove its temporary Trivy vulnerability exception. Re-bootstrap the signed package and base-image pins before publishing.

-------------
2026-12-18
Manual trigger or source code update (BC 4.4.7-28397)

-------------
2026-11-15
Beyond Compare V 5.2.8-33052

-------------
2026-10-29
Beyond Compare V 5.2.7-32913
