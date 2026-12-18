"""Generate docs/diagrams/*.drawio and *.svg from one definition per diagram.

    python scripts/make_diagrams.py        (standard library only)

The .drawio files open in diagrams.net (draw.io) for editing; the .svg files render in
any browser and on GitHub. PNGs are NOT produced here: export them from draw.io
(File > Export as > PNG) if the report needs them.
"""
from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "docs" / "diagrams"
LINE_H = 16


# ------------------------------------------------------------------ shapes
def box(id, x, y, w, h, title, lines=(), kind="rect", fill="#ffffff"):
    return dict(id=id, x=x, y=y, w=w, h=h, title=title, lines=list(lines), kind=kind, fill=fill)


def edge(src, dst, kind="assoc", label="", offset=0):
    """offset shifts the line sideways (px) so two edges between the same shapes don't overlap."""
    return dict(src=src, dst=dst, kind=kind, label=label, offset=offset)


# ------------------------------------------------------------------ diagram definitions
def use_case():
    sys_ = box("system", 200, 20, 460, 560, "Emergency Dispatch Simulator (Macario's scope)",
               kind="boundary", fill="#f7f9fc")
    actors = [box("dispatcher", 40, 160, 80, 110, "Dispatcher /\nDemo operator", kind="actor"),
              box("analyst", 740, 330, 80, 110, "Analyst /\nExaminer", kind="actor")]
    names = ["Start / pause simulation", "Change speed", "Choose dispatch strategy",
             "Report incident on map", "Add road jam", "Watch live map\n(units, routes, signals)",
             "View live KPIs", "Compare strategy results", "View hotspots (GeoJSON)"]
    cases = [box(f"uc{i}", 290, 60 + i * 56, 280, 44, n, kind="ellipse", fill="#eef4fd")
             for i, n in enumerate(names)]
    edges = [edge("dispatcher", f"uc{i}", "line") for i in range(7)]
    edges += [edge("analyst", f"uc{i}", "line") for i in (5, 6, 7, 8)]
    return "use_case", 860, 600, [sys_, *actors, *cases], edges


def class_diagram():
    shapes = [
        box("vehicle", 300, 20, 260, 190, "«abstract» Vehicle", [
            "unit_id, home_node, current_node", "path, path_index, incident_id",
            "- _status", "+ unit_type {abstract}", "+ speed_factor {abstract}",
            "+ assign(incident_id, path)", "+ arrive() / start_return(path)",
            "+ finish_return() / is_free()"]),
        box("amb", 120, 270, 170, 60, "Ambulance", ["speed_factor = 0.75"]),
        box("fire", 345, 270, 170, 60, "FireEngine", ["speed_factor = 0.80"]),
        box("police", 570, 270, 170, 60, "PoliceCar", ["speed_factor = 0.70"]),
        box("incident", 20, 20, 230, 130, "«dataclass» Incident", [
            "incident_id, type_name", "required_unit_type, severity 1-5",
            "node_id, lat, lon, status", "reported_at, assigned_at, arrived_at"]),
        box("station", 610, 20, 220, 100, "«dataclass» Station", [
            "station_id, name, type", "lat, lon, node_id", "+ unit_type"]),
        box("traffic", 20, 390, 300, 190, "TrafficModel", [
            "factor: dict[edge, float]", "jams, signals: dict[node, Signal]",
            "+ congestion(u, v, t) >= 1", "+ update(t) -> changed edges",
            "+ add_jam(u, v, factor, minutes, t)", "+ signal_penalty(node, t)",
            "+ preempt(nodes)", "+ congested_edges(min_factor)"]),
        box("signal", 20, 640, 300, 110, "Signal (Moore FSM)", [
            "state: RED | GREEN | AMBER", "elapsed, override",
            "+ step(dt)", "+ set_override(on)"]),
        box("engine", 380, 390, 260, 190, "FakeEngine (dev stand-in)", [
            "sim_time, trip_log", "strategy, speed, paused",
            "+ tick(dt) / run(on_tick)", "+ drain() / snapshot()",
            "+ pause() / resume() / set_speed()", "+ add_incident(lat, lon, ...)",
            "+ add_jam(lat, lon, ...)"]),
        box("proto", 700, 390, 200, 110, "«protocol» EngineProtocol", [
            "the contract both", "Ryan's Engine and", "FakeEngine satisfy"]),
        box("graph", 380, 640, 260, 110, "SyntheticRoadGraph", [
            "pos, adj[u][v] = (length_m, base_s)", "+ weight(u, v, t, factor)",
            "+ nearest_node(lat, lon)"]),
        box("api", 700, 560, 200, 190, "FastAPI app (main.py)", [
            "SimState: engine + loop task", "ConnectionManager: websockets",
            "GET /units /incidents /kpis", "GET /results /hotspots",
            "POST /control /incidents /jams", "WS /ws"]),
    ]
    edges = [edge("amb", "vehicle", "inherit"), edge("fire", "vehicle", "inherit"),
             edge("police", "vehicle", "inherit"),
             edge("traffic", "signal", "compose", "1..*"),
             edge("engine", "traffic", "compose", "1"), edge("engine", "graph", "compose", "1"),
             edge("engine", "vehicle", "assoc", "*"), edge("engine", "incident", "assoc", "*"),
             edge("engine", "station", "assoc", "*"),
             edge("engine", "proto", "realize"), edge("api", "proto", "dashed", "uses")]
    return "class_diagram", 920, 770, shapes, edges


