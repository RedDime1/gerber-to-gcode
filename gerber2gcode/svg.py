from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from shapely.geometry import GeometryCollection, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry


def write_svg(path: str | Path, copper: BaseGeometry, toolpaths: list[list[tuple[float, float]]], tool_diameter: float) -> None:
    bounds = _combined_bounds(copper, toolpaths)
    min_x, min_y, max_x, max_y = bounds
    margin = max(tool_diameter * 2, 1.0)
    width = max(max_x - min_x, 1.0) + 2 * margin
    height = max(max_y - min_y, 1.0) + 2 * margin
    view_x = min_x - margin
    view_y = -(max_y + margin)
    copper_paths = _polygon_paths(copper)
    path_elements = []
    for points in toolpaths:
        coordinate_text = " ".join(f"{x:.6f},{-y:.6f}" for x, y in points)
        path_elements.append(f'<polyline points="{escape(coordinate_text)}" fill="none" stroke="#d62728" stroke-width="{tool_diameter:.6f}" stroke-linecap="round" stroke-linejoin="round" opacity="0.75"/>')
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_x:.6f} {view_y:.6f} {width:.6f} {height:.6f}">',
        '<rect x="-100000" y="-100000" width="200000" height="200000" fill="#ffffff"/>',
    ]
    for data in copper_paths:
        svg.append(f'<path d="{data}" fill="#c58b00" fill-rule="evenodd" stroke="#6f4f00" stroke-width="0.03"/>')
    svg.extend(path_elements)
    svg.append("</svg>")
    Path(path).write_text("\n".join(svg) + "\n", encoding="utf-8")


def _polygon_paths(geometry: BaseGeometry) -> list[str]:
    polygons = []
    if isinstance(geometry, Polygon):
        polygons = [geometry]
    elif isinstance(geometry, MultiPolygon):
        polygons = list(geometry.geoms)
    elif isinstance(geometry, GeometryCollection):
        for item in geometry.geoms:
            if isinstance(item, Polygon):
                polygons.append(item)
            elif isinstance(item, MultiPolygon):
                polygons.extend(item.geoms)
    paths = []
    for polygon in polygons:
        pieces = [_ring_path(polygon.exterior.coords)]
        pieces.extend(_ring_path(ring.coords) for ring in polygon.interiors)
        paths.append(" ".join(pieces))
    return paths


def _ring_path(coords) -> str:
    points = list(coords)
    if not points:
        return ""
    commands = [f"M {points[0][0]:.6f} {-points[0][1]:.6f}"]
    commands.extend(f"L {x:.6f} {-y:.6f}" for x, y in points[1:])
    commands.append("Z")
    return " ".join(commands)


def _combined_bounds(copper: BaseGeometry, toolpaths: list[list[tuple[float, float]]]) -> tuple[float, float, float, float]:
    values = []
    if not copper.is_empty:
        values.append(copper.bounds)
    points = [point for path in toolpaths for point in path]
    if points:
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        values.append((min(xs), min(ys), max(xs), max(ys)))
    if not values:
        return 0.0, 0.0, 1.0, 1.0
    return min(item[0] for item in values), min(item[1] for item in values), max(item[2] for item in values), max(item[3] for item in values)
