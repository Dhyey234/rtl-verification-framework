# RTL Verification and Mutation Testing Framework portfolio evidence

RTL Verification and Mutation Testing Framework verifies four original synchronous SystemVerilog blocks using an Icarus harness and independent Python models. It exercises constrained input generation, differential checking, protocol assertions, functional coverage, mutation testing, replay, and automated failure reduction.

## Experiment

The two campaigns allocate 128 and 24 vectors per DUT, strategy, and seed, including the initial reset vector. Both use seeds 7, 19, 43, 101, and 313. The fixed directed suite is seed-insensitive, so its repeated runs confirm replay and provide timing samples. Each treatment uses the same baseline RTL, mutation set, checker, coverage plan, and cycle budget. A strategy's input list is reused for the baseline and each matching mutant. Build work is capped at two workers. Test runs execute serially.

The matrix contains four baselines and fourteen mutations. Twelve mutations are eligible for the detection score. The FIFO unreachable predicate and commutative MAC operand swap are exclusion controls justified by a reset invariant and algebra, respectively. Both controls remain in the trial data. An eligible fault is counted once in the aggregate detection rate if any seed finds it.

## Measured results

| Vectors | Strategy | Eligible faults found | Candidate runs that failed | Coverage bins hit | Median first failure | Median verification | Median generation |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 128 | Directed | 9/12 | 45/60 | 33/36 | 64 ns | 58.41 ms | 0.201 ms |
| 128 | Random | 12/12 | 57/60 | 36/36 | 64 ns | 57.19 ms | 0.322 ms |
| 128 | Guided | 12/12 | 56/60 | 36/36 | 64 ns | 57.43 ms | 4.798 ms |
| 24 | Directed | 9/12 | 45/60 | 33/36 | 64 ns | 53.35 ms | 0.059 ms |
| 24 | Random | 11/12 | 48/60 | 35/36 | 49 ns | 55.25 ms | 0.088 ms |
| 24 | Guided | 11/12 | 47/60 | 35/36 | 44 ns | 52.13 ms | 0.834 ms |

Coverage is the union of baseline bins hit across the five seeds. First-failure time is the simulated timestamp, conditioned on candidate runs that failed. The earliest failure was 14 ns for every treatment. Verification runtime is elapsed host time for validation, simulator launch, the full vector budget, and scoring. It excludes compilation, input generation, replay, and minimization. Generation and compile times are reported separately. All 540 paired runs reproduced their generated vectors, functional coverage counts, and first failure details. Runtime varies with host load.

The directed suite missed the arbiter reset-offset fault because the opening single request produces the same grant under both reset priorities and advances both cursors to the same state. Its small arithmetic operands never exercise overflow. At 24 vectors, both randomized strategies missed the exact-wrap fault and the corresponding bin. The guided strategy reached the same aggregate detection and coverage as random at both budgets. Its five-nanosecond lower failure-time median at 24 vectors describes a conditional sample, and generation took longer at both budgets.

## Artifacts and reproduction

- 128-vector campaign. [Summary](evidence/portfolio.json) · [Raw trials](evidence/trials.json)
- 24-vector campaign. [Summary](evidence/short-budget/portfolio.json) · [Raw trials](evidence/short-budget/trials.json)
- Pipeline failure. [Report](evidence/waveforms/failure.json) · [Minimized vectors](evidence/waveforms/minimized.json) · [Waveform comparison](evidence/waveforms/backpressure.svg) · [Baseline VCD](evidence/waveforms/baseline.vcd) · [Mutant VCD](evidence/waveforms/mutant.vcd)

Run `./scripts/benchmark.sh --out build/campaign` and `./scripts/benchmark.sh --cycles 24 --out build/short-budget` to regenerate the exports. The recorded runs used Python 3.14.4 and Icarus Verilog 12.0 on x86-64 Ubuntu WSL2.

## Scope

The small, curated mutation catalog supports a controlled demonstration. It provides limited evidence about defect distributions in production designs. Coverage is model-derived and measures the declared intent bins. The guided strategy uses immediate new-bin feedback from the model and can miss sequences whose value emerges several cycles later. Network services and AI are outside the campaign. The paired VCDs illustrate a reduction from 128 vectors to 4 using the same failure signature.
