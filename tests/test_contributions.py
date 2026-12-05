from datetime import date, timedelta
import importlib.util
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

script = Path(__file__).resolve().parents[1] / "scripts/generate_contributions.py"
sys.path.insert(0, str(script.parent))
spec = importlib.util.spec_from_file_location("contribution_generator", script)
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def fixture_html(*, omit_tooltip=False, duplicate=False):
    start = date(2025, 11, 30)
    rows = []
    for index in range(367):
        current = start + timedelta(days=index)
        count = 12 if index == 200 else 0
        level = 2 if count else 0
        rows.append(f'<td data-date="{current}" id="day-{index}" data-level="{level}"></td>')
        if omit_tooltip and index == 200:
            continue
        text = "12 contributions on June 18th." if count else "No contributions on a date."
        rows.append(f'<tool-tip for="day-{index}">{text}</tool-tip>')
    if duplicate:
        rows.append('<td data-date="2025-11-30" id="another-day" data-level="0"></td>')
        rows.append('<tool-tip for="another-day">No contributions on a date.</tool-tip>')
    return "".join(reversed(rows))  # GitHub sends cells grouped by weekday, not chronological order.


def snapshot():
    days = generator.parse_contributions(fixture_html())
    return dict(version=1, username="doraemyon", total=12, days=days,
                start_date=days[0]["date"], end_date=days[-1]["date"],
                updated_at="2026-12-01T00:00:00Z")