def signal_fsm():
    shapes = [
        box("start", 60, 150, 24, 24, "", kind="initial"),
        box("red", 150, 120, 150, 80, "RED", ["show red", "30 s"], kind="state", fill="#fde3e3"),
        box("green", 450, 120, 150, 80, "GREEN", ["show green", "30 s"], kind="state",
            fill="#e1f5e5"),
        box("amber", 300, 330, 150, 80, "AMBER", ["show amber", "5 s"], kind="state",
            fill="#fff1d1"),
        box("held", 650, 300, 190, 90, "GREEN (held)", ["override = true", "timer stays at 0"],
            kind="state", fill="#d4efd9"),
        box("note", 20, 450, 850, 70, "Moore machine: the light depends only on the state. "
            "Offsets (seeded) start junctions at different points of the 65 s cycle.",
            ["preempt(nodes) is sent every tick by the green corridor (signals within ~300 m "
             "ahead of en-route units); released signals resume from the start of GREEN."],
            kind="note", fill="#f6f6f6"),
    ]
    edges = [edge("start", "red", "assoc"),
             edge("red", "green", "assoc", "after 30 s"),
             edge("green", "amber", "assoc", "after 30 s"),
             edge("amber", "red", "assoc", "after 5 s"),
             edge("green", "held", "assoc", "override on (from any state)", offset=-14),
             edge("held", "green", "dashed", "override off", offset=-14)]
    return "signal_fsm", 880, 540, shapes, edges


# ------------------------------------------------------------------ geometry helpers
def centre(s):
    return s["x"] + s["w"] / 2, s["y"] + s["h"] / 2


def clip(s, tx, ty):
    """Point where the line from the shape centre towards (tx, ty) leaves the shape."""
    cx, cy = centre(s)
    dx, dy = tx - cx, ty - cy
    if dx == dy == 0:
        return cx, cy
    if s["kind"] in ("ellipse", "initial"):
        a, b = s["w"] / 2, s["h"] / 2
        k = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
    else:
        k = min(s["w"] / 2 / abs(dx) if dx else math.inf, s["h"] / 2 / abs(dy) if dy else math.inf)
    return cx + dx * k, cy + dy * k


