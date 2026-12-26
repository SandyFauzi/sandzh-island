# Sandzh Island maintenance

- This repository is the canonical Windows source. Use the installed **Sandzh Island** Start menu entry for everyday use. Old side-by-side builds are retained for reference.
- Check the working tree and read the current README before continuing an earlier design. Preserve uncommitted work. The current design has live activities in the collapsed capsule, a spring transition, a conditional Convert tab, and pages under `pages/`.
- When asked to publish, update `VERSION`, validate the package, and publish a matched Git tag and GitHub Release with the installer, portable ZIP, and SHA-256 checksums. Set the release as Latest so the links in the README resolve to it.
- Reinstall into the existing per-user install location when asked to update the local default. Verify the Start menu target. Keep the existing start-with-Windows preference and settings in `%LOCALAPPDATA%\SandIsland`.
