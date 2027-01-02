"""Draw the assembly manual from the geometry written by scripts/export_geometry.FCMacro.

Usage: build_manual.py geometry.json manual.pdf
Every size comes from the model. The program stops if a part of the cutting list is
missing from the steps, appears twice, or does not fit on the timber that is bought.
"""

from __future__ import annotations

import datetime
import json
import math
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

from matplotlib.backends.backend_pdf import PdfPages

from manual_drawing import BLUE, INK, PICTURES, RED, Drawing, Page, View, number, panel, plt, text_width

DATA = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
PARTS, P = DATA["parts"], DATA["parameters"]
KERF = 4
# Timber on the shopping list: (title, {stock length: pieces})
STOCK = {
    "F": ("Planed timber 44 x 74 mm", {2000: 8, 2500: 14, 3000: 27}),
    "B": ("Battens 24 x 48 mm", {2000: 22, 2500: 10}),
    "W": ("Wide battens 24 x 74 mm", {2000: 4}),
    "K": ("Timber 44 x 44 mm", {3000: 2}),
    "D": ("Bracing boards 19 x 74 mm", {3000: 4}),
    "T": ("Timber 34 x 54 mm for the door stops", {3000: 2}),
    "A": ("Aspen boards 28 x 90 mm", {2100: 19}),
    "S": ("Aspen strips 28 x 42 mm, two sawn from each of 2 boards", {2100: 4}),
    "P": ("Profile boards 14 x 121 mm", {3000: 140}),
}
DRAW, PANEL = (8, 11, 203, 179), (216, 73)  # drawing area, and x and width of the text column
W, D, H = P["room"]["interior_width"], P["room"]["interior_depth"], P["room"]["interior_height"]
OUTSIDE = {"Front": View((0, -1, 0)), "Back": View((0, 1, 0)), "Left": View((-1, 0, 0)), "Right": View((1, 0, 0))}
INSIDE = {"Front": OUTSIDE["Back"], "Back": OUTSIDE["Front"], "Left": OUTSIDE["Right"], "Right": OUTSIDE["Left"]}
PLAN = View((0, 0, 1), up=(0, 1, 0))
WALLS = ("Front", "Back", "Left", "Right")


# ---------------------------------------------------------------- parts and their numbers

def wall_of_frame(part):
    """Wall that a part of the frame is built into."""
    name = part["name"]
    for word, wall in ((" left bench ledger", "Left"), (" right bench ledger", "Right")):
        if word in name:
            return wall
    return "Front" if name.startswith("Door") else name.split()[0]


def side_of(part):
    """Side of the cabin on which a part lies, or None inside it."""
    low, high = part["low"], part["high"]
    if high[1] <= 0.1:
        return "Front"
    if low[1] >= D - 0.1:
        return "Back"
    if high[0] <= 0.1:
        return "Left"
    if low[0] >= W - 0.1:
        return "Right"
    return "Top" if low[2] >= H - 0.1 else None


LOOKS = {"Framing": "timber", "Blocking": "timber", "Bracing": "brace", "CeilingFraming": "timber", "CeilingPlates": "timber", "Insulation": "wool", "Foil": "foil", "Battens": "batten", "InternalCladding": "board", "ExternalCladding": "board", "Heater": "unit", "Lighting": "light"}


def look_of(part):
    name, material = part["name"], part["material"].lower()
    for words, look in ((("pad",), "rubber"), (("membrane",), "membrane"), (("aluminium",), "foil"), (("insulation",), "wool"), (("glass",), "glass"), (("seal",), "rubber"), (("strap", "eye", "pin ", "threaded", "latch b", "latch r"), "metal"), (("Spirit",), "heater"), (("power supply", "controller", "remote"), "unit")):
        if any(word in name for word in words):
            return look
    if "aspen" in material:
        return "aspen"
    if part["group"] == "Door":
        return "board" if "board" in name or "strip" in name else "timber"
    return LOOKS.get(part["group"], "timber")


