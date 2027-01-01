"""The sluice of apps/sluice in SI units, shared by the ports to other engines.

Dimensions are the constants of channel.blood and rig.blood times the cell
size. Y points up. The return pump is off, as in `sluice --finite`.
"""

import json
import sys

import numpy as np

CELL = 0.15
SIDE = 112
TICK = 1.0 / 60.0
SUBSTEPS = 4
GRAVITY = -9.81
DENSITY = 1000.0
BULK = 144000.0

CENTRE_Z = 55.5 * CELL
SPAN = 56.0 * CELL
BED = 36.0 * CELL
LIP = 46.0 * CELL
TOP = SIDE * CELL
# The domain walls hold the grid nodes of the first two layers.
WALL = 1.0 * CELL

GATE_HALF = np.array([1.5, 16.5, 30.0]) * CELL
GATE_X = 42.0 * CELL
GATE_Y = (36.0 + 16.5 - 2.0) * CELL
GATE_TRAVEL = (2.0 + 0.75 * 9.0) * CELL
GATE_SPEED = 1.6
GATE_DELAY = 45

WHEEL = np.array([62.5, 19.8, 55.5]) * CELL
RADIUS = 14.0 * CELL
INNER = 7.6 * CELL
PADDLES = 10
BLADE_HALF = np.array([0.5 * (RADIUS - INNER), 0.92 * CELL, 25.5 * CELL])
BLADE_DENSITY = 850.0
SHAFT_RADIUS = 2.1 * CELL
SHAFT_DENSITY = 2600.0
ROTOR_INERTIA = 46969.527
# The generator load plus the world damping of 0.09 1/s on the rotor.
DAMPING = 16000.0 + 0.09 * ROTOR_INERTIA

POOL = np.array([38.0, 21.5, 55.2])


def blades():
    """Centre and angle about Z of every blade, relative to the hinge."""
    middle = 0.5 * (RADIUS + INNER)
    angles = 2.0 * np.pi * np.arange(PADDLES) / PADDLES
    return [(np.array([middle * np.cos(a), middle * np.sin(a), 0.0]), a) for a in angles]


def gate(tick):
    """Travel and speed of the gate at the end of a tick (0-based)."""
    step = GATE_SPEED * TICK
    moved = max(0, tick - GATE_DELAY + 1)
    before = min(GATE_TRAVEL, max(0, moved - 1) * step)
    after = min(GATE_TRAVEL, moved * step)
    return after, (after - before) / TICK


def reservoir(n, compressed=True):
    """Jittered layers as in pool.blood. An incompressible solver starts at rest density."""
    spacing = (POOL.prod() / n) ** (1.0 / 3.0)
    nx, nz = (max(1, round(POOL[i] / spacing)) for i in (0, 2))
    columns = nx * nz
    col = np.arange(columns)
    levels, extra = divmod(n, columns)
    count = levels + (col + 1) * extra // columns - col * extra // columns
    owner = np.repeat(col, count)
    layer = np.arange(n) - np.repeat(np.cumsum(count) - count, count)
    jitter = np.random.default_rng(42).uniform(-0.24, 0.24, (n, 3))
    u = (owner % nx + 0.5 + jitter[:, 0]) / nx
    v = (layer + 0.5 + jitter[:, 1]) / count[owner]
    w = (owner // nx + 0.5 + jitter[:, 2]) / nz
    a = -4.0 * DENSITY * GRAVITY * CELL / BULK

    def depth(q):
        return 4.0 * ((1.0 + a * q) ** 0.75 - 1.0) / (3.0 * a)

    column = v * POOL[1]
    below = depth(column) if compressed else column
    top = 36.0 + 0.12 + (depth(POOL[1]) if compressed else POOL[1])
    pos = np.stack([1.35 + POOL[0] * u, top - below, 55.5 + (w - 0.5) * POOL[2]], 1)
    volume = (1.0 + a * column) ** -0.25
    return (pos * CELL).astype(np.float32), volume.astype(np.float32)


def water_kg():
    return float(POOL.prod()) * CELL**3 * DENSITY


def report(engine, version, particles, ticks, seconds, omega, positions, **extra):
    """Print one JSON record. `omega` holds the wheel speed after every tick."""
    rpm = -np.asarray(omega, dtype=np.float64) * 60.0 / (2.0 * np.pi)
    x, y, z = np.asarray(positions, dtype=np.float64).T
    finite = np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
    record = dict(
        engine=engine, version=version, particles=particles, ticks=ticks,
        ms_per_tick=round(1000.0 * seconds / ticks, 3),
        peak_rpm=round(float(np.max(np.abs(rpm))), 3),
        turns=round(float(rpm.sum() * TICK / 60.0), 3),
        rpm=[round(float(v), 3) for v in rpm[29::30]],
        downstream=int((x[finite] > LIP).sum()),
        in_bed=int(((y < BED - 0.5 * CELL) & (x < LIP - 0.5 * CELL) & finite).sum()),
        below_floor=int((y[finite] < 0.0).sum()),
        outside=int(((x < 0) | (x > TOP) | (abs(z - CENTRE_Z) > 0.5 * SPAN + CELL) | ~finite).sum()),
        mean_y=round(float(y[finite].mean()), 3),
        **extra,
    )
    print("RESULT " + json.dumps(record))
    sys.stdout.flush()
