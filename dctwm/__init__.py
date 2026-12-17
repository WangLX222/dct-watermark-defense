"""dctwm —— DCT 中频扩频零比特图像水印工具包。

提供五大相互独立的功能：
  1. 水印嵌入（``embed`` / ``WatermarkEngine.embed``）；
  2. 盲检测（``detect`` / ``WatermarkEngine.detect``）；
  3. 鲁棒性基准评测（``dctwm.benchmark.run_benchmark`` + ``dctwm.attacks``）；
  4. 目录级批量处理（``dctwm.batch.batch_embed`` / ``batch_detect``）；
  5. 命令行与交互式菜单（``dctwm`` / ``python -m dctwm`` / ``dctwm.interactive``）。

公共 API::

    import dctwm
    embedded = dctwm.embed(image)
    prob = dctwm.detect(embedded)
"""
from __future__ import annotations

from ._version import __version__
from .api import detect, embed, embed_with_quality, info
from .runtime import (
    EmbedResult,
    EngineConfigurationError,
    ImageValidationError,
    WatermarkEngine,
    WatermarkError,
    get_engine,
)

__all__ = [
    "__version__",
    "embed",
    "embed_with_quality",
    "detect",
    "info",
    "WatermarkEngine",
    "EmbedResult",
    "WatermarkError",
    "ImageValidationError",
    "EngineConfigurationError",
    "get_engine",
]