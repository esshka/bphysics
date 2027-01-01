# Sluice measurements

The first three sections describe an Apple M1 Max. Results for an [RTX 4080 SUPER](#rtx-4080-super) and a [comparison with other engines](#comparison-with-other-engines) follow.

Apple M1 Max, Metal, macOS 27.2.1 arm64. Blood 0.0.30 (#76630ce8), Apple Clang 21.0.0, release mode. Application revision `6934ff3`. The target is one complete physical tick and one draw every 16.67 ms.

The default scene contains exactly 1,000,000 live samples on a 112³ grid, 12 moving proxies on two bodies, a free revolute joint, generator load and a metered return pump. The gate opens to 75% starting at tick 45. Each frame of the offscreen benchmark advances 1/60 s with four fluid substeps, advances bbox3d, processes delayed reactions, updates the dashboard and draws the scene. The 4³ transfer tiles use 32 lanes and regroup indices every six fluid substeps.

## Native window

The [windowed run](measurements/window.txt) presented **904 new physical states in 15.16 seconds**, or **59.62 updates/s**, at 1600 × 900. The fixed-step loop advanced 908 ticks (59.89 ticks/s). Four presentation intervals exceeded 20 ms. Four extra ticks ran as catch-up steps within frames.

The host submitted 1,800 frames in FIFO mode at 118.65 presents/s. Of those, 895 reused the previous water and solid textures. The first frame shows the initial state. A display can receive several presentations of one physical state. The submission counter does not measure scanout. In larger windows the live renderer caps intermediate scene targets at about 2.07 million pixels and keeps the controls at window resolution.

## Full frame without VSync

| Render size and run | Frames | Wall ms/frame | FPS | GPU interval p95, ms | Within 16.67 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1600 × 900, run 1 | 840 | 11.080 | 90.25 | 14.010 | 821/839 |
| 1600 × 900, run 2 | 840 | 10.290 | 97.18 | 13.930 | 837/839 |
| 1600 × 900, run 3 | 840 | 10.383 | 96.32 | 13.766 | 836/839 |
| 1600 × 900, steady flow | 480 | 10.968 | 91.18 | 14.080 | 476/479 |
| 1920 × 1080 | 840 | 10.340 | 96.71 | 13.792 | 836/839 |

The median throughput across the three 1600 × 900 runs was **96.32 FPS**. 2,494 of 2,517 intervals (99.09%) met the 60 Hz budget. The first run missed it 18 times. The single Full HD run reached 96.71 FPS and missed the budget three times. The small difference between resolutions is within the run-to-run variation.

The [raw measurements](measurements/full-frame.txt) include host wall time, GPU timestamp spans and a count of completions inside the 60 Hz budget. Wall timing brackets the entire scored loop, including CPU work, GPU submission and a final queue drain. Each row starts a new process, warms up five ticks and draws, restores the initial scene and optionally advances a further 480 unscored ticks. The steady-flow row therefore samples seconds 8–16. There is no video encoding, image readback or display wait during scoring. The requested offscreen resolution is used in full.

The p95 column is the nearest-rank 95th percentile of **intervals between consecutive GPU render completions**. Each run of N frames has N−1 intervals. Compute and fragment workloads can overlap across frames. Their timer spans cannot be added to obtain throughput, and these intervals do not measure input-to-display latency. The default fluid reaction has an additional two-tick delay.

## Does the flow drive the wheel?

![Signed wheel rpm in coupled, one-way, closed-gate and finite-reservoir runs](wheel.svg)

Each [control run](measurements/controls.txt) starts from rest and advances eight simulated seconds without rendering. The plot uses half-second samples from those logs. The peaks below cover every tick.

| Configuration | Peak absolute rpm | Signed rpm at 8 s | Extracted kJ | Samples beyond the lip at 8 s |
| --- | ---: | ---: | ---: | ---: |
| Two-way with pump | 23.673 | 21.641 | 420.571 | 238,612 |
| Fluid contact only | 0 | 0 | 0 | 237,514 |
| Closed gate | 0 | 0 | 0 | 0 |
| Two-way, pump off | 19.710 | −1.570 | 177.119 | 811,191 |

- With feedback disabled, water still passes through the gate and hits the paddles. The wheel remains stationary. With the gate closed the thrust is nonzero, and no downstream samples were present in the snapshot.
- The finite run returned zero particles. The signed reading captures a brief reversal when water collects below the wheel.
- With the pump enabled, 939,424 sample transfers had been reported by the eighth second. The lift meter estimated 10,172 kJ of external gravitational work. Output energy is the generator's mechanical work. The two totals are not a closed energy balance.
- A [40-second physics run](measurements/circulation.txt) completed 2,400 ticks at 8.651 ms/tick, with 15.91 wheel revolutions and 9,239,809 reported returns. The final snapshot contained all 1,000,000 samples, none in the bed check and 193 at the volume-ratio bounds. The check counts points more than half a cell below the bed and more than half a cell upstream of the lip. It does not rule out transient penetration elsewhere.

The control traces and circulation run use the same physical parameters and solver as the English release. The long run predates the final display and text changes. The figures describe this machine and scene. They are not a guarantee for other devices or a calibration against a physical turbine.

## RTX 4080 SUPER

January 1, 2027. Windows 11, driver 621.47, Vulkan, Blood 0.0.30, release mode. Same scene and procedure as the [full frame](#full-frame-without-vsync) runs above.

| Render size and run | Frames | Wall ms/frame | FPS | GPU interval p95, ms | Within 16.67 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1600 × 900, run 1 | 840 | 1.837 | 544.30 | 1.981 | 839/839 |
| 1600 × 900, run 2 | 840 | 1.838 | 543.98 | 1.980 | 839/839 |
| 1600 × 900, run 3 | 840 | 1.839 | 543.92 | 1.982 | 839/839 |
| 1600 × 900, steady flow | 480 | 1.856 | 538.66 | 1.985 | 479/479 |
| 1920 × 1080 | 840 | 1.901 | 525.93 | 2.051 | 839/839 |

Physics takes 1.12 ms of GPU time per tick and the water, shadows and instruments 0.64 ms. See the [raw measurements](measurements/full-frame-rtx4080s.txt).

The vendored bcompute now picks its `packed` transfers on NVIDIA with Vulkan. The previous snapshot used plain atomics there and took 10.69 ms per frame, or 93.55 FPS, in a single run. Physics alone without the pump went from 12.1 to 1.12 ms per tick. The flow stays the same within rounding. Over eight seconds without the pump the peak went from 19.662 to 19.645 rpm and the samples beyond the lip from 811,189 to 811,173. The Metal default did not change. Forced on this GPU, it printed identical traces with both snapshots for 240 ticks. We have not repeated the M1 Max runs.

## In a browser

The [live page](sluice.md#in-a-browser) on the same RTX 4080 SUPER in Chrome 159, physics only. The native column repeats the pump-on trace at one million particles.

| 480 ticks | Chrome, 250,000 | Chrome, 1,000,000 | Native, 1,000,000 |
| --- | ---: | ---: | ---: |
| Time per tick | 2.57 ms | 2.95 ms | 1.46 ms |
| Peak wheel speed | 22.741 rpm | 23.555 rpm | 23.687 rpm |
| Turns | 1.911 | 1.961 | 1.964 |
| Samples returned by the pump | 236,799 | 938,521 | 939,533 |

Chrome times are medians of three runs, the native time is one run. A quarter of the particles saves little in Chrome. Most of a tick there is probably the trip of the forces back to the page. Drawing included, the page kept 60 ticks/s on a 165 Hz display at both sizes. Chrome's four transfer modes printed the same values after 300 ticks. The browser compiles the shaders differently from Vulkan, which probably explains the small difference from the native run.

Firefox 162 reached 3.43 ms per tick with 250,000 particles over 300 ticks, in a visible window. Firefox reports finished GPU work only every 100 ms or on a submission, so the page submits empty work while it waits. Without that a tick took 51 ms. Safari and other GPUs have not been tested. See the [raw output](measurements/browser-rtx4080s.txt).

## Comparison with other engines

The sluice without the return pump, physics only, on the RTX 4080 SUPER. The [ports](../bench) rebuild the scene from the constants of the demo: reservoir, static bed, prescribed gate and the ten-blade wheel on a free hinge with the same mass, inertia, generator load and damping. Each tick advances 1/60 s. Times are wall clock over 480 ticks including Python, submission and a final synchronization, without compilation. Each cell is the median of three interleaved runs in new processes.

| Engine | Method and setting | 250,000, ms/tick | 1,000,000, ms/tick | Times real time at 1M |
| --- | --- | ---: | ---: | ---: |
| **bphysics** | explicit MLS-MPM, 4 steps | **0.451** | **1.120** | 14.9 |
| Genesis World 1.8.0 | explicit MLS-MPM, 4 steps | 5.193 | 13.347 | 1.25 |
| PhysX, ovphysx 0.8.1 | position-based fluid, 4 iterations | 3.358 | 10.972 | 1.52 |
| PhysX, ovphysx 0.8.1 | position-based fluid, 16 iterations | 5.308 | 22.973 | 0.73 |
| Newton 1.9.0 | implicit MPM, 1 step | 32.373 | 58.109 | 0.29 |
| Newton 1.9.0 | implicit MPM, 2 steps | 48.271 | 86.867 | 0.19 |

At one million particles bphysics took 1/12 of the time of Genesis, 1/10 to 1/21 of PhysX and 1/52 to 1/78 of Newton. Repeated runs of one engine differed by less than 4%. See the [raw timings](measurements/engines-rtx4080s.txt).

What the wheel did, from the last of the three runs:

| Engine at 1M | Peak rpm | Turns in 8 s | rpm at 3 s | rpm at 5 s | rpm at 8 s | Samples beyond the lip |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| bphysics | 19.6 | 1.13 | 16.4 | 16.3 | −1.4 | 811,173 |
| Genesis | 20.6 | 0.87 | 18.3 | 11.2 | −4.6 | 847,782 |
| PhysX, 4 iterations | 6.0 | −0.03 | 3.6 | 1.0 | −6.0 | 714,588 |
| PhysX, 16 iterations | 10.7 | 0.40 | 10.0 | 5.4 | −4.4 | 773,024 |
| Newton, 1 step | 15.7 | 0.74 | 12.8 | 12.5 | −3.7 | 787,395 |
| Newton, 2 steps | 16.9 | 0.78 | 13.3 | 13.9 | −2.2 | 790,555 |

- **Genesis is the closest match.** It runs the same method with the same step, spacing, bulk modulus and quadratic stencil. Its pressure law and contact zone differ. It warns that the step exceeds its recommended 3 ms at this spacing, which would take six steps instead of four.
- **PhysX is a different fluid model.** Its cost follows the number of density iterations. Four run faster but turn the wheel much less than 16, the default of its USD schema. The GPU solver applies the largest count in the scene to everything, so the port sets it on the bodies as well. PhysX copies the state to the CPU on every step because it cannot move the gate otherwise. On the closed gate this cost about 5%.
- **Newton solves an implicit system** meant for stiff and granular material and much larger steps. The settings follow its water example, except for a cap of eight contacts per cell that allows CUDA graph capture. The wheel runs in MuJoCo Warp. Peak speed fell from 16.9 to 10.6 rpm at 250,000 particles, so this resolution is too coarse for it.
- **There is no reference solution.** The table shows that the scenes are comparable, not which engine is right. All solvers let some water compress, and bphysics bounds velocity and volume for stability.
- **bphysics applies the water's impulses two ticks late.** Genesis couples within the step. bphysics handles one liquid and up to 64 convex proxies. The other engines cover far more materials, shapes and joints.
- We wrote the ports and did not ask the projects to review them. Someone who knows an engine well may find faster settings.

## Reproduce

```sh
make all
./build/sluice --frames 1800
for run in 1 2 3
do
    ./build/sluice --benchmark --frames 840
done
./build/sluice --benchmark --frames 480 --preroll 480
./build/sluice --benchmark --frames 840 --width 1920 --height 1080
make audit TICKS=480
./build/sluice --diagnose --frames 480 --finite
./build/sluice --diagnose --frames 2400
```

The comparison needs a separate Python 3.12 environment for each engine. `bench/run.py` itself has no dependencies and skips engines without an interpreter.

```sh
uv venv --python 3.12 build/genesis && uv pip install --python build/genesis torch --index-url https://download.pytorch.org/whl/cu128
uv pip install --python build/genesis genesis-world==1.8.0
uv venv --python 3.12 build/newton && uv pip install --python build/newton "newton[examples]==1.9.0"
uv venv --python 3.12 build/physx && uv pip install --python build/physx ovphysx==0.8.1.45833638316 physx-usd-schemas newton-usd-schemas numpy
# On Windows the interpreters are build/<engine>/Scripts/python.exe
python bench/run.py --genesis build/genesis/bin/python --newton build/newton/bin/python --physx build/physx/bin/python
```

For the focused checks, `make test` verifies the SI clock and mass, an off-centre impact on a free body and the particle IDs that a custom transfer receives. The impact test checks a 3 kg water sample's horizontal impulse to 0.02 N·s, angular impulse to 0.03 N·m·s, delayed delivery and the removal of pending impulses on reset.
