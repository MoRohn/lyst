# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Draw the wiki's diagrams (product map and analyst loop) in light and dark, as plain SVG.

    uv run python scripts/wiki_graphics.py        # writes docs/wiki/images/*.svg

Every label comes from docs/wiki/Architecture.md and the README; change the words there first, then here.
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "docs" / "wiki" / "images"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"

THEMES = {
    "light": {
        "bg": "#FFFFFF", "panel": "#F4F8F7", "card": "#FFFFFF", "line": "#D5E2DF", "ink": "#151A21",
        "muted": "#56626C", "brand": "#0B6B64", "brand2": "#12A79B", "brand_soft": "#E3F4F0", "accent": "#B4570B",
        "accent_soft": "#FCEFE3", "engine": "#F0F6F5", "chip": "#0B6B64", "chip_ink": "#FFFFFF", "arrow": "#7A8A90",
        "shadow": "#0B2A27",
    },
    "dark": {
        "bg": "#0D1117", "panel": "#131A20", "card": "#161E25", "line": "#2A3740", "ink": "#E6EDF0",
        "muted": "#9AA8B1", "brand": "#7FD4C2", "brand2": "#12A79B", "brand_soft": "#10302C", "accent": "#F0A35E",
        "accent_soft": "#33230F", "engine": "#111A1F", "chip": "#12A79B", "chip_ink": "#04201D", "arrow": "#6F7F88",
        "shadow": "#000000",
    },
}


def t(x, y, s, size=13, weight=400, fill="ink", anchor="start", c=None, italic=False):
    style = ' font-style="italic"' if italic else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{c[fill]}" '
            f'text-anchor="{anchor}"{style}>{escape(s)}</text>')


def box(x, y, w, h, c, fill="card", stroke="line", r=12, sw=1, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c[fill]}" stroke="{c[stroke]}" '
            f'stroke-width="{sw}"{extra}/>')


def arrow(x1, y1, x2, y2, c, color="arrow", dash=False):
    d = ' stroke-dasharray="5 5"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c[color]}" stroke-width="1.6"{d} '
            f'marker-end="url(#ah-{color})"/>')


def defs(c):
    marks = "".join(
        f'<marker id="ah-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0 0 10 5 0 10z" fill="{c[k]}"/></marker>' for k in ("arrow", "brand", "accent"))
    return (f'<defs>{marks}<filter id="sh" x="-5%" y="-5%" width="110%" height="120%">'
            f'<feDropShadow dx="0" dy="1.5" stdDeviation="2" flood-color="{c["shadow"]}" flood-opacity="0.10"/></filter>'
            f'<linearGradient id="mk" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#12A79B"/>'
            f'<stop offset="1" stop-color="#7FD4C2"/></linearGradient></defs>')


def mark(x, y, s=1.0):
    return (f'<g transform="translate({x} {y}) scale({s})">'
            '<path d="M3.4 31.8 15.2 21.4H28.5Q29.6 21.4 29 22.3L23.6 31Q23 31.8 22 31.8Z" fill="url(#mk)"/>'
            '<path d="M2.8 10.6Q2.8 9.4 3.8 8.7L14.8.7Q16.2-.2 16.2 1.5V19.3Q16.2 20.6 15.2 21.4L3.6 31.3Q2.8 32 2.8 30.9Z" '
            'fill="#0B6B64"/></g>')


def side_card(x, y, w, title, sub, c, tone="brand"):
    soft = "brand_soft" if tone == "brand" else "accent_soft"
    return (box(x, y, w, 54, c, extra=' filter="url(#sh)"')
            + f'<rect x="{x}" y="{y + 12}" width="4" height="30" rx="2" fill="{c[tone]}"/>'
            + f'<rect x="{x + 14}" y="{y + 15}" width="24" height="24" rx="7" fill="{c[soft]}"/>'
            + f'<circle cx="{x + 26}" cy="{y + 27}" r="4.5" fill="{c[tone]}"/>'
            + t(x + 48, y + 24, title, 13.5, 650, c=c) + t(x + 48, y + 42, sub, 11.5, 400, "muted", c=c))


