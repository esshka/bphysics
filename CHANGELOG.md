# Changelog

All notable changes for users of the packages in `pkg/`. They share one version.

Versions follow [SemVer](https://semver.org). While the major version is 0, a breaking change
raises the minor number and everything else raises the patch number.

## [0.2.2] - 2027-01-02

### Added

- `System.tile_layout()` reports the transfer layout selected for the device, including workgroup storage and any fallback.

### Changed

- Updated bcompute to [0.2.3](https://github.com/esshka/bcompute/releases/tag/v0.2.3). Repeated `System.snapshot()` calls reuse cached particle data and still wait for work submitted to the same queue.

### Fixed

- Packed transfers now use 32-bit component sums when the packed copies exceed the device's workgroup storage limit. This lets tile 6 run at the requested particle count and fixed-point scale, including with a pump or drain.
- The sluice benchmark reports GPU timings through 2,048 frames, including the interval between query sets. It explains when missing or invalid timestamps require wall timing alone.

## [0.2.1] - 2027-01-01

### Changed

- bcompute is at 0.2.1. Drivers can no longer fuse float operations on Vulkan, so the last bits of results there differ from 0.2.0.

## [0.2.0] - 2027-01-01

### Added

- `System.patch_terrain` changes the static rock between two ticks. It takes a field from `mpm.Field.live` and the blocks from `Field.update`.
- `System.restart` starts again with other water on other rock, without compiling a shader.
- `Options { drain: true }` lets water leave for good at the sides and the bottom of the grid. It excludes a return path.

### Changed

- bcompute is at 0.2.0.
- **Breaking** for WebAssembly builds with `bgpu_window`: the module imports `bgpu_window_hold`, even if it never holds the mouse. Serve `bgpu-window/web.js` of bcompute 0.2.0 with it.

## [0.1.0] - 2027-01-01

First tagged release of `bphysics` and `bphysics_gpu`.

### Changed

- **Breaking:** the namespace `bphysics.gpu` is now `bphysics_gpu`, to match its package. In bcompute
  0.1.0, `bcompute.gpu` and `mpm.gpu` are now `bcompute_gpu` and `mpm_gpu`.
- bcompute is a Git submodule in `vendor/bcompute`. The copies of its packages are gone.