def boards(parts):
    """Boards that the model splits into pieces round an opening, joined again: name -> pieces."""
    joined = OrderedDict()
    for part in parts:
        match = re.match(r"(.*? board \d+)", part["name"])
        joined.setdefault(match.group(1) if match else part["name"], []).append(part)
    return joined


def number_parts():
    """Give identical pieces the same number: letter for the timber, then longest first."""
    groups = {}
    covers = {name: max(p["high"][2] for p in pieces) - min(p["low"][2] for p in pieces) for name, pieces in boards([p for p in PARTS if "board" in p["name"] and p["group"] != "Benches"]).items()}
    for part in PARTS:
        part["look"], part["code"], part["detail"] = look_of(part), None, ""
        if part["look"] in ("foil", "membrane") and "triangles" not in part:  # thin enough to vanish otherwise
            part["low"], part["high"] = [v - 0.6 for v in part["low"]], [v + 0.6 for v in part["high"]]
        if not part["length"]:
            continue
        section, name, notes = part["section"], part["name"], part["notes"]
        letter = {"44x74": "F", "74x44": "F", "24x48": "B", "24x74": "W", "44x44": "K", "19x74": "D", "14x121": "P", "28x90": "A", "28x74": "A", "28x42": "S", "30x45": "T", "44x118": "F"}.get(section, "Z")
        if letter == "P":
            if "Ceiling" in name:
                cover = part["high"][0] - part["low"][0]
            else:
                cover = covers[re.match(r"(.*? board \d+)", name).group(1)]
            if cover < 110.5:
                part["detail"] = f"sawn to cover {number(cover)}"
            if re.search(r"notch|slot", notes.replace("tongue", "")):
                part["detail"] = (part["detail"] + ", notched").lstrip(", ")
        elif "rip to" in notes:
            part["detail"] = "sawn to " + re.search(r"rip to ([\d.]+)", notes).group(1)
        elif section == "28x74":
            part["detail"] = "sawn to 74"
        groups.setdefault((letter, section, round(part["length"], 1), part["detail"]), []).append(part)
    counters = Counter()
    for key in sorted(groups, key=lambda k: (k[0], -k[2], k[1], k[3])):
        counters[key[0]] += 1
        for part in groups[key]:
            part["code"] = f"{key[0]}{counters[key[0]]}"
    return groups


GROUPS = number_parts()
STEP_PARTS: dict[int, list] = {}


def select(test):
    return [part for part in PARTS if test(part)]


def group(*names):
    return [part for part in PARTS if part["group"] in names]


def frame(wall):
    return select(lambda p: p["group"] in ("Framing", "Blocking") and wall_of_frame(p) == wall)


NAMES = {
    "Stud": "stud", "Raised bottom rail": "bottom rail", "Bench ledger blocking": "bench block", "Nogging": "nogging", "Header": "door header", "Joist trimmer": "trimmer", "Ceiling plate": "ceiling plate",
    "Ceiling joist": "ceiling joist", "Internal batten": "batten", "Rear closure batten": "batten on the room wall", "Diagonal brace": "brace", "Internal cladding board": "inside board", "External cladding board": "outside board",
    "Bench rail": "long rail", "Bench cross rail": "cross rail", "Bench wall ledger": "wall support", "Heater guard": "heater guard", "Upper bench top board": "bench board", "Lower bench top board": "bench board",
    "Upper bench fascia board": "front trim", "Backrest rail": "backrest rail", "Backrest support": "backrest upright", "Backrest board": "backrest board", "Door cladding board": "door board", "Door frame member": "door frame",
}


def parts_rows(parts):
    rows = OrderedDict()
    for part in sorted((p for p in parts if p["code"]), key=lambda p: (p["code"][0], int(p["code"][1:]))):
        row = rows.setdefault(part["code"], {"count": 0, "names": [], "part": part})
        row["count"] += 1
        name = NAMES.get(part["category"], part["category"].lower())
        if name not in row["names"]:
            row["names"].append(name)
    result = []
    for code, row in rows.items():
        part = row["part"]
        size = part["section"].replace("x", " x ") + (f", {part['detail']}" if part["detail"] else "")
        names = ", ".join(row["names"][:2]) + (" ..." if len(row["names"]) > 2 else "")
        result.append(("*" + code, f"{row['count']} x", names, size, "*" + number(part["length"])))
    return result


