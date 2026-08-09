from __future__ import annotations

import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATOR = REPO_ROOT / "skills" / "journal-generator" / "scripts" / "gen_journal.py"
FIXTURE_CONFIG = REPO_ROOT / "tests" / "fixtures" / "captions.example.json"
ENGLISH_FIXTURE_CONFIG = REPO_ROOT / "tests" / "fixtures" / "captions.en.example.json"


class JournalGeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory(prefix="journal-generator-test-")
        self.root = Path(self.temporary_directory.name)
        self.materials = self.root / "materials"
        self.materials.mkdir()
        for filename, color in (
            ("01-red.jpg", (184, 91, 76)),
            ("02-green.jpg", (77, 125, 96)),
            ("03-blue.jpg", (72, 105, 148)),
        ):
            image = Image.new("RGB", (900, 1200), color)
            draw = ImageDraw.Draw(image)
            draw.rectangle((100, 140, 800, 1060), outline=(245, 240, 230), width=18)
            image.save(self.materials / filename, format="JPEG", quality=90)

        self.config = self.root / "generated-captions.json"
        self.config.write_text(FIXTURE_CONFIG.read_text(encoding="utf-8"), encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def run_generator(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(GENERATOR), *arguments],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_generates_both_layouts(self) -> None:
        for layout in ("S", "checklist"):
            with self.subTest(layout=layout):
                output = self.root / f"{layout}.png"
                result = self.run_generator(
                    "--dir",
                    str(self.materials),
                    "--config",
                    str(self.config),
                    "--layout",
                    layout,
                    "--ratio",
                    "3:4",
                    "--out",
                    str(output),
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(output.is_file())
                with Image.open(output) as image:
                    self.assertEqual(image.size, (1080, 1440))
                    self.assertEqual(image.mode, "RGB")
                    self.assertEqual(image.info.get("journal-generator"), "1")

    def test_generates_nine_sixteen_output(self) -> None:
        output = self.root / "vertical.png"
        result = self.run_generator(
            "--dir",
            str(self.materials),
            "--config",
            str(self.config),
            "--layout",
            "S",
            "--ratio",
            "9:16",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(output) as image:
            self.assertEqual(image.size, (1080, 1920))

    def test_generates_english_caption_config(self) -> None:
        english_config = self.root / "generated-captions-en.json"
        english_config.write_text(
            ENGLISH_FIXTURE_CONFIG.read_text(encoding="utf-8"), encoding="utf-8"
        )
        output = self.root / "english.png"
        result = self.run_generator(
            "--dir",
            str(self.materials),
            "--config",
            str(english_config),
            "--layout",
            "checklist",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.is_file())

    def test_english_wrap_preserves_word_boundaries(self) -> None:
        namespace = runpy.run_path(str(GENERATOR))
        wrap_line = namespace["wrap_line"]
        image = Image.new("RGB", (300, 100), (255, 255, 255))
        draw = ImageDraw.Draw(image)
        text = "Coffee waits quietly beside the window"
        lines = wrap_line(draw, text, ImageFont.load_default(), 90)
        self.assertGreater(len(lines), 1)
        self.assertEqual(" ".join(lines), text)

    def test_rejects_photo_path_outside_material_directory(self) -> None:
        outside = self.root / "outside.jpg"
        Image.new("RGB", (100, 100), (255, 255, 255)).save(outside)
        unsafe_config = self.root / "unsafe.json"
        unsafe_config.write_text(
            json.dumps({"photos": [{"file": "../outside.jpg", "title": "unsafe"}]}),
            encoding="utf-8",
        )
        output = self.root / "unsafe.png"
        result = self.run_generator(
            "--dir",
            str(self.materials),
            "--config",
            str(unsafe_config),
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("照片路径不能离开素材目录", result.stderr)
        self.assertFalse(output.exists())

    def test_rejects_missing_explicit_config(self) -> None:
        result = self.run_generator(
            "--dir",
            str(self.materials),
            "--config",
            str(self.root / "missing.json"),
            "--out",
            str(self.root / "missing.png"),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("文案配置不存在", result.stderr)


if __name__ == "__main__":
    unittest.main()
