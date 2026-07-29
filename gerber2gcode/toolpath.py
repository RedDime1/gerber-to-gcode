from dataclasses import dataclass
import math

from shapely.geometry import GeometryCollection, LineString, LinearRing, MultiLineString, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry


@dataclass(frozen=True)
class IsolationConfig:
    tool_diameter: float = 0.2
    isolation: float = 0.1
    passes: int = 1
    stepover: float = 0.15
    simplify: float = 0.0

    def __post_init__(self):
        if self.tool_diameter <= 0:
            raise ValueError("tool_diameter must be positive")
        if self.isolation < 0:
            raise ValueError("isolation must be non-negative")
        if self.passes < 1:
            raise ValueError("passes must be at least 1")
        if self.stepover <= 0:
            raise ValueError("stepover must be positive")
        if self.simplify < 0:
            raise ValueError("simplify must be non-negative")


def build_isolation_toolpaths(geometry: BaseGeometry, config: IsolationConfig) -> list[list[tuple[float, float]]]:
    if geometry.is_empty:
        return []
    paths: list[list[tuple[float, float]]] = []
    base_distance = config.tool_diameter / 2 + config.isolation
    for pass_index in range(config.passes):
        distance = base_distance + pass_index * config.stepover
        contour_geometry = geometry.buffer(distance, join_style=2).boundary
        for line in _extract_lines(contour_geometry):
            if config.simplify > 0:
                line = line.simplify(config.simplify, preserve_topology=False)
            coordinates = [(float(x), float(y)) for x, y in line.coords]
            if len(coordinates) >= 2:
                paths.append(coordinates)
    return order_paths(paths)


def _extract_lines(geometry: BaseGeometry) -> list[LineString]:
    if geometry.is_empty:
        return []
    if isinstance(geometry, LineString):
        return [geometry]
    if isinstance(geometry, LinearRing):
        return [LineString(geometry.coords)]
    if isinstance(geometry, MultiLineString):
        return list(geometry.geoms)
    if isinstance(geometry, Polygon):
        lines = [LineString(geometry.exterior.coords)]
        lines.extend(LineString(ring.coords) for ring in geometry.interiors)
        return lines
    if isinstance(geometry, MultiPolygon):
        lines = []
        for polygon in geometry.geoms:
            lines.extend(_extract_lines(polygon))
        return lines
    if isinstance(geometry, GeometryCollection):
        lines = []
        for item in geometry.geoms:
            lines.extend(_extract_lines(item))
        return lines
    return []


def order_paths(paths: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    remaining = [list(path) for path in paths]
    ordered: list[list[tuple[float, float]]] = []
    current = (0.0, 0.0)
    while remaining:
        best_index = 0
        best_path = remaining[0]
        best_distance = math.inf
        for index, path in enumerate(remaining):
            candidate = _orient_path(path, current)
            distance = _distance(current, candidate[0])
            if distance < best_distance:
                best_index = index
                best_path = candidate
                best_distance = distance
        remaining.pop(best_index)
        ordered.append(best_path)
        current = best_path[-1]
    return ordered


def _orient_path(path: list[tuple[float, float]], current: tuple[float, float]) -> list[tuple[float, float]]:
    if len(path) < 2:
        return path
    closed = _distance(path[0], path[-1]) < 1e-9
    if not closed:
        return path if _distance(current, path[0]) <= _distance(current, path[-1]) else list(reversed(path))
    ring = path[:-1]
    if not ring:
        return path
    index = min(range(len(ring)), key=lambda item: _distance(current, ring[item]))
    rotated = ring[index:] + ring[:index]
    rotated.append(rotated[0])
    return rotated


def _distance(first: tuple[float, float], second: tuple[float, float]) -> float:
    return math.hypot(first[0] - second[0], first[1] - second[1])
