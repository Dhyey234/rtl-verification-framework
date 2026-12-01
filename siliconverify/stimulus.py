"""Budgeted scenario generation against the reference contract."""
from copy import deepcopy
from random import Random


def constrained(design, values, pending):
    """Keep a source transaction stable against baseline backpressure."""
    if design.source_hold and pending is not None and not values["rst"]:
        valid, data, _ = design.source_hold
        return values | {valid: 1, data: pending}
    return values


def pending_data(design, vector, expected):
    if design.source_hold and not vector["rst"]:
        valid, data, ready = design.source_hold
        if vector[valid] and not expected[ready]:
            return vector[data]
    return None


def validate(design, vectors):
    if not isinstance(vectors, list) or not vectors or not isinstance(vectors[0], dict):
        raise ValueError("stimulus must be a nonempty JSON array of input objects")
    if vectors[0].get("rst") != 1:
        raise ValueError("stimulus must start with a reset cycle")
    model = design.model(**design.parameters)
    pending = None
    for cycle, vector in enumerate(vectors):
        if not isinstance(vector, dict) or vector.keys() != design.inputs.keys():
            raise ValueError(f"cycle {cycle}: input names do not match harness")
        for port, width in design.inputs.items():
            if type(vector[port]) is not int or not 0 <= vector[port] < (1 << width):
                raise ValueError(f"cycle {cycle}: {port} must be an unsigned {width}-bit integer")
        if vector != constrained(design, vector, pending):
            raise ValueError(f"cycle {cycle}: source changed a stalled transaction")
        expected, _ = model.step(vector)
        pending = pending_data(design, vector, expected)


def directed(design, cycle):
    if design.directed_vector:
        return design.directed_vector(design, cycle)
    # A fixed smoke suite with repeatable reset boundaries and distinct payloads.
    phase = (cycle - 1) % 20
    rst = int(phase == 19)
    if design.module == "fifo":
        return dict(rst=rst, push=int(phase < 6 or phase == 14),
                    pop=int(phase == 5 or 7 <= phase <= 12), data_in=phase + 1)
    if design.module == "arbiter":
        sequence = (1, 2, 4, 8, 15, 15, 15, 15, 0, 5, 10, 0, 3, 12, 0, 1, 0, 0, 0, 0)
        return dict(rst=rst, req=sequence[phase])
    if design.module == "pipeline":
        return dict(rst=rst, in_valid=int(phase < 8 or phase >= 17),
                    out_ready=int(phase not in (2, 3, 4, 5)), in_data=phase + 1)
    if design.module != "mac":
        raise ValueError(f"{design.module}: no directed stimulus callback")
    return dict(rst=rst, enable=int(phase % 4 != 3), clear=int(phase in (5, 12)),
                a=phase % 4, b=phase % 5)


def random_vector(design, rng, profile):
    if design.random_candidate:
        return design.random_candidate(design, rng, profile)

    def bit(probability):
        return int(rng.random() < probability)

    rst = bit(.65 if profile == "reset" else .035)
    if design.module == "fifo":
        push, pop = {
            "fill": (.95, .1), "drain": (.1, .95), "exchange": (.95, .95),
        }.get(profile, (.55, .50))
        return dict(rst=rst, push=bit(push), pop=bit(pop),
                    data_in=rng.randrange(1 << design.inputs["data_in"]))
    if design.module == "arbiter":
        probabilities = {"contention": .85, "sparse": .25}
        req = sum(bit(probabilities.get(profile, .5)) << i for i in range(4))
        return dict(rst=rst, req=req)
    if design.module == "pipeline":
        valid, ready = {
            "stall": (.95, .08), "stream": (.95, .95), "drain": (.07, .95),
        }.get(profile, (.65, .60))
        return dict(rst=rst, in_valid=bit(valid), out_ready=bit(ready),
                    in_data=rng.randrange(1 << design.inputs["in_data"]))
    if design.module != "mac":
        raise ValueError(f"{design.module}: no random stimulus callback")
    limit = 1 << design.inputs["a"]
    floor = limit // 2 if profile == "large" else 0
    return dict(rst=rst, enable=bit(.10 if profile == "idle" else .80),
                clear=bit(.70 if profile == "clear" else .08),
                a=rng.randrange(floor, limit), b=rng.randrange(floor, limit))


def generate(design, strategy, seed, cycles):
    if cycles < 2:
        raise ValueError("at least two cycles are required")
    if strategy not in ("directed", "random", "guided"):
        raise ValueError(f"unknown strategy: {strategy}")
    rng = Random(seed)
    model = design.model(**design.parameters)
    vectors, covered, pending = [], set(), None
    for cycle in range(cycles):
        if cycle == 0:
            vector = dict.fromkeys(design.inputs, 0) | {"rst": 1}
        elif strategy == "directed":
            vector = constrained(design, directed(design, cycle), pending)
        else:
            profiles = design.profiles if strategy == "guided" and design.profiles else ("balanced",)
            candidates = (constrained(design, random_vector(design, rng, profile), pending)
                          for profile in profiles)

            def new_bins(candidate):
                _, hits = deepcopy(model).step(candidate)
                return len(hits - covered)

            vector = max(candidates, key=new_bins) if strategy == "guided" else next(candidates)
        expected, hits = model.step(vector)
        if cycle > 0:
            covered.update(hits)
        pending = pending_data(design, vector, expected)
        vectors.append(vector)
    return vectors

