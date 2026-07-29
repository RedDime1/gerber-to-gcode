import math
from collections.abc import Iterable

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .model import Aperture


def clean_geometry(geometry: BaseGeometry) -> BaseGeometry:
    if geometry.is_empty:
        return geometry
    if geometry.is_valid:
        return geometry
    return geometry.buffer(0)


def aperture_flash(aperture: Aperture, x: float, y: float) -> BaseGeometry:
    params = aperture.params
    if aperture.shape == "C":
        geometry = Point(x, y).buffer(params[0] / 2)
        hole_index = 1
    elif aperture.shape == "R":
        width, height = params[:2]
        geometry = box(x - width / 2, y - height / 2, x + width / 2, y + height / 2)
        hole_index = 2
    elif aperture.shape == "O":
        width, height = params[:2]
        if width >= height:
            half = (width - height) / 2
            geometry = LineString([(x - half, y), (x + half, y)]).buffer(height / 2)
        else:
            half = (height - width) / 2
            geometry = LineString([(x, y - half), (x, y + half)]).buffer(width / 2)
        hole_index = 2
    else:
        diameter = params[0]
        vertices = int(round(params[1]))
        rotation = params[2] if len(params) > 2 else 0.0
        points = []
        radius = diameter / 2
        for index in range(vertices):
            angle = math.radians(rotation + 360 * index / vertices)
            points.append((x + radius * math.cos(angle), y + radius * math.sin(angle)))
        geometry = Polygon(points)
        hole_index = 3
    if len(params) > hole_index and params[hole_index] > 0:
        geometry = geometry.difference(Point(x, y).buffer(params[hole_index] / 2))
    return clean_geometry(geometry)


def circular_stroke(aperture: Aperture, points: Iterable[tuple[float, float]]) -> BaseGeometry:
    if aperture.shape != "C":
        raise ValueError(f"Drawing with aperture D{aperture.code} is supported only for circular apertures")
    path = list(points)
    if len(path) < 2:
        return Point(path[0]).buffer(aperture.params[0] / 2) if path else Polygon()
    return clean_geometry(LineString(path).buffer(aperture.params[0] / 2, cap_style=1, join_style=1))


def translate_to_origin(geometry: BaseGeometry, margin: float = 0.0) -> tuple[BaseGeometry, float, float]:
    if geometry.is_empty:
        return geometry, 0.0, 0.0
    min_x, min_y, _, _ = geometry.bounds
    x_offset = margin - min_x
    y_offset = margin - min_y
    return affinity.translate(geometry, xoff=x_offset, yoff=y_offset), x_offset, y_offset


def merge_geometries(geometries: Iterable[BaseGeometry]) -> BaseGeometry:
    items = [geometry for geometry in geometries if not geometry.is_empty]
    if not items:
        return Polygon()
    return clean_geometry(unary_union(items))
