"""FlowMusic Prompt & Lyrics Studio 核心資料模型。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PromptConfig:
    """Lyria 黃金 6 要素提示詞設定。"""

    format_mode: str = "structured"  # "quick" | "structured"
    genre: str = "Uplifting corporate tech-electronic"
    genre_extra: str = "background music"
    moods: list[str] = field(default_factory=lambda: ["Innovative", "Uplifting"])
    mood_extra: str = ""
    instruments: list[str] = field(
        default_factory=lambda: ["Muted electric guitar plucks", "Optimistic marimba"]
    )
    instrument_extra: str = ""
    bpm: int = 115
    rhythm: str = "tight modern electronic percussion"
    is_instrumental: bool = True
    vocal_style: str = ""
    vocal_language: str = "繁體中文 (Traditional Chinese)"
    vocal_harmonies: bool = False
    mix_options: list[str] = field(
        default_factory=lambda: [
            "clean modern mix leaving generous mid-range space for voiceover"
        ]
    )
    structure_extra: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PromptConfig":
        return cls(
            format_mode=str(data.get("format_mode", "structured")),
            genre=str(data.get("genre", "")),
            genre_extra=str(data.get("genre_extra", "")),
            moods=[str(x) for x in data.get("moods", [])],
            mood_extra=str(data.get("mood_extra", "")),
            instruments=[str(x) for x in data.get("instruments", [])],
            instrument_extra=str(data.get("instrument_extra", "")),
            bpm=int(data.get("bpm", 96) or 96),
            rhythm=str(data.get("rhythm", "")),
            is_instrumental=bool(data.get("is_instrumental", True)),
            vocal_style=str(data.get("vocal_style", "")),
            vocal_language=str(data.get("vocal_language", "繁體中文 (Traditional Chinese)")),
            vocal_harmonies=bool(data.get("vocal_harmonies", False)),
            mix_options=[str(x) for x in data.get("mix_options", [])],
            structure_extra=str(data.get("structure_extra", "")),
        )


@dataclass
class LyricSection:
    """單一歌曲段落與歌詞內容。"""

    tag: str = "[Verse 1]"
    note: str = ""
    text: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"tag": self.tag, "note": self.note, "text": self.text}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LyricSection":
        return cls(
            tag=str(data.get("tag", "[Verse 1]")),
            note=str(data.get("note", "")),
            text=str(data.get("text", "")),
        )


@dataclass
class MusicProject:
    """完整音樂創作專案狀態（可存入 Record/ 資料庫）。"""

    project_name: str = "未命名音樂專案"
    updated_at: str = ""
    input_mode: str = "text"  # "text" | "audio" | "image"
    reference_audio_path: str = ""
    reference_image_path: str = ""
    reference_note: str = ""
    prompt_config: PromptConfig = field(default_factory=PromptConfig)
    manual_prompt_locked: bool = False
    manual_prompt_text: str = ""
    lyrics_language: str = "繁體中文 (Traditional Chinese)"
    lyric_sections: list[LyricSection] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_name": self.project_name,
            "updated_at": self.updated_at,
            "input_mode": self.input_mode,
            "reference_audio_path": self.reference_audio_path,
            "reference_image_path": self.reference_image_path,
            "reference_note": self.reference_note,
            "prompt_config": self.prompt_config.to_dict(),
            "manual_prompt_locked": self.manual_prompt_locked,
            "manual_prompt_text": self.manual_prompt_text,
            "lyrics_language": self.lyrics_language,
            "lyric_sections": [s.to_dict() for s in self.lyric_sections],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MusicProject":
        raw_sections = data.get("lyric_sections", [])
        return cls(
            project_name=str(data.get("project_name", "未命名音樂專案")),
            updated_at=str(data.get("updated_at", "")),
            input_mode=str(data.get("input_mode", "text")),
            reference_audio_path=str(data.get("reference_audio_path", "")),
            reference_image_path=str(data.get("reference_image_path", "")),
            reference_note=str(data.get("reference_note", "")),
            prompt_config=PromptConfig.from_dict(data.get("prompt_config", {})),
            manual_prompt_locked=bool(data.get("manual_prompt_locked", False)),
            manual_prompt_text=str(data.get("manual_prompt_text", "")),
            lyrics_language=str(data.get("lyrics_language", "繁體中文 (Traditional Chinese)")),
            lyric_sections=[LyricSection.from_dict(s) for s in raw_sections if isinstance(s, dict)],
        )
