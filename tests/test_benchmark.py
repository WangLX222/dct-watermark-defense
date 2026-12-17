"""单元测试：benchmark 与 report 导出模块。"""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import dctwm
from dctwm import benchmark, report
from dctwm.data import load_training_images


class TestBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = dctwm.get_engine()
        cls.images = load_training_images(4)
        cls.report = benchmark.run_benchmark(
            cls.images, engine=cls.engine, attacks=["identity", "jpeg:quality=50"]
        )

    def test_report_structure(self):
        rep = self.report
        self.assertEqual(rep.n_images, 4)
        self.assertEqual((rep.image_height, rep.image_width), (512, 512))
        self.assertEqual(len(rep.conditions), 2)
        self.assertEqual([c.label for c in rep.conditions], ["clean", "JPEG(q=50)"])
        for c in rep.conditions:
            self.assertGreaterEqual(c.auc, 0.0)
            self.assertLessEqual(c.auc, 1.0)
            self.assertEqual(c.n_pos, 4)
            self.assertEqual(c.n_neg, 4)
        self.assertGreater(rep.psnr_mean, 35.0)
        self.assertGreater(rep.ssim_mean, 0.9)
        self.assertIsNotNone(rep.condition("clean"))

    def test_condition_label_and_dict_roundtrip(self):
        data = self.report.to_dict()
        self.assertIn("conditions", data)
        again = benchmark.BenchmarkReport.from_dict(json.loads(json.dumps(data)))
        self.assertEqual(again.to_dict(), data)

    def test_markdown_and_csv(self):
        md = self.report.to_markdown()
        self.assertIn("| 攻击条件 | AUC |", md)
        self.assertIn("clean", md)
        self.assertIn("JPEG(q=50)", md)
        csv_text = self.report.to_csv()
        lines = csv_text.strip().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("condition,label,auc"))

    def test_write_bundle_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "out" / "bench"
            paths = report.write_benchmark_bundle(self.report, prefix)
            self.assertTrue(paths.json.is_file())
            self.assertTrue(paths.markdown.is_file())
            self.assertTrue(paths.csv.is_file())
            loaded = benchmark.load_report(paths.json)
            self.assertEqual(loaded.to_dict(), self.report.to_dict())

    def test_evaluate_scores_returns_raw_scores(self):
        embedded = [self.engine.embed(img) for img in self.images]
        curves = benchmark.evaluate_scores(
            list(self.images), embedded, engine=self.engine, attacks=["identity", "jpeg:quality=50"]
        )
        self.assertEqual(set(curves), {"clean", "JPEG(q=50)"})
        pos, neg = curves["clean"]
        self.assertEqual(len(pos), 4)
        self.assertEqual(len(neg), 4)
        self.assertTrue(all(0.0 <= v <= 1.0 for v in pos + neg))

    def test_run_benchmark_progress_callback(self):
        events = []
        benchmark.run_benchmark(
            self.images[:2], engine=self.engine, attacks=["identity"],
            progress=lambda stage, done, total: events.append((stage, done, total)),
        )
        self.assertEqual(events[0], ("embed", 1, 2))
        self.assertEqual(events[-1], ("attack:clean", 1, 1))

    def test_invalid_attack_raises(self):
        with self.assertRaises(ValueError):
            benchmark.run_benchmark(self.images[:1], engine=self.engine, attacks=["bad_attack"])


class TestReportUtilities(unittest.TestCase):
    def test_format_records_table(self):
        records = [{"name": "a.png", "score": 0.912345}, {"name": "b.png", "score": 0.1}]
        table = report.format_records_table(records, [("name", "文件"), ("score", "分数")], max_rows=1)
        self.assertIn("| 文件 | 分数 |", table)
        self.assertIn("0.9123", table)
        self.assertIn("共 2 条记录", table)

    def test_write_records_json_and_csv(self):
        records = [{"name": "a.png", "p": 0.5}, {"name": "b.png", "p": 0.9}]
        with tempfile.TemporaryDirectory() as tmp:
            jp = report.write_records_json(records, Path(tmp) / "r.json")
            cp = report.write_records_csv(records, Path(tmp) / "r.csv")
            payload = json.loads(jp.read_text(encoding="utf-8"))
            self.assertEqual(payload["count"], 2)
            self.assertIn("a.png", cp.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()