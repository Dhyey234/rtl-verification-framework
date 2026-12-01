# RTL Verification and Mutation Testing Framework

RTL Verification and Mutation Testing Framework is an independent, deterministic verification framework for synchronous SystemVerilog. It runs RTL in Icarus Verilog, compares sampled outputs against Python reference models, checks protocol assertions, and records functional coverage. The included campaign measures how well directed, constrained-random, and coverage-guided stimulus detect controlled RTL faults.

Each harness drives inputs, samples outputs before the active edge, and advances a Python reference model on the same sequence. Replay files preserve the stimulus, seed and first mismatch for debugging. The four DUTs use one clock. [Architecture and sampling](ARCHITECTURE.md)

| Vector budget per run | Directed | Constrained-random | Coverage-guided |
| --- | ---: | ---: | ---: |
| 128 | 9/12 | 12/12 | 12/12 |
| 24 | 9/12 | 11/12 | 11/12 |

Each cell counts eligible catalog faults detected over five seeds. The campaign has 36 functional coverage bins. Random and guided aggregate detections tie at both budgets. [128-vector campaign](evidence/portfolio.json) · [24-vector campaign](evidence/short-budget/portfolio.json)

## Quick start

Use Linux or Ubuntu WSL with Python 3.10+ and Icarus Verilog. The archived campaign used Icarus 12.0.

```bash
sudo apt-get update
sudo apt-get install iverilog
python3 -m unittest discover -s tests -v
python3 -m siliconverify.cli fifo --strategy random --seed 7 --cycles 128 --wave
```

No Python packages or API keys are required. The simulator is documented in the [Icarus Verilog usage guide](https://steveicarus.github.io/iverilog/usage/). If package installation requires admin rights you lack, an x86-64 Ubuntu package can be extracted within the checkout.

```bash
mkdir -p .tools
(cd .tools && apt-get download iverilog && dpkg-deb -x ./iverilog_*.deb iverilog)
```

## Replay the archived failure

The replay reduces a stalled-pipeline mismatch to four vectors. The first readiness mismatch remains at 34 ns. Check both the expected failure exit and the four-vector result in a fresh directory.

```bash
(
  set -eu
  mkdir -p build
  work=$(mktemp -d build/replay.XXXXXX)
  status=0
  python3 -m siliconverify.cli pipeline --mutation pipe_overwrite_stalled \
    --strategy directed --seed 7 --cycles 128 --minimize --wave --out "$work/mutant" || status=$?
  test "$status" -eq 1
  python3 -c 'import json, sys; assert len(json.load(open(sys.argv[1]))) == 4' \
    "$work/mutant/minimized.json"
  python3 -m siliconverify.cli pipeline --vectors "$work/mutant/minimized.json" \
    --wave --out "$work/baseline"
  python3 scripts/waveform_svg.py "$work/baseline/wave.vcd" "$work/mutant/minimized.vcd" \
    "$work/backpressure.svg"
)
```

The mutant run writes `report.json`, `vectors.json`, `minimized.json`, and VCD traces. The baseline run must pass on the same minimized vectors. Inspect either raw VCD in GTKWave or view the paired waveform below.

![Paired pipeline waveform](evidence/waveforms/backpressure.svg)

## Full campaigns

```bash
./scripts/benchmark.sh --out build/campaign
./scripts/benchmark.sh --cycles 24 --out build/short-budget
```

## Project map

| Document | Contents |
| --- | --- |
| [SPEC.md](SPEC.md) | RTL contracts and verification semantics |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Data flow, sampling diagram, and harness extension |
| [LEARNING_GUIDE.md](LEARNING_GUIDE.md) | Fundamentals, code walkthroughs, and debugging exercises |
| [INTERVIEW_PREP.md](INTERVIEW_PREP.md) | Semiconductor verification interview practice |
| [PORTFOLIO.md](PORTFOLIO.md) | Experiment design, results, and limitations |
| [PROGRESS.md](PROGRESS.md) | Implementation and verification record |
| [LICENSE](LICENSE), [notices](THIRD_PARTY_NOTICES.md), [release notes](CHANGELOG.md) | License and release scope |

The primary [portfolio export](evidence/portfolio.json) and [raw trials](evidence/trials.json) capture source hashes, test conditions, timings, coverage, failure details, and replay checks. The [short-budget export](evidence/short-budget/portfolio.json) uses the same seeds and campaign procedure.
