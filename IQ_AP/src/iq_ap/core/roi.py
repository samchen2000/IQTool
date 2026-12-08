"""ROI geometry models for general metrics, MTF(SFR), ColorChecker (per-patch), and 5-zone Uniformity."""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class RectROI:
    """Axis-aligned rectangular ROI in pixel coordinates."""

    x: float
    y: float
    width: float
    height: float

    def clamp_bounds(self, img_w: int, img_h: int) -> tuple[int, int, int, int]:
        """Return clamped integer slice bounds (x0, y0, x1, y1)."""
        x0 = max(0, min(img_w - 1, int(round(self.x))))
        y0 = max(0, min(img_h - 1, int(round(self.y))))
        x1 = max(x0 + 1, min(img_w, int(round(self.x + self.width))))
        y1 = max(y0 + 1, min(img_h, int(round(self.y + self.height))))
        return x0, y0, x1, y1

    def slice_array(self, arr: np.ndarray) -> np.ndarray:
        """Return a view of the array within this ROI."""
        h, w = arr.shape[:2]
        x0, y0, x1, y1 = self.clamp_bounds(w, h)
        return arr[y0:y1, x0:x1]


@dataclass
class PatchROI:
    """Single ColorChecker patch ROI with independent position and size."""

    patch_id: int  # 1..24
    cx: float
    cy: float
    width: float
    height: float
    overridden: bool = False

    def to_rect(self) -> RectROI:
        return RectROI(
            x=self.cx - self.width * 0.5,
            y=self.cy - self.height * 0.5,
            width=max(1.0, self.width),
            height=max(1.0, self.height),
        )


@dataclass
class ColorCheckerROI:
    """Manual 4-corner ColorChecker alignment + 24 independently editable PatchROIs.

    Corners order: [Top-Left, Top-Right, Bottom-Right, Bottom-Left] in image pixels.
    """

    corners: list[tuple[float, float]]
    default_patch_scale: float = 0.5
    patches: list[PatchROI] = field(default_factory=list)

    def __post_init__(self) -> None:
        if len(self.corners) != 4:
            raise ValueError("ColorCheckerROI requires exactly 4 corner points [TL, TR, BR, BL].")
        if len(self.patches) != 24:
            self.recompute_patches(respect_overrides=False)

    @classmethod
    def from_image_bounds(
        cls,
        img_w: int,
        img_h: int,
        margin: float = 0.15,
        default_patch_scale: float = 0.5,
    ) -> ColorCheckerROI:
        """Create a default centered 4-corner ColorChecker ROI inside the image."""
        x0 = img_w * margin
        x1 = img_w * (1.0 - margin)
        y0 = img_h * margin
        y1 = img_h * (1.0 - margin)
        return cls(
            corners=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
            default_patch_scale=default_patch_scale,
        )

    def recompute_patches(self, respect_overrides: bool = True) -> list[PatchROI]:
        """Project a 6x4 ColorChecker grid via homography from the 4 corners.

        When `respect_overrides=True`, any patch previously customized by the user
        keeps its exact `(cx, cy, width, height)`.
        """
        src = np.array(
            [[0.0, 0.0], [6.0, 0.0], [6.0, 4.0], [0.0, 4.0]],
            dtype=np.float32,
        )
        dst = np.array(self.corners, dtype=np.float32)
        H = cv2.getPerspectiveTransform(src, dst)

        existing_by_id = {p.patch_id: p for p in self.patches}
        scale = float(np.clip(self.default_patch_scale, 0.1, 0.95))
        half = 0.5 * scale

        updated: list[PatchROI] = []
        for row in range(4):
            for col in range(6):
                patch_id = row * 6 + col + 1
                prev = existing_by_id.get(patch_id)
                if respect_overrides and prev is not None and prev.overridden:
                    updated.append(prev)
                    continue

                gx = col + 0.5
                gy = row + 0.5
                sample_pts = np.array(
                    [
                        [[gx, gy]],
                        [[gx - half, gy]],
                        [[gx + half, gy]],
                        [[gx, gy - half]],
                        [[gx, gy + half]],
                    ],
                    dtype=np.float32,
                )
                proj = cv2.perspectiveTransform(sample_pts, H)[:, 0, :]
                cx, cy = float(proj[0, 0]), float(proj[0, 1])
                w = float(np.linalg.norm(proj[2] - proj[1]))
                h = float(np.linalg.norm(proj[4] - proj[3]))
                updated.append(
                    PatchROI(
                        patch_id=patch_id,
                        cx=cx,
                        cy=cy,
                        width=max(2.0, w),
                        height=max(2.0, h),
                        overridden=False,
                    )
                )

        self.patches = updated
        return self.patches

    def set_patch(
        self,
        patch_id: int,
        *,
        cx: float | None = None,
        cy: float | None = None,
        width: float | None = None,
        height: float | None = None,
    ) -> PatchROI:
        """Individually customize a single patch's position and/or size."""
        if not (1 <= patch_id <= 24):
            raise ValueError(f"patch_id must be in 1..24, got {patch_id}")
        patch = self.patches[patch_id - 1]
        if cx is not None:
            patch.cx = float(cx)
        if cy is not None:
            patch.cy = float(cy)
        if width is not None:
            patch.width = max(1.0, float(width))
        if height is not None:
            patch.height = max(1.0, float(height))
        patch.overridden = True
        return patch

    def reset_patch_overrides(self) -> list[PatchROI]:
        """Clear all per-patch overrides and recompute all 24 patches from the 4 corners."""
        return self.recompute_patches(respect_overrides=False)


