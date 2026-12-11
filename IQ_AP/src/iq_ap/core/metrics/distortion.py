"""Optical Distortion (%) and SMIA TV Distortion (%) IQ metric.

Supports three chart types within a rectangular/Distortion ROI:
1. Checkerboard (`checkerboard`)
2. Dot Grid (`dot_grid`)
3. Grid / TV Distortion Chart (`grid`)

Definitions:
- Optical Distortion (%):
    D_i = ((r_actual - r_ideal) / r_ideal) * 100
  where r_ideal is the paraxial undistorted radial distance fitted from the central grid,
  and r_actual is the measured radial distance from the optical/grid center.
  Negative values indicate Barrel distortion; positive values indicate Pincushion distortion.
- SMIA TV Distortion (%):
    TV_Dist = ((A - B) / B) * 100
  where A = (A_left + A_right) / 2 is the average vertical span at the left/right edges
  between the top-most and bottom-most horizontal rows, and B is the vertical span at
  the horizontal center.
"""

from __future__ import annotations

from collections import deque
from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import DistortionChartType, DistortionROI, RectROI

CHART_TYPE_LABELS: dict[DistortionChartType, str] = {
    "checkerboard": "棋盤格（Checkerboard）",
    "dot_grid": "圓點陣列（Dot Grid）",
    "grid": "網格線（Grid / TV Distortion Chart）",
}


def _to_gray_u8(image: ImageBuffer, rect: RectROI | None) -> tuple[np.ndarray, int, int]:
    """Extract 8-bit grayscale ROI array and its (x0, y0) top-left offset in the source image."""
    rgb_u8 = image.to_uint8_rgb()
    gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY)
    if rect is not None:
        x0, y0, x1, y1 = rect.clamp_bounds(image.width, image.height)
        return np.ascontiguousarray(gray[y0:y1, x0:x1]), x0, y0
    return np.ascontiguousarray(gray), 0, 0


def _estimate_lattice_basis(
    points: np.ndarray, center: tuple[float, float]
) -> tuple[int, np.ndarray, np.ndarray] | None:
    """Estimate dominant orthogonal lattice basis vectors (e_u, e_v) near the ROI center."""
    n = len(points)
    if n < 9:
        return None

    cx, cy = center
    dists_to_center = np.hypot(points[:, 0] - cx, points[:, 1] - cy)
    order = np.argsort(dists_to_center)
    seed_idx = int(order[0])

    # Collect nearest-neighbor displacement vectors among the central 40% of points
    sample_count = max(6, min(n, int(round(n * 0.45))))
    sample_indices = order[:sample_count]

    h_vecs: list[np.ndarray] = []
    v_vecs: list[np.ndarray] = []
    nn_dists: list[float] = []

    for idx in sample_indices:
        diffs = points - points[idx]
        d = np.hypot(diffs[:, 0], diffs[:, 1])
        d[idx] = np.inf
        k = min(6, n - 1)
        nearest = np.argpartition(d, k)[:k]
        nearest = nearest[np.argsort(d[nearest])]
        if len(nearest) == 0:
            continue
        d0 = float(d[nearest[0]])
        if d0 < 3.0:
            continue
        nn_dists.append(d0)
        for nb in nearest[:4]:
            dn = float(d[nb])
            if dn > d0 * 1.45:
                continue
            vec = diffs[nb]
            if abs(vec[0]) >= abs(vec[1]):
                h_vecs.append(vec if vec[0] > 0 else -vec)
            else:
                v_vecs.append(vec if vec[1] > 0 else -vec)

    if len(h_vecs) < 2 or len(v_vecs) < 2:
        return None

    e_u = np.median(np.asarray(h_vecs, dtype=np.float64), axis=0)
    e_v = np.median(np.asarray(v_vecs, dtype=np.float64), axis=0)
    if np.linalg.norm(e_u) < 3.0 or np.linalg.norm(e_v) < 3.0:
        return None

    # Ensure basis vectors are not nearly collinear
    cos_ang = abs(float(np.dot(e_u, e_v))) / (
        float(np.linalg.norm(e_u)) * float(np.linalg.norm(e_v)) + 1e-9
    )
    if cos_ang > 0.5:
        return None

    return seed_idx, e_u, e_v


