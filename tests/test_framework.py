import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from siliconverify.designs import DESIGNS, Design, pipeline_assertion
from siliconverify.mutations import MUTATIONS
from siliconverify.simulator import compile_design, decode
from siliconverify.stimulus import generate, validate
from siliconverify.verify import minimize, verify


class StimulusTests(unittest.TestCase):
    def test_seed_replay_and_legal_vectors(self):
        for design in DESIGNS.values():
            for strategy in ("directed", "random", "guided"):
                with self.subTest(design=design.module, strategy=strategy):
                    first = generate(design, strategy, 7, 128)
                    self.assertEqual(first, generate(design, strategy, 7, 128))
                    validate(design, first)
                    other = generate(design, strategy, 19, 128)
                    self.assertEqual(first == other, strategy == "directed")

    def test_invalid_vectors_rejected(self):
        design = DESIGNS["pipeline"]
        vectors = generate(design, "directed", 7, 20)
        for index, field, invalid in ((0, "rst", 0), (1, "in_data", 256), (4, "in_data", 255)):
            with self.subTest(index=index):
                broken = [vector.copy() for vector in vectors]
                broken[index][field] = invalid
                with self.assertRaises(ValueError):
                    validate(design, broken)

    def test_unknown_trace_value_preserved(self):
        self.assertEqual(decode("xx"), "xx")
        self.assertEqual(decode("1f"), 31)

    def test_temporal_assertion(self):
        previous = ({"out_ready": 0}, {"out_valid": 1, "out_data": 12})
        self.assertEqual(pipeline_assertion({}, {"out_valid": 1, "out_data": 13}, previous),
                         "output_stable_under_stall")
        self.assertIsNone(pipeline_assertion({}, previous[1], previous))

    def test_source_anchors_are_unique(self):
        for mutation in MUTATIONS:
            text = DESIGNS[mutation.design].rtl[0].read_text()
            self.assertNotEqual(mutation.apply(text), text)
            with self.assertRaises(ValueError):
                mutation.apply(text + text)


class RTLTests(unittest.TestCase):
    def test_baselines(self):
        for design in DESIGNS.values():
            with self.subTest(design=design.module), TemporaryDirectory() as tmp:
                binary = compile_design(design, Path(tmp))
                for strategy in ("directed", "random", "guided"):
                    vectors = generate(design, strategy, 7, 128)
                    self.assertIsNone(verify(design, binary, vectors)["failure"])

    def test_backpressure_reduction_and_wave(self):
        design = DESIGNS["pipeline"]
        mutation = next(m for m in MUTATIONS if m.id == "pipe_overwrite_stalled")
        vectors = generate(design, "directed", 7, 80)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            binary = compile_design(design, directory, mutation)
            failure = verify(design, binary, vectors)["failure"]
            self.assertEqual(failure["mismatches"], ("in_ready",))
            reduced, attempts = minimize(design, binary, vectors, failure)
            self.assertGreater(attempts, 0)
            self.assertEqual(len(reduced), 4)
            wave = directory / "signal.vcd"
            replay = verify(design, binary, reduced, wave)["failure"]
            self.assertEqual(replay["mismatches"], failure["mismatches"])
            self.assertEqual(replay["assertion"], failure["assertion"])
            self.assertIn("$enddefinitions", wave.read_text())
            self.assertIn("in_ready", wave.read_text())

    def test_custom_harness_with_parameter_and_stimulus_hooks(self):
        class DelayModel:
            def __init__(self, *, WIDTH):
                self.saved = 0

            def step(self, vector):
                previous = self.saved
                self.saved = 0 if vector["rst"] else vector["payload"]
                return {"sample": previous}, {"nonzero"} if previous else set()

        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "custom.sv"
            source.write_text("""
module custom #(parameter integer WIDTH = 1)
    (input logic clk, rst, input logic [WIDTH-1:0] payload,
     output logic [WIDTH-1:0] sample);
    always @(posedge clk)
        sample <= rst ? '0 : payload;
endmodule
""")
            design = Design(
                "custom", {"rst": 1, "payload": 3}, {"sample": 3}, DelayModel,
                ("nonzero",), ("balanced",), parameters={"WIDTH": 3}, sources=(source,),
                directed_vector=lambda design, cycle: {"rst": 0, "payload": cycle % 8},
                random_candidate=lambda design, rng, profile: {"rst": 0, "payload": rng.randrange(8)},
            )
            binary = compile_design(design, directory)
            for strategy in ("directed", "random", "guided"):
                vectors = generate(design, strategy, 7, 12)
                result = verify(design, binary, vectors)
                self.assertIsNone(result["failure"])
                self.assertGreater(result["coverage"]["nonzero"], 0)

    def test_mac_exact_wrap_counterexample(self):
        design = DESIGNS["mac"]
        mutation = next(m for m in MUTATIONS if m.id == "mac_exact_wrap_carry")
        vectors = [dict(rst=1, enable=0, clear=0, a=0, b=0)] + [
            dict(rst=0, clear=0, enable=int(bool(a)), a=a, b=b)
            for a, b in ((15, 15), (3, 5), (4, 4), (0, 0))
        ]
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.assertIsNone(verify(design, compile_design(design, directory), vectors)["failure"])
            failure = verify(design, compile_design(design, directory, mutation), vectors)["failure"]
            self.assertEqual(failure["cycle"], 4)
            self.assertEqual(failure["mismatches"], ("overflow",))

    def test_exclusion_examples_still_pass(self):
        for mutation in (m for m in MUTATIONS if m.classification != "candidate"):
            design = DESIGNS[mutation.design]
            with self.subTest(mutation=mutation.id), TemporaryDirectory() as tmp:
                binary = compile_design(design, Path(tmp), mutation)
                vectors = generate(design, "guided", 19, 128)
                self.assertIsNone(verify(design, binary, vectors)["failure"])


if __name__ == "__main__":
    unittest.main()

