from dataclasses import dataclass
import math


@dataclass(frozen=True)
class GCodeConfig:
    safe_z: float = 2.0
    cut_z: float = -0.1
    depth_per_pass: float = 0.1
    feed: float = 120.0
    plunge: float = 60.0
    spindle: int = 10000
    decimals: int = 4

    def __post_init__(self):
        if self.safe_z <= 0:
            raise ValueError("safe_z must be positive")
        if self.cut_z >= 0:
            raise ValueError("cut_z must be negative")
        if self.depth_per_pass <= 0:
            raise ValueError("depth_per_pass must be positive")
        if self.feed <= 0 or self.plunge <= 0:
            raise ValueError("feed and plunge must be positive")
        if self.spindle < 0:
            raise ValueError("spindle must be non-negative")
        if self.decimals < 0:
            raise ValueError("decimals must be non-negative")


def generate_gcode(paths: list[list[tuple[float, float]]], config: GCodeConfig) -> str:
    lines = ["G21", "G90", "G17", f"G0 Z{_format(config.safe_z, config.decimals)}"]
    if config.spindle > 0:
        lines.append(f"M3 S{config.spindle}")
    for depth in _depth_levels(config.cut_z, config.depth_per_pass):
        for path in paths:
            if len(path) < 2:
                continue
            start_x, start_y = path[0]
            lines.append(f"G0 Z{_format(config.safe_z, config.decimals)}")
            lines.append(f"G0 X{_format(start_x, config.decimals)} Y{_format(start_y, config.decimals)}")
            lines.append(f"G1 Z{_format(depth, config.decimals)} F{_format(config.plunge, 2)}")
            lines.append(f"G1 F{_format(config.feed, 2)}")
            for x, y in path[1:]:
                lines.append(f"G1 X{_format(x, config.decimals)} Y{_format(y, config.decimals)}")
    lines.append(f"G0 Z{_format(config.safe_z, config.decimals)}")
    if config.spindle > 0:
        lines.append("M5")
    lines.append("M2")
    return "\n".join(lines) + "\n"


def _depth_levels(cut_z: float, depth_per_pass: float) -> list[float]:
    total = abs(cut_z)
    count = max(1, int(math.ceil(total / depth_per_pass)))
    return [-min(total, depth_per_pass * index) for index in range(1, count + 1)]


def _format(value: float, decimals: int) -> str:
    rounded = round(value, decimals)
    if rounded == 0:
        rounded = 0.0
    return f"{rounded:.{decimals}f}".rstrip("0").rstrip(".")
