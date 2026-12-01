"""Single-case runs and deterministic vector replay."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .designs import DESIGNS
from .mutations import MUTATIONS
from .simulator import compile_design
from .stimulus import generate
from .verify import minimize, verify


def write_json(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", choices=DESIGNS)
    parser.add_argument("--mutation", choices=[mutation.id for mutation in MUTATIONS])
    parser.add_argument("--strategy", choices=("directed", "random", "guided"), default="random")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--cycles", type=int, default=128)
    parser.add_argument("--vectors", type=Path, help="Replay a JSON vector list")
    parser.add_argument("--out", type=Path, default=Path("build/run"))
    parser.add_argument("--wave", action="store_true")
    parser.add_argument("--minimize", action="store_true")
    args = parser.parse_args()
    design = DESIGNS[args.design]
    mutation = next((m for m in MUTATIONS if m.id == args.mutation), None)
    if mutation and mutation.design != args.design:
        parser.error("mutation does not match selected design")
    vectors = (json.loads(args.vectors.read_text(encoding="utf-8")) if args.vectors else
               generate(design, args.strategy, args.seed, args.cycles))
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / "vectors.json", vectors)
    with TemporaryDirectory(prefix="siliconverify-build-") as tmp:
        binary = compile_design(design, Path(tmp), mutation)
        result = verify(design, binary, vectors, args.out / "wave.vcd" if args.wave else None)
        report = {
            "schema_version": 1,
            "design": args.design,
            "mutation": args.mutation,
            "stimulus": "replay" if args.vectors else args.strategy,
            "seed": None if args.vectors else args.seed,
            "result": result,
        }
        if args.minimize and result["failure"]:
            reduced, attempts = minimize(design, binary, vectors, result["failure"])
            write_json(args.out / "minimized.json", reduced)
            report["minimized"] = verify(
                design, binary, reduced, args.out / "minimized.vcd" if args.wave else None
            ) | {"simulated_candidates": attempts}
        write_json(args.out / "report.json", report)
    print(f"{args.design}: {'FAIL' if result['failure'] else 'PASS'} ({args.out / 'report.json'})")
    return int(result["failure"] is not None)


if __name__ == "__main__":
    raise SystemExit(main())

