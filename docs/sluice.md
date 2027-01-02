# Sluice gate demo

Open `build/bphysics.app` or run the following command from the project root.

```sh
make run
```

The window opens with 1,000,000 water particles. The gate starts to open after 0.75 seconds and stops at 75%. Moving the slider or using a gate key cancels the initial automatic command until the next restart.

![Water leaving the upper tank drives the wheel](sluice.jpg)

## A short experiment

1. **Watch the first impact.** The white slider handle shows your target. The filled part of the track and the reading in metres show the actual gap. The gate travels at 1.6 m/s and opens to 1.35 m. Its lower edge first has to clear a recessed sill.
2. **Press B to disconnect the generator.** Power falls to zero, but the flow keeps pushing the wheel. Turn the generator back on and watch how the speed changes. The trace covers the last six seconds. Energy is the accumulated mechanical work extracted from the shaft since the last restart.
3. **Press G to close the gate.** The last sheet of water falls from the lip. The wheel coasts against damping and the generator load. Press 2 for a half opening.
4. **Press P to stop the return pump.** Water collects in the lower basin, the upstream head falls and the current can briefly reverse the wheel. The speed readout shows magnitude. A reverse indicator lights when the signed speed falls below −0.05 rpm. Press P again to replenish the upper tank.

The pump supplies external energy. It moves existing samples from the floor grate to the upper inlet. Its readout is smoothed reference-volume flow in m³/s. The `--diagnose` trace also estimates gravitational lift work. The estimates exclude pipe losses and changes in kinetic and elastic energy.

## Controls

| Input | Action |
| --- | --- |
| Slider, Close, Open | Set a target gate position |
| G | Fully open or close the gate |
| 0, 1, 2, 3, 4 | Set 0%, 25%, 50%, 75% or 100% |
| ↑ / ↓ | Adjust by five percentage points |
| B / P | Toggle the generator or return pump |
| Drag the scene, ← / → | Orbit the camera |
| Scroll, C | Zoom, reset the camera |
| Space, N | Pause or resume, pause and advance one 1/60 s tick |
| R | Restore the initial water, mechanism and launch settings |
| H, Esc | Toggle the panel, close the window |

The upper right shows elapsed simulation time, measured physics ticks per second and host frame submissions per second. Each physics tick has four 1/240 s substeps. Until the first sample and in offline captures, the display shows the substep duration. A high-refresh display may present the same simulation state twice. The live loop reuses the filtered textures when the scene has not changed.

## Control runs

```sh
./build/sluice --gate 0 --paused
./build/sluice --finite
./build/sluice --free
./build/sluice --one-way
./build/sluice --particles 250000
./build/sluice --benchmark --frames 840
```

With `--one-way`, the blades still block water and the GPU measures the impulses. The rotor never receives them and stays at rest. With `--free`, it still receives impulses but starts with the generator disconnected. The hinge has no motor in either mode.

`--benchmark` scores up to 2,048 frames. GPU timing uses four queries per frame. Runs longer than 1,024 frames span two query sets and include the interval between them. If timestamps are unavailable or invalid, the program reports wall time for the full run and explains why it omitted GPU statistics.

With `--tile 6`, four packed copies need 16,400 bytes of workgroup storage. On a device with a 16,384-byte limit, the solver can use 8,208 bytes of plain 32-bit sums instead. It reports this change on stderr when streaming raw frames. The particle count, tile width and fixed-point scale stay the same.

## In a browser

The [live page](https://esshka.github.io/bphysics/live/) runs the same program. Blood compiles it to WebAssembly, bnaga writes the shaders as WGSL, and bgpu calls WebGPU. The rigid world runs on the page's main thread. [sluice-web](../apps/sluice-web/main.blood) is the entry point, and [page.blood](../apps/sluice/page.blood) gets the time from the page and writes text to its console.

The program waits for the GPU and for the next frame as it does natively. The browser must be able to suspend WebAssembly for that (JSPI), which Chrome and Edge do from version 137, Firefox from 153 and Safari from 27. Older browsers get a message and the recordings.

Mouse and keys work as above. Escape leaves the scene. Small screens hide the panel and show buttons instead. Two parameters help with measurements.

| Address | Effect |
| --- | --- |
| `live/?particles=1000000` | Preselect 100000, 250000, 500000 or 1000000 particles |
| `live/?trace=480` | Print the table of `--diagnose --frames 480` to the console instead of drawing |

The NVIDIA and Apple defaults of the native solver need the WebGPU feature `subgroups`. Without it they fall back to a tiled transfer. All other GPUs use the portable one, and so does Firefox, which does not name the GPU. The integer deposits are the same in every mode.

## Capture

Use `make video` to record a guided run with close-ups, generator switching, a closure and a second opening. The simulation determines wheel motion, flow and output. A capture starts at tick zero. To render a single frame 6.5 seconds into the tour, use

```sh
./build/sluice --tour --frames 390 --width 1920 --height 1080 --snapshot close-up.ppm
```

Add `--clean` to hide instruments and captions. Capture widths must be multiples of 64 for aligned GPU copies. Live windows can be resized after launch.

See [Engine integration](integration.md) for the physical model and its limits and [Measurements](benchmarks.md) for the performance methodology.
