"""Generate the Entity Relationship Diagram from database/schema.sql.

File:   database/generate_erd.py

Usage (from the project root, the folder containing index.html):

    python database/generate_erd.py

Output (written next to the schema):

    database/erd.png    raster image for Word / reports / slides (high resolution)
    database/erd.svg    vector image, stays sharp at any zoom
    database/erd.pdf    vector image for printing

How it works:
    The script loads schema.sql into a temporary in-memory SQLite database and
    asks SQLite itself (PRAGMA table_info / foreign_key_list / index_list) what
    the tables, keys and relationships are. The diagram therefore always matches
    the real schema; nothing is typed in by hand except the box positions.

    If you add a table or relationship later, the script stops with a clear
    message telling you to give it a position in LAYOUT below.

Requires matplotlib (a documentation tool only; the application does not need it).
"""

import argparse
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")                       # draw to files, no window needed
import matplotlib.pyplot as plt             # noqa: E402
from matplotlib.patches import Ellipse, Rectangle   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = ROOT / "database" / "schema.sql"

# ---------------------------------------------------------------- geometry ---
UNIT_INCHES = 0.5          # one drawing unit = half an inch on the page
BOX_W = 6.4
ROW_H = 0.30
HEAD_H = 0.62
BOX_PAD = 0.10
CANVAS_W, CANVAS_H = 36.0, 20.9

# Top-left corner (x, y) of each table box; y grows downward.
#   left column:   doctors, auth_tokens
#   middle:        patients
#   above patient: encounters, medical_history, medications, allergies
#   below patient: vital_signs, immunizations, lab_results
LAYOUT = {
    "doctors":         (0.4, 8.6),
    "auth_tokens":     (0.4, 16.6),
    "patients":        (18.0, 8.6),
    "encounters":      (7.2, 2.0),
    "medical_history": (14.4, 2.0),
    "medications":     (21.6, 2.0),
    "allergies":       (28.8, 2.0),
    "vital_signs":     (10.8, 16.6),
    "immunizations":   (18.0, 16.6),
    "lab_results":     (25.2, 16.6),
}
TOP_ROW = ["encounters", "medical_history", "medications", "allergies"]
BOTTOM_ROW = ["vital_signs", "immunizations", "lab_results"]

HEADER_COLOURS = {"doctors": "#2F5D8C", "auth_tokens": "#2F5D8C", "patients": "#2E7D5B"}
DEFAULT_HEADER = "#5B4B8A"                # clinical record tables
PK_FILL, FK_FILL = "#FFF3C4", "#E3EEFA"
LINE = "#33363B"


# ------------------------------------------------------- read the real schema ---
def load_model():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    tables, relationships = {}, []

    for name in names:
        fk_columns = set()
        # PRAGMA foreign_key_list columns: id, seq, table, from, to, on_update, on_delete, match
        for _, _, parent, from_col, _, _, on_delete, _ in conn.execute(
                f"PRAGMA foreign_key_list({name})"):
            fk_columns.add(from_col)
            relationships.append({"parent": parent, "child": name, "on_delete": on_delete})

        unique_columns = set()
        # PRAGMA index_list columns: seq, name, unique, origin, partial; origin 'u' = UNIQUE constraint
        for _, index_name, is_unique, origin, _ in conn.execute(f"PRAGMA index_list({name})"):
            if is_unique and origin == "u":
                unique_columns.update(r[2] for r in conn.execute(f"PRAGMA index_info({index_name})"))

        columns = []
        for _, col, col_type, not_null, _, pk in conn.execute(f"PRAGMA table_info({name})"):
            columns.append({"name": col, "type": col_type or "", "nullable": not not_null and not pk,
                            "pk": bool(pk), "fk": col in fk_columns, "uk": col in unique_columns})
        tables[name] = columns

    conn.close()
    return tables, relationships


def box_height(column_count):
    return HEAD_H + column_count * ROW_H + BOX_PAD


# ------------------------------------------------------------ drawing helpers ---
def draw_table(ax, name, columns):
    x, y = LAYOUT[name]
    height = box_height(len(columns))
    colour = HEADER_COLOURS.get(name, DEFAULT_HEADER)

    ax.add_patch(Rectangle((x, y), BOX_W, height, facecolor="white", edgecolor=colour,
                           linewidth=1.8, zorder=2))
    ax.add_patch(Rectangle((x, y), BOX_W, HEAD_H, facecolor=colour, edgecolor=colour, zorder=3))
    ax.text(x + BOX_W / 2, y + HEAD_H / 2, name, color="white", ha="center", va="center",
            fontsize=11, fontweight="bold", zorder=4)

    for i, col in enumerate(columns):
        row_y = y + HEAD_H + i * ROW_H
        fill = PK_FILL if col["pk"] else FK_FILL if col["fk"] else None
        if fill:
            ax.add_patch(Rectangle((x + 0.04, row_y), BOX_W - 0.08, ROW_H, facecolor=fill,
                                   edgecolor="none", zorder=3))
        tag = ",".join(t for t, on in (("PK", col["pk"]), ("FK", col["fk"]), ("UK", col["uk"])) if on)
        mid = row_y + ROW_H / 2
        ax.text(x + 0.15, mid, tag, fontsize=6.5, family="DejaVu Sans Mono", color="#4A4F57",
                fontweight="bold", va="center", zorder=4)
        ax.text(x + 1.15, mid, col["name"] + ("?" if col["nullable"] else ""), fontsize=7.8,
                fontweight="bold" if col["pk"] else "normal", color="#1B1D21", va="center", zorder=4)
        ax.text(x + BOX_W - 0.15, mid, col["type"], fontsize=6.8, color="#6A6F78",
                ha="right", va="center", zorder=4)
    return x, y, BOX_W, height


