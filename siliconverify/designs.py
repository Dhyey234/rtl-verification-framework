"""Demo harness definitions and behavioral oracles."""
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
Vector = dict[str, int]
Logic = int | str


@dataclass(frozen=True)
class Design:
    module: str
    inputs: dict[str, int]
    outputs: dict[str, int]
    model: Callable
    bins: tuple[str, ...]
    profiles: tuple[str, ...]
    parameters: dict[str, int] = field(default_factory=dict)
    sources: tuple[Path, ...] = ()
    assertion: Callable | None = None
    source_hold: tuple[str, str, str] | None = None
    directed_vector: Callable | None = None
    random_candidate: Callable | None = None

    @property
    def rtl(self):
        return self.sources or (ROOT / "rtl" / f"{self.module}.sv",)


class Fifo:
    def __init__(self, *, DEPTH, WIDTH):
        self.items = deque()
        self.capacity = DEPTH

    def step(self, v):
        size = len(self.items)
        expected = dict(empty=int(not size), full=int(size == self.capacity),
                        data_out=self.items[0] if size else 0)
        hits = {f"occupancy_{size}"}
        if v["rst"]:
            if size:
                hits.add("reset_busy")
            self.items.clear()
            return expected, hits
        read = v["pop"] and bool(self.items)
        if read:
            self.items.popleft()
        write = v["push"] and len(self.items) < self.capacity
        if write:
            self.items.append(v["data_in"])
        if read and write:
            hits.add("exchange")
            if size == self.capacity:
                hits.add("full_exchange")
        if v["pop"] and not read:
            hits.add("empty_read")
        if v["push"] and not write:
            hits.add("full_write")
        return expected, hits


class Arbiter:
    def __init__(self):
        self.priority = deque(range(4))

    def step(self, v):
        requests = {i for i in range(4) if v["req"] & (1 << i)}
        winner = next((i for i in self.priority if i in requests), None)
        expected = dict(grant=0 if winner is None else 1 << winner)
        if v["rst"]:
            hits = {"reset_rotated"} if self.priority[0] else set()
            self.priority = deque(range(4))
        else:
            hits = {f"requests_{len(requests)}"}
            if winner is not None:
                hits.add(f"winner_{winner}")
                if winner < self.priority[0]:
                    hits.add("wrapped_choice")
                self.priority.rotate(-(self.priority.index(winner) + 1))
        return expected, hits


class Pipeline:
    def __init__(self, *, WIDTH):
        self.stages = [None, None]

    def step(self, v):
        first, last = self.stages
        sink_accepts = last is not None and v["out_ready"]
        can_move = last is None or sink_accepts
        can_accept = first is None or can_move
        expected = dict(in_ready=int(can_accept), out_valid=int(last is not None),
                        out_data=last if last is not None else 0)
        count = sum(item is not None for item in self.stages)
        hits = {f"occupancy_{count}"}
        if v["rst"]:
            self.stages = [None, None]
            if count:
                hits.add("reset_busy")
            return expected, hits
        if can_move:
            self.stages = [None, first]
        if v["in_valid"] and can_accept:
            self.stages[0] = v["in_data"]
            if sink_accepts:
                hits.add("exchange")
        if v["in_valid"] and not can_accept:
            hits.add("input_stall")
        if last is not None and not v["out_ready"]:
            hits.add("output_stall")
        return expected, hits


class Mac:
    def __init__(self, *, OPERAND_WIDTH, ACC_WIDTH):
        self.acc = self.carry = 0
        self.modulus = 1 << ACC_WIDTH

    def step(self, v):
        expected = dict(result=self.acc, overflow=self.carry)
        hits = set()
        if v["rst"] or v["clear"]:
            if self.acc:
                hits.add("reset_busy" if v["rst"] else "clear_busy")
            if v["clear"] and v["enable"] and not v["rst"]:
                hits.add("clear_priority")
            self.acc = self.carry = 0
        elif v["enable"]:
            product = v["a"] * v["b"]
            quotient, self.acc = divmod(self.acc + product, self.modulus)
            self.carry = int(quotient > 0)
            hits.add("overflow" if self.carry else "no_overflow")
            if self.carry and self.acc == 0:
                hits.add("exact_wrap")
            if not product:
                hits.add("zero_product")
        else:
            self.carry = 0
            hits.add("hold")
        return expected, hits


def fifo_assertion(v, actual, previous):
    if actual["empty"] == actual["full"] == 1:
        return "fifo_flags_exclusive"
    return None


def arbiter_assertion(v, actual, previous):
    grant = actual["grant"]
    if isinstance(grant, int) and grant and (grant & (grant - 1) or grant & ~v["req"]):
        return "grant_onehot_subset"
    if isinstance(grant, int) and not grant and v["req"]:
        return "grant_when_requested"
    return None


def pipeline_assertion(v, actual, previous):
    if previous:
        old_v, old_actual = previous
        if old_actual["out_valid"] == 1 and not old_v["out_ready"]:
            if actual["out_valid"] != 1 or actual["out_data"] != old_actual["out_data"]:
                return "output_stable_under_stall"
    return None


def mac_assertion(v, actual, previous):
    if previous:
        old_v, old_actual = previous
        if not old_v["enable"] and not old_v["clear"] and actual["result"] != old_actual["result"]:
            return "accumulator_holds_when_disabled"
        if not old_v["enable"] and actual["overflow"] != 0:
            return "overflow_clears_when_disabled"
    return None


DESIGNS = {
    "fifo": Design(
        "fifo", dict(rst=1, push=1, pop=1, data_in=8), dict(empty=1, full=1, data_out=8), Fifo,
        tuple(f"occupancy_{n}" for n in range(5)) +
        ("exchange", "full_exchange", "empty_read", "full_write", "reset_busy"),
        ("balanced", "fill", "drain", "exchange", "reset"),
        dict(WIDTH=8, DEPTH=4), assertion=fifo_assertion,
    ),
    "arbiter": Design(
        "arbiter", dict(rst=1, req=4), dict(grant=4), Arbiter,
        tuple(f"requests_{n}" for n in range(5)) +
        tuple(f"winner_{n}" for n in range(4)) + ("wrapped_choice", "reset_rotated"),
        ("balanced", "contention", "sparse", "reset"), assertion=arbiter_assertion,
    ),
    "pipeline": Design(
        "pipeline", dict(rst=1, in_valid=1, out_ready=1, in_data=8),
        dict(in_ready=1, out_valid=1, out_data=8), Pipeline,
        ("occupancy_0", "occupancy_1", "occupancy_2", "exchange", "input_stall",
         "output_stall", "reset_busy"),
        ("balanced", "stall", "stream", "drain", "reset"),
        dict(WIDTH=8), assertion=pipeline_assertion,
        source_hold=("in_valid", "in_data", "in_ready"),
    ),
    "mac": Design(
        "mac", dict(rst=1, enable=1, clear=1, a=4, b=4), dict(result=8, overflow=1), Mac,
        ("reset_busy", "clear_busy", "clear_priority", "overflow", "no_overflow",
         "exact_wrap", "zero_product", "hold"),
        ("balanced", "large", "idle", "clear", "reset"),
        dict(OPERAND_WIDTH=4, ACC_WIDTH=8), assertion=mac_assertion,
    ),
}

