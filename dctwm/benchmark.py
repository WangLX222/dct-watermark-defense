"""本地基准评测：在公开练习图像上批量评估水印的不可感知性与鲁棒性。

流程：
1. 对每张原图调用 ``engine.embed_with_quality``，统计 PSNR/SSIM；
2. 对每种攻击条件，分别对「嵌入图（正样本）」与「原图（负样本）」
   施加同一种失真，再调用 ``engine.detect`` 得到分数；
3. 计算 ROC-AUC、TPR@FPR≤5%、最优阈值准确率等汇总指标；
4. 生成可序列化的 :py:class:`BenchmarkReport`（JSON / Markdown / CSV）。
"""
from __future__ import annotations

import csv
import io
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Iterable, Sequence

import numpy as np

from ._version import __version__
from .attacks import DEFAULT_BATTERY, AttackSpec, parse_attack_spec
from .data import as_image_batch
from .metrics import detection_summary
from .runtime import WatermarkEngine, get_engine

ProgressFn = Callable[[str, int, int], None]


# --------------------------------------------------------------------------- #
# 数据结构
# --------------------------------------------------------------------------- #
@dataclass
class ConditionResult:
    """单个攻击条件下的检测性能汇总。"""

    name: str
    label: str
    auc: float
    tpr_at_fpr5: float
    pos_mean: float
    neg_mean: float
    pos_std: float
    neg_std: float
    threshold: float
    accuracy: float
    tpr: float
    fpr: float
    n_pos: int
    n_neg: int

    @classmethod
    def from_summary(cls, name: str, label: str, summary: dict[str, float]) -> "ConditionResult":
        return cls(
            name=name,
            label=label,
            auc=float(summary["auc"]),
            tpr_at_fpr5=float(summary["tpr_at_fpr5"]),
            pos_mean=float(summary["pos_mean"]),
            neg_mean=float(summary["neg_mean"]),
            pos_std=float(summary["pos_std"]),
            neg_std=float(summary["neg_std"]),
            threshold=float(summary["threshold"]),
            accuracy=float(summary["accuracy"]),
            tpr=float(summary["tpr"]),
            fpr=float(summary["fpr"]),
            n_pos=int(summary["n_pos"]),
            n_neg=int(summary["n_neg"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "auc": round(self.auc, 6),
            "tpr_at_fpr5": round(self.tpr_at_fpr5, 6),
            "pos_mean": round(self.pos_mean, 6),
            "neg_mean": round(self.neg_mean, 6),
            "pos_std": round(self.pos_std, 6),
            "neg_std": round(self.neg_std, 6),
            "threshold": round(self.threshold, 6),
            "accuracy": round(self.accuracy, 6),
            "tpr": round(self.tpr, 6),
            "fpr": round(self.fpr, 6),
            "n_pos": self.n_pos,
            "n_neg": self.n_neg,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConditionResult":
        return cls(**{k: data[k] for k in cls.__dataclass_fields__})  # type: ignore[arg-type]


@dataclass
class BenchmarkReport:
    """一次完整基准评测的结果。"""

    generated_at: str
    version: str
    n_images: int
    image_height: int
    image_width: int
    psnr_mean: float
    psnr_min: float
    ssim_mean: float
    ssim_min: float
    embed_seconds: float
    conditions: list[ConditionResult] = field(default_factory=list)

    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "version": self.version,
            "n_images": self.n_images,
            "image_height": self.image_height,
            "image_width": self.image_width,
            "psnr_mean": round(self.psnr_mean, 4),
            "psnr_min": round(self.psnr_min, 4),
            "ssim_mean": round(self.ssim_mean, 6),
            "ssim_min": round(self.ssim_min, 6),
            "embed_seconds": round(self.embed_seconds, 3),
            "conditions": [c.to_dict() for c in self.conditions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BenchmarkReport":
        return cls(
            generated_at=str(data["generated_at"]),
            version=str(data.get("version", "")),
            n_images=int(data["n_images"]),
            image_height=int(data["image_height"]),
            image_width=int(data["image_width"]),
            psnr_mean=float(data["psnr_mean"]),
            psnr_min=float(data["psnr_min"]),
            ssim_mean=float(data["ssim_mean"]),
            ssim_min=float(data["ssim_min"]),
            embed_seconds=float(data.get("embed_seconds", 0.0)),
            conditions=[ConditionResult.from_dict(c) for c in data.get("conditions", [])],
        )

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    def to_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "condition", "label", "auc", "tpr_at_fpr5", "pos_mean", "neg_mean",
                "pos_std", "neg_std", "threshold", "accuracy", "tpr", "fpr", "n_pos", "n_neg",
            ]
        )
        for c in self.conditions:
            writer.writerow(
                [
                    c.name, c.label, f"{c.auc:.6f}", f"{c.tpr_at_fpr5:.6f}",
                    f"{c.pos_mean:.6f}", f"{c.neg_mean:.6f}",
                    f"{c.pos_std:.6f}", f"{c.neg_std:.6f}",
                    f"{c.threshold:.6f}", f"{c.accuracy:.6f}",
                    f"{c.tpr:.6f}", f"{c.fpr:.6f}", c.n_pos, c.n_neg,
                ]
            )
        return buf.getvalue()

    def to_markdown(self) -> str:
        psnr_min = "inf" if not np.isfinite(self.psnr_min) else f"{self.psnr_min:.2f}"
        lines = [
            "# DCT 扩频水印本地基准评测报告",
            "",
            f"- 生成时间：{self.generated_at}",
            f"- 工具版本：dctwm {self.version}",
            f"- 图像数量：{self.n_images} 张（{self.image_height}×{self.image_width}，公开练习数据）",
            f"- 嵌入质量：PSNR 均值 {self.psnr_mean:.2f} dB（最小 {psnr_min} dB）；"
            f"SSIM 均值 {self.ssim_mean:.4f}（最小 {self.ssim_min:.4f}）",
            f"- 嵌入总耗时：{self.embed_seconds:.2f} s",
            "",
            "| 攻击条件 | AUC | TPR@FPR≤5% | 正样本均值 | 负样本均值 | 最优阈值 | 准确率 |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for c in self.conditions:
            lines.append(
                f"| {c.label} | {c.auc:.4f} | {c.tpr_at_fpr5:.3f} | {c.pos_mean:.4f} | "
                f"{c.neg_mean:.4f} | {c.threshold:.4f} | {c.accuracy:.3f} |"
            )
        lines.extend(
            [
                "",
                "> 说明：正样本为嵌入水印后的图像，负样本为未嵌入的原图；两者施加同一攻击后由 "
                "`detect` 打分。AUC=0.5 表示随机水平，1.0 表示完全可分。检测概率以 0.5 为对称中心，"
                "因此以排序指标 AUC 为主，阈值准确率仅供参考。",
                "",
            ]
        )
        return "\n".join(lines)

    def condition(self, label: str) -> ConditionResult | None:
        """按标签查找某个条件的结果（便于测试与脚本引用）。"""
        for c in self.conditions:
            if c.label == label:
                return c
        return None


# --------------------------------------------------------------------------- #
# 评测主流程
# --------------------------------------------------------------------------- #
def _normalize_attacks(attacks: Iterable[AttackSpec | str] | None) -> list[AttackSpec]:
    if attacks is None:
        return list(DEFAULT_BATTERY)
    out: list[AttackSpec] = []
    for item in attacks:
        if isinstance(item, AttackSpec):
            out.append(item)
        elif isinstance(item, str):
            out.append(parse_attack_spec(item))
        else:
            raise TypeError(f"不支持的攻击描述: {item!r}")
    if not out:
        raise ValueError("攻击列表不能为空")
    return out


def run_benchmark(
    images: Any,
    *,
    engine: WatermarkEngine | None = None,
    attacks: Iterable[AttackSpec | str] | None = None,
    progress: ProgressFn | None = None,
) -> BenchmarkReport:
    """在给定图像集合上运行完整基准评测。"""
    batch = as_image_batch(images)
    eng = engine or get_engine()
    specs = _normalize_attacks(attacks)
    total = len(batch)

    def notify(stage: str, done: int, count: int) -> None:
        if progress is not None:
            progress(stage, done, count)

    embedded: list[np.ndarray] = []
    originals: list[np.ndarray] = []
    psnr_values: list[float] = []
    ssim_values: list[float] = []
    t0 = time.perf_counter()
    for i, img in enumerate(batch):
        res = eng.embed_with_quality(img)
        originals.append(np.asarray(img, dtype=np.uint8))
        embedded.append(res.embedded)
        psnr_values.append(res.psnr)
        ssim_values.append(res.ssim)
        notify("embed", i + 1, total)
    embed_seconds = time.perf_counter() - t0

    results: list[ConditionResult] = []
    for spec in specs:
        fn = spec.build()
        pos_scores = [eng.detect(fn(emb)) for emb in embedded]
        neg_scores = [eng.detect(fn(orig)) for orig in originals]
        summary = detection_summary(pos_scores, neg_scores)
        results.append(ConditionResult.from_summary(spec.name, spec.label, summary))
        notify(f"attack:{spec.label}", len(results), len(specs))

    first = originals[0]
    return BenchmarkReport(
        generated_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        version=__version__,
        n_images=total,
        image_height=int(first.shape[0]),
        image_width=int(first.shape[1]),
        psnr_mean=float(np.mean(psnr_values)),
        psnr_min=float(np.min(psnr_values)),
        ssim_mean=float(np.mean(ssim_values)),
        ssim_min=float(np.min(ssim_values)),
        embed_seconds=float(embed_seconds),
        conditions=results,
    )


def evaluate_scores(
    originals: Sequence[np.ndarray],
    embedded: Sequence[np.ndarray],
    *,
    engine: WatermarkEngine | None = None,
    attacks: Iterable[AttackSpec | str] = ("identity", "jpeg:quality=50"),
) -> dict[str, tuple[list[float], list[float]]]:
    """返回每个条件下正/负样本的原始检测分数，供 ROC 绘图等下游分析使用。"""
    eng = engine or get_engine()
    specs = _normalize_attacks(attacks)
    out: dict[str, tuple[list[float], list[float]]] = {}
    for spec in specs:
        fn = spec.build()
        pos = [eng.detect(fn(np.asarray(e, dtype=np.uint8))) for e in embedded]
        neg = [eng.detect(fn(np.asarray(o, dtype=np.uint8))) for o in originals]
        out[spec.label] = (pos, neg)
    return out


def load_report(path: str | bytes | Any) -> BenchmarkReport:
    """从 JSON 文件或字符串读回 :py:class:`BenchmarkReport`。"""
    from pathlib import Path

    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    return BenchmarkReport.from_dict(data)


__all__ = [
    "ConditionResult",
    "BenchmarkReport",
    "run_benchmark",
    "evaluate_scores",
    "load_report",
]