def _build_lattice_from_points(
    points: np.ndarray, center: tuple[float, float]
) -> tuple[np.ndarray, np.ndarray] | None:
    """Assign integer (u, v) grid coordinates to unordered 2D feature points via adaptive BFS."""
    basis = _estimate_lattice_basis(points, center)
    if basis is None:
        return None
    seed_idx, e_u, e_v = basis

    step_min = min(float(np.linalg.norm(e_u)), float(np.linalg.norm(e_v)))
    tol = 0.42 * step_min

    visited_idx: dict[int, tuple[int, int]] = {seed_idx: (0, 0)}
    occupied_uv: dict[tuple[int, int], int] = {(0, 0): seed_idx}
    queue: deque[tuple[int, int, int, np.ndarray, np.ndarray]] = deque()
    queue.append((seed_idx, 0, 0, e_u.copy(), e_v.copy()))

    while queue:
        idx, u, v, loc_u, loc_v = queue.popleft()
        p = points[idx]
        neighbors = (
            (u + 1, v, p + loc_u, 0),
            (u - 1, v, p - loc_u, 1),
            (u, v + 1, p + loc_v, 2),
            (u, v - 1, p - loc_v, 3),
        )
        for nu, nv, pred, direction in neighbors:
            if (nu, nv) in occupied_uv:
                continue
            d = np.hypot(points[:, 0] - pred[0], points[:, 1] - pred[1])
            cand = int(np.argmin(d))
            if float(d[cand]) > tol or cand in visited_idx:
                continue

            visited_idx[cand] = (nu, nv)
            occupied_uv[(nu, nv)] = cand

            # Smoothly adapt local lattice vector to follow lens curvature
            step_vec = points[cand] - p
            next_u = loc_u.copy()
            next_v = loc_v.copy()
            if direction == 0:
                next_u = 0.5 * loc_u + 0.5 * step_vec
            elif direction == 1:
                next_u = 0.5 * loc_u - 0.5 * step_vec
            elif direction == 2:
                next_v = 0.5 * loc_v + 0.5 * step_vec
            else:
                next_v = 0.5 * loc_v - 0.5 * step_vec

            queue.append((cand, nu, nv, next_u, next_v))

    if len(visited_idx) < 9:
        return None

    uv_list: list[tuple[int, int]] = []
    xy_list: list[np.ndarray] = []
    for idx, (u, v) in visited_idx.items():
        uv_list.append((u, v))
        xy_list.append(points[idx])

    uv_arr = np.asarray(uv_list, dtype=np.float64)
    xy_arr = np.asarray(xy_list, dtype=np.float64)

    # Require at least 3 distinct columns and 3 distinct rows
    if len(np.unique(uv_arr[:, 0])) < 3 or len(np.unique(uv_arr[:, 1])) < 3:
        return None
    return uv_arr, xy_arr


