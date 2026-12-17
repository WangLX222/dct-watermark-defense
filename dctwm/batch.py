"""目录级批量水印嵌入与水印检测。

面向真实使用场景：给定一个包含多张图片的目录，批量嵌入并另存（保留相对目录结构），
或批量检测并输出每张图片的水印概率记录。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .data import list_image_files, load_image, relative_to_root, save_image
from .runtime import WatermarkEngine, get_engine

ProgressFn = Callable[[int, int, str], None]


def batch_embed(
    input_dir: Path | str,
    output_dir: Path | str,
    *,
    suffix: str = "_wm",
    fmt: str = "png",
    recursive: bool = True,
    verify: bool = False,
    engine: WatermarkEngine | None = None,
    progress: ProgressFn | None = None,
) -> list[dict[str, Any]]:
    """批量嵌入水印。

    参数
    ----
    input_dir / output_dir : 输入图像目录与输出目录（不存在则创建）。
    suffix : 输出文件名后缀，如 ``foo.png -> foo_wm.png``。
    fmt : 输出格式扩展名（png/jpg/webp/bmp/tif）。
    verify : 为 True 时对每张嵌入图再检测一次，记录 ``probability``。
    """
    eng = engine or get_engine()
    in_root = Path(input_dir)
    out_root = Path(output_dir)
    files = list_image_files(in_root, recursive=recursive)
    if not files:
        raise ValueError(f"目录中没有受支持的图像文件: {in_root}")
    out_root.mkdir(parents=True, exist_ok=True)
    ext = fmt.lower().lstrip(".")
    records: list[dict[str, Any]] = []
    for i, path in enumerate(files, start=1):
        rel = path.relative_to(in_root)
        out_path = (out_root / rel).with_name(f"{rel.stem}{suffix}.{ext}")
        image = load_image(path)
        res = eng.embed_with_quality(image)
        save_image(out_path, res.embedded)
        rec: dict[str, Any] = {
            "input": relative_to_root(path, eng.root),
            "output": relative_to_root(out_path, eng.root),
            "width": int(image.shape[1]),
            "height": int(image.shape[0]),
            **res.summary(),
        }
        if verify:
            rec["probability"] = round(eng.detect(res.embedded), 6)
        records.append(rec)
        if progress is not None:
            progress(i, len(files), str(rel))
    return records


def batch_detect(
    input_dir: Path | str,
    *,
    recursive: bool = True,
    threshold: float | None = None,
    engine: WatermarkEngine | None = None,
    progress: ProgressFn | None = None,
) -> list[dict[str, Any]]:
    """批量检测目录中的图片，返回每张图片的水印概率记录。

    ``threshold`` 为 None 时只给出概率；给出阈值时额外给出 ``above_threshold`` 布尔值。
    注意：检测概率以 0.5 为对称中心，实际判定阈值应结合具体业务误报要求标定。
    """
    eng = engine or get_engine()
    in_root = Path(input_dir)
    files = list_image_files(in_root, recursive=recursive)
    if not files:
        raise ValueError(f"目录中没有受支持的图像文件: {in_root}")
    records: list[dict[str, Any]] = []
    for i, path in enumerate(files, start=1):
        image = load_image(path)
        prob = eng.detect(image)
        rec: dict[str, Any] = {
            "input": relative_to_root(path, eng.root),
            "name": str(path.relative_to(in_root)).replace("\\", "/"),
            "width": int(image.shape[1]),
            "height": int(image.shape[0]),
            "watermark_probability": round(prob, 6),
        }
        if threshold is not None:
            rec["above_threshold"] = bool(prob >= float(threshold))
        records.append(rec)
        if progress is not None:
            progress(i, len(files), path.name)
    return records


__all__ = ["batch_embed", "batch_detect"]