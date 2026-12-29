"""Record / Lyrics / Style / Remix 四大本機資料夾資料庫讀寫與匯出模組。"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from models import MusicProject

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
DEFAULT_PRESETS_PATH = APP_DIR / "data" / "default_presets.json"

DB_FOLDERS: dict[str, Path] = {
    "Record": ROOT_DIR / "Record",
    "Lyrics": ROOT_DIR / "Lyrics",
    "Style": ROOT_DIR / "Style",
    "Remix": ROOT_DIR / "Remix",
}


def ensure_db_folders() -> dict[str, Path]:
    """確保 Record / Lyrics / Style / Remix 四個資料庫資料夾皆存在。"""
    for folder in DB_FOLDERS.values():
        folder.mkdir(parents=True, exist_ok=True)
    return DB_FOLDERS


def sanitize_filename(name: str, fallback: str = "untitled") -> str:
    """清理檔名中的 Windows 不合法字元。"""
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", name.strip())
    cleaned = cleaned.strip(" ._")
    return cleaned or fallback


def now_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_json_file(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"JSON 根層必須為物件：{path.name}")
    return data


def save_json_file(path: Path, data: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def load_default_options() -> dict[str, Any]:
    """讀取 Lyria 6 要素預設選項字典。"""
    return load_json_file(DEFAULT_PRESETS_PATH)


def list_db_entries(db_name: str) -> list[Path]:
    """列出指定資料庫資料夾內所有 .json 項目（依檔名排序）。"""
    ensure_db_folders()
    folder = DB_FOLDERS[db_name]
    return sorted(folder.glob("*.json"), key=lambda p: p.name.lower())


def save_db_entry(db_name: str, entry_name: str, data: dict[str, Any]) -> Path:
    """儲存一筆 JSON 資料至指定資料庫資料夾。"""
    ensure_db_folders()
    folder = DB_FOLDERS[db_name]
    filename = f"{sanitize_filename(entry_name, db_name.lower())}.json"
    return save_json_file(folder / filename, data)


def save_project_record(project: MusicProject, custom_path: Path | None = None) -> Path:
    """儲存專案紀錄至 Record/ 或使用者指定路徑。"""
    project.updated_at = now_timestamp()
    if custom_path is not None:
        return save_json_file(custom_path, project.to_dict())
    return save_db_entry("Record", project.project_name, project.to_dict())


def load_project_record(path: Path) -> MusicProject:
    data = load_json_file(path)
    return MusicProject.from_dict(data)


def export_text_file(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        f.write(content)
    return path
