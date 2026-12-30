/**
 * 自動掃描專案根目錄 `images/` 下所有圖片（含子資料夾），供內建 28 張卡片與新增自訂卡片選擇使用。
 * 使用 Vite `import.meta.glob` 確保開發模式與正式打包皆能正確解析圖片路徑。
 */

export interface GalleryImageItem {
  /** 穩定的相對路徑識別鍵（例如 `images/1_AI創作與多媒體生成/Gemini_應用程式.png`），適合存於 localStorage */
  path: string;
  /** Vite 編譯後可直接使用於 <img src={url} /> 的網址 */
  url: string;
  /** 顯示用短名稱（不含副檔名） */
  label: string;
  /** 所屬子資料夾名稱 */
  folder: string;
}

const RAW_IMAGE_MODULES = import.meta.glob<string>(
  "../../images/**/*.{png,jpg,jpeg,webp,gif,svg}",
  { eager: true, import: "default" }
);

function normalizeImagePath(rawKey: string): string {
  return rawKey.replace(/^(\.\.\/)+/, "").replace(/\\/g, "/");
}

function buildGalleryImages(): GalleryImageItem[] {
  const items: GalleryImageItem[] = Object.entries(RAW_IMAGE_MODULES).map(([rawKey, url]) => {
    const normalized = normalizeImagePath(rawKey);
    const parts = normalized.split("/");
    const fileName = parts[parts.length - 1] ?? normalized;
    const folder = parts.length >= 3 ? parts[1] : "images";
    const label = fileName.replace(/\.[^.]+$/, "").replace(/_/g, " ");
    return { path: normalized, url, label, folder };
  });

  items.sort((a, b) => a.path.localeCompare(b.path, "zh-Hant"));
  return items;
}

export const AVAILABLE_IMAGES: GalleryImageItem[] = buildGalleryImages();

const IMAGE_URL_BY_PATH = new Map<string, string>(
  AVAILABLE_IMAGES.map((item) => [item.path, item.url])
);

/** 將相對路徑 `images/...` 解析為可渲染的圖片 URL */
export function resolveCardImage(imagePath?: string): string | undefined {
  if (!imagePath) return undefined;
  const normalized = normalizeImagePath(imagePath.trim());
  return IMAGE_URL_BY_PATH.get(normalized);
}
