/**
 * Gmail API v1 服務：讀取最新 5 封未讀或重要信件並解碼純文字內容。
 */
import type { GmailMessageItem } from "../types/workspace";
import { WorkspaceApiError, normalizeCaughtError, normalizeHttpError } from "./apiErrors";

interface GmailPayloadPart {
  mimeType?: string;
  body?: { data?: string };
  parts?: GmailPayloadPart[];
}

interface RawGmailMessage {
  id: string;
  snippet?: string;
  labelIds?: string[];
  payload?: {
    headers?: { name: string; value: string }[];
    mimeType?: string;
    body?: { data?: string };
    parts?: GmailPayloadPart[];
  };
}

/** 安全解碼 Gmail API 回傳的 Base64URL UTF-8 內文 */
export function decodeBase64UrlUtf8(encoded: string): string {
  try {
    const base64 = encoded.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const binary = atob(padded);
    const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
    return new TextDecoder("utf-8").decode(bytes);
  } catch {
    return "";
  }
}

function extractPlainText(part?: GmailPayloadPart): string {
  if (!part) return "";
  if (part.mimeType === "text/plain" && part.body?.data) {
    return decodeBase64UrlUtf8(part.body.data);
  }
  if (part.parts) {
    for (const sub of part.parts) {
      const found = extractPlainText(sub);
      if (found) return found;
    }
  }
  if (part.body?.data) {
    return decodeBase64UrlUtf8(part.body.data);
  }
  return "";
}

function getHeader(headers: { name: string; value: string }[] | undefined, name: string): string {
  const lower = name.toLowerCase();
  return headers?.find((h) => h.name.toLowerCase() === lower)?.value ?? "";
}

export async function fetchImportantMessages(
  accessToken: string,
  maxResults = 5
): Promise<GmailMessageItem[]> {
  const params = new URLSearchParams({
    q: "is:unread OR is:important",
    maxResults: String(maxResults),
  });

  try {
    const listRes = await fetch(
      `https://gmail.googleapis.com/gmail/v1/users/me/messages?${params.toString()}`,
      { headers: { Authorization: `Bearer ${accessToken}` } }
    );
    if (!listRes.ok) {
      throw new WorkspaceApiError(await normalizeHttpError(listRes, "Gmail"));
    }
    const listData = (await listRes.json()) as { messages?: { id: string }[] };
    const refs = listData.messages ?? [];
    if (refs.length === 0) {
      return [];
    }

    const detailed = await Promise.all(
      refs.map(async (ref) => {
        const res = await fetch(
          `https://gmail.googleapis.com/gmail/v1/users/me/messages/${ref.id}?format=full`,
          { headers: { Authorization: `Bearer ${accessToken}` } }
        );
        if (!res.ok) {
          throw new WorkspaceApiError(await normalizeHttpError(res, "Gmail"));
        }
        return (await res.json()) as RawGmailMessage;
      })
    );

    return detailed.map((msg) => {
      const headers = msg.payload?.headers;
      const bodyText = extractPlainText(msg.payload) || msg.snippet || "（此信件無純文字內容）";
      return {
        id: msg.id,
        from: getHeader(headers, "From") || "未知寄件者",
        subject: getHeader(headers, "Subject") || "（無主旨）",
        snippet: msg.snippet ?? "",
        bodyText: bodyText.trim(),
        date: getHeader(headers, "Date"),
        isUnread: Boolean(msg.labelIds?.includes("UNREAD")),
      };
    });
  } catch (err) {
    throw new WorkspaceApiError(normalizeCaughtError(err, "Gmail"));
  }
}