def parts_table(page, y, parts, x=None, width=None, limit=None):
    """Parts of one step; long tables use smaller type."""
    x, width = x or PANEL[0], width or PANEL[1]
    rows = parts_rows(parts)
    y = page.heading(x, y, "Parts")
    size = 6.6 if len(rows) <= 16 else max(4.9, 6.6 * 16 / len(rows) + 1.0)
    names_width = max([text_width(r[2], size) for r in rows] + [0])
    columns = [("No.", 0, "left"), ("Qty", 11.5, "right"), ("What", 13, "left"), ("Section", 14.5 + names_width, "left"), ("Length", width, "right")]
    for row in rows:  # shorten names that would run into the lengths
        room = width - 11 - 14.5 - names_width
        if text_width(row[3], size) > room:
            rows = [(r[0], r[1], r[2], r[3].replace("sawn to cover", "cover").replace("14 x 121, ", ""), r[4]) for r in rows]
            break
    return page.table(x, y, columns, rows, size=size)


def pack(pieces, stock):
    """Best-fit cutting plan: list of (stock length, [(length, label)])."""
    bars = [[length, length, []] for length in sorted(stock) for _ in range(stock[length])]
    for length, label in sorted(pieces, key=lambda p: -p[0]):
        fitting = [bar for bar in bars if bar[1] >= length]
        if not fitting:
            raise SystemExit(f"The timber on the shopping list is not enough for {label} ({length} mm)")
        bar = min(fitting, key=lambda b: b[1])
        bar[1] -= length + KERF
        bar[2].append((length, label))
    return [(bar[0], bar[2]) for bar in bars if bar[2]], Counter(bar[0] for bar in bars if not bar[2])


# ---------------------------------------------------------------- pages

PAGES = []


def page_of(title, subtitle="", step=None):
    page = Page(title, subtitle, step)
    PAGES.append(page)
    return page


def without(parts, *sides):
    return [part for part in parts if side_of(part) not in sides]


def picture_page(step, title, subtitle, new, context, angle, instructions, hardware=(), bounds_parts=None, table=True):
    """What the sauna looks like after this step, the new parts in colour."""
    page = page_of(title, subtitle, step)
    shown = [p for p in context if all(p is not n for n in new)] + list(new)
    Drawing(page, DRAW, View.around(*angle), shown, new, margins=(4, 4, 4, 4))
    y = 186
    if table and any(p["code"] for p in new):
        y = parts_table(page, y, new) - 1
    if hardware:
        y = page.heading(PANEL[0], y, "Also needed")
        for item in hardware:
            y = page.paragraph(PANEL[0], y, PANEL[1], item, size=6.8, bullet="-")
        y -= 1
    y = page.heading(PANEL[0], y, "What to do")
    y = page.steps(PANEL[0], y, PANEL[1], instructions, size=7.0)
    if y < 9:
        raise SystemExit(f"Step {step}: the text does not fit on the page ({y:.0f} mm)")
    return page


def side_panel(page, y, looking, zero_text, notes=(), rows=None, rows_title=""):
    """Direction of view, zero point, table of heights and remarks of a page with dimensions."""
    x, width = PANEL
    page.compass(x + 20, y - 33, looking)
    y -= 44
    y = page.paragraph(x, y, width, zero_text, size=7.2, colour=BLUE, bold=True)
    if rows:
        y = page.heading(x, y - 1, rows_title)
        y = page.table(x, y, [("Height", 10, "right"), ("", 13, "left"), ("", width, "right")], rows, size=6.6, header=False)
    for note in notes:
        y = page.paragraph(x, y, width, note.lstrip("! "), size=7.0, bullet="!" if note.startswith("!") else "-", colour=RED if note.startswith("!") else INK)
    if y < 9:
        raise SystemExit(f"{page.title}: the text does not fit on the page ({y:.0f} mm)")
    return y


