"""Render an animated calendar from GitHub's public contribution data."""
from __future__ import annotations

import argparse
import calendar
from datetime import date, datetime, timedelta, timezone
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import re
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

PALETTE = ("#61d76b", "#64b9de", "#f3f17b", "#e77cb2")
SVG_NS = "http://www.w3.org/2000/svg"
ROOT = Path(__file__).resolve().parents[1]
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
ET.register_namespace("", SVG_NS)


class ContributionsParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = {}
        self.tooltips = {}
        self.tooltip_for = None
        self.tooltip_text = []

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "td" and "data-date" in values:
            key = values.get("id")
            if not key or key in self.cells:
                raise ValueError("Missing or duplicate contribution cell ID.")
            self.cells[key] = values
        if tag == "tool-tip":
            self.tooltip_for = values.get("for")
            self.tooltip_text = []

    def handle_data(self, text):
        if self.tooltip_for:
            self.tooltip_text.append(text)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tooltip_for:
            self.tooltips[self.tooltip_for] = " ".join("".join(self.tooltip_text).split())
            self.tooltip_for = None
            self.tooltip_text = []


def validate_days(days, minimum=350):
    if not isinstance(days, list) or not minimum <= len(days) <= 378:
        raise ValueError("Unexpected number of calendar days.")
    previous = None
    for day in days:
        if not isinstance(day, dict) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(day.get("date", ""))):
            raise ValueError("Invalid contribution date.")
        current = date.fromisoformat(day["date"])
        if previous is not None and current != previous + timedelta(days=1):
            raise ValueError("Dates must be unique, continuous and sorted.")
        previous = current
        count, level = day.get("count"), day.get("level")
        if type(count) is not int or not 0 <= count <= 10_000_000:
            raise ValueError("Invalid contribution count.")
        if type(level) is not int or not 0 <= level <= 4:
            raise ValueError("Invalid contribution level.")
        if (count == 0) != (level == 0):
            raise ValueError("Contribution count and intensity disagree.")
    return days


def parse_contributions(html):
    parser = ContributionsParser()
    parser.feed(html)
    days = []
    for identifier, values in parser.cells.items():
        tooltip = parser.tooltips.get(identifier, "")
        match = re.match(r"(No|[0-9][0-9,]*) contributions?\b", tooltip, re.I)
        if not match:
            raise ValueError("A contribution count is missing; refusing a partial calendar.")
        count = 0 if match[1].lower() == "no" else int(match[1].replace(",", ""))
        days.append({"date": values["data-date"], "count": count, "level": int(values["data-level"])})
    return validate_days(sorted(days, key=lambda item: item["date"]))


def fetch_contributions(username):
    if not LOGIN.fullmatch(username):
        raise ValueError("Invalid GitHub username.")
    request = Request(
        f"https://github.com/users/{username}/contributions",
        headers={"User-Agent": "profile-contribution-glow/1.0", "Accept": "text/html"},
    )
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=25) as response:
                return parse_contributions(response.read().decode("utf-8"))
        except (OSError, ValueError) as error:
            last_error = error
            if attempt < 2:
                time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"Public contributions could not be refreshed: {last_error}")


def color_index(day):
    return hashlib.sha256(day.encode("ascii")).digest()[0] % len(PALETTE)


def validate_snapshot(snapshot, username):
    if snapshot.get("username") != username or snapshot.get("version") != 1:
        raise ValueError("Snapshot does not match this profile.")
    days = validate_days(snapshot["days"])
    if snapshot.get("total") != sum(day["count"] for day in days):
        raise ValueError("Snapshot total does not match its day counts.")
    if snapshot.get("start_date") != days[0]["date"] or snapshot.get("end_date") != days[-1]["date"]:
        raise ValueError("Snapshot range does not match its days.")
    datetime.fromisoformat(snapshot["updated_at"].replace("Z", "+00:00"))
    return snapshot


def refresh_snapshot(username, snapshot_path, allow_stale=False):
    try:
        days = fetch_contributions(username)
        return {
            "version": 1, "username": username,
            "start_date": days[0]["date"], "end_date": days[-1]["date"],
            "total": sum(day["count"] for day in days),
            "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "source": f"https://github.com/users/{username}/contributions",
            "days": days,
        }
    except (OSError, ValueError, RuntimeError):
        if not allow_stale or not snapshot_path.is_file():
            raise
        snapshot = validate_snapshot(json.loads(snapshot_path.read_text(encoding="utf-8")), username)
        print("::warning::Public contribution refresh failed. Preserving the last validated snapshot and its original timestamp.", file=sys.stderr)
        return snapshot


