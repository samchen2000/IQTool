"""Base interfaces for IQ metrics and structured MetricResult."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from iq_ap.core.image_buffer import ImageBuffer


@dataclass
class MetricResult:
    """Structured output returned by all IQ metrics for UI tables, curves, overlays, and export."""

    metric_id: str
    display_name: str
    summary: dict[str, float] = field(default_factory=dict)
    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    curves: dict[str, tuple[list[float], list[float]]] = field(default_factory=dict)
    overlays: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class IQMetric(ABC):
    """Abstract base class for all Image Quality metrics."""

    metric_id: str = ""
    display_name: str = ""
    requires_reference: bool = False

    @abstractmethod
    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        """Compute the metric and return a MetricResult without mutating inputs."""
