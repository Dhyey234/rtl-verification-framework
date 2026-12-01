# SiliconVerify

SiliconVerify is an independent, deterministic verification framework for synchronous SystemVerilog. It runs RTL in Icarus Verilog, compares sampled outputs against Python reference models, checks protocol assertions, and records functional coverage. The included campaign measures how well directed, constrained-random, and coverage-guided stimulus detect controlled RTL faults.

## Quick start

From Ubuntu WSL with Python 3.10 or later:

```bash
sudo apt-get update
sudo apt-get install iverilog
python3 -m unittest discover -s tests -v
python3 -m siliconverify.cli fifo --strategy random --seed 7 --cycles 128 --wave
./scripts/benchmark.sh --out build/campaign
./scripts/benchmark.sh --cycles 24 --out build/short-budget
```

No Python packages or API keys are required. The simulator is documented in the [Icarus Verilog usage guide](https://steveicarus.github.io/iverilog/usage/). If package installation requires admin rights you lack, an x86-64 Ubuntu package can be extracted within the checkout.

```bash
mkdir -p .tools
(cd .tools && apt-get download iverilog && dpkg-deb -x ./iverilog_*.deb iverilog)
```

## Debug a mutation

```bash
python3 -m siliconverify.cli pipeline --mutation pipe_overwrite_stalled \
  --strategy directed --seed 7 --cycles 128 --minimize --wave --out build/mutant
python3 -m siliconverify.cli pipeline --vectors build/mutant/minimized.json \
  --wave --out build/baseline
```

The first invocation exits 1 on the expected verification failure. A clean verification exits 0. An infrastructure error terminates with a diagnostic. Use a separate output directory per run. The first run produces `report.json`, `vectors.json`, `minimized.json`, and VCD traces of the full and reduced cases. The second produces a passing baseline trace for the identical reduced vectors. View VCDs in GTKWave or open the checked-in waveform comparison.

To regenerate the side-by-side SVG from those runs:

```bash
python3 scripts/waveform_svg.py build/baseline/wave.vcd build/mutant/minimized.vcd build/backpressure.svg
```

![Paired pipeline waveform](evidence/waveforms/backpressure.svg)

## Project map

| Document | Contents |
| --- | --- |
| [SPEC.md](SPEC.md) | RTL contracts and verification semantics |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Data flow, sampling diagram, and harness extension |
| [LEARNING_GUIDE.md](LEARNING_GUIDE.md) | Fundamentals, code walkthroughs, and debugging exercises |
| [INTERVIEW_PREP.md](INTERVIEW_PREP.md) | Semiconductor verification interview practice |
| [PORTFOLIO.md](PORTFOLIO.md) | Experiment design, results, and limitations |
| [PROGRESS.md](PROGRESS.md) | Implementation and verification record |

The primary [portfolio export](evidence/portfolio.json) and [raw trials](evidence/trials.json) capture source hashes, test conditions, timings, coverage, failure details, and replay checks. The [short-budget export](evidence/short-budget/portfolio.json) uses the same seeds and campaign procedure.
