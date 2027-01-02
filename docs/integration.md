# Coupling a bbox3d world to water

The runtime has two packages. [bphysics](../pkg/bphysics) defines the physical units, collision geometry and impulses. [bphysics_gpu](../pkg/bphysics-gpu) owns the MLS-MPM state and the transfer to and from bbox3d. The scene, controls and geometry of the sluice live in [apps/sluice](../apps/sluice). No UI or window dependency is needed by the simulation.

## Integrating a scene

1. Create a device using the features from `mpm_gpu.required(mpm_gpu.preferred(adapter))`. The [offline entry point](../apps/sluice/diagnostics.blood) shows the scopes and error handling. Keep the device and the rigid world alive throughout the session.
2. Use metres and seconds in bbox3d. Set world gravity to `(0, bphysics.GRAVITY, 0)`. Create the bodies, mass-bearing shapes and joints. For every shape exposed to the water, provide a matching `bphysics.Collider` with a body ID, local transform and dimensions in metres. Reuse an ID for a compound body. The proxy does not add mass or create another bbox3d shape.
3. Configure `bphysics.Water` with the unloaded volume, particle count and grid dimensions. Construct a `Liquid` and seed exactly that many particles using `liquid.particle(position, velocity)`. Use `mpm.Field.bake(liquid.plan())` for static boundaries. Its sampler takes coordinates in cells and returns signed distances in cells, positive on the fluid side. Pass `.None` to use just the domain walls.
4. Open the system once. Set kinematic targets and external forces before each call to `advance`. **The system steps the whole bbox3d world.** Call it once per 1/60 s of simulation and submit drawing commands after the last tick. A second `world.step` would double-step the rigid scene.

The following fragment assumes a prepared device, bodies, a liquid and an array of samples. See [make_rig and tick](../apps/sluice/rig.blood) for the complete implementation.

```blood
let proxy = bphysics.Collider {
    body: rotor, half: bbox3d.Vec3.new(0.60, 0.12, 1.50), friction: 0.09,
}
let sim = bphysics_gpu.System.open(d, liquid, initial, .None, [proxy])?
defer sim.close()
for _ in 0..60 {
    sim.advance(mut world)?
    let reaction = sim.reaction(rotor)
    let mean_force = reaction.linear.scale(1.0 / bphysics.TICK)
    let mean_torque = reaction.angular.scale(1.0 / bphysics.TICK)
    // Use the measurements for telemetry. The impulses are already applied.
}
```

Read `sim.particle_buffer()` on the same GPU queue. Bind the first two float4 attributes with a 32-byte stride and draw `sim.liquid().options().particles` live records. Each record contains `(x', y', z', J)` and `(vx', vy', vz', tag)`. Padded lanes are private. On NVIDIA with Vulkan the solver sorts the records in memory and `tag` is −(ID + 1). Elsewhere the index is the ID and `tag` is zero. `snapshot()` always returns particles in ID order. The [renderer](../apps/sluice/render.blood) uses one point per sample on Metal. A CPU `snapshot()` synchronizes with the queue and validates the state. Reserve it for diagnostics.

Call `sim.tile_layout()` to inspect the transfer layout chosen when the system opened. Its `bytes` and `limit` fields give the required and granted workgroup storage in bytes. If `fallback` is true, the Packed transfer uses plain 32-bit sums locally and retains its sorting and particle IDs. The original `liquid.plan()` has no device limit.

### Coordinates and time

The grid origin is a world position. Y points up. Let `h = cell_m`, `U = limit_m_s / 8`, and `ρ₀` be the reference density.

| Quantity | Conversion | Sluice default |
| --- | --- | --- |
| Position in cells | `x′ = (x − origin) / h` | h = 0.15 m |
| Velocity | `v′ = v / U` | U = 1.5 m/s |
| Angular velocity | `ω′ = ω h / U` | rad/s at the API |
| Substep | `Δt′ = (1/240 s) U / h` | 1/24 grid time units |
| Gravity | `g′ = g h / U²` | −0.654 |
| Bulk modulus | `K′ = K / (ρ₀ U²)` | 64 |
| Mass per sample | `mₚ = ρ₀ V₀ / N` | about 0.1522 kg at 1M |

[Liquid.new](../pkg/bphysics/units.blood) checks positive finite scales and the nominal wave/advection bound `Δt′(√K′ + 8) ≤ 0.9`. The underlying [plan](../vendor/bcompute/pkg/mpm/config.blood) also limits per-axis displacement to half a cell per substep and requires `Δt′ K′ ≤ 4`. These checks bound the reference state. Fast bodies, high compression and thin moving walls can still destabilize the contact.

