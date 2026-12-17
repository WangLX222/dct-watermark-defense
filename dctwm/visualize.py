"""可视化：对比面板（原图 / 嵌入图 / 放大差异）与 ROC、分数分布绘图。

全部基于 Pillow 绘制，不依赖 matplotlib；中文字体优先使用系统微软雅黑/宋体，
在无中文字体的环境下自动回退到 Pillow 默认字体（英文标签不受影响）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .metrics import roc_auc, roc_curve

_CJK_FONTS = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simsun.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
)
_LATIN_FONTS = (
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)
_CURVE_COLORS = ("#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#17becf", "#7f7f7f")


def _font(size: int = 16, *, cjk: bool = True):
    from PIL import ImageFont

    candidates = (_CJK_FONTS + _LATIN_FONTS) if cjk else (_LATIN_FONTS + _CJK_FONTS)
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


# --------------------------------------------------------------------------- #
# 图像对比面板
# --------------------------------------------------------------------------- #
def amplified_diff(original: np.ndarray, embedded: np.ndarray, gain: int = 10) -> np.ndarray:
    """嵌入前后逐像素绝对差放大 ``gain`` 倍后的可视化图（uint8）。"""
    a = np.asarray(original, dtype=np.int16)
    b = np.asarray(embedded, dtype=np.int16)
    if a.shape != b.shape:
        raise ValueError(f"图像形状不一致: {a.shape} vs {b.shape}")
    diff = np.abs(a - b) * int(gain)
    return np.clip(diff, 0, 255).astype(np.uint8)


def comparison_panel(original: np.ndarray, embedded: np.ndarray, gain: int = 10) -> np.ndarray:
    """横向拼接三幅图：原图 | 嵌入图 | 放大差异图。"""
    diff = amplified_diff(original, embedded, gain=gain)
    return np.concatenate(
        [np.asarray(original, dtype=np.uint8), np.asarray(embedded, dtype=np.uint8), diff], axis=1
    )


def save_comparison(
    path: Path | str, original: np.ndarray, embedded: np.ndarray, gain: int = 10
) -> Path:
    """保存三拼对比图到 ``path``。"""
    from .data import save_image

    return save_image(path, comparison_panel(original, embedded, gain=gain))


# --------------------------------------------------------------------------- #
# 通用绘图工具
# --------------------------------------------------------------------------- #
def _new_canvas(width: int, height: int, background: str = "#ffffff"):
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (width, height), background)
    return image, ImageDraw.Draw(image)


def _draw_legend(draw, entries: Sequence[tuple[str, str]], x: int, y: int, font) -> None:
    """在 ``(x, y)`` 处绘制带边框的图例，条目为 ``(颜色, 文本)``。"""
    line_h = 24
    text_w = max(draw.textlength(text, font=font) for _, text in entries)
    box_w = int(36 + text_w + 16)
    box_h = int(len(entries) * line_h + 14)
    draw.rounded_rectangle([x, y, x + box_w, y + box_h], radius=6, fill="#ffffff", outline="#bbbbbb")
    for i, (color, text) in enumerate(entries):
        cy = y + 8 + i * line_h + line_h // 2
        draw.line([(x + 10, cy), (x + 30, cy)], fill=color, width=3)
        draw.text((x + 36, cy - 9), text, fill="#222222", font=font)


def plot_roc_curves(
    curves: Mapping[str, tuple[Sequence[float], Sequence[float]]],
    out_path: Path | str,
    *,
    title: str = "ROC curves",
    width: int = 800,
    height: int = 680,
) -> Path:
    """绘制一条或多条 ROC 曲线并保存为 PNG。

    ``curves`` 映射 ``标签 -> (正样本分数, 负样本分数)``。
    """
    if not curves:
        raise ValueError("至少需要一条 ROC 曲线")
    image, draw = _new_canvas(width, height)
    font = _font(16)
    font_small = _font(13)
    font_title = _font(22)
    left, right, top, bottom = 90, 40, 75, 80
    plot_w, plot_h = width - left - right, height - top - bottom

    def to_xy(fpr: float, tpr: float) -> tuple[float, float]:
        return left + fpr * plot_w, top + (1.0 - tpr) * plot_h

    # 背景与网格
    draw.rectangle([left, top, left + plot_w, top + plot_h], outline="#333333", width=2)
    for k in range(1, 5):
        frac = k / 5.0
        gx = left + frac * plot_w
        gy = top + (1.0 - frac) * plot_h
        draw.line([(gx, top), (gx, top + plot_h)], fill="#e3e3e3", width=1)
        draw.line([(left, gy), (left + plot_w, gy)], fill="#e3e3e3", width=1)
    for k in range(6):
        frac = k / 5.0
        gx = left + frac * plot_w
        gy = top + (1.0 - frac) * plot_h
        draw.text((gx - 8, top + plot_h + 10), f"{frac:.1f}", fill="#555555", font=font_small)
        draw.text((left - 46, gy - 9), f"{frac:.1f}", fill="#555555", font=font_small)

    # 随机对角线（虚线）
    for i in range(0, 20, 2):
        x0, y0 = to_xy(i / 20.0, i / 20.0)
        x1, y1 = to_xy((i + 1) / 20.0, (i + 1) / 20.0)
        draw.line([(x0, y0), (x1, y1)], fill="#999999", width=1)

    # 曲线
    legend_entries: list[tuple[str, str]] = []
    for idx, (label, (pos, neg)) in enumerate(curves.items()):
        fpr, tpr, _ = roc_curve(pos, neg)
        pts = [to_xy(float(f), float(t)) for f, t in zip(fpr, tpr)]
        pts.append(to_xy(1.0, 1.0))
        color = _CURVE_COLORS[idx % len(_CURVE_COLORS)]
        draw.line(pts, fill=color, width=3, joint="curve")
        auc = roc_auc(pos, neg)
        legend_entries.append((color, f"{label}  AUC={auc:.3f}"))

    # 标题与坐标轴说明
    title_w = draw.textlength(title, font=font_title)
    draw.text(((width - title_w) / 2, 22), title, fill="#111111", font=font_title)
    x_label = "False Positive Rate (FPR)"
    draw.text((left + (plot_w - draw.textlength(x_label, font=font)) / 2, height - 36), x_label, fill="#333333", font=font)
    draw.text((18, top - 24), "True Positive Rate (TPR)", fill="#333333", font=font_small)

    # 图例放在右下角内部
    line_h = 24
    legend_w = int(max(draw.textlength(t, font=font_small) for _, t in legend_entries) + 60)
    legend_h = len(legend_entries) * line_h + 16
    lx = max(left + 8, left + plot_w - legend_w - 10)
    ly = max(top + 8, top + plot_h - legend_h - 10)
    _draw_legend(draw, legend_entries, lx, ly, font_small)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, format="PNG")
    return out


def plot_score_histogram(
    pos: Sequence[float],
    neg: Sequence[float],
    out_path: Path | str,
    *,
    bins: int = 20,
    title: str = "Detector score distribution",
    width: int = 800,
    height: int = 560,
) -> Path:
    """绘制正/负样本的检测分数直方图（半透明叠加）。"""
    from PIL import Image, ImageDraw

    p = np.asarray(list(pos), dtype=np.float64)
    n = np.asarray(list(neg), dtype=np.float64)
    if p.size == 0 or n.size == 0:
        raise ValueError("正负样本分数都不能为空")
    edges = np.linspace(0.0, 1.0, bins + 1)
    hist_p, _ = np.histogram(np.clip(p, 0.0, 1.0), bins=edges)
    hist_n, _ = np.histogram(np.clip(n, 0.0, 1.0), bins=edges)
    density_p = hist_p / max(1, p.size)
    density_n = hist_n / max(1, n.size)
    max_y = max(float(density_p.max()), float(density_n.max()), 1e-6)

    base, draw = _new_canvas(width, height)
    font = _font(15)
    font_small = _font(12)
    font_title = _font(20)
    left, right, top, bottom = 80, 30, 65, 70
    plot_w, plot_h = width - left - right, height - top - bottom

    def y_of(v: float) -> float:
        return top + (1.0 - v / (max_y * 1.1)) * plot_h

    # 网格与刻度
    draw.rectangle([left, top, left + plot_w, top + plot_h], outline="#333333", width=2)
    for k in range(5):
        frac = k / 4.0
        gy = top + (1.0 - frac) * plot_h
        draw.line([(left, gy), (left + plot_w, gy)], fill="#e3e3e3", width=1)
        draw.text((left - 52, gy - 8), f"{frac * max_y * 1.1:.2f}", fill="#555555", font=font_small)
    for k in range(6):
        frac = k / 5.0
        gx = left + frac * plot_w
        draw.text((gx - 8, top + plot_h + 10), f"{frac:.1f}", fill="#555555", font=font_small)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    bar_w = plot_w / bins
    for i in range(bins):
        x0 = left + i * bar_w + 1
        x1 = left + (i + 1) * bar_w - 1
        if hist_n[i] > 0:
            odraw.rectangle([x0, y_of(density_n[i]), x1, top + plot_h], fill=(31, 119, 180, 110))
        if hist_p[i] > 0:
            odraw.rectangle([x0, y_of(density_p[i]), x1, top + plot_h], fill=(214, 39, 40, 110))
    composed = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(composed)
    draw.rectangle([left, top, left + plot_w, top + plot_h], outline="#333333", width=2)

    title_w = draw.textlength(title, font=font_title)
    draw.text(((width - title_w) / 2, 20), title, fill="#111111", font=font_title)
    x_label = "watermark_probability"
    draw.text((left + (plot_w - draw.textlength(x_label, font=font)) / 2, height - 34), x_label, fill="#333333", font=font)
    draw.text((14, top - 22), "fraction of images", fill="#333333", font=font_small)

    entries = [("#1f77b4", f"negative / clean (n={n.size})"), ("#d62728", f"positive / watermarked (n={p.size})")]
    box_w = int(max(draw.textlength(t, font=font_small) for _, t in entries) + 60)
    _draw_legend(draw, entries, left + plot_w - box_w - 10, top + 10, font_small)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    composed.save(out, format="PNG")
    return out


__all__ = [
    "amplified_diff",
    "comparison_panel",
    "save_comparison",
    "plot_roc_curves",
    "plot_score_histogram",
]