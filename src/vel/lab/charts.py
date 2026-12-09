"""Small, dependency-free SVG charts for the README."""

from __future__ import annotations

from html import escape
from typing import Any

INK = "#1c1b22"
MUTED = "#65636f"
GRID = "#e6e4ec"
ACCENT = "#2f6f5e"  # the platform
BASE = "#a3471f"  # the status quo
OTHER = "#b9b6c4"
FONT = "font-family='Inter, Helvetica, Arial, sans-serif'"


def _svg(w: int, h: int, body: str, title: str) -> str:
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' width='{w}' height='{h}' role='img' "
        f"aria-label='{escape(title)}'><rect width='{w}' height='{h}' fill='white'/>{body}</svg>"
    )


def _color(name: str, proposed: str, baseline: str) -> str:
    return ACCENT if name == proposed else BASE if name == baseline else OTHER


def right_calls(designs: list[dict[str, Any]], proposed: str, baseline: str, title: str) -> str:
    rows = sorted([d for d in designs if d["name"] != "oracle"], key=lambda d: -d["right"]["mean"])
    w, row_h, left, right, top = 800, 30, 330, 70, 84
    h = top + row_h * len(rows) + 16
    x = lambda v: left + (w - left - right) * v  # noqa: E731
    out = [
        f"<text x='16' y='28' {FONT} font-size='15' font-weight='600' fill='{INK}'>{escape(title)}</text>",
        f"<text x='16' y='48' {FONT} font-size='12' fill='{MUTED}'>Share of ship-or-hold calls that match the "
        f"truth. Dots are means, lines 95% intervals over comparisons.</text>",
    ]
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        out.append(f"<line x1='{x(t):.1f}' x2='{x(t):.1f}' y1='{top - 6}' y2='{h - 12}' stroke='{GRID}'/>")
        out.append(
            f"<text x='{x(t):.1f}' y='{top - 12}' {FONT} font-size='11' fill='{MUTED}' "
            f"text-anchor='middle'>{int(t * 100)}%</text>"
        )
    for i, d in enumerate(rows):
        y = top + i * row_h + 15
        r, c = d["right"], _color(d["name"], proposed, baseline)
        wt = "600" if d["name"] == proposed else "400"
        out.append(
            f"<text x='{left - 14}' y='{y + 4}' {FONT} font-size='12.5' font-weight='{wt}' fill='{INK}' "
            f"text-anchor='end'>{escape(d['label'])}</text>"
        )
        out.append(
            f"<line x1='{x(r['lo']):.1f}' x2='{x(r['hi']):.1f}' y1='{y}' y2='{y}' stroke='{c}' "
            f"stroke-width='2' stroke-linecap='round'/>"
        )
        out.append(f"<circle cx='{x(r['mean']):.1f}' cy='{y}' r='6' fill='{c}' stroke='white' stroke-width='2'/>")
        out.append(
            f"<text x='{x(r['hi']) + 10:.1f}' y='{y + 4}' {FONT} font-size='12' fill='{INK}'>"
            f"{100 * r['mean']:.1f}%</text>"
        )
    return _svg(w, h, "".join(out), title)