def side_panel_notes(page, y, notes):
    """Remarks below the parts list of a page with dimensions."""
    y = page.heading(PANEL[0], y - 1, "Remarks")
    for note in notes:
        y = page.paragraph(PANEL[0], y, PANEL[1], note.lstrip("! "), size=7.0, bullet="!" if note.startswith("!") else "-", colour=RED if note.startswith("!") else INK)
    if y < 9:
        raise SystemExit(f"{page.title}: the text does not fit on the page ({y:.0f} mm)")


def find(parts, name):
    return next(p for p in parts if p["name"] == name)


TAG_SHIFTS = {"Right air outlet post": (8, 9), "Right air outlet head": (-9, 6)}


def tag_parts(drawing, parts, at=0.5, minimum=9.0):
    """Number every cut piece; small ones get a leader line, alternately up and down."""
    flip = 1
    for part in parts:
        if not part["code"]:
            continue
        u0, v0, u1, v1 = drawing.view.rectangle(part)
        u, v = (u0 + u1) / 2, v0 + (v1 - v0) * at if v1 - v0 > u1 - u0 else (v0 + v1) / 2
        if part["name"] in TAG_SHIFTS:
            drawing.tag(u, v, part["code"], TAG_SHIFTS[part["name"]])
        elif max(u1 - u0, v1 - v0) * drawing.scale < minimum:
            drawing.tag(u, v, part["code"], (0, 4.6 * flip))
            flip = -flip
        else:
            drawing.tag(u, v, part["code"])


def is_stud(part):
    return part["category"] == "Stud" and part["length"]


CLEAN = (
    (r"(Lower|Upper) \w+ bench ledger full-bay blocking \d+", r"behind the \1 bench"), (r"^(Front|Back|Left|Right) ", ""), (r"nogging \d+$", "row of noggings"), (r"(left|right) corner block", "corner block"),
    (r"raised bottom rail \d+", "bottom rail"), (r"joist trimmer \d+", "trimmer"), (r"Door header", "door header"), (r"step nogging", "behind the step"),
)


def plain(name):
    for pattern, new in CLEAN:
        name = re.sub(pattern, new, name)
    return name.replace("Upper", "upper").replace("Lower", "lower")


def frame_page(step, wall, notes):
    """Dimensions of one wall frame, seen from outside."""
    parts, view = frame(wall), OUTSIDE[wall]
    page = page_of(f"{wall} wall: sizes and positions", f"Seen from outside the sauna. Blue numbers on top run from 0 to the near edge of each stud; the numbers below are the clear widths between the studs.", step)
    along = 0 if wall in ("Front", "Back") else 1
    start = min(p["low"][along] for p in parts)
    zero = float(view.project([[start, start, 0]])[0][0])
    drawing = Drawing(page, DRAW, view, parts, parts, margins=(16, 17, 16, 15), zero=zero, bounds=None)
    studs = sorted((view.rectangle(p) for p in parts if is_stud(p)), key=lambda r: r[0])
    drawing.run_h([min(r[0], r[2], key=lambda u: abs(u - zero)) for r in studs])
    for a, b in zip(studs, studs[1:]):
        if b[0] - a[2] > 1:
            drawing.dim_h(a[2], b[0], drawing.v0 - 5 * drawing.mm)
    drawing.dim_h(drawing.u0, drawing.u1, drawing.v0 - 11.5 * drawing.mm, extend=drawing.v0)
    horizontal = [p for p in parts if p["length"] and not is_stud(p) and p["high"][2] - p["low"][2] < 90]
    levels = OrderedDict()
    for part in sorted(horizontal, key=lambda p: p["low"][2]):
        levels.setdefault(round(part["low"][2], 1), OrderedDict()).setdefault(plain(part["name"]), []).append(part["code"])
    tops = sorted({round(p["high"][2], 1) for p in parts if is_stud(p)})
    drawing.run_v(list(levels) + tops, left=view.right[along] < 0)
    flip = 0
    for part in sorted((p for p in parts if is_stud(p)), key=lambda p: p["low"][along]):
        u0, v0, u1, v1 = view.rectangle(part)
        drawing.tag((u0 + u1) / 2, 1560 + 90 * (flip % 2), part["code"])
        flip += 1
    tag_parts(drawing, [p for p in parts if not is_stud(p)])
    blocked = 0
    for part, ends in ((p, manual_screws.nogging_ends(sys.modules[__name__]).get(id(p), ())) for p in parts):
        for key, end in zip(("low", "high"), ends):
            if end == "toe":
                point = list(part["low"])
                point[along] = part[key][along] + (12 if key == "low" else -12)
                point[2] = part["high"][2] - 8
                drawing.ax.plot(*view.project([point])[0][:2], "o", ms=4.2, color=RED, mec="white", mew=0.4, zorder=9)
                blocked += 1
    notes = list(notes) + [f"Red dots: {blocked} ends that need toe-screws. Screw all other ends through the stud."]
    rows = [(f"*{number(level)}", name, ", ".join(sorted(set(codes), key=lambda c: int(c[1:])))) for level, names in levels.items() for name, codes in names.items()]
    where = {"Front": "0 = left end of the frame (heater side)", "Back": "0 = the end behind the heater side; it is on the right in this view"}.get(wall, "0 = the end at the front wall")
    side_panel(page, 186, f"{wall.lower()} outside", where, notes, rows + [(f"*{number(t)}", "top of the studs" if t == tops[-1] else "top of the short stud", "") for t in tops], "Height of the underside")
    return page, drawing