def render_svg(snapshot):
    validate_snapshot(snapshot, snapshot["username"])
    username = snapshot["username"]
    if not LOGIN.fullmatch(username):
        raise ValueError("Invalid GitHub username.")
    days = snapshot["days"]
    first = date.fromisoformat(days[0]["date"])
    origin = first - timedelta(days=(first.weekday() + 1) % 7)
    width, height, x0, y0, pitch, square = 960, 244, 63, 78, 16, 12
    def node(parent, tag, **attributes):
        return ET.SubElement(parent, f"{{{SVG_NS}}}{tag}", {key: str(value) for key, value in attributes.items()})
    svg = ET.Element(f"{{{SVG_NS}}}svg", {
        "width": str(width), "height": str(height), "viewBox": f"0 0 {width} {height}",
        "role": "img", "aria-labelledby": "calendar-title calendar-description",
        "class": "contribution-glow", "data-updated": snapshot["updated_at"],
    })
    node(svg, "title", id="calendar-title").text = f"{username}: {snapshot['total']:,} contributions in the last year"
    node(svg, "desc", id="calendar-description").text = (
        f"Actual public GitHub contributions from {snapshot['start_date']} to {snapshot['end_date']}. "
        "Four decorative colors with a pulsing halo. Active squares never disappear."
    )
    node(svg, "style").text = """
      text { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }
      .cell { transform-box: fill-box; transform-origin: center; transition: transform .35s ease; }
      .spark { opacity: .6; }
      .day { outline: none; cursor: default; }
      .day:hover .cell, .day:focus .cell { transform: scale(1.28); }
      .day:hover .spark, .day:focus .spark { opacity: 1 !important; }
      .day:focus .base { stroke: #e2f3e7; stroke-width: 1; }
      .day[data-count="0"]:hover .base { stroke: #58725f; stroke-width: 1; }
      @media (prefers-reduced-motion: reduce) {
        .spark { opacity: .5 !important; }
        .cell { transition: none; }
        .day:hover .cell, .day:focus .cell { transform: none; }
      }
    """
    definitions = node(svg, "defs")
    for index, _ in enumerate(PALETTE):
        glow = node(definitions, "filter", id=f"halo-{index}", x="-200%", y="-200%", width="500%", height="500%")
        glow.set("color-interpolation-filters", "sRGB")
        node(glow, "feGaussianBlur", stdDeviation="2.6", result="bloom")
        merge = node(glow, "feMerge")
        node(merge, "feMergeNode", **{"in": "bloom"})
        node(merge, "feMergeNode", **{"in": "bloom"})
        node(merge, "feMergeNode", **{"in": "SourceGraphic"})
    node(svg, "rect", width=width, height=height, rx="10", fill="#0d1410")
    node(svg, "text", x="26", y="32", fill="#e7eee9", **{"font-size": "17", "font-weight": "500"}).text = (
        f"{snapshot['total']:,} contributions in the last year"
    )
    node(svg, "text", x="934", y="32", fill="#91a599", **{"font-size": "13", "text-anchor": "end"}).text = username
    for weekday, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        node(svg, "text", x="25", y=y0 + weekday * pitch + 10, fill="#8da194", **{"font-size": "10"}).text = label
    last_month = None
    for day in days:
        current = date.fromisoformat(day["date"])
        week = (current - origin).days // 7
        row = (current.weekday() + 1) % 7
        x, y = x0 + week * pitch, y0 + row * pitch
        month_key = (current.year, current.month)
        if row == 0 and month_key != last_month and (current - first).days <= len(days) - 10 and (week > 0 or current.day <= 7):
            node(svg, "text", x=x, y="63", fill="#8da194", **{"font-size": "11"}).text = calendar.month_abbr[current.month]
            last_month = month_key
        group = node(svg, "g", **{"class": "day", "data-date": day["date"], "data-count": day["count"],
                                  "data-level": day["level"], "transform": f"translate({x} {y})"})
        label = "No contributions" if day["count"] == 0 else f"{day['count']:,} contribution" + ("s" if day["count"] != 1 else "")
        node(group, "title").text = f"{label} on {day['date']}"
        cell_group = node(group, "g", **{"class": "cell"})
        color = "#1f2a22"
        opacity = 1
        if day["count"]:
            index = color_index(day["date"])
            color = PALETTE[index]
            digest = hashlib.sha256(day["date"].encode("ascii")).digest()
            duration, delay = 2.2 + digest[1] / 110, -digest[2] / 40
            halo = node(cell_group, "g", **{"class": "spark", "opacity": ".6"})
            node(halo, "animate", attributeName="opacity", values=".35;.95;.35", dur=f"{duration:.2f}s", begin=f"{delay:.2f}s", repeatCount="indefinite", calcMode="spline", keyTimes="0;0.5;1", keySplines=".42 0 .58 1;.42 0 .58 1")
            node(halo, "rect", width=square, height=square, rx="2.5", fill=color, filter=f"url(#halo-{index})")
            opacity = min(1, .66 + .085 * day["level"])
        node(cell_group, "rect", width=square, height=square, rx="2.5", fill=color,
             **{"class": "base", "fill-opacity": f"{opacity:.3f}"})
    node(svg, "text", x="26", y="220", fill="#8da194", **{"font-size": "11"}).text = "Public GitHub activity"
    for index, color in enumerate(PALETTE):
        node(svg, "rect", x=804 + index * 18, y="209", width="10", height="10", rx="2", fill=color)
    node(svg, "text", x="934", y="220", fill="#8da194", **{"font-size": "11", "text-anchor": "end"}).text = "Glow"
    return ET.tostring(svg, encoding="unicode", xml_declaration=False) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True)
    parser.add_argument("--allow-stale", action="store_true")
    arguments = parser.parse_args()
    if not LOGIN.fullmatch(arguments.username):
        parser.error("Invalid GitHub username.")
    snapshot_path = ROOT / "site/contributions.json"
    snapshot = refresh_snapshot(arguments.username, snapshot_path, arguments.allow_stale)
    rendered = render_svg(snapshot)
    for relative in ("assets/contributions.svg", "site/contributions.svg"):
        output = ROOT / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8", newline="\n")
    from render_preview import write_gif
    write_gif(snapshot, ROOT / "assets/contributions.gif", PALETTE, color_index)
    static = ET.fromstring(rendered)
    for parent in static.iter():
        for child in list(parent):
            if child.tag == f"{{{SVG_NS}}}animate":
                parent.remove(child)
    (ROOT / "assets/contributions-static.svg").write_text(ET.tostring(static, encoding="unicode") + "\n", encoding="utf-8", newline="\n")
    snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Rendered {len(snapshot['days'])} days; {snapshot['total']} contributions; snapshot {snapshot['updated_at']}")


if __name__ == "__main__":
    main()
