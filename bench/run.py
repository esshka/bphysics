"""Time the sluice in bphysics and in other engines, one process at a time.

    python bench/run.py --genesis PY --newton PY --physx PY [--particles 250000 1000000] [--repeat 3]

Each PY is the interpreter of an environment holding that engine, see
docs/benchmarks.md. Engines without an interpreter are skipped. Rounds are
interleaved so a drift in clocks or temperature reaches every engine alike.
"""

import argparse
import json
import pathlib
import re
import statistics
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "bench"
VARIANTS = {
    "genesis": [("4 steps", [])],
    "newton": [("2 steps", ["--substeps", "2"]), ("1 step", ["--substeps", "1"])],
    "physx": [("16 iterations", ["--iterations", "16"]), ("4 iterations", ["--iterations", "4"])],
}


def launch(command):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if done.returncode:
        raise SystemExit(f"{command} failed:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")
    return done.stdout


def bphysics(particles, ticks):
    sluice = ROOT / "build" / ("sluice.exe" if sys.platform == "win32" else "sluice")
    text = launch([sluice, "--diagnose", "--finite", "--frames", ticks, "-n", particles])
    ms, peak = re.search(r"physics ([\d.]+) ms/tick  peak ([\d.]+) rpm", text).groups()
    rows = re.findall(r"^(\d+) [\d.]+ (-?[\d.]+) (-?[\d.]+) ", text, re.M)
    lost = re.search(r"downstream=(\d+) in_bed=(\d+)", text)
    return dict(engine="bphysics", particles=particles, ticks=ticks, ms_per_tick=float(ms), peak_rpm=float(peak),
                turns=float(rows[-1][2]), rpm=[float(r[1]) for r in rows],
                downstream=int(lost[1]), in_bed=int(lost[2]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--particles", type=int, nargs="+", default=[250_000, 1_000_000])
    parser.add_argument("--ticks", type=int, default=480)
    parser.add_argument("--repeat", type=int, default=3)
    for engine in VARIANTS:
        parser.add_argument(f"--{engine}", type=pathlib.Path, help=f"interpreter with {engine} installed")
    a = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    for n in a.particles:
        jobs = [("bphysics", "4 steps", lambda: bphysics(n, a.ticks))]
        for engine, variants in VARIANTS.items():
            python = getattr(a, engine)
            for name, flags in variants if python else ():
                command = [python, "-W", "ignore", ROOT / "bench" / f"{engine}_sluice.py",
                           "-n", n, "--ticks", a.ticks, *flags]
                jobs.append((engine, name, lambda c=command: json.loads(launch(c).split("RESULT ")[1].splitlines()[0])))
        runs = {(engine, name): [] for engine, name, _ in jobs}
        for _ in range(a.repeat):
            for engine, name, job in jobs:
                runs[engine, name].append(job())
                print(f"{n:>8} {engine:<9} {name:<14} {runs[engine, name][-1]['ms_per_tick']:8.3f}", flush=True)
        print(f"\n{'':>8} {'':<24} {'ms/tick':>8} {'min':>8} {'max':>8} {'x real time':>12} {'peak rpm':>9} {'turns':>7}")
        for (engine, name), all_runs in runs.items():
            ms = [r["ms_per_tick"] for r in all_runs]
            middle = statistics.median(ms)
            last = all_runs[-1]
            print(f"{n:>8} {engine:<9} {name:<14} {middle:8.3f} {min(ms):8.3f} {max(ms):8.3f} "
                  f"{1000 / 60 / middle:12.2f} {last['peak_rpm']:9.2f} {last['turns']:7.3f}")
        print(flush=True)
        (OUT / f"sluice-{n}.json").write_text(
            json.dumps([dict(engine=e, variant=v, runs=r) for (e, v), r in runs.items()], indent=1))


if __name__ == "__main__":
    main()