def insulation_page(step, walls):
    page = page_of("Mineral wool: " + " and ".join(w.lower() for w in walls) + " wall", "Seen from inside. Each field shows width x height of the gap; cut the wool about 10 mm wider and higher so that it holds by itself.", step)
    width = DRAW[2] / 2 + 38
    for index, wall in enumerate(walls):
        wool = select(lambda p: p["group"] == "Insulation" and p["name"].startswith(wall))
        drawing = Drawing(page, (8 + index * (width + 2), 11, width, 177), INSIDE[wall], frame(wall) + wool, wool, margins=(3, 4, 3, 4), caption=f"{wall} wall")
        for part in wool:
            u0, v0, u1, v1 = INSIDE[wall].rectangle(part)
            label = f"{number(u1 - u0)} x {number(v1 - v0)}"
            size = 5.6
            flat = text_width(label, size) < (u1 - u0) * drawing.scale - 0.6
            tall = text_width(label, size) < (v1 - v0) * drawing.scale - 0.6
            if flat or tall:
                drawing.text((u0 + u1) / 2, (v0 + v1) / 2, label, size=size, colour=INK, rotation=0 if flat else 90, box=False)
            else:
                drawing.text((u0 + u1) / 2, (v0 + v1) / 2, label, size=4.0, colour=INK, rotation=0 if u1 - u0 > v1 - v0 else 90, box=False)


def batten_page(step, walls):
    page = page_of("Battens: " + " and ".join(w.lower() for w in walls) + " wall", "Seen from inside. 0 is the foil in the corner; the numbers run to the near edge of each batten. The long battens are centred on the studs.", step)
    width = DRAW[2] / 2 + 38
    for index, wall in enumerate(walls):
        view = INSIDE[wall]
        new = select(lambda p: p["group"] == "Battens" and side_of(p) == wall and "closure" not in p["name"])
        edge = [view.project([[x, y, 0]])[0][0] for x in (-38, W + 38) for y in (-38, D + 38)]
        zero = min(edge)
        drawing = Drawing(page, (8 + index * (width + 2), 11, width, 177), view, frame(wall) + new, new, bounds=(zero, 0, max(edge), 2280), margins=(13, 5, 13, 15), caption=f"{wall} wall", zero=zero)
        long = [p for p in new if p["length"] > 1500]
        drawing.run_h([view.rectangle(p)[0] for p in new])
        drawing.run_v([p["low"][2] for p in new] + [max(p["high"][2] for p in new)], left=False)
        for i, part in enumerate(sorted(long, key=lambda p: view.rectangle(p)[0])):
            r = view.rectangle(part)
            drawing.tag((r[0] + r[2]) / 2, 1300 + 90 * (i % 2), part["code"])
        for part in new:
            if part["length"] <= 1500:
                r = view.rectangle(part)
                drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"], (6, 6))


