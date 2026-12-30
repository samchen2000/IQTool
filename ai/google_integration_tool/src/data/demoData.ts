/**
 * Demo Mode 模擬資料提供者，確保使用者未設定 API 金鑰時也能完整體驗所有卡片與互動功能。
 */
import type {
  CalendarEventItem,
  DriveFileItem,
  GmailMessageItem,
  GoogleUserProfile,
} from "../types/workspace";

export const DEMO_USER_PROFILE: GoogleUserProfile = {
  name: "Alex Chen (Demo)",
  email: "alex.demo@gmail.com",
  picture: "",
};

function offsetHoursIso(hoursFromNow: number): string {
  const d = new Date(Date.now() + hoursFromNow * 3600 * 1000);
  d.setMinutes(0, 0, 0);
  return d.toISOString();
}

export function getDemoCalendarEvents(): CalendarEventItem[] {
  return [
    {
      id: "demo-evt-1",
      summary: "每日產品進度同步 (Daily Standup)",
      start: offsetHoursIso(1),
      end: offsetHoursIso(1.5),
      isAllDay: false,
      hangoutLink: "https://meet.google.com/abc-defg-hij",
      htmlLink: "https://calendar.google.com/",
    },
    {
      id: "demo-evt-2",
      summary: "ISP 影像品質調校評審會議",
      start: offsetHoursIso(3),
      end: offsetHoursIso(4),
      isAllDay: false,
      hangoutLink: "https://meet.google.com/xyz-uvwx-yz",
      htmlLink: "https://calendar.google.com/",
    },
    {
      id: "demo-evt-3",
      summary: "AI 工作台架構設計 Review",
      start: offsetHoursIso(26),
      end: offsetHoursIso(27),
      isAllDay: false,
      htmlLink: "https://calendar.google.com/",
    },
    {
      id: "demo-evt-4",
      summary: "週五專案成果展示 Demo Day",
      start: offsetHoursIso(50),
      end: offsetHoursIso(51.5),
      isAllDay: false,
      hangoutLink: "https://meet.google.com/demo-day-meet",
      htmlLink: "https://calendar.google.com/",
    },
  ];
}

export const DEMO_GMAIL_MESSAGES: GmailMessageItem[] = [
  {
    id: "demo-mail-1",
    from: "Sarah Lin <sarah@company.com>",
    subject: "【重要】Q4 攝影機模組 IQ 測試報告最終確認",
    snippet: "Hi Alex，附件為最新一輪的 ColorChecker 與 MTF50 測試結果，請於今日下班前確認...",
    bodyText:
      "Hi Alex，\n\n附件為最新一輪的 ColorChecker ΔCab 與 MTF50 測試結果，整體均勻性與低光 SNR 均已達標。\n請協助於今日 17:00 前確認數據是否可進入量產簽核流程。\n\nBest regards,\nSarah",
    date: "今日 09:42",
    isUnread: true,
  },
  {
    id: "demo-mail-2",
    from: "Google Cloud <cloud-noreply@google.com>",
    subject: "Your OAuth 2.0 Client configuration reminder",
    snippet: "Remember to configure Authorized JavaScript Origins for your local development URL...",
    bodyText:
      "您好，\n\n請確認您的 Google Cloud Console 已為本機開發環境加入 http://localhost:5173 至 Authorized JavaScript origins，並為 API Key 設定 HTTP Referrer 限制。\n\nGoogle Cloud Team",
    date: "今日 08:15",
    isUnread: true,
  },
  {
    id: "demo-mail-3",
    from: "David Wang <david@partner.io>",
    subject: "Re: 下週二供應商技術交流議程確認",
    snippet: "感謝回覆！我們已將議程更新至共用 Google 文件，屆時將同步展示新感測器樣品...",
    bodyText:
      "Alex 您好，\n\n感謝回覆！我們已將下週二技術交流的議程更新至共用 Google 文件，屆時將同步展示新感測器樣品與原始 RAW 影像。\n\nDavid",
    date: "昨日 18:20",
    isUnread: true,
  },
  {
    id: "demo-mail-4",
    from: "GitHub <notifications@github.com>",
    subject: "[google-integration-tool] PR #12: Add Widget Registry support",
    snippet: "Merged pull request #12 into main. All Vitest checks passed (18/18)...",
    bodyText:
      "Pull request #12 (Add Widget Registry support) 已合併至 main 分支，所有自動化測試皆已通過。",
    date: "昨日 15:05",
    isUnread: false,
  },
  {
    id: "demo-mail-5",
    from: "NotebookLM Team <noreply@google.com>",
    subject: "您的知識庫語音導讀已生成完成",
    snippet: "「2026 光學鏡頭設計筆記」的 Audio Overview 已準備就緒，點擊即可收聽...",
    bodyText: "您的「2026 光學鏡頭設計筆記」語音導讀已生成完成，隨時可回到 NotebookLM 收聽與提問。",
    date: "2 天前",
    isUnread: false,
  },
];

