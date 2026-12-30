/**
 * Google Cloud OAuth 憑證與 API Key 設定彈窗。
 * [憑證設定位置] 使用者在此貼上 Client ID / API Key / Gemini API Key（存於 localStorage）。
 */
import { useEffect, useState, type FormEvent } from "react";
import { KeyRound, ShieldCheck, X } from "lucide-react";
import type { WorkspaceCredentials } from "../../types/workspace";

interface SettingsModalProps {
  open: boolean;
  credentials: WorkspaceCredentials;
  demoMode: boolean;
  onClose: () => void;
  onSaveCredentials: (creds: WorkspaceCredentials) => void;
  onToggleDemoMode: (enabled: boolean) => void;
}

export function SettingsModal({
  open,
  credentials,
  demoMode,
  onClose,
  onSaveCredentials,
  onToggleDemoMode,
}: SettingsModalProps) {
  const [clientId, setClientId] = useState(credentials.clientId);
  const [apiKey, setApiKey] = useState(credentials.apiKey);
  const [geminiApiKey, setGeminiApiKey] = useState(credentials.geminiApiKey);

  useEffect(() => {
    if (!open) return;
    setClientId(credentials.clientId);
    setApiKey(credentials.apiKey);
    setGeminiApiKey(credentials.geminiApiKey);
  }, [open, credentials]);

  if (!open) return null;

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    onSaveCredentials({
      clientId: clientId.trim(),
      apiKey: apiKey.trim(),
      geminiApiKey: geminiApiKey.trim(),
    });
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Google Cloud 憑證與環境設定"
    >
      <div className="w-full max-w-lg rounded-2xl border border-[#E5E7EB] dark:border-[#262B36] bg-white dark:bg-[#13161C] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E5E7EB] dark:border-[#262B36] px-5 py-4">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-blue-500" />
            <h2 className="text-sm font-semibold">Google Cloud 憑證與環境設定</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-gray-400 hover:bg-gray-100 dark:hover:bg-[#1B1F27] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          <div className="flex items-center justify-between rounded-xl border border-blue-500/30 bg-blue-500/5 p-3">
            <div>
              <p className="font-semibold">載入模擬測試資料 (Demo Mode)</p>
              <p className="text-[11px] text-gray-500 dark:text-[#9CA3AF] mt-0.5">
                尚未設定 API 金鑰時，開啟此模式可預覽完整介面與互動效果
              </p>
            </div>
            <input
              type="checkbox"
              checked={demoMode}
              onChange={(e) => onToggleDemoMode(e.target.checked)}
              className="h-4 w-4 accent-blue-600 cursor-pointer"
            />
          </div>

          <div>
            <label className="block font-medium mb-1">
              Google Cloud OAuth 2.0 Client ID
            </label>
            <input
              type="text"
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              placeholder="xxxxxxxxxxxx-xxxxxxxxxxxxxxxx.apps.googleusercontent.com"
              className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 font-mono focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block font-medium mb-1">
              Google Cloud API Key（供 gapi 使用，選填）
            </label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="AIzaSy..."
              className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 font-mono focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block font-medium mb-1">
              Gemini API Key（Google AI Studio，供「一鍵整理今日重點」使用）
            </label>
            <input
              type="password"
              value={geminiApiKey}
              onChange={(e) => setGeminiApiKey(e.target.value)}
              placeholder="AIzaSy..."
              className="w-full rounded-lg border border-gray-300 dark:border-[#262B36] bg-gray-50 dark:bg-[#0B0D11] px-3 py-2 font-mono focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="flex items-start gap-2 rounded-lg bg-gray-100 dark:bg-[#1B1F27] p-3 text-[11px] text-gray-600 dark:text-[#9CA3AF]">
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-500 mt-0.5" />
            <p className="leading-relaxed">
              以上設定僅保存於您的本機瀏覽器 localStorage；OAuth Access Token
              只存在記憶體中，關閉分頁即自動清除。請於 Google Cloud Console 設定 Authorized
              JavaScript Origins（如 http://localhost:5173）。
            </p>
          </div>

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
              儲存設定
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
