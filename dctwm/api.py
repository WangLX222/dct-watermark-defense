"""对外的高层函数式 API（供第三方程序直接导入使用）。

示例::

    import dctwm
    embedded = dctwm.embed(rgb_uint8_image)          # 嵌入水印
    prob = dctwm.detect(embedded)                     # 盲检测概率
"""
from __future__ import annotations

from typing import Any

import numpy as np

from .runtime import EmbedResult, get_engine


def embed(image: np.ndarray) -> np.ndarray:
    """对单张 RGB uint8 图像嵌入水印，返回新的 uint8 图像。"""
    return get_engine().embed(image)


def embed_with_quality(image: np.ndarray) -> EmbedResult:
    """嵌入水印并返回嵌入图与 PSNR/SSIM 等质量指标。"""
    return get_engine().embed_with_quality(image)


def detect(image: np.ndarray) -> float:
    """返回图像含水印的概率（[0,1]，越接近 1 越可能含水印）。"""
    return get_engine().detect(image)


def info() -> dict[str, Any]:
    """返回当前引擎的配置摘要。"""
    return get_engine().info()


__all__ = ["embed", "embed_with_quality", "detect", "info"]