def product_map(c) -> str:
    W, H = 1300, 740
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-label="Lyst product map: how requests become verified answers, artifacts and approved actions" '
         f'font-family="{FONT}">', defs(c), f'<rect width="{W}" height="{H}" fill="{c["bg"]}"/>']
    o.append(mark(40, 30, 1.05))
    o.append(t(84, 52, "Lyst product map", 22, 700, c=c))
    o.append(t(84, 72, "One analyst engine: every request is planned, run on governed data, checked independently and "
               "delivered with its evidence.", 13, 400, "muted", c=c))

    # Column headers
    o.append(t(40, 120, "ASK", 12, 700, "brand", c=c))
    o.append(t(330, 120, "THE LYST ENGINE  ·  one process, FastAPI + workers", 12, 700, "brand", c=c))
    o.append(t(1010, 120, "GET", 12, 700, "brand", c=c))

    left = [("Home composer", "“What should Lyst work on?”"),
            ("Agent bar and voice", "Ask from any page, typed or spoken"),
            ("Get started and Data", "Add data, connect sources"),
            ("Schedules and monitors", "Approved recurring work"),
            ("Events and rules", "Notify, investigate, retry, repair"),
            ("API, SDK, MCP, AI SDK", "Other tools and agents ask too")]
    for i, (a, b) in enumerate(left):
        y = 136 + i * 66
        o.append(side_card(40, y, 250, a, b, c))
        o.append(arrow(292, y + 27, 326, y + 27, c))

    right = [("Verified answer", "Finding, checks, chart, what to do"),
             ("Evidence", "Every query, version, assumption"),
             ("Artifacts that stay current", "Dashboards, PDF, deck, workbook"),
             ("Python with the answer", "A .py script or notebook"),
             ("A person approves", "Anything consequential waits", "accent"),
             ("Webhooks and event stream", "Signed, retried, replayable")]
    for i, item in enumerate(right):
        y = 136 + i * 66
        tone = item[2] if len(item) > 2 else "brand"
        o.append(arrow(958, y + 27, 1004, y + 27, c, color="accent" if tone == "accent" else "arrow"))
        o.append(side_card(1010, y, 250, item[0], item[1], c, tone))

    # Engine panel
    ex, ey, ew, eh = 330, 132, 620, 494
    o.append(box(ex, ey, ew, eh, c, fill="engine", stroke="line", r=18, sw=1.2))
    # Interface band
    o.append(box(ex + 16, ey + 14, ew - 32, 46, c, fill="card", r=10))
    o.append(t(ex + 30, ey + 35, "Interface", 12, 700, "brand", c=c))
    o.append(t(ex + 30, ey + 51, "Streamlit, an HTTP client", 11, 400, "muted", c=c))
    for i, name in enumerate(["Home", "Data", "Brain", "Settings"]):
        px = ex + 210 + i * 94
        o.append(f'<rect x="{px}" y="{ey + 25}" width="84" height="24" rx="12" fill="{c["brand_soft"]}"/>')
        o.append(t(px + 42, ey + 41.5, name, 12.5, 650, "brand", "middle", c=c))
    # Guard band
    gy = ey + 72
    o.append(box(ex + 16, gy, ew - 32, 40, c, fill="accent_soft", stroke="accent", r=10, sw=1))
    o.append(t(ex + 30, gy + 25, "Guard", 13, 700, "accent", c=c))
    o.append(t(ex + 84, gy + 25, "identity · roles · data policy · redaction · audit  —  checked in code on every call",
               12, 400, "ink", c=c))
    # Analyst loop
    ly = gy + 54
    o.append(t(ex + 16, ly + 14, "Analyst loop", 12, 700, "brand", c=c))
    o.append(t(ex + ew - 16, ly + 14, "rules first; a model is optional", 11.5, 400, "muted", "end", c=c))
    phases = ["Understand", "Contextualize", "Plan", "Investigate", "Execute", "Validate", "Deliver", "Learn"]
    cw, ch, gap = 136, 34, 12
    for i, p in enumerate(phases):
        row, col = divmod(i, 4)
        col = col if row == 0 else 3 - col
        px = ex + 16 + col * (cw + gap)
        py = ly + 26 + row * (ch + 22)
        fill = c["chip"] if p == "Validate" else c["card"]
        ink = c["chip_ink"] if p == "Validate" else c["ink"]
        o.append(f'<rect x="{px}" y="{py}" width="{cw}" height="{ch}" rx="9" fill="{fill}" stroke="{c["line"]}"/>')
        o.append(f'<text x="{px + cw / 2}" y="{py + 22}" font-size="12.5" font-weight="650" fill="{ink}" '
                 f'text-anchor="middle">{i + 1}. {p}</text>')
        if i in (0, 1, 2):
            o.append(arrow(px + cw + 1, py + ch / 2, px + cw + gap - 1, py + ch / 2, c, color="brand"))
        if i in (4, 5, 6):
            o.append(arrow(px - 1, py + ch / 2, px - gap + 1, py + ch / 2, c, color="brand"))
    o.append(arrow(ex + 16 + 3 * (cw + gap) + cw / 2, ly + 26 + ch + 1, ex + 16 + 3 * (cw + gap) + cw / 2,
                   ly + 26 + ch + 21, c, color="brand"))
    # Runtime band
    ry = ly + 26 + 2 * ch + 22 + 14
    o.append(box(ex + 16, ry, ew - 32, 46, c, fill="card", r=10))
    o.append(t(ex + 30, ry + 20, "Task runtime and harness", 13, 700, "ink", c=c))
    o.append(t(ex + 30, ry + 37, "hashed contract · leases · checkpoints · resume after a crash · budgets · approvals · "
               "a receipt per run", 11.5, 400, "muted", c=c))
    # Three service boxes
    sy = ry + 60
    svc = [("Data", ["ingest with a look first", "catalog, contracts, lineage", "read-only SQL guard"]),
           ("Semantic", ["versioned metrics", "glossary, fiscal calendar", "source of truth"]),
           ("Knowledge", ["graph of what Lyst knows", "documents with citations", "memory with trust levels"])]
    bw = (ew - 32 - 2 * 12) / 3
    for i, (name, lines) in enumerate(svc):
        bx = ex + 16 + i * (bw + 12)
        o.append(box(bx, sy, bw, 92, c, fill="card", r=10))
        o.append(t(bx + 14, sy + 22, name, 13, 700, "brand", c=c))
        for j, line in enumerate(lines):
            o.append(t(bx + 14, sy + 44 + j * 17, line, 11.5, 400, "ink", c=c))
    # Store
    sty = sy + 106
    o.append(box(ex + 16, sty, ew - 32, 46, c, fill="brand_soft", stroke="brand", r=10))
    o.append(t(ex + 30, sty + 20, "Store", 13, 700, "brand", c=c))
    o.append(t(ex + 30, sty + 37, "an encrypted DuckDB file per workspace, its own derived key, one writer; control database "
               "for tasks", 11.5, 400, "ink", c=c))

    # Model gateway (below engine)
    my = ey + eh + 18
    o.append(box(ex, my, ew, 54, c, fill="card", stroke="line", r=12, extra=' stroke-dasharray="6 5"'))
    o.append(t(ex + 16, my + 22, "Model gateway (optional)", 13, 700, "ink", c=c))
    o.append(t(ex + 196, my + 22, "OpenRouter levels or a local OpenAI-compatible server", 11.5, 400, "muted", c=c))
    o.append(t(ex + 16, my + 40, "Economy · Balanced · Frontier · Open Source.  It improves understanding and wording, "
               "never the numbers.", 11.5, 400, "muted", c=c))
    o.append(arrow(ex + ew / 2, my - 1, ex + ew / 2, ey + eh + 1, c, dash=True))

    # Sources (bottom left)
    o.append(box(40, my, 250, 54, c, fill="card", r=12, extra=' filter="url(#sh)"'))
    o.append(t(56, my + 22, "Your data", 13, 700, "ink", c=c))
    o.append(t(56, my + 40, "Excel, CSV, PDF, PostgreSQL, REST…", 11.5, 400, "muted", c=c))
    o.append(f'<path d="M290 {my + 27} H310 V{sy + 46} H{ex + 14}" fill="none" stroke="{c["arrow"]}" stroke-width="1.6" '
             f'marker-end="url(#ah-arrow)"/>')

    # Footer note
    o.append(box(1010, my, 250, 54, c, fill="brand_soft", stroke="brand", r=12))
    o.append(t(1026, my + 22, "Self-hosted · AGPL-3.0", 13, 700, "brand", c=c))
    o.append(t(1026, my + 40, "Encrypted at rest, audited", 11.5, 400, "ink", c=c))
    o.append("</svg>")
    return "\n".join(o)


