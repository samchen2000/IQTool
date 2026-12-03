"""Processing pipeline engine with contiguous Linear RGB block management and node-level caching."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from iq_ap.core.color_space import ensure_transfer
from iq_ap.core.image_buffer import ImageBuffer, TransferFunction
from iq_ap.core.registry import OperatorRegistry, create_default_operator_registry


@dataclass
class PipelineStep:
    """Single step configuration inside a ProcessingPipeline."""

    op_id: str
    enabled: bool = True
    params: dict[str, Any] = field(default_factory=dict)

    def clone(self) -> PipelineStep:
        return PipelineStep(
            op_id=self.op_id,
            enabled=self.enabled,
            params=deepcopy(self.params),
        )


@dataclass
class PipelineConfig:
    """Complete serializable pipeline configuration."""

    steps: list[PipelineStep] = field(default_factory=list)
    linear_color_ops: bool = True
    name: str = "Default"
    description: str = ""
    schema_version: str = "1.0"

    def clone(self) -> PipelineConfig:
        return PipelineConfig(
            steps=[s.clone() for s in self.steps],
            linear_color_ops=self.linear_color_ops,
            name=self.name,
            description=self.description,
            schema_version=self.schema_version,
        )

    @classmethod
    def default(cls, registry: OperatorRegistry | None = None) -> PipelineConfig:
        """Build a default pipeline containing all registered operators with default params."""
        reg = registry or create_default_operator_registry()
        steps = [
            PipelineStep(op_id=op.op_id, enabled=True, params=op.default_params())
            for op in reg.list_all()
        ]
        return cls(steps=steps, linear_color_ops=True, name="Default")


def _hash_step(step: PipelineStep) -> str:
    payload = json.dumps(
        {"op_id": step.op_id, "enabled": step.enabled, "params": step.params},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class ProcessingPipeline:
    """Executes an ordered PipelineConfig on an ImageBuffer with intermediate node caching.

    Linear RGB block rule:
    - When `config.linear_color_ops` is True, any enabled operator with
      `op.supports_linear_rgb == True` (Exposure, White Balance, CCM) runs in `"LINEAR"` space.
    - Contiguous linear steps stay in `"LINEAR"` without redundant round-trip conversions.
    - The pipeline always converts back to `"sRGB"` before sRGB operators and before returning.
    """

    def __init__(self, registry: OperatorRegistry | None = None) -> None:
        self.registry = registry or create_default_operator_registry()
        self._cache: dict[str, ImageBuffer] = {}
        self.last_cache_hits: int = 0
        self.last_transfer_conversions: int = 0

    def clear_cache(self) -> None:
        self._cache.clear()

    def run(
        self,
        image: ImageBuffer,
        config: PipelineConfig,
        *,
        image_token: str | None = None,
        use_cache: bool = True,
    ) -> ImageBuffer:
        """Execute `config` on `image` and return a new sRGB ImageBuffer."""
        self.last_cache_hits = 0
        self.last_transfer_conversions = 0

        if image_token is None:
            image_token = f"{id(image.data)}:{image.shape}:{image.transfer}"

        current = image
        prefix_hash = hashlib.sha256(
            f"{image_token}|linear={int(config.linear_color_ops)}".encode()
        ).hexdigest()[:16]

        for step in config.steps:
            step_sig = _hash_step(step)
            prefix_hash = hashlib.sha256(f"{prefix_hash}|{step_sig}".encode()).hexdigest()[:16]

            if use_cache and prefix_hash in self._cache:
                current = self._cache[prefix_hash]
                self.last_cache_hits += 1
                continue

            if not step.enabled:
                if use_cache:
                    self._cache[prefix_hash] = current
                continue

            op = self.registry.get(step.op_id)
            desired_transfer: TransferFunction = (
                "LINEAR" if (config.linear_color_ops and op.supports_linear_rgb) else "sRGB"
            )
            if current.transfer != desired_transfer:
                current = ensure_transfer(current, desired_transfer)
                self.last_transfer_conversions += 1

            current = op.apply(current, step.params)
            if use_cache:
                self._cache[prefix_hash] = current

        if current.transfer != "sRGB":
            current = ensure_transfer(current, "sRGB")
            self.last_transfer_conversions += 1

        # Return a defensive clone so callers cannot accidentally mutate cached buffers
        return current.clone()
