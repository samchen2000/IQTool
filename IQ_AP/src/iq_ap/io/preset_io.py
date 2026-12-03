"""Pydantic-validated JSON / YAML Preset serialization for PipelineConfig."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from iq_ap.core.pipeline import PipelineConfig, PipelineStep


class PresetStepSchema(BaseModel):
    op_id: str
    enabled: bool = True
    params: dict[str, Any] = Field(default_factory=dict)


class PresetSchema(BaseModel):
    schema_version: str = "1.0"
    name: str = "Default"
    description: str = ""
    linear_color_ops: bool = True
    steps: list[PresetStepSchema] = Field(default_factory=list)


def config_to_schema(config: PipelineConfig) -> PresetSchema:
    return PresetSchema(
        schema_version=config.schema_version,
        name=config.name,
        description=config.description,
        linear_color_ops=config.linear_color_ops,
        steps=[
            PresetStepSchema(op_id=s.op_id, enabled=s.enabled, params=dict(s.params))
            for s in config.steps
        ],
    )


def schema_to_config(schema: PresetSchema) -> PipelineConfig:
    return PipelineConfig(
        schema_version=schema.schema_version,
        name=schema.name,
        description=schema.description,
        linear_color_ops=schema.linear_color_ops,
        steps=[
            PipelineStep(op_id=s.op_id, enabled=s.enabled, params=dict(s.params))
            for s in schema.steps
        ],
    )


def save_preset(config: PipelineConfig, path: str | Path) -> Path:
    """Save a PipelineConfig to JSON or YAML (auto-selected by file extension)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = config_to_schema(config).model_dump()

    ext = target.suffix.lower()
    if ext in (".yaml", ".yml"):
        text = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
    else:
        text = json.dumps(payload, ensure_ascii=False, indent=2)
    target.write_text(text, encoding="utf-8")
    return target


def load_preset(path: str | Path) -> PipelineConfig:
    """Load and validate a PipelineConfig from JSON or YAML."""
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(f"Preset file not found: {src}")

    raw_text = src.read_text(encoding="utf-8")
    ext = src.suffix.lower()
    if ext in (".yaml", ".yml"):
        data = yaml.safe_load(raw_text)
    else:
        data = json.loads(raw_text)

    schema = PresetSchema.model_validate(data)
    return schema_to_config(schema)