# ------------------------------------------------------------------ SVG
def svg(name, width, height, shapes, edges):
    by_id = {s["id"]: s for s in shapes}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
           f'width="{width}" height="{height}" font-family="Segoe UI, Arial, sans-serif" '
           'font-size="12">',
           '<defs>'
           '<marker id="open" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" '
           'markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10" fill="none" '
           'stroke="#333"/></marker>'
           '<marker id="tri" viewBox="0 0 12 12" refX="12" refY="6" markerWidth="12" '
           'markerHeight="12" orient="auto"><path d="M0,0 L12,6 L0,12 Z" fill="#fff" '
           'stroke="#333"/></marker>'
           '<marker id="dia" viewBox="0 0 16 10" refX="0" refY="5" markerWidth="16" '
           'markerHeight="10" orient="auto"><path d="M0,5 L8,0 L16,5 L8,10 Z" fill="#333"/>'
           '</marker></defs>',
           f'<rect width="{width}" height="{height}" fill="#ffffff"/>']
    for s in shapes:
        x, y, w, h = s["x"], s["y"], s["w"], s["h"]
        k = s["kind"]
        if k == "boundary":
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{s["fill"]}" '
                       'stroke="#555" stroke-dasharray="6 4"/>')
            out.append(f'<text x="{x + 10}" y="{y + 20}" font-weight="bold">{escape(s["title"])}</text>')
            continue
        if k == "actor":
            cx = x + w / 2
            out.append(f'<g stroke="#333" fill="none" stroke-width="1.5">'
                       f'<circle cx="{cx}" cy="{y + 12}" r="11"/>'
                       f'<line x1="{cx}" y1="{y + 23}" x2="{cx}" y2="{y + 58}"/>'
                       f'<line x1="{cx - 20}" y1="{y + 35}" x2="{cx + 20}" y2="{y + 35}"/>'
                       f'<line x1="{cx}" y1="{y + 58}" x2="{cx - 16}" y2="{y + 80}"/>'
                       f'<line x1="{cx}" y1="{y + 58}" x2="{cx + 16}" y2="{y + 80}"/></g>')
            for i, t in enumerate(s["title"].split("\n")):
                out.append(f'<text x="{cx}" y="{y + 96 + i * 14}" text-anchor="middle">{escape(t)}</text>')
            continue
        if k == "initial":
            out.append(f'<circle cx="{x + w / 2}" cy="{y + h / 2}" r="{w / 2}" fill="#333"/>')
            continue
        if k == "ellipse":
            out.append(f'<ellipse cx="{x + w / 2}" cy="{y + h / 2}" rx="{w / 2}" ry="{h / 2}" '
                       f'fill="{s["fill"]}" stroke="#2f5f9e"/>')
            parts = s["title"].split("\n")
            for i, t in enumerate(parts):
                ty = y + h / 2 + 4 + (i - (len(parts) - 1) / 2) * 14
                out.append(f'<text x="{x + w / 2}" y="{ty}" text-anchor="middle">{escape(t)}</text>')
            continue
        rx = 14 if k == "state" else 0
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{s["fill"]}" '
                   'stroke="#333"/>')
        if k == "note":
            out.append(f'<text x="{x + 10}" y="{y + 22}">{escape(s["title"])}</text>')
            for i, t in enumerate(s["lines"]):
                out.append(f'<text x="{x + 10}" y="{y + 42 + i * LINE_H}">{escape(t)}</text>')
            continue
        if k == "state":
            out.append(f'<text x="{x + w / 2}" y="{y + 24}" text-anchor="middle" '
                       f'font-weight="bold">{escape(s["title"])}</text>')
            out.append(f'<line x1="{x}" y1="{y + 32}" x2="{x + w}" y2="{y + 32}" stroke="#333"/>')
            for i, t in enumerate(s["lines"]):
                out.append(f'<text x="{x + w / 2}" y="{y + 50 + i * LINE_H}" '
                           f'text-anchor="middle">{escape(t)}</text>')
            continue
        # class box
        out.append(f'<text x="{x + w / 2}" y="{y + 18}" text-anchor="middle" '
                   f'font-weight="bold">{escape(s["title"])}</text>')
        out.append(f'<line x1="{x}" y1="{y + 26}" x2="{x + w}" y2="{y + 26}" stroke="#333"/>')
        for i, t in enumerate(s["lines"]):
            out.append(f'<text x="{x + 8}" y="{y + 42 + i * LINE_H}">{escape(t)}</text>')
    for e in edges:
        a, b = by_id[e["src"]], by_id[e["dst"]]
        (ax, ay), (bx, by) = centre(a), centre(b)
        x1, y1 = clip(a, bx, by)
        x2, y2 = clip(b, ax, ay)
        if e["offset"]:
            ln = math.hypot(x2 - x1, y2 - y1) or 1
            nx, ny = -(y2 - y1) / ln * e["offset"], (x2 - x1) / ln * e["offset"]
            x1, y1, x2, y2 = x1 + nx, y1 + ny, x2 + nx, y2 + ny
        style = 'stroke="#333" stroke-width="1.3" fill="none"'
        if e["kind"] in ("dashed", "realize"):
            style += ' stroke-dasharray="6 4"'
        if e["kind"] in ("assoc", "dashed"):
            style += ' marker-end="url(#open)"'
        elif e["kind"] in ("inherit", "realize"):
            style += ' marker-end="url(#tri)"'
        elif e["kind"] == "compose":
            style += ' marker-start="url(#dia)"'
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" {style}/>')
        if e["label"]:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            out.append(f'<text x="{mx + 6:.1f}" y="{my - 6:.1f}" fill="#444" font-size="11" '
                       f'paint-order="stroke" stroke="#fff" stroke-width="3">{escape(e["label"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


# ------------------------------------------------------------------ draw.io
def drawio(name, width, height, shapes, edges):
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for s in shapes:
        k = s["kind"]
        value = s["title"].replace("\n", "<br>")
        if s["lines"]:
            sep = "<hr>" if k in ("rect", "state") else "<br>"
            value = (f"<b>{value}</b>{sep}" + "<br>".join(escape(t) for t in s["lines"]))
        style = {
            "boundary": "rounded=0;whiteSpace=wrap;html=1;dashed=1;verticalAlign=top;align=left;"
                        "spacingLeft=8;fontStyle=1;",
            "actor": "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;",
            "ellipse": "ellipse;whiteSpace=wrap;html=1;strokeColor=#2f5f9e;",
            "initial": "ellipse;html=1;fillColor=#333333;strokeColor=none;",
            "state": "rounded=1;arcSize=20;whiteSpace=wrap;html=1;",
            "note": "shape=note;whiteSpace=wrap;html=1;align=left;spacingLeft=8;",
            "rect": "rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=6;",
        }[k] + f"fillColor={s['fill']};"
        if k == "initial":
            style = style.replace(f"fillColor={s['fill']};", "")
        cells.append(f'<mxCell id="{s["id"]}" value="{escape(value, {chr(34): "&quot;"})}" '
                     f'style="{style}" vertex="1" parent="1"><mxGeometry x="{s["x"]}" '
                     f'y="{s["y"]}" width="{s["w"]}" height="{s["h"]}" as="geometry"/></mxCell>')
    for i, e in enumerate(edges):
        style = "html=1;rounded=0;endArrow=open;"
        if e["kind"] == "line":
            style = "html=1;rounded=0;endArrow=none;"
        elif e["kind"] == "inherit":
            style = "html=1;rounded=0;endArrow=block;endFill=0;"
        elif e["kind"] == "realize":
            style = "html=1;rounded=0;endArrow=block;endFill=0;dashed=1;"
        elif e["kind"] == "compose":
            style = "html=1;rounded=0;startArrow=diamondThin;startFill=1;endArrow=none;"
        elif e["kind"] == "dashed":
            style = "html=1;rounded=0;endArrow=open;dashed=1;"
        cells.append(f'<mxCell id="e{i}" value="{escape(e["label"])}" style="{style}" edge="1" '
                     f'parent="1" source="{e["src"]}" target="{e["dst"]}">'
                     '<mxGeometry relative="1" as="geometry"/></mxCell>')
    return ('<mxfile host="make_diagrams.py">'
            f'<diagram id="{name}" name="{name}">'
            f'<mxGraphModel dx="{width}" dy="{height}" grid="1" gridSize="10" guides="1" '
            f'page="1" pageWidth="{width}" pageHeight="{height}"><root>'
            + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for make in (use_case, class_diagram, signal_fsm):
        name, w, h, shapes, edges = make()
        (OUT / f"{name}.svg").write_text(svg(name, w, h, shapes, edges), encoding="utf-8")
        (OUT / f"{name}.drawio").write_text(drawio(name, w, h, shapes, edges), encoding="utf-8")
        print("wrote", name + ".svg", name + ".drawio")


if __name__ == "__main__":
    main()
