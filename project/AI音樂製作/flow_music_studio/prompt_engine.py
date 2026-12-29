"""Lyria 提示詞組裝、Dos & Don'ts 檢核、歌詞格式化與精修指令引擎（純函數，不含 GUI）。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import LyricSection, PromptConfig

ARTIST_STYLE_PATTERN = re.compile(
    r"\b(in the style of|sounds like|style of)\s+[A-Z][a-zA-Z]+", re.IGNORECASE
)
BPM_NUMBER_PATTERN = re.compile(r"\b(\d{2,3})\s*BPM\b", re.IGNORECASE)
SONG_WORD_PATTERN = re.compile(r"\bsong\b", re.IGNORECASE)


@dataclass
class ValidationItem:
    """提示詞檢核單項結果。"""

    level: str  # "ok" | "warn"
    message: str


def _join_clean(parts: list[str], sep: str = ", ") -> str:
    return sep.join(p.strip() for p in parts if p and p.strip())


def build_prompt(config: PromptConfig, input_mode: str = "text", reference_note: str = "") -> str:
    """依據 6 要素設定與格式模式組裝 Google Flow Music / Lyria 提示詞。"""
    genre_part = _join_clean([config.genre, config.genre_extra], " ")
    mood_parts = list(config.moods)
    if config.mood_extra.strip():
        mood_parts.append(config.mood_extra.strip())
    mood_text = _join_clean(mood_parts)

    inst_parts = list(config.instruments)
    if config.instrument_extra.strip():
        inst_parts.append(config.instrument_extra.strip())
    inst_text = _join_clean(inst_parts)

    mix_parts = list(config.mix_options)
    if config.structure_extra.strip():
        mix_parts.append(config.structure_extra.strip())
    mix_text = _join_clean(mix_parts)

    # 快速原型格式
    if config.format_mode == "quick":
        prefix = _join_clean([genre_part, f"({mood_text})" if mood_text else ""], " ")
        if not prefix:
            prefix = "Background music"
        chunks = [prefix]
        if inst_text:
            chunks.append(f"with {inst_text}")
        if config.bpm > 0:
            chunks.append(f"at {config.bpm} BPM")
        if config.is_instrumental:
            chunks.append("instrumental only, no vocals")
        else:
            vocal_desc = config.vocal_style.strip() or "expressive vocals"
            chunks.append(f"with {vocal_desc}")
        if reference_note.strip() and input_mode != "text":
            chunks.append(f"inspired by {reference_note.strip()}")
        return _join_clean(chunks, ", ") + "."

    # 進階精準 6 要素格式
    sentences: list[str] = []
    if genre_part:
        sentences.append(f"{genre_part}.")
    if mood_text:
        sentences.append(f"{mood_text.capitalize()} mood and atmosphere.")
    if config.bpm > 0:
        if config.rhythm.strip():
            sentences.append(f"Tempo around {config.bpm} BPM with {config.rhythm.strip()}.")
        else:
            sentences.append(f"Tempo around {config.bpm} BPM.")
    if inst_text:
        sentences.append(f"Instrumentation includes {inst_text}.")
    if config.is_instrumental:
        sentences.append("Vocals: instrumental only, no vocals.")
    else:
        vocal_bits = [config.vocal_style.strip() or "clear expressive vocals"]
        if config.vocal_language.strip():
            vocal_bits.append(f"sung in {config.vocal_language.strip()}")
        if config.vocal_harmonies:
            vocal_bits.append("with subtle vocal harmonies in the chorus")
        sentences.append(f"Vocals: {_join_clean(vocal_bits, ', ')}.")
    if mix_text:
        sentences.append(f"Production/Mix: {mix_text}.")
    if input_mode == "audio" and reference_note.strip():
        sentences.append(
            f"Audio Reference: build the arrangement around the uploaded melody/riff ({reference_note.strip()})."
        )
    elif input_mode == "image" and reference_note.strip():
        sentences.append(
            f"Visual Reference: match the mood, lighting, and color tone of the reference image ({reference_note.strip()})."
        )

    return " ".join(sentences)


def validate_prompt(prompt_text: str, is_instrumental: bool) -> list[ValidationItem]:
    """檢查提示詞是否符合 Lyria 黃金守則（Dos & Don'ts）。"""
    items: list[ValidationItem] = []
    text = prompt_text.strip()
    if not text:
        return [ValidationItem("warn", "提示詞目前為空，請先選擇要素或輸入描述。")]

    bpm_match = BPM_NUMBER_PATTERN.search(text)
    if bpm_match:
        items.append(ValidationItem("ok", f"已指定精準速度：{bpm_match.group(1)} BPM"))
    else:
        items.append(ValidationItem("warn", "建議加入具體數字 BPM（例如 82 BPM / 115 BPM）。"))

    lower = text.lower()
    if is_instrumental:
        if "instrumental" in lower or "no vocals" in lower:
            items.append(ValidationItem("ok", "已標記純演奏（instrumental / no vocals）。"))
        else:
            items.append(
                ValidationItem("warn", "純配樂模式建議結尾加上 instrumental only, no vocals。")
            )
        if SONG_WORD_PATTERN.search(text):
            items.append(
                ValidationItem(
                    "warn",
                    "純配樂提示詞出現 'song'，建議改用 'background track' 或 'score' 避免誤生人聲。",
                )
            )
    else:
        items.append(ValidationItem("ok", "含人聲模式：建議搭配「歌詞編輯」分頁提供段落結構。"))

    if ARTIST_STYLE_PATTERN.search(text):
        items.append(
            ValidationItem(
                "warn",
                "偵測到疑似指名歌手/作曲家寫法（in the style of...），建議改描述編曲元素與樂器質感。",
            )
        )

    return items


