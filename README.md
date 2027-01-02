<h1 align="center"><img src="site/mark.svg" width="32" alt=""> bphysics</h1>

<p align="center">
  <strong>Two-way coupling between GPU water and rigid bodies in <a href="https://github.com/anomalyco/blood">Blood</a></strong>
</p>

<p align="center">
  <a href="https://github.com/anomalyco/blood/releases/tag/v0.0.30"><img alt="Blood 0.0.30" src="https://img.shields.io/badge/Blood-0.0.30-b51d39?style=flat-square"></a>
  <a href="https://github.com/esshka/bcompute"><img alt="bcompute MLS-MPM" src="https://img.shields.io/badge/bcompute-MLS--MPM-146882?style=flat-square"></a>
  <a href="https://github.com/Joseluk/bbox3d"><img alt="bbox3d 0.2.4" src="https://img.shields.io/badge/bbox3d-0.2.4-37465d?style=flat-square"></a>
</p>

<p align="center">
  <a href="https://esshka.github.io/bphysics/live/"><strong>Run in your browser</strong></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/integration.md">Engine API</a> ·
  <a href="docs/sluice.md">Demo guide</a> ·
  <a href="docs/benchmarks.md">Benchmarks</a> ·
  <a href="site/coupled.mp4">Watch the sluice</a>
</p>

[![A closed sluice, the first impact on the wheel and the flow under load](site/sequence.jpg)](site/coupled.mp4)

<p align="center"><strong>Gate closed &nbsp; · &nbsp; First impact &nbsp; · &nbsp; Under load</strong><br>One million water particles on a 112³ grid. Ten blades on a free hinge.</p>

