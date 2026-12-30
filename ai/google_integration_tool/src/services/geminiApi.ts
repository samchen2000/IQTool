/**
 * Gemini API 服務：將今日行程、重要信件標題與快速筆記一鍵整理成今日待辦建議。
 *
 * [憑證設定位置]
 * 需於右上角「設定」填入 Google AI Studio 取得的 Gemini API Key。
 */
import type { CalendarEventItem, GmailMessageItem } from "../types/workspace";
import { WorkspaceApiError, normalizeCaughtError, normalizeHttpError } from "./apiErrors";

const GEMINI_ENDPOINT =
  "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent";

export async function generateDailyBriefing(
  geminiApiKey: string,
  events: CalendarEventItem[],
  messages: GmailMessageItem[],
  quickNote: string
): Promise<string> {
  const key = geminiApiKey.trim();
  if (!key) {
    throw new WorkspaceApiError({
      code: "MISSING_KEY",
      message: "尚未設定 Gemini API Key，請於右上角「設定」填入，或開啟 Demo Mode 體驗模擬摘要。",
    });
  }

  const eventLines =
    events.length > 0
      ? events.map((e) => `- ${e.start}: ${e.summary}`).join("\n")
      : "- 今日尚無排定行程";
  const mailLines =
    messages.length > 0
      ? messages
          .map((m) => `- [${m.isUnread ? "未讀" : "重要"}] ${m.subject}（來自 ${m.from}）`)
          .join("\n")
      : "- 目前無未讀或重要信件";

  const prompt = [
    "你是一位專業的個人生產力助理。請根據以下今日行程、信件與個人筆記，用繁體中文產出簡潔、可執行的「今日重點待辦建議」（3～5 點，依優先級排序）：",
    "",
    "【今日與近期行程】",
    eventLines,
    "",
    "【重要／未讀信件】",
    mailLines,
    "",
    "【個人快速筆記】",
    quickNote.trim() || "（無）",
  ].join("\n");

  try {
    const res = await fetch(`${GEMINI_ENDPOINT}?key=${encodeURIComponent(key)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }],
      }),
    });
    if (!res.ok) {
      throw new WorkspaceApiError(await normalizeHttpError(res, "Gemini API"));
    }
    const data = (await res.json()) as {
      candidates?: { content?: { parts?: { text?: string }[] } }[];
    };
    const text = data.candidates?.[0]?.content?.parts
      ?.map((p) => p.text ?? "")
      .join("")
      .trim();
    if (!text) {
      throw new WorkspaceApiError({
        code: "UNKNOWN",
        message: "Gemini API 回傳空白內容，請稍後重試。",
      });
    }
    return text;
  } catch (err) {
    throw new WorkspaceApiError(normalizeCaughtError(err, "Gemini API"));
  }
}