export const DEMO_DRIVE_FILES: DriveFileItem[] = [
  {
    id: "demo-file-1",
    name: "Q4_IQ_評測總表_2026.xlsx",
    mimeType: "application/vnd.google-apps.spreadsheet",
    modifiedTime: "10 分鐘前",
    webViewLink: "https://docs.google.com/spreadsheets/",
  },
  {
    id: "demo-file-2",
    name: "個人全能工作台_PRD_與架構規格",
    mimeType: "application/vnd.google-apps.document",
    modifiedTime: "1 小時前",
    webViewLink: "https://docs.google.com/document/",
  },
  {
    id: "demo-file-3",
    name: "Spectra_ISP_調校簡報_v2",
    mimeType: "application/vnd.google-apps.presentation",
    modifiedTime: "3 小時前",
    webViewLink: "https://docs.google.com/presentation/",
  },
  {
    id: "demo-file-4",
    name: "OV50A_Sensor_Datasheet_Rev1.4.pdf",
    mimeType: "application/pdf",
    modifiedTime: "昨天",
    webViewLink: "https://drive.google.com/",
  },
  {
    id: "demo-file-5",
    name: "每週團隊同步會議紀錄",
    mimeType: "application/vnd.google-apps.document",
    modifiedTime: "2 天前",
    webViewLink: "https://docs.google.com/document/",
  },
  {
    id: "demo-file-6",
    name: "光學畸變率_測試數據彙整",
    mimeType: "application/vnd.google-apps.spreadsheet",
    modifiedTime: "3 天前",
    webViewLink: "https://docs.google.com/spreadsheets/",
  },
];

export function buildDemoAiSummary(
  events: CalendarEventItem[],
  messages: GmailMessageItem[],
  quickNote: string
): string {
  const topEvents = events.slice(0, 2).map((e) => `「${e.summary}」`).join("、");
  const unreadCount = messages.filter((m) => m.isUnread).length;
  const noteHint = quickNote.trim()
    ? `\n4. **個人筆記追蹤**：別忘了處理你記錄的「${quickNote.trim().slice(0, 48)}${quickNote.trim().length > 48 ? "..." : ""}」。`
    : "";

  return [
    "✨ **今日重點待辦建議（Demo Mode 模擬摘要）**",
    "",
    `1. **優先準備會議**：今日即將進行 ${topEvents || "例行會議"}，建議提前 10 分鐘開啟 Google Meet 測試音訊並備妥簡報。`,
    `2. **回覆重要信件**：收件匣共有 **${unreadCount} 封未讀信件**，建議優先回覆「${messages[0]?.subject ?? "最新重要信件"}」。`,
    "3. **雲端文件整理**：可善用 Drive 即時搜尋確認最新報表版本，避免會議引用舊檔。",
    noteHint,
  ]
    .filter(Boolean)
    .join("\n");
}
