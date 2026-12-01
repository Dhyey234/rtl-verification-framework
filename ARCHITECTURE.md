# Architecture

```mermaid
flowchart LR
    A["Design configuration<br/>Ports · widths · parameters · sources"] --> B["Generated SystemVerilog harness"]
    A --> C["Reference model and assertion callbacks"]
    M["Mutation catalog<br/>One anchored edit"] --> R["Isolated RTL source"]
    B --> S["Icarus compile and vvp"]
    R --> S
    G["Directed · constrained random · coverage guided"] --> V["Canonical input vector list"]
    V --> S
    V --> C
    C --> K["Expected samples and functional bins"]
    S --> Q["Observed samples and optional VCD"]
    K --> D["Differential and protocol checks"]
    Q --> D
    D --> F["First failure · coverage · timing"]
    F --> Z["Signature-preserving reducer"]
    Z --> V
    F --> P["Run JSON and campaign exports"]
```

The simulator compiles one binary per baseline or mutation. Two compilation workers handle independent temporary directories. The campaign then runs verification serially to limit runtime contention. Each run writes vectors into its own temporary directory and parses indexed output rows. Coverage is calculated from the same reference trace for every mutant. The reducer reuses the compiled binary.

```mermaid
sequenceDiagram
    participant H as SystemVerilog harness
    participant R as RTL module
    participant P as Python verifier
    H->>R: +0 ns drive this cycle's inputs
    H->>R: +4 ns read settled outputs
    H-->>P: Emit cycle index and four-state values
    H->>R: +5 ns rising edge updates state
    H->>R: +10 ns falling edge and next drive
    P->>P: Compare current outputs to model pre-edge state
    P->>P: Record bins and advance model for next vector
```

## Adding a harness

1. Provide a SystemVerilog top with `clk`, `rst`, and remaining named input and output ports. Give the `Design` object port widths, parameter overrides, source files, and coverage bin names.
2. Supply a Python model factory whose `step(vector)` returns `(expected_outputs, hit_bins)` and updates reference state. Use a behavioral representation independent of RTL implementation details.
3. Add an optional assertion callback receiving current inputs and observed outputs plus the preceding non-reset snapshot. For a producer that must hold input data under stalls, set `source_hold=(valid_port, data_port, ready_port)`.
4. Supply `directed_vector(design, cycle)` and `random_candidate(design, rng, profile)` callbacks for generated stimulus. Guided generation explores the configured profiles and picks the candidate that reaches the most new bins in one step.
5. Pass the configuration directly to `compile_design`, `generate`, and `verify` from Python. Register it in `DESIGNS` to expose it through the CLI and benchmark. With multiple source files, the first source is the editable mutation site.

The current harness assumes one clock and synchronous reset. Multi-clock domains and asynchronous reset need a different scheduler and sampling contract.
