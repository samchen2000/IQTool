"""Standard color space conversions (IEC 61966-2-1 sRGB <-> Linear RGB, BT.709 Luma, CIE Lab, Delta E)."""

from __future__ import annotations

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer, TransferFunction

# D65 standard white point in CIE XYZ (Y = 1.0)
_D65_WHITE = np.array([0.95047, 1.00000, 1.08883], dtype=np.float64)

# Linear sRGB (D65) -> CIE XYZ matrix
_SRGB_TO_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ],
    dtype=np.float64,
)


def srgb_to_linear(arr: np.ndarray) -> np.ndarray:
    """Convert sRGB float array to Linear RGB using exact IEC 61966-2-1 EOTF.

    Negative values are safely clamped to 0.0; values > 1.0 follow the power branch
    to preserve HDR headroom without producing NaNs.
    Uses pure float32 in-place operations on a fresh output buffer to minimize peak RAM.
    """
    out = np.array(arr, dtype=np.float32, copy=True, order="C")
    np.maximum(out, np.float32(0.0), out=out)
    low_mask = out <= np.float32(0.04045)
    high_mask = ~low_mask

    if np.any(low_mask):
        out[low_mask] *= np.float32(1.0 / 12.92)
    if np.any(high_mask):
        hi = out[high_mask]
        hi += np.float32(0.055)
        hi *= np.float32(1.0 / 1.055)
        np.power(hi, np.float32(2.4), out=hi)
        out[high_mask] = hi
    return out


def linear_to_srgb(arr: np.ndarray) -> np.ndarray:
    """Convert Linear RGB float array to sRGB using exact IEC 61966-2-1 OETF.

    Negative values are safely clamped to 0.0; values > 1.0 follow the power branch
    to preserve HDR headroom without producing NaNs.
    Uses pure float32 in-place operations on a fresh output buffer to minimize peak RAM.
    """
    out = np.array(arr, dtype=np.float32, copy=True, order="C")
    np.maximum(out, np.float32(0.0), out=out)
    low_mask = out <= np.float32(0.0031308)
    high_mask = ~low_mask

    if np.any(low_mask):
        out[low_mask] *= np.float32(12.92)
    if np.any(high_mask):
        hi = out[high_mask]
        np.power(hi, np.float32(1.0 / 2.4), out=hi)
        hi *= np.float32(1.055)
        hi -= np.float32(0.055)
        out[high_mask] = hi
    return out


def ensure_transfer(image: ImageBuffer, target: TransferFunction) -> ImageBuffer:
    """Convert an ImageBuffer to the requested transfer space if needed (non-mutating)."""
    if image.transfer == target:
        return image
    if target == "LINEAR":
        converted = srgb_to_linear(image.data)
    elif target == "sRGB":
        converted = linear_to_srgb(image.data)
    else:
        raise ValueError(f"Unsupported transfer function: {target}")
    return image.clone(data=converted, transfer=target)


def rgb_to_luma(arr: np.ndarray) -> np.ndarray:
    """Compute Rec.709 luminance Y = 0.2126*R + 0.7152*G + 0.0722*B."""
    x = np.asarray(arr, dtype=np.float32)
    if x.ndim == 2:
        return np.ascontiguousarray(x, dtype=np.float32)
    luma = 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]
    return np.ascontiguousarray(luma, dtype=np.float32)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert sRGB array in [0, 1] (shape (..., 3)) to CIE L*a*b* (D65)."""
    x = np.clip(np.asarray(rgb, dtype=np.float64), 0.0, 1.0)
    lin = np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))
    xyz = np.tensordot(lin, _SRGB_TO_XYZ.T, axes=([-1], [0]))
    xyz_norm = xyz / _D65_WHITE

    epsilon = 216.0 / 24389.0  # (6/29)^3
    kappa = 24389.0 / 27.0

    f = np.where(
        xyz_norm > epsilon,
        np.cbrt(xyz_norm),
        (kappa * xyz_norm + 16.0) / 116.0,
    )
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def delta_e_76(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Compute CIE76 Euclidean color difference Delta E."""
    diff = np.asarray(lab1, dtype=np.float64) - np.asarray(lab2, dtype=np.float64)
    return np.sqrt(np.sum(diff * diff, axis=-1))


