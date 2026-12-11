"""
ccm_engine.py
24-Patch ColorChecker Classic CCM Calibration & Colorimetry Engine
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple
import time
import cv2
import numpy as np
from scipy.optimize import least_squares


PATCH_META: List[Tuple[int, str, str]] = [
    (1, "Dark Skin", "深膚色"),
    (2, "Light Skin", "淺膚色"),
    (3, "Blue Sky", "藍天"),
    (4, "Foliage", "樹葉"),
    (5, "Blue Flower", "藍花"),
    (6, "Bluish Green", "藍綠"),
    (7, "Orange", "橘色"),
    (8, "Purplish Blue", "紫藍"),
    (9, "Moderate Red", "中紅"),
    (10, "Purple", "紫色"),
    (11, "Yellow Green", "黃綠"),
    (12, "Orange Yellow", "橘黃"),
    (13, "Blue", "藍色"),
    (14, "Green", "綠色"),
    (15, "Red", "紅色"),
    (16, "Yellow", "黃色"),
    (17, "Magenta", "洋紅"),
    (18, "Cyan", "青色"),
    (19, "White 9.5", "白色 9.5"),
    (20, "Neutral 8", "中性灰 8"),
    (21, "Neutral 6.5", "中性灰 6.5"),
    (22, "Neutral 5", "中性灰 5"),
    (23, "Neutral 3.5", "中性灰 3.5"),
    (24, "Black 2", "黑色 2"),
]

# X-Rite / Calibrite 2014+ D65 sRGB (8-bit)
XRITE_2014_SRGB = np.array([
    [115, 82, 68], [194, 150, 130], [98, 122, 157], [87, 108, 67], [133, 128, 177], [103, 189, 170],
    [214, 126, 44], [80, 91, 166], [193, 90, 99], [94, 60, 108], [157, 188, 64], [224, 163, 46],
    [56, 61, 150], [70, 148, 73], [175, 54, 60], [231, 199, 31], [187, 86, 149], [8, 133, 161],
    [243, 243, 242], [200, 200, 200], [160, 160, 160], [122, 122, 121], [85, 85, 85], [52, 52, 52],
], dtype=np.float64)

# Classic / BabelColor 2005 D65 sRGB (8-bit)
BABELCOLOR_2005_SRGB = np.array([
    [115, 82, 69], [196, 149, 130], [93, 123, 157], [90, 108, 65], [130, 128, 176], [98, 190, 171],
    [217, 122, 45], [72, 91, 168], [194, 84, 98], [91, 59, 107], [160, 188, 64], [230, 162, 46],
    [44, 62, 148], [71, 149, 73], [177, 50, 58], [237, 200, 31], [188, 84, 149], [0, 136, 166],
    [245, 245, 243], [200, 202, 202], [161, 163, 163], [121, 121, 122], [82, 84, 86], [49, 49, 50],
], dtype=np.float64)


@dataclass
class CCMParams:
    reference_standard: str = "xrite_2014"  # "xrite_2014" | "babelcolor_2005"
    solver_method: str = "row_sum_1"        # "row_sum_1" | "ols" | "ridge" | "ciede2000_opt"
    use_srgb_companding: bool = True
    gamma: float = 2.2
    ridge_lambda: float = 0.015
    roi_sample_ratio: float = 0.45
    white_balance_pre_gain: bool = True
    wb_patch_index: int = 19                # 0-based (19 => Patch #20 Neutral 8)
    weighting_mode: str = "uniform"         # "uniform" | "chromatic_heavy" | "skin_priority"
    exposure_gain: float = 1.0
    preserve_row_sum_in_opt: bool = True


@dataclass
class PatchMetric:
    index: int
    name: str
    name_zh: str
    ref_rgb: np.ndarray
    measured_rgb: np.ndarray
    corrected_rgb: np.ndarray
    ref_lab: np.ndarray
    measured_lab: np.ndarray
    corrected_lab: np.ndarray
    delta_e2000_before: float
    delta_e2000_after: float
    delta_cab_before: float
    delta_cab_after: float


@dataclass
class AnalysisResult:
    ccm: np.ndarray                         # shape (3, 3)
    wb_gains: np.ndarray                    # shape (3,)
    patches: List[PatchMetric]
    summary: Dict[str, float]
    compute_ms: float


def srgb_to_linear(rgb_01: np.ndarray) -> np.ndarray:
    x = np.clip(rgb_01, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def linear_to_srgb(lin_01: np.ndarray) -> np.ndarray:
    x = np.clip(lin_01, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)


def to_linear(rgb_255: np.ndarray, use_srgb: bool, gamma: float) -> np.ndarray:
    x = np.clip(rgb_255 / 255.0, 0.0, 1.0)
    if use_srgb:
        return srgb_to_linear(x)
    return np.power(x, gamma)


def linear_rgb_to_lab(lin_rgb: np.ndarray) -> np.ndarray:
    """Vectorized Linear sRGB (D65) -> CIE L*a*b* (N, 3)."""
    M = np.array([
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ], dtype=np.float64)
    xyz = lin_rgb @ M.T
    wp = np.array([0.95047, 1.00000, 1.08883], dtype=np.float64)
    xyz_n = xyz / wp

    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(xyz_n > eps, np.cbrt(xyz_n), (kappa * xyz_n + 16.0) / 116.0)

    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def delta_e_2000(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Exact Sharma-Wu-Dalal (2005) CIEDE2000 vectorized over (N, 3) Lab arrays."""
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]

    C1 = np.sqrt(a1 ** 2 + b1 ** 2)
    C2 = np.sqrt(a2 ** 2 + b2 ** 2)
    C_bar = 0.5 * (C1 + C2)
    G = 0.5 * (1.0 - np.sqrt((C_bar ** 7) / (C_bar ** 7 + 25.0 ** 7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.sqrt(a1p ** 2 + b1 ** 2)
    C2p = np.sqrt(a2p ** 2 + b2 ** 2)

    h1p = np.degrees(np.arctan2(b1, a1p)) % 360.0
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360.0

    dLp = L2 - L1
    dCp = C2p - C1p

    prod_C = C1p * C2p
    dh = h2p - h1p
    dhp = np.where(
        prod_C == 0.0,
        0.0,
        np.where(np.abs(dh) <= 180.0, dh, np.where(dh > 180.0, dh - 360.0, dh + 360.0)),
    )
    dHp = 2.0 * np.sqrt(prod_C) * np.sin(np.radians(dhp / 2.0))

    L_bar_p = 0.5 * (L1 + L2)
    C_bar_p = 0.5 * (C1p + C2p)

    h_sum = h1p + h2p
    H_bar_p = np.where(
        prod_C == 0.0,
        h_sum,
        np.where(
            np.abs(h1p - h2p) <= 180.0,
            0.5 * h_sum,
            np.where(h_sum < 360.0, 0.5 * (h_sum + 360.0), 0.5 * (h_sum - 360.0)),
        ),
    )

    T = (
        1.0
        - 0.17 * np.cos(np.radians(H_bar_p - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * H_bar_p))
        + 0.32 * np.cos(np.radians(3.0 * H_bar_p + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * H_bar_p - 63.0))
    )
    d_theta = 30.0 * np.exp(-(((H_bar_p - 275.0) / 25.0) ** 2))
    RC = 2.0 * np.sqrt((C_bar_p ** 7) / (C_bar_p ** 7 + 25.0 ** 7))
    SL = 1.0 + (0.015 * ((L_bar_p - 50.0) ** 2)) / np.sqrt(20.0 + (L_bar_p - 50.0) ** 2)
    SC = 1.0 + 0.045 * C_bar_p
    SH = 1.0 + 0.015 * C_bar_p * T
    RT = -np.sin(np.radians(2.0 * d_theta)) * RC

    tL = dLp / SL
    tC = dCp / SC
    tH = dHp / SH
    return np.sqrt(tL ** 2 + tC ** 2 + tH ** 2 + RT * tC * tH)


def delta_c_ab(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Chromaticity difference ΔC_ab = sqrt((a1 - a2)^2 + (b1 - b2)^2)."""
    return np.sqrt((lab1[..., 1] - lab2[..., 1]) ** 2 + (lab1[..., 2] - lab2[..., 2]) ** 2)


def sample_24_patches_rgb(
    image_rgb: np.ndarray,
    roi_norm_corners: np.ndarray,
    sample_ratio: float = 0.45,
) -> np.ndarray:
    """
    Extract 10% trimmed-mean RGB for all 24 ColorChecker patches via projective homography.
    roi_norm_corners: shape (4, 2) normalized [0..1] corners [TL, TR, BR, BL].
    """
    h, w = image_rgb.shape[:2]
    src_pts = np.array([
        [roi_norm_corners[0, 0] * w, roi_norm_corners[0, 1] * h],
        [roi_norm_corners[1, 0] * w, roi_norm_corners[1, 1] * h],
        [roi_norm_corners[2, 0] * w, roi_norm_corners[2, 1] * h],
        [roi_norm_corners[3, 0] * w, roi_norm_corners[3, 1] * h],
    ], dtype=np.float32)

    # Warp 24-patch chart onto a clean 600x400 rectified plane (100x100 per patch)
    dst_w, dst_h = 600, 400
    dst_pts = np.array([[0, 0], [dst_w, 0], [dst_w, dst_h], [0, dst_h]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    warped = cv2.warpPerspective(image_rgb, M, (dst_w, dst_h), flags=cv2.INTER_LINEAR)

    ratio = float(np.clip(sample_ratio, 0.15, 0.80))
    margin = int((1.0 - ratio) * 50)
    sampled = np.zeros((24, 3), dtype=np.float64)

    idx = 0
    for r in range(4):
        for c in range(6):
            y0, y1 = r * 100 + margin, (r + 1) * 100 - margin
            x0, x1 = c * 100 + margin, (c + 1) * 100 - margin
            patch = warped[y0:y1, x0:x1].reshape(-1, 3).astype(np.float64)
            # 10% trimmed mean per channel
            n = patch.shape[0]
            k = max(0, int(n * 0.10))
            for ch in range(3):
                vals = np.sort(patch[:, ch])
                sampled[idx, ch] = np.mean(vals[k:n - k]) if n - 2 * k > 0 else np.mean(vals)
            idx += 1

    return sampled


def _get_weights(mode: str) -> np.ndarray:
    if mode == "chromatic_heavy":
        return np.array([1.5 if i < 18 else 0.7 for i in range(24)], dtype=np.float64)
    if mode == "skin_priority":
        w = np.ones(24, dtype=np.float64)
        w[0:2] = 3.0
        w[18:24] = 1.6
        return w
    return np.ones(24, dtype=np.float64)


def enforce_unit_row_sum(ccm: np.ndarray, decimals: int = 5) -> np.ndarray:
    """Ensure every row of the 3x3 CCM sums to exactly 1.00000."""
    factor = 10 ** decimals
    out = np.zeros((3, 3), dtype=np.float64)
    for r in range(3):
        row = ccm[r]
        s = float(np.sum(row))
        norm = row / s if abs(s) > 1e-9 else np.eye(3)[r]
        off_sum = 0
        for c in range(3):
            if c == r:
                continue
            q = int(round(float(norm[c]) * factor))
            out[r, c] = q / factor
            off_sum += q
        out[r, r] = (factor - off_sum) / factor
    return out


def solve_linear_ccm(
    src_lin: np.ndarray,
    ref_lin: np.ndarray,
    weights: np.ndarray,
    method: str,
    ridge_lambda: float,
) -> np.ndarray:
    W = np.diag(weights)
    AtWA = src_lin.T @ W @ src_lin
    AtWB = src_lin.T @ W @ ref_lin  # (3, 3), col ch is target channel
    ccm = np.eye(3, dtype=np.float64)

    for ch in range(3):
        if method == "row_sum_1":
            K = np.zeros((4, 4), dtype=np.float64)
            K[:3, :3] = 2.0 * AtWA + np.eye(3) * 1e-7
            K[:3, 3] = 1.0
            K[3, :3] = 1.0
            rhs = np.array([2.0 * AtWB[0, ch], 2.0 * AtWB[1, ch], 2.0 * AtWB[2, ch], 1.0])
            sol = np.linalg.solve(K, rhs)
            ccm[ch, :] = sol[:3]
        elif method == "ridge":
            # KKT constrained Ridge: min ||A m - b||_W^2 + lam ||m - e_ch||^2 s.t. 1^T m = 1
            lam = max(0.0, ridge_lambda) * len(src_lin)
            K = np.zeros((4, 4), dtype=np.float64)
            K[:3, :3] = 2.0 * (AtWA + lam * np.eye(3)) + np.eye(3) * 1e-7
            K[:3, 3] = 1.0
            K[3, :3] = 1.0
            e_ch = np.zeros(3)
            e_ch[ch] = 1.0
            rhs = np.array([
                2.0 * (AtWB[0, ch] + lam * e_ch[0]),
                2.0 * (AtWB[1, ch] + lam * e_ch[1]),
                2.0 * (AtWB[2, ch] + lam * e_ch[2]),
                1.0,
            ])
            sol = np.linalg.solve(K, rhs)
            ccm[ch, :] = sol[:3]
        else:
            row = np.linalg.solve(AtWA + np.eye(3) * 1e-8, AtWB[:, ch])
            row_sum = float(np.sum(row))
            ccm[ch, :] = row / row_sum if abs(row_sum) > 1e-9 else row

    return enforce_unit_row_sum(ccm, decimals=5)


def solve_ciede2000_ccm(
    init_ccm: np.ndarray,
    src_lin: np.ndarray,
    ref_lab: np.ndarray,
    weights: np.ndarray,
    preserve_row_sum: bool = True,
) -> np.ndarray:
    sqrt_w = np.sqrt(weights)

    def unpack(x: np.ndarray) -> np.ndarray:
        return np.array([
            [x[0], x[1], 1.0 - x[0] - x[1]],
            [x[2], x[3], 1.0 - x[2] - x[3]],
            [x[4], x[5], 1.0 - x[4] - x[5]],
        ], dtype=np.float64)

    def residuals(x: np.ndarray) -> np.ndarray:
        mat = unpack(x)
        corr_lin = np.clip(src_lin @ mat.T, 0.0, 1.0)
        corr_lab = linear_rgb_to_lab(corr_lin)
        return sqrt_w * delta_e_2000(corr_lab, ref_lab)

    x0 = np.array([
        init_ccm[0, 0], init_ccm[0, 1],
        init_ccm[1, 0], init_ccm[1, 1],
        init_ccm[2, 0], init_ccm[2, 1],
    ])
    opt = least_squares(residuals, x0, method="trf", max_nfev=120)
    return enforce_unit_row_sum(unpack(opt.x), decimals=5)


def analyze_colorchecker(
    image_rgb: np.ndarray,
    roi_norm_corners: np.ndarray,
    params: CCMParams,
) -> AnalysisResult:
    t0 = time.perf_counter()
    ref_srgb = XRITE_2014_SRGB if params.reference_standard == "xrite_2014" else BABELCOLOR_2005_SRGB
    measured_rgb = sample_24_patches_rgb(image_rgb, roi_norm_corners, params.roi_sample_ratio)

    ref_lin = srgb_to_linear(ref_srgb / 255.0)
    ref_lab = linear_rgb_to_lab(ref_lin)
    raw_lin = to_linear(measured_rgb, params.use_srgb_companding, params.gamma)

    wb_gains = np.ones(3, dtype=np.float64)
    if params.white_balance_pre_gain:
        idx = int(np.clip(params.wb_patch_index, 18, 23))
        wb_gains = np.clip(ref_lin[idx] / np.maximum(raw_lin[idx], 1e-4), 0.3, 4.0)

    src_lin = raw_lin * wb_gains * params.exposure_gain
    weights = _get_weights(params.weighting_mode)

    if params.solver_method == "ciede2000_opt":
        init_ccm = solve_linear_ccm(src_lin, ref_lin, weights, "row_sum_1", params.ridge_lambda)
        ccm = solve_ciede2000_ccm(init_ccm, src_lin, ref_lab, weights, True)
    else:
        ccm = solve_linear_ccm(src_lin, ref_lin, weights, params.solver_method, params.ridge_lambda)
    ccm = enforce_unit_row_sum(ccm, decimals=5)

    meas_lab = linear_rgb_to_lab(srgb_to_linear(measured_rgb / 255.0))
    corr_lin = np.clip(src_lin @ ccm.T, 0.0, 1.0)
    corr_rgb = linear_to_srgb(corr_lin) * 255.0
    corr_lab = linear_rgb_to_lab(corr_lin)

    de_before = delta_e_2000(meas_lab, ref_lab)
    de_after = delta_e_2000(corr_lab, ref_lab)
    dc_before = delta_c_ab(meas_lab, ref_lab)
    dc_after = delta_c_ab(corr_lab, ref_lab)

    patches: List[PatchMetric] = []
    for i, (p_idx, name, name_zh) in enumerate(PATCH_META):
        patches.append(
            PatchMetric(
                index=p_idx,
                name=name,
                name_zh=name_zh,
                ref_rgb=ref_srgb[i],
                measured_rgb=measured_rgb[i],
                corrected_rgb=corr_rgb[i],
                ref_lab=ref_lab[i],
                measured_lab=meas_lab[i],
                corrected_lab=corr_lab[i],
                delta_e2000_before=float(de_before[i]),
                delta_e2000_after=float(de_after[i]),
                delta_cab_before=float(dc_before[i]),
                delta_cab_after=float(dc_after[i]),
            )
        )

    summary = {
        "mean_de_before": float(np.mean(de_before)),
        "max_de_before": float(np.max(de_before)),
        "mean_de_after": float(np.mean(de_after)),
        "max_de_after": float(np.max(de_after)),
        "mean_dc_before": float(np.mean(dc_before)),
        "max_dc_before": float(np.max(dc_before)),
        "mean_dc_after": float(np.mean(dc_after)),
        "max_dc_after": float(np.max(dc_after)),
    }

    return AnalysisResult(
        ccm=ccm,
        wb_gains=wb_gains,
        patches=patches,
        summary=summary,
        compute_ms=(time.perf_counter() - t0) * 1000.0,
    )


def apply_ccm_to_image(
    image_rgb: np.ndarray,
    ccm: np.ndarray,
    wb_gains: np.ndarray,
    params: CCMParams,
) -> np.ndarray:
    """Apply Pre-WB, exposure gain, linearization, 3x3 CCM, and sRGB output companding."""
    lin = to_linear(image_rgb.astype(np.float32), params.use_srgb_companding, params.gamma)
    effective_ccm = (ccm * (wb_gains * params.exposure_gain)[np.newaxis, :]).astype(np.float32)
    corr_lin = np.clip(lin @ effective_ccm.T, 0.0, 1.0)
    corr_srgb = np.clip(linear_to_srgb(corr_lin) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return corr_srgb
