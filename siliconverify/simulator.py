"""Generated SystemVerilog harness and Icarus batch interface."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .designs import ROOT


def tool(name):
    workspace = ROOT / ".tools" / "iverilog" / "usr" / "bin" / name
    installed = shutil.which(name)
    if installed:
        return installed
    if workspace.is_file():
        return str(workspace)
    raise RuntimeError(f"{name} unavailable. Install the Ubuntu iverilog package.")


def compiler():
    command = [tool("iverilog")]
    lib = ROOT / ".tools" / "iverilog" / "usr" / "lib" / "x86_64-linux-gnu" / "ivl"
    if lib.is_dir() and Path(command[0]).is_relative_to(ROOT / ".tools"):
        command.extend(("-B", str(lib)))
    return command


def tool_versions():
    versions = {}
    for name, command in (("iverilog", compiler()), ("vvp", [tool("vvp")])):
        result = subprocess.run([*command, "-V"], capture_output=True, text=True, timeout=15)
        versions[name] = (result.stdout or result.stderr).splitlines()[0]
    return versions


def testbench(design):
    signals = "\n    ".join(
        f"{kind} [{width-1}:0] {name};"
        for kind, ports in (("logic", design.inputs), ("wire", design.outputs))
        for name, width in ports.items()
    )
    params = ", ".join(f".{name}({value})" for name, value in design.parameters.items())
    params = f"#({params}) " if params else ""
    ports = ", ".join(f".{name}({name})" for name in ("clk", *design.inputs, *design.outputs))
    input_format = " ".join("%h" for _ in design.inputs)
    output_format = " ".join("%h" for _ in design.outputs)
    input_ports = ", ".join(design.inputs)
    output_ports = ", ".join(design.outputs)
    return f"""\
`timescale 1ns/1ps
module sv_tb;
    logic clk = 0;
    {signals}
    {design.module} {params}dut ({ports});
    integer fd, read_count, cycle;
    string vector_path, wave_path;

    initial begin
        if (!$value$plusargs("vectors=%s", vector_path))
            $fatal(1, "Missing vector path");
        fd = $fopen(vector_path, "r");
        if (!fd) $fatal(1, "Cannot open vector path");
        if ($value$plusargs("wave=%s", wave_path)) begin
            $dumpfile(wave_path);
            $dumpvars(0, sv_tb);
        end
        cycle = 0;
        read_count = $fscanf(fd, "{input_format}", {input_ports});
        while (read_count == {len(design.inputs)}) begin
            #4;
            $display("SV_SAMPLE %0d {output_format}", cycle, {output_ports});
            $fflush();
            #1 clk = 1;
            #5 clk = 0;
            cycle = cycle + 1;
            read_count = $fscanf(fd, "{input_format}", {input_ports});
        end
        if (!$feof(fd)) $fatal(1, "Malformed vector file");
        $fclose(fd);
    end
endmodule
"""


def compile_design(design, directory, mutation=None):
    bench = directory / "sv_tb.sv"
    bench.write_text(testbench(design), encoding="utf-8")
    sources = list(design.rtl)
    if mutation:
        if mutation.design != design.module:
            raise ValueError("mutation does not match selected design")
        mutated = directory / sources[0].name
        mutated.write_text(mutation.apply(sources[0].read_text(encoding="utf-8")), encoding="utf-8")
        sources[0] = mutated
    binary = directory / "simulation.vvp"
    command = [*compiler(), "-g2012", "-s", "sv_tb", "-o", binary, bench, *sources]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError(f"{design.module} compilation failed:\n{result.stdout}{result.stderr}")
    return binary


def decode(value):
    return value if any(bit in value for bit in "xz") else int(value, 16)


@contextmanager
def samples(design, binary, vectors, wave=None):
    # A new temporary directory permits concurrent runs of the same compiled design.
    with TemporaryDirectory(prefix="siliconverify-") as temp:
        directory = Path(temp)
        path = directory / "inputs.hex"
        path.write_text("".join(
            " ".join(format(vector[name], "x") for name in design.inputs) + "\n"
            for vector in vectors
        ), encoding="ascii")
        command = [tool("vvp"), "-n", binary, "+vectors=inputs.hex"]
        if wave is not None:
            wave = wave.resolve()
            wave.parent.mkdir(parents=True, exist_ok=True)
            command.append("+wave=wave.vcd")
        # Capturing the finite, clock-driven bench also bounds malformed DUT runs.
        result = subprocess.run(command, cwd=directory, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError(f"{design.module} simulation failed:\n{result.stdout}{result.stderr}")
        rows = [line.split()[1:] for line in result.stdout.splitlines()
                if line.startswith("SV_SAMPLE ")]
        if len(rows) != len(vectors):
            raise RuntimeError(f"expected {len(vectors)} sample rows, received {len(rows)}")
        decoded = []
        for index, row in enumerate(rows):
            if len(row) != len(design.outputs) + 1 or int(row[0]) != index:
                raise RuntimeError(f"invalid sample row at cycle {index}: {row}")
            decoded.append(dict(zip(design.outputs, map(decode, row[1:]), strict=True)))
        if wave is not None:
            shutil.copyfile(directory / "wave.vcd", wave)
        yield decoded

