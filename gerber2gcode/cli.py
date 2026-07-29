from __future__ import annotations

import argparse
from pathlib import Path
import sys

from shapely import affinity

from .gcode import GCodeConfig, generate_gcode
from .parser import GerberParser
from .svg import write_svg
from .toolpath import IsolationConfig, build_isolation_toolpaths


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gerber2gcode")
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--svg", type=Path)
    parser.add_argument("--tool-diameter", type=float, default=0.2)
    parser.add_argument("--isolation", type=float, default=0.1)
    parser.add_argument("--passes", type=int, default=1)
    parser.add_argument("--stepover", type=float, default=0.15)
    parser.add_argument("--simplify", type=float, default=0.0)
    parser.add_argument("--safe-z", type=float, default=2.0)
    parser.add_argument("--cut-z", type=float, default=-0.1)
    parser.add_argument("--depth-per-pass", type=float, default=0.1)
    parser.add_argument("--feed", type=float, default=120.0)
    parser.add_argument("--plunge", type=float, default=60.0)
    parser.add_argument("--spindle", type=int, default=10000)
    parser.add_argument("--arc-tolerance", type=float, default=0.01)
    parser.add_argument("--zero-origin", action="store_true")
    parser.add_argument("--origin-margin", type=float, default=1.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        document = GerberParser(args.arc_tolerance).parse_file(args.input)
        geometry = document.geometry
        if args.zero_origin and not geometry.is_empty:
            min_x, min_y, _, _ = geometry.bounds
            geometry = affinity.translate(geometry, xoff=args.origin_margin - min_x, yoff=args.origin_margin - min_y)
        isolation = IsolationConfig(args.tool_diameter, args.isolation, args.passes, args.stepover, args.simplify)
        toolpaths = build_isolation_toolpaths(geometry, isolation)
        gcode_config = GCodeConfig(args.safe_z, args.cut_z, args.depth_per_pass, args.feed, args.plunge, args.spindle)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(generate_gcode(toolpaths, gcode_config), encoding="ascii")
        if args.svg:
            args.svg.parent.mkdir(parents=True, exist_ok=True)
            write_svg(args.svg, geometry, toolpaths, args.tool_diameter)
        if geometry.is_empty:
            print("Gerber image is empty", file=sys.stderr)
            return 2
        if not toolpaths:
            print("No toolpaths generated", file=sys.stderr)
            return 3
        min_x, min_y, max_x, max_y = geometry.bounds
        print(f"Input: {args.input}")
        print(f"Output: {args.output}")
        print(f"Bounds: {min_x:.3f}, {min_y:.3f} to {max_x:.3f}, {max_y:.3f} mm")
        print(f"Toolpaths: {len(toolpaths)}")
        if args.svg:
            print(f"Preview: {args.svg}")
        return 0
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
