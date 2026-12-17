"""评价指标：图像质量（MSE/PSNR/SSIM）与水印检测性能（ROC-AUC/TPR/FPR 等）。

所有函数只依赖 ``numpy`` 与 ``scipy.ndimage``，输入均为数组，不读写文件。

* PSNR 按 ``10*log10(L^2 / MSE)`` 定义，``L=255``；
* SSIM 采用 Wang 等 (2004) 的高斯窗局部统计量实现（σ=1.5），
  在亮度通道上计算后取全图均值；
* ROC-AUC 采用 Mann-Whitney 秩和统计量，对并列分数取平均秩。
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

import numpy as np

# --------------------------------------------------------------------------- #
# 基础图像质量指标
# --------------------------------------------------------------------------- #


def _as_float_array(a: Any, name: str = "array") -> np.ndarray:
    arr = np.asarray(a, dtype=np.float64)
    if arr.size == 0:
        raise ValueError(f"{name} 不能为空数组")
    return arr


def _check_same_shape(a: np.ndarray, b: np.ndarray) -> None:
    if a.shape != b.shape:
        raise ValueError(f"数组形状不一致: {a.shape} vs {b.shape}")


def mse(a: Any, b: Any) -> float:
    """均方误差（像素域）。"""
    x = _as_float_array(a, "a")
    y = _as_float_array(b, "b")
    _check_same_shape(x, y)
    return float(np.mean((x - y) ** 2))


def psnr(a: Any, b: Any, data_range: float = 255.0) -> float:
    """峰值信噪比（dB）；两图完全相同时返回 ``inf``。"""
    err = mse(a, b)
    if err == 0.0:
        return float("inf")
    return float(10.0 * np.log10((float(data_range) ** 2) / err))


def luminance(image: Any) -> np.ndarray:
    """提取亮度通道：RGB 按 BT.601（0.299/0.587/0.114），单通道原样返回。"""
    arr = _as_float_array(image, "image")
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        channels = arr.shape[2]
        if channels == 1:
            return arr[..., 0]
        if channels >= 3:
            return 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    raise ValueError(f"不支持的图像形状: {arr.shape}")


def ssim(
    a: Any,
    b: Any,
    *,
    data_range: float = 255.0,
    sigma: float = 1.5,
    truncate: float = 3.5,
) -> float:
    """结构相似度 SSIM（高斯加权窗，Wang et al. 2004）。

    在亮度通道上计算局部均值、方差与协方差，逐像素得到 SSIM 图后取均值。
    两图完全一致时返回 1.0。
    """
    from scipy.ndimage import gaussian_filter

    x = luminance(a)
    y = luminance(b)
    _check_same_shape(x, y)
    c1 = (0.01 * float(data_range)) ** 2
    c2 = (0.03 * float(data_range)) ** 2

    mu_x = gaussian_filter(x, sigma=sigma, truncate=truncate, mode="reflect")
    mu_y = gaussian_filter(y, sigma=sigma, truncate=truncate, mode="reflect")
    mu_xx = mu_x * mu_x
    mu_yy = mu_y * mu_y
    mu_xy = mu_x * mu_y

    sigma_xx = gaussian_filter(x * x, sigma=sigma, truncate=truncate, mode="reflect") - mu_xx
    sigma_yy = gaussian_filter(y * y, sigma=sigma, truncate=truncate, mode="reflect") - mu_yy
    sigma_xy = gaussian_filter(x * y, sigma=sigma, truncate=truncate, mode="reflect") - mu_xy
    sigma_xx = np.maximum(sigma_xx, 0.0)
    sigma_yy = np.maximum(sigma_yy, 0.0)

    numerator = (2.0 * mu_xy + c1) * (2.0 * sigma_xy + c2)
    denominator = (mu_xx + mu_yy + c1) * (sigma_xx + sigma_yy + c2)
    score = float(np.mean(numerator / denominator))
    return float(np.clip(score, -1.0, 1.0))


def pixel_change_stats(original: Any, modified: Any) -> dict[str, Any]:
    """统计改动像素数与最大绝对误差，用于评估不可感知性。"""
    x = np.asarray(original)
    y = np.asarray(modified)
    _check_same_shape(x, y)
    diff = np.abs(x.astype(np.int64) - y.astype(np.int64))
    if diff.ndim == 3:
        changed_mask = np.any(diff > 0, axis=-1)
    else:
        changed_mask = diff > 0
    total = int(changed_mask.size)
    changed = int(changed_mask.sum())
    return {
        "changed_pixels": changed,
        "total_pixels": total,
        "changed_ratio": changed / total if total else 0.0,
        "max_abs_diff": int(diff.max()) if diff.size else 0,
        "mean_abs_diff": float(diff.mean()) if diff.size else 0.0,
    }


# --------------------------------------------------------------------------- #
# 检测性能指标
# --------------------------------------------------------------------------- #
def _positive_negative(pos: Iterable[float], neg: Iterable[float]) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(list(pos) if not isinstance(pos, np.ndarray) else pos, dtype=np.float64).ravel()
    n = np.asarray(list(neg) if not isinstance(neg, np.ndarray) else neg, dtype=np.float64).ravel()
    if p.size == 0 or n.size == 0:
        raise ValueError("正负样本分数都不能为空")
    return p, n


def roc_auc(pos: Iterable[float], neg: Iterable[float]) -> float:
    """由正负样本分数计算 ROC 曲线下面积（越接近 1 越好，0.5 为随机）。"""
    p, n = _positive_negative(pos, neg)
    scores = np.concatenate([p, n])
    order = np.argsort(scores, kind="mergesort")
    sorted_scores = scores[order]
    ranks = np.empty(scores.shape[0], dtype=np.float64)
    i = 0
    total = scores.shape[0]
    while i < total:  # 并列分数取平均秩
        j = i
        while j + 1 < total and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        ranks[order[i : j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    rank_sum = float(ranks[: p.size].sum())
    return float((rank_sum - p.size * (p.size + 1) / 2.0) / (p.size * n.size))


def roc_curve(
    pos: Iterable[float], neg: Iterable[float]
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """返回 ``(fpr, tpr, thresholds)``，按阈值从高到低排列，末端包含 (0,0) 起点。"""
    p, n = _positive_negative(pos, neg)
    thresholds = np.unique(np.concatenate([p, n]))[::-1]
    tpr = np.array([(p >= t).mean() for t in thresholds])
    fpr = np.array([(n >= t).mean() for t in thresholds])
    # 追加 (fpr=0, tpr=0) 作为曲线起点（阈值高于所有分数）
    fpr = np.concatenate([[0.0], fpr])
    tpr = np.concatenate([[0.0], tpr])
    thresholds = np.concatenate([[np.inf], thresholds])
    return fpr, tpr, thresholds


def tpr_at_fpr(pos: Iterable[float], neg: Iterable[float], max_fpr: float = 0.05) -> float:
    """给定虚警率上限 ``max_fpr`` 时能达到的最大真阳率（TPR）。"""
    fpr, tpr, _ = roc_curve(pos, neg)
    mask = fpr <= float(max_fpr) + 1e-12
    if not np.any(mask):
        return 0.0
    return float(tpr[mask].max())


def best_threshold(pos: Iterable[float], neg: Iterable[float]) -> dict[str, float]:
    """遍历候选阈值，返回使准确率最高的阈值及其 TPR/FPR。"""
    p, n = _positive_negative(pos, neg)
    candidates = np.unique(np.concatenate([p, n]))
    # 阈值切分点为相邻唯一值中点，另加一个略小于最小值的端点
    mids = np.concatenate([[candidates[0] - 1e-6], (candidates[:-1] + candidates[1:]) / 2.0, [candidates[-1] + 1e-6]])
    best = {"threshold": 0.5, "accuracy": -1.0, "tpr": 0.0, "fpr": 0.0}
    total = p.size + n.size
    for thr in mids:
        tpr = float((p >= thr).mean())
        fpr = float((n >= thr).mean())
        accuracy = float((p.size * tpr + n.size * (1.0 - fpr)) / total)
        if accuracy > best["accuracy"]:
            best = {"threshold": float(thr), "accuracy": accuracy, "tpr": tpr, "fpr": fpr}
    return best


def expected_calibration_error(
    probabilities: Iterable[float], labels: Iterable[int], n_bins: int = 10
) -> float:
    """期望校准误差 ECE：衡量输出概率与真实频率的偏差（越小越好）。"""
    probs = np.asarray(list(probabilities) if not isinstance(probabilities, np.ndarray) else probabilities, dtype=np.float64).ravel()
    y = np.asarray(list(labels) if not isinstance(labels, np.ndarray) else labels, dtype=np.float64).ravel()
    if probs.size != y.size or probs.size == 0:
        raise ValueError("probabilities 与 labels 长度必须一致且非空")
    if not np.all((probs >= 0.0) & (probs <= 1.0)):
        raise ValueError("probabilities 必须位于 [0,1]")
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        left, right = bins[i], bins[i + 1]
        mask = (probs >= left) & (probs < right if i < n_bins - 1 else probs <= right)
        if not np.any(mask):
            continue
        conf = float(probs[mask].mean())
        acc = float(y[mask].mean())
        ece += float(mask.mean()) * abs(conf - acc)
    return float(ece)


def detection_summary(pos: Sequence[float], neg: Sequence[float]) -> dict[str, float]:
    """汇总一组正/负样本分数的检测指标，供基准报告直接序列化。"""
    p, n = _positive_negative(pos, neg)
    best = best_threshold(p, n)
    return {
        "auc": roc_auc(p, n),
        "tpr_at_fpr5": tpr_at_fpr(p, n, max_fpr=0.05),
        "pos_mean": float(p.mean()),
        "neg_mean": float(n.mean()),
        "pos_std": float(p.std(ddof=0)),
        "neg_std": float(n.std(ddof=0)),
        "threshold": float(best["threshold"]),
        "accuracy": float(best["accuracy"]),
        "tpr": float(best["tpr"]),
        "fpr": float(best["fpr"]),
        "n_pos": int(p.size),
        "n_neg": int(n.size),
    }


__all__ = [
    "mse",
    "psnr",
    "ssim",
    "luminance",
    "pixel_change_stats",
    "roc_auc",
    "roc_curve",
    "tpr_at_fpr",
    "best_threshold",
    "expected_calibration_error",
    "detection_summary",
]