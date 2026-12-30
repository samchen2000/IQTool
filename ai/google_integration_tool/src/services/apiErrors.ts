/**
 * 統一 API 錯誤正規化工具，將 HTTP 狀態碼與網路異常轉為友善繁體中文提示。
 */
import type { ApiError } from "../types/workspace";

export class WorkspaceApiError extends Error {
  public readonly apiError: ApiError;

  constructor(apiError: ApiError) {
    super(apiError.message);
    this.name = "WorkspaceApiError";
    this.apiError = apiError;
  }
}

export async function normalizeHttpError(res: Response, serviceName: string): Promise<ApiError> {
  let detail = "";
  try {
    const body = (await res.json()) as { error?: { message?: string } };
    detail = body.error?.message ? `（${body.error.message}）` : "";
  } catch {
    // 忽略非 JSON 回應
  }

  if (res.status === 401) {
    return {
      code: "AUTH_EXPIRED",
      status: 401,
      message: `${serviceName} 授權 Token 已過期，請點擊「重新授權」以繼續使用。`,
    };
  }
  if (res.status === 403) {
    return {
      code: "PERMISSION_DENIED",
      status: 403,
      message: `${serviceName} 權限不足或 API 尚未在 Google Cloud Console 啟用${detail}。`,
    };
  }
  return {
    code: "UNKNOWN",
    status: res.status,
    message: `${serviceName} 呼叫失敗 (HTTP ${res.status})${detail}`,
  };
}

export function normalizeCaughtError(err: unknown, serviceName: string): ApiError {
  if (err instanceof WorkspaceApiError) {
    return err.apiError;
  }
  if (err instanceof TypeError) {
    return {
      code: "NETWORK_ERROR",
      message: `無法連線至 ${serviceName}，請檢查網路狀態或瀏覽器封鎖設定。`,
    };
  }
  if (err instanceof Error) {
    return {
      code: "UNKNOWN",
      message: `${serviceName} 發生錯誤：${err.message}`,
    };
  }
  return {
    code: "UNKNOWN",
    message: `${serviceName} 發生未知錯誤。`,
  };
}

/** 驗證自訂卡片 URL 僅允許 http:// 或 https://，防範 javascript: XSS 注入 */
export function isSafeHttpUrl(rawUrl: string): boolean {
  try {
    const parsed = new URL(rawUrl.trim());
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}
