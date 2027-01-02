"""Every screwed joint of the sauna: size, number and place, counted from the model.

The program stops if a screw would come out of the wood it is driven into, or holds
in less than about four times its diameter.
"""

from __future__ import annotations

import math
from collections import Counter, namedtuple

Joint = namedtuple("Joint", "step what screw count through into how")
END = 999  # end grain of a long piece: no far side

# key: (name, diameter, length)
SCREWS = {
    "5x90": ("5 x 90 mm", 5, 90), "5x80": ("5 x 80 mm", 5, 80), "5x60": ("5 x 60 mm", 5, 60), "6x120": ("6 x 120 mm", 6, 120), "8x180": ("8 x 180 mm, washer head", 8, 180), "4x35": ("4 x 35 mm", 4, 35),
    "4.5x50 A2": ("4.5 x 50 mm stainless", 4.5, 50), "5x60 A2": ("5 x 60 mm stainless", 5, 60), "5x80 A2": ("5 x 80 mm stainless", 5, 80), "5x100 A2": ("5 x 100 mm stainless", 5, 100), "6x120 A2": ("6 x 120 mm stainless", 6, 120),
    "4x40 A2": ("4 x 40 mm stainless", 4, 40), "3.5x30 A2": ("3.5 x 30 mm stainless", 3.5, 30),
}
TOE_START, TOE_ANGLE = 35, 45  # mm from the end of the nogging, degrees
DRIVER_SPACE = 150  # a drill does not fit between studs that are closer than this


def overlap(a, b, axis):
    return min(a["high"][axis], b["high"][axis]) - max(a["low"][axis], b["low"][axis])


def nogging_ends(m):
    """How each end of the rails and noggings can be screwed: id(part) -> ["through" or "toe"] * 2.

    Pieces are fitted in the order of the manual: the short ones at the corners and
    between the heater studs first, then along each wall. An end can be screwed through
    the stud if nothing stands or is fixed behind the stud at that height yet.
    """
    uprights = [p for p in m.group("Framing", "Blocking") if p["high"][2] - p["low"][2] > 1000]
    standing = {"Back": ["Back"], "Left": ["Back", "Left"], "Right": ["Back", "Right"], "Front": ["Left", "Right", "Front"]}
    result = {}
    for wall in m.WALLS:
        axis = 0 if wall in ("Front", "Back") else 1
        across = 1 - axis
        around = [p for p in uprights if m.wall_of_frame(p) in standing[wall] and p["name"] != "Door hinge post"]
        own = [p for p in uprights if m.wall_of_frame(p) == wall]
        pieces = [p for p in m.frame(wall) if p["length"] and p not in own and p["high"][axis] - p["low"][axis] > 60]
        fixed = []
        for piece in sorted(pieces, key=lambda p: (p["length"] > 100, p["low"][axis], p["low"][2])):
            ends = []
            for side in (0, 1):
                sign = 1 if side else -1
                face = piece["high" if side else "low"][axis]
                stud = next(s for s in own if abs((s["low"] if side else s["high"])[axis] - face) < 1 and overlap(s, piece, across) > 20)
                back = stud["high" if side else "low"][axis]
                distance = lambda p: sign * ((p["low"] if side else p["high"])[axis] - back)
                blocked = any(abs(distance(p)) < 1 and overlap(p, piece, across) > 20 and overlap(p, piece, 2) > 5 for p in fixed)
                blocked |= any(p is not stud and -1 < distance(p) < (DRIVER_SPACE if p in own and piece["length"] > 100 else 1) and overlap(p, piece, across) > 20 for p in around)
                if stud["name"] == "Door hinge post":  # it already stands against the other door post
                    blocked = True
                ends.append("toe" if blocked else "through")
            result[id(piece)] = ends
            fixed.append(piece)
    return result


def rows(length, distance):
    return math.ceil(length / distance - 0.01) + 1


