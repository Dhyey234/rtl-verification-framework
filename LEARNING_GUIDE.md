# RTL Verification and Mutation Testing Framework learning guide

## Start with the contract

Verification turns a design specification into observable checks. A test drives inputs, predicts the outputs, samples the DUT, and reports a discrepancy if the observations disagree. Specify the clock edge and reset semantics early. A monitor that samples before a state update can look one cycle late when the scoreboard expects a post-edge result.

Run the FIFO smoke sequence and open its VCD. At the rising edge where an empty FIFO accepts a write, the model enqueues the payload. The next pre-edge sample should show empty low and the payload visible at the head. Follow a simultaneous pop and push on full and confirm the occupancy stays constant.

## Read the reference model and harness together

In [designs.py](siliconverify/designs.py), `Fifo.step` derives outputs from the current queue, removes the head if a pop succeeds, and appends if space remains. The RTL instead manages storage, read and write indices, and occupancy. A deque avoids reproducing the wrap-around logic that the test should verify.

In [simulator.py](siliconverify/simulator.py), `testbench` generates signal declarations from port widths, binds parameters by name, and emits indexed pre-edge observations. In [verify.py](siliconverify/verify.py), `verify` aligns each sample with the same input vector. An X or Z remains visible in the resulting JSON. Converting unknown bits to zero could hide an initialization failure.

For arithmetic, read `Mac.step`. Python computes the unbounded mathematical sum and uses `divmod` to obtain the carry and wrapped result. SystemVerilog must explicitly preserve enough bits for the same result. Try an overflow boundary with products 225, 15, and 16 on consecutive enabled cycles. The accumulator wraps to zero at 256 and overflow asserts.

## Assert the protocol

The pipeline checker compares consecutive observed samples. If the sink stalled a valid output on the previous cycle, the output on the next cycle must still be valid with the same payload. The checker uses observed RTL signals so the same property remains meaningful if you swap out the reference model. Reset clears the previous observation used by this property.

For the arbiter, `grant & (grant - 1)` detects multiple set bits. `grant & ~req` finds grants to inactive requesters. These assertions cannot decide who should win a contention cycle. The rotated priority model checks that separately. A liveness property for this arbiter could track consecutive cycles of a held request and require a grant within four service edges.

## Choose stimulus and cover intent

A directed pattern efficiently targets an identified scenario. Constrained random testing explores varied combinations within legal input behavior. The pipeline source must keep its data and valid stable if ready was low. The generator and replay validator enforce that rule with the reference model even when a mutant asserts the wrong ready signal.

Functional coverage asks whether a planned event occurred. The FIFO tracks occupancy classes, rejected operations, reset while busy, and full exchange. A bin describes an event engineers care about and can express a combination of signals and state. Structural coverage answers a different question about executed RTL statements, branches, or toggles.

In [stimulus.py](siliconverify/stimulus.py), the guided strategy tries one candidate per profile from the current reference state and prioritizes immediate first hits. It can find a stall quickly if the state already supports a stall. A rare event requiring several arithmetic operations can elude one-step lookahead. Compare the two published budgets before proposing a more expensive generator.

## Use mutation testing to check the checker

A mutation modifies one RTL expression or assignment. A useful mutation represents a plausible design error and produces a difference under a legal input scenario. Read [mutations.py](siliconverify/mutations.py) and trace `fifo_drop_exchange`: changing acceptance when full drops a push that should replace the departing item. The first observed mismatch may be a flag or payload several cycles later.

Analyze survivors individually. Swapping the MAC operands preserves the product over the specified unsigned input domain. The FIFO unreachable mutation checks a count of depth plus one. A simple reset-reachable invariant excludes that count. The MAC exact-wrap mutant survives the 24-cycle budgets but fails at 128 cycles. Those three outcomes have different explanations.

## Reduce and debug a failure

Use the pipeline mutation commands in [README.md](README.md). Inspect `mismatches`, `inputs`, `expected`, and `actual` in the report. The original directed case fails when both storage stages are occupied and the sink holds ready low. Open the [paired waveform](evidence/waveforms/backpressure.svg) and locate the first difference at 34 ns. The correct input-ready signal deasserts. The mutant wrongly promises to accept another transaction.

In [verify.py](siliconverify/verify.py), `minimize` first trims the run after the failure, then deletes blocks, then tries zeroing fields. Every candidate must satisfy the source contract and reproduce the same failing fields and assertion. Choice of failure signature matters. A different failing field can indicate another consequence of the same RTL defect or a new bug. The resulting four-vector sequence is suited for a permanent directed regression.

## Practice

1. Write a legal reset-under-backpressure sequence and predict every pipeline output before running it.
2. Add a cross bin for a full FIFO exchange immediately after a write rejection. Explain what additional history you need.
3. Add the exact-wrap MAC case to a private scratch vector file. Replay it on the baseline and `mac_exact_wrap_carry`.
4. Sketch a bounded arbiter fairness monitor. Explain how reset and changing requests affect the bound.
5. Use the [interview questions](INTERVIEW_PREP.md) to explain your debugging choices out loud.
