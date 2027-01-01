"""The sluice in Genesis World: explicit MLS-MPM liquid and its rigid solver."""

import argparse
import os
import tempfile
import time

import numpy as np

import scene as s

WHEEL_XML = """<mujoco model="wheel">
  <compiler angle="radian"/>
  <worldbody>
    <body name="wheel" pos="{x} {y} {z}">
      <joint name="hinge" type="hinge" axis="0 0 1" damping="{damping}"/>
      {blades}
      <geom type="capsule" fromto="0 0 -{half} 0 0 {half}" size="{radius}" density="{density}"/>
    </body>
  </worldbody>
</mujoco>"""

GATE_XML = """<mujoco model="gate">
  <worldbody>
    <body name="gate" pos="{x} {y} {z}">
      <joint name="slide" type="slide" axis="0 1 0"/>
      <geom type="box" size="{hx} {hy} {hz}" density="1000"/>
    </body>
  </worldbody>
</mujoco>"""


def write(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, "w") as out:
        out.write(text)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", "--particles", type=int, default=1_000_000)
    parser.add_argument("--ticks", type=int, default=480)
    parser.add_argument("--substeps", type=int, default=s.SUBSTEPS)
    parser.add_argument("--softness", type=float, default=0.128 * s.CELL,
                        help="contact zone in m, by default the library default scaled to this cell")
    parser.add_argument("--save")
    a = parser.parse_args()

    import genesis as gs
    import torch

    gs.init(backend=gs.cuda, precision="32", logging_level="warning", performance_mode=True)
    # The solver keeps particles three cells inside its bounds.
    pad = 3.0 * s.CELL
    lower = (s.WALL - pad, s.WALL - pad, s.CENTRE_Z - 0.5 * s.SPAN - pad)
    upper = (s.TOP - s.WALL + pad, s.TOP, s.CENTRE_Z + 0.5 * s.SPAN + pad)
    world = gs.Scene(
        sim_options=gs.options.SimOptions(dt=s.TICK, substeps=a.substeps, gravity=(0.0, s.GRAVITY, 0.0)),
        mpm_options=gs.options.MPMOptions(
            grid_density=1.0 / s.CELL, lower_bound=lower, upper_bound=upper,
            particle_size=(s.water_kg() / s.DENSITY / a.particles) ** (1.0 / 3.0)),
        rigid_options=gs.options.RigidOptions(enable_collision=False, enable_joint_limit=False),
        show_viewer=False,
    )

    def rigid(friction, **more):
        return gs.materials.Rigid(needs_coup=True, coup_friction=friction, coup_softness=a.softness, **more)

    with tempfile.TemporaryDirectory() as folder:
        boxes = "\n      ".join(
            f'<geom type="box" pos="{p[0]} {p[1]} 0" euler="0 0 {angle}" density="{s.BLADE_DENSITY}" '
            f'size="{s.BLADE_HALF[0]} {s.BLADE_HALF[1]} {s.BLADE_HALF[2]}"/>' for p, angle in s.blades())
        x, y, z = s.WHEEL
        path = write(folder, "wheel.xml", WHEEL_XML.format(
            x=x, y=y, z=z, damping=s.DAMPING, blades=boxes, half=s.BLADE_HALF[2],
            radius=s.SHAFT_RADIUS, density=s.SHAFT_DENSITY))
        wheel = world.add_entity(gs.morphs.MJCF(file=path), material=rigid(0.09))
        hx, hy, hz = s.GATE_HALF
        path = write(folder, "gate.xml", GATE_XML.format(
            x=s.GATE_X, y=s.GATE_Y, z=s.CENTRE_Z, hx=hx, hy=hy, hz=hz))
        lift = world.add_entity(gs.morphs.MJCF(file=path), material=rigid(0.018, gravity_compensation=1.0))
    world.add_entity(
        gs.morphs.Box(lower=(-1.0, -1.0, 0.0), upper=(s.LIP, s.BED, s.TOP), fixed=True), material=rigid(0.0))

    liquid = gs.materials.MPM.Liquid(rho=s.DENSITY, lam=s.BULK, mu=0.0)
    water = world.add_entity(gs.morphs.Nowhere(n_particles=a.particles), material=liquid)
    world.build()

    start, volume = s.reservoir(a.particles)
    strain = np.zeros((a.particles, 1, 3, 3), np.float32)
    strain[:, 0, [0, 1, 2], [0, 1, 2]] = np.cbrt(volume)[:, None]

    def restart():
        world.reset()
        water.set_particles_active(True)
        water.set_particles_pos(torch.as_tensor(start, device=gs.device))
        water.set_particles_vel(torch.zeros((a.particles, 3), device=gs.device))
        world.sim.mpm_solver.mpm_state.particles.F.from_numpy(strain)

    def run(ticks):
        trace = []
        for i in range(ticks):
            travel, speed = s.gate(i)
            lift.set_dofs_position([travel - speed * s.TICK], zero_velocity=False)
            lift.set_dofs_velocity([speed])
            world.step()
            trace.append(wheel.get_dofs_velocity().clone())
        torch.cuda.synchronize()
        return trace

    restart()
    begin = time.perf_counter()
    run(5)
    print(f"warm-up {time.perf_counter() - begin:.1f} s")
    restart()
    torch.cuda.synchronize()
    begin = time.perf_counter()
    trace = run(a.ticks)
    seconds = time.perf_counter() - begin
    omega = torch.stack(trace).cpu().numpy().ravel()
    positions = water.get_particles_pos().cpu().numpy().reshape(-1, 3)
    if a.save:
        np.savez(a.save, positions=positions, omega=omega)
    s.report("genesis", gs.__version__, a.particles, a.ticks, seconds, omega, positions,
             substeps=a.substeps, rotor_kg=round(float(wheel.get_mass()), 1))


if __name__ == "__main__":
    main()
