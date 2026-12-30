/**
 * Google Identity Services (GIS) OAuth 2.0 驗證與 gapi 初始化服務。
 *
 * [憑證設定位置]
 * Client ID 與 API Key 由使用者在右上角「設定」彈窗輸入（儲存於 localStorage）
 * 或透過 .env 的 VITE_GOOGLE_CLIENT_ID / VITE_GOOGLE_API_KEY 載入。
 * 遵循 AGENTS.md 安全紅線：Access Token 僅保存於記憶體狀態，絕不寫入 localStorage。
 */
import type { GoogleUserProfile } from "../types/workspace";

/** 標準完整 Google OAuth 2.0 Scopes */
export const OAUTH_SCOPES = [
  "openid",
  "profile",
  "email",
  "https://www.googleapis.com/auth/gmail.readonly",
  "https://www.googleapis.com/auth/calendar.events",
  "https://www.googleapis.com/auth/drive.metadata.readonly",
].join(" ");

interface GisTokenResponse {
  access_token?: string;
  expires_in?: number;
  error?: string;
  error_description?: string;
}

interface GisTokenClient {
  requestAccessToken: (overrideConfig?: { prompt?: string }) => void;
}

interface GoogleGlobal {
  accounts?: {
    oauth2?: {
      initTokenClient: (config: {
        client_id: string;
        scope: string;
        callback: (resp: GisTokenResponse) => void;
        error_callback?: (err: { type?: string; message?: string }) => void;
      }) => GisTokenClient;
      revoke: (token: string, done?: () => void) => void;
    };
  };
}

interface GapiGlobal {
  load?: (name: string, callback: () => void) => void;
  client?: {
    init: (config: { apiKey?: string; discoveryDocs?: string[] }) => Promise<void>;
    setToken: (token: { access_token: string } | null) => void;
  };
}

function getGoogleGlobal(): GoogleGlobal | undefined {
  return (window as unknown as { google?: GoogleGlobal }).google;
}

function getGapiGlobal(): GapiGlobal | undefined {
  return (window as unknown as { gapi?: GapiGlobal }).gapi;
}

/** 選配初始化 gapi client（若 gapi script 已載入且有提供 API Key） */
export async function initGapiClientIfAvailable(apiKey: string): Promise<void> {
  const gapi = getGapiGlobal();
  if (!gapi?.load || !apiKey.trim()) {
    return;
  }
  await new Promise<void>((resolve) => {
    gapi.load?.("client", () => {
      gapi.client
        ?.init({ apiKey: apiKey.trim() })
        .then(() => resolve())
        .catch(() => resolve());
    });
  });
}

/** 透過 GIS Token Client 請求 OAuth 2.0 Access Token */
export async function requestGoogleAccessToken(
  clientId: string,
  prompt: "" | "consent" | "select_account" = "consent"
): Promise<{ accessToken: string; expiresIn: number }> {
  const trimmedId = clientId.trim();
  if (!trimmedId) {
    throw new Error("尚未設定 Google Cloud OAuth Client ID，請先點擊右上角「設定」填入。");
  }

  const google = getGoogleGlobal();
  const oauth2 = google?.accounts?.oauth2;
  if (!oauth2) {
    throw new Error(
      "Google Identity Services (GIS) 尚未載入完成，請確認網路連線後重新整理頁面。"
    );
  }

  return new Promise((resolve, reject) => {
    const client = oauth2.initTokenClient({
      client_id: trimmedId,
      scope: OAUTH_SCOPES,
      callback: (resp: GisTokenResponse) => {
        if (resp.error || !resp.access_token) {
          reject(
            new Error(resp.error_description || resp.error || "使用者取消登入或授權失敗。")
          );
          return;
        }
        getGapiGlobal()?.client?.setToken({ access_token: resp.access_token });
        resolve({
          accessToken: resp.access_token,
          expiresIn: resp.expires_in ?? 3600,
        });
      },
      error_callback: (err) => {
        reject(new Error(err.message || "無法開啟 Google 登入視窗（請檢查瀏覽器彈窗封鎖設定）。"));
      },
    });
    client.requestAccessToken({ prompt });
  });
}

/** 使用 Access Token 讀取使用者頭像與名稱 */
export async function fetchGoogleUserProfile(accessToken: string): Promise<GoogleUserProfile> {
  const res = await fetch("https://www.googleapis.com/oauth2/v3/userinfo", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) {
    throw new Error(`無法取得使用者資訊 (HTTP ${res.status})`);
  }
  const data = (await res.json()) as { name?: string; email?: string; picture?: string };
  return {
    name: data.name ?? data.email ?? "Google 使用者",
    email: data.email ?? "",
    picture: data.picture ?? "",
  };
}

/** 撤銷目前的 OAuth Access Token */
export function revokeGoogleAccessToken(accessToken: string | null): void {
  if (!accessToken) {
    return;
  }
  try {
    getGoogleGlobal()?.accounts?.oauth2?.revoke(accessToken);
    getGapiGlobal()?.client?.setToken(null);
  } catch {
    // 忽略登出階段的非關鍵異常
  }
}
