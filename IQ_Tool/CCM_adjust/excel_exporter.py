"""
excel_exporter.py
Exports ColorChecker 24 CCM Analysis & Batch Summary to formatted Excel (.xlsx)
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Tuple
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

from ccm_engine import AnalysisResult, CCMParams


def _rgb_hex(rgb) -> str:
    r, g, b = [int(max(0, min(255, round(v)))) for v in rgb]
    return f"{r:02X}{g:02X}{b:02X}"


def export_report_to_excel(
    output_path: str,
    image_name: str,
    result: AnalysisResult,
    params: CCMParams,
    batch_results: List[Tuple[str, AnalysisResult]] | None = None,
) -> None:
    wb = openpyxl.Workbook()

    header_fill = PatternFill("solid", fgColor="1E293B")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=13, bold=True, color="0F172A")
    bold_font = Font(name="Calibri", size=11, bold=True)

    # Sheet 1: Summary & 3x3 CCM
    ws1 = wb.active
    ws1.title = "CCM_Summary"
    ws1["A1"] = "ChromaLab CCM — 24 ColorChecker 色彩校正分析報告"
    ws1["A1"].font = title_font

    meta_rows = [
        ("匯出時間", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ("影像檔案", image_name),
        ("色卡標準", params.reference_standard),
        ("求解演算法", params.solver_method),
        ("ROI 取樣比例", f"{int(params.roi_sample_ratio * 100)}%"),
        ("曝光補償增益", params.exposure_gain),
        ("前置白平衡增益 (R, G, B)", f"{result.wb_gains[0]:.4f}, {result.wb_gains[1]:.4f}, {result.wb_gains[2]:.4f}"),
    ]
    for r_idx, (k, v) in enumerate(meta_rows, start=3):
        ws1.cell(r_idx, 1, k).font = bold_font
        ws1.cell(r_idx, 2, v)

    ws1.cell(11, 1, "校正後 3x3 Color Correction Matrix (9 個數值)").font = title_font
    ccm_headers = ["Output / Input", "Input R", "Input G", "Input B", "Row Sum"]
    for c_idx, text in enumerate(ccm_headers, start=1):
        cell = ws1.cell(12, c_idx, text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for r_i, label in enumerate(["Output R", "Output G", "Output B"]):
        row_num = 13 + r_i
        ws1.cell(row_num, 1, label).font = bold_font
        row_vals = result.ccm[r_i]
        for c_i in range(3):
            cell = ws1.cell(row_num, 2 + c_i, round(float(row_vals[c_i]), 5))
            cell.number_format = "0.00000"
        sum_cell = ws1.cell(row_num, 5, round(float(sum(row_vals)), 5))
        sum_cell.number_format = "0.00000"

    ws1.cell(18, 1, "全 24 色塊色差統計 (平均與最大值)").font = title_font
    stat_headers = ["指標項目", "校正前 (Before)", "校正後 (After)"]
    for c_idx, text in enumerate(stat_headers, start=1):
        cell = ws1.cell(19, c_idx, text)
        cell.fill = header_fill
        cell.font = header_font

    s = result.summary
    stat_rows = [
        ("平均 ΔE_2000 (Mean)", s["mean_de_before"], s["mean_de_after"]),
        ("最大 ΔE_2000 (Max)", s["max_de_before"], s["max_de_after"]),
        ("平均 ΔC_ab (Mean)", s["mean_dc_before"], s["mean_dc_after"]),
        ("最大 ΔC_ab (Max)", s["max_dc_before"], s["max_dc_after"]),
    ]
    for offset, (label, v_before, v_after) in enumerate(stat_rows):
        r = 20 + offset
        ws1.cell(r, 1, label).font = bold_font
        ws1.cell(r, 2, round(v_before, 3)).number_format = "0.000"
        ws1.cell(r, 3, round(v_after, 3)).number_format = "0.000"

    for col, w in [("A", 28), ("B", 18), ("C", 18), ("D", 16), ("E", 16)]:
        ws1.column_dimensions[col].width = w

    # Sheet 2: 24 Patch Detailed Report
    ws2 = wb.create_sheet("24_Patch_Report")
    headers = [
        "Patch #", "English Name", "中文名稱",
        "參考色", "校正後色",
        "Ref R", "Ref G", "Ref B",
        "Meas R", "Meas G", "Meas B",
        "Corr R", "Corr G", "Corr B",
        "ΔE_2000 (前)", "ΔE_2000 (後)",
        "ΔC_ab (前)", "ΔC_ab (後)",
    ]
    for c_idx, text in enumerate(headers, start=1):
        cell = ws2.cell(1, c_idx, text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for r_i, p in enumerate(result.patches, start=2):
        ws2.cell(r_i, 1, p.index)
        ws2.cell(r_i, 2, p.name)
        ws2.cell(r_i, 3, p.name_zh)
        ws2.cell(r_i, 4, "").fill = PatternFill("solid", fgColor=_rgb_hex(p.ref_rgb))
        ws2.cell(r_i, 5, "").fill = PatternFill("solid", fgColor=_rgb_hex(p.corrected_rgb))
        for k in range(3):
            ws2.cell(r_i, 6 + k, int(round(p.ref_rgb[k])))
            ws2.cell(r_i, 9 + k, round(float(p.measured_rgb[k]), 1))
            ws2.cell(r_i, 12 + k, round(float(p.corrected_rgb[k]), 1))
        ws2.cell(r_i, 15, round(p.delta_e2000_before, 3)).number_format = "0.000"
        ws2.cell(r_i, 16, round(p.delta_e2000_after, 3)).number_format = "0.000"
        ws2.cell(r_i, 17, round(p.delta_cab_before, 3)).number_format = "0.000"
        ws2.cell(r_i, 18, round(p.delta_cab_after, 3)).number_format = "0.000"

    # Summary rows at bottom
    avg_row = 26
    ws2.cell(avg_row, 2, "Mean (Average)").font = bold_font
    ws2.cell(avg_row, 15, round(s["mean_de_before"], 3)).font = bold_font
    ws2.cell(avg_row, 16, round(s["mean_de_after"], 3)).font = bold_font
    ws2.cell(avg_row, 17, round(s["mean_dc_before"], 3)).font = bold_font
    ws2.cell(avg_row, 18, round(s["mean_dc_after"], 3)).font = bold_font

    max_row = 27
    ws2.cell(max_row, 2, "Maximum").font = bold_font
    ws2.cell(max_row, 15, round(s["max_de_before"], 3)).font = bold_font
    ws2.cell(max_row, 16, round(s["max_de_after"], 3)).font = bold_font
    ws2.cell(max_row, 17, round(s["max_dc_before"], 3)).font = bold_font
    ws2.cell(max_row, 18, round(s["max_dc_after"], 3)).font = bold_font

    # Sheet 3: Optional Batch Summary
    if batch_results:
        ws3 = wb.create_sheet("Batch_Summary")
        b_headers = [
            "檔案名稱", "Mean ΔE_2000 (前)", "Mean ΔE_2000 (後)", "Max ΔE_2000 (後)",
            "Mean ΔC_ab (前)", "Mean ΔC_ab (後)", "Max ΔC_ab (後)",
            "M00", "M01", "M02", "M10", "M11", "M12", "M20", "M21", "M22",
        ]
        for c_idx, text in enumerate(b_headers, start=1):
            cell = ws3.cell(1, c_idx, text)
            cell.fill = header_fill
            cell.font = header_font

        for r_i, (fname, res) in enumerate(batch_results, start=2):
            bs = res.summary
            flat = res.ccm.flatten()
            row_data = [
                fname,
                round(bs["mean_de_before"], 3),
                round(bs["mean_de_after"], 3),
                round(bs["max_de_after"], 3),
                round(bs["mean_dc_before"], 3),
                round(bs["mean_dc_after"], 3),
                round(bs["max_dc_after"], 3),
                *[round(float(v), 5) for v in flat],
            ]
            for c_idx, val in enumerate(row_data, start=1):
                ws3.cell(r_i, c_idx, val)

    wb.save(output_path)
