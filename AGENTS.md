# Agent notes — XR1710G ImmortalWrt

This repository builds ImmortalWrt for the Gemtek/Brightspeed XR1710G
(`airoha/an7581`, profile `gemtek_xr1710g-ubi`, compat 2.0).

## Branches

- `mainline-base` — current line, based on `immortalwrt/master`; the device
  support comes from upstream.
- `pbodq2-base` — previous line (ImmortalWrt + pbodq2 overlay).
- `kaiwater/OpenWRT-W1700K-XR1710G` `fanboy-ubi2` — fanboy-based line and its
  releases.

## Build environment

- Build VM: Lima `qnap-test` (aarch64). Trees live in
  `/mnt/qnap/projects/xr1710g/` (`mainline`, `fanboy-ubi2`, `pbodq2-base`).
- `dl` is symlinked to `/mnt/qnap/dl`; ccache is `/mnt/qnap/ccache`.
- Go host bootstrap is `/opt/go-bootstrap`; the arm64 host cannot build
  `golang-bootstrap`. Keep
  `CONFIG_GOLANG_EXTERNAL_BOOTSTRAP_ROOT="/opt/go-bootstrap"` and
  `CONFIG_GOLANG_BUILD_BOOTSTRAP` unset.
- Local source-tarball cache: `http://192.168.2.141/Openwrt_Package_Downloads`
  (NAS `/Volumes/Web/Openwrt_Package_Downloads`), wired through
  `CONFIG_LOCALMIRROR`. See `docs/openwrt-local-dl-mirror.md` for how to
  publish new tarballs and regenerate the index.

## Conventions

- Pin upstream to a tag or fixed sha; never follow a moving branch head.
- Keep real MACs, SSIDs, internal addresses and tokens out of release notes and
  release assets.
- Validate on the device before releasing; back up firmware and
  `sysupgrade -b` config to iCloud first.
- The daily upstream report is `scripts/upstream-report.sh` (the user sends
  `q1`); interpret content differences, not commit counts (some upstreams
  force-push/rewrite history).

## Key docs

- `docs/xr1710g-mainline-base.md` — mainline migration and on-device validation
- `docs/xr1710g-mainline-gap.md` — upstream vs overlay differences
- `docs/xr1710g-fanboy-6.18.66-migration-dryrun.md` — fanboy line migration
- `docs/pbodq2-base.md` — build process and known pitfalls
- `docs/openwrt-local-dl-mirror.md` — local `dl` cache and index
