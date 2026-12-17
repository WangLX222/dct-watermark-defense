"""单元测试：attacks 攻击模拟模块。"""
import unittest

import numpy as np

from dctwm import attacks, metrics


def _sample() -> np.ndarray:
    rng = np.random.default_rng(42)
    return rng.integers(0, 256, (64, 64, 3), dtype=np.uint8)


class TestAttacks(unittest.TestCase):
    def test_identity_returns_equal_copy(self):
        img = _sample()
        out = attacks.identity(img)
        np.testing.assert_array_equal(out, img)
        self.assertIsNot(out, img)

    def test_jpeg_preserves_shape_and_lowers_quality_with_q(self):
        img = _sample()
        q90 = attacks.jpeg_compress(img, quality=90)
        q20 = attacks.jpeg_compress(img, quality=20)
        self.assertEqual(q90.shape, img.shape)
        self.assertEqual(q90.dtype, np.uint8)
        self.assertGreater(metrics.mse(q20, img), metrics.mse(q90, img))

    def test_jpeg_invalid_quality(self):
        with self.assertRaises(ValueError):
            attacks.jpeg_compress(_sample(), quality=0)

    def test_resize_shapes(self):
        img = _sample()
        small = attacks.resize(img, 0.9)
        self.assertEqual(small.shape, (58, 58, 3))
        big = attacks.resize(img, 2.0)
        self.assertEqual(big.shape, (128, 128, 3))

    def test_blur_reduces_variance(self):
        img = _sample()
        blurred = attacks.gaussian_blur(img, 2.0)
        self.assertEqual(blurred.shape, img.shape)
        self.assertEqual(blurred.dtype, np.uint8)
        self.assertLess(float(blurred.astype(np.float64).var()), float(img.astype(np.float64).var()))

    def test_gaussian_noise_deterministic_and_clamped(self):
        img = _sample()
        a = attacks.gaussian_noise(img, sigma=10.0, seed=7)
        b = attacks.gaussian_noise(img, sigma=10.0, seed=7)
        c = attacks.gaussian_noise(img, sigma=10.0, seed=8)
        np.testing.assert_array_equal(a, b)
        self.assertFalse(np.array_equal(a, c))
        self.assertEqual(a.dtype, np.uint8)

    def test_salt_pepper_only_sets_extreme_values(self):
        img = _sample()
        out = attacks.salt_pepper(img, amount=0.05, seed=0)
        changed = np.any(out != img, axis=-1)
        self.assertGreater(int(changed.sum()), 0)
        vals = out[changed]
        self.assertTrue(np.all((vals == 0) | (vals == 255)))

    def test_brightness_and_contrast(self):
        img = np.full((16, 16, 3), 100, dtype=np.uint8)
        bright = attacks.brightness(img, 10)
        self.assertTrue(np.all(bright == 110))
        self.assertTrue(np.all(attacks.brightness(img, 500) == 255))
        factor = attacks.contrast(img, 0.5)
        expected = round((100 - 127.5) * 0.5 + 127.5)
        self.assertEqual(int(factor[0, 0, 0]), expected)

    def test_center_crop(self):
        img = _sample()
        out = attacks.center_crop(img, 0.5)
        self.assertEqual(out.shape, (32, 32, 3))
        np.testing.assert_array_equal(out, img[16:48, 16:48])
        with self.assertRaises(ValueError):
            attacks.center_crop(img, 0.0)

    def test_registry_and_labels(self):
        names = {item["name"] for item in attacks.list_attacks()}
        self.assertTrue({"identity", "jpeg", "resize", "gaussian_blur", "gaussian_noise"}.issubset(names))
        self.assertEqual(attacks.attack_label("jpeg", {"quality": 50}), "JPEG(q=50)")
        self.assertEqual(attacks.attack_label("identity"), "clean")
        self.assertIn("resize", attacks.attack_label("resize", {"scale": 0.9}))
        with self.assertRaises(KeyError):
            attacks.get_attack("no_such_attack")

    def test_get_attack_binds_params(self):
        img = np.full((32, 32, 3), 128, dtype=np.uint8)
        fn = attacks.get_attack("brightness", delta=-8.0)
        out = fn(img)
        self.assertTrue(np.all(out == 120))

    def test_parse_attack_spec(self):
        spec = attacks.parse_attack_spec("jpeg:quality=50")
        self.assertEqual(spec.name, "jpeg")
        self.assertEqual(spec.params, {"quality": 50})
        self.assertEqual(spec.label, "JPEG(q=50)")
        self.assertEqual(attacks.parse_attack_spec("identity").label, "clean")
        with self.assertRaises(ValueError):
            attacks.parse_attack_spec("jpeg:unknown=1")
        with self.assertRaises(ValueError):
            attacks.parse_attack_spec("jpeg:quality")
        with self.assertRaises(ValueError):
            attacks.parse_attack_spec("bogus")

    def test_parse_attack_list(self):
        specs = attacks.parse_attack_list("identity, jpeg:quality=40,resize:scale=0.8")
        self.assertEqual([s.name for s in specs], ["identity", "jpeg", "resize"])
        self.assertEqual(specs[1].params["quality"], 40)

    def test_default_battery_covers_multiple_categories(self):
        labels = [s.label for s in attacks.DEFAULT_BATTERY]
        self.assertIn("clean", labels)
        self.assertTrue(any("JPEG" in l for l in labels))
        self.assertTrue(any("resize" in l for l in labels))
        self.assertTrue(any("blur" in l for l in labels))
        self.assertTrue(any("noise" in l for l in labels))


if __name__ == "__main__":
    unittest.main()