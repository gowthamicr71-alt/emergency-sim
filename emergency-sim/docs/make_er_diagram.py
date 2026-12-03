"""Draws docs/er_diagram.png from the table list below (needs Graphviz: https://graphviz.org).

    python docs/make_er_diagram.py

Crow's-foot notation: || = exactly one, o| = zero or one, o< = zero or many.
PK = primary key (bold), FK = foreign key (italic).
"""
import html
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
ACCENT = "#c4511f"

TABLES = {
    "station": [("station_id", "SERIAL", "PK"), ("name", "VARCHAR(100)", ""),
                ("type", "VARCHAR(10)  hospital|fire|police", ""),
                ("lat", "DOUBLE PRECISION", ""), ("lon", "DOUBLE PRECISION", ""),
                ("node_id", "BIGINT", "")],
    "unit_type": [("type_id", "SERIAL", "PK"), ("name", "VARCHAR(30) UNIQUE", ""),
                  ("avg_speed_factor", "NUMERIC(3,2) > 0", "")],
    "unit": [("unit_id", "SERIAL", "PK"), ("type_id", "INT", "FK"),
             ("home_station_id", "INT", "FK"), ("status", "VARCHAR(10)  idle|en_route|...", ""),
             ("current_node", "BIGINT", "")],
    "incident_type": [("itype_id", "SERIAL", "PK"), ("name", "VARCHAR(30) UNIQUE", ""),
                      ("required_unit_type", "INT", "FK"), ("base_severity", "SMALLINT 1-5", "")],
    "sim_run": [("run_id", "SERIAL", "PK"), ("strategy", "VARCHAR(10)  naive|smart", ""),
                ("started_at", "TIMESTAMP", ""), ("params", "JSONB", "")],
    "incident": [("incident_id", "SERIAL", "PK"), ("itype_id", "INT", "FK"),
                 ("run_id", "INT", "FK"), ("severity", "SMALLINT 1-5", ""),
                 ("lat", "DOUBLE PRECISION", ""), ("lon", "DOUBLE PRECISION", ""),
                 ("node_id", "BIGINT", ""), ("reported_at", "DOUBLE PRECISION (sim s)", ""),
                 ("status", "VARCHAR(10)  waiting|...|closed", "")],
    "dispatch": [("dispatch_id", "SERIAL", "PK"), ("incident_id", "INT", "FK"),
                 ("unit_id", "INT", "FK"), ("run_id", "INT", "FK"),
                 ("assigned_at", "DOUBLE PRECISION", ""), ("arrived_at", "DOUBLE PRECISION", ""),
                 ("completed_at", "DOUBLE PRECISION", ""),
                 ("predicted_eta_s", "DOUBLE PRECISION", ""),
                 ("actual_eta_s", "DOUBLE PRECISION", ""), ("route_km", "NUMERIC(6,2)", "")],
    "traffic_snapshot": [("snap_id", "BIGSERIAL", "PK"), ("run_id", "INT (nullable)", "FK"),
                         ("edge_u", "BIGINT", ""), ("edge_v", "BIGINT", ""),
                         ("sim_time", "DOUBLE PRECISION", ""),
                         ("congestion_factor", "NUMERIC(4,2) >= 1", "")],
}

# (parent, child, label, child FK can be NULL?)
RELATIONS = [
    ("station", "unit", "home to", False),
    ("unit_type", "unit", "is of type", False),
    ("unit_type", "incident_type", "needs", False),
    ("incident_type", "incident", "classifies", False),
    ("sim_run", "incident", "contains", False),
    ("incident", "dispatch", "answered by", False),
    ("unit", "dispatch", "sent in", False),
    ("sim_run", "dispatch", "contains", False),
    ("sim_run", "traffic_snapshot", "records", True),
]


def table_label(name, cols):
    rows = [f'<tr><td bgcolor="{ACCENT}" colspan="2"><font color="white"><b>{name}</b></font></td></tr>']
    for col, typ, key in cols:
        text = f"<b>{col}</b>" if key == "PK" else f"<i>{col}</i>" if key == "FK" else col
        tag = f'<font color="{ACCENT}">{key}</font> ' if key else ""
        rows.append(f'<tr><td align="left" port="{col}">{tag}{text}</td>'
                    f'<td align="left"><font color="#5b6470">{html.escape(typ)}</font></td></tr>')
    return ('<<table border="1" cellborder="0" cellspacing="0" cellpadding="4" color="#8a929c">'
            + "".join(rows) + "</table>>")


def build_dot():
    out = ["digraph ER {", "  graph [rankdir=LR, splines=true, nodesep=0.6, ranksep=1.3, "
           'fontname="DejaVu Sans", bgcolor="white", pad=0.3];',
           '  node [shape=plain, fontname="DejaVu Sans", fontsize=10];',
           '  edge [fontname="DejaVu Sans", fontsize=9, color="#5b6470", fontcolor="#5b6470", '
           "dir=both, arrowsize=0.9];"]
    for name, cols in TABLES.items():
        out.append(f"  {name} [label={table_label(name, cols)}];")
    for parent, child, label, optional in RELATIONS:
        tail = "teeodot" if optional else "teetee"
        out.append(f'  {parent} -> {child} [arrowtail={tail}, arrowhead=crowodot, '
                   f'label="{label}"];')
    out.append('  note_view [shape=note, style=filled, fillcolor="#fdf4e3", color="#b26a00", '
               'fontsize=9, label="VIEW v_open_incidents\\nincident JOIN incident_type\\n'
               'WHERE status <> \'closed\'"];')
    out.append('  note_trig [shape=note, style=filled, fillcolor="#fdf4e3", color="#b26a00", '
               'fontsize=9, label="TRIGGER trg_busy\\nAFTER INSERT ON dispatch\\n'
               '-> unit.status = \'en_route\'"];')
    out.append('  note_view -> incident [style=dashed, dir=none, color="#b26a00"];')
    out.append('  note_trig -> dispatch [style=dashed, dir=none, color="#b26a00"];')
    out.append("}")
    return "\n".join(out)


if __name__ == "__main__":
    dot = build_dot()
    (HERE / "er_diagram.dot").write_text(dot)
    subprocess.run(["dot", "-Tpng", "-Gdpi=150", "-o", str(HERE / "er_diagram.png")],
                   input=dot.encode(), check=True)
    subprocess.run(["dot", "-Tsvg", "-o", str(HERE / "er_diagram.svg")],
                   input=dot.encode(), check=True)
    print("wrote er_diagram.png and er_diagram.svg")