def delta_c_ab(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Compute CIE Lab chromaticity difference ΔCab* = sqrt((a1 - a2)^2 + (b1 - b2)^2)."""
    a_diff = np.asarray(lab1, dtype=np.float64)[..., 1] - np.asarray(lab2, dtype=np.float64)[..., 1]
    b_diff = np.asarray(lab1, dtype=np.float64)[..., 2] - np.asarray(lab2, dtype=np.float64)[..., 2]
    return np.sqrt(a_diff * a_diff + b_diff * b_diff)


def delta_e_2000(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Compute CIEDE2000 color difference (Sharma et al. 2005)."""
    lab1 = np.asarray(lab1, dtype=np.float64)
    lab2 = np.asarray(lab2, dtype=np.float64)

    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]

    C1 = np.sqrt(a1 * a1 + b1 * b1)
    C2 = np.sqrt(a2 * a2 + b2 * b2)
    C_bar = 0.5 * (C1 + C2)

    C_bar7 = np.power(C_bar, 7.0)
    G = 0.5 * (1.0 - np.sqrt(C_bar7 / (C_bar7 + 25.0**7)))

    a1_prime = (1.0 + G) * a1
    a2_prime = (1.0 + G) * a2

    C1_prime = np.sqrt(a1_prime * a1_prime + b1 * b1)
    C2_prime = np.sqrt(a2_prime * a2_prime + b2 * b2)

    h1_prime = np.degrees(np.arctan2(b1, a1_prime)) % 360.0
    h2_prime = np.degrees(np.arctan2(b2, a2_prime)) % 360.0
    h1_prime = np.where((C1_prime == 0.0), 0.0, h1_prime)
    h2_prime = np.where((C2_prime == 0.0), 0.0, h2_prime)

    dL_prime = L2 - L1
    dC_prime = C2_prime - C1_prime

    dh_raw = h2_prime - h1_prime
    dh_prime = np.where(
        (C1_prime * C2_prime) == 0.0,
        0.0,
        np.where(
            np.abs(dh_raw) <= 180.0,
            dh_raw,
            np.where(dh_raw > 180.0, dh_raw - 360.0, dh_raw + 360.0),
        ),
    )
    dH_prime = 2.0 * np.sqrt(C1_prime * C2_prime) * np.sin(np.radians(dh_prime / 2.0))

    L_bar_prime = 0.5 * (L1 + L2)
    C_bar_prime = 0.5 * (C1_prime + C2_prime)

    h_sum = h1_prime + h2_prime
    h_diff = np.abs(h1_prime - h2_prime)
    h_bar_prime = np.where(
        (C1_prime * C2_prime) == 0.0,
        h_sum,
        np.where(
            h_diff <= 180.0,
            0.5 * h_sum,
            np.where(h_sum < 360.0, 0.5 * (h_sum + 360.0), 0.5 * (h_sum - 360.0)),
        ),
    )

    T = (
        1.0
        - 0.17 * np.cos(np.radians(h_bar_prime - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * h_bar_prime))
        + 0.32 * np.cos(np.radians(3.0 * h_bar_prime + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * h_bar_prime - 63.0))
    )

    d_theta = 30.0 * np.exp(-np.square((h_bar_prime - 275.0) / 25.0))
    C_bar_prime7 = np.power(C_bar_prime, 7.0)
    R_C = 2.0 * np.sqrt(C_bar_prime7 / (C_bar_prime7 + 25.0**7))

    L_term = np.square(L_bar_prime - 50.0)
    S_L = 1.0 + (0.015 * L_term) / np.sqrt(20.0 + L_term)
    S_C = 1.0 + 0.045 * C_bar_prime
    S_H = 1.0 + 0.015 * C_bar_prime * T
    R_T = -np.sin(np.radians(2.0 * d_theta)) * R_C

    term_L = dL_prime / S_L
    term_C = dC_prime / S_C
    term_H = dH_prime / S_H

    return np.sqrt(
        np.maximum(0.0, term_L * term_L + term_C * term_C + term_H * term_H + R_T * term_C * term_H)
    )