def segment(ax, p, q, lw=1.5):
    ax.plot([p[0], q[0]], [p[1], q[1]], color=LINE, linewidth=lw, solid_capstyle="butt", zorder=1)


def draw_one(ax, point, direction):
    """'Exactly one' end: two short bars across the line."""
    px, py = point
    dx, dy = direction
    nx, ny = -dy, dx
    for dist in (0.28, 0.46):
        cx, cy = px + dx * dist, py + dy * dist
        segment(ax, (cx - nx * 0.2, cy - ny * 0.2), (cx + nx * 0.2, cy + ny * 0.2), lw=1.6)


def draw_zero_or_many(ax, point, direction):
    """'Zero or many' end: crow's foot plus an open circle."""
    px, py = point
    dx, dy = direction
    nx, ny = -dy, dx
    apex = (px + dx * 0.55, py + dy * 0.55)
    segment(ax, apex, (px + nx * 0.25, py + ny * 0.25), lw=1.6)
    segment(ax, apex, (px - nx * 0.25, py - ny * 0.25), lw=1.6)
    segment(ax, apex, (px, py), lw=1.6)
    cx, cy = px + dx * 0.82, py + dy * 0.82
    ax.add_patch(Ellipse((cx, cy), 0.26, 0.26, facecolor="white", edgecolor=LINE,
                         linewidth=1.5, zorder=5))


def label(ax, x, y, text, **kw):
    ax.text(x, y, text, fontsize=8.5, style="italic", color="#4A4F57", ha="center",
            va="center", zorder=6, bbox=dict(boxstyle="round,pad=0.15", facecolor="white",
                                             edgecolor="none"), **kw)


def draw_relationships(ax, relationships, boxes):
    patients = boxes["patients"]
    patient_cx = patients[0] + patients[2] / 2
    top_bus_y = (max(boxes[t][1] + boxes[t][3] for t in TOP_ROW) + patients[1]) / 2
    bottom_bus_y = patients[1] + patients[3] + 1.25

    # Children of patients share one horizontal "bus" line above or below the patient box.
    for row, bus_y, parent_edge_y, outward in (
            (TOP_ROW, top_bus_y, patients[1], -1),
            (BOTTOM_ROW, bottom_bus_y, patients[1] + patients[3], +1)):
        centres = [boxes[t][0] + boxes[t][2] / 2 for t in row]
        segment(ax, (patient_cx, parent_edge_y), (patient_cx, bus_y))
        segment(ax, (min(centres + [patient_cx]), bus_y), (max(centres + [patient_cx]), bus_y))
        draw_one(ax, (patient_cx, parent_edge_y), (0, outward))
        for t, cx in zip(row, centres):
            x, y, w, h = boxes[t]
            child_edge_y = y + h if outward < 0 else y
            segment(ax, (cx, bus_y), (cx, child_edge_y))
            draw_zero_or_many(ax, (cx, child_edge_y), (0, -outward))
        label(ax, patient_cx + 1.6, bus_y, "has")

    # doctors 1 --- 0..N patients (straight horizontal line)
    d, p = boxes["doctors"], patients
    y_line = p[1] + 1.4
    segment(ax, (d[0] + d[2], y_line), (p[0], y_line))
    draw_one(ax, (d[0] + d[2], y_line), (1, 0))
    draw_zero_or_many(ax, (p[0], y_line), (-1, 0))
    label(ax, (d[0] + d[2] + p[0]) / 2, y_line, "owns")

    # doctors 1 --- 0..N auth_tokens (straight vertical line)
    a = boxes["auth_tokens"]
    x_line = d[0] + d[2] / 2
    segment(ax, (x_line, d[1] + d[3]), (x_line, a[1]))
    draw_one(ax, (x_line, d[1] + d[3]), (0, 1))
    draw_zero_or_many(ax, (x_line, a[1]), (0, -1))
    label(ax, x_line, (d[1] + d[3] + a[1]) / 2, "receives")