def auto_fix_prompt(prompt_text: str, is_instrumental: bool, fallback_bpm: int = 96) -> str:
    """一鍵修正純配樂常見問題（替換 song、補齊 no vocals 與 BPM）。"""
    fixed = prompt_text.strip()
    if not fixed:
        return fixed

    if is_instrumental:
        fixed = re.sub(r"\bsong\b", "background track", fixed, flags=re.IGNORECASE)
        lower = fixed.lower()
        if "no vocals" not in lower:
            if not fixed.endswith((".", "!", "?")):
                fixed += "."
            fixed += " Instrumental only, no vocals."

    if not BPM_NUMBER_PATTERN.search(fixed) and fallback_bpm > 0:
        if not fixed.endswith((".", "!", "?")):
            fixed += "."
        fixed += f" Tempo around {fallback_bpm} BPM."

    return fixed


def format_lyrics(sections: list[LyricSection], include_tags: bool = True, include_notes: bool = True) -> str:
    """將結構化段落格式化為可複製貼上的完整歌詞文字。"""
    blocks: list[str] = []
    for sec in sections:
        header = sec.tag.strip() or "[Section]"
        lines: list[str] = []
        if include_tags:
            if include_notes and sec.note.strip():
                lines.append(f"{header} ({sec.note.strip()})")
            else:
                lines.append(header)
        if sec.text.strip():
            lines.append(sec.text.strip())
        if lines:
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def compute_lyric_stats(sections: list[LyricSection]) -> tuple[int, int, int]:
    """回傳 (段落數, 總行數, 總字數/字元數)。"""
    section_count = len(sections)
    line_count = 0
    char_count = 0
    for sec in sections:
        for line in sec.text.splitlines():
            stripped = line.strip()
            if stripped:
                line_count += 1
                char_count += len(stripped.replace(" ", ""))
    return section_count, line_count, char_count


def build_lyric_followup_command(
    action: str, section_tag: str, target_language: str = "English", mood_note: str = ""
) -> tuple[str, str]:
    """產生 Lyria 4 跨輪歌詞操作指令：(英文指令, 中文說明)。"""
    clean_tag = section_tag.strip("[] ") or "Verse 2"
    mood_desc = mood_note.strip() or "a softer, more reflective tone"
    if action == "translate":
        en = (
            f"Translate the lyrics in {clean_tag} into {target_language}, "
            "keeping the original melody, vocal delivery, and backing arrangement intact."
        )
        zh = f"將 {clean_tag} 歌詞翻譯為 {target_language}，同時保留原旋律、唱法與伴奏編曲。"
        return en, zh

    en = (
        f"Rewrite the lyrics in {clean_tag} into {mood_desc}, "
        "keeping the rest of the track and instrumentation locked."
    )
    zh = f"將 {clean_tag} 歌詞改寫為「{mood_desc}」，其餘段落與樂器編曲保持不變。"
    return en, zh


