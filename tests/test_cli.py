"""单元测试：cli 命令行与 interactive 交互菜单。"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import dctwm
from dctwm import cli
from dctwm.data import load_training_images, save_image
from dctwm.interactive import run_interactive


def _run_cli(argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.images = load_training_images(2)
        cls.src = save_image(cls.dir / "input.png", cls.images[0])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_info_json(self):
        code, out, _ = _run_cli(["info", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["version"], dctwm.__version__)
        self.assertEqual(len(data["selected_positions"]), 8)
        self.assertTrue(len(data["attacks"]) >= 9)

    def test_embed_and_detect_json(self):
        dst = self.dir / "out_wm.png"
        code, out, _ = _run_cli(["embed", str(self.src), "-o", str(dst), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["output"], str(dst))
        self.assertGreater(payload["psnr"], 35.0)
        self.assertTrue(dst.is_file())

        code, out, _ = _run_cli(["detect", str(dst), "--json"])
        self.assertEqual(code, 0)
        prob = json.loads(out)["watermark_probability"]
        self.assertGreater(prob, 0.9)

    def test_embed_with_panel(self):
        dst = self.dir / "panel_out.png"
        panel = self.dir / "panel.png"
        code, out, _ = _run_cli(["embed", str(self.src), "-o", str(dst), "--panel", str(panel)])
        self.assertEqual(code, 0)
        self.assertTrue(panel.is_file())
        self.assertIn("PSNR", out)

    def test_attack_command(self):
        dst = self.dir / "attacked.jpg"
        code, out, _ = _run_cli(["attack", str(self.src), "-a", "jpeg:quality=50", "-o", str(dst), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["attack"], "JPEG(q=50)")
        self.assertTrue(dst.is_file())

    def test_batch_embed_and_detect_commands(self):
        in_dir = self.dir / "batch_in"
        out_dir = self.dir / "batch_out"
        save_image(in_dir / "a.png", self.images[0])
        save_image(in_dir / "b.png", self.images[1])
        jpath = self.dir / "batch.json"
        code, out, _ = _run_cli(
            ["batch-embed", str(in_dir), str(out_dir), "--verify", "--json-out", str(jpath), "--quiet"]
        )
        self.assertEqual(code, 0)
        self.assertTrue(jpath.is_file())
        self.assertIn("共处理 2 张图像", out)
        code, out, _ = _run_cli(["batch-detect", str(out_dir), "--threshold", "0.5", "--quiet"])
        self.assertEqual(code, 0)
        self.assertIn("水印概率", out)

    def test_benchmark_command(self):
        prefix = self.dir / "bench" / "mini"
        code, out, err = _run_cli(
            ["benchmark", "-n", "2", "--attacks", "identity,jpeg:quality=50",
             "--out-prefix", str(prefix), "--quiet", "--json"]
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(Path(f"{prefix}.json").is_file())
        self.assertTrue(Path(f"{prefix}.md").is_file())
        self.assertTrue(Path(f"{prefix}.csv").is_file())
        report = json.loads(out[out.index("{"):])
        self.assertEqual(report["n_images"], 2)
        self.assertEqual(len(report["conditions"]), 2)

    def test_error_handling_returns_exit_code(self):
        code, out, err = _run_cli(["detect", str(self.dir / "missing.png")])
        self.assertEqual(code, 2)
        self.assertIn("错误", err)

    def test_interactive_exit_and_detect(self):
        buf = io.StringIO()
        answers = iter(["2", str(self.src), "0"])
        code = run_interactive(
            dctwm.get_engine(),
            input_func=lambda prompt="": next(answers),
            output_func=lambda text: buf.write(str(text) + "\n"),
        )
        self.assertEqual(code, 0)
        self.assertIn("watermark_probability", buf.getvalue())
        self.assertIn("已退出", buf.getvalue())

    def test_interactive_invalid_choice(self):
        buf = io.StringIO()
        answers = iter(["9", "0"])
        code = run_interactive(
            dctwm.get_engine(),
            input_func=lambda prompt="": next(answers),
            output_func=lambda text: buf.write(str(text) + "\n"),
        )
        self.assertEqual(code, 0)
        self.assertIn("无效编号", buf.getvalue())


if __name__ == "__main__":
    unittest.main()