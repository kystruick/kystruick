"""Render a lightweight SVG from the unsigned GitHub contribution calendar."""

from argparse import ArgumentParser
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

CALENDAR_URL = "https://github.com/users/kystruick/contributions"
PALETTE = ("#202b43", "#23787a", "#26a7a2", "#52cab8", "#9ff5db")


class ContributionCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.heading = []
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "h2" and values.get("id") == "js-contribution-activity-description":
            self.in_heading = True
        if tag == "td" and "ContributionCalendar-day" in values.get("class", "").split():
            day = date.fromisoformat(values["data-date"])
            level = int(values["data-level"])
            if day in self.days or not 0 <= level < len(PALETTE):
                raise ValueError("Unexpected GitHub contribution cell")
            self.days[day] = level

    def handle_endtag(self, tag):
        if tag == "h2":
            self.in_heading = False

    def handle_data(self, data):
        if self.in_heading:
            self.heading.append(data)


def render(html):
    calendar = ContributionCalendar()
    calendar.feed(html)
    days = sorted(calendar.days)
    heading = " ".join(" ".join(calendar.heading).split())
    count = re.fullmatch(r"([0-9,]+) contributions? in the last year", heading)
    if (
        not count
        or not 360 <= len(days) <= 367
        or (days[-1] - days[0]).days + 1 != len(days)
    ):
        raise ValueError("GitHub calendar format or date range changed; keep the existing SVG")

    start = days[0] - timedelta(days=(days[0].weekday() + 1) % 7)
    end = (days[-1] - start).days // 7
    width, step, top, left = 760, 13, 77, 28
    cells = []
    for day in days:
        week, weekday = divmod((day - start).days, 7)
        x = left + week * step
        y = top + weekday * step
        level = calendar.days[day]
        cells.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="2" fill="{PALETTE[level]}"/>')

    x1, x2 = left + 5, left + end * step + 5
    trail = [f"M{x1} {top + 5}"]
    for row in range(7):
        trail.append(f"H{x2 if row % 2 == 0 else x1}")
        if row != 6:
            trail.append(f"v{step}")

    years = f"{days[0].isoformat()} to {days[-1].isoformat()}"
    count_label = f"{count[1]} visible contribution{'s' if count[1] != '1' else ''} · {years}"
    cells_markup = "\n    ".join(cells)
    snake_path = " ".join(trail)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="192" viewBox="0 0 {width} 192">
  <title>Public GitHub contribution calendar for kystruick</title>
  <desc>{count_label}. Cell intensity follows GitHub's public contribution calendar.</desc>
  <defs><linearGradient id="snake"><stop stop-color="#76e5ff"/><stop offset="1" stop-color="#e4a5ff"/></linearGradient></defs>
  <style>
    @media (prefers-reduced-motion: no-preference) {{
      .snake {{ animation: trace 4.6s linear both; }}
      @keyframes trace {{
        0% {{ opacity: 0; stroke-dashoffset: 16; }}
        5% {{ opacity: .9; }}
        93% {{ opacity: .9; }}
        100% {{ opacity: 0; stroke-dashoffset: -1000; }}
      }}
    }}
  </style>
  <rect x=".75" y=".75" width="758.5" height="190.5" rx="16" fill="#101a30" stroke="#687ca4" stroke-width="1.5"/>
  <g fill="#edf6ff" font-family="system-ui, Segoe UI, sans-serif">
    <text x="28" y="34" font-size="22" font-weight="730">GitHub activity</text>
    <text x="28" y="59" font-size="16" fill="#c9dcf5">{count_label}</text>
  </g>
  <g>{cells_markup}</g>
  <path class="snake" d="{snake_path}" pathLength="1000" fill="none" stroke="url(#snake)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="19 1100" opacity="0"/>
</svg>
'''


def main():
    parser = ArgumentParser()
    parser.add_argument("--calendar-html", type=Path, help="Use a saved public calendar for a reproducible preview")
    parser.add_argument("--output", type=Path, default=Path("assets/contribution-snake.svg"))
    args = parser.parse_args()
    if args.calendar_html:
        source = args.calendar_html.read_text(encoding="utf-8")
    else:
        request = Request(CALENDAR_URL, headers={"User-Agent": "kystruick-profile-calendar/1.0"})
        with urlopen(request, timeout=20) as response:
            if response.geturl() != CALENDAR_URL:
                raise ValueError("Unexpected calendar redirect")
            source = response.read(2_000_000).decode("utf-8")
    graphic = render(source)
    args.output.write_bytes(graphic.encode("utf-8"))


if __name__ == "__main__":
    main()