def build_remix_command(
    preset_type: str,
    from_vocal: str = "",
    to_vocal: str = "",
    from_instrument: str = "",
    to_instrument: str = "",
    start_time: str = "",
    end_time: str = "",
    target_section: str = "",
    target_genre: str = "",
    custom_note: str = "",
) -> tuple[str, str]:
    """組合對話式 AI 製作人精修指令：(英文指令, 中文對照)。"""
    if preset_type == "swap":
        fv = from_vocal.strip() or "female"
        tv = to_vocal.strip() or "male"
        fi = from_instrument.strip() or "acoustic guitar"
        ti = to_instrument.strip() or "smooth jazz saxophone"
        en = f"Change the vocalist from {fv} to {tv} and swap the {fi} for a {ti}."
        zh = f"將主唱從 {fv} 改為 {tv}，並把 {fi} 換成 {ti}。"
    elif preset_type == "time_range":
        sec = target_section.strip() or "bridge"
        st = start_time.strip() or "1:15"
        et = end_time.strip() or "1:45"
        fi = from_instrument.strip() or "drums"
        ti = to_instrument.strip() or "solo cello"
        lock = custom_note.strip() or "Keep the rest of the track locked."
        en = f"In the {sec} from {st} to {et}, strip back the {fi} and add a {ti}. {lock}"
        zh = f"在 {st}～{et} 的 {sec} 段落抽離 {fi} 並加入 {ti}，其餘保持不變。"
    elif preset_type == "mix_punch":
        fi = from_instrument.strip() or "bass"
        ti = to_instrument.strip() or "snare drum"
        en = f"Make the {fi} punchier and slightly tighten the {ti} transient."
        zh = f"讓 {fi} 更有彈性，並把 {ti} 的瞬態顆粒收得更俐落。"
    elif preset_type == "genre_flip":
        sec = target_section.strip() or "acoustic chorus"
        tg = target_genre.strip() or "high-energy synthwave breakdown"
        note = custom_note.strip() or "keeping the original melody"
        en = f"Flip this {sec} into a {tg}, {note}."
        zh = f"保留原旋律，將 {sec} 翻轉為 {tg}。"
    elif preset_type == "stem_rewrite":
        sec = target_section.strip() or "verse two"
        tg = target_genre.strip() or "a softer, reflective melody"
        en = f"Isolate the vocal stem and rewrite {sec} into {tg}."
        zh = f"獨立取出人聲分軌，並將 {sec} 改寫為 {tg}。"
    else:
        en = custom_note.strip() or "Tighten the overall mix and leave more room for voiceover."
        zh = "自訂精修指令。"

    return en.strip(), zh.strip()


def build_combined_export_text(
    project_name: str,
    prompt_text: str,
    lyrics_text: str,
    input_mode: str = "text",
    reference_note: str = "",
) -> str:
    """組合可直接貼上或匯出為 TXT/MD 的完整創作包文字。"""
    lines = [
        f"# {project_name}",
        "",
        "## Google Flow Music Prompt",
        prompt_text.strip() or "(尚未產生提示詞)",
        "",
    ]
    if lyrics_text.strip():
        lines.extend(["## Lyrics", lyrics_text.strip(), ""])
    if input_mode != "text" or reference_note.strip():
        lines.extend(
            [
                "## Input Mode & Reference",
                f"- Mode: {input_mode}",
                f"- Note: {reference_note.strip() or '(無)'}",
                "",
            ]
        )
    lines.extend(
        [
            "## Post-Production Mix Tip",
            "- 若匯入 DaVinci Resolve / Premiere / CapCut 搭配旁白，建議匯出 Stems 分軌並將主旋律/鼓組壓低 -4 ~ -6 dB。",
        ]
    )
    return "\n".join(lines)