def analyst_loop(c) -> str:
    W, H = 1140, 660
    cx, cy, R = 390, 350, 222
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-label="The analyst loop: eight phases from Understand to Learn, with Validate independent of the steps it checks" '
         f'font-family="{FONT}">', defs(c), f'<rect width="{W}" height="{H}" fill="{c["bg"]}"/>']
    o.append(mark(40, 30, 1.05))
    o.append(t(84, 52, "The analyst loop", 22, 700, c=c))
    o.append(t(84, 72, "Each phase is a registered capability with an owning role and a permission. The runtime "
               "checkpoints every step.", 13, 400, "muted", c=c))
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{c["line"]}" stroke-width="18"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{c["brand2"]}" stroke-width="2.5" '
             f'stroke-dasharray="3 9" opacity="0.8"/>')
    phases = [("Understand", "intent by rules; metric names"),
              ("Contextualize", "definitions, memory, period"),
              ("Plan", "a DAG of capabilities"),
              ("Investigate", "drivers, hypotheses"),
              ("Execute", "guarded SQL and Python"),
              ("Validate", "recompute independently"),
              ("Deliver", "answer, evidence, actions"),
              ("Learn", "stored with its evidence")]
    for i, (name, sub) in enumerate(phases):
        a = -math.pi / 2 + i * 2 * math.pi / 8
        px, py = cx + R * math.cos(a), cy + R * math.sin(a)
        hl = name == "Validate"
        w, h = 196, 52
        o.append(f'<rect x="{px - w / 2}" y="{py - h / 2}" width="{w}" height="{h}" rx="14" '
                 f'fill="{c["chip"] if hl else c["card"]}" stroke="{c["brand"] if hl else c["line"]}" filter="url(#sh)"/>')
        o.append(f'<circle cx="{px - w / 2 + 20}" cy="{py}" r="11" fill="{c["chip_ink"] if hl else c["brand_soft"]}"/>')
        o.append(f'<text x="{px - w / 2 + 20}" y="{py + 4.5}" font-size="12" font-weight="700" '
                 f'fill="{c["chip"] if hl else c["brand"]}" text-anchor="middle">{i + 1}</text>')
        o.append(f'<text x="{px - w / 2 + 38}" y="{py - 3}" font-size="13.5" font-weight="700" '
                 f'fill="{c["chip_ink"] if hl else c["ink"]}">{name}</text>')
        o.append(f'<text x="{px - w / 2 + 38}" y="{py + 14}" font-size="11" '
                 f'fill="{c["chip_ink"] if hl else c["muted"]}">{escape(sub)}</text>')
    # centre
    o.append(f'<circle cx="{cx}" cy="{cy}" r="112" fill="{c["brand_soft"]}"/>')
    o.append(t(cx, cy - 22, "Every number", 19, 700, "brand", "middle", c=c))
    o.append(t(cx, cy + 2, "comes from a query", 19, 700, "brand", "middle", c=c))
    o.append(t(cx, cy + 30, "confidence is the validation", 12, 400, "ink", "middle", c=c))
    o.append(t(cx, cy + 46, "outcome, never a model's guess", 12, 400, "ink", "middle", c=c))

    # right column: what Validate checks + depth
    x0 = 740
    o.append(box(x0, 120, 360, 236, c, fill="card", r=14, extra=' filter="url(#sh)"'))
    o.append(t(x0 + 20, 148, "What Validate checks", 15, 700, "ink", c=c))
    checks = ["Period coverage and freshness of the data",
              "Every driver bridge closes to the change (to 1e-6)",
              "The metric recomputed from its parts in Python",
              "  equals the SQL value",
              "High-stakes answers: recomputed from raw rows",
              "Model wording checked against computed numbers",
              "Join fan-out, stale sources, ambiguous terms"]
    yy = 176
    for line in checks:
        if not line.startswith("  "):
            o.append(f'<circle cx="{x0 + 26}" cy="{yy - 4}" r="3.5" fill="{c["brand2"]}"/>')
        o.append(t(x0 + 38, yy, line.strip(), 12.5, 400, "ink", c=c))
        yy += 24
    o.append(box(x0, 372, 360, 196, c, fill="card", r=14, extra=' filter="url(#sh)"'))
    o.append(t(x0 + 20, 400, "Reasoning depth, chosen from the request", 15, 700, "ink", c=c))
    depth = [("Fast", "values, breakdowns, guarded SQL"), ("Analytical", "one-period why, trends, forecasts"),
             ("Deep", "why over a horizon; 7 hypotheses tested"), ("Project", "build or automate; the Studio")]
    for i, (a, b) in enumerate(depth):
        yy = 432 + i * 33
        o.append(f'<rect x="{x0 + 20}" y="{yy - 15}" width="86" height="22" rx="11" fill="{c["brand_soft"]}"/>')
        o.append(t(x0 + 63, yy, a, 12, 700, "brand", "middle", c=c))
        o.append(t(x0 + 118, yy, b, 12.5, 400, "ink", c=c))
    o.append(t(x0, 600, "Source: docs/wiki/Architecture.md › The analyst loop", 11.5, 400, "muted", c=c))
    o.append("</svg>")
    return "\n".join(o)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for theme, c in THEMES.items():
        (OUT / f"product-map-{theme}.svg").write_text(product_map(c) + "\n")
        (OUT / f"analyst-loop-{theme}.svg").write_text(analyst_loop(c) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