@dataclass
class SNRROI:
    """Manual 4-corner alignment + 6 independently editable PatchROIs for ColorChecker #19-#24 (Row 4).

    Corners order: [Top-Left, Top-Right, Bottom-Right, Bottom-Left] in image pixels.
    Patches have `patch_id` 19..24 corresponding to Zones 1..6 (White -> Black).
    """

    corners: list[tuple[float, float]]
    default_patch_scale: float = 0.5
    patches: list[PatchROI] = field(default_factory=list)

    def __post_init__(self) -> None:
        if len(self.corners) != 4:
            raise ValueError("SNRROI requires exactly 4 corner points [TL, TR, BR, BL].")
        if len(self.patches) != 6:
            self.recompute_patches(respect_overrides=False)

    @classmethod
    def from_image_bounds(
        cls,
        img_w: int,
        img_h: int,
        margin: float = 0.15,
        default_patch_scale: float = 0.5,
    ) -> SNRROI:
        """Create a default 6x1 Row-4 grayscale strip ROI in the lower area of the image."""
        x0 = img_w * margin
        x1 = img_w * (1.0 - margin)
        y0 = img_h * 0.65
        y1 = img_h * 0.85
        return cls(
            corners=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
            default_patch_scale=default_patch_scale,
        )

    def recompute_patches(self, respect_overrides: bool = True) -> list[PatchROI]:
        """Project a 6x1 grayscale patch strip via homography from the 4 corners."""
        src = np.array(
            [[0.0, 0.0], [6.0, 0.0], [6.0, 1.0], [0.0, 1.0]],
            dtype=np.float32,
        )
        dst = np.array(self.corners, dtype=np.float32)
        H = cv2.getPerspectiveTransform(src, dst)

        existing_by_id = {p.patch_id: p for p in self.patches}
        scale = float(np.clip(self.default_patch_scale, 0.1, 0.95))
        half = 0.5 * scale

        updated: list[PatchROI] = []
        for col in range(6):
            patch_id = 19 + col
            prev = existing_by_id.get(patch_id)
            if respect_overrides and prev is not None and prev.overridden:
                updated.append(prev)
                continue

            gx = col + 0.5
            gy = 0.5
            sample_pts = np.array(
                [
                    [[gx, gy]],
                    [[gx - half, gy]],
                    [[gx + half, gy]],
                    [[gx, gy - half]],
                    [[gx, gy + half]],
                ],
                dtype=np.float32,
            )
            proj = cv2.perspectiveTransform(sample_pts, H)[:, 0, :]
            cx, cy = float(proj[0, 0]), float(proj[0, 1])
            w = float(np.linalg.norm(proj[2] - proj[1]))
            h = float(np.linalg.norm(proj[4] - proj[3]))
            updated.append(
                PatchROI(
                    patch_id=patch_id,
                    cx=cx,
                    cy=cy,
                    width=max(2.0, w),
                    height=max(2.0, h),
                    overridden=False,
                )
            )

        self.patches = updated
        return self.patches

    def set_patch(
        self,
        patch_id: int,
        *,
        cx: float | None = None,
        cy: float | None = None,
        width: float | None = None,
        height: float | None = None,
    ) -> PatchROI:
        """Individually customize one of the 6 grayscale patches (#19..#24)."""
        if not (19 <= patch_id <= 24):
            raise ValueError(f"SNR patch_id must be in 19..24, got {patch_id}")
        patch = self.patches[patch_id - 19]
        if cx is not None:
            patch.cx = float(cx)
        if cy is not None:
            patch.cy = float(cy)
        if width is not None:
            patch.width = max(1.0, float(width))
        if height is not None:
            patch.height = max(1.0, float(height))
        patch.overridden = True
        return patch

    def reset_patch_overrides(self) -> list[PatchROI]:
        """Clear all per-patch overrides and recompute all 6 patches from the 4 corners."""
        return self.recompute_patches(respect_overrides=False)


