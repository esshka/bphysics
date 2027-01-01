# Changelog

All notable changes for users of the packages in `pkg/`. They share one version.

Versions follow [SemVer](https://semver.org). While the major version is 0, a breaking change
raises the minor number and everything else raises the patch number.

## [0.1.0] - 2027-01-01

First tagged release of `bphysics` and `bphysics_gpu`.

### Changed

- **Breaking:** the namespace `bphysics.gpu` is now `bphysics_gpu`, to match its package. In bcompute
  0.1.0, `bcompute.gpu` and `mpm.gpu` are now `bcompute_gpu` and `mpm_gpu`.
- bcompute is a Git submodule in `vendor/bcompute`. The copies of its packages are gone.
