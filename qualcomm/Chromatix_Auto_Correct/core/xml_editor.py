"""Chromatix 7 XML parameter editor with lxml preservation, guardrails, and backups."""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from lxml import etree

from core.config_loader import LimitsConfig, ModuleLimitProfile, ParamLimit

logger = logging.getLogger("iq_cli.xml_editor")


class XMLEditorError(RuntimeError):
    """Base exception for Chromatix XML inspection, editing, or rollback failures."""


class LimitsGuardError(XMLEditorError):
    """Raised when a requested parameter value violates `profiles/limits.yaml` boundaries."""


@dataclass(frozen=True)
class XMLModifyResult:
    """Structured summary of a completed XML parameter update."""

    module: str
    xml_path: Path
    trigger_range: str
    param_name: str
    old_value: float
    new_value: float
    backup_path: Path
    updated_nodes: int


def parse_trigger_range(range_text: str) -> tuple[float, float]:
    """Parse a trigger interval string such as `'800-1600'` or `'100:400'` into `(start, end)`."""
    cleaned = range_text.strip()
    sep = "-" if "-" in cleaned else (":" if ":" in cleaned else None)
    if sep is None:
        val = float(cleaned)
        return val, val
    parts = [p.strip() for p in cleaned.split(sep, 1)]
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise XMLEditorError(f"無效的 Trigger 區間格式：'{range_text}'（範例：'800-1600'）")
    start, end = float(parts[0]), float(parts[1])
    if start > end:
        raise XMLEditorError(f"Trigger 起始值 ({start}) 不可大於結束值 ({end})。")
    return start, end


