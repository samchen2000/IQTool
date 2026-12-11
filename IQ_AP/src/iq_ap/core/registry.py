"""Central registries for ImageOperators and IQMetrics."""

from __future__ import annotations

from iq_ap.core.metrics import (
    ColorCheckerMetric,
    DistortionMetric,
    IQMetric,
    LaplacianSharpnessMetric,
    MTFSFRMetric,
    PSNRMetric,
    SNRMetric,
    SSIMMetric,
    UniformityMetric,
)
from iq_ap.core.operator_base import ImageOperator
from iq_ap.core.operators import (
    CCMOperator,
    DenoiseOperator,
    DistortionOperator,
    ExposureOperator,
    GammaOperator,
    HSVOperator,
    SharpenOperator,
    UniformityOperator,
    WhiteBalanceOperator,
)


class OperatorRegistry:
    """Registry mapping `op_id` -> `ImageOperator` instances."""

    def __init__(self) -> None:
        self._ops: dict[str, ImageOperator] = {}

    def register(self, op: ImageOperator) -> None:
        if not op.op_id:
            raise ValueError("Operator must define a non-empty op_id.")
        self._ops[op.op_id] = op

    def get(self, op_id: str) -> ImageOperator:
        if op_id not in self._ops:
            raise KeyError(f"Unknown operator op_id: {op_id}")
        return self._ops[op_id]

    def list_all(self) -> list[ImageOperator]:
        return list(self._ops.values())

    def op_ids(self) -> list[str]:
        return list(self._ops.keys())


class MetricRegistry:
    """Registry mapping `metric_id` -> `IQMetric` instances."""

    def __init__(self) -> None:
        self._metrics: dict[str, IQMetric] = {}

    def register(self, metric: IQMetric) -> None:
        if not metric.metric_id:
            raise ValueError("Metric must define a non-empty metric_id.")
        self._metrics[metric.metric_id] = metric

    def get(self, metric_id: str) -> IQMetric:
        if metric_id not in self._metrics:
            raise KeyError(f"Unknown metric metric_id: {metric_id}")
        return self._metrics[metric_id]

    def list_all(self) -> list[IQMetric]:
        return list(self._metrics.values())


def create_default_operator_registry() -> OperatorRegistry:
    """Create a registry populated with all built-in operators in logical ISP order."""
    reg = OperatorRegistry()
    for op in (
        ExposureOperator(),
        WhiteBalanceOperator(),
        CCMOperator(),
        GammaOperator(),
        HSVOperator(),
        UniformityOperator(),
        DistortionOperator(),
        DenoiseOperator(),
        SharpenOperator(),
    ):
        reg.register(op)
    return reg


def create_default_metric_registry() -> MetricRegistry:
    """Create a registry populated with all built-in IQ metrics."""
    reg = MetricRegistry()
    for metric in (
        PSNRMetric(),
        SSIMMetric(),
        LaplacianSharpnessMetric(),
        ColorCheckerMetric(),
        MTFSFRMetric(),
        UniformityMetric(),
        SNRMetric(),
        DistortionMetric(),
    ):
        reg.register(metric)
    return reg
