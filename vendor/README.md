# Vendored sources

- [bcompute](https://github.com/esshka/bcompute) is temporarily pinned to [PR #12](https://github.com/esshka/bcompute/pull/12) at `0514115b393f9e48ee66a72470279be9d9fa362a` for testing. It supplies bcompute,
  bcompute-gpu, mpm and mpm-gpu, and the [bgpu and bnaga sources](bcompute/vendor/README.md) they share.
  Change mpm there, tag a release, then move the submodule to the tag.
- bbox3d is the runtime of [Joseluk/bbox3d](https://github.com/Joseluk/bbox3d/tree/16ed1bce7accd2f0bc38b3532af1faf3930b14ff/pkg/bbox3d)
  0.2.4, excluding *_tests.blood. See [license](bbox3d/LICENSE) and
  [third-party notices](bbox3d/THIRD-PARTY-NOTICES.md).

[site/live/bgpu.js](../site/live/bgpu.js) and [site/live/web.js](../site/live/web.js) are
`bgpu-hal/web/bgpu.js` of the same bgpu revision and `bgpu-window/web.js` of bcompute, both unchanged.
Copy `web.js` again when the submodule moves, because a module only starts with the one that it was built with.

After a clone without `--recurse-submodules`, run `git submodule update --init`.
