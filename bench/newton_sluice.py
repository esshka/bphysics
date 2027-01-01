"""The sluice in Newton: implicit MPM water coupled to a MuJoCo Warp hinge.

Material and solver settings come from Newton's mpm_water_dam_break example,
the exchange of impulses from its mpm_twoway_coupling example. Both the water
and the rigid step are captured into one CUDA graph when the grid allows it.
"""

import argparse
import time

import numpy as np
import warp as wp

import scene as s


@wp.kernel
def body_forces(dt: float, collider: wp.array(dtype=int), impulse: wp.array(dtype=wp.vec3),
                where: wp.array(dtype=wp.vec3), bodies: wp.array(dtype=int),
                body_q: wp.array(dtype=wp.transform), com: wp.array(dtype=wp.vec3),
                out: wp.array(dtype=wp.spatial_vector)):
    i = wp.tid()
    c = collider[i]
    if c < 0 or c >= bodies.shape[0]:
        return
    body = bodies[c]
    if body == -1:
        return
    force = impulse[i] / dt
    arm = where[i] - wp.transform_point(body_q[body], com[body])
    wp.atomic_add(out, body, wp.spatial_vector(force, wp.cross(arm, force)))


@wp.kernel
def remove_force(dt: float, body_q: wp.array(dtype=wp.transform), body_qd: wp.array(dtype=wp.spatial_vector),
                 force: wp.array(dtype=wp.spatial_vector), wheel: int, hinge_inertia: float,
                 out_q: wp.array(dtype=wp.transform), out_qd: wp.array(dtype=wp.spatial_vector)):
    """The MPM solve wants the body velocity without its own last impulse."""
    i = wp.tid()
    out_q[i] = body_q[i]
    out_qd[i] = body_qd[i]
    if i == wheel:
        # A hinged body can only have gained speed about the hinge axis.
        spin = dt * wp.spatial_bottom(force[i])[2] / hinge_inertia
        out_qd[i] = body_qd[i] - wp.spatial_vector(wp.vec3(0.0), wp.vec3(0.0, 0.0, spin))


@wp.kernel
def place_gate(gate: int, height: float, path: wp.array(dtype=wp.vec2), clock: wp.array(dtype=int),
               body_q: wp.array(dtype=wp.transform), body_qd: wp.array(dtype=wp.spatial_vector)):
    at = path[clock[0]]
    p = wp.transform_get_translation(body_q[gate])
    body_q[gate] = wp.transform(wp.vec3(p[0], height + at[0], p[2]), wp.quat_identity())
    body_qd[gate] = wp.spatial_vector(wp.vec3(0.0, at[1], 0.0), wp.vec3(0.0))


@wp.kernel
def record(joint_qd: wp.array(dtype=float), dof: int, clock: wp.array(dtype=int), trace: wp.array(dtype=float)):
    trace[clock[0]] = joint_qd[dof]
    clock[0] = clock[0] + 1


