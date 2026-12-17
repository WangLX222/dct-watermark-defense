"""单元测试：batch 批量处理与 visualize 可视化。"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import dctwm
from dctwm import batch, visualize
from dctwm.data import load_image, load_training_images, save_image


class TestBatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = dctwm.get_engine()
        cls.images = load_training_images(2)

    def test_batch_embed_and_detect(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "input"
            dst = Path(tmp) / "output"
            save_image(src / "a.png", self.images[0])
            save_image(src / "sub" / "b.png", self.images[1])
            records = batch.batch_embed(src, dst, engine=self.engine, verify=True)
            self.assertEqual(len(records), 2)
            self.assertTrue((dst / "a_wm.png").is_file())
            self.assertTrue((dst / "sub" / "b_wm.png").is_file())
            for rec in records:
                self.assertGreater(rec["psnr"], 35.0)
                self.assertGreater(rec["probability"], 0.9)
            out = load_image(dst / "a_wm.png")
            self.assertEqual(out.shape, self.images[0].shape)

            detected = batch.batch_detect(dst, engine=self.engine, threshold=0.5)
            self.assertEqual(len(detected), 2)
            self.assertTrue(all(r["watermark_probability"] > 0.9 for r in detected))
            self.assertTrue(all(r["above_threshold"] for r in detected))

    def test_batch_embed_non_recursive(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in"
            save_image(src / "a.png", self.images[0])
            save_image(src / "nested" / "b.png", self.images[1])
            records = batch.batch_embed(src, Path(tmp) / "out", recursive=False, engine=self.engine)
            self.assertEqual(len(records), 1)

    def test_empty_directory_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                batch.batch_embed(tmp, Path(tmp) / "out", engine=self.engine)
            with self.assertRaises(ValueError):
                batch.batch_detect(tmp, engine=self.engine)


class TestVisualize(unittest.TestCase):
    def test_diff_and_panel(self):
        rng = np.random.default_rng(0)
        a = rng.integers(0, 256, (24, 32, 3), dtype=np.uint8)
        b = a.copy()
        b[0, 0] = np.array([255, 0, 0], dtype=np.uint8)
        diff = visualize.amplified_diff(a, b, gain=1)
        self.assertEqual(int(diff.max()), int(np.abs(a.astype(int) - b.astype(int)).max()))
        panel = visualize.comparison_panel(a, b, gain=10)
        self.assertEqual(panel.shape, (24, 96, 3))

    def test_save_comparison(self):
        rng = np.random.default_rng(1)
        a = rng.integers(0, 256, (24, 24, 3), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as tmp:
            p = visualize.save_comparison(Path(tmp) / "panel.png", a, a.copy())
            self.assertTrue(p.is_file())
            self.assertGreater(p.stat().st_size, 0)

    def test_plot_roc_and_histogram(self):
        pos = [0.99, 0.95, 0.9, 0.85, 0.8]
        neg = [0.1, 0.2, 0.3, 0.4, 0.5]
        with tempfile.TemporaryDirectory() as tmp:
            p1 = visualize.plot_roc_curves({"clean": (pos, neg), "jpeg": (pos, list(reversed(neg)))}, Path(tmp) / "roc.png")
            p2 = visualize.plot_score_histogram(pos, neg, Path(tmp) / "hist.png")
            self.assertTrue(p1.is_file())
            self.assertTrue(p2.is_file())
            self.assertGreater(p1.stat().st_size, 1000)
            self.assertGreater(p2.stat().st_size, 1000)
            with self.assertRaises(ValueError):
                visualize.plot_roc_curves({}, Path(tmp) / "x.png")
            with self.assertRaises(ValueError):
                visualize.plot_score_histogram([], [0.5], Path(tmp) / "y.png")


if __name__ == "__main__":
    unittest.main()