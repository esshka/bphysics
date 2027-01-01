"""The sluice in PhysX 5 through ovphysx: position-based fluid and its rigid solver.

A different method from MPM: pressure comes from iterating density constraints
between neighbours, so the cost follows the iteration count.
"""

import argparse
import time
from importlib.metadata import version

import numpy as np

import scene as s

HEAD = """#usda 1.0
(
    metersPerUnit = 1
    kilogramsPerUnit = 1
    upAxis = "Y"
    defaultPrim = "World"
)

def Xform "World"
{{
    def PhysicsScene "Scene" (prepend apiSchemas = ["PhysxSceneAPI"])
    {{
        vector3f physics:gravityDirection = (0, -1, 0)
        float physics:gravityMagnitude = {gravity}
        uint physxScene:gpuMaxParticleContacts = 8388608
        uint physxScene:gpuCollisionStackSize = 268435456
        uint physxScene:gpuHeapCapacity = 268435456
        uint64 physxScene:gpuTempBufferCapacity = 268435456
        uint physxScene:timeStepsPerSecond = {rate}
    }}

    def Material "Water" (prepend apiSchemas = ["PhysxPBDMaterialAPI"])
    {{
        float physxPBDMaterial:friction = 0
        float physxPBDMaterial:density = {density}
    }}

    def Material "Smooth" (prepend apiSchemas = ["PhysicsMaterialAPI"])
    {{
        float physics:dynamicFriction = 0
        float physics:staticFriction = 0
    }}
"""

BOX = """
    def Cube "{name}" (prepend apiSchemas = ["PhysicsCollisionAPI", "MaterialBindingAPI"{more}])
    {{
        double size = 1
        double3 xformOp:translate = ({x}, {y}, {z})
        float xformOp:rotateZ = {turn}
        double3 xformOp:scale = ({sx}, {sy}, {sz})
        uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:rotateZ", "xformOp:scale"]
        rel material:binding:physics = </World/Smooth>
        {extra}
    }}
"""


def box(name, centre, size, turn=0.0, more="", extra=""):
    x, y, z = centre
    return BOX.format(name=name, x=x, y=y, z=z, sx=size[0], sy=size[1], sz=size[2], turn=turn, more=more, extra=extra)