The sluice uses a **compressible game fluid**. Density at rest is 1,000 kg/m³, effective bulk modulus 144 kPa and nominal wave speed 12 m/s. Pressure follows `K/4 (J⁻⁴ − 1)`. The solver limits J to 0.5–1.5 and each velocity component to ±12 m/s. The vector magnitude can be higher. The [reservoir](../apps/sluice/pool.blood) seeds hydrostatic compression from the weight of the reference column, then integrates J over depth to place each layer. Power, thrust and efficiency estimates remain model-dependent.

## A coupled tick

- Consume the receipt from tick `t − latency`. The first ticks have zero reaction. Decode linear and angular impulses per shape, combine by body ID and apply both to dynamic bodies. Kinematic and static bodies report reaction only. `Options { feedback: false }` disables this application and leaves contact on the fluid side intact.
- Save the old poses, advance bbox3d by 1/60 s with four substeps and sample four midpoint poses by interpolating the centre of mass and the orientation. Use the body's linear and angular velocity from the completed step. Transform the local shapes and collect the union of their sampled bounds in a list of 8 × 4 × 4 grid tiles.
- For each of four fluid steps, normalize the grid, apply static boundaries, then [resolve moving contact](../pkg/bphysics-gpu/contact.blood) before the fused grid-to-particle-to-grid transfer. Each active grid node has one writer, even where different hulls overlap. Relative velocity is `v − (vcom + ω × r)`. If the node approaches the surface, remove the inward component and limit tangential loss by Coulomb friction.
- For a nodal mass m, accumulate `I = m (v_before − v_after)` and `L = r × I` about the centre of mass. Six signed components each use two fixed-point words, with a normalized lever for L. GPU readback contains 48 bytes per shape and 8 bytes for flow. The gate, ten blades and shaft total **584 bytes per tick**. At 60 Hz this is 35,040 bytes/s, excluding uploads and GPU-internal work.
- Copy into a ring of small mapped buffers and submit. Only wait for a specific due submission if it is still pending. Default delay is two ticks (33.3 ms), configurable from one to three. A slow GPU can cause backpressure. The torque and thrust readouts refer to the most recently consumed tick.

[System.reset](../pkg/bphysics-gpu/system.blood) drains and discards old receipts and restores the cached initial water. Restore the external rigid scene and application state separately, retaining the same body IDs. The demo reconstructs its world in the original order. A change of IDs, shape topology or material requires a new system. The system checks body validity at the beginning of each tick. Close or reset the session after a submission error.

## Rock that changes

Open the system with a field from `mpm.Field.live`. After a dig, hand the blocks that changed to the system between two ticks. Lengths are in cells of the grid.

```blood
let blocks = field.update(lo, hi, rock)?
system.patch_terrain(field, blocks)?
```

`System.restart` puts other water on another live field of the same plan. Shaders and buffers stay. Put the bodies in their places first.

The sides and the bottom of the grid are walls. With `Options { drain: true }` a particle that comes within `DRAIN_CELLS` of them leaves for good and waits at `DRAIN_PARK`, still and out of the way. Put particles there from the start to keep them for a later restart. A renderer should skip them. A drain excludes the return pump.

## Geometry and limits

`Collider` is a local box with optional rounding radius. Three positive half-extents give a box. With a positive radius, an all-zero core gives a sphere and one nonzero half-extent gives a capsule. Orient all three using `local.q`. Up to 64 proxies may be registered in one session. Meshes can be approximated with compound proxies or baked as a static SDF.

Contact is a **sampled velocity projection** with a 0.84-cell band. It does not perform continuous collision detection or solve a coupled pressure system. Give moving walls thickness and recess a gate into its guides. Avoid teleporting bodies through the water. The fixed feedback delay is most suitable for substantial rigid bodies. A small mass or very high angular speed can cause oscillation. The library currently couples water. The underlying bcompute runtime also contains sand and snow kernels, which would require separate SI parameters and validation.

## Sources of energy

The wheel has a free Z hinge. Its ten paddles and shaft determine its inertia. The optional load applies `τ = −16000 ω` N·m and estimates extracted mechanical work from the average angular displacement. The world also applies angular damping. There is no prescribed wheel animation or drive motor.

The return pump is an optional **external energy source**. In the demo the grate selects one of four particle-ID classes each tick. Selected water re-enters through the upper wall at 3.3 m/s, with J reset to 1 and zero affine state. The boundary edits a sample before both its write and its next grid deposit. It creates no additional particles. The meter estimates positive `Σ mₚ g Δy` in half-cell height increments, excluding kinetic changes, pressure changes and pipe losses. The panel reports smoothed reference-volume flow. Disable the pump with P or `--finite` for a single discharge. An application that omits the optional return path has no pump or pump kernel.