def harm_vs_right(designs: list[dict[str, Any]], proposed: str, baseline: str, title: str) -> str:
    rows = [d for d in designs if d["name"] != "oracle"]
    w, h, left, bottom, top = 760, 380, 70, 60, 64
    xmax = max(d["harmful_per_100"]["mean"] for d in rows) * 1.12 + 1
    px = lambda v: left + (w - left - 40) * v / xmax  # noqa: E731
    py = lambda v: h - bottom - (h - bottom - top) * (v - 0.4) / 0.6  # noqa: E731
    out = [
        f"<text x='16' y='28' {FONT} font-size='15' font-weight='600' fill='{INK}'>{escape(title)}</text>",
        f"<text x='16' y='48' {FONT} font-size='12' fill='{MUTED}'>Upper left is better: more right calls, fewer "
        f"candidates shipped that lose a skill or the overall gain</text>",
    ]
    for v in (0.4, 0.6, 0.8, 1.0):
        out.append(f"<line x1='{left}' x2='{w - 40}' y1='{py(v):.1f}' y2='{py(v):.1f}' stroke='{GRID}'/>")
        out.append(
            f"<text x='{left - 8}' y='{py(v) + 4:.1f}' {FONT} font-size='11' fill='{MUTED}' "
            f"text-anchor='end'>{int(v * 100)}%</text>"
        )
    step = 10 if xmax > 20 else 5
    for t in range(0, int(xmax) + 1, step):
        out.append(
            f"<text x='{px(t):.1f}' y='{h - bottom + 18}' {FONT} font-size='11' fill='{MUTED}' "
            f"text-anchor='middle'>{t}</text>"
        )
    out.append(
        f"<text x='{(left + w) / 2:.0f}' y='{h - 16}' {FONT} font-size='12' fill='{INK}' "
        f"text-anchor='middle'>Harmful candidates shipped per 100 comparisons</text>"
    )
    placed: list[tuple[float, float, float]] = []
    for d in rows:
        placed.append(
            (px(d["harmful_per_100"]["mean"]) - 8, px(d["harmful_per_100"]["mean"]) + 8, py(d["right"]["mean"]) + 4)
        )
    for d in sorted(rows, key=lambda d: d["name"] == proposed):
        cx, cy = px(d["harmful_per_100"]["mean"]), py(d["right"]["mean"])
        out.append(
            f"<circle cx='{cx:.1f}' cy='{cy:.1f}' r='6' fill='{_color(d['name'], proposed, baseline)}' "
            f"stroke='white' stroke-width='2'/>"
        )
    for d in sorted(rows, key=lambda d: -d["right"]["mean"]):
        cx, cy = px(d["harmful_per_100"]["mean"]), py(d["right"]["mean"])
        width = 7.0 * len(d["label"])
        right_side = cx + 14 + width > w - 10
        x0 = cx - 14 - width if right_side else cx + 14
        ly = cy + 4
        while any(x0 < b1 and x0 + width > b0 and abs(ly - by) < 15 for b0, b1, by in placed):
            ly += 15
        placed.append((x0, x0 + width, ly))
        if abs(ly - (cy + 4)) > 1:
            out.append(f"<line x1='{cx + 6:.1f}' y1='{cy:.1f}' x2='{x0 - 2:.1f}' y2='{ly - 4:.1f}' stroke='{GRID}'/>")
        wt = "600" if d["name"] == proposed else "400"
        out.append(
            f"<text x='{x0:.1f}' y='{ly:.1f}' {FONT} font-size='12' font-weight='{wt}' fill='{INK}'>"
            f"{escape(d['label'])}</text>"
        )
    return _svg(w, h, "".join(out), title)


def monitor_bars(monitor: dict[str, Any], title: str) -> str:
    rows = monitor["designs"]
    w, row_h, left, top = 800, 46, 340, 84
    h = top + row_h * len(rows) + 30
    x = lambda v: left + (w - left - 80) * v  # noqa: E731
    out = [
        f"<text x='16' y='28' {FONT} font-size='15' font-weight='600' fill='{INK}'>{escape(title)}</text>",
        f"<text x='16' y='48' {FONT} font-size='12' fill='{MUTED}'>Share of injected skill losses caught. Filled: "
        f"all losses; outlined: losses on skills the judge cannot see.</text>",
    ]
    for t in (0.0, 0.5, 1.0):
        out.append(f"<line x1='{x(t):.1f}' x2='{x(t):.1f}' y1='{top - 6}' y2='{h - 24}' stroke='{GRID}'/>")
        out.append(
            f"<text x='{x(t):.1f}' y='{top - 12}' {FONT} font-size='11' fill='{MUTED}' "
            f"text-anchor='middle'>{int(t * 100)}%</text>"
        )
    for i, m in enumerate(rows):
        y = top + i * row_h + 12
        c = ACCENT if m["name"] == "platform" else OTHER
        all_r = m["detected"] / max(m["regressions"], 1)
        bl = m["blind_detected"] / max(m["blind_regressions"], 1)
        wt = "600" if m["name"] == "platform" else "400"
        out.append(
            f"<text x='{left - 14}' y='{y + 10}' {FONT} font-size='12.5' font-weight='{wt}' fill='{INK}' "
            f"text-anchor='end'>{escape(m['label'])}</text>"
        )
        out.append(f"<rect x='{left}' y='{y}' width='{max(x(all_r) - left, 1):.1f}' height='12' rx='3' fill='{c}'/>")
        out.append(
            f"<rect x='{left}' y='{y + 16}' width='{max(x(bl) - left, 1):.1f}' height='10' rx='3' "
            f"fill='white' stroke='{c}' stroke-width='1.5'/>"
        )
        out.append(
            f"<text x='{x(all_r) + 8:.1f}' y='{y + 10}' {FONT} font-size='12' fill='{INK}'>"
            f"{m['detected']}/{m['regressions']}</text>"
        )
        out.append(
            f"<text x='{x(bl) + 8:.1f}' y='{y + 25}' {FONT} font-size='11' fill='{MUTED}'>"
            f"{m['blind_detected']}/{m['blind_regressions']} blind</text>"
        )
    return _svg(w, h, "".join(out), title)
