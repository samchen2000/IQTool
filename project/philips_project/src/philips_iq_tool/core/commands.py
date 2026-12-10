"""IQ & camera light command catalog, examples, and safety guards."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class CommandSpec:
    """Specification for a single interactive serial command."""

    key: str
    syntax: str
    category: str
    summary: str
    description: str
    examples: tuple[str, ...]
    warning: str = ""

    def format_help_text(self) -> str:
        """Render the '說明 / 常用範例' text displayed in the command help box."""
        lines: list[str] = [
            f"【指令語法】 {self.syntax}",
            f"【分類】 {self.category}",
            "",
            "【說明】",
            self.description,
            "",
            "【常用範例】",
        ]
        for ex in self.examples:
            lines.append(f"  • {ex}")
        if self.warning:
            lines.extend(["", "【注意事項 / 警告】", self.warning])
        return "\n".join(lines)


AWB_MODEL_WARNING = (
    "ian.color_temp.disable: true 對各 AWB 模式的影響：\n"
    "• model = 3 (fixed_ct，目前預設)：無副作用，且必須關閉，"
    "否則 IAN 每幀都會覆蓋 ct 導致 CCM 失效。\n"
    "• model = 2 (zone) + export_ct: true：無副作用，且建議關閉，"
    "由 AWB 自己發布 ct 給 ACC（CCM / Saturation / LSC），避免與 IAN 互搶 ct。\n"
    "• model = 0 (gray_world)：AWB 本身正常運作，但因 model 0 不會輸出 ct，"
    "關掉 IAN CT 後 ACC 就沒有動態色溫可查表。\n"
    "• ⚠️ model = 1 (ct_index)：唯一會出問題的模式！"
    "model 1 強依賴 IAN 產生的 rg_bg.range / rg / bg，"
    '初始化時有 assert(esp_ipa_has_var(ipa, "rg_bg.range"))，'
    "若切換 iq_awb model 1 會直接觸發 assert 當機！"
)


COMMAND_CATALOG: tuple[CommandSpec, ...] = (
    CommandSpec(
        key="iq_status",
        syntax="iq_status",
        category="狀態查詢",
        summary="查看目前 IPA 狀態、各模組開關、即時曝光/Gain、覆寫值與 5×5 AE 亮度矩陣",
        description="查看目前 IPA 狀態、各模組開關、即時曝光/Gain、覆寫值與 5×5 AE 亮度矩陣。",
        examples=("iq_status",),
    ),
    CommandSpec(
        key="iq_ae_get",
        syntax="iq_ae_get",
        category="AE / AGC",
        summary="列出目前 RAM 中的所有 AGC/AE 參數",
        description="列出目前 RAM 中的所有 AGC/AE 參數，方便確認調整前後數值。",
        examples=("iq_ae_get",),
    ),
    CommandSpec(
        key="iq_ae_set",
        syntax="iq_ae_set <key> <val>...",
        category="AE / AGC",
        summary="即時修改 AGC 參數（target/low/high、fn0/fm0/delay、flicker、mode、hl_*、log）",
        description=(
            "即時修改 AGC 參數（改 target 時若未指定 low/high 且超出範圍會自動平移 band）：\n"
            "• target / low / high：目標亮度與容忍區間\n"
            "• fn0 / fm0 / delay：收斂阻尼係數與延遲幀數\n"
            "• flicker：抗閃爍模式（可選 full / part / none）\n"
            "• mode：測光模式（可選 avg / highlight / lowlight / thresh）\n"
            "• hl_lo / hl_hi / hl_w / hl_off：高光抑制相關參數\n"
            "• log：開啟即時 AE 收斂 IQ_AE: 串口 log（1 開啟，0 關閉）"
        ),
        examples=(
            "iq_ae_set target 85 low 75 high 95",
            "iq_ae_set fn0 0.25 fm0 0.30 delay 3",
            "iq_ae_set flicker none",
            "iq_ae_set mode highlight",
            "iq_ae_set hl_lo 119 hl_hi 202 hl_w 2 hl_off 0",
            "iq_ae_set log 1",
            "iq_ae_set log 0",
        ),
    ),
    CommandSpec(
        key="iq_ae_weight",
        syntax="iq_ae_weight <uniform|center|25 個整數>",
        category="AE / AGC",
        summary="設定 5×5 測光權重（uniform / center / 25 個 0..255 整數）",
        description=(
            "設定 5×5 測光權重：可選擇內建 uniform（均勻）、"
            "center（中央加權），或輸入 25 個整數（範圍 0..255）。"
        ),
        examples=(
            "iq_ae_weight uniform",
            "iq_ae_weight center",
            "iq_ae_weight 1 1 1 1 1 1 2 2 2 1 1 2 4 2 1 1 2 2 2 1 1 1 1 1 1",
        ),
    ),
    CommandSpec(
        key="iq_ae_dump",
        syntax="iq_ae_dump",
        category="AE / AGC",
        summary="將目前調整好的 AE 參數印成可直接貼回 gc2607_default.json 的 JSON",
        description=(
            "將目前調整好的 AE 參數印成可直接貼回 "
            'gc2607_default.json 的 "agc": { ... } JSON 格式。'
        ),
        examples=("iq_ae_dump",),
    ),
    CommandSpec(
        key="iq_exp",
        syntax="iq_exp [val|0xhex|auto]",
        category="曝光 / Gain",
        summary="讀取或手動鎖定曝光行數（會暫停 AGC），或恢復 auto",
        description=(
            "讀取或手動鎖定曝光行數（手動設定時會暫停 AGC），"
            "支援十進位或 0x 十六進位；輸入 iq_exp auto 可恢復 AGC。"
        ),
        examples=(
            "iq_exp",
            "iq_exp 0x0537",
            "iq_exp auto",
        ),
    ),
    CommandSpec(
        key="iq_gain",
        syntax="iq_gain [idx|auto]",
        category="曝光 / Gain",
        summary="讀取或手動鎖定 Gain LUT index (0..max)，或恢復 auto",
        description="讀取或手動鎖定 Gain LUT index（範圍 0..max）；輸入 iq_gain auto 可恢復 AGC。",
        examples=(
            "iq_gain",
            "iq_gain 4",
            "iq_gain auto",
        ),
    ),
    CommandSpec(
        key="iq_color",
        syntax="iq_color [auto|br/cn/st/hue]",
        category="色彩 / AWB",
        summary="調整亮度/對比/飽和度/色相（br/cn/st/hue），或恢復 auto",
        description=(
            "調整色彩參數：br（亮度）、cn（對比）、st（飽和度）、hue（色相），"
            "或輸入 iq_color auto 恢復自動。"
        ),
        examples=(
            "iq_color br 10 cn 135 st 128 hue 0",
            "iq_color auto",
        ),
    ),
    CommandSpec(
        key="iq_gamma",
        syntax="iq_gamma [auto|<param>]",
        category="色彩 / AWB",
        summary="調整 Gamma 曲線參數（範圍 0.15..3.00），或恢復 auto",
        description=(
            "設定 Gamma 曲線參數（有效範圍 0.15..3.00），"
            "例如 iq_gamma 0.50；或輸入 iq_gamma auto 恢復自動。"
        ),
        examples=(
            "iq_gamma 0.50",
            "iq_gamma auto",
        ),
    ),
    CommandSpec(
        key="iq_awb",
        syntax="iq_awb [model <0..3>|ct <val>|wbg <r> <b>|wbg auto]",
        category="色彩 / AWB",
        summary="查詢或設定 AWB 模式、色溫 ct 與白平衡增益 wbg",
        description=(
            "查詢或調整自動白平衡（AWB）：\n"
            "• iq_awb：查詢目前 AWB 狀態\n"
            "• iq_awb model <0..3>：切換 AWB 模式（0=gray_world, 1=ct_index, 2=zone, 3=fixed_ct）\n"
            "• iq_awb ct <kelvin>：手動指定色溫（例如 5000）\n"
            "• iq_awb wbg <r> <b> / iq_awb wbg auto：手動鎖定或恢復自動白平衡增益"
        ),
        examples=(
            "iq_awb",
            "iq_awb model 3",
            "iq_awb model 2",
            "iq_awb ct 5000",
            "iq_awb wbg 1.5 1.2",
            "iq_awb wbg auto",
        ),
        warning=AWB_MODEL_WARNING,
    ),
    CommandSpec(
        key="iq_ccm",
        syntax="iq_ccm [auto|identity|<9 floats>|row <0|1|2> <c0> <c1> <c2>]",
        category="色彩 / AWB",
        summary="查詢或設定 3×3 CCM 色彩校正矩陣（完整 9 值 / 單列 / identity / auto）",
        description=(
            "查詢或調整 3×3 色彩校正矩陣（CCM）：\n"
            "• iq_ccm：查詢目前 CCM 矩陣與模式\n"
            "• iq_ccm auto：恢復 IPA 自動控制\n"
            "• iq_ccm identity：快速切回單位矩陣（方便對照效果）\n"
            "• iq_ccm <9 個浮點數>：一次設定完整 3×3 矩陣（依 row-major 順序）\n"
            "• iq_ccm row <0|1|2> <c0> <c1> <c2>：只修改單一列，其餘兩列保留目前值"
        ),
        examples=(
            "iq_ccm",
            "iq_ccm auto",
            "iq_ccm identity",
            "iq_ccm 2.477 -1.383 -0.094 -0.374 1.374 0.001 -0.154 0.001 1.153",
            "iq_ccm row 0 2.600 -1.500 -0.100",
        ),
    ),
    CommandSpec(
        key="iq_sharpen",
        syntax="iq_sharpen [auto|<h_thresh> <l_thresh> <h_coeff> <m_coeff>]",
        category="ISP / 濾波",
        summary="設定銳化參數（h_thresh l_thresh h_coeff m_coeff）或恢復 auto",
        description="設定銳化（Sharpen）高/低門檻與係數，或輸入 iq_sharpen auto 恢復自動。",
        examples=(
            "iq_sharpen 40 10 32 16",
            "iq_sharpen auto",
        ),
    ),
    CommandSpec(
        key="iq_bf",
        syntax="iq_bf [auto|<level>]",
        category="ISP / 濾波",
        summary="設定雙邊濾波降噪等級 (0..20) 或恢復 auto",
        description=(
            "設定雙邊濾波（Bilateral Filter）等級，範圍 0..20；"
            "或輸入 iq_bf auto 恢復自動。"
        ),
        examples=(
            "iq_bf 8",
            "iq_bf auto",
        ),
    ),
    CommandSpec(
        key="iq_enable",
        syntax="iq_enable <mod> <0|1>",
        category="系統控制",
        summary="開關指定 IPA/ISP 模組（agc/awb/gamma/sharpen/bf/color/ccm/blc/dm）",
        description=(
            "開關指定影像處理模組（1=開啟，0=關閉）。\n"
            "支援模組：agc、awb、gamma、sharpen、bf、color、ccm、blc、dm。"
        ),
        examples=(
            "iq_enable agc 1",
            "iq_enable agc 0",
            "iq_enable awb 1",
            "iq_enable ccm 1",
            "iq_enable sharpen 0",
        ),
    ),
    CommandSpec(
        key="iq_reset",
        syntax="iq_reset",
        category="系統控制",
        summary="將 RAM 參數全部還原為編譯進 Flash 的預設 JSON 並清除手動覆寫",
        description=(
            "將 RAM 中的所有 IQ 參數全部還原為編譯進 Flash 的預設 JSON，"
            "並清除所有手動覆寫值。"
        ),
        examples=("iq_reset",),
    ),
    CommandSpec(
        key="iq_ae_set log",
        syntax="iq_ae_set log <0|1>",
        category="AE / AGC",
        summary="開關 AE 即時收斂串口 log（1 開啟 / 0 關閉）",
        description="快捷指令：開關 AE 即時收斂串口 log（IQ_AE:），1 為開啟，0 為關閉。",
        examples=(
            "iq_ae_set log 1",
            "iq_ae_set log 0",
        ),
    ),
    CommandSpec(
        key="camera_light_set",
        syntax="camera_light_set <white|ir|nuv> <0.0~100.0>",
        category="光源控制",
        summary="設定光源種類（white / ir / nuv）與亮度百分比（0.0~100.0）",
        description=(
            "設定相機補光燈源種類與亮度（0.0 ~ 100.0%）：\n"
            "• white：白光 LED（0 關閉，50 表示 50% 亮度）\n"
            "• ir：紅外線補光（0 關閉，100 表示 100% 亮度）\n"
            "• nuv：近紫外光 NUV（0 關閉，100 表示 100% 亮度）"
        ),
        examples=(
            "camera_light_set white 0",
            "camera_light_set white 50",
            "camera_light_set ir 100",
            "camera_light_set ir 0",
            "camera_light_set nuv 100",
        ),
    ),
)


def get_command_by_key(key: str) -> CommandSpec | None:
    """Look up a command specification by its exact key."""
    for spec in COMMAND_CATALOG:
        if spec.key == key:
            return spec
    return None


_AWB_MODEL_1_PATTERN = re.compile(r"^\s*iq_awb\s+model\s+1(?:\s|$)", re.IGNORECASE)


def check_command_warning(command_text: str) -> str | None:
    """Return a warning message if the command poses a known crash/runtime risk."""
    if _AWB_MODEL_1_PATTERN.match(command_text):
        return (
            "偵測到危險指令：`iq_awb model 1` (ct_index)\n\n"
            "當韌體設定 `ian.color_temp.disable: true` 時，model 1 因強依賴 IAN 產生的 "
            "`rg_bg.range` / `rg` / `bg`，初始化會直接觸發 "
            "`assert(esp_ipa_has_var(ipa, \"rg_bg.range\"))` 導致開發板當機！\n\n"
            "確定仍要送出此指令嗎？"
        )
    return None


_FLOAT_TOKEN = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_ROW_PATTERN = rf"\[\s*({_FLOAT_TOKEN})\s*,\s*({_FLOAT_TOKEN})\s*,\s*({_FLOAT_TOKEN})\s*\]"
_IQ_CCM_RESPONSE_PATTERN = re.compile(
    rf"IQ_CCM\s*:.*?\[\s*{_ROW_PATTERN}\s*,\s*{_ROW_PATTERN}\s*,\s*{_ROW_PATTERN}\s*\]",
    re.IGNORECASE,
)


def parse_iq_ccm_matrix(line: str) -> tuple[float, ...] | None:
    """Extract 9 row-major CCM floats from an `IQ_CCM:` serial response line.

    Example input:
        `IQ_CCM: hw=ON [[1.000, 0.000, 0.000], [0.000, 1.000, 0.000], [0.000, 0.000, 1.000]]`
    """
    match = _IQ_CCM_RESPONSE_PATTERN.search(line)
    if match is None:
        return None
    values = tuple(float(group) for group in match.groups())
    if len(values) != 9 or any(not math.isfinite(v) for v in values):
        return None
    return values


def format_iq_ccm_command(values: Sequence[float], decimals: int = 3) -> str:
    """Format 9 row-major floats into an `iq_ccm <v0> ... <v8>` command string."""
    if len(values) != 9:
        raise ValueError(f"CCM 矩陣需要 9 個數值，實際收到 {len(values)} 個。")
    formatted: list[str] = []
    for v in values:
        fv = float(v)
        if not math.isfinite(fv):
            raise ValueError(f"CCM 矩陣包含無效數值：{v}")
        formatted.append(f"{fv:.{decimals}f}")
    return "iq_ccm " + " ".join(formatted)
