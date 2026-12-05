import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from test_contributions import generator, snapshot
from themes import DARK, LIGHT, light_palette, luminance
from render_preview import write_gif


class ThemeTests(unittest.TestCase):
    def test_both_fixed_themes_and_auto_keep_identical_contributions(self):
        views = [ET.fromstring(generator.render_svg(snapshot(), theme)) for theme in ("dark", "light", "auto")]
        ns = {"s": generator.SVG_NS}
        expected = [(day["date"], str(day["count"]), str(day["level"])) for day in generator.calendar_days(snapshot())]
        for view in views:
            actual = [(day.attrib["data-date"], day.attrib["data-count"], day.attrib["data-level"])
                      for day in view.findall(".//s:g[@class='day']", ns)]
            self.assertEqual(actual, expected)
            self.assertEqual(view.attrib["data-updated"], snapshot()["updated_at"])
        self.assertEqual([view.attrib["data-theme"] for view in views], ["dark", "light", "auto"])
        auto_style = views[2].find("s:style", ns).text
        self.assertIn("@media(prefers-color-scheme:light)", auto_style)
        self.assertIn("--cg-background:#ffffff", auto_style)
        self.assertIn("--cg-background:#0d1117", auto_style)
        self.assertNotIn("@media(prefers-color-scheme:", views[0].find("s:style", ns).text)
        self.assertNotIn("@media(prefers-color-scheme:", views[1].find("s:style", ns).text)

    def test_dark_colors_remain_exact_and_light_colors_have_contrast(self):
        self.assertEqual(tuple(generator.PALETTE), ("#7ee787", "#79c0ff", "#e3c26e", "#e8a1c0"))
        for color in light_palette(generator.PALETTE):
            self.assertGreaterEqual(1.05 / (luminance(color) + .05), 3.2)
        self.assertEqual(light_palette(("#000000",) * 4), ("#000000",) * 4)

    def test_light_gif_is_white_and_animated_without_erasing_active_days(self):
        from PIL import Image, ImageSequence
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "light.gif"
            write_gif(snapshot(), path, generator.PALETTE, generator.color_index, frame_count=8, theme="light")
            with Image.open(path) as image:
                frames = [frame.convert("RGB").copy() for frame in ImageSequence.Iterator(image)]
            self.assertGreater(len(frames), 1)
            self.assertEqual({frame.getpixel((0, 0)) for frame in frames}, {(255, 255, 255)})
            self.assertTrue(any(frame.tobytes() != frames[0].tobytes() for frame in frames[1:]))
            # The fixture's active day occupies the same cell in every theme.
            from datetime import date, timedelta
            first = date.fromisoformat(snapshot()["start_date"])
            current = date.fromisoformat(snapshot()["days"][200]["date"])
            origin = first - timedelta(days=(first.weekday() + 1) % 7)
            pixel = (63 + (current-origin).days//7*16 + 6, 78 + (current.weekday()+1)%7*16 + 6)
            self.assertEqual(len({frame.getpixel(pixel) for frame in frames}), 1)
            self.assertNotEqual(frames[0].getpixel(pixel), (255, 255, 255))

    def test_profile_theme_markers_target_links_instead_of_image_sources(self):
        from html.parser import HTMLParser
        class LinkedImages(HTMLParser):
            def __init__(self):
                super().__init__()
                self.href = ""
                self.images = {}
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "a":
                    self.href = attrs.get("href", "")
                elif tag == "img" and "#gh-" in self.href:
                    self.images[self.href.rsplit("#", 1)[1]] = attrs["src"]
            def handle_endtag(self, tag):
                if tag == "a":
                    self.href = ""
        parser = LinkedImages()
        parser.feed((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn("contributions.svg", parser.images["gh-dark-mode-only"])
        self.assertIn("contributions-light.svg", parser.images["gh-light-mode-only"])

    def test_unknown_themes_are_rejected(self):
        with self.assertRaises(ValueError):
            generator.render_svg(snapshot(), "unknown")
