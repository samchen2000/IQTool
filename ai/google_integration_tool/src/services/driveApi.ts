/**
 * Google Drive API v3 服務：讀取最近編輯檔案與即時關鍵字搜尋。
 */
import type { DriveFileItem } from "../types/workspace";
import { WorkspaceApiError, normalizeCaughtError, normalizeHttpError } from "./apiErrors";

interface RawDriveFile {
  id: string;
  name: string;
  mimeType: string;
  modifiedTime?: string;
  webViewLink?: string;
}

export async function fetchDriveFiles(
  accessToken: string,
  searchQuery = "",
  pageSize = 6
): Promise<DriveFileItem[]> {
  const escaped = searchQuery.trim().replace(/\\/g, "\\\\").replace(/'/g, "\\'");
  const q = escaped ? `trashed = false and name contains '${escaped}'` : "trashed = false";

  const params = new URLSearchParams({
    pageSize: String(pageSize),
    orderBy: "modifiedTime desc",
    q,
    fields: "files(id,name,mimeType,modifiedTime,webViewLink)",
  });

  try {
    const res = await fetch(
      `https://www.googleapis.com/drive/v3/files?${params.toString()}`,
      { headers: { Authorization: `Bearer ${accessToken}` } }
    );
    if (!res.ok) {
      throw new WorkspaceApiError(await normalizeHttpError(res, "Google Drive"));
    }
    const data = (await res.json()) as { files?: RawDriveFile[] };
    return (data.files ?? []).map((f) => ({
      id: f.id,
      name: f.name,
      mimeType: f.mimeType,
      modifiedTime: f.modifiedTime ?? "",
      webViewLink: f.webViewLink ?? `https://drive.google.com/file/d/${f.id}/view`,
    }));
  } catch (err) {
    throw new WorkspaceApiError(normalizeCaughtError(err, "Google Drive"));
  }
}
