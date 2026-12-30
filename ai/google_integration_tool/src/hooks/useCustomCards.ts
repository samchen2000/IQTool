/**
 * 可擴充功能服務卡片管理 Hook：支援新增、編輯、刪除、隱藏內建卡、釘選側邊欄與 JSON 匯入匯出。
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { BUILTIN_GOOGLE_SERVICES, DEFAULT_PINNED_SERVICE_IDS } from "../data/googleServices";
import { isSafeHttpUrl } from "../services/apiErrors";
import type { GoogleServiceCard, ServiceCategoryId } from "../types/workspace";

const CUSTOM_CARDS_KEY = "gw_dashboard_custom_cards";
const HIDDEN_CARDS_KEY = "gw_dashboard_hidden_cards";
const PINNED_CARDS_KEY = "gw_dashboard_pinned_cards";

const VALID_CATEGORIES: Set<ServiceCategoryId> = new Set([
  "ai_creative",
  "workspace",
  "communication",
  "developer",
  "lifestyle",
  "custom",
]);

export interface CardFormPayload {
  name: string;
  category: ServiceCategoryId;
  tierBadge: string;
  features: string;
  url: string;
  iconName: string;
  imagePath?: string;
}

function readJsonArray<T>(key: string, fallback: T[]): T[] {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as T[]) : fallback;
  } catch {
    return fallback;
  }
}

export function useCustomCards() {
  const [customCards, setCustomCards] = useState<GoogleServiceCard[]>(() =>
    readJsonArray<GoogleServiceCard>(CUSTOM_CARDS_KEY, [])
  );
  const [hiddenIds, setHiddenIds] = useState<string[]>(() =>
    readJsonArray<string>(HIDDEN_CARDS_KEY, [])
  );
  const [pinnedIds, setPinnedIds] = useState<string[]>(() =>
    readJsonArray<string>(PINNED_CARDS_KEY, DEFAULT_PINNED_SERVICE_IDS)
  );

  useEffect(() => {
    try {
      localStorage.setItem(CUSTOM_CARDS_KEY, JSON.stringify(customCards));
    } catch {
      // 忽略
    }
  }, [customCards]);

  useEffect(() => {
    try {
      localStorage.setItem(HIDDEN_CARDS_KEY, JSON.stringify(hiddenIds));
    } catch {
      // 忽略
    }
  }, [hiddenIds]);

  useEffect(() => {
    try {
      localStorage.setItem(PINNED_CARDS_KEY, JSON.stringify(pinnedIds));
    } catch {
      // 忽略
    }
  }, [pinnedIds]);

  const allCards = useMemo<GoogleServiceCard[]>(
    () => [...BUILTIN_GOOGLE_SERVICES, ...customCards],
    [customCards]
  );

  const visibleCards = useMemo<GoogleServiceCard[]>(
    () => allCards.filter((card) => !hiddenIds.includes(card.id)),
    [allCards, hiddenIds]
  );

  const pinnedCards = useMemo<GoogleServiceCard[]>(
    () =>
      pinnedIds
        .map((id) => allCards.find((c) => c.id === id))
        .filter((c): c is GoogleServiceCard => Boolean(c)),
    [allCards, pinnedIds]
  );

  const addCard = useCallback((payload: CardFormPayload): GoogleServiceCard => {
    if (!payload.name.trim()) {
      throw new Error("請輸入功能卡片名稱。");
    }
    if (!isSafeHttpUrl(payload.url)) {
      throw new Error("網址格式不正確，僅允許以 http:// 或 https:// 開頭的有效網址。");
    }
    const newCard: GoogleServiceCard = {
      id: `custom-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      name: payload.name.trim(),
      category: VALID_CATEGORIES.has(payload.category) ? payload.category : "custom",
      tierBadge: payload.tierBadge.trim() || "自訂",
      features: payload.features.trim() || "使用者自訂功能卡片",
      url: payload.url.trim(),
      iconName: payload.iconName || "Globe",
      imagePath: payload.imagePath?.trim() || undefined,
      isCustom: true,
      createdAt: new Date().toISOString(),
    };
    setCustomCards((prev) => [newCard, ...prev]);
    return newCard;
  }, []);

  const updateCard = useCallback((id: string, payload: CardFormPayload): void => {
    if (!payload.name.trim()) {
      throw new Error("請輸入功能卡片名稱。");
    }
    if (!isSafeHttpUrl(payload.url)) {
      throw new Error("網址格式不正確，僅允許以 http:// 或 https:// 開頭的有效網址。");
    }
    setCustomCards((prev) =>
      prev.map((card) =>
        card.id === id
          ? {
              ...card,
              name: payload.name.trim(),
              category: VALID_CATEGORIES.has(payload.category) ? payload.category : "custom",
              tierBadge: payload.tierBadge.trim() || "自訂",
              features: payload.features.trim() || "使用者自訂功能卡片",
              url: payload.url.trim(),
              iconName: payload.iconName || "Globe",
              imagePath: payload.imagePath?.trim() || undefined,
            }
          : card
      )
    );
  }, []);

  const deleteCard = useCallback((id: string): void => {
    setCustomCards((prev) => prev.filter((c) => c.id !== id));
    setPinnedIds((prev) => prev.filter((pid) => pid !== id));
  }, []);

  const toggleHideCard = useCallback((id: string): void => {
    setHiddenIds((prev) =>
      prev.includes(id) ? prev.filter((hid) => hid !== id) : [...prev, id]
    );
  }, []);

  const restoreAllHidden = useCallback((): void => {
    setHiddenIds([]);
  }, []);

  const togglePinCard = useCallback((id: string): void => {
    setPinnedIds((prev) =>
      prev.includes(id) ? prev.filter((pid) => pid !== id) : [...prev, id]
    );
  }, []);

  const exportCardsJson = useCallback((): string => {
    return JSON.stringify(
      {
        version: "1.0",
        exportedAt: new Date().toISOString(),
        customCards,
        pinnedIds,
        hiddenIds,
      },
      null,
      2
    );
  }, [customCards, pinnedIds, hiddenIds]);

  const importCardsJson = useCallback((rawJson: string): number => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(rawJson);
    } catch {
      throw new Error("JSON 格式無效，請確認檔案內容。");
    }
    if (!parsed || typeof parsed !== "object") {
      throw new Error("匯入資料結構無效。");
    }
    const obj = parsed as { customCards?: unknown };
    if (!Array.isArray(obj.customCards)) {
      throw new Error("找不到 customCards 陣列。");
    }

    const validated: GoogleServiceCard[] = [];
    for (const item of obj.customCards) {
      if (!item || typeof item !== "object") continue;
      const c = item as Partial<GoogleServiceCard>;
      if (!c.name || !c.url || !isSafeHttpUrl(c.url)) continue;
      validated.push({
        id:
          typeof c.id === "string" && c.id.startsWith("custom-")
            ? c.id
            : `custom-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        name: String(c.name).trim(),
        category:
          c.category && VALID_CATEGORIES.has(c.category) ? c.category : "custom",
        tierBadge: String(c.tierBadge ?? "自訂").trim(),
        features: String(c.features ?? "").trim(),
        url: String(c.url).trim(),
        iconName: String(c.iconName ?? "Globe"),
        imagePath: typeof c.imagePath === "string" && c.imagePath.trim() ? c.imagePath.trim() : undefined,
        isCustom: true,
        createdAt: c.createdAt ?? new Date().toISOString(),
      });
    }

    setCustomCards((prev) => {
      const existingIds = new Set(prev.map((p) => p.id));
      const merged = [...prev];
      for (const v of validated) {
        if (!existingIds.has(v.id)) {
          merged.push(v);
        }
      }
      return merged;
    });
    return validated.length;
  }, []);

  return {
    allCards,
    visibleCards,
    customCards,
    hiddenIds,
    pinnedIds,
    pinnedCards,
    addCard,
    updateCard,
    deleteCard,
    toggleHideCard,
    restoreAllHidden,
    togglePinCard,
    exportCardsJson,
    importCardsJson,
  };
}