@dataclass
class UniformityZoneROI:
    """Single sampling zone for 5-zone Uniformity analysis."""

    name: str  # "Center", "TopLeft", "TopRight", "BottomLeft", "BottomRight"
    rect: RectROI


@dataclass
class UniformityROI:
    """Center + 4 Corners (5-zone) Uniformity ROI specification."""

    box_ratio: float = 1.0 / 6.0  # sampling box width/height as 1/6 of image dimensions
    margin_ratio: float = 0.05  # distance from image edge to corner box border
    zone_overrides: dict[str, tuple[float, float]] = field(default_factory=dict)

    def set_zone_position(self, name: str, x: float, y: float) -> None:
        """Override the top-left (x, y) position of a specific uniformity zone."""
        self.zone_overrides[name] = (float(x), float(y))

    def reset_zone_overrides(self) -> None:
        """Clear manual zone position overrides and revert to default 5-zone layout."""
        self.zone_overrides.clear()

    def build_zones(self, img_w: int, img_h: int) -> list[UniformityZoneROI]:
        """Generate the 5 sampling zones (Center + TL/TR/BL/BR) for given image size."""
        box_ratio = float(np.clip(self.box_ratio, 0.02, 0.35))
        margin_ratio = float(np.clip(self.margin_ratio, 0.0, 0.25))

        bw = max(2.0, img_w * box_ratio)
        bh = max(2.0, img_h * box_ratio)
        mx = img_w * margin_ratio
        my = img_h * margin_ratio

        cx = (img_w - bw) * 0.5
        cy = (img_h - bh) * 0.5
        rx = max(0.0, img_w - mx - bw)
        by = max(0.0, img_h - my - bh)

        defaults = [
            ("Center", cx, cy),
            ("TopLeft", mx, my),
            ("TopRight", rx, my),
            ("BottomLeft", mx, by),
            ("BottomRight", rx, by),
        ]
        zones: list[UniformityZoneROI] = []
        max_x = max(0.0, img_w - bw)
        max_y = max(0.0, img_h - bh)
        for name, dx, dy in defaults:
            if name in self.zone_overrides:
                ox, oy = self.zone_overrides[name]
                zx = float(np.clip(ox, 0.0, max_x))
                zy = float(np.clip(oy, 0.0, max_y))
            else:
                zx, zy = dx, dy
            zones.append(UniformityZoneROI(name, RectROI(zx, zy, bw, bh)))
        return zones