def _detect_checkerboard_lattice(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Detect checkerboard inner corners (exact OpenCV match or saddle/Harris + BFS fallback)."""
    h, w = gray.shape[:2]
    scale = 1.0
    if max(h, w) > 800:
        scale = 800.0 / float(max(h, w))
        small = cv2.resize(
            gray, (max(1, int(round(w * scale))), max(1, int(round(h * scale)))), cv2.INTER_AREA
        )
    else:
        small = gray

    # 1. Fast check for common chessboard inner-corner sizes
    flags = cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE + cv2.CALIB_CB_FAST_CHECK
    common_sizes = [
        (11, 8),
        (10, 7),
        (9, 6),
        (8, 6),
        (8, 5),
        (7, 7),
        (7, 5),
        (6, 6),
        (6, 5),
        (5, 5),
        (5, 4),
        (4, 4),
    ]
    for cols, rows in common_sizes:
        found, corners = cv2.findChessboardCorners(small, (cols, rows), flags=flags)
        if found and corners is not None and len(corners) == cols * rows:
            pts = (corners.reshape(-1, 2) / scale).astype(np.float32)
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01)
            pts = cv2.cornerSubPix(gray, pts.reshape(-1, 1, 2), (5, 5), (-1, -1), criteria)
            xy = pts.reshape(-1, 2).astype(np.float64)
            u_grid, v_grid = np.meshgrid(np.arange(cols), np.arange(rows))
            uv = np.column_stack([u_grid.ravel(), v_grid.ravel()]).astype(np.float64)
            return uv, xy

    # 2. Fallback: goodFeaturesToTrack + cornerSubPix + adaptive BFS lattice (handles cropped ROIs)
    min_dist = max(8.0, min(h, w) / 40.0)
    raw_corners = cv2.goodFeaturesToTrack(
        gray,
        maxCorners=400,
        qualityLevel=0.04,
        minDistance=min_dist,
        blockSize=5,
        useHarrisDetector=True,
        k=0.04,
    )
    if raw_corners is None or len(raw_corners) < 9:
        return None
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.01)
    refined = cv2.cornerSubPix(gray, raw_corners, (5, 5), (-1, -1), criteria)
    pts = refined.reshape(-1, 2).astype(np.float64)
    return _build_lattice_from_points(pts, (w * 0.5, h * 0.5))


def _detect_dot_grid_lattice(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Detect circular dot grid centroids (dark-on-light or light-on-dark) + BFS lattice."""
    h, w = gray.shape[:2]
    area = float(h * w)
    params = cv2.SimpleBlobDetector_Params()
    params.filterByColor = True
    params.blobColor = 0
    params.filterByArea = True
    params.minArea = max(9.0, area * 1e-5)
    params.maxArea = max(200.0, area * 0.05)
    params.filterByCircularity = True
    params.minCircularity = 0.55
    params.filterByConvexity = True
    params.minConvexity = 0.7
    params.filterByInertia = True
    params.minInertiaRatio = 0.4

    detector = cv2.SimpleBlobDetector_create(params)
    keypoints = detector.detect(gray)
    if len(keypoints) < 9:
        inv = cv2.bitwise_not(gray)
        keypoints = detector.detect(inv)
    if len(keypoints) < 9:
        return None

    pts = np.asarray([[kp.pt[0], kp.pt[1]] for kp in keypoints], dtype=np.float64)
    return _build_lattice_from_points(pts, (w * 0.5, h * 0.5))


def _extract_grid_intersections(binary: np.ndarray) -> np.ndarray:
    """Extract horizontal/vertical line intersections from a binary foreground-lines image."""
    h, w = binary.shape[:2]
    k_len = max(13, min(h, w) // 24)
    horiz_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k_len, 1))
    vert_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, k_len))

    horiz = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horiz_kernel)
    vert = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vert_kernel)

    # Slight dilation ensures 1-pixel diagonal/curved crossings overlap cleanly
    dil_k = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    inter = cv2.bitwise_and(cv2.dilate(horiz, dil_k), cv2.dilate(vert, dil_k))

    num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(inter, connectivity=8)
    pts: list[tuple[float, float]] = []
    max_comp_area = max(400.0, float(h * w) * 0.01)
    for i in range(1, num_labels):
        comp_area = float(stats[i, cv2.CC_STAT_AREA])
        if 1.0 <= comp_area <= max_comp_area:
            pts.append((float(centroids[i, 0]), float(centroids[i, 1])))
    return np.asarray(pts, dtype=np.float64) if pts else np.empty((0, 2), dtype=np.float64)


