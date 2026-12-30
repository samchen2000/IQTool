/**
 * Bento Grid 互動功能卡片版面管理 Hook：支援啟用／停用、順序上下移與半寬/全寬切換。
 */
import { useCallback, useEffect, useState } from "react";
import type { DashboardWidgetDefinition, WidgetLayoutItem } from "../types/workspace";

const WIDGET_LAYOUT_KEY = "gw_dashboard_widget_layout";

function buildDefaultLayout(defs: DashboardWidgetDefinition[]): WidgetLayoutItem[] {
  return defs.map((d) => ({
    id: d.id,
    enabled: d.defaultEnabled,
    colSpan: d.defaultColSpan,
  }));
}

function mergeWithRegistry(
  saved: WidgetLayoutItem[],
  defs: DashboardWidgetDefinition[]
): WidgetLayoutItem[] {
  const defMap = new Map(defs.map((d) => [d.id, d]));
  const result: WidgetLayoutItem[] = [];
  const seen = new Set<string>();

  for (const item of saved) {
    if (defMap.has(item.id) && !seen.has(item.id)) {
      result.push({
        id: item.id,
        enabled: Boolean(item.enabled),
        colSpan: item.colSpan === 2 ? 2 : 1,
      });
      seen.add(item.id);
    }
  }
  for (const d of defs) {
    if (!seen.has(d.id)) {
      result.push({
        id: d.id,
        enabled: d.defaultEnabled,
        colSpan: d.defaultColSpan,
      });
    }
  }
  return result;
}

export function useWidgetLayout(definitions: DashboardWidgetDefinition[]) {
  const [layout, setLayout] = useState<WidgetLayoutItem[]>(() => {
    try {
      const raw = localStorage.getItem(WIDGET_LAYOUT_KEY);
      if (!raw) return buildDefaultLayout(definitions);
      const parsed = JSON.parse(raw) as WidgetLayoutItem[];
      if (Array.isArray(parsed)) {
        return mergeWithRegistry(parsed, definitions);
      }
    } catch {
      // 忽略
    }
    return buildDefaultLayout(definitions);
  });

  useEffect(() => {
    try {
      localStorage.setItem(WIDGET_LAYOUT_KEY, JSON.stringify(layout));
    } catch {
      // 忽略
    }
  }, [layout]);

  const toggleWidget = useCallback((id: string) => {
    setLayout((prev) =>
      prev.map((item) => (item.id === id ? { ...item, enabled: !item.enabled } : item))
    );
  }, []);

  const toggleColSpan = useCallback((id: string) => {
    setLayout((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, colSpan: item.colSpan === 2 ? 1 : 2 } : item
      )
    );
  }, []);

  const moveWidget = useCallback((id: string, delta: -1 | 1) => {
    setLayout((prev) => {
      const idx = prev.findIndex((item) => item.id === id);
      const target = idx + delta;
      if (idx < 0 || target < 0 || target >= prev.length) return prev;
      const next = [...prev];
      const [moved] = next.splice(idx, 1);
      next.splice(target, 0, moved);
      return next;
    });
  }, []);

  const resetLayout = useCallback(() => {
    setLayout(buildDefaultLayout(definitions));
  }, [definitions]);

  return { layout, toggleWidget, toggleColSpan, moveWidget, resetLayout };
}
