"""评测结果的导出：JSON / Markdown / CSV 文件包与终端表格。"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from .benchmark import BenchmarkReport


@dataclass(frozen=True)
class BundlePaths:
    """一次导出产生的三个文件路径。"""

    json: Path
    markdown: Path
    csv: Path

    def as_dict(self) -> dict[str, str]:
        return {"json": str(self.json), "markdown": str(self.markdown), "csv": str(self.csv)}


def write_benchmark_bundle(report: BenchmarkReport, prefix: Path | str) -> BundlePaths:
    """以 ``prefix`` 为前缀写出 ``.json`` / ``.md`` / ``.csv`` 三份结果。"""
    base = Path(prefix)
    base.parent.mkdir(parents=True, exist_ok=True)
    json_path = base.with_suffix(".json") if base.suffix.lower() == ".json" else Path(f"{base}.json")
    md_path = json_path.with_suffix(".md")
    csv_path = json_path.with_suffix(".csv")
    json_path.write_text(report.to_json(), encoding="utf-8")
    md_path.write_text(report.to_markdown(), encoding="utf-8")
    csv_path.write_text(report.to_csv(), encoding="utf-8")
    return BundlePaths(json=json_path, markdown=md_path, csv=csv_path)


def write_records_json(records: Iterable[dict[str, Any]], path: Path | str) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = list(records)
    payload = {"count": len(data), "records": data}
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def write_records_csv(
    records: Sequence[dict[str, Any]],
    path: Path | str,
    columns: Sequence[tuple[str, str]] | None = None,
) -> Path:
    """把记录列表写为 CSV；``columns`` 为 ``(key, 表头)`` 序列，默认取首条记录的键。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = list(records)
    if columns is None:
        keys = list(rows[0].keys()) if rows else []
        columns = [(k, k) for k in keys]
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([title for _, title in columns])
        for row in rows:
            writer.writerow([row.get(key, "") for key, _ in columns])
    return p


def format_records_table(
    records: Sequence[dict[str, Any]],
    columns: Sequence[tuple[str, str]],
    *,
    max_rows: int | None = None,
) -> str:
    """以 Markdown 表格形式格式化记录（仅用于终端/文档展示）。"""
    header = "| " + " | ".join(title for _, title in columns) + " |"
    align = "|" + "|".join("---" for _ in columns) + "|"
    lines = [header, align]
    rows = list(records) if max_rows is None else list(records)[:max_rows]
    for rec in rows:
        cells = []
        for key, _ in columns:
            value = rec.get(key, "")
            if isinstance(value, float):
                cells.append(f"{value:.4f}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    if max_rows is not None and len(records) > max_rows:
        lines.append(f"\n（共 {len(records)} 条记录，仅显示前 {max_rows} 条）")
    return "\n".join(lines)


__all__ = [
    "BundlePaths",
    "write_benchmark_bundle",
    "write_records_json",
    "write_records_csv",
    "format_records_table",
]