def joints(m):
    """All joints, in the order of the steps."""
    ends = nogging_ends(m)
    count = Counter()
    for wall in m.WALLS:
        for part in m.frame(wall):
            for end in ends.get(id(part), ()):
                count[(wall, end)] += 2
    studs = [p for p in m.PARTS if m.is_stud(p)]
    plates, battens = m.group("CeilingPlates"), m.group("Battens")

    def touches_plate(stud):
        return any(overlap(stud, plate, 2) > 20 and ((abs(stud["high"][a] - plate["low"][a]) < 1 or abs(stud["low"][a] - plate["high"][a]) < 1) and overlap(stud, plate, 1 - a) > 20) for plate in plates for a in (0, 1))

    def crossings(wall):
        brace = m.find(m.PARTS, f"{wall} wall brace")
        view, half = m.OUTSIDE[wall], m.P["wall"]["brace_width"] / 2
        (u0, v0, u1, v1), total = view.rectangle(brace), 0
        rising = (wall == "Left")
        for part in m.frame(wall):
            if not part["length"]:
                continue
            a, b, c, d = view.rectangle(part)
            hits = [0.0 <= t <= 1.0 and b - half < v0 + (v1 - v0) * (t if rising else 1 - t) < d + half for t in ((a + (c - a) * k / 40 - u0) / (u1 - u0) for k in range(41))]
            total += any(hits)
        return total

    wall_plates = {wall: sum(touches_plate(s) for s in studs if m.wall_of_frame(s) == wall) for wall in m.WALLS}
    corner = 2 * rows(1950, 400)
    table = []

    def add(step, what, screw, number, through, into, how):
        if number:
            table.append(Joint(step, what, screw, number, through, into, how))

    free, blocked = "Free end of a rail or nogging", "Blocked end of a rail or nogging"
    free_how, toe_how = "2 per end, through the stud", f"2 per end as toe-screws: {TOE_START} mm from the end, {TOE_ANGLE}°"
    toe_in = round(TOE_START / math.cos(math.radians(TOE_ANGLE)))

    def frame_ends(step, wall):
        add(step, free, "5x90", count[(wall, "through")], 44, END, free_how)
        add(step, blocked, "5x90", count[(wall, "toe")], toe_in, 62, toe_how)

    frame_ends(2, "Back")
    brace_how = "2 at every crossing, 4 at both ends"
    add(3, "Brace to studs, rails and noggings", "5x60", 2 * crossings("Back") + 4, 19, 55, brace_how)
    add(4, "Ceiling plates to the dowels", "5x80", sum(rows(p["length"] - 200, 510) for p in plates), 44, 40, "see the step")
    add(4, "Studs to the edge of the ceiling plates", "6x120", wall_plates["Back"], 74, 74, "1 per stud, through its 74 mm depth")
    for step, wall in ((5, "Left"), (6, "Right")):
        add(step, "End stud to the corner stud at the back", "5x90", corner // 2, 44, 74, "every 400 mm, in the outer 44 mm")
        add(step, "Studs to the edge of the ceiling plates", "6x120", wall_plates[wall], 74, 74, "1 per stud, through its 74 mm depth")
        frame_ends(step, wall)
        if wall == "Right":
            add(step, "Short post of the air outlet", "5x90", 2, 44, END, "2 from above, through the head")
            add(step, "Short post of the air outlet, lower end", "5x90", 2, toe_in, 44 * 1.42, "2 as toe-screws into the rail")
    add(7, "End studs of the side walls to the corner studs", "5x90", corner, 44, 74, "every 400 mm, in the outer 44 mm")
    add(7, "Studs to the edge of the ceiling plates", "6x120", wall_plates["Front"], 74, 74, "1 per stud, through its 74 mm depth")
    add(7, "The two door posts on the hinge side to each other", "5x80", rows(2150, 300), 44, 44, "every 300 mm, alternately left and right of the middle")
    frame_ends(7, "Front")
    for wall in ("Left", "Right"):
        add(8, f"Brace on the {wall.lower()} wall", "5x60", 2 * crossings(wall) + 4, 19, 55, brace_how)
    side_studs = {wall: sum(m.wall_of_frame(s) == wall for s in studs) for wall in m.WALLS}
    inner_joists = len(m.group("CeilingFraming")) - 2
    # A joist that ends at the trimmer over the door has no stud below it for a bracket.
    trimmer = m.find(m.PARTS, "Front joist trimmer 01")
    over_door = sum(trimmer["low"][0] < p["low"][0] and p["high"][0] < trimmer["high"][0] for p in m.group("CeilingFraming"))
    add(9, "First and last joist to the studs of the side walls", "5x90", 2 * (side_studs["Left"] + side_studs["Right"]), 44, 74, "2 per stud")
    add(9, "Brackets under the other joists", "4x35", 6 * (2 * inner_joists - over_door), 2.5, 44, "3 in each leg")
    add(9, "Top of these joists", "5x90", 2 * inner_joists - over_door, toe_in, 62, "1 per end as a toe-screw from above, 35 mm from the end, 45°")
    add(9, "Joist over the door", "5x90", 2 * over_door, 44, END, "2 through the trimmer, from outside")
    room = [p for p in battens if "closure" in p["name"]]
    add(11, "Battens on the room wall, into dowels", "5x60", sum(rows(p["length"] - 200, 500) for p in room), 24, 40, "every 500 mm, 100 mm from the ends")
    boards = [p for p in m.group("ExternalCladding") if "board" in p["name"]]
    add(11, "First and last outside boards", "3.5x30 A2", 2 * (side_studs["Left"] + side_studs["Right"] + 2 * 2) + 2 * side_studs["Front"] + 12, 14, 74, "1 per stud, where trim hides it")
    lining = [p for p in battens if "closure" not in p["name"]]
    top = [p for p in lining if m.side_of(p) == "Top"]
    packers = [p for p in lining if "packer" in p["name"]]
    add(14, "Battens on the walls", "4.5x50 A2", sum(max(2, rows(p["length"] - 100, 400)) for p in lining if p not in top and p not in packers), 24, 74, "every 400 mm, 50 mm from the ends")
    add(14, "Packing pieces behind the bench supports", "4.5x50 A2", 2 * len(packers), 24, 74, "2 each, 15 mm from the ends, into the block")
    add(14, "Battens on the ceiling", "4.5x50 A2", 2 * len(top) * len(m.group("CeilingFraming")), 24, 74, "2 at every joist")
    add(15, "First and last inside boards", "3.5x30 A2", 2 * sum("internal batten" in p["name"] for p in lining), 14, 24, "1 per batten, where trim hides it")
    return table + inside_joints(m)


def inside_joints(m):
    """Door, benches, backrest, step and heater guard."""
    table = []

    def add(step, what, screw, number, through, into, how):
        table.append(Joint(step, what, screw, number, through, into, how))

    add(16, "Door frame: uprights to the rails", "6x120", 16, 74, END, "with glue; 2 per end of a 74 mm rail, 1 per end of a 44 mm rail")
    add(16, "Door frame: posts beside the window", "5x80", 4, 44, END, "with glue; 1 per end, through the rail")
    add(16, "Strips of the door stop", "5x60 A2", 2 * rows(1780, 400) + rows(540, 300), 30, 44, "every 400 mm, in slotted holes")
    ledgers = [p for p in m.group("Benches") if p["category"] == "Bench wall ledger"]
    studs = [p for p in m.PARTS if m.is_stud(p)]
    packers = [p for p in m.group("Battens") if "packer" in p["name"]]

    def ledger_screws(names):
        total = 0
        for ledger in (p for p in ledgers if any(n in p["name"] for n in names)):
            axis = 0 if "rear" in ledger["name"] else 1
            near = lambda q: -60 < overlap(ledger, q, 1 - axis) < 1
            total += sum(overlap(ledger, s, axis) > 40 and near(s) for s in studs)
            total += 2 * sum(overlap(ledger, q, axis) > 100 and overlap(ledger, q, 2) > 20 and near(q) for q in packers)
        return total

    through_wall = "1 at every stud, 2 at every packing piece; pre-drill 5 mm"
    for step, tier in ((18, "Upper"), (20, "Lower")):
        parts = [p for p in m.group("Benches") if p["name"].startswith(tier)]
        cross = sum("cross rail" in p["name"] for p in parts)
        wide = sum("top board" in p["name"] and p["section"] == "28x90" for p in parts)
        narrow = sum("top board" in p["name"] and p["section"] == "28x42" for p in parts)
        add(step, f"{tier} bench: wall supports", "8x180", ledger_screws([tier]), 74 + 14 + 24, 74, through_wall)
        add(step, f"{tier} bench: long rails to the cross rails", "5x80 A2", 4 * cross, 44, END, "2 per end, through the long rail")
        add(step, f"{tier} bench: frame to the supports", "5x80 A2", 4 + (5 if tier == "Upper" else 0), 44, 74, "from below: 2 per side" + (", 5 along the back" if tier == "Upper" else ""))
        add(step, f"{tier} bench: boards", "5x60 A2", cross * (2 * wide + narrow), 39, 28, "from below, 2 per board and cross rail, in a 10 mm hole 35 mm deep")
        if tier == "Upper":
            add(step, "Upper bench: front trim", "5x60 A2", 5, 36, 28, "from behind, every 450 mm, heads sunk 8 mm deep")
            uprights = [p for p in m.group("Benches") if "Backrest support" in p["name"]]
            add(19, "Backrest: rails to the lowest and highest board", "4x40 A2", 14, 24, 28, "from behind, 7 per rail, clear of the groove")
            add(19, "Backrest: boards", "4x40 A2", 2 * 5 * len(uprights), 24, 28, "from behind, 2 per board and upright")
            add(19, "Backrest to the studs", "5x100 A2", 2 * (len(uprights) - 2), 24 + 14 + 24, 74, "2 in each of the middle uprights")
    add(21, "Step: wall support", "8x180", ledger_screws(["Step"]), 74 + 14 + 24, 74, through_wall)
    add(21, "Step: rails to the cross rails", "5x80 A2", 8, 44, END, "2 per end, through the rail")
    add(21, "Step: frame to the support and legs", "5x80 A2", 2 + 4, 44, 74, "2 from below through the support; 2 per leg as toe-screws")
    add(21, "Step: boards", "5x60 A2", 2 * 2 * 4, 39, 28, "from below, 2 per board and cross rail, in a 10 mm hole 35 mm deep")
    add(21, "Step: trim", "5x60 A2", 3, 36, 28, "from behind, through the cross rail, heads sunk 8 mm deep")
    add(22, "Heater guard: wall uprights", "6x120 A2", 6, 44 + 14 + 24, 74, "3 per upright")
    rails = sum("rail" in p["name"] for p in m.group("HeaterGuard"))
    add(22, "Heater guard: rails", "4.5x50 A2", 2 * 2 * rails, 28, 44, "2 per end, diagonally; pre-drill")
    return [joint for joint in table if joint.count]


def checked(m):
    table = joints(m)
    for joint in table:
        name, diameter, length = SCREWS[joint.screw]
        depth = length - joint.through
        if depth > joint.into - 2:
            raise SystemExit(f"Step {joint.step}, {joint.what}: a {name} screw comes out {depth - joint.into:.0f} mm")
        if depth < 3.9 * diameter:
            raise SystemExit(f"Step {joint.step}, {joint.what}: a {name} screw holds only {depth:.0f} mm")
    return table


def totals(table):
    result = Counter()
    for joint in table:
        result[joint.screw] += joint.count
    return result


def short(what):
    """Joint without the name of the part that the page is about."""
    what = what.split(": ", 1)[-1]
    return what[0].lower() + what[1:]


def hardware(table, step):
    """Lines for the list of things needed in one step."""
    found = {}
    for joint in (j for j in table if j.step == step):
        found.setdefault(joint.screw, []).append(joint)
    return [f"{sum(j.count for j in group)} screws {SCREWS[key][0]}: " + "; ".join(f"{short(j.what)}" + (f" ({j.count})" if len(group) > 1 else "") for j in group) for key, group in found.items()]
