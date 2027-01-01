# Releasing bphysics

A release is a Git tag on `main`. Blood has no package registry. The two packages in `pkg/` share one version.

## Pick the version

While the major version is 0, a breaking change raises the minor number (0.1.0 → 0.2.0). Everything else raises the patch number (0.1.0 → 0.1.1). Renaming or removing a public name, or changing its parameters, is breaking.

## Make the release

The steps use 0.1.1 as the new version.

1. Set `version: "0.1.1"` in every `pkg/*/package.blood`.
2. Add a `## [0.1.1] - YYYY-MM-DD` section to [CHANGELOG.md](../CHANGELOG.md). Mark breaking changes with **Breaking**. Keep each entry on one line, because GitHub shows line breaks in release notes.
3. Replace the old version in the install commands of the [README](../README.md#use-the-packages).
4. Run the checks. `release-check` fails if a package version or the changelog section does not match the tag.

   ```sh
   make check
   make test
   make release-check TAG=v0.1.1
   ```

5. Commit and push to `main`.
6. Tag that commit and push the tag.

   ```sh
   git tag -a v0.1.1 -m "bphysics 0.1.1"
   git push origin v0.1.1
   ```

7. Create the GitHub release. This takes its notes from the changelog section.

   ```sh
   awk '/^## \[/ { on = index($0, "[0.1.1]") } on && !/^## /' CHANGELOG.md |
     gh release create v0.1.1 --verify-tag --title "bphysics 0.1.1" --notes-file -
   ```

Never move a published tag. Fix a mistake with the next patch version.

## Update bcompute

mpm, mpm-gpu, bcompute and bcompute-gpu live in [bcompute](https://github.com/esshka/bcompute). Do not edit them in `vendor/bcompute`. Change them there and [release bcompute](https://github.com/esshka/bcompute/blob/main/docs/releasing.md) first. Then move the submodule to the new tag, here v0.1.1.

```sh
git -C vendor/bcompute fetch --tags
git -C vendor/bcompute checkout v0.1.1
git add vendor/bcompute
```

Replace the old bcompute version in the [README](../README.md#workspace) and in [vendor/README.md](../vendor/README.md). Run `make check` and `make test`, then release bphysics. Run `make web` too if the live page should use the new version.
