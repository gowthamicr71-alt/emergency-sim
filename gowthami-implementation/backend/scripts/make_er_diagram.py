# backend/scripts/make_er_diagram.py   (owner: Gowthami)
"""Draw the ER diagram from the ORM metadata, so the picture always matches the code.

    python scripts/make_er_diagram.py     (from backend/)

Writes ../docs/er_diagram.svg. Primary keys are marked PK, foreign keys FK. Each foreign key
is drawn as a line from the referencing table to the referenced one.
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.db.models import Base  # noqa: E402

OUT = BACKEND.parent / "docs" / "er_diagram.svg"
BOX_W = 250
ROW_H = 16
HEAD_H = 26
COLS = 4
GAP_X = 60
GAP_Y = 60
MARGIN = 30

# Fixed positions (column, row) so related tables sit near each other.
LAYOUT = {
    "app_user": (0, 0), "station": (1, 0), "unit_type": (2, 0), "incident_type": (3, 0),
    "unit": (1, 1), "sim_run": (0, 1), "incident": (3, 1), "dispatch": (2, 2),
    "request_log": (0, 2),
}


def _box_height(table) -> int:
    return HEAD_H + ROW_H * len(table.columns) + 8


def _positions(tables):
    pos, heights = {}, {}
    row_heights = {}
    for t in tables:
        c, r = LAYOUT.get(t.name, (0, 3))
        heights[t.name] = _box_height(t)
        row_heights[r] = max(row_heights.get(r, 0), heights[t.name])
    row_top = {}
    y = MARGIN
    for r in sorted(row_heights):
        row_top[r] = y
        y += row_heights[r] + GAP_Y
    for t in tables:
        c, r = LAYOUT.get(t.name, (0, 3))
        x = MARGIN + c * (BOX_W + GAP_X)
        pos[t.name] = (x, row_top[r])
    width = MARGIN * 2 + COLS * BOX_W + (COLS - 1) * GAP_X
    height = y + MARGIN
    return pos, heights, width, height


def _center(pos, heights, name):
    x, y = pos[name]
    return x + BOX_W / 2, y + heights[name] / 2


def build_svg() -> str:
    tables = sorted(Base.metadata.sorted_tables, key=lambda t: t.name)
    pos, heights, width, height = _positions(tables)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="Arial, sans-serif" font-size="12">',
           '<desc>Generated from app/db/models.py by scripts/make_er_diagram.py. Synthetic-data project.</desc>']
    # Relationship lines first, so boxes sit on top of them.
    for t in tables:
        for col in t.columns:
            for fk in col.foreign_keys:
                target = fk.column.table.name
                if target not in pos or t.name not in pos:
                    continue
                x1, y1 = _center(pos, heights, t.name)
                x2, y2 = _center(pos, heights, target)
                out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                           f'stroke="#888" stroke-width="1.2"/>')
    for t in tables:
        x, y = pos[t.name]
        h = heights[t.name]
        out.append(f'<rect x="{x}" y="{y}" width="{BOX_W}" height="{h}" rx="4" fill="#ffffff" stroke="#2f5f9e" stroke-width="1.5"/>')
        out.append(f'<rect x="{x}" y="{y}" width="{BOX_W}" height="{HEAD_H}" rx="4" fill="#2f5f9e"/>')
        out.append(f'<text x="{x + 10}" y="{y + 17}" fill="#ffffff" font-weight="bold">{t.name}</text>')
        for i, col in enumerate(t.columns):
            tag = ""
            if col.primary_key:
                tag = "PK"
            elif col.foreign_keys:
                tag = "FK"
            cy = y + HEAD_H + 13 + i * ROW_H
            out.append(f'<text x="{x + 10}" y="{cy}" fill="#222">{col.name}</text>')
            out.append(f'<text x="{x + BOX_W - 10}" y="{cy}" text-anchor="end" fill="#2f5f9e" font-weight="bold">{tag}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build_svg(), encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
