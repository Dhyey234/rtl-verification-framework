"""Single-site source edits tied to the checked-in baseline."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Mutation:
    design: str
    id: str
    category: str
    before: str
    after: str
    classification: str = "candidate"
    rationale: str = ""

    def apply(self, source):
        count = source.count(self.before)
        if count != 1:
            raise ValueError(f"{self.id}: expected one source anchor, found {count}")
        return source.replace(self.before, self.after, 1)


MUTATIONS = (
    Mutation("fifo", "fifo_full_early", "off-by-one",
             "full = count == DEPTH;", "full = count == DEPTH-1;"),
    Mutation("fifo", "fifo_drop_exchange", "dropped transaction",
             "count < DEPTH || take", "count < DEPTH"),
    Mutation("fifo", "fifo_tail_reset", "incorrect reset",
             "tail <= 0;", "tail <= DEPTH-1;"),
    Mutation("fifo", "fifo_unreachable_empty", "unreachable predicate",
             "empty = count == 0;", "empty = count == 0 || count == DEPTH+1;",
             "unreachable",
             "Reset gives count 0. Take requires count > 0, and put without take "
             "requires count < DEPTH. A simultaneous put and take preserves count. "
             "Inductively count remains in [0, DEPTH] after reset."),
    Mutation("arbiter", "arb_fixed_priority", "arbitration",
             "(int'(cursor)+offset) % 4", "offset"),
    Mutation("arbiter", "arb_bad_advance", "arbitration",
             "4'b0100: cursor <= 3;", "4'b0100: cursor <= 2;"),
    Mutation("arbiter", "arb_reset_offset", "incorrect reset",
             "if (rst)\n            cursor <= 0;", "if (rst)\n            cursor <= 2;"),
    Mutation("pipeline", "pipe_overwrite_stalled", "backpressure",
             "!last_valid || out_ready", "1'b1"),
    Mutation("pipeline", "pipe_drop_exchange", "dropped transaction",
             "first_valid <= in_valid;", "first_valid <= in_valid && !(out_valid && out_ready);"),
    Mutation("pipeline", "pipe_stale_reset", "incorrect reset",
             "last_valid <= 0;", "last_valid <= 1;"),
    Mutation("mac", "mac_ignore_carry", "overflow",
             "overflow <= |total[SUM_WIDTH-1:ACC_WIDTH];", "overflow <= 0;"),
    Mutation("mac", "mac_clear_loses_priority", "incorrect clear",
             "if (rst || clear)", "if (rst || (clear && !enable))"),
    Mutation("mac", "mac_exact_wrap_carry", "overflow boundary",
             "overflow <= |total[SUM_WIDTH-1:ACC_WIDTH];",
             "overflow <= total > (SUM_WIDTH'(1) << ACC_WIDTH);"),
    Mutation("mac", "mac_swap_operands", "equivalent expression",
             "product = a * b;", "product = b * a;", "equivalent",
             "The equal-width unsigned operands have a full-width unsigned product. "
             "Integer multiplication is commutative for all known binary inputs."),
)

