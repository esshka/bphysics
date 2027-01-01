# Sluice measurements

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

For the focused checks, `make test` verifies the SI clock and mass and an off-centre impact on a free body. The latter checks a 3 kg water sample's horizontal impulse to 0.02 N·s, angular impulse to 0.03 N·m·s, delayed delivery and the removal of pending impulses on reset.