class CalendarTests(unittest.TestCase):
    def test_final_week_is_completed_without_changing_source_data(self):
        for last in (date(2026, 12, 5) - timedelta(days=i) for i in range(7)):
            data = snapshot()
            data["days"] = [day for day in data["days"] if day["date"] <= last.isoformat()]
            # Extend the fixture to each weekday of the same week.
            current = date.fromisoformat(data["days"][-1]["date"])
            while current < last:
                current += timedelta(days=1)
                data["days"].append(dict(date=current.isoformat(), count=0, level=0))
            data["end_date"] = last.isoformat()
            before = json.dumps(data, sort_keys=True)
            rendered = generator.calendar_days(data)
            self.assertEqual(rendered[-1]["date"], "2026-12-05")
            self.assertEqual(sum(day["count"] for day in rendered), data["total"])
            self.assertEqual(json.dumps(data, sort_keys=True), before)
            placeholders = rendered[len(data["days"]):]
            self.assertTrue(all(day["placeholder"] and day["count"] == day["level"] == 0 for day in placeholders))
            svg = ET.fromstring(generator.render_svg(data))
            ns = {"s": generator.SVG_NS}
            self.assertEqual(len(svg.findall(".//s:g[@data-placeholder='true']", ns)), len(placeholders))

    def test_reads_actual_counts_and_sorts_days(self):
        days = generator.parse_contributions(fixture_html())
        self.assertEqual(len(days), 367)
        self.assertEqual(days[200]["count"], 12)
        self.assertEqual(sum(day["count"] for day in days), 12)

    def test_rejects_missing_counts_instead_of_publishing_partial_calendar(self):
        with self.assertRaises(ValueError):
            generator.parse_contributions(fixture_html(omit_tooltip=True))

    def test_rejects_duplicate_dates(self):
        with self.assertRaises(ValueError):
            generator.parse_contributions(fixture_html(duplicate=True))

    def test_rejects_login_page(self):
        with self.assertRaises(ValueError):
            generator.parse_contributions("<html>Please sign in</html>")

    def test_rejects_mismatched_cache_total(self):
        data = snapshot()
        data["total"] = 13
        with self.assertRaises(ValueError):
            generator.validate_snapshot(data, "doraemyon")

    def test_preserves_original_snapshot_and_timestamp_on_network_failure(self):
        data = snapshot()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contributions.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(generator, "fetch_contributions", side_effect=RuntimeError("offline")):
                result = generator.refresh_snapshot("doraemyon", path, allow_stale=True)
                self.assertEqual(result, data)

    def test_network_failure_without_cache_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(generator, "fetch_contributions", side_effect=RuntimeError("offline")):
                with self.assertRaises(RuntimeError):
                    generator.refresh_snapshot("doraemyon", Path(directory)/"missing.json", allow_stale=True)

    def test_svg_keeps_every_day_and_static_active_square(self):
        svg = ET.fromstring(generator.render_svg(snapshot()))
        namespace = {"s": generator.SVG_NS}
        days = svg.findall(".//s:g[@class='day']", namespace)
        self.assertEqual(len(days), 371)
        active = next(day for day in days if day.attrib["data-count"] == "12")
        base = active.find(".//s:rect[@class='base']", namespace)
        self.assertGreater(float(base.attrib["fill-opacity"]), 0.7)
        self.assertEqual(len(active.findall(".//s:g[@class='spark']", namespace)), 1)
        self.assertNotIn("script", [node.tag.split("}")[-1] for node in svg.iter()])

    def test_readme_image_has_native_opacity_animation_and_a_static_base(self):
        svg = ET.fromstring(generator.render_svg(snapshot()))
        ns = {"s": generator.SVG_NS}
        halo = svg.find(".//s:g[@class='spark']", ns)
        animation = halo.find("s:animate", ns)
        self.assertEqual(animation.attrib["attributeName"], "opacity")
        self.assertEqual(animation.attrib["repeatCount"], "indefinite")
        self.assertNotIn("0", animation.attrib["values"].split(";"))
        base = svg.find(".//s:g[@data-count='12']//s:rect[@class='base']", ns)
        self.assertEqual(len(list(base)), 0)

    def test_gif_has_multiple_frames_without_erasing_real_activity(self):
        from PIL import Image, ImageSequence
        renderer_spec = importlib.util.spec_from_file_location("preview", script.parent / "render_preview.py")
        renderer = importlib.util.module_from_spec(renderer_spec)
        renderer_spec.loader.exec_module(renderer)
        data = snapshot()
        current = date.fromisoformat(data["days"][200]["date"])
        first = date.fromisoformat(data["start_date"])
        origin = first - timedelta(days=(first.weekday()+1) % 7)
        active_pixel = (63 + (current-origin).days//7*16 + 6, 78 + (current.weekday()+1)%7*16 + 6)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preview.gif"
            renderer.write_gif(data, path, generator.PALETTE, generator.color_index, frame_count=8)
            with Image.open(path) as image:
                self.assertGreater(image.n_frames, 1)
                frames = [frame.convert("RGB").copy() for frame in ImageSequence.Iterator(image)]
                self.assertTrue(any(frame.tobytes() != frames[0].tobytes() for frame in frames[1:]))
                self.assertEqual(len({frame.getpixel(active_pixel) for frame in frames}), 1)
                self.assertNotEqual(frames[0].getpixel(active_pixel), renderer.rgb(renderer.BACKGROUND))
                empty_colors = {frame.getpixel((69,84)) for frame in frames}
                self.assertEqual(len(empty_colors), 1)
                self.assertLess(max(next(iter(empty_colors))), 50)
                self.assertNotEqual(next(iter(empty_colors)), renderer.rgb(renderer.BACKGROUND))

    def test_colors_follow_github_contribution_levels_in_order(self):
        expected = ["#7ee787", "#79c0ff", "#e3c26e", "#e8a1c0"]
        self.assertEqual([generator.PALETTE[generator.color_index(level)] for level in range(1,5)], expected)
        for invalid in (0, 5, -1, True, "2026-12-01"):
            with self.assertRaises(ValueError):
                generator.color_index(invalid)

    def test_rendered_days_use_contribution_intensity_instead_of_date(self):
        data = snapshot()
        for index, count in enumerate((1,4,11,23)):
            data["days"][index].update(count=count, level=index+1)
        data["days"][10].update(count=2, level=1)
        data["total"] = sum(day["count"] for day in data["days"])
        svg = ET.fromstring(generator.render_svg(data))
        ns = {"s": generator.SVG_NS}
        for index, expected in enumerate(("#7ee787", "#79c0ff", "#e3c26e", "#e8a1c0")):
            day = svg.find(f".//s:g[@data-date='{data['days'][index]['date']}']", ns)
            base = day.find(".//s:rect[@class='base']", ns)
            self.assertEqual(base.attrib["fill"], expected)
            self.assertEqual(float(base.attrib["fill-opacity"]), 1)
        same_level = svg.find(f".//s:g[@data-date='{data['days'][10]['date']}']//s:rect[@class='base']", ns)
        self.assertEqual(same_level.attrib["fill"], "#7ee787")
        empty = svg.find(f".//s:g[@data-date='{data['days'][4]['date']}']//s:rect[@class='base']", ns)
        self.assertEqual(empty.attrib["fill"], "#20262e")
        legend = svg.find(".//s:g[@class='calendar-legend']", ns)
        self.assertEqual([item.attrib["fill"] for item in legend.findall("s:rect", ns)], ["#20262e", "#7ee787", "#79c0ff", "#e3c26e", "#e8a1c0"])


if __name__ == "__main__":
    unittest.main()
