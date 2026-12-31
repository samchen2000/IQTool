import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import { BUILTIN_GOOGLE_SERVICES } from "../data/googleServices";
import { AVAILABLE_IMAGES, resolveCardImage } from "../data/imageRegistry";
import { WIDGET_REGISTRY } from "../registry/widgetRegistry";
import { isSafeHttpUrl } from "../services/apiErrors";
import { decodeBase64UrlUtf8 } from "../services/gmailApi";
import { OAUTH_SCOPES } from "../services/googleAuth";

describe("核心規格與安全防護驗證", () => {
  it("包含完整 28 項內建 Google 服務且網址皆為安全 HTTPS 與對應圖片皆可解析", () => {
    expect(BUILTIN_GOOGLE_SERVICES).toHaveLength(28);
    expect(AVAILABLE_IMAGES.length).toBeGreaterThanOrEqual(28);
    for (const card of BUILTIN_GOOGLE_SERVICES) {
      expect(isSafeHttpUrl(card.url)).toBe(true);
      expect(card.imagePath).toBeTruthy();
      expect(resolveCardImage(card.imagePath)).toBeTruthy();
    }
  });

  it("OAuth Scopes 包含標準完整 URI（含 gmail / calendar / drive / profile）", () => {
    expect(OAUTH_SCOPES).toContain("https://www.googleapis.com/auth/gmail.readonly");
    expect(OAUTH_SCOPES).toContain("https://www.googleapis.com/auth/calendar.events");
    expect(OAUTH_SCOPES).toContain("https://www.googleapis.com/auth/drive.metadata.readonly");
    expect(OAUTH_SCOPES).toContain("openid");
    expect(OAUTH_SCOPES).toContain("profile");
  });

  it("自訂卡片 URL 安全檢查阻擋 javascript: 注入並允許 http/https", () => {
    expect(isSafeHttpUrl("https://console.cloud.google.com")).toBe(true);
    expect(isSafeHttpUrl("http://localhost:5173")).toBe(true);
    expect(isSafeHttpUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeHttpUrl("data:text/html,<h1>xss</h1>")).toBe(false);
    expect(isSafeHttpUrl("not-a-url")).toBe(false);
  });

  it("Gmail Base64URL UTF-8 解碼支援繁體中文", () => {
    // "測試信件" 的 UTF-8 Base64URL 編碼
    const encoded = "5ris6Kmm5L-h5Lu2";
    expect(decodeBase64UrlUtf8(encoded)).toBe("測試信件");
  });

  it("WidgetRegistry 預設註冊 5 大 Bento 互動卡片（含即時新聞）", () => {
    expect(WIDGET_REGISTRY.map((w) => w.id)).toEqual([
      "calendar",
      "gmail",
      "drive",
      "notes_ai",
      "google_news",
    ]);
  });
});

describe("Google 個人全能工作台 UI 與新增卡片互動測試", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("預設啟用 Demo Mode 並渲染 5 大 Bento 卡片（含即時新聞）與服務目錄", () => {
    render(<App />);
    expect(screen.getByText("今日與未來 3 天行程")).toBeInTheDocument();
    expect(screen.getByText("重要收件匣 (最新 5 封)")).toBeInTheDocument();
    expect(screen.getByText("最近檔案與搜尋")).toBeInTheDocument();
    expect(screen.getByText("快速筆記與 AI 摘要")).toBeInTheDocument();
    expect(screen.getByText("即時新聞 (Google News RSS)")).toBeInTheDocument();
    expect(screen.getByText("Google 生態系與自訂功能卡片")).toBeInTheDocument();
  });

  it("可透過「新增功能卡片」表單選擇 images/ 圖片並建立自訂卡片顯示於畫面上", () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /新增功能卡片/ }));

    expect(screen.getByText(/選擇圖片（讀取 images\//)).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText(/Google Cloud Console/), {
      target: { value: "我的內部測試平台" },
    });
    fireEvent.change(screen.getByPlaceholderText("https://console.cloud.google.com/"), {
      target: { value: "https://internal.example.com/dashboard" },
    });
    // 選取第一張來自 images/ 的圖片
    const firstImg = AVAILABLE_IMAGES[0];
    fireEvent.click(screen.getByRole("button", { name: firstImg.label }));
    fireEvent.click(screen.getByRole("button", { name: "新增卡片" }));

    expect(screen.getByText("我的內部測試平台")).toBeInTheDocument();
    expect(screen.getByAltText("我的內部測試平台")).toHaveAttribute("src", firstImg.url);
  });
});
