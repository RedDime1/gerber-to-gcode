from dataclasses import dataclass, field
from typing import Literal

from shapely.geometry.base import BaseGeometry


@dataclass(frozen=True)
class CoordinateFormat:
    zero_suppression: Literal["L", "T"] = "L"
    notation: Literal["A", "I"] = "A"
    x_integer: int = 2
    x_decimal: int = 4
    y_integer: int = 2
    y_decimal: int = 4


@dataclass(frozen=True)
class Aperture:
    code: int
    shape: Literal["C", "R", "O", "P"]
    params: tuple[float, ...]


@dataclass
class GerberDocument:
    geometry: BaseGeometry
    apertures: dict[int, Aperture] = field(default_factory=dict)
    units: Literal["MM", "IN"] = "MM"
    source_name: str = ""
