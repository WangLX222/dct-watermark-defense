"""单元测试：metrics 指标模块。"""
import math
import unittest

import numpy as np

from dctwm import metrics


class TestImageQualityMetrics(unittest.TestCase):
    def test_mse_and_psnr_known_values(self):
        a = np.zeros((8, 8, 3), dtype=np.uint8)
        b = np.full((8, 8, 3), 10, dtype=np.uint8)
        self.assertAlmostEqual(metrics.mse(a, b), 100.0, places=6)
        expected = 10.0 * math.log10(255.0 ** 2 / 100.0)
        self.assertAlmostEqual(metrics.psnr(a, b), expected, places=6)

    def test_psnr_identical_is_infinite(self):
        a = np.random.default_rng(0).integers(0, 256, (16, 16, 3), dtype=np.uint8)
        self.assertTrue(math.isinf(metrics.psnr(a, a)))

    def test_shape_mismatch_raises(self):
        with self.assertRaises(ValueError):
            metrics.mse(np.zeros((4, 4, 3)), np.zeros((4, 5, 3)))
        with self.assertRaises(ValueError):
            metrics.psnr(np.zeros((4, 4, 3)), np.zeros((5, 4, 3)))

    def test_ssim_identical_and_degraded(self):
        rng = np.random.default_rng(1)
        a = rng.integers(0, 256, (48, 48, 3), dtype=np.uint8)
        self.assertAlmostEqual(metrics.ssim(a, a), 1.0, places=6)
        noisy = np.clip(a.astype(np.int16) + rng.integers(-20, 21, a.shape), 0, 255).astype(np.uint8)
        self.assertLess(metrics.ssim(a, noisy), 1.0)
        self.assertGreater(metrics.ssim(a, noisy), -1.0)

    def test_luminance(self):
        rgb = np.zeros((2, 2, 3), dtype=np.uint8)
        rgb[..., 1] = 100  # 纯绿色 → Y = 0.587 * 100
        y = metrics.luminance(rgb)
        self.assertEqual(y.shape, (2, 2))
        self.assertAlmostEqual(float(y[0, 0]), 58.7, places=4)

    def test_pixel_change_stats(self):
        a = np.zeros((4, 4, 3), dtype=np.uint8)
        b = a.copy()
        b[0, 0, 0] = 5
        b[1, 1, :] = 3
        stats = metrics.pixel_change_stats(a, b)
        self.assertEqual(stats["changed_pixels"], 2)
        self.assertEqual(stats["total_pixels"], 16)
        self.assertEqual(stats["max_abs_diff"], 5)
        self.assertAlmostEqual(stats["changed_ratio"], 2 / 16)

    def test_expected_calibration_error(self):
        probs = [0.0, 0.0, 1.0, 1.0]
        labels = [0, 0, 1, 1]
        self.assertAlmostEqual(metrics.expected_calibration_error(probs, labels, n_bins=10), 0.0, places=6)
        self.assertGreater(metrics.expected_calibration_error([0.9, 0.9], [0, 0]), 0.5)
        with self.assertRaises(ValueError):
            metrics.expected_calibration_error([1.5], [1])


class TestDetectionMetrics(unittest.TestCase):
    def test_roc_auc_perfect_and_reversed(self):
        pos = [0.9, 0.95, 0.99]
        neg = [0.1, 0.2, 0.3]
        self.assertAlmostEqual(metrics.roc_auc(pos, neg), 1.0)
        self.assertAlmostEqual(metrics.roc_auc(neg, pos), 0.0)

    def test_roc_auc_all_tied_is_half(self):
        self.assertAlmostEqual(metrics.roc_auc([0.5, 0.5], [0.5, 0.5, 0.5]), 0.5)

    def test_roc_curve_shape_and_endpoints(self):
        fpr, tpr, thr = metrics.roc_curve([0.9, 0.8, 0.4], [0.1, 0.5, 0.6])
        self.assertEqual(len(fpr), len(tpr))
        self.assertEqual(len(fpr), len(thr))
        self.assertEqual(fpr[0], 0.0)
        self.assertEqual(tpr[0], 0.0)
        self.assertAlmostEqual(metrics.roc_auc([0.9, 0.8, 0.4], [0.1, 0.5, 0.6]), 7.0 / 9.0, places=6)

    def test_tpr_at_fpr(self):
        pos = [0.99, 0.95, 0.90]
        neg = [0.2, 0.3, 0.4, 0.5]
        self.assertEqual(metrics.tpr_at_fpr(pos, neg, max_fpr=0.05), 1.0)
        self.assertEqual(metrics.tpr_at_fpr([0.1], [0.9], max_fpr=0.0), 0.0)

    def test_best_threshold(self):
        best = metrics.best_threshold([0.9, 0.8], [0.1, 0.2])
        self.assertAlmostEqual(best["accuracy"], 1.0)
        self.assertAlmostEqual(best["tpr"], 1.0)
        self.assertAlmostEqual(best["fpr"], 0.0)
        self.assertTrue(0.2 <= best["threshold"] <= 0.9)

    def test_detection_summary_keys(self):
        summary = metrics.detection_summary([0.9, 0.8], [0.1, 0.3])
        for key in ("auc", "tpr_at_fpr5", "pos_mean", "neg_mean", "threshold", "accuracy", "n_pos", "n_neg"):
            self.assertIn(key, summary)
        self.assertEqual(summary["n_pos"], 2)
        self.assertEqual(summary["n_neg"], 2)
        with self.assertRaises(ValueError):
            metrics.roc_auc([], [0.1])


if __name__ == "__main__":
    unittest.main()