class ChromatixXMLEditor:
    """Safely inspects, modifies, backs up, and rolls back Chromatix 7 XML tuning files.

    Uses `lxml.etree` with `remove_blank_text=False` and `strip_cdata=False` to preserve
    original indentation, comments, and XML schema structure.
    """

    def __init__(
        self,
        project_dir: str | Path,
        backup_dir: str | Path,
        limits: LimitsConfig,
    ) -> None:
        self.project_dir = Path(project_dir).resolve()
        self.backup_dir = Path(backup_dir).resolve()
        self.limits = limits

    def _get_module_profile(self, module: str) -> ModuleLimitProfile:
        if module not in self.limits.modules:
            supported = ", ".join(sorted(self.limits.modules.keys()))
            raise XMLEditorError(
                f"未在 limits.yaml 中定義模組 '{module}'。支援模組：{supported}"
            )
        return self.limits.modules[module]

    def _get_param_limit(self, profile: ModuleLimitProfile, param_name: str) -> ParamLimit:
        if param_name not in profile.params:
            supported = ", ".join(sorted(profile.params.keys()))
            raise XMLEditorError(
                f"模組 '{profile.module_id}' 未定義參數 '{param_name}'。支援參數：{supported}"
            )
        return profile.params[param_name]

    def validate_param_value(
        self, module: str, param_name: str, value: float
    ) -> tuple[ModuleLimitProfile, ParamLimit, float | int]:
        """Validate `value` against `profiles/limits.yaml` safety bounds."""
        profile = self._get_module_profile(module)
        limit = self._get_param_limit(profile, param_name)
        num = float(value)
        if num < limit.min_val or num > limit.max_val:
            raise LimitsGuardError(
                f"安全邊界攔截：{module}.{param_name} = {num} 超出 limits.yaml 允許範圍 "
                f"[{limit.min_val}, {limit.max_val}]，已拒絕寫入。"
            )
        coerced: float | int = int(round(num)) if limit.param_type == "int" else num
        return profile, limit, coerced

    def find_module_xml(self, module: str) -> Path:
        """Locate the XML file for `module` inside `chromatix_project_dir`."""
        profile = self._get_module_profile(module)
        if not self.project_dir.exists():
            raise XMLEditorError(f"Chromatix 專案目錄不存在：{self.project_dir}")

        matches = sorted(self.project_dir.rglob(profile.xml_glob))
        if not matches:
            raise XMLEditorError(
                f"在 {self.project_dir} 找不到符合 '{profile.xml_glob}' 的 XML 檔案。"
            )
        if len(matches) > 1:
            logger.warning(
                "模組 %s 找到多個 XML 檔，將採用第一個：%s", module, matches[0]
            )
        return matches[0]

    def _parse_xml(self, xml_path: Path) -> etree._ElementTree:
        parser = etree.XMLParser(
            remove_blank_text=False,
            remove_comments=False,
            strip_cdata=False,
        )
        try:
            return etree.parse(str(xml_path), parser)
        except etree.XMLSyntaxError as exc:
            raise XMLEditorError(f"XML 語法解析失敗 ({xml_path.name})：{exc}") from exc

    @staticmethod
    def _extract_node_trigger_bounds(
        container: etree._Element, trigger_type: str
    ) -> tuple[float, float] | None:
        """Extract `(start, end)` trigger bounds from a Chromatix 7 trigger/aec_data node."""
        if trigger_type == "lux":
            start_tags = ("lux_idx_start", "lux_start", "start")
            end_tags = ("lux_idx_end", "lux_end", "end")
        else:
            start_tags = ("gain_start", "aec_gain_start", "start")
            end_tags = ("gain_end", "aec_gain_end", "end")

        # Search direct children or nested <aec_trigger> / <trigger> elements
        search_scopes = [container]
        for child in container:
            if isinstance(child.tag, str) and "trigger" in child.tag.lower():
                search_scopes.append(child)

        for scope in search_scopes:
            s_val: float | None = None
            e_val: float | None = None
            for st in start_tags:
                elem = scope.find(st)
                if elem is not None and elem.text and elem.text.strip():
                    try:
                        s_val = float(elem.text.strip())
                        break
                    except ValueError:
                        pass
            for et in end_tags:
                elem = scope.find(et)
                if elem is not None and elem.text and elem.text.strip():
                    try:
                        e_val = float(elem.text.strip())
                        break
                    except ValueError:
                        pass
            if s_val is not None and e_val is not None:
                return s_val, e_val
        return None

    def _find_matching_trigger_blocks(
        self,
        root: etree._Element,
        trigger_type: str,
        target_start: float,
        target_end: float,
    ) -> list[tuple[etree._Element, tuple[float, float]]]:
        """Find trigger containers whose `[start, end]` overlaps `[target_start, target_end]`."""
        matched: list[tuple[etree._Element, tuple[float, float]]] = []
        for elem in root.iter():
            if not isinstance(elem.tag, str):
                continue
            bounds = self._extract_node_trigger_bounds(elem, trigger_type)
            if bounds is None:
                continue
            s_val, e_val = bounds
            # Exact match or overlapping interval
            if s_val <= target_end and e_val >= target_start:
                # Skip wrapper nodes that only wrap child trigger blocks with identical bounds
                if any(
                    self._extract_node_trigger_bounds(ch, trigger_type) is not None
                    for ch in elem
                    if isinstance(ch.tag, str) and "trigger" not in ch.tag.lower()
                ):
                    continue
                matched.append((elem, bounds))
        return matched

    def ensure_baseline_backup(self, xml_path: Path) -> Path:
        """Create a one-time baseline backup of `xml_path` if not already backed up."""
        rel = xml_path.relative_to(self.project_dir)
        baseline_file = self.backup_dir / "baseline" / rel
        if not baseline_file.exists():
            baseline_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(xml_path, baseline_file)
            logger.info("已建立初始 Baseline XML 備份：%s", baseline_file)
        return baseline_file

    def create_snapshot_backup(self, xml_path: Path, tag: str | None = None) -> Path:
        """Snapshot `xml_path` into `backups/<timestamp>/` before any modification."""
        self.ensure_baseline_backup(xml_path)
        ts = tag or datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        rel = xml_path.relative_to(self.project_dir)
        dst = self.backup_dir / ts / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(xml_path, dst)
        logger.info("已備份 XML 至：%s", dst)
        return dst

    def inspect_module(
        self,
        module: str,
        trigger_range: str | None = None,
        param_name: str | None = None,
    ) -> dict[str, Any]:
        """Inspect targeted parameter values in a module XML without dumping the full file."""
        profile = self._get_module_profile(module)
        xml_path = self.find_module_xml(module)
        tree = self._parse_xml(xml_path)
        root = tree.getroot()

        if trigger_range is not None:
            t_start, t_end = parse_trigger_range(trigger_range)
            blocks = self._find_matching_trigger_blocks(root, profile.trigger_type, t_start, t_end)
        else:
            blocks = self._find_matching_trigger_blocks(
                root, profile.trigger_type, -1e12, 1e12
            )

        target_params = (
            {param_name: self._get_param_limit(profile, param_name)}
            if param_name
            else profile.params
        )

        entries: list[dict[str, Any]] = []
        for block, (s_val, e_val) in blocks:
            values: dict[str, Any] = {}
            for p_key, p_limit in target_params.items():
                nodes = block.xpath(f".//{p_limit.xml_tag}")
                if nodes and nodes[0].text is not None:
                    raw_txt = nodes[0].text.strip()
                    try:
                        values[p_key] = float(raw_txt)
                    except ValueError:
                        values[p_key] = raw_txt
            if values:
                entries.append(
                    {
                        "trigger_type": profile.trigger_type,
                        "range": f"{s_val:g}-{e_val:g}",
                        "values": values,
                    }
                )

        return {
            "module": module,
            "xml_file": str(xml_path),
            "trigger_type": profile.trigger_type,
            "matched_blocks": len(entries),
            "entries": entries,
        }

    def set_parameter(
        self,
        module: str,
        trigger_range: str,
        param_name: str,
        value: float,
        *,
        dry_run: bool = False,
    ) -> XMLModifyResult:
        """Update a single parameter within the specified trigger range after guardrail & backup."""
        profile, limit, coerced = self.validate_param_value(module, param_name, value)
        t_start, t_end = parse_trigger_range(trigger_range)
        xml_path = self.find_module_xml(module)
        tree = self._parse_xml(xml_path)
        root = tree.getroot()

        blocks = self._find_matching_trigger_blocks(root, profile.trigger_type, t_start, t_end)
        if not blocks:
            raise XMLEditorError(
                f"在 {xml_path.name} 找不到符合 {profile.trigger_type} "
                f"區間 '{trigger_range}' 的節點。"
            )

        target_nodes: list[etree._Element] = []
        for block, _bounds in blocks:
            found = block.xpath(f".//{limit.xml_tag}")
            target_nodes.extend(found)

        if not target_nodes:
            raise XMLEditorError(
                f"在區間 '{trigger_range}' 內找不到 XML 標籤 <{limit.xml_tag}>。"
            )

        old_text = (target_nodes[0].text or "").strip()
        try:
            old_val = float(old_text)
        except ValueError:
            old_val = float("nan")

        formatted = str(coerced) if isinstance(coerced, int) else f"{coerced:.6g}"
        backup_path = xml_path
        if not dry_run:
            backup_path = self.create_snapshot_backup(xml_path)
            for node in target_nodes:
                node.text = formatted
            tree.write(
                str(xml_path),
                encoding="utf-8",
                xml_declaration=True,
                pretty_print=False,
            )
            logger.info(
                "已修改 %s (%s) %s.%s: %s -> %s (共 %d 節點)",
                xml_path.name,
                trigger_range,
                module,
                param_name,
                old_val,
                formatted,
                len(target_nodes),
            )

        return XMLModifyResult(
            module=module,
            xml_path=xml_path,
            trigger_range=trigger_range,
            param_name=param_name,
            old_value=old_val,
            new_value=float(coerced),
            backup_path=backup_path,
            updated_nodes=len(target_nodes),
        )

    def list_backups(self) -> list[str]:
        """List available backup snapshot folder names (newest first, `baseline` last)."""
        if not self.backup_dir.exists():
            return []
        dirs = [p.name for p in self.backup_dir.iterdir() if p.is_dir()]
        non_base = sorted((d for d in dirs if d != "baseline"), reverse=True)
        if "baseline" in dirs:
            non_base.append("baseline")
        return non_base

    def rollback(self, snapshot: str = "baseline") -> list[Path]:
        """Restore XML files from `backups/<snapshot>/` back into `chromatix_project_dir`."""
        src_dir = self.backup_dir / snapshot
        if not src_dir.is_dir():
            raise XMLEditorError(f"找不到備份快照目錄：{src_dir}")

        restored: list[Path] = []
        for bak_file in src_dir.rglob("*.xml"):
            rel = bak_file.relative_to(src_dir)
            target = self.project_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bak_file, target)
            restored.append(target)
            logger.info("已還原 XML：%s <- %s", target, bak_file)

        if not restored:
            raise XMLEditorError(f"備份目錄 {src_dir} 內沒有可還原的 XML 檔案。")
        return restored
