# Semiconductor verification interview practice

| Interview question | What to cover |
| --- | --- |
| How would you verify a synchronous FIFO? | Define legal operations at empty and full, full simultaneous read/write, pointer wrap, order, reset while busy, and coverage for each occupancy. Model the data with a queue. |
| The FIFO drops a payload only at full occupancy. What do you inspect? | Identify accepted read and write events separately. Inspect head, tail, count, and write enable around a full exchange. Follow the dropped word to the eventual scoreboard mismatch. |
| Which assertions would you write for ready/valid? | A source holds valid and data while stalled. The sink consumes only on a handshake. Use a scoreboard to check no loss, duplication, reorder, or unintended corruption. Define reset behavior for pending items. |
| How do you check round-robin fairness? | Check one-hot and grant subset safety first. Under persistent requests, bound service in terms of eligible opportunities. Account for handshakes, quiescence, and reset in the property. |
| Why can a scoreboard be wrong even when a test passes? | It can duplicate the DUT's mistake, sample at the wrong edge, omit a comparison, or let the mutant change traffic. Discuss independent models, negative controls, and mutation checks. |
| How should Verilog compute MAC overflow? | Widen operands and the sum enough to preserve all significant bits. Check the signedness and bit widths of intermediate expressions. Compare with full-precision software and target exact wrap. |
| What do you do when a mutation survives? | Check whether it built, whether the affected state was reached, and whether the error propagated to a checked output. Use an invariant or formal proof to establish exclusions. Keep unexplained candidates in the detection denominator. |
| Why keep both directed and randomized stimulus? | Directed tests pin down known corner cases and offer readable regression traces. Constrained random explores interactions that fixed scenarios miss. Record seeds and exact vectors for replay. |
| What does full functional coverage mean for signoff? | Each declared intent bin was observed. Review bin completeness, assertion coverage, structural coverage, reset strategy, and residual risks before making a signoff claim. |
| How do you verify a CDC FIFO? | Start with a new multi-clock contract. Consider Gray pointers, independent clocks and resets, synchronizer latency, and CDC analysis. Describe what digital simulation can observe and where structural checks are needed. |
| How would you map this framework to UVM? | Map stimulus to sequences, input drive to a driver, samples to a monitor, differential checks to a scoreboard, and coverage to a subscriber. Explain the benefit of virtual interfaces and a reusable agent. |
| How do you minimize a long, flaky failing test? | Reproduce with recorded vectors first. Preserve legal ordering and define a failure signature. Delete blocks, simplify fields, and rerun from reset to distinguish deterministic causes from timing or infrastructure issues. |

For a project walkthrough, start with the contract and one waveform. Show why the mutant's behavior is wrong at the sampled cycle, replay the reduced input on both designs, then explain what the experiment can and cannot establish.