def usd(a, start):
    edge = (s.water_kg() / s.DENSITY / a.particles) ** (1.0 / 3.0)
    text = [HEAD.format(gravity=-s.GRAVITY, density=s.DENSITY, rate=60 * a.substeps)]

    def wall(name, lower, upper):
        lower, upper = np.array(lower), np.array(upper)
        text.append(box(name, 0.5 * (lower + upper), upper - lower))

    front, back = s.CENTRE_Z - 0.5 * s.SPAN, s.CENTRE_Z + 0.5 * s.SPAN
    end, t = s.TOP - s.WALL, 2.0
    wall("Floor", (-t, s.WALL - t, front - t), (end + t, s.WALL, back + t))
    wall("Left", (s.WALL - t, 0.0, front - t), (s.WALL, s.TOP, back + t))
    wall("Right", (end, 0.0, front - t), (end + t, s.TOP, back + t))
    wall("Front", (0.0, 0.0, front - t), (end, s.TOP, front))
    wall("Back", (0.0, 0.0, back), (end, s.TOP, back + t))
    wall("Bed", (0.0, 0.0, front), (s.LIP, s.BED, back))

    text.append(box("Gate", (s.GATE_X, s.GATE_Y, s.CENTRE_Z), 2.0 * s.GATE_HALF,
                    more=', "PhysicsRigidBodyAPI", "PhysxRigidBodyAPI"',
                    extra="bool physics:kinematicEnabled = true\n        "
                          f"int physxRigidBody:solverPositionIterationCount = {a.iterations}"))

    x, y, z = s.WHEEL
    text.append(f"""
    def Xform "Wheel" (prepend apiSchemas = ["PhysicsRigidBodyAPI", "PhysxRigidBodyAPI"])
    {{
        double3 xformOp:translate = ({x}, {y}, {z})
        uniform token[] xformOpOrder = ["xformOp:translate"]
        float physxRigidBody:angularDamping = 0
        float physxRigidBody:linearDamping = 0
        float physxRigidBody:sleepThreshold = 0
        # The GPU solver runs the largest count found in the scene for everything.
        int physxRigidBody:solverPositionIterationCount = {a.iterations}
""")
    for i, (p, angle) in enumerate(s.blades()):
        text.append(box(f"Blade{i}", p, 2.0 * s.BLADE_HALF, turn=np.degrees(angle), more=', "PhysicsMassAPI"',
                        extra=f"float physics:density = {s.BLADE_DENSITY}"))
    text.append(f"""
        def Capsule "Shaft" (prepend apiSchemas = ["PhysicsCollisionAPI", "PhysicsMassAPI", "MaterialBindingAPI"])
        {{
            uniform token axis = "Z"
            double height = {2.0 * s.BLADE_HALF[2]}
            double radius = {s.SHAFT_RADIUS}
            float physics:density = {s.SHAFT_DENSITY}
            rel material:binding:physics = </World/Smooth>
        }}
    }}

    def PhysicsRevoluteJoint "Hinge" (prepend apiSchemas = ["PhysicsDriveAPI:angular"])
    {{
        uniform token physics:axis = "Z"
        rel physics:body1 = </World/Wheel>
        point3f physics:localPos0 = ({x}, {y}, {z})
        point3f physics:localPos1 = (0, 0, 0)
        uniform token drive:angular:physics:type = "force"
        float drive:angular:physics:stiffness = 0
        float drive:angular:physics:targetVelocity = 0
        float drive:angular:physics:damping = {np.radians(s.DAMPING)}
    }}

    def PhysxParticleSystem "Particles" (prepend apiSchemas = ["MaterialBindingAPI"])
    {{
        float particleContactOffset = {0.5 * edge / (0.99 * 0.6)}
        int solverPositionIterationCount = {a.iterations}
        rel simulationOwner = </World/Scene>
        rel material:binding:physics = </World/Water>
    }}

    def Points "Liquid" (prepend apiSchemas = ["PhysxParticleSetAPI", "PhysicsMassAPI"])
    {{
        bool physxParticle:fluid = 1
        rel physxParticle:particleSystem = </World/Particles>
        float physics:mass = {s.water_kg()}
        point3f[] points = [{", ".join("(%.5f,%.5f,%.5f)" % tuple(p) for p in start)}]
        float[] widths = [{edge}] (interpolation = "constant")
    }}
}}
""")
    return "".join(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", "--particles", type=int, default=1_000_000)
    parser.add_argument("--ticks", type=int, default=480)
    parser.add_argument("--substeps", type=int, default=1, help="PhysX steps per 1/60 s tick")
    parser.add_argument("--iterations", type=int, default=16, help="density iterations per step, 16 is the USD default")
    parser.add_argument("--direct", action="store_true",
                        help="keep the state on the GPU; PhysX then refuses to move the gate, so use at most 45 ticks")
    parser.add_argument("--save")
    a = parser.parse_args()

    import ovstage
    from ovphysx import PhysX, PhysXConfig
    from ovphysx.population import physics_population_descs
    from ovphysx.samples.python_samples.schema_support import physx_schema_paths
    from ovphysx.types import SimObjectType

    start, _ = s.reservoir(a.particles, compressed=False)
    ovstage.population.register_usd_schemas([str(p) for p in physx_schema_paths()])
    stage = ovstage.Stage("sluice")
    ovstage.population.open_usd_from_string_with_desc(
        stage, usd(a, start), ordinal=1, time=ovstage.population.DEFAULT_TIME,
        descs=physics_population_descs(rendering=True))
    stage.advance_write_floor(ordinal=1).wait()
    physx = PhysX(config=PhysXConfig(carbonite_overrides={"/physics/suppressReadback": a.direct}))
    physx.wait_task(physx.attach_ovstage(stage, read_ordinal=1))

    def vectors(kind, name, pattern):
        with physx.read_sync(kind, [name], pattern=pattern) as result:
            return np.concatenate([np.array(g.tensors[0].numpy()).reshape(-1, 3) for g in result.groups])

    def move_gate(height):
        with physx.write_sync(SimObjectType.RIGID_BODY, ["kinematicTargetPosition"], pattern="/World/Gate") as session:
            for group in session.groups:
                group.tensors[0].assign([[s.GATE_X, height, s.CENTRE_Z]])
                session.commit_sync(group)

    omega = []

    def run(first, ticks):
        h = s.TICK / a.substeps
        for i in range(first, first + ticks):
            travel, speed = s.gate(i)
            for j in range(a.substeps):
                height = s.GATE_Y + travel - speed * h * (a.substeps - 1 - j)
                if speed:
                    move_gate(height)
                physx.step_sync(h)
            omega.append(vectors(SimObjectType.RIGID_BODY, "angularVelocity", "/World/Wheel")[0, 2])

    # There is no rewind, so the first ticks warm up the GPU buffers. The gate is
    # still closed and they count for the trace but not for the time.
    warm = 5
    run(0, warm)
    begin = time.perf_counter()
    run(warm, a.ticks - warm)
    positions = vectors(SimObjectType.PARTICLE_SET, "points", "/World/Liquid")
    seconds = (time.perf_counter() - begin) * a.ticks / (a.ticks - warm)
    if a.save:
        np.savez(a.save, positions=positions, omega=np.array(omega))
    s.report("physx", version("ovphysx"), a.particles, a.ticks, seconds, omega, positions,
             substeps=a.substeps, iterations=a.iterations)
    physx.wait_task(physx.detach_ovstage())
    physx.destroy()
    stage.destroy()


if __name__ == "__main__":
    main()