def board_drawing(page, rect, wall, view, new, context, caption, margins=(13, 9, 13, 6), heights_left=True, zero=None):
    drawing = Drawing(page, rect, view, context + new, new, margins=margins, caption=caption)
    levels = set()
    for index, (name, pieces) in enumerate(boards(new).items()):
        outline = [view.rectangle(p) for p in pieces]
        u0, v0, u1, v1 = min(o[0] for o in outline), min(o[1] for o in outline), max(o[2] for o in outline), max(o[3] for o in outline)
        levels.add(round(v0, 1))
        for piece, o in zip(pieces, outline):
            if piece["code"]:
                drawing.tag((o[0] + o[2]) / 2, (v0 + v1) / 2 if o[3] - o[1] < 60 or len(pieces) < 3 else (o[1] + o[3]) / 2, piece["code"], size=5.2)
    drawing.run_v(sorted(levels) + [max(view.rectangle(p)[3] for p in new)], left=heights_left)
    return drawing


def cut_bars(page, x, y, width, plan, stock_length, height=4.6, label_width=20):
    """Cutting plan with identical bars drawn once."""
    patterns = Counter((length, tuple(pieces)) for length, pieces in plan)
    for (length, pieces), count in sorted(patterns.items(), key=lambda item: (-item[0][0], -item[0][1][0][0])):
        scale = (width - label_width) / stock_length
        page.paper.text(x, y - height / 2, f"{count} x", size=6.8, weight="bold", va="center")
        page.paper.text(x + label_width - 2, y - height / 2, number(length), size=6.4, va="center", ha="right", color="#555555")
        at = x + label_width
        page.paper.add_patch(plt.Rectangle((at, y - height), length * scale, height, fc="#eeeeee", ec="#999999", lw=0.5, hatch="////", zorder=1))
        for piece, label in pieces:
            page.paper.add_patch(plt.Rectangle((at, y - height), piece * scale, height, fc="#f6d9a4", ec=INK, lw=0.6, zorder=2))
            full = f"{label}: {number(piece)}"
            for text, size in ((full, 6.2), (full, 5.0), (label, 5.2), (label, 3.9)):
                if text_width(text, size) < piece * scale - 0.5:
                    page.paper.text(at + piece * scale / 2, y - height / 2, text, size=size, ha="center", va="center", zorder=3)
                    break
            at += (piece + KERF) * scale
        y -= height + 1.15
    return y


import manual_screws  # noqa: E402
from manual_steps import build_pages  # noqa: E402


def main():
    for final in (False, True):
        PAGES.clear()
        STEP_PARTS.clear()
        build_pages(sys.modules[__name__])
        if not final:
            PICTURES.make()
            plt.close("all")
    used = Counter(id(p) for parts in STEP_PARTS.values() for p in parts)
    for part in PARTS:
        wanted = part["group"] not in ("BasementRoom", "RoomServices", "References", "Person")
        if wanted and used[id(part)] != 1:
            raise SystemExit(f"{part['name']} is used in {used[id(part)]} steps instead of one")
    stamp = f"{datetime.date.today():%d %B %Y}".lstrip("0")
    with PdfPages(sys.argv[2], metadata={"Title": "Sauna assembly manual", "CreationDate": None}) as pdf:
        for index, page in enumerate(PAGES, start=1):
            page.finish(index, len(PAGES), stamp)
            pdf.savefig(page.figure)
    print(f"Drew {len(PAGES)} pages with {len(PARTS)} parts checked: {sys.argv[2]}")


if __name__ == "__main__":
    main()
