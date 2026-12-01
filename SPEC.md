# Verification specification

## Clock and reset

All demos use one rising-edge clock and active-high synchronous reset. The first vector must assert reset. Each vector drives inputs at the start of a 10 ns cycle, samples settled pre-edge outputs at +4 ns, and clocks state at +5 ns. Cycle zero is initialization only. Subsequent reset cycles still compare pre-edge values and clear temporal assertion history. Reset effects are visible at the next sample. A test requiring observation of the final transition must include a following probe vector.

## RTL contracts

| DUT | Contract |
| --- | --- |
| FIFO | Four entries of 8 bits by default. The head is visible before a pop and zero when empty. A pop on empty is ignored. A push on full is ignored unless a pop also succeeds. At empty, simultaneous push and pop writes the new payload with no bypass. Reset empties the queue. |
| Arbiter | Four requesters and one combinational one-hot grant. Search order starts at the cursor, which resets to requester 0. Each grant is a service and advances priority to the next requester. No requests produce no grant and preserve the cursor. |
| Pipeline | Two registered elastic stages. A transfer occurs when valid and ready are both asserted at the edge. Full stages may advance and refill on the same edge. Output valid and payload remain stable across a stall until acceptance or reset. The payload reads zero when invalid. Reset discards both stages. |
| MAC | Default unsigned 4-bit operands and 8-bit accumulator. Reset and clear have priority over enable. An enabled edge accumulates the full product modulo 256. Overflow reports an enabled sum greater than 255 at the next sample. On an idle edge the result holds and overflow clears. |

The source for the pipeline also holds valid and payload based on baseline input readiness. This creates one legal canonical sequence that can be shared by all mutants. A mutant that changes readiness cannot influence the stimulus sequence.

## Checks and results

Every sample after initialization is compared field by field against the independent model. Four-state outputs containing X or Z are preserved as strings for reporting and mismatch against a known expected integer. Python assertions check FIFO flag exclusivity, arbiter grant validity, output stall stability, and MAC idle behavior. An assertion can fire at the same sample as a differential mismatch.

Coverage counts declared, design-specific functional events computed from reference history and inputs. Coverage describes exercised intent even on mutated DUTs. Seed and generated vectors determine the run. Detection is the first observable mismatch or assertion failure. Simulator errors and malformed sample streams cause a diagnostic and abort the campaign.

A mutation applies one uniquely anchored edit in an isolated RTL copy. Manually justified equivalent and unreachable cases remain in the run as controls. A surviving eligible mutation is undetected under the tested budget. The minimizer preserves initial reset, stimulus legality, and the earliest failure's mismatched ports and assertion identifier. It removes cycles and zeroes input fields to a local fixed point.

JSON schema version 1 stores observations, coverage counters, timings, and experiment metadata. VCD output is available for full or reduced sequences.
