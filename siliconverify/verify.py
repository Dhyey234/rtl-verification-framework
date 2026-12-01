"""Differential checks, functional coverage, and failure reduction."""
from dataclasses import asdict, dataclass
from time import perf_counter

from .simulator import samples
from .stimulus import validate


@dataclass(frozen=True)
class Failure:
    cycle: int
    simulation_ns: int
    inputs: dict
    expected: dict
    actual: dict
    mismatches: tuple[str, ...]
    assertion: str | None

    @property
    def signature(self):
        return self.mismatches, self.assertion


def verify(design, binary, vectors, wave=None):
    started = perf_counter()
    validate(design, vectors)
    model = design.model(**design.parameters)
    coverage = dict.fromkeys(design.bins, 0)
    first, previous = None, None
    with samples(design, binary, vectors, wave) as observed:
        for cycle, (vector, actual) in enumerate(zip(vectors, observed, strict=True)):
            expected, hits = model.step(vector)
            # Cycle zero initializes synchronous state. A later reset interrupts
            # cross-cycle obligations while the reset takes effect at its edge.
            if cycle == 0:
                continue
            for name in hits:
                coverage[name] += 1
            mismatches = tuple(port for port in design.outputs if actual[port] != expected[port])
            assertion = None
            if design.assertion and not vector["rst"]:
                assertion = design.assertion(vector, actual, previous)
            if first is None and (mismatches or assertion):
                first = Failure(cycle, cycle * 10 + 4, vector, expected, actual, mismatches, assertion)
            previous = None if vector["rst"] else (vector, actual)
    return {
        "cycles": len(vectors),
        "failure": asdict(first) if first else None,
        "coverage": coverage,
        "verification_seconds": perf_counter() - started,
    }


def minimize(design, binary, vectors, failure):
    """Delete blocks and zero fields while preserving a legal failure signature."""
    signature = (failure["mismatches"], failure["assertion"])
    current = vectors[:failure["cycle"] + 1]
    attempts = 0

    def preserves(candidate):
        nonlocal attempts
        try:
            validate(design, candidate)
        except ValueError:
            return False
        attempts += 1
        found = verify(design, binary, candidate)["failure"]
        return found is not None and (found["mismatches"], found["assertion"]) == signature

    while True:
        changed = False
        partitions = 2
        while len(current) > 2:
            size = (len(current) - 1 + partitions - 1) // partitions
            for start in range(1, len(current), size):
                candidate = current[:start] + current[start + size:]
                if preserves(candidate):
                    current = candidate
                    partitions = max(2, partitions - 1)
                    changed = True
                    break
            else:
                if size == 1:
                    break
                partitions = min(len(current) - 1, partitions * 2)
        for index in range(1, len(current)):
            for key, value in current[index].items():
                if value:
                    candidate = current.copy()
                    candidate[index] = current[index] | {key: 0}
                    if preserves(candidate):
                        current = candidate
                        changed = True
        if not changed:
            return current, attempts

