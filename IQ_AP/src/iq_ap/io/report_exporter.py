"""Export IQ metric results to JSON or CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from iq_ap.core.metrics.base import MetricResult


def export_metrics_json(results: dict[str, MetricResult], path: str | Path) -> Path:
    """Export all MetricResults (summaries, tables, curves, metadata) to JSON."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {}
    for key, res in results.items():
        payload[key] = {
            "metric_id": res.metric_id,
            "display_name": res.display_name,
            "summary": res.summary,
            "tables": res.tables,
            "curves": {cname: {"x": xs, "y": ys} for cname, (xs, ys) in res.curves.items()},
            "metadata": res.metadata,
        }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def export_metrics_csv(results: dict[str, MetricResult], path: str | Path) -> Path:
    """Export MetricResult summaries and detailed tables to a flat UTF-8 BOM CSV (Excel-friendly)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    with target.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Section", "Metric", "Key", "Value"])
        for res in results.values():
            for k, v in res.summary.items():
                writer.writerow(["Summary", res.metric_id, k, v])

        for res in results.values():
            for table_name, rows in res.tables.items():
                if not rows:
                    continue
                writer.writerow([])
                writer.writerow([f"Table:{res.metric_id}.{table_name}"])
                headers = list(rows[0].keys())
                writer.writerow(headers)
                for row in rows:
                    writer.writerow([row.get(h, "") for h in headers])

    return target
