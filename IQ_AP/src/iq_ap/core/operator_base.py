"""Base interfaces for ImageOperator and ParamSpec."""

from __future__ import annotations

from abc import ABC, abstractmethod
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal

from iq_ap.core.image_buffer import ImageBuffer

ParamType = Literal["float", "int", "bool", "choice", "matrix3x3"]


@dataclass(frozen=True)
class ParamSpec:
    """Declarative parameter metadata used for validation, presets, and dynamic UI generation."""

    name: str
    label: str
    param_type: ParamType
    default: Any
    min_val: float | None = None
    max_val: float | None = None
    step: float | None = None
    choices: tuple[str, ...] | None = None
    description: str = ""


class ImageOperator(ABC):
    """Abstract base class for all image adjustment operators."""

    op_id: str = ""
    display_name: str = ""
    category: str = "General"
    supports_linear_rgb: bool = False

    @abstractmethod
    def param_specs(self) -> list[ParamSpec]:
        """Return parameter specifications for this operator."""

    def default_params(self) -> dict[str, Any]:
        """Return a fresh copy of default parameters."""
        return {spec.name: deepcopy(spec.default) for spec in self.param_specs()}

    def sanitize_params(self, params: dict[str, Any] | None) -> dict[str, Any]:
        """Merge provided params with defaults and clamp numeric values to valid ranges."""
        merged = self.default_params()
        if not params:
            return merged

        specs_by_name = {spec.name: spec for spec in self.param_specs()}
        for key, value in params.items():
            if key not in specs_by_name:
                continue
            spec = specs_by_name[key]
            if spec.param_type == "float":
                v = float(value)
                if spec.min_val is not None:
                    v = max(spec.min_val, v)
                if spec.max_val is not None:
                    v = min(spec.max_val, v)
                merged[key] = v
            elif spec.param_type == "int":
                v_int = int(round(float(value)))
                if spec.min_val is not None:
                    v_int = max(int(spec.min_val), v_int)
                if spec.max_val is not None:
                    v_int = min(int(spec.max_val), v_int)
                merged[key] = v_int
            elif spec.param_type == "bool":
                merged[key] = bool(value)
            elif spec.param_type == "choice":
                s = str(value)
                if spec.choices and s in spec.choices:
                    merged[key] = s
            elif spec.param_type == "matrix3x3":
                if isinstance(value, (list, tuple)) and len(value) == 3:
                    merged[key] = [[float(c) for c in row] for row in value]
        return merged

    @abstractmethod
    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        """Apply the operator to `image` and return a new ImageBuffer without mutating input."""