def _detect_grid_lattice(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Detect Grid / TV Distortion Chart intersections + BFS lattice."""
    h, w = gray.shape[:2]
    block = max(15, (min(h, w) // 16) | 1)

    # Try dark lines on bright background first, then bright lines on dark background
    bin_dark = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block, 8
    )
    pts = _extract_grid_intersections(bin_dark)
    if len(pts) < 9:
        bin_light = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, -8
        )
        pts = _extract_grid_intersections(bin_light)
    if len(pts) < 9:
        return None
    return _build_lattice_from_points(pts, (w * 0.5, h * 0.5))


def _compute_smia_tv_distortion(uv: np.ndarray, xy: np.ndarray) -> float:
    """Compute SMIA TV Distortion (%) = ((A - B) / B) * 100 from top/bottom horizontal rows."""
    u_vals = np.round(uv[:, 0]).astype(int)
    v_vals = np.round(uv[:, 1]).astype(int)

    # Pick the top-most and bottom-most rows that have at least 3 points
    unique_v = np.unique(v_vals)
    valid_rows = [v for v in unique_v if int(np.sum(v_vals == v)) >= 3]
    if len(valid_rows) < 2:
        return 0.0

    v_top, v_bot = valid_rows[0], valid_rows[-1]
    top_map = {int(u_vals[i]): xy[i] for i in np.where(v_vals == v_top)[0]}
    bot_map = {int(u_vals[i]): xy[i] for i in np.where(v_vals == v_bot)[0]}
    common_u = sorted(set(top_map.keys()) & set(bot_map.keys()))
    if len(common_u) < 3:
        return 0.0

    u_left = common_u[0]
    u_right = common_u[-1]
    u_mid = common_u[len(common_u) // 2]

    a_left = float(np.linalg.norm(bot_map[u_left] - top_map[u_left]))
    a_right = float(np.linalg.norm(bot_map[u_right] - top_map[u_right]))
    b_center = float(np.linalg.norm(bot_map[u_mid] - top_map[u_mid]))
    if b_center <= 1e-6:
        return 0.0

    a_avg = 0.5 * (a_left + a_right)
    return float(((a_avg - b_center) / b_center) * 100.0)


class DistortionMetric(IQMetric):
    """Optical Distortion (%) and SMIA TV Distortion (%) analysis for calibration charts."""

    metric_id = "distortion"
    display_name = "Distortion (%) 鏡頭畸變分析"
    requires_reference = False

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        opts = options or {}
        chart_type: DistortionChartType = "checkerboard"
        rect: RectROI | None = None

        if isinstance(roi, DistortionROI):
            rect = roi.rect
            chart_type = roi.chart_type
        elif isinstance(roi, RectROI):
            rect = roi

        if "chart_type" in opts and opts["chart_type"] in CHART_TYPE_LABELS:
            chart_type = opts["chart_type"]

        gray, x0, y0 = _to_gray_u8(image, rect)
        h, w = gray.shape[:2]
        if h < 24 or w < 24:
            raise ValueError("Distortion ROI 過小，至少需要 24×24 像素。")

        if chart_type == "checkerboard":
            lattice = _detect_checkerboard_lattice(gray)
        elif chart_type == "dot_grid":
            lattice = _detect_dot_grid_lattice(gray)
        elif chart_type == "grid":
            lattice = _detect_grid_lattice(gray)
        else:
            raise ValueError(f"不支援的畸變測試圖類型：{chart_type}")

        if lattice is None:
            raise ValueError(
                f"無法於 ROI 內偵測足夠的 {CHART_TYPE_LABELS[chart_type]} 特徵格點，"
                "請確認圖片類型選擇正確並將 ROI 框選涵蓋至少 3×3 格點。"
            )

        uv, xy = lattice
        n_pts = len(xy)

        # Center coordinate system at the grid center (closest to ROI center)
        roi_cx, roi_cy = w * 0.5, h * 0.5
        center_idx = int(np.argmin(np.hypot(xy[:, 0] - roi_cx, xy[:, 1] - roi_cy)))
        u0, v0 = uv[center_idx]
        uv_c = uv - np.array([u0, v0], dtype=np.float64)

        # Fit paraxial (undistorted) affine grid using central 35% of points (minimum 6)
        r_uv = np.hypot(uv_c[:, 0], uv_c[:, 1])
        inner_count = max(6, min(n_pts, int(round(n_pts * 0.35))))
        inner_idx = np.argsort(r_uv)[:inner_count]
        design_inner = np.column_stack([uv_c[inner_idx], np.ones(inner_count, dtype=np.float64)])
        coef, _, _, _ = np.linalg.lstsq(design_inner, xy[inner_idx], rcond=None)

        design_all = np.column_stack([uv_c, np.ones(n_pts, dtype=np.float64)])
        xy_ideal = design_all @ coef
        cx, cy = float(coef[2, 0]), float(coef[2, 1])

        r_ideal = np.hypot(xy_ideal[:, 0] - cx, xy_ideal[:, 1] - cy)
        r_actual = np.hypot(xy[:, 0] - cx, xy[:, 1] - cy)
        r_max = float(np.max(r_ideal))
        if r_max <= 1e-6:
            raise ValueError("偵測到的格點半徑過小，無法計算畸變率。")

        # Filter out near-center points (< 8% of max radius) to avoid small-denominator noise
        valid_mask = r_ideal >= (0.08 * r_max)
        if int(np.sum(valid_mask)) < 4:
            valid_mask = r_ideal > 1e-3

        field_pct = (r_ideal[valid_mask] / r_max) * 100.0
        dist_pct = ((r_actual[valid_mask] - r_ideal[valid_mask]) / r_ideal[valid_mask]) * 100.0

        order = np.argsort(field_pct)
        field_sorted = field_pct[order]
        dist_sorted = dist_pct[order]

        # Fit smooth Brown-Conrady radial distortion curve: D(r) = k1*r^2 + k2*r^4
        r_norm = field_sorted / 100.0
        poly_design = np.column_stack([r_norm**2, r_norm**4])
        poly_coef, _, _, _ = np.linalg.lstsq(poly_design, dist_sorted, rcond=None)
        fit_field = np.linspace(0.0, 100.0, 101)
        fit_rn = fit_field / 100.0
        fit_dist = poly_coef[0] * (fit_rn**2) + poly_coef[1] * (fit_rn**4)

        max_opt = float(np.max(dist_sorted))
        min_opt = float(np.min(dist_sorted))
        smia_tv = _compute_smia_tv_distortion(uv, xy)

        # Radial profile summary table (5 field zones)
        table_rows: list[dict[str, Any]] = []
        edges = [0.0, 20.0, 40.0, 60.0, 80.0, 100.1]
        for i in range(5):
            lo, hi = edges[i], edges[i + 1]
            in_bin = (field_sorted >= lo) & (field_sorted < hi)
            center_f = 0.5 * (lo + min(hi, 100.0))
            rn = center_f / 100.0
            fit_val = float(poly_coef[0] * (rn**2) + poly_coef[1] * (rn**4))
            mean_val = float(np.mean(dist_sorted[in_bin])) if np.any(in_bin) else fit_val
            table_rows.append(
                {
                    "zone": f"{int(lo)}%–{int(min(hi, 100.0))}%",
                    "count": int(np.sum(in_bin)),
                    "mean_distortion_pct": mean_val,
                    "fit_distortion_pct": fit_val,
                }
            )

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={
                "max_optical_distortion_pct": max_opt,
                "min_optical_distortion_pct": min_opt,
                "smia_tv_distortion_pct": smia_tv,
                "detected_points": float(n_pts),
            },
            tables={"radial_profile": table_rows},
            curves={
                "distortion_measured": (field_sorted.tolist(), dist_sorted.tolist()),
                "distortion_fit": (fit_field.tolist(), fit_dist.tolist()),
            },
            metadata={
                "chart_type": chart_type,
                "chart_label": CHART_TYPE_LABELS[chart_type],
                "roi_offset": (x0, y0),
                "roi_size": (w, h),
                "grid_cols": int(len(np.unique(np.round(uv[:, 0])))),
                "grid_rows": int(len(np.unique(np.round(uv[:, 1])))),
                "k1_pct": float(poly_coef[0]),
                "k2_pct": float(poly_coef[1]),
            },
        )
