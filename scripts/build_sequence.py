"""Render simple sequence diagrams (images/src/*.seq) to SVG.

Format, one item per line:
  colwidth N          optional column width in px (default 640)
  participant ID = Label
  A -> B: text        solid arrow (request)
  A --> B: text       dashed arrow (reply / event)
  note ID: text       highlighted box on that lifeline
Style follows images/src/_style.txt (bright strokes on a dark background).
"""
import re
from pathlib import Path
from xml.sax.saxutils import escape

FG, STROKE, BOX, NOTE_FILL, NOTE_STROKE = "#e2e8f0", "#cbd5e1", "#1e293b", "#312e81", "#a5b4fc"
FONT = "Cantarell, Helvetica, Arial, sans-serif"
COL_W, ROW_H, TOP, CH = 640, 58, 76, 11.6  # CH: approx px per character at 22px


def parse(text):
    parts, items, opts = {}, [], {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if m := re.match(r"colwidth (\d+)", line):
            opts["colwidth"] = int(m[1])
        elif m := re.match(r"participant (\w+)\s*=\s*(.+)", line):
            parts[m[1]] = m[2]
        elif m := re.match(r"note (\w+):\s*(.+)", line):
            items.append(("note", m[1], m[2]))
        elif m := re.match(r"(\w+)\s*(-->|->)\s*(\w+):\s*(.+)", line):
            items.append(("msg", m[1], m[3], m[4], m[2] == "-->"))
        else:
            raise ValueError(f"cannot parse: {line}")
    return parts, items, opts


def render(text):
    parts, items, opts = parse(text)
    cw = opts.get("colwidth", COL_W)
    ids = list(parts)
    x = {p: 60 + cw // 2 + i * cw for i, p in enumerate(ids)}
    width = 60 + cw * len(ids)
    height = TOP + ROW_H * len(items) + 30
    lo, hi = [60], [width]
    o = [None,
         f'<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
         f'<path d="M0,0 L10,4 L0,8 z" fill="{STROKE}"/></marker></defs>']
    for p in ids:
        w = len(parts[p]) * 12.5 + 44
        lo.append(x[p] - w / 2); hi.append(x[p] + w / 2)
        o.append(f'<line x1="{x[p]}" y1="52" x2="{x[p]}" y2="{height - 10}" stroke="{STROKE}" '
                 f'stroke-width="1.5" stroke-dasharray="2 6"/>')
        o.append(f'<rect x="{x[p] - w / 2}" y="6" width="{w}" height="46" rx="10" fill="{BOX}" '
                 f'stroke="{STROKE}" stroke-width="1.6"/>')
        o.append(f'<text x="{x[p]}" y="36" text-anchor="middle" fill="{FG}">{escape(parts[p])}</text>')
    for i, it in enumerate(items):
        y = TOP + ROW_H * i + ROW_H // 2
        if it[0] == "note":
            w = len(it[2]) * CH + 30
            lo.append(x[it[1]] - w / 2); hi.append(x[it[1]] + w / 2)
            o.append(f'<rect x="{x[it[1]] - w / 2}" y="{y - 24}" width="{w}" height="46" rx="10" '
                     f'fill="{NOTE_FILL}" stroke="{NOTE_STROKE}" stroke-width="2.4"/>')
            o.append(f'<text x="{x[it[1]]}" y="{y + 8}" text-anchor="middle" fill="{FG}">{escape(it[2])}</text>')
        else:
            _, a, b, label, dashed = it
            d = ' stroke-dasharray="8 5"' if dashed else ""
            o.append(f'<line x1="{x[a]}" y1="{y + 8}" x2="{x[b]}" y2="{y + 8}" stroke="{STROKE}" '
                     f'stroke-width="2"{d} marker-end="url(#a)"/>')
            o.append(f'<text x="{(x[a] + x[b]) / 2}" y="{y - 8}" text-anchor="middle" fill="{FG}">{escape(label)}</text>')
    x0, x1 = min(lo) - 12, max(hi) + 12
    o[0] = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} 0 {x1 - x0} {height}" '
            f'font-family="{FONT}" font-size="22">')
    o.append("</svg>")
    return "\n".join(o)


def build(src: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.glob("*.seq")):
        (out / f"{f.stem}.svg").write_text(render(f.read_text()))
        print(f"rendered {f.name}")
