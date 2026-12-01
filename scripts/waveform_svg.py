"""Render the top-level scalar controls of the published pipeline VCD pair."""
import argparse
from pathlib import Path


SIGNALS = ("clk", "rst", "in_valid", "out_ready", "out_valid", "in_ready")


def parse(path):
    ports = {}
    changes = {name: [] for name in SIGNALS}
    depth = time = 0
    for line in path.read_text(encoding="ascii").splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "$scope":
            depth += 1
        elif words[0] == "$upscope":
            depth -= 1
        elif words[0] == "$var" and depth == 1 and words[4] in changes:
            ports[words[3]] = words[4]
        elif line.startswith("#"):
            time = int(line[1:]) // 1000
        elif line[0] in "01xz" and line[1:] in ports:
            changes[ports[line[1:]]].append((time, line[0]))
    if any(not values for values in changes.values()):
        raise ValueError(f"{path} does not contain all top-level scalar controls")
    return changes


def render(baseline, mutant, end=40, failure=34):
    x_offset, scale = 190, 19
    width = x_offset + end * scale + 35
    colors = {"baseline": "#0f766e", "mutant": "#b91c1c"}
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="366" '
        f'viewBox="0 0 {width} 366" role="img" aria-labelledby="title">',
        '<title id="title">Pipeline backpressure waveform from Icarus VCD</title>',
        '<rect width="100%" height="100%" rx="12" fill="#f8fafc"/>',
        '<g font-family="monospace" fill="#172554" font-size="14">',
        '<text x="22" y="34" font-size="20" font-weight="bold">Pipeline backpressure failure</text>',
        '<text x="22" y="58">Baseline and mutant receive identical minimized input vectors</text>',
    ]
    for tick in range(0, end + 1, 5):
        x = x_offset + tick * scale
        lines.extend((f'<path d="M{x} 88 V333" stroke="#cbd5e1"/>',
                      f'<text x="{x}" y="84" text-anchor="middle">{tick}</text>'))
    lines.append(f'<text x="{width - 27}" y="84">ns</text>')
    traces = [(name, baseline[name], colors["baseline"]) for name in SIGNALS]
    traces.append(("in_ready mutant", mutant["in_ready"], colors["mutant"]))
    for row, (name, values, color) in enumerate(traces):
        y = 111 + row * 33
        lines.append(f'<text x="22" y="{y + 4}">{name}</text>')
        time, first = values[0]
        levels = {"0": y + 8, "1": y - 8, "x": y, "z": y}
        path = f"M{x_offset + time * scale} {levels[first]}"
        for time, value in values[1:]:
            if time <= end:
                path += f" H{x_offset + time * scale} V{levels[value]}"
        path += f" H{x_offset + end * scale}"
        lines.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2"/>')
    x = x_offset + failure * scale
    lines.extend([f'<path d="M{x} 88 V333" stroke="#b91c1c" stroke-dasharray="5 4"/>',
                  f'<text x="{x - 8}" y="352" text-anchor="end" fill="#b91c1c">'
                  f'First mismatch at {failure} ns</text>', '</g></svg>'])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("mutant", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.write_text(render(parse(args.baseline), parse(args.mutant)), encoding="utf-8")


if __name__ == "__main__":
    main()

