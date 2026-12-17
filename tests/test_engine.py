"""单元测试：runtime 引擎与公共 API。"""
import unittest

import numpy as np

import dctwm
from dctwm import runtime
from dctwm.data import load_training_images


class TestWatermarkEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = dctwm.get_engine()
        cls.images = load_training_images(2)
        cls.image = cls.images[0]
        cls.result = cls.engine.embed_with_quality(cls.image)

    def test_engine_info(self):
        info = self.engine.info()
        self.assertEqual(info["block_size"], 8)
        self.assertAlmostEqual(info["alpha"], 2.0)
        self.assertEqual(len(info["selected_positions"]), 8)
        self.assertEqual(len(info["extra_positions"]), 4)
        self.assertEqual(len(info["backend_sha256"]), 64)
        self.assertEqual(len(info["submission_sha256"]), 64)

    def test_embed_returns_valid_rgb(self):
        out = self.result.embedded
        self.assertEqual(out.shape, self.image.shape)
        self.assertEqual(out.dtype, np.uint8)
        self.assertGreater(self.result.psnr, 35.0)
        self.assertGreater(self.result.ssim, 0.90)
        self.assertGreater(self.result.changed_pixels, 0)
        self.assertLessEqual(self.result.max_abs_diff, 20)

    def test_embed_does_not_modify_input(self):
        before = self.image.copy()
        self.engine.embed(self.image)
        np.testing.assert_array_equal(self.image, before)

    def test_detect_separates_embedded_from_clean(self):
        p_clean = self.engine.detect(self.image)
        p_wm = self.engine.detect(self.result.embedded)
        self.assertGreaterEqual(p_clean, 0.0)
        self.assertLessEqual(p_clean, 1.0)
        self.assertGreater(p_wm, 0.90)
        self.assertGreater(p_wm, p_clean)

    def test_embed_is_deterministic(self):
        again = self.engine.embed(self.image)
        np.testing.assert_array_equal(again, self.result.embedded)

    def test_module_level_api(self):
        embedded = dctwm.embed(self.image)
        self.assertEqual(embedded.shape, self.image.shape)
        self.assertGreater(dctwm.detect(embedded), 0.9)
        self.assertIn("version", {**{"version": dctwm.__version__}})
        res = dctwm.embed_with_quality(self.image)
        self.assertEqual(res.embedded.shape, self.image.shape)
        self.assertIn("backend_path", dctwm.info())

    def test_invalid_inputs_raise(self):
        with self.assertRaises(runtime.ImageValidationError):
            self.engine.embed(self.image.astype(np.float32))
        with self.assertRaises(runtime.ImageValidationError):
            self.engine.detect(self.image[..., 0])
        with self.assertRaises(runtime.ImageValidationError):
            self.engine.embed(np.zeros((8, 8, 3), dtype=np.uint8))
        with self.assertRaises(runtime.ImageValidationError):
            runtime.validate_rgb_image([[1, 2, 3]])

    def test_validate_rgb_image_accepts_valid(self):
        arr = np.zeros((32, 40, 3), dtype=np.uint8)
        out = runtime.validate_rgb_image(arr, name="x")
        self.assertEqual(out.shape, (32, 40, 3))
        self.assertTrue(out.flags["C_CONTIGUOUS"])

    def test_engine_with_bad_root_raises(self):
        with self.assertRaises(runtime.EngineConfigurationError):
            runtime.WatermarkEngine(root="Z:/definitely/not/a/real/root")

    def test_null_control(self):
        self.assertEqual(self.engine.null_detect(self.image), 0.5)
        np.testing.assert_array_equal(self.engine.null_embed(self.image), self.image)

    def test_embed_summary(self):
        summary = self.result.summary()
        self.assertEqual(set(summary), {"psnr", "ssim", "changed_pixels", "max_abs_diff"})


if __name__ == "__main__":
    unittest.main()