"""运行时引擎：把课程题包后端与提交实现合成为一个可调用对象。

本模块封装了 ``judge_runtime.synthesize_role_module`` 的模块合成细节，
对上层（CLI、基准评测、批量处理、第三方程序）提供稳定、带输入校验的
图像级接口：

* :py:meth:`WatermarkEngine.embed`  —— 嵌入水印，返回 RGB ``uint8`` 图像；
* :py:meth:`WatermarkEngine.detect` —— 盲检测，返回 ``watermark_probability``；
* :py:meth:`WatermarkEngine.embed_with_quality` —— 嵌入并返回 PSNR/SSIM 等质量统计。

引擎既可在源码仓库中运行，也可在 PyInstaller 打包后的单文件可执行程序
（``sys.frozen``）中运行；项目根目录亦可通过环境变量 ``DCTWM_HOME`` 指定。
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .metrics import psnr, ssim

# --------------------------------------------------------------------------- #
# 常量与异常
# --------------------------------------------------------------------------- #
SUBMISSION_RELPATH = Path("submission") / "blank.py"
BACKEND_RELPATH = Path("backend") / "code" / "defense-backend.py"
RUNTIME_RELPATH = Path("judge_runtime.py")
BLOCK_SIZE = 8
MIN_SIDE = 16  # 至少容纳 2x2 个 8x8 DCT 块，保证检测统计量有意义


class WatermarkError(Exception):
    """dctwm 的基类异常。"""


class ImageValidationError(WatermarkError, ValueError):
    """输入图像不满足接口要求（形状、类型或取值范围）。"""


class EngineConfigurationError(WatermarkError, RuntimeError):
    """找不到题包文件，或合成后的模块缺少 defense / detect 符号。"""


# --------------------------------------------------------------------------- #
# 路径解析
# --------------------------------------------------------------------------- #
def _looks_like_root(candidate: Path) -> bool:
    return (
        (candidate / SUBMISSION_RELPATH).is_file()
        and (candidate / BACKEND_RELPATH).is_file()
        and (candidate / RUNTIME_RELPATH).is_file()
    )


def find_project_root(start: Path | None = None) -> Path:
    """定位包含 ``submission/blank.py``、``backend/code``、``judge_runtime.py`` 的根目录。

    查找顺序：
    1. 环境变量 ``DCTWM_HOME``；
    2. PyInstaller 冻结环境 ``sys._MEIPASS``；
    3. 从 ``start``（默认本文件所在目录）逐级向上最多 4 层；
    4. 当前工作目录及其上级。
    """
    env_home = os.environ.get("DCTWM_HOME")
    if env_home:
        root = Path(env_home).expanduser().resolve()
        if _looks_like_root(root):
            return root
        raise EngineConfigurationError(f"DCTWM_HOME 指向的目录不是有效项目根: {root}")

    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        frozen_root = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        if _looks_like_root(frozen_root):
            return frozen_root
        raise EngineConfigurationError(f"可执行程序内置资源不完整: {frozen_root}")

    bases: list[Path] = []
    origin = (start or Path(__file__).resolve().parent).resolve()
    bases.append(origin)
    try:
        bases.append(Path.cwd().resolve())
    except OSError:  # pragma: no cover - 极少数无工作目录的场景
        pass
    for base in bases:
        for candidate in (base, *base.parents[:4]):
            if _looks_like_root(candidate):
                return candidate
    raise EngineConfigurationError(
        "找不到项目根目录（需要包含 submission/blank.py、backend/code/defense-backend.py、"
        "judge_runtime.py）；可设置环境变量 DCTWM_HOME 或从仓库根目录运行。"
    )


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_python_file(path: Path, module_name: str):
    if not path.is_file():
        raise EngineConfigurationError(f"缺少文件: {path}")
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise EngineConfigurationError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# 图像校验
# --------------------------------------------------------------------------- #
def validate_rgb_image(image: Any, *, name: str = "image") -> np.ndarray:
    """校验并返回连续的 RGB ``uint8`` 图像（H×W×3）。"""
    if not isinstance(image, np.ndarray):
        try:
            image = np.asarray(image)
        except Exception as exc:  # noqa: BLE001 - 统一转为校验异常
            raise ImageValidationError(f"{name} 无法转换为 numpy 数组: {exc}") from exc
    if image.dtype != np.uint8:
        raise ImageValidationError(f"{name} 的 dtype 必须为 uint8，得到 {image.dtype}")
    if image.ndim != 3 or image.shape[2] != 3:
        raise ImageValidationError(f"{name} 形状必须为 (H, W, 3)，得到 {tuple(image.shape)}")
    h, w = int(image.shape[0]), int(image.shape[1])
    if h < MIN_SIDE or w < MIN_SIDE:
        raise ImageValidationError(
            f"{name} 尺寸至少为 {MIN_SIDE}×{MIN_SIDE}，得到 {h}×{w}"
        )
    return np.ascontiguousarray(image)


# --------------------------------------------------------------------------- #
# 结果数据类
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class EmbedResult:
    """一次水印嵌入的结果与客观质量指标。"""

    embedded: np.ndarray
    psnr: float
    ssim: float
    changed_pixels: int
    max_abs_diff: int

    def summary(self) -> dict[str, Any]:
        return {
            "psnr": round(self.psnr, 4) if np.isfinite(self.psnr) else float("inf"),
            "ssim": round(self.ssim, 6),
            "changed_pixels": int(self.changed_pixels),
            "max_abs_diff": int(self.max_abs_diff),
        }


# --------------------------------------------------------------------------- #
# 引擎
# --------------------------------------------------------------------------- #
class WatermarkEngine:
    """DCT 中频扩频水印引擎（线程安全的单次合成 + 无状态调用）。"""

    def __init__(
        self,
        root: Path | str | None = None,
        *,
        backend_path: Path | str | None = None,
        submission_path: Path | str | None = None,
        role_module_name: str = "dctwm_defense_role",
    ) -> None:
        if root is not None:
            explicit = Path(root).expanduser().resolve()
            if not _looks_like_root(explicit):
                raise EngineConfigurationError(f"指定的项目根目录无效（缺少题包文件）: {explicit}")
            self.root = explicit
        else:
            self.root = find_project_root()
        self.backend_path = Path(
            backend_path
            or os.environ.get("DCTWM_BACKEND")
            or (self.root / BACKEND_RELPATH)
        ).resolve()
        self.submission_path = Path(
            submission_path
            or os.environ.get("DCTWM_SUBMISSION")
            or (self.root / SUBMISSION_RELPATH)
        ).resolve()
        self.runtime_path = self.root / RUNTIME_RELPATH

        if not self.backend_path.is_file():
            raise EngineConfigurationError(f"缺少后端框架文件: {self.backend_path}")
        if not self.submission_path.is_file():
            raise EngineConfigurationError(f"缺少提交实现文件: {self.submission_path}")
        if not self.runtime_path.is_file():
            raise EngineConfigurationError(f"缺少模块合成运行时: {self.runtime_path}")

        self._lock = threading.Lock()
        self._backend_src = self.backend_path.read_text(encoding="utf-8")
        self._submission_src = self.submission_path.read_text(encoding="utf-8")
        self._module = self._synthesize(role_module_name)

    # ------------------------------------------------------------------ #
    def _synthesize(self, role_module_name: str):
        runtime = _load_python_file(self.runtime_path, "dctwm_judge_runtime")
        try:
            module = runtime.synthesize_role_module(
                role_module_name, self._submission_src, self._backend_src
            )
        except Exception as exc:  # noqa: BLE001 - 对外统一包装
            raise EngineConfigurationError(f"模块合成失败: {exc}") from exc
        for symbol in ("defense", "detect"):
            if not callable(getattr(module, symbol, None)):
                raise EngineConfigurationError(f"合成模块缺少可调用的 {symbol}()")
        return module

    # ------------------------------------------------------------------ #
    def embed(self, image: np.ndarray) -> np.ndarray:
        """对单张 RGB 图像嵌入水印，返回新的 ``uint8`` 图像。"""
        arr = validate_rgb_image(image)
        with self._lock:
            result = self._module.defense({"image": arr.copy()})
        if not isinstance(result, dict) or "image" not in result:
            raise WatermarkError("defense() 必须返回包含 'image' 键的字典")
        out = validate_rgb_image(result["image"], name="embedded image")
        if out.shape != arr.shape:
            raise WatermarkError(
                f"嵌入前后尺寸不一致: {arr.shape} -> {out.shape}"
            )
        return out.copy()

    def detect(self, image: np.ndarray) -> float:
        """对单张 RGB 图像做盲检测，返回 [0, 1] 区间的水印概率。"""
        arr = validate_rgb_image(image)
        with self._lock:
            result = self._module.detect({"image": arr.copy()})
        if not isinstance(result, dict) or "watermark_probability" not in result:
            raise WatermarkError("detect() 必须返回包含 'watermark_probability' 键的字典")
        try:
            prob = float(result["watermark_probability"])
        except (TypeError, ValueError) as exc:
            raise WatermarkError(f"watermark_probability 不是数值: {result!r}") from exc
        if not np.isfinite(prob) or not 0.0 <= prob <= 1.0:
            raise WatermarkError(f"watermark_probability 超出 [0,1]: {prob!r}")
        return prob

    def null_embed(self, image: np.ndarray) -> np.ndarray:
        """对照实现：不嵌入任何水印，原样返回图像（用于验证评测流水线）。"""
        arr = validate_rgb_image(image)
        func = getattr(self._module, "null_embed", None)
        if not callable(func):
            raise WatermarkError("后端框架缺少 null_embed()")
        with self._lock:
            result = func({"image": arr.copy()})
        return validate_rgb_image(result["image"], name="null_embed image").copy()

    def null_detect(self, image: np.ndarray) -> float:
        """对照实现：恒输出中性分数 0.5（随机水平）。"""
        arr = validate_rgb_image(image)
        func = getattr(self._module, "null_detect", None)
        if not callable(func):
            raise WatermarkError("后端框架缺少 null_detect()")
        with self._lock:
            result = func({"image": arr.copy()})
        return float(result["watermark_probability"])

    def embed_with_quality(self, image: np.ndarray) -> EmbedResult:
        """嵌入水印并计算 PSNR / SSIM 及像素改动统计。"""
        arr = validate_rgb_image(image)
        embedded = self.embed(arr)
        diff = np.abs(embedded.astype(np.int16) - arr.astype(np.int16))
        changed = int(np.any(diff > 0, axis=-1).sum())
        return EmbedResult(
            embedded=embedded,
            psnr=psnr(arr, embedded),
            ssim=ssim(arr, embedded),
            changed_pixels=changed,
            max_abs_diff=int(diff.max()),
        )

    # ------------------------------------------------------------------ #
    def info(self) -> dict[str, Any]:
        """返回引擎配置与算法参数摘要（供 CLI/报告使用）。"""
        raw = self._module
        selected = [tuple(int(v) for v in pos) for pos in getattr(raw, "SELECTED", [])]
        extra = [tuple(int(v) for v in pos) for pos in getattr(raw, "_EXTRA_POS", [])]
        pn = np.asarray(getattr(raw, "_PN", []), dtype=float).round(3).tolist()
        extra_pn = np.asarray(getattr(raw, "_EXTRA_PN", []), dtype=float).round(3).tolist()
        return {
            "name": "dctwm",
            "root": str(self.root),
            "backend_path": str(self.backend_path),
            "submission_path": str(self.submission_path),
            "backend_sha256": _sha256_text(self._backend_src),
            "submission_sha256": _sha256_text(self._submission_src),
            "seed": int(getattr(raw, "SEED", -1)),
            "block_size": int(getattr(raw, "BLOCK", BLOCK_SIZE)),
            "alpha": float(getattr(raw, "ALPHA", float("nan"))),
            "selected_positions": selected,
            "extra_positions": extra,
            "pn_main": pn,
            "pn_extra": extra_pn,
        }


# --------------------------------------------------------------------------- #
# 全局单例
# --------------------------------------------------------------------------- #
_ENGINE_LOCK = threading.Lock()
_ENGINE: WatermarkEngine | None = None


def get_engine(refresh: bool = False) -> WatermarkEngine:
    """获取进程级缓存的默认引擎；``refresh=True`` 时重新合成。"""
    global _ENGINE  # noqa: PLW0603 - 进程级单例
    with _ENGINE_LOCK:
        if _ENGINE is None or refresh:
            _ENGINE = WatermarkEngine()
        return _ENGINE


__all__ = [
    "WatermarkEngine",
    "EmbedResult",
    "WatermarkError",
    "ImageValidationError",
    "EngineConfigurationError",
    "find_project_root",
    "validate_rgb_image",
    "get_engine",
    "MIN_SIDE",
]