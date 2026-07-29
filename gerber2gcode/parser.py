from __future__ import annotations

import math
import re
from pathlib import Path

from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

from .geometry import aperture_flash, circular_stroke, clean_geometry
from .model import Aperture, CoordinateFormat, GerberDocument


class GerberParser:
    def __init__(self, arc_tolerance: float = 0.01):
        if arc_tolerance <= 0:
            raise ValueError("arc_tolerance must be positive")
        self.arc_tolerance = arc_tolerance
        self.reset()

    def reset(self) -> None:
        self.format = CoordinateFormat()
        self.units = "MM"
        self.apertures: dict[int, Aperture] = {}
        self.current_aperture: int | None = None
        self.current_x = 0.0
        self.current_y = 0.0
        self.interpolation = "LINEAR"
        self.quadrant_mode = "MULTI"
        self.operation = 2
        self.polarity = "D"
        self.region_mode = False
        self.region_contours: list[list[tuple[float, float]]] = []
        self.region_current: list[tuple[float, float]] = []
        self.geometry: BaseGeometry = Polygon()
        self.stopped = False

    def parse_file(self, path: str | Path) -> GerberDocument:
        file_path = Path(path)
        return self.parse_text(file_path.read_text(encoding="ascii", errors="strict"), file_path.name)

    def parse_text(self, text: str, source_name: str = "") -> GerberDocument:
        self.reset()
        for extended, token in self._tokenize(text):
            if self.stopped:
                break
            if extended:
                self._process_extended(token)
            else:
                self._process_standard(token)
        if self.region_mode:
            raise ValueError("Unclosed region at end of file")
        return GerberDocument(clean_geometry(self.geometry), dict(self.apertures), self.units, source_name)

    def _tokenize(self, text: str):
        compact = re.sub(r"\s+", "", text)
        index = 0
        length = len(compact)
        while index < length:
            if compact[index] == "%":
                end = compact.find("%", index + 1)
                if end < 0:
                    raise ValueError("Unclosed extended command")
                payload = compact[index + 1:end]
                for token in payload.split("*"):
                    if token:
                        yield True, token
                index = end + 1
            else:
                end = compact.find("*", index)
                if end < 0:
                    tail = compact[index:]
                    if tail:
                        yield False, tail
                    break
                token = compact[index:end]
                if token:
                    yield False, token
                index = end + 1

    def _process_extended(self, token: str) -> None:
        if token.startswith("FS"):
            match = re.fullmatch(r"FS([LT])([AI])X(\d)(\d)Y(\d)(\d)", token)
            if not match:
                raise ValueError(f"Unsupported format statement: {token}")
            self.format = CoordinateFormat(
                match.group(1),
                match.group(2),
                int(match.group(3)),
                int(match.group(4)),
                int(match.group(5)),
                int(match.group(6)),
            )
            if self.format.notation != "A":
                raise ValueError("Incremental coordinate notation is not supported")
            return
        if token.startswith("MO"):
            unit = token[2:]
            if unit not in {"MM", "IN"}:
                raise ValueError(f"Unsupported unit statement: {token}")
            self.units = unit
            return
        if token.startswith("ADD"):
            self._parse_aperture(token)
            return
        if token in {"LPD", "LPC"}:
            self.polarity = token[-1]
            return
        if token.startswith(("TF", "TA", "TO", "TD")):
            return
        if token.startswith("AM"):
            raise ValueError("Aperture macros are not supported")
        if token.startswith("SR"):
            if token != "SR":
                raise ValueError("Step and repeat is not supported")
            return
        if token.startswith("AB"):
            raise ValueError("Aperture blocks are not supported")
        raise ValueError(f"Unsupported extended command: {token}")

    def _parse_aperture(self, token: str) -> None:
        match = re.fullmatch(r"ADD(\d+)([CROP]),(.+)", token)
        if not match:
            raise ValueError(f"Unsupported aperture definition: {token}")
        code = int(match.group(1))
        shape = match.group(2)
        raw_params = match.group(3).replace("X", ",").split(",")
        try:
            params = tuple(self._unit_value(float(value)) for value in raw_params if value != "")
        except ValueError as error:
            raise ValueError(f"Invalid aperture definition: {token}") from error
        if shape == "P" and len(params) >= 2:
            values = list(params)
            values[1] = float(raw_params[1])
            if len(values) >= 3:
                values[2] = float(raw_params[2])
            params = tuple(values)
        required = {"C": 1, "R": 2, "O": 2, "P": 2}[shape]
        if len(params) < required:
            raise ValueError(f"Not enough aperture parameters: {token}")
        self.apertures[code] = Aperture(code, shape, params)

    def _process_standard(self, token: str) -> None:
        if token.startswith("G04"):
            return
        if token in {"M02", "M00"}:
            self.stopped = True
            return
        for code in re.findall(r"G(\d+)", token):
            value = int(code)
            if value == 1:
                self.interpolation = "LINEAR"
            elif value == 2:
                self.interpolation = "CW"
            elif value == 3:
                self.interpolation = "CCW"
            elif value == 36:
                self._start_region()
            elif value == 37:
                self._end_region()
            elif value == 74:
                self.quadrant_mode = "SINGLE"
            elif value == 75:
                self.quadrant_mode = "MULTI"
            elif value in {54, 70, 71, 90}:
                if value == 70:
                    self.units = "IN"
                if value == 71:
                    self.units = "MM"
            else:
                raise ValueError(f"Unsupported G-code G{value:02d} in Gerber input")
        d_codes = [int(value) for value in re.findall(r"D(\d+)", token)]
        operation = None
        for value in d_codes:
            if value >= 10:
                self.current_aperture = value
            elif value in {1, 2, 3}:
                operation = value
        if operation is not None:
            self.operation = operation
        coordinate_fields = {name: value for name, value in re.findall(r"([XYIJ])([+-]?[0-9.]+)", token)}
        if not coordinate_fields:
            return
        x = self.current_x if "X" not in coordinate_fields else self._decode_coordinate(coordinate_fields["X"], "X")
        y = self.current_y if "Y" not in coordinate_fields else self._decode_coordinate(coordinate_fields["Y"], "Y")
        i = 0.0 if "I" not in coordinate_fields else self._decode_coordinate(coordinate_fields["I"], "X")
        j = 0.0 if "J" not in coordinate_fields else self._decode_coordinate(coordinate_fields["J"], "Y")
        self._execute_operation(x, y, i, j)

    def _decode_coordinate(self, raw: str, axis: str) -> float:
        if "." in raw:
            return self._unit_value(float(raw))
        sign = -1 if raw.startswith("-") else 1
        digits = raw.lstrip("+-")
        integer_digits = self.format.x_integer if axis == "X" else self.format.y_integer
        decimal_digits = self.format.x_decimal if axis == "X" else self.format.y_decimal
        total = integer_digits + decimal_digits
        if len(digits) > total:
            raise ValueError(f"Coordinate {raw} exceeds configured format")
        if self.format.zero_suppression == "L":
            digits = digits.rjust(total, "0")
        else:
            digits = digits.ljust(total, "0")
        value = sign * int(digits) / (10 ** decimal_digits)
        return self._unit_value(value)

    def _unit_value(self, value: float) -> float:
        return value * 25.4 if self.units == "IN" else value

    def _execute_operation(self, x: float, y: float, i: float, j: float) -> None:
        start = (self.current_x, self.current_y)
        end = (x, y)
        if self.operation == 2:
            if self.region_mode:
                self._finish_region_contour()
                self.region_current = [end]
            self.current_x, self.current_y = end
            return
        if self.operation == 3:
            if self.region_mode:
                raise ValueError("Flash operation inside region is not supported")
            aperture = self._selected_aperture()
            self._apply_geometry(aperture_flash(aperture, x, y))
            self.current_x, self.current_y = end
            return
        points = [start, end] if self.interpolation == "LINEAR" else self._arc_points(start, end, i, j)
        if self.region_mode:
            if not self.region_current:
                self.region_current = [start]
            if self.region_current[-1] != start:
                self.region_current.append(start)
            self.region_current.extend(points[1:])
        else:
            aperture = self._selected_aperture()
            self._apply_geometry(circular_stroke(aperture, points))
        self.current_x, self.current_y = end

    def _selected_aperture(self) -> Aperture:
        if self.current_aperture is None:
            raise ValueError("No aperture selected")
        if self.current_aperture not in self.apertures:
            raise ValueError(f"Undefined aperture D{self.current_aperture}")
        return self.apertures[self.current_aperture]

    def _arc_points(self, start: tuple[float, float], end: tuple[float, float], i: float, j: float) -> list[tuple[float, float]]:
        if self.quadrant_mode != "MULTI":
            raise ValueError("Single-quadrant arcs are not supported")
        center = (start[0] + i, start[1] + j)
        radius = math.hypot(start[0] - center[0], start[1] - center[1])
        if radius <= 0:
            raise ValueError("Arc radius must be positive")
        end_radius = math.hypot(end[0] - center[0], end[1] - center[1])
        if not math.isclose(radius, end_radius, rel_tol=1e-5, abs_tol=max(self.arc_tolerance, 1e-6)):
            raise ValueError("Arc start and end radii do not match")
        start_angle = math.atan2(start[1] - center[1], start[0] - center[0])
        end_angle = math.atan2(end[1] - center[1], end[0] - center[0])
        if self.interpolation == "CCW":
            sweep = (end_angle - start_angle) % (2 * math.pi)
        else:
            sweep = -((start_angle - end_angle) % (2 * math.pi))
        if math.isclose(sweep, 0.0, abs_tol=1e-12):
            sweep = 2 * math.pi if self.interpolation == "CCW" else -2 * math.pi
        ratio = max(-1.0, min(1.0, 1 - self.arc_tolerance / radius))
        max_step = 2 * math.acos(ratio)
        if not math.isfinite(max_step) or max_step <= 0:
            max_step = math.radians(5)
        segments = max(8, int(math.ceil(abs(sweep) / max_step)))
        points = []
        for index in range(segments + 1):
            angle = start_angle + sweep * index / segments
            points.append((center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle)))
        points[0] = start
        points[-1] = end
        return points

    def _start_region(self) -> None:
        if self.region_mode:
            raise ValueError("Nested regions are not supported")
        self.region_mode = True
        self.region_contours = []
        self.region_current = [(self.current_x, self.current_y)]

    def _finish_region_contour(self) -> None:
        if len(self.region_current) >= 3:
            if self.region_current[0] != self.region_current[-1]:
                self.region_current.append(self.region_current[0])
            self.region_contours.append(self.region_current)
        self.region_current = []

    def _end_region(self) -> None:
        if not self.region_mode:
            raise ValueError("Region end without region start")
        self._finish_region_contour()
        region: BaseGeometry = Polygon()
        for contour in self.region_contours:
            polygon = clean_geometry(Polygon(contour))
            region = polygon if region.is_empty else region.symmetric_difference(polygon)
        self._apply_geometry(region)
        self.region_mode = False
        self.region_contours = []
        self.region_current = []

    def _apply_geometry(self, geometry: BaseGeometry) -> None:
        if geometry.is_empty:
            return
        if self.polarity == "D":
            self.geometry = clean_geometry(self.geometry.union(geometry))
        else:
            self.geometry = clean_geometry(self.geometry.difference(geometry))