def draw_legend(ax, relationships):
    x, y, w = 25.4, 8.6, 10.2
    # zorder 0.5: below the symbols and text (zorder 1+), otherwise the legend
    # background would hide the sample lines drawn inside it.
    ax.add_patch(Rectangle((x, y), w, 6.3, facecolor="#F7F8FA", edgecolor="#9AA0A9",
                           linewidth=1.0, zorder=0.5))
    ax.text(x + 0.3, y + 0.45, "Legend", fontsize=10, fontweight="bold", va="center", zorder=4)

    # key rows
    for i, (fill, tag, text) in enumerate((
            (PK_FILL, "PK", "primary key (generated by SQLite)"),
            (FK_FILL, "FK", "foreign key (links to the parent table)"),
            (None, "UK", "part of a UNIQUE constraint"),
            (None, "name?", "optional column (NULL allowed)"))):
        ry = y + 0.95 + i * 0.42
        if fill:
            ax.add_patch(Rectangle((x + 0.3, ry - 0.17), 1.5, 0.34, facecolor=fill,
                                   edgecolor="#B8BDC6", linewidth=0.6, zorder=3))
        ax.text(x + 0.45, ry, tag, fontsize=7.5, family="DejaVu Sans Mono", fontweight="bold",
                va="center", zorder=4)
        ax.text(x + 2.1, ry, text, fontsize=8, va="center", zorder=4)

    # cardinality symbols
    sy = y + 3.0
    segment(ax, (x + 0.5, sy), (x + 2.4, sy))
    draw_one(ax, (x + 0.5, sy), (1, 0))
    ax.text(x + 2.9, sy, "exactly one (parent)", fontsize=8, va="center", zorder=4)
    sy += 0.55
    segment(ax, (x + 0.5, sy), (x + 2.4, sy))
    draw_zero_or_many(ax, (x + 2.4, sy), (-1, 0))
    ax.text(x + 2.9, sy, "zero or many (child)", fontsize=8, va="center", zorder=4)

    # notes taken from the real schema
    restrict = sorted({r["child"] for r in relationships if r["on_delete"] == "RESTRICT"})
    cascade = sorted({r["child"] for r in relationships if r["on_delete"] == "CASCADE"})
    notes = ["ON DELETE RESTRICT on the doctor/patient and all patient-record",
             "links: a patient who has records cannot be physically deleted.",
             "Delete = archive (patients.is_archived, archived_at)."]
    if cascade:
        notes.append("ON DELETE CASCADE only on " + ", ".join(cascade) + " (temporary tokens).")
    for i, line in enumerate(notes):
        ax.text(x + 0.3, y + 4.35 + i * 0.4, line, fontsize=7.6, color="#33363B",
                va="center", zorder=4)
    return restrict


def build(tables, relationships, out_dir, dpi):
    missing = sorted(set(tables) - set(LAYOUT))
    if missing:
        sys.exit(f"New table(s) without a position: {missing}. Add them to LAYOUT in {Path(__file__).name}.")
    handled = {("doctors", "patients"), ("doctors", "auth_tokens")} | \
              {("patients", t) for t in TOP_ROW + BOTTOM_ROW}
    unknown = [r for r in relationships if (r["parent"], r["child"]) not in handled]
    if unknown:
        sys.exit(f"Relationship(s) the drawing code does not know how to route: {unknown}")

    fig, ax = plt.subplots(figsize=(CANVAS_W * UNIT_INCHES, CANVAS_H * UNIT_INCHES))
    ax.set_xlim(0, CANVAS_W)
    ax.set_ylim(CANVAS_H, 0)
    ax.set_aspect("equal")
    ax.axis("off")

    ax.text(0.4, 0.55, "MediRecord EHR \u2013 Entity Relationship Diagram", fontsize=20,
            fontweight="bold", color="#1B1D21", va="center")
    ax.text(0.4, 1.3, f"SQLite \u00b7 {len(tables)} tables \u00b7 {len(relationships)} relationships "
            "\u00b7 generated from database/schema.sql", fontsize=10.5, color="#4A4F57", va="center")

    boxes = {name: draw_table(ax, name, cols) for name, cols in tables.items()}
    draw_relationships(ax, relationships, boxes)
    draw_legend(ax, relationships)

    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams["pdf.fonttype"] = 42
    written = []
    for ext in ("png", "svg", "pdf"):
        path = out_dir / f"erd.{ext}"
        fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.3, facecolor="white")
        written.append(path)
    plt.close(fig)
    return written


def main():
    parser = argparse.ArgumentParser(description="Generate the ERD from database/schema.sql")
    parser.add_argument("--out-dir", default=str(ROOT / "database"), help="output folder")
    parser.add_argument("--dpi", type=int, default=220, help="PNG resolution (default 220)")
    args = parser.parse_args()

    tables, relationships = load_model()
    for path in build(tables, relationships, Path(args.out_dir), args.dpi):
        print("written:", path)


if __name__ == "__main__":
    main()