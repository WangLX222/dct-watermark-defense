"""图像与公开练习数据的读写工具。

仅处理本地文件：PNG/JPEG/BMP/TIFF/WebP 与题包自带的 ``training.npz``。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from .runtime import (
    ImageValidationError,
    WatermarkError,
    find_project_root,
    validate_rgb_image,
)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
TRAINING_RELPATH = Path("backend") / "code" / "data" / "training.npz"


def load_image(path: Path | str) -> np.ndarray:
    """读取任意常见格式图像并转为 RGB ``uint8`` 数组。"""
    from PIL import Image, UnidentifiedImageError

    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"图像文件不存在: {p}")
    try:
        with Image.open(p) as im:
            rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.uint8).copy()
    except UnidentifiedImageError as exc:
        raise WatermarkError(f"无法识别的图像文件: {p}") from exc
    return validate_rgb_image(arr, name=str(p))


def save_image(path: Path | str, image: np.ndarray, *, jpeg_quality: int = 95) -> Path:
    """保存 RGB 图像；``.jpg/.jpeg`` 使用指定质量，其余格式无损保存。"""
    from PIL import Image

    p = Path(path)
    arr = validate_rgb_image(image)
    p.parent.mkdir(parents=True, exist_ok=True)
    im = Image.fromarray(arr)
    suffix = p.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        im.save(p, format="JPEG", quality=int(jpeg_quality), subsampling=0)
    elif suffix in (".tif", ".tiff"):
        im.save(p, format="TIFF")
    elif suffix == ".webp":
        im.save(p, format="WEBP", lossless=True)
    elif suffix == ".bmp":
        im.save(p, format="BMP")
    else:
        im.save(p, format="PNG")
    return p


def list_image_files(directory: Path | str, *, recursive: bool = True) -> list[Path]:
    """列出目录下所有扩展名白名单内的图像文件（按路径排序）。"""
    root = Path(directory)
    if not root.is_dir():
        raise NotADirectoryError(f"不是目录: {root}")
    if recursive:
        found = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
    else:
        found = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
    return sorted(found, key=lambda p: str(p).lower())


def training_dataset_path(root: Path | str | None = None) -> Path:
    """返回公开练习数据 ``training.npz`` 的路径。"""
    base = Path(root).resolve() if root is not None else find_project_root()
    path = base / TRAINING_RELPATH
    if not path.is_file():
        raise FileNotFoundError(f"找不到公开练习数据: {path}")
    return path


def load_training_dataset(
    n: int | None = None, *, root: Path | str | None = None
) -> dict[str, np.ndarray]:
    """加载公开练习数据，返回 ``{"images": uint8[N,H,W,3], "sample_ids": ...}``。"""
    path = training_dataset_path(root)
    with np.load(path, allow_pickle=False) as data:
        images = np.asarray(data["images"], dtype=np.uint8)
        sample_ids = np.asarray(data["sample_ids"])
    if n is not None:
        count = max(1, min(int(n), int(images.shape[0])))
        images = images[:count]
        sample_ids = sample_ids[:count]
    return {"images": images, "sample_ids": sample_ids}


def load_training_images(n: int | None = None, *, root: Path | str | None = None) -> np.ndarray:
    """仅返回公开练习图像数组（uint8[N,H,W,3]）。"""
    return load_training_dataset(n=n, root=root)["images"]


def ensure_directory(path: Path | str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def relative_to_root(path: Path | str, root: Path | str | None = None) -> str:
    """把路径尽量表示为相对仓库根目录的形式（失败则返回原绝对路径字符串）。"""
    p = Path(path).resolve()
    base = Path(root).resolve() if root is not None else find_project_root()
    try:
        return str(p.relative_to(base)).replace(os.sep, "/")
    except ValueError:
        return str(p)


def as_image_batch(images: Any) -> list[np.ndarray]:
    """把 ndarray[N,H,W,3] 或图像序列规范化为图像列表。"""
    if isinstance(images, np.ndarray):
        if images.ndim == 4:
            return [images[i] for i in range(images.shape[0])]
        if images.ndim == 3:
            return [images]
        raise ValueError(f"无法解析的图像批形状: {images.shape}")
    batch = list(images)
    if not batch:
        raise ValueError("图像列表为空")
    return batch


def describe_batch(images: Iterable[np.ndarray]) -> dict[str, Any]:
    """返回图像批次的形状与尺寸摘要。"""
    batch = list(images)
    if not batch:
        raise ValueError("图像列表为空")
    first = np.asarray(batch[0])
    if first.ndim != 3 or first.shape[2] != 3:
        raise ImageValidationError(f"图像形状必须为 (H, W, 3)，得到 {first.shape}")
    sizes = {(int(np.asarray(im).shape[0]), int(np.asarray(im).shape[1])) for im in batch}
    return {
        "count": len(batch),
        "height": int(first.shape[0]),
        "width": int(first.shape[1]),
        "uniform_size": len(sizes) == 1,
        "sizes": sorted(sizes),
        "dtype": str(first.dtype),
    }


__all__ = [
    "IMAGE_EXTENSIONS",
    "load_image",
    "save_image",
    "list_image_files",
    "training_dataset_path",
    "load_training_dataset",
    "load_training_images",
    "ensure_directory",
    "relative_to_root",
    "as_image_batch",
    "describe_batch",
]