bphysics connects [bcompute](https://github.com/esshka/bcompute) and [bbox3d](https://github.com/Joseluk/bbox3d). Water pushes the blades. As the wheel turns, each blade changes the direction and speed of the water hitting it. The same mechanism works with moving boxes, rounded boxes, capsules and spheres.

The sluice demo lets you change the gate opening, disconnect the generator and switch off the return pump. The wheel has no motor. Disable the transfer of impulses to bbox3d and the wheel stays still.

## Quick start

> [!IMPORTANT]
> **Clone with `--recurse-submodules`.** bcompute is a Git submodule, and nothing builds without it. In an existing clone, run `git submodule update --init`.
>
> **`blood pkg add` does not work for bphysics.** To use it in your project, [add it as a submodule](#use-the-packages).

Try the [live sluice](https://esshka.github.io/bphysics/live/) without installing anything. It is the same program compiled to WebAssembly and needs WebGPU in Chrome or Edge 137, Firefox 153, Safari 27 or newer.

To run it natively, install [Blood 0.0.30](https://github.com/anomalyco/blood/releases/tag/v0.0.30), a compatible Clang and Make. Runtime dependencies are [vendored](vendor/README.md), with bcompute as a Git submodule.

```sh
git clone --recurse-submodules https://github.com/esshka/bphysics
cd bphysics
make all
./build/sluice
```

The default scene starts with 1,000,000 particles. After 0.75 seconds the gate starts opening to 75%. Press **B** to disconnect the generator, then **G** to close the gate and watch the wheel coast.

On macOS, `make mac-app` builds `build/bphysics.app`. The app is signed ad hoc for local use and has no Apple notarization. `make bundle` creates a ZIP in `out/`. We measured the demo on Apple M1 Max with Metal and on an RTX 4080 SUPER with Vulkan.

| Control | Action |
|---|---|
| Slider · **G** · **↑ / ↓** | Set the gate target, open or close it, adjust by 5 percentage points |
| **0** · **1** · **2** · **3** · **4** | Set 0%, 25%, 50%, 75% or 100% |
| **B** · **P** | Toggle generator load or return pump |
| Drag or **← / →** · scroll · **C** | Orbit, zoom, reset the camera |
| **Space** · **N** · **R** | Pause or resume, advance one tick, restart |
| **H** · **Esc** | Toggle instruments, quit |

## Performance

**1,000,000 particles · 112³ grid · 4 × 1/240 s per tick**

RTX 4080 SUPER · Vulkan · Windows 11

| Offscreen run | Time per frame | GPU interval p95 | Throughput |
|---|---:|---:|---:|
| 1600 × 900 | 1.84 ms | 1.98 ms | 543.98 FPS |
| 1600 × 900 after 8 s of flow | 1.86 ms | 1.99 ms | 538.66 FPS |
| 1920 × 1080 | 1.90 ms | 2.05 ms | 525.93 FPS |

Apple M1 Max · Metal

| Offscreen run | Time per frame | GPU interval p95 | Throughput |
|---|---:|---:|---:|
| 1600 × 900 | 10.38 ms | 13.93 ms | 96.32 FPS |
| 1600 × 900 after 8 s of flow | 10.97 ms | 14.08 ms | 91.18 FPS |
| 1920 × 1080 | 10.34 ms | 13.79 ms | 96.71 FPS |

Each frame includes the rigid world, four fluid substeps, two-way contact, water rendering, shadows and instruments. The first row reports the median of three runs for each column. The remaining rows are single runs. GPU intervals measure time between consecutive render completions.

The windowed run displayed **59.62 new simulation frames/s** at 1600 × 900. On high-refresh displays the renderer reuses filtered textures between simulation ticks. See [timings, outliers and raw measurements](docs/benchmarks.md).

### Next to other engines

The same sluice without the return pump on the RTX 4080 SUPER, physics only, in milliseconds per 1/60 s tick. Lower is better.

| Engine | Method | 250,000 | 1,000,000 | Peak wheel speed at 1M |
|---|---|---:|---:|---:|
| **bphysics** | explicit MLS-MPM | **0.45** | **1.12** | 19.6 rpm |
| Genesis World 1.8.0 | explicit MLS-MPM | 5.19 | 13.35 | 20.6 rpm |
| PhysX (ovphysx 0.8.1), 4 iterations | position-based fluid | 3.36 | 10.97 | 6.0 rpm |
| PhysX (ovphysx 0.8.1), 16 iterations | position-based fluid | 5.31 | 22.97 | 10.7 rpm |
| Newton 1.9.0, 1 step per tick | implicit MPM | 32.37 | 58.11 | 15.7 rpm |
| Newton 1.9.0, 2 steps per tick | implicit MPM | 48.27 | 86.87 | 16.9 rpm |

Genesis uses the same method, step and grid spacing. PhysX and Newton solve the water differently. We wrote the three ports, and no run is a reference for the true wheel speed. See [the scene, settings and limits](docs/benchmarks.md#comparison-with-other-engines).

## Compare the runs

The external pump returns existing particles from the floor grate to the upper tank. It supplies energy to maintain the flow. The generator measures mechanical work taken off the shaft.

| Recording | Command after `make all` | Wheel at 8 s |
|---|---|---:|
| [Coupled](site/coupled.mp4) | `./build/sluice` | 21.64 rpm |
| [Pump off](site/finite.mp4) | `./build/sluice --finite` | −1.57 rpm |
| [One-way contact](site/one-way.mp4) | `./build/sluice --one-way` | 0.00 rpm |

The negative reading captures a brief reversal as water collects below the wheel. In the one-way run the blades still block the flow, but the rigid body receives no impulses.

![Signed wheel speed over eight seconds for each control run](docs/wheel.svg)

## Run experiments

| Goal | Command |
|---|---|
| Start paused with the gate closed | `./build/sluice --paused --gate 0` |
| Open fully with a finite reservoir | `./build/sluice --finite --gate 100` |
| Disconnect the generator at startup | `./build/sluice --free` |
| Reduce particle count | `./build/sluice -n 250000 --width 1280 --height 720` |
| Compare impulse and flow traces | `make audit TICKS=480` |
| Time a complete frame without VSync | `make bench TICKS=840` |
| Measure established flow | `make bench TICKS=480 ARGS="--preroll 480"` |
| Save a still in `out/sluice.ppm` | `make snapshot WIDTH=1920 HEIGHT=1080` |
| List options | `./build/sluice --help` |

You can also start the demo with `blood run --release sluice.main`. To record the [guided tour](docs/sluice.md#capture), use `make preview` with FFmpeg and libx264. It captures 18 seconds at 1080p and 30 fps. Use `VIDEO=out/another.mp4` to preserve an earlier recording.

## Inside a tick

1. Read the impulses due from the GPU. Sum them by body ID and apply linear and angular impulses to dynamic bodies in bbox3d.
2. Advance the rigid world by 1/60 s. Sample the moving colliders at four intermediate poses and identify the grid tiles they touch.
3. At each fluid substep, resolve contact relative to the moving surfaces. Accumulate the opposite impulse and its moment about each body's centre of mass.
4. Submit 584 bytes of reaction and flow data for this scene. The renderer reads the particle buffer directly on the GPU.

The API uses metres, seconds and kilograms. Call `System.advance` once per tick. It steps the entire rigid world. See [Integrating a scene](docs/integration.md#integrating-a-scene) for the setup, unit conversions and resource lifetime.

## Use the packages

The packages share one [SemVer](CHANGELOG.md) version. They reach the graphics drivers through bgpu. Blood refuses that access to fetched packages, so add the repository to your workspace as a submodule. It brings bbox3d and [bcompute](https://github.com/esshka/bcompute) with it.

```sh
git submodule add https://github.com/esshka/bphysics vendor/bphysics
git -C vendor/bphysics checkout v0.2.1
git add vendor/bphysics
git submodule update --init --recursive
```

```blood
// workspace.blood
Workspace {
    members: [
        "app", "vendor/bphysics/pkg/*", "vendor/bphysics/vendor/bbox3d"
        "vendor/bphysics/vendor/bcompute/pkg/*", "vendor/bphysics/vendor/bcompute/vendor/*"
    ]
}

// app/package.blood
Package {
    name: "app"
    entry: "app.main"
    deps: [Dep { name: "bphysics_gpu", caps: [.Env, .Scheduler], allow_ffi: true }]
    caps: [.Env, .Scheduler, .Stdio]
}
```

## Workspace

| Package | Responsibility |
|---|---|
| [bphysics](pkg/bphysics) | SI units, water parameters, collider proxies, reactions and pump geometry |
| [bphysics-gpu](pkg/bphysics-gpu) | Moving contact, grid tiles, impulse reduction and delayed feedback |
| [sluice](apps/sluice) | Rigid mechanism, reservoir, native window, instruments and capture |
| [sluice-web](apps/sluice-web) | Entry point of the sluice as a WebAssembly module for the live page |
| [shaders](apps/sluice/shaders) | Typed bnaga builders for shadows, filtered water depth, normals, foam and refraction |
| [vendor](vendor/README.md) | Temporary [bcompute PR #12](https://github.com/esshka/bcompute/pull/12) pin at `b763e30`, including bgpu and bnaga, and pinned bbox3d sources |
| [site](site) | Static GitHub Pages site with the comparison player, recorded measurements and the live page |

To publish a new version or update bcompute, see [Releasing](docs/releasing.md).

## Verification and limits

- `make check` checks the workspace and lints the first-party code.
- `make test` checks SI conversion, delayed contact and reset, terrain edits, particle IDs under sorting, pump and drain transfers, and queue synchronization on cached snapshots. It includes synthetic timestamp checks and a one-frame GPU run with timestamps disabled.
- `make test-slow` runs the full wall-only GPU matrix (1, 1,024, 1,025 and 2,048 frames at 1M and 250k particles) and checks all 1,024 completion intervals across two query sets on timestamp-capable hardware. The timeout is 1,800 seconds per test. Override it with `make test-slow SLOW_TIMEOUT=3600` on slower devices.
- The coupling currently supports water and up to 64 collider proxies per session. The static field is baked. The default reaction delay is two ticks, about 33 ms.
- Water uses a reduced bulk modulus. Relative volume is bounded to 0.5–1.5 and velocity components to ±12 m/s. See [physical assumptions and limits](docs/integration.md#geometry-and-limits).

<details>
<summary><strong>Artwork and font credits</strong></summary>

The machine is [procedural geometry](apps/sluice/model). The instrument panel uses a distance atlas generated from [Inter](https://github.com/google/fonts/tree/main/ofl/inter), distributed with the [SIL Open Font License](apps/sluice/assets/OFL.txt). The optional [atlas builder](tools/atlas) uses Blood's `text.font` package and the Google Fonts variable TTF (blob `047c92f6e2212473dc436020afed689527076d44`). The generated atlas and application icon are checked in. `make icon` regenerates the icon from the SVG with `rsvg-convert` and `iconutil`.

</details>

## GitHub Pages

Open the [published page](https://esshka.github.io/bphysics/) or [site/index.html](site/index.html) locally to switch between synchronized recordings and inspect wheel speed and shaft power. The page uses checked-in media and runs without a build step. To refresh the recordings, measurements and README strip on a GPU machine, run `make site-media` with FFmpeg, libx264 and libvpx-vp9.

The [live sluice](https://esshka.github.io/bphysics/live/) is a checked-in build too. Run `make web` after changing the demo or its packages. It needs `wasm-ld`, on the path or in `BLOOD_WASM_LD`. Serve `site/` over HTTP to try it, e.g. with `python -m http.server -d site`. See [the sluice in a browser](docs/sluice.md#in-a-browser).

Select **Settings → Pages → GitHub Actions** and run [Deploy GitHub Pages](.github/workflows/pages.yml) on `main`. Further changes to `site/` or the workflow on `main` trigger deployment. The [Pages workflow](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) publishes only `site/` and resolves the source and guide links against the current repository.

## License

[MIT](LICENSE). Code in `vendor/` keeps [its own licenses](vendor/README.md).
