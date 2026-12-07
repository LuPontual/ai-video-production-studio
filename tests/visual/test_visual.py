"""Visual Intelligence Library tests.

  python3 -m unittest tests.visual.test_visual            # fast (≈20 s)
  VISUAL_SLOW=1 python3 -m unittest tests.visual.test_visual   # + Cozy ambient-loop fixtures (≈4 min, 8 videos)
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from studio.visual import ROOT, adapters, catalog, verify_resolution as vr, visual_qa as vq

BRIEF = ROOT / "brands/cozy-dreamy-night/briefs/thumbnail-moonlight-rio.visual-brief.json"


def detailed(w, h, seed=1):
    rng = np.random.default_rng(seed)
    a = ndimage.gaussian_filter(rng.normal(128, 40, (h, w)), 0.6)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


class Adapters(unittest.TestCase):
    def setUp(self):
        self.brief = json.loads(BRIEF.read_text())

    def test_brief_valid(self):
        self.assertEqual(adapters.validate_brief(self.brief), [])

    def test_runway_blocks_native_4k(self):
        p = adapters.plan(self.brief, "runway_gen4_image")
        self.assertEqual(p["status"], "blocked")
        self.assertTrue(p["upscale_needed"])

    def test_openai_size_rules(self):
        p = adapters.plan(self.brief, "openai_gpt_image")
        w, h = p["native_px"]
        self.assertEqual((w % 16, h % 16), (0, 0))
        self.assertLessEqual(max(w, h), 3840)
        self.assertLessEqual(w * h, 8_294_400)
        b = dict(self.brief, output=dict(self.brief["output"], target_px=[7680, 4320]))
        self.assertEqual(adapters.plan(b, "openai_gpt_image")["status"], "blocked")   # 8K cannot be native

    def test_gemini_uppercase_and_size(self):
        p = adapters.plan(self.brief, "gemini_nano_banana")
        self.assertEqual(p["request"]["response_format"]["image_size"], "4K")
        self.assertFalse(p["native_px_exact"])

    def test_no_text_clause_when_no_text(self):
        self.assertIn("No text", adapters.compose_prompt(self.brief, "openai_gpt_image"))

    def test_runway_prompt_limit(self):
        b = dict(self.brief, subject="x " * 600, output=dict(self.brief["output"], target_px=[1920, 1080], native_required=False))
        self.assertIn("chars >", " ".join(adapters.plan(b, "runway_gen4_image")["errors"]))


class Catalog(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(catalog.validate(catalog.load()), [])

    def test_brand_isolation(self):
        hits = catalog.search(catalog.load(), "", brand="lullia")
        self.assertTrue(all(e["brand"] in ("lullia", "universal") for e in hits))
        self.assertFalse(any(e["brand"] == "cozy-dreamy-night" for e in hits))

    def test_search_finds_star_rule(self):
        ids = [e["id"] for e in catalog.search(catalog.load(), "artificial stars", brand="cozy-dreamy-night")]
        self.assertIn("cozy-night-sky-realism", ids)


class Resolution(unittest.TestCase):
    def test_native_vs_upscaled(self):
        with tempfile.TemporaryDirectory() as td:
            nat, up = Path(td, "n.png"), Path(td, "u.png")
            detailed(1920, 1080).save(nat)
            detailed(960, 540).resize((1920, 1080), Image.LANCZOS).save(up)
            self.assertEqual(vr.verify(str(nat), (1920, 1080))["verdict"], "native")
            r = vr.verify(str(up), (1920, 1080))
            self.assertEqual(r["verdict"], "upscaled")
            self.assertFalse(r["pass"])
            self.assertIn("upscaled", r["label_for_delivery"])

    def test_flat_sky_does_not_fake_upscale(self):
        a = np.asarray(detailed(1920, 1080), np.float32)
        a[:540] = 20.0                                   # half the frame a flat night sky
        with tempfile.TemporaryDirectory() as td:
            p = Path(td, "s.png"); Image.fromarray(a.astype(np.uint8)).save(p)
            self.assertEqual(vr.verify(str(p))["verdict"], "native")

    def test_jpeg_native_survives(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td, "n.jpg"); detailed(1920, 1080).save(p, quality=90)
            self.assertEqual(vr.verify(str(p))["verdict"], "native")


class VideoPrimitives(unittest.TestCase):
    def test_phase_shift_subpixel(self):
        a = np.asarray(detailed(256, 256), np.float32)
        b = ndimage.shift(a, (0, 3.4), order=3, mode="wrap")
        dx, dy = vq.phase_shift(a, b)
        self.assertAlmostEqual(abs(dx), 3.4, delta=0.25); self.assertAlmostEqual(dy, 0, delta=0.25)

    def test_seam_detects_reset(self):
        rng = np.random.default_rng(0)
        base = rng.normal(100, 10, (64, 64)).astype(np.float32)
        good = np.stack([base + 5 * np.sin(2 * np.pi * i / 48) for i in range(48)])
        bad = np.stack([base + 40 * i / 48 for i in range(48)])
        self.assertTrue(vq.loop_seam(good)["seam_ok"])
        self.assertFalse(vq.loop_seam(bad)["seam_ok"])


@unittest.skipUnless(os.environ.get("VISUAL_SLOW"), "set VISUAL_SLOW=1 for ambient-loop fixtures")
class CozyAmbientLoop(unittest.TestCase):
    EXPECT = {"clean": [], "seam": ["loop_seam_invisible"], "stars": ["no_artificial_stars"], "flash": ["no_flicker"],
              "drift": ["camera_locked"], "zoom": ["camera_locked"], "audio": ["no_audio_in_master_clip"], "upscaled": ["resolution_native"]}

    @classmethod
    def setUpClass(cls):
        cls.dir = Path(os.environ.get("VISUAL_FIXTURES", "/tmp/visual-fixtures"))
        if not (cls.dir / "cozy_upscaled.mp4").exists():
            subprocess.run(["python3", str(ROOT / "tests/visual/make_fixtures.py"), str(cls.dir)], check=True)

    def test_each_failure_mode_is_caught(self):
        for kind, must_fail in self.EXPECT.items():
            r = vq.run(str(self.dir / f"cozy_{kind}.mp4"), "cozy_ambient_loop")
            with self.subTest(kind=kind):
                if not must_fail:
                    self.assertEqual(r["mandatory_failed"], [])
                for c in must_fail:
                    self.assertIn(c, r["mandatory_failed"])


if __name__ == "__main__":
    unittest.main()
