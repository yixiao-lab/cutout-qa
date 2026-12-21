"""Unit tests for cutout-qa auditors and CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from cutout_qa.auditors import audit_alpha, audit_amazon, audit_passport, stamp_dpi
from cutout_qa.cli import main


class TestCutoutQA(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_amazon_compliant_passes(self) -> None:
        p = self.tmp / "mug_pass.png"
        im = Image.new("RGB", (2000, 2000), (255, 255, 255))
        draw = ImageDraw.Draw(im)
        # 88% height centered subject
        draw.rectangle([300, 120, 1700, 1880], fill=(40, 75, 130))
        im.save(p)

        res = audit_amazon(p)
        self.assertTrue(res["passed"])
        self.assertEqual(res["border_pure_white_pct"], 100.0)
        self.assertGreaterEqual(res["subject_fill_pct"], 85.0)

    def test_amazon_off_white_and_small_fill_fails(self) -> None:
        p = self.tmp / "bottle_fail.jpg"
        im = Image.new("RGB", (1600, 1600), (252, 252, 252))
        draw = ImageDraw.Draw(im)
        # Only 50% fill
        draw.rectangle([400, 400, 1200, 1200], fill=(30, 30, 30))
        im.save(p, quality=95)

        res = audit_amazon(p, white_tolerance=0)
        self.assertFalse(res["passed"])
        self.assertLess(res["border_pure_white_pct"], 50.0)
        self.assertLess(res["subject_fill_pct"], 85.0)

    def test_alpha_detects_fake_vs_real_transparency(self) -> None:
        fake = self.tmp / "fake_rgba.png"
        Image.new("RGBA", (400, 400), (240, 240, 240, 255)).save(fake)
        fake_res = audit_alpha(fake)
        self.assertFalse(fake_res["passed"])
        self.assertEqual(fake_res["transparent_pct"], 0.0)

        real = self.tmp / "real_rgba.png"
        im = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        draw.ellipse([80, 80, 320, 320], fill=(20, 120, 200, 255))
        # Add soft feathered ring
        draw.ellipse([78, 78, 322, 322], outline=(20, 120, 200, 128), width=2)
        im.save(real)
        real_res = audit_alpha(real)
        self.assertTrue(real_res["passed"])
        self.assertGreater(real_res["transparent_pct"], 50.0)
        self.assertGreater(real_res["semi_transparent_edge_pct"], 0.0)

    def test_passport_white_and_lightblue_and_shadow_failure(self) -> None:
        us_pass = self.tmp / "us_pass.jpg"
        im = Image.new("RGB", (600, 600), (255, 255, 255))
        draw = ImageDraw.Draw(im)
        draw.ellipse([180, 120, 420, 420], fill=(180, 130, 100))
        draw.rectangle([120, 420, 480, 600], fill=(30, 45, 70))
        im.save(us_pass, dpi=(300, 300), quality=95, subsampling=0)
        res_us = audit_passport(us_pass, preset="us")
        self.assertTrue(res_us["passed"])
        self.assertLessEqual(res_us["bg_std_dev"], 2.0)

        lb_pass = self.tmp / "lightblue_pass.png"
        im2 = Image.new("RGB", (600, 600), (186, 230, 253))
        draw2 = ImageDraw.Draw(im2)
        draw2.ellipse([180, 120, 420, 420], fill=(160, 120, 95))
        im2.save(lb_pass)
        res_lb = audit_passport(lb_pass, preset="lightblue_id")
        self.assertTrue(res_lb["passed"])
        self.assertEqual(res_lb["color_delta"], 0.0)

        shadow_fail = self.tmp / "shadow_wall.jpg"
        im3 = Image.new("RGB", (600, 600), (255, 255, 255))
        px = im3.load()
        for y in range(600):
            for x in range(600):
                shade = int(250 - (x / 600) * 90)
                px[x, y] = (shade, shade - 5, shade - 10)
        im3.save(shadow_fail, quality=92)
        res_shadow = audit_passport(shadow_fail, preset="us")
        self.assertFalse(res_shadow["passed"])
        self.assertGreater(res_shadow["bg_std_dev"], 10.0)

    def test_stamp_dpi_and_cli_json(self) -> None:
        src = self.tmp / "raw.png"
        dst = self.tmp / "print_ready.jpg"
        Image.new("RGB", (600, 600), (255, 255, 255)).save(src)
        stamp_dpi(src, dst, dpi=300)
        with Image.open(dst) as saved:
            self.assertEqual(tuple(round(v) for v in saved.info["dpi"]), (300, 300))

        buf = StringIO()
        with patch("sys.stdout", buf):
            code = main(["passport", str(dst), "--preset", "us", "--json"])
        self.assertEqual(code, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(len(parsed), 1)
        self.assertTrue(parsed[0]["passed"])


if __name__ == "__main__":
    unittest.main()
