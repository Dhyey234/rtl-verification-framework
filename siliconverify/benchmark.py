"""Matched-budget campaign across baseline designs, strategies, and mutations."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import platform
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from .cli import write_json
from .designs import DESIGNS, ROOT
from .mutations import MUTATIONS
from .simulator import compile_design, tool_versions
from .stimulus import generate
from .verify import verify

STRATEGIES = ("directed", "random", "guided")


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


def stable(result):
    return {key: value for key, value in result.items() if key != "verification_seconds"}


def compile_case(design, path, mutation):
    start = perf_counter()
    binary = compile_design(design, path, mutation)
    return binary, perf_counter() - start


def run_campaign(cycles, seeds):
    if cycles < 2 or not seeds or len(seeds) != len(set(seeds)):
        raise ValueError("provide at least two cycles and one or more unique seeds")
    builds, trials, generation = [], [], []
    with ExitStack() as stack:
        temporary = Path(stack.enter_context(TemporaryDirectory(prefix="siliconverify-campaign-")))
        executor = stack.enter_context(ThreadPoolExecutor(max_workers=2))
        cases = [(name, None) for name in DESIGNS] + [(m.design, m) for m in MUTATIONS]
        futures = {}
        for name, mutant in cases:
            key = mutant.id if mutant else name
            path = temporary / key
            path.mkdir()
            futures[key] = executor.submit(compile_case, DESIGNS[name], path, mutant)
        binaries = {}
        for key, future in futures.items():
            binaries[key], seconds = future.result()
            builds.append({"case": key, "compile_seconds": seconds})

        for name, design in DESIGNS.items():
            mutants = [m for m in MUTATIONS if m.design == name]
            for strategy in STRATEGIES:
                for seed in seeds:
                    started = perf_counter()
                    vectors = generate(design, strategy, seed, cycles)
                    seconds = perf_counter() - started
                    replay = generate(design, strategy, seed, cycles)
                    vector_hash = digest(vectors)
                    generation.append(dict(design=name, strategy=strategy, seed=seed,
                                           vector_sha256=vector_hash, generation_seconds=seconds,
                                           generation_reproduced=vectors == replay))
                    if vectors != replay:
                        raise RuntimeError("stimulus regeneration differed")
                    for mutant in (None, *mutants):
                        binary = binaries[mutant.id if mutant else name]
                        first = verify(design, binary, vectors)
                        second = verify(design, binary, replay)
                        matched = stable(first) == stable(second)
                        if not matched:
                            raise RuntimeError("simulation replay differed")
                        if first["failure"] and (mutant is None or mutant.classification != "candidate"):
                            raise RuntimeError(f"{name}: unexpected failure for {mutant or 'baseline'}")
                        trials.append(dict(design=name, strategy=strategy, seed=seed,
                                           mutation=mutant.id if mutant else None,
                                           vector_sha256=vector_hash, replay_matched=matched,
                                           replay_verification_seconds=second["verification_seconds"],
                                           **first))
    return {"builds": builds, "trials": trials, "generation": generation}


def summarize(raw):
    treatments = {}
    candidates = [m for m in MUTATIONS if m.classification == "candidate"]
    for strategy in STRATEGIES:
        trials = [row for row in raw["trials"] if row["strategy"] == strategy]
        baseline = [row for row in trials if row["mutation"] is None]
        generated = [row for row in raw["generation"] if row["strategy"] == strategy]
        by_mutant = {m.id: [row for row in trials if row["mutation"] == m.id] for m in candidates}
        detected = [key for key, rows in by_mutant.items() if any(row["failure"] for row in rows)]
        candidate_trials = [row for rows in by_mutant.values() for row in rows]
        failures = [row["failure"]["simulation_ns"] for row in candidate_trials if row["failure"]]
        coverages = {}
        for name, design in DESIGNS.items():
            coverage = {bin_name for row in baseline if row["design"] == name
                        for bin_name, count in row["coverage"].items() if count}
            coverages[name] = {"hit": len(coverage), "total": len(design.bins),
                               "missed_bins": sorted(set(design.bins) - coverage)}
        treatments[strategy] = {
            "mutants_detected": detected,
            "mutants_undetected": sorted(set(by_mutant) - set(detected)),
            "candidate_mutants": len(candidates),
            "mutation_detection_rate": len(detected) / len(candidates),
            "candidate_trial_count": len(candidate_trials),
            "candidate_trials_detected": len(failures),
            "min_first_failure_simulation_ns": min(failures, default=None),
            "median_first_failure_simulation_ns": median(failures) if failures else None,
            "median_verification_seconds": median(row["verification_seconds"] for row in trials),
            "median_generation_seconds": median(row["generation_seconds"] for row in generated),
            "coverage": coverages,
            "replay_matches": sum(row["replay_matched"] for row in trials),
            "replay_trials": len(trials),
        }
    return treatments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=128)
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 19, 43, 101, 313])
    parser.add_argument("--out", type=Path, default=Path("build/campaign"))
    args = parser.parse_args()
    if args.cycles < 2 or len(args.seeds) != len(set(args.seeds)):
        parser.error("provide at least two cycles and unique seeds")
    raw = run_campaign(args.cycles, args.seeds)
    results = summarize(raw)
    write_json(args.out / "trials.json", {"schema_version": 1, **raw})
    write_json(args.out / "portfolio.json", {
        "schema_version": 1,
        "project": "RTL Verification and Mutation Testing Framework",
        "tools": tool_versions() | {"python": platform.python_version(), "platform": platform.platform()},
        "configuration": {"cycles": args.cycles, "seeds": args.seeds, "compile_workers": 2,
                          "sample_period_ns": 10, "sample_offset_ns": 4,
                          "timings_exclude_replays": True},
        "source_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((*ROOT.glob("rtl/*.sv"), *ROOT.glob("siliconverify/*.py")))
        },
        "mutation_catalog": [vars(mutation) for mutation in MUTATIONS],
        "strategies": results,
    })
    for strategy, summary in results.items():
        print(f"{strategy:8} {len(summary['mutants_detected'])}/{summary['candidate_mutants']} "
              f"mutants, {summary['replay_matches']}/{summary['replay_trials']} replay matches")


if __name__ == "__main__":
    main()

