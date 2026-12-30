/**
 * 新增 / 編輯自訂功能卡片表單彈窗。
 * 遵循 AGENTS.md：驗證 URL 僅允許 http:// 或 https://，圖示限定使用白名單圖示庫。
 */
import { useEffect, useState, type FormEvent } from "react";
import { ImageOff, Plus, X } from "lucide-react";
import { SERVICE_CATEGORIES } from "../../data/googleServices";
import { ICON_OPTIONS, resolveIcon } from "../../data/iconRegistry";
import { AVAILABLE_IMAGES } from "../../data/imageRegistry";
import type { CardFormPayload } from "../../hooks/useCustomCards";
import type { GoogleServiceCard, ServiceCategoryId } from "../../types/workspace";

interface AddCardModalProps {
  open: boolean;
  editingCard: GoogleServiceCard | null;
  defaultCategory?: ServiceCategoryId;
  onClose: () => void;
  onSave: (payload: CardFormPayload, editingId?: string) => void;
}

export function AddCardModal({
  open,
  editingCard,
  defaultCategory = "custom",
  onClose,
  onSave,
}: AddCardModalProps) {
  const [name, setName] = useState("");
  const [category, setCategory] = useState<ServiceCategoryId>(defaultCategory);
  const [tierBadge, setTierBadge] = useState("自訂");
  const [url, setUrl] = useState("https://");
  const [features, setFeatures] = useState("");
  const [iconName, setIconName] = useState("Sparkles");
  const [imagePath, setImagePath] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    if (editingCard) {
      setName(editingCard.name);
      setCategory(editingCard.category);
      setTierBadge(editingCard.tierBadge);
      setUrl(editingCard.url);
      setFeatures(editingCard.features);
      setIconName(editingCard.iconName);
      setImagePath(editingCard.imagePath ?? "");
    } else {
      setName("");
      setCategory(defaultCategory);
      setTierBadge("自訂");
      setUrl("https://");
      setFeatures("");
      setIconName("Sparkles");
      setImagePath("");
    }
    setError(null);
  }, [open, editingCard, defaultCategory]);

  if (!open) return null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    try {
      onSave(
        {
          name,
          category,
          tierBadge,
          url,
          features,
          iconName,
          imagePath: imagePath || undefined,
        },
        editingCard?.id
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "儲存失敗，請檢查輸入內容。");
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={editingCard ? "編輯自訂功能卡片" : "新增功能卡片"}
    >
      <div className="w-full max-w-2xl rounded-2xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] shadow-2xl max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] dark:border-[#262B36] px-5 py-4 shrink-0">
          <div className="flex items-center gap-2">
            <Plus className="h-4 w-4 text-blue-500" />
            <h2 className="text-sm font-semibold">
              {editingCard ? "編輯功能卡片" : "新增自訂功能卡片"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gray-400 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-3.5 text-xs overflow-y-auto">
          <div>
            <label className="block font-medium mb-1">卡片名稱 *</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="例如：Google Cloud Console / Notion / 內部測試平台"
              className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block font-medium mb-1">所屬分類</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as ServiceCategoryId)}
                className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 focus:border-blue-500 focus:outline-none"
              >
                {SERVICE_CATEGORIES.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium mb-1">方案 / 標籤徽章</label>
              <input
                type="text"
                value={tierBadge}
                onChange={(e) => setTierBadge(e.target.value)}
                placeholder="例如：免費 / Pro 進階 / 自訂"
                className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block font-medium mb-1">目標網址 (URL) *</label>
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://console.cloud.google.com/"
              className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 font-mono focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block font-medium mb-1">功能細項說明</label>
            <textarea
              rows={3}
              value={features}
              onChange={(e) => setFeatures(e.target.value)}
              placeholder="簡述此工具的主要用途與功能特色..."
              className="w-full resize-none rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block font-medium mb-1.5">選擇圖示</label>
            <div className="grid grid-cols-4 sm:grid-cols-8 gap-1.5">
              {ICON_OPTIONS.map((opt) => {
                const Icon = resolveIcon(opt.name);
                const selected = iconName === opt.name;
                return (
                  <button
                    key={opt.name}
                    type="button"
                    title={opt.label}
                    onClick={() => setIconName(opt.name)}
                    className={`flex flex-col items-center justify-center rounded-lg border p-2 transition-colors cursor-pointer ${
                      selected
                        ? "border-blue-500 bg-blue-500/15 text-blue-500"
                        : "border-gray-200 dark:border-[#262B36] hover:bg-gray-100 dark:hover:bg-[#1B1F27]"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </button>
                );
              })}
            </div>
          </div>

          {/* 選擇圖片（自動讀取 images/ 下所有圖片） */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="font-medium">
                選擇圖片（讀取 images/ 共 {AVAILABLE_IMAGES.length} 張）
              </label>
              {imagePath && (
                <button
                  type="button"
                  onClick={() => setImagePath("")}
                  className="text-[11px] text-gray-500 hover:text-red-500 underline cursor-pointer"
                >
                  清除選擇
                </button>
              )}
            </div>
            <div className="grid grid-cols-3 sm:grid-cols-5 gap-2 max-h-48 overflow-y-auto rounded-lg border border-gray-200 dark:border-[#262B36] bg-gray-50/70 dark:bg-[#0B0D11] p-2">
              <button
                type="button"
                onClick={() => setImagePath("")}
                className={`flex flex-col items-center justify-center gap-1 rounded-lg border p-2 text-[10px] transition-colors cursor-pointer ${
                  imagePath === ""
                    ? "border-blue-500 bg-blue-500/15 text-blue-500 font-medium"
                    : "border-gray-200 dark:border-[#262B36] text-gray-500 hover:bg-gray-100 dark:hover:bg-[#1B1F27]"
                }`}
              >
                <ImageOff className="h-6 w-6 opacity-70" />
                <span>不使用圖片</span>
              </button>
              {AVAILABLE_IMAGES.map((img) => {
                const selected = imagePath === img.path;
                return (
                  <button
                    key={img.path}
                    type="button"
                    title={`${img.folder} / ${img.label}`}
                    onClick={() => setImagePath(img.path)}
                    className={`flex flex-col items-center gap-1 rounded-lg border p-1.5 transition-colors cursor-pointer ${
                      selected
                        ? "border-blue-500 bg-blue-500/15 ring-1 ring-blue-500"
                        : "border-gray-200 dark:border-[#262B36] hover:border-blue-400"
                    }`}
                  >
                    <img
                      src={img.url}
                      alt=""
                      loading="lazy"
                      className="h-12 w-12 rounded-md object-cover"
                    />
                    <span className="w-full truncate text-center text-[10px] text-gray-700 dark:text-gray-300">
                      {img.label}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {error && <p className="text-red-500 font-medium">{error}</p>}

          <div className="flex justify-end gap-2 pt-2 border-t border-[#E5E7EB] dark:border-[#262B36]">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-gray-300 dark:border-[#262B36] px-4 py-1.5 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
            >
              取消
            </button>
            <button
              type="submit"
              className="rounded-lg bg-blue-600 px-4 py-1.5 font-medium text-white hover:bg-blue-700 cursor-pointer"
            >
              {editingCard ? "儲存變更" : "新增卡片"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
