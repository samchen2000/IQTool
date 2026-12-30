/**
 * 本機設定管理 Hook：憑證（Client ID / API Key / Gemini Key）、Demo Mode 與快速筆記。
 * 遵循 AGENTS.md：Access Token 絕不存於此處。
 */
import { useEffect, useState } from "react";
import type { WorkspaceCredentials } from "../types/workspace";

const CREDENTIALS_KEY = "gw_dashboard_credentials";
const DEMO_MODE_KEY = "gw_dashboard_demo_mode";
const QUICK_NOTE_KEY = "gw_dashboard_quick_note";

function loadInitialCredentials(): WorkspaceCredentials {
  // [憑證設定位置] 優先讀取 localStorage，其次回退至 .env 預設值
  const envDefaults: WorkspaceCredentials = {
    clientId: (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined) ?? "",
    apiKey: (import.meta.env.VITE_GOOGLE_API_KEY as string | undefined) ?? "",
    geminiApiKey: (import.meta.env.VITE_GEMINI_API_KEY as string | undefined) ?? "",
  };
  try {
    const raw = localStorage.getItem(CREDENTIALS_KEY);
    if (!raw) return envDefaults;
    const parsed = JSON.parse(raw) as Partial<WorkspaceCredentials>;
    return {
      clientId: parsed.clientId ?? envDefaults.clientId,
      apiKey: parsed.apiKey ?? envDefaults.apiKey,
      geminiApiKey: parsed.geminiApiKey ?? envDefaults.geminiApiKey,
    };
  } catch {
    return envDefaults;
  }
}

export function useSettings() {
  const [credentials, setCredentials] = useState<WorkspaceCredentials>(loadInitialCredentials);

  const [demoMode, setDemoMode] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem(DEMO_MODE_KEY);
      if (saved === "true") return true;
      if (saved === "false") return false;
    } catch {
      // 忽略
    }
    // 尚未設定 Client ID 時預設開啟 Demo Mode 方便預覽完整介面
    return !loadInitialCredentials().clientId.trim();
  });

  const [quickNote, setQuickNote] = useState<string>(() => {
    try {
      return localStorage.getItem(QUICK_NOTE_KEY) ?? "";
    } catch {
      return "";
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(CREDENTIALS_KEY, JSON.stringify(credentials));
    } catch {
      // 忽略
    }
  }, [credentials]);

  useEffect(() => {
    try {
      localStorage.setItem(DEMO_MODE_KEY, String(demoMode));
    } catch {
      // 忽略
    }
  }, [demoMode]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        localStorage.setItem(QUICK_NOTE_KEY, quickNote);
      } catch {
        // 忽略
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [quickNote]);

  return {
    credentials,
    setCredentials,
    demoMode,
    setDemoMode,
    quickNote,
    setQuickNote,
  };
}