class Sluice:
    def __init__(self, a):
        import newton
        from newton.solvers import SolverImplicitMPM, SolverMuJoCo

        self.a = a
        shape = newton.ModelBuilder.ShapeConfig
        rigid = newton.ModelBuilder(up_axis=newton.Axis.Y, gravity=(0.0, s.GRAVITY, 0.0))
        at = lambda p: wp.transform(wp.vec3(*map(float, p)), wp.quat_identity())
        self.wheel = rigid.add_link(xform=at(s.WHEEL))
        blade = shape(density=s.BLADE_DENSITY, mu=0.09)
        for p, angle in s.blades():
            turn = wp.quat_from_axis_angle(wp.vec3(0.0, 0.0, 1.0), float(angle))
            rigid.add_shape_box(self.wheel, xform=wp.transform(wp.vec3(*map(float, p)), turn),
                                hx=s.BLADE_HALF[0], hy=s.BLADE_HALF[1], hz=s.BLADE_HALF[2], cfg=blade)
        # Capsules lie along Z in the frame of their shape.
        rigid.add_shape_capsule(self.wheel, radius=s.SHAFT_RADIUS, half_height=s.BLADE_HALF[2],
                                cfg=shape(density=s.SHAFT_DENSITY, mu=0.03))
        hinge = rigid.add_joint_revolute(-1, self.wheel, parent_xform=at(s.WHEEL), axis=newton.Axis.Z,
                                         damping=s.DAMPING)
        rigid.add_articulation([hinge])
        # The gate follows a prescribed path, so only the water needs to see it.
        self.gate = rigid.add_body(xform=at((s.GATE_X, s.GATE_Y, s.CENTRE_Z)), is_kinematic=True)
        hx, hy, hz = s.GATE_HALF
        rigid.add_shape_box(self.gate, hx=hx, hy=hy, hz=hz, cfg=shape(density=1000.0, mu=0.018))

        def wall(lower, upper):
            lower, upper = np.array(lower), np.array(upper)
            half = 0.5 * (upper - lower)
            rigid.add_shape_box(-1, xform=at(0.5 * (lower + upper)), hx=half[0], hy=half[1], hz=half[2],
                                cfg=shape(density=0.0, mu=0.0))

        front, back = s.CENTRE_Z - 0.5 * s.SPAN, s.CENTRE_Z + 0.5 * s.SPAN
        end, t = s.TOP - s.WALL, 1.0
        wall((-t, s.WALL - t, front - t), (end + t, s.WALL, back + t))
        wall((s.WALL - t, 0.0, front - t), (s.WALL, s.TOP, back + t))
        wall((end, 0.0, front - t), (end + t, s.TOP, back + t))
        wall((0.0, 0.0, front - t), (end, s.TOP, front))
        wall((0.0, 0.0, back), (end, s.TOP, back + t))
        wall((0.0, 0.0, front), (s.LIP, s.BED, back))
        self.model = rigid.finalize()

        sand = newton.ModelBuilder(up_axis=newton.Axis.Y, gravity=(0.0, s.GRAVITY, 0.0))
        SolverImplicitMPM.register_custom_attributes(sand)
        self.start, _ = s.reservoir(a.particles, compressed=False)
        edge = (s.water_kg() / s.DENSITY / a.particles) ** (1.0 / 3.0)
        n = a.particles
        sand.add_particles(pos=self.start.tolist(), vel=np.zeros((n, 3)).tolist(),
                           mass=[s.water_kg() / n] * n, radius=[0.5 * edge] * n)
        self.water = sand.finalize()
        self.water.mpm.friction.fill_(0.0)
        self.water.mpm.tensile_yield_ratio.fill_(1.0)
        self.water.mpm.viscosity.fill_(0.0)

        config = SolverImplicitMPM.Config()
        config.voxel_size = s.CELL
        config.max_iterations = a.iterations
        config.tolerance = a.tolerance
        config.strain_basis = "P0"
        config.velocity_basis = "Q1"
        config.collider_basis = a.collider_basis
        config.warmstart_mode = "particles"
        if a.cells > 0:
            config.grid_type = "sparse"
            config.max_active_cell_count = a.cells
        self.mpm = SolverImplicitMPM(self.water, config=config)
        self.mpm.setup_collider(model=self.model)
        self.rigid = SolverMuJoCo(self.model, disable_contacts=True)
        self.newton = newton
        self.path = wp.array([s.gate(i) for i in range(a.ticks + 1)], dtype=wp.vec2)
        self.clock = wp.zeros(1, dtype=int)
        self.trace = wp.zeros(a.ticks + 64, dtype=float)
        self.hinge_inertia = float(self.model.body_inertia.numpy()[self.wheel][2, 2])
        self.allocate()

    def allocate(self):
        self.state_0, self.state_1 = self.model.state(), self.model.state()
        self.control = self.model.control()
        self.newton.eval_fk(self.model, self.model.joint_q, self.model.joint_qd, self.state_0)
        self.flow = self.water.state()
        self.flow.mpm.particle_Jp.fill_(1.0)
        self.flow.body_q = wp.clone(self.state_0.body_q)
        self.flow.body_qd = wp.zeros_like(self.state_0.body_qd)
        self.flow.body_f = wp.zeros_like(self.state_0.body_f)
        self.applied = wp.zeros_like(self.state_0.body_f)
        m = 1 << 21
        self.impulse = wp.zeros(m, dtype=wp.vec3)
        self.where = wp.zeros(m, dtype=wp.vec3)
        self.collider = wp.full(m, value=-1, dtype=int)
        self.clock.zero_()
        self.trace.zero_()

    def collect(self):
        impulse, where, collider = self.mpm.collect_collider_impulses(self.flow)
        count = impulse.shape[0]
        if count > self.impulse.shape[0]:
            raise RuntimeError("impulse buffer too small")
        self.collider.fill_(-1)
        self.impulse[:count].assign(impulse)
        self.where[:count].assign(where)
        self.collider[:count].assign(collider)

    def tick(self):
        h = s.TICK / self.a.substeps
        inner = max(1, s.SUBSTEPS // self.a.substeps)
        for _ in range(self.a.substeps):
            for _ in range(inner):
                self.state_0.clear_forces()
                wp.launch(body_forces, dim=self.collider.shape[0], inputs=[
                    h, self.collider, self.impulse, self.where, self.mpm.collider_body_index,
                    self.state_0.body_q, self.model.body_com], outputs=[self.state_0.body_f])
                wp.copy(self.applied, self.state_0.body_f)
                self.rigid.step(self.state_0, self.state_1, self.control, None, h / inner)
                self.state_0.assign(self.state_1)
            wp.launch(remove_force, dim=self.model.body_count, inputs=[
                h, self.state_0.body_q, self.state_0.body_qd, self.applied, self.wheel, self.hinge_inertia],
                outputs=[self.flow.body_q, self.flow.body_qd])
            wp.launch(place_gate, dim=1, inputs=[
                self.gate, s.GATE_Y, self.path, self.clock, self.flow.body_q, self.flow.body_qd])
            self.mpm.step(self.flow, self.flow, None, None, h)
            self.mpm.project_outside(self.flow, self.flow, h)
            self.collect()
        # The hinge was added first, so it owns the first degree of freedom.
        wp.launch(record, dim=1, inputs=[self.state_0.joint_qd, 0, self.clock, self.trace])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", "--particles", type=int, default=1_000_000)
    parser.add_argument("--ticks", type=int, default=480)
    parser.add_argument("--substeps", type=int, default=2, help="MPM steps per 1/60 s tick")
    parser.add_argument("--iterations", type=int, default=50)
    parser.add_argument("--tolerance", type=float, default=1.0e-3)
    parser.add_argument("--collider-basis", default="pic8",
                        help="pic is the example setting, pic8 caps the contacts per cell and allows graph capture")
    parser.add_argument("--cells", type=int, default=1 << 18,
                        help="fixed capacity of the sparse grid, allows graph capture; 0 reallocates every step")
    parser.add_argument("--save")
    a = parser.parse_args()
    wp.config.quiet = True
    wp.init()
    with wp.ScopedDevice("cuda:0"):
        sim = Sluice(a)
        begin = time.perf_counter()
        graph = None
        sim.tick()
        sim.tick()
        sim.allocate()
        if a.cells > 0:
            with wp.ScopedCapture() as capture:
                sim.tick()
            graph = capture.graph
            # Recording does not run the work, but the arrays must match the graph.
            reset(sim)
        wp.synchronize()
        print(f"warm-up {time.perf_counter() - begin:.1f} s, graph {graph is not None}")
        begin = time.perf_counter()
        for _ in range(a.ticks):
            if graph is not None:
                wp.capture_launch(graph)
            else:
                sim.tick()
        wp.synchronize()
        seconds = time.perf_counter() - begin
        if a.cells > 0:
            sim.mpm.check_sparse_grid_rebuild_status()
        omega = sim.trace.numpy()[:a.ticks]
        positions = sim.flow.particle_q.numpy()
    if a.save:
        np.savez(a.save, positions=positions, omega=omega)
    import newton
    s.report("newton", newton.__version__, a.particles, a.ticks, seconds, omega, positions,
             substeps=a.substeps, iterations=a.iterations, graph=graph is not None,
             rotor_kg=round(float(sim.model.body_mass.numpy()[sim.wheel]), 1))


def reset(sim):
    """Put the captured arrays back to the start without reallocating them."""
    fresh = sim.water.state()
    sim.flow.particle_q.assign(fresh.particle_q)
    sim.flow.particle_qd.assign(fresh.particle_qd)
    for name in ("particle_qd_grad", "particle_elastic_strain", "particle_Jp", "particle_stress", "particle_transform"):
        if hasattr(sim.flow.mpm, name):
            getattr(sim.flow.mpm, name).assign(getattr(fresh.mpm, name))
    sim.flow.mpm.particle_Jp.fill_(1.0)
    for state in (sim.state_0, sim.state_1):
        state.joint_q.assign(sim.model.joint_q)
        state.joint_qd.zero_()
        sim.newton.eval_fk(sim.model, sim.model.joint_q, sim.model.joint_qd, state)
    sim.flow.body_q.assign(sim.state_0.body_q)
    sim.flow.body_qd.zero_()
    sim.applied.zero_()
    sim.impulse.zero_()
    sim.collider.fill_(-1)
    sim.clock.zero_()
    sim.trace.zero_()


if __name__ == "__main__":
    main()
