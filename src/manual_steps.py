"""The building steps of the assembly manual: which parts, which pictures, which dimensions and what to do."""

from __future__ import annotations

from manual_joints import join_page, screw_page
from manual_screws import checked, hardware

import copy
from collections import Counter

CONTENTS = []


def screws_in(m, step):
    return hardware(checked(m), step)


def build_pages(m):
    P, W, D, H = m.P, m.W, m.D, m.H
    Drawing, View, number, group, select, find = m.Drawing, m.View, m.number, m.group, m.select, m.find
    OUTSIDE, INSIDE, PLAN, DRAW, PANEL = m.OUTSIDE, m.INSIDE, m.PLAN, m.DRAW, m.PANEL
    door, heater, bench = P["door"], P["heater"], P["benches"]
    frame_low, frame_high = (-112, -112), (W + 112, D + 112)
    contents = []

    def step(number_, title, new):
        m.STEP_PARTS[number_] = new
        contents.append((number_, title, len(m.PAGES) + 1))
        return new

    def so_far(before):
        return [p for n in sorted(m.STEP_PARTS) if n < before for p in m.STEP_PARTS[n]]

    everything = [p for p in m.PARTS if p["group"] not in ("BasementRoom", "RoomServices", "References", "Person")]
    room = [p for p in group("BasementRoom") if "above" not in p["name"] and "leaf" not in p["name"]]
    x0, x1, y0, y1 = frame_low[0], frame_high[0], frame_low[1], frame_high[1]
    floor = find(m.PARTS, "Room tiled floor")
    north, south, west, east = floor["low"][0], floor["high"][0], floor["low"][1], floor["high"][1]
    studs = [p for p in m.PARTS if m.is_stud(p)]
    stud_top = max(p["high"][2] for p in studs)
    stud_length = max(p["length"] for p in studs)

    # ------------------------------------------------------------ cover
    page = m.page_of("Sauna assembly manual", f"Inside {number(W)} x {number(D)} x {number(H)} mm, outside {P['room']['outer_width']} x {P['room']['outer_depth']} mm")
    hidden = [p for p in everything if p["group"] not in ("ExternalCladding", "Insulation", "Foil") and m.side_of(p) not in ("Front", "Right", "Top") and p["group"] not in ("CeilingPlates", "CeilingFraming", "Door")]
    Drawing(page, (8, 92, 98, 96), View.around(-58, 24), everything, everything, margins=(2, 2, 2, 2), caption="Finished, from the front")
    Drawing(page, (108, 92, 98, 96), View.around(-52, 28), hidden, hidden, margins=(2, 2, 2, 2), caption="Inside, with front, right wall and ceiling left out")
    y = page.heading(9, 88, "Before you start")
    left = [
        "! This is a concept. The dowels in the ceiling, the bench supports and the door joints have not been checked by a structural engineer, and the electrical work belongs to an electrician.",
        f"Measure the height of the room at the corners of the sauna, in the middle and at the lowest point of the pipes. The plan assumes {P['room']['basement_clear_height']} mm and 2150 mm under the pipes. Only 18 mm is spare above the height that the heater needs.",
        "Compare the real size of the timber, the boards and the hinges with this manual before cutting. If the studs are not 44 x 74 mm, or a board covers more or less than 111 mm, generate the manual again.",
        "Cut in stages. Measure each gap before you cut the piece for it: the sizes here are exact, real walls are not.",
    ]
    page.steps(9, y, 96, left, size=7.0)
    y = page.heading(110, 88, "How to read the drawings")
    right = [
        "Names: you stand in front of the door. That wall is the FRONT, the heater is on the LEFT, the benches are at the BACK.",
        "Height 0 is the highest point of the floor under the sauna. Mark a level line 1000 mm above it on the walls of the room and later on the studs, and measure every height from that line.",
        "Blue numbers on a line with a 0 are running dimensions: hold the tape at 0 and mark them all without moving it. They go to the near edge of a part.",
        "A number in a small frame, such as F1, is a piece from the cutting list. Pieces with the same number are identical.",
        "Coloured parts are new in that step, grey ones are already there.",
    ]
    page.steps(110, y, 96, right, size=7.0)
    y = page.heading(PANEL[0], 186, "Contents")
    page.table(PANEL[0], y, [("Step", 6, "right"), ("", 9, "left"), ("Page", PANEL[1], "right")], [("", "Cutting lists and cutting plans", "2")] + [("*" + str(n), t, str(s)) for n, t, s in CONTENTS], size=7.2, leading=1.75)

    cutting_pages(m)
    table = checked(m)
    screws_for = lambda number_: hardware(table, number_)
    contents.append(("", "How to join the timber, and all screws", len(m.PAGES) + 1))
    join_page(m)
    screw_page(m, table)

    # ------------------------------------------------------------ 1 floor
    step(1, "Mark the floor", [])
    page = m.page_of("Mark the floor and the level line", "Seen from above. The red line is the outside of the timber frame, without the boards.", 1)
    services = [p for p in group("RoomServices") if p["high"][2] < 2050 or "wall run" in p["name"]]
    drawing = Drawing(page, DRAW, PLAN, room + [p for p in services if "enclosure" not in p["name"]], services, margins=(13, 13, 13, 13))
    d = drawing.mm
    drawing.polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lw=1.8, style="-")
    drawing.polygon([(x0 + 74, y0 + 74), (x1 - 74, y0 + 74), (x1 - 74, y1 - 74), (x0 + 74, y1 - 74)], lw=0.5)
    opening = (door["x"], door["x"] + door["width"])
    drawing.line(opening, (y0, y0), colour="white", lw=3.5, zorder=5)
    drawing.dim_h(north, x0, 760)
    drawing.dim_h(x1, south, 760)
    drawing.text(3180, 1200, "radiator", colour=m.INK, size=6.5, rotation=90)
    drawing.dim_h(x0, x1, y0 - 9 * d, extend=y0)
    drawing.dim_h(x0, opening[0], y0 - 4 * d, extend=y0)
    drawing.dim_h(*opening, y0 - 4 * d)
    drawing.dim_v(west, y0, 2000)
    drawing.dim_v(y1, east, 900)
    drawing.dim_v(y0, y1, x1 - 260)
    diagonal = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    drawing.line((x0, x1), (y0, y1), colour=m.RED, lw=0.5, style=":")
    drawing.text((x0 + x1) / 2 + 250, (y0 + y1) / 2 - 60, f"both diagonals {number(round(diagonal))}", colour=m.RED, size=7)
    drawing.text((opening[0] + opening[1]) / 2, y0 + 130, "door", colour=m.INK, size=7)
    for name, place in (("Wall with the door to the hall", (north - 150, 300, 90)), ("Wall with the window", (south + 150, 300, 90)), ("Wall with the water pipes", (500, east + 150, 0)), ("Wall opposite the sauna door", (1500, west - 150, 0))):
        drawing.text(place[0], place[1], name, colour=m.INK, size=7, rotation=place[2], box=False)
    for name, label in (("Room floor drain", "floor drain"), ("Room sink", "sink"), ("Room shower tray", "shower")):
        r = PLAN.rectangle(find(m.PARTS, name))
        drawing.text((r[0] + r[2]) / 2 - (4 * d if "drain" in name else 0), (r[1] + r[3]) / 2 - (4.5 * d if "drain" in name else 0), label, colour=m.INK, size=6.5)
    y = page.heading(PANEL[0], 186, "What to do")
    page.steps(PANEL[0], y, PANEL[1], [
        "Move both ceiling lights, as they are in the way of the sauna. Remove the two unused water taps behind it and insulate the cold pipe: you can hardly reach them later.",
        f"Draw the frame on the floor: {number(x1 - x0)} x {number(y1 - y0)} mm, {number(east - y1)} mm from the wall with the pipes and {number(x0 - north)} mm from the wall with the door to the hall.",
        f"Check that it is square: both diagonals must be {number(round(diagonal))} mm.",
        "Draw a second line 74 mm further in. The studs stand between the two lines.",
        "Find the highest point of the floor along the lines. That is height 0. Mark the level line 1000 mm above it all round the room.",
        "Write down at every stud how far the floor is below height 0. Each stud gets longer by that amount.",
        "The boards outside add 14 mm at the front and at both sides. Check that the window, the doors and the sink stay free.",
    ], size=7.2)

    # ------------------------------------------------------------ 2 and 3 back wall
    back = step(2, "Build the back wall", m.frame("Back"))
    m.picture_page(2, "Build the back wall", "Put it together lying on the floor: later there are only about 200 mm behind it.", back, [], (-60, 22), [
        "Measure the height of the room before you cut the studs. They end 10 mm below the concrete.",
        f"Cut the studs: {number(stud_length)} mm where the floor is at height 0, longer where it is lower.",
        "Lay the frame on the floor with its outer side up. Mark all studs together, lying side by side, so that the noggings line up.",
        "Start at one end. Screw the short pieces at the corner between their two studs first. Then fit the rails and noggings of each bay before you add the next stud. The page 'How to join the timber' shows the two ways.",
        "The short stud in the middle carries the trimmer under the water pipes.",
        "The picture already shows the notches for the brace: you cut them in step 3.",
        "Fix a rubber pad of two layers under each stud, for example with double-sided tape.",
    ], screws_for(2) + ["20 mm rubber pads, 2 layers of 10 mm, one under each stud"])
    page, drawing = m.frame_page(2, "Back", ["The bottom rails follow the floor: 20 mm above it, wherever it is.", "The trimmer stands on edge, flush with the inside of the studs. The pipes pass above it."])
    drawing.callout(-1309, 2200, "free for the pipes", (0, 7))

    brace_back = [find(m.PARTS, "Back wall brace")]
    membrane = [find(m.PARTS, "Back breathable membrane")]
    step(3, "Brace the back wall and stand it up", brace_back + membrane)
    page = m.page_of("Brace the back wall and stand it up", "Seen from outside, with the wall still lying on the floor. The membrane is only drawn as an outline.", 3)
    drawing = Drawing(page, DRAW, OUTSIDE["Back"], back + brace_back, brace_back, margins=(18, 14, 16, 8))
    brace_dimensions(m, drawing, brace_back[0], OUTSIDE["Back"])
    drawing.outline(*OUTSIDE["Back"].rectangle(membrane[0]), colour="#4a6a9a")
    y = m.parts_table(page, 186, brace_back)
    y = page.heading(PANEL[0], y, "Also needed")
    y = page.paragraph(PANEL[0], y, PANEL[1], "Breathable membrane, 3 strips of about 2.3 m from the 1 m wide roll; staples; " + screws_for(3)[0], size=6.8, bullet="-")
    y = page.heading(PANEL[0], y, "What to do")
    page.steps(PANEL[0], y, PANEL[1], [
        "Check that both diagonals of the frame are equal.",
        "Lay the brace across the frame as drawn and mark both edges on every stud, rail and nogging that it crosses.",
        "Saw the marks 19 mm deep, chisel out the wood and lay the brace in flush. Two screws 5 x 60 mm at each crossing, four at each end. Longer ones would come out inside.",
        "Staple the membrane over the whole outside. Start at the bottom and let each strip overlap the one below by 100 mm.",
        "Stand the wall up with two people before the ceiling plates are fixed, because it is taller than the space below them. Slide it to its line and hold it with two slanting boards.",
        "! Keep the top clear of the water pipes while you tilt it up. The gap between the trimmer and the concrete goes round them.",
        "The pipes need their own sleeve of membrane later, so keep the rest of the roll.",
    ], size=7.1)

    # ------------------------------------------------------------ 4 ceiling plates
    plates = step(4, "Fix the ceiling plates", group("CeilingPlates"))
    pipes = select(lambda p: "insulated ceiling run" in p["name"])
    m.picture_page(4, "Fix the ceiling plates", "Six pieces, flat against the concrete. They hold the tops of the studs; they do not carry the sauna.", plates, back, (-60, -14), [
        "Carry the inner line from the floor up to the ceiling with a plumb line or a laser.",
        "Drill 5 mm holes through the plates: 100 mm from each end, and between them at most 510 mm apart. That makes 4, 3 or 2 holes per plate. Keep them away from the studs.",
        "Hold each plate in place and mark its holes on the concrete. Start with the two back plates, against the standing back wall. The next page gives the positions.",
        "Drill 6 mm holes 40 mm deep into the concrete, push in the dowels and screw the plates on.",
        "Screw the back wall to its plates: one screw through each stud, sideways into the edge of the plate. Check first that the wall is upright.",
        "! There is underfloor heating in the floor above: set the depth stop to 40 mm and never drill deeper. If there is plaster, the dowels must sit in the concrete behind it.",
    ], ["18 dowels 6 x 30 mm"] + screws_for(4))
    page = m.page_of("Ceiling plates: sizes and positions", "Seen from above, as if the concrete were glass. 0 is the front left corner of the frame on the floor.", 4)
    drawing = Drawing(page, DRAW, PLAN, back + pipes + plates, plates, bounds=(x0, y0, x1, y1), margins=(18, 8, 8, 16))
    drawing.run_h(sorted({p[k][0] for p in plates for k in ("low", "high")}), zero=x0)
    drawing.run_v(sorted({p[k][1] for p in plates for k in ("low", "high")}), zero=y0)
    drawing.polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lw=1.0)
    m.tag_parts(drawing, plates)
    drawing.callout(1309, 700, "water pipes", (16, 0))
    drawing.dim_h(1181.5, 1436.5, 150)
    m.side_panel(page, 186, None, "0 = front left corner of the frame", ["The plates lie flat: 74 mm wide, 44 mm high.", "The red line is the outside of the frame on the floor.", "The front and back plates stop at the pipes.", "The studs stand outside the plates and are screwed to their edges."])

    # ------------------------------------------------------------ 5 to 8 walls
    left_parts = step(5, "Build the left wall", m.frame("Left"))
    upright = [
        "Mark the positions of the studs on the floor and on the edge of the plate.",
        "Start with the two end studs. Screw the one at the back to the corner stud of the back wall, from inside, through its outer 44 mm.",
        "Go on from the front to the back: stand a stud on its pad, screw it to the plate, then fit the rail and the noggings of that bay before the next stud. Measure each gap before you cut.",
        "Red dots on the next page mark the ends where the stud is blocked: use toe-screws.",
    ]
    m.picture_page(5, "Build the left wall", "Stud by stud, between the corner studs of the front and back walls.", left_parts, so_far(5), (-60, 20), upright, screws_for(5))
    m.frame_page(5, "Left", ["The lower blocks carry the ends of the lower bench, the row above those of the upper bench. Their height matters: measure from the level line."])
    right_parts = step(6, "Build the right wall", m.frame("Right"))
    m.picture_page(6, "Build the right wall", "Like the left wall, with the air outlet at the bottom.", right_parts, so_far(6), (-122, 20), upright + ["Frame the air outlet near the back corner with the short post and the head."], screws_for(6))
    page, drawing = m.frame_page(6, "Right", ["The lowest block carries the step beside the door.", "The air outlet is the opening between the stud and the short post: 207 x 100 mm in the frame."])
    drawing.callout(1275, 115, "air outlet", (-22, 12))
    front = step(7, "Build the front wall", m.frame("Front"))
    m.picture_page(7, "Build the front wall", "With the door opening, the two studs for the heater and the air inlet.", front, so_far(7), (-60, 20), [
        "! The two studs of the heater stand exactly 116 mm apart, centre to centre. Check this with the bracket of the heater before you fix them.",
        "Screw the heater studs and their two blocks together before you stand them up. There is no bottom rail between them: that is the air inlet.",
        "Stand up the corner studs and screw the end studs of the side walls to them.",
        "Screw the door header and the trimmer between two door posts on the floor, then stand this frame up. Only now add the second post on the hinge side and screw the two together along their whole height.",
        f"Keep the door opening {number(door['width'])} mm wide from top to bottom: screw a spacer across its foot until the door is in.",
        "Work from left to right: fit the rails and noggings of each bay before the next stud.",
    ], screws_for(7))
    page, drawing = m.frame_page(7, "Front", ["Behind the heater guard there are two extra noggings.", "The trimmer stands on edge, flush with the inside of the posts."])
    drawing.dim_h(*opening, 1000)
    drawing.callout(296.5, 55, "air inlet", (-11.4, 24))

    side_braces = [find(m.PARTS, f"{s} wall brace") for s in ("Left", "Right")]
    step(8, "Brace the side walls", side_braces)
    page = m.page_of("Brace the side walls", "Seen from outside. One board per wall, let into the studs, from the bottom at the back to the top at the front.", 8)
    for index, (side, brace) in enumerate(zip(("Left", "Right"), side_braces)):
        parts = m.frame(side)
        drawing = Drawing(page, (8 + index * 102, 11, 101, 178), OUTSIDE[side], parts + [brace], [brace], margins=(13, 8, 13, 6), caption=f"{side} wall")
        brace_dimensions(m, drawing, brace, OUTSIDE[side])
    y = m.parts_table(page, 186, side_braces)
    y = page.heading(PANEL[0], y, "What to do")
    page.steps(PANEL[0], y, PANEL[1], [
        "Make each wall upright and square first: check with a long level and compare the diagonals.",
        "Hold the brace against the studs, corner to corner, and mark both edges on everything it crosses.",
        "Saw and chisel the notches 19 mm deep and lay the brace in flush. Two screws 5 x 60 mm at each crossing, four at each end: " + f"{sum(j.count for j in table if j.step == 8)} in all.",
        "The front wall needs no brace: the other walls and the plates hold it.",
        "Check again that the door opening has the same width at the top and at the bottom.",
    ], size=7.2)

    # ------------------------------------------------------------ 9 ceiling
    joists = step(9, "Fit the ceiling joists", group("CeilingFraming"))
    m.picture_page(9, "Fit the ceiling joists", "Seven joists from front to back, under the pipes.", joists, [p for p in so_far(9) if p["group"] != "CeilingPlates" and "membrane" not in p["name"]], (-60, 34), [
        f"Mark the underside of the joists on the studs: {number(joists[0]['low'][2])} mm.",
        "Screw the first and the last joist to the studs of the side walls.",
        "Put an angle bracket under each end of the other five, on the stud, and one toe-screw from above. They must be no longer than 60 mm, or they are in the way of the battens.",
        "The joist over the door has no stud below its front end: screw it on from outside, through the trimmer.",
        "! Check that the lowest pipe has about 20 mm of air above the joists.",
    ], ["9 angle brackets 60 x 60 x 40 mm"] + screws_for(9))
    page = m.page_of("Ceiling joists: positions", "Seen from above; the ceiling plates are left out. 0 is the left end of the front frame.", 9)
    context = [p for p in so_far(9) if p["group"] in ("Framing",)]
    drawing = Drawing(page, DRAW, PLAN, context + joists, joists, margins=(8, 8, 16, 16))
    drawing.run_h([p["low"][0] for p in joists], zero=x0)
    drawing.dim_v(joists[0]["low"][1], joists[0]["high"][1], drawing.u1 + 6 * drawing.mm, extend=joists[-1]["high"][0])
    m.tag_parts(drawing, joists, at=0.35)
    for a, b in zip(joists, joists[1:]):
        drawing.dim_h(a["high"][0], b["low"][0], 1000)
    m.side_panel(page, 186, None, "0 = left end of the front frame", ["The joists stand on edge, 74 mm high.", "Each joist except the outer two lines up with a stud at the back, and with a stud or the trimmer at the front."], [(f"*{number(joists[0]['low'][2])}", "underside of the joists", ""), (f"*{number(joists[0]['high'][2])}", "top of the joists", "")], "Heights")

    # ------------------------------------------------------------ 10 cables
    step(10, "Prepare the cables", [])
    unit, panel_box, sensor = find(m.PARTS, "Heater power unit"), find(m.PARTS, "Heater control panel"), find(m.PARTS, "Heater temperature sensor")
    supply, controller, remote = find(m.PARTS, "Light power supply"), find(m.PARTS, "Light controller"), find(m.PARTS, "Light remote control")
    strip = find(m.PARTS, "Backrest light left run")
    hole_height = find(m.PARTS, "Backrest light lower run")["low"][2] + 2
    first = "The electrician decides the final positions, cables and fuses. Do this before the walls are closed."
    page = m.page_of("Prepare the cables: left and front wall", first, 10)
    for side, items in (("Left", [(unit, "Fenix power unit")]), ("Front", [(panel_box, "Fenix panel"), (remote, "light remote"), (sensor, "temperature sensor, inside")]), ("Back", [(supply, "light power supply"), (controller, "light controller")])):
        if side == "Back":
            page = m.page_of("Prepare the cables: back wall", "Seen from outside. Do this before the wall with the pipes becomes hard to reach.", 10)
        view = OUTSIDE[side]
        parts = m.frame(side)
        along = 0 if side != "Left" else 1
        start = min(p["low"][along] for p in parts)
        zero = view.project([[start, start, 0]])[0][0]
        area = {"Left": (7, 60, 84, 129), "Front": (91, 60, 112, 129), "Back": DRAW}[side]
        drawing = Drawing(page, area, view, parts, parts, margins=(9, 3, 16, 14) if side != "Front" else (14, 3, 6, 14), caption=f"{side} wall, outside", zero=zero)
        us, vs = [], []
        for part, label in items:
            r = view.rectangle(part)
            drawing.outline(*r, lw=1.1, style="-", fill="#ffd9d5")
            us += [r[0], r[2]]
            vs += [r[1], r[3]]
            above = label in ("Fenix panel", "light power supply", "temperature sensor, inside", "Fenix power unit")
            drawing.callout((r[0] + r[2]) / 2, r[3] if above else r[1], label, ({"Back": -14, "Front": 3}.get(side, 0), 9 if above else -9), size=5.8)
        if side == "Back":
            centre = -(strip["low"][0] + strip["high"][0]) / 2
            drawing.outline(centre - 12, hole_height - 12, centre + 12, hole_height + 12, style="-", fill="#ffd9d5")
            drawing.callout(centre, hole_height, "hole for the strip cable", (-15, -9), size=5.8)
            us.append(centre)
            vs.append(hole_height)
        drawing.run_h(us)
        drawing.run_v(vs, left=side == "Front")
        if side == "Front":
            y = page.heading(9, 55, "Cable routes")
            page.steps(9, y, 92, [
                "400 V supply: along the ceiling of the room beside the insulated pipes, then down inside the front bay of the left wall, between the wool and the outside boards, to the power unit. In conduit, through a hole in the nogging.",
                "Heater: a short cable from the power unit, round the front left corner. Only the heat-resistant type that the manual asks for.",
            ], size=6.8)
            page.steps(108, y, 92, [
                "Control panel: data cable, at most 5 m. Temperature sensor: at most 4 m, kept apart from the mains cables.",
                "Take a photo of every wall with a tape measure in it before you close it.",
            ], size=6.8, first=3)
            m.side_panel(page, 186, None, "0 = the front corner of the left wall, and the left end of the front wall", [
                "! Call the electrician before this step. The supply needs its own fuse and a switch that disconnects all poles.",
                "! No cable may run through the foil except at the heater, the sensor and the LED strip. Seal each of these with aluminium tape.",
                "The power unit is heavy and hangs where there are only boards. Screw a spare piece of 44 x 74 mm between the two studs behind it, at the height of its screw holes.",
                "The panel goes between two studs, so its cable can go straight into the wall. The light remote can be screwed on anywhere.",
            ])
    m.side_panel(page, 186, "back outside", "0 = the end behind the heater side; it is on the right in this view", [
        "The boxes of the light are screwed to the two corner studs behind the sauna. You reach them through a removable piece of the left side boards.",
        "230 V comes from the light output of the power unit: in conduit through the studs of the left wall, about 30 mm from their outer face.",
        "The cable of the LED strip goes straight out through the back wall, beside the stud.",
    ])

    # ------------------------------------------------------------ 11 outside boards
    outside = step(11, "Fit the outside boards", [p for p in group("ExternalCladding") if "membrane" not in p["name"]] + select(lambda p: "closure batten" in p["name"]))
    page = m.picture_page(11, "Fit the outside boards", "Left, right and front. The back wall keeps its membrane.", outside, so_far(11), (-60, 20), [
        "Screw the battens to the wall with the pipes, with dowels, in line with the outer face of the frame. They hold the free ends of the side boards.",
        "Mark the height of every board on the studs first: the next pages give the lower edges.",
        "Start at the top, groove down. Put a clip on the lip of the groove at every stud, then push the tongue of the next board in from below. Screw the first and the last board.",
        "Check every fifth board with a level. Trim the lowest boards to follow the floor.",
        "Cut the two boards on the left round the water pipes.",
        "Behind the corner stud on the left, join two boards so that their last 250 mm can be unscrewed. This is the way to the light controls.",
    ], ["About 570 clips C 4 with screws 3 x 20 mm", "12 dowels 6 x 30 mm"] + screws_for(11))
    lefts, rights, fronts = ([p for p in outside if p["name"].startswith(s) and "closure" not in p["name"]] for s in ("Left", "Right", "Front"))
    for side, parts in (("Left", lefts), ("Right", rights)):
        page = m.page_of(f"Outside boards: {side.lower()} wall", "Seen from outside. The numbers at the side are the heights of the lower edges; every board covers 111 mm.", 11)
        drawing = m.board_drawing(page, DRAW, side, OUTSIDE[side], parts, [], "", margins=(14, 12, 14, 8))
        drawing.dim_h(drawing.u0, drawing.u1, drawing.v0 - 5 * drawing.mm, extend=drawing.v0)
        if side == "Left":
            slot = [p for p in parts if "beside slot" in p["name"]]
            a = OUTSIDE["Left"].rectangle(slot[0])
            edges = sorted(slot, key=lambda p: p["low"][2])
            slots = [(p["high"][2], q["low"][2]) for p, q in zip(edges, edges[1:]) if q["low"][2] - p["high"][2] > 1]
            for (low, high), shift in zip(slots, (-4, 4)):
                drawing.callout((a[0] + a[2]) / 2, (low + high) / 2, f"slot for a pipe: {number(a[2] - a[0])} deep, {number(low)} to {number(high)} high", (38, shift))
        else:
            drawing.callout(1276, 114, "air outlet 205 x 100: from 64 to 164 high,\n491 from the back end of the boards", (-26, 12))
        y = m.parts_table(page, 186, parts)
        m.side_panel_notes(page, y, ["The boards start at the front edge of the frame and run past the sauna to the wall with the pipes. The front boards cover their front ends."] + (["The two slots for the pipes are open towards the wall, so the boards can be taken off.", "The last 250 mm of the two boards at the height of the light controls must come off separately: saw them over the corner stud. See step 10 for the height."] if side == "Left" else ["Saw out the air outlet from inside, along the wooden frame."]) + ["Leave 20 mm open at the top and at the bottom: this airs the space behind the sauna."])
    page = m.page_of("Outside boards: front wall", "Seen from outside. The numbers at the side are the heights of the lower edges; every board covers 111 mm.", 11)
    drawing = m.board_drawing(page, DRAW, "Front", OUTSIDE["Front"], fronts, [], "", margins=(14, 12, 14, 12))
    drawing.dim_h(drawing.u0, opening[0], drawing.v0 - 5 * drawing.mm, extend=drawing.v0)
    drawing.dim_h(*opening, drawing.v0 - 5 * drawing.mm)
    drawing.dim_h(opening[1], drawing.u1, drawing.v0 - 5 * drawing.mm, extend=drawing.v0)
    drawing.dim_h(1181.5, 1436.5, 2200)
    drawing.dim_v(2130, 2260, 1380)
    drawing.dim_v(20, 1900, 1200)
    plates_cut = [(1653, 42, 1725, 148), (1653, 1789, 1725, 1895)]
    for low in plates_cut:
        drawing.outline(*low)
        drawing.callout(1725, (low[1] + low[3]) / 2, f"cut out {number(low[2] - low[0])} x {number(low[3] - low[1])}\nfrom {number(low[1])} to {number(low[3])} high", (-24, 0))
    y = m.parts_table(page, 186, fronts)
    m.side_panel_notes(page, y, ["The front boards reach 14 mm past the frame at both ends and cover the side boards.", "The two cut-outs beside the door are for the plates of the hinges. Cut them only when you have the hinges in your hand.", "The notch at the top goes round the water pipes.", "P3 is a strip of only 7 mm above the door. You can leave it out and cover the gap with a flat strip of trim.", "The air inlet is 68 mm wide and 95 mm high from height 0; it starts 388.5 mm from the left end."])

    # ------------------------------------------------------------ 12 wool
    wool = step(12, "Fill in the mineral wool", group("Insulation"))
    inner = [p for p in so_far(12) if p["group"] not in ("ExternalCladding", "CeilingPlates")]
    m.picture_page(12, "Fill in the mineral wool", "From inside. Front wall, right wall and ceiling are left out of the picture.", m.without(wool, "Front", "Right", "Top"), m.without(inner, "Front", "Right", "Top"), (-58, 28), [
        "! Wear gloves, a dust mask and long sleeves.",
        "The slabs are 1000 x 625 mm. Cut strips straight across the slab, 10 mm wider than the bay, and stack them in it. Every strip is 625 mm high.",
        "Mix wide and narrow bays on one slab: 355 + 355 + 269 mm, 350 + 350 + 298 mm, or three of 254 mm. Cut the widest strips first and keep offcuts over 80 mm for the gaps at the corners and between the heater studs.",
        "Above the noggings two strips fill the height. Below them use one strip and a shorter piece, cut 10 mm higher than what is left.",
        "Press the strips tightly against each other and the wood, without gaps.",
        "The wool is 70 mm thick and the studs 74 mm: push it to the outside. Behind the braces it is squeezed, not cut.",
        "Lay cables and conduits between the wool and the outside boards, never on the inside.",
        "Above the joists, add a second layer up to the concrete, on both sides of the pipes.",
        "Line the channel of the pipes with breathable membrane. Keep it open at the front and at the back.",
    ], ["Mineral wool 70 mm, about 16 m², and 80 mm, about 3 m²", "Rest of the breathable membrane"], table=False)
    m.insulation_page(12, ("Back", "Front"))
    m.insulation_page(12, ("Left", "Right"))
    page = m.page_of("Mineral wool: ceiling", "Seen from above. The fields between the joists; a second layer lies on top.", 12)
    between = [p for p in wool if p["name"].startswith("Ceiling insulation")]
    above = [p for p in wool if p["name"].startswith("Ceiling upper")]
    drawing = Drawing(page, DRAW, PLAN, [p for p in so_far(12) if p["group"] == "Framing"] + joists + between, between, margins=(6, 6, 6, 6))
    for part in between:
        r = PLAN.rectangle(part)
        drawing.text((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, f"{number(r[2] - r[0])} x {number(r[3] - r[1])}", size=7, colour=m.INK, rotation=90, box=False)
    for part in above:
        r = PLAN.rectangle(part)
        drawing.outline(*r)
        drawing.text((r[0] + r[2]) / 2, r[1] + 190, f"second layer {number(r[2] - r[0])} x {number(r[3] - r[1])}\n{number(part['high'][2] - part['low'][2])} high", size=6.6, colour=m.RED)
    m.side_panel(page, 186, None, "Sizes are width x length of the gaps", ["First layer: 70 mm wool between the joists.", "Second layer, red: 80 mm wool and leftovers of the 70 mm, up to the concrete.", "Leave the channel between the two red fields empty: the pipes run there.", "The foil and the battens will hold the wool. Until then, a few strings stapled across the joists help."])

    # ------------------------------------------------------------ 13 foil
    foil = step(13, "Close everything with foil", [p for p in group("Foil")])
    m.picture_page(13, "Close everything with foil", "From inside, shiny side towards you. Front wall, right wall and ceiling are left out of the picture.", m.without(foil, "Front", "Right", "Top"), m.without(inner + wool, "Front", "Right", "Top"), (-58, 28), [
        "Start with the ceiling. Let the foil hang down about 100 mm on all walls.",
        "Hang the walls from top to bottom or all round, overlapping by 100 mm. Staple only where a batten will cover it.",
        "Tape every seam, every corner and every staple that stays visible with aluminium tape. Warm air that gets through here makes the wool wet.",
        "Fold the foil into the two air openings and tape it to their wooden frames.",
        "At the door, fold it round the posts and the header.",
        "Tape tightly round the cables of the heater, the sensor and the LED strip.",
        "Mark the centre of every stud on the foil: you need them for the battens, the benches and the backrest.",
        "! Take photos with a tape measure before you go on.",
    ], ["Aluminium foil, about 19 m² plus overlaps", "Aluminium tape, up to 30 m; staples"])

    # ------------------------------------------------------------ 14 battens
    battens = step(14, "Screw on the battens", [p for p in group("Battens") if "closure" not in p["name"]])
    m.picture_page(14, "Screw on the battens", "They leave 24 mm of air between the foil and the boards.", m.without(battens, "Front", "Right", "Top"), m.without(so_far(14), "Front", "Right", "Top"), (-58, 28), [
        "Screw the battens upright onto the studs, one screw about every 400 mm. They start 20 mm above height 0 and end 20 mm below the ceiling.",
        "The wide battens belong in the corners of the side walls.",
        "The battens of the ceiling run from left to right, across the joists.",
        "Frame the two air openings with the short pieces.",
        "Two battens carry the heater and one short batten carries the heater guard. Screw these on especially well.",
        "Screw the nine short packing pieces onto the blocks for the benches, at the height shown. The long screws of the bench supports go through them.",
        "Hold a long level across the battens and pack out low ones.",
    ], screws_for(14), table=False)
    m.batten_page(14, ("Back", "Front"))
    m.batten_page(14, ("Left", "Right"))
    page = m.page_of("Battens: ceiling", "Seen from above. 0 is the foil on the front wall.", 14)
    top = [p for p in battens if m.side_of(p) == "Top"]
    drawing = Drawing(page, DRAW, PLAN, joists + top, top, margins=(14, 8, 8, 8), bounds=(-38, -38, W + 38, D + 38))
    drawing.run_v([p["low"][1] for p in top], zero=-38)
    m.tag_parts(drawing, top)
    y = m.parts_table(page, 186, battens)
    m.side_panel_notes(page, y, [f"The ceiling battens lie under the joists, {number(top[0]['low'][2])} to {number(top[0]['high'][2])} mm high, and end 20 mm before the foil.", "This list covers all battens of step 14."])

    # ------------------------------------------------------------ 15 inside boards
    lining = step(15, "Fit the inside boards", group("InternalCladding"))
    m.picture_page(15, "Fit the inside boards", "Ceiling first, then the walls. Front wall, right wall and ceiling are left out of the picture.", m.without(lining, "Front", "Right", "Top"), m.without([p for p in so_far(15) if p["group"] not in ("ExternalCladding",)], "Front", "Right", "Top"), (-58, 28), [
        "Let the boards dry in the heated basement for some days. Keep those without loose knots or resin for the inside.",
        "Ceiling: start at the left, 48 mm from the foil. That is 10 mm inside the later face of the wall boards. Saw the last board narrower.",
        "Walls: mark all lower edges first. Start at the top, 10 mm under the ceiling, with the sawn board, groove down.",
        "Put a stainless clip on the lip of the groove at every batten, then push in the tongue of the next board from below. Screw the first and last boards where trim will cover the screws.",
        "Leave 10 mm free in every corner, so that the wood can swell and the air can move.",
        "Cut out the two air openings. Pull the cables of the heater, the sensor and the LED strip through.",
        "! Untreated wood only: no varnish, oil or wood preservative inside.",
    ], ["About 560 stainless clips V2A C 4"] + screws_for(15), table=False)
    for walls in (("Back", "Front"), ("Left", "Right")):
        page = m.page_of("Inside boards: " + " and ".join(w.lower() for w in walls) + " wall", "Seen from inside. The numbers at the side are the heights of the lower edges; every board covers 111 mm.", 15)
        width = DRAW[2] / 2 + 38
        for index, side in enumerate(walls):
            parts = [p for p in lining if p["name"].startswith(side)]
            view = INSIDE[side]
            drawing = m.board_drawing(page, (8 + index * (width + 2), 11, width, 177), side, view, parts, [], f"{side} wall", margins=(13, 12, 8, 6))
            d = drawing.mm
            if side == "Front":
                a, b = sorted(-x for x in opening)
                drawing.dim_h(drawing.u0, a, drawing.v0 - 5 * d, extend=drawing.v0)
                drawing.dim_h(a, b, drawing.v0 - 5 * d)
                drawing.dim_h(b, drawing.u1, drawing.v0 - 5 * d, extend=drawing.v0)
                drawing.dim_v(20, 1900, -1303)
                drawing.callout(-296.5, 60, "air inlet 68 x 75,\n252.5 from the end\nof the boards", (5, 15), size=5.6)
            else:
                drawing.dim_h(drawing.u0, drawing.u1, drawing.v0 - 5 * d, extend=drawing.v0)
            if side == "Right":
                drawing.callout(-1276, 114, "air outlet 205 x 100,\n64 above height 0, 160 from\nthe end of the boards", (4, 14), size=5.6)
    page = m.page_of("Inside boards: ceiling", "Seen from above. 0 is the left inside face of the wall boards; the boards run from front to back.", 15)
    top = [p for p in lining if m.side_of(p) == "Top"]
    drawing = Drawing(page, DRAW, PLAN, top, top, margins=(16, 8, 8, 16))
    drawing.run_h([p["low"][0] for p in top], zero=0)
    drawing.dim_v(drawing.v0, drawing.v1, drawing.u0 - 7 * drawing.mm, extend=drawing.u0)
    for part in top:
        drawing.tag((part["low"][0] + part["high"][0]) / 2, D / 2, part["code"])
    y = m.parts_table(page, 186, lining)
    m.side_panel_notes(page, y, [f"The underside of the finished ceiling is {number(H)} mm high.", "This list covers all boards of step 15.", "P6 is a strip of only 7 mm above the door. You can leave it out: the door stop and a flat strip of trim cover the gap."])

    # ------------------------------------------------------------ 16 door
    door_pages(m, step, so_far, opening)

    # ------------------------------------------------------------ 17 heater
    fittings = step(17, "Hang the heater and the controls", group("Heater") + [supply, controller, remote])
    shown = [p for p in so_far(17) if p["group"] in ("InternalCladding", "Battens", "Door") or "Door" in p["name"]]
    m.picture_page(17, "Hang the heater and the controls", "Seen from the bench side; back wall, right wall and ceiling are left out.", m.without(fittings, "Back"), m.without(shown, "Back", "Right", "Top"), (62, 24), [
        "! The electrician connects the heater, the power unit, the sensor and the light.",
        "Screw the bracket of the heater through the boards and battens into the two heater studs.",
        "Hang the heater and check the distances on the next page with its own manual. At least 100 mm must stay free under it.",
        "Screw the temperature sensor to the wall, above the middle of the heater.",
        "Screw the power unit to the outside of the left wall, and the panel and the light remote beside the door.",
        "Screw the power supply and the controller of the light to the corner studs behind the sauna.",
        "Rinse the stones and stack them loosely, so that air can pass.",
    ], ["Heater with bracket, sensor, power unit and panel", "60 kg of stones, 5 to 10 cm", "Screws from the heater's manual"])
    page = m.page_of("Heater: position", "Seen from inside, looking at the front wall. 0 is the finished inside face of the left wall, on the right here.", 17)
    stove = find(m.PARTS, "Harvia Spirit SP60FC")
    front_lining = [p for p in lining if p["name"].startswith("Front")]
    drawing = Drawing(page, DRAW, INSIDE["Front"], front_lining + [stove, sensor], [stove, sensor], margins=(8, 8, 18, 16), bounds=(-1000, 0, 0, H))
    bracket, bottom = heater["bracket"], heater["bottom_height"]
    uprights = [(p["low"][0] + p["high"][0]) / 2 for p in m.PARTS if p["name"].startswith("Heater mounting batten")]
    screws = [(x, bottom + bracket[k]) for x in uprights for k in ("lower_screw", "upper_screw")]
    for x, z in screws:
        drawing.ax.plot(-x, z, "x", color=m.RED, ms=6, mew=1.3, zorder=9)
    drawing.run_h([-stove["low"][0], -stove["high"][0], -(sensor["low"][0] + sensor["high"][0]) / 2] + [-x for x in uprights], zero=0)
    drawing.run_v([stove["low"][2], stove["high"][2], sensor["low"][2], sensor["high"][2]] + [z for _, z in screws], left=False)
    drawing.callout(-screws[1][0], screws[1][1], "bracket screws", (-22, 8))
    clear = heater["side_clearance"]
    drawing.outline(-stove["high"][0] - clear, stove["low"][2], -stove["low"][0] + clear, stove["high"][2] + heater["ceiling_clearance"])
    drawing.callout(-stove["high"][0] - clear, 1400, f"no benches, rails or trim\ninside this line: {clear} mm beside the heater,\n{heater['ceiling_clearance']} mm above it", (-24, 0), colour=m.RED)
    m.side_panel(page, 186, "front inside", "0 = finished face of the left wall", [
        f"! Keep {heater['front_clearance']} mm free in front of the heater as well, and at least {heater['floor_clearance_range'][0]} mm below it.",
        "! The sizes of the bracket come from the American manual. Check them with the parts in your hand.",
        "The heater hangs on the two studs, not on the boards.",
    ], [(f"*{number(bottom)}", "underside of the heater", ""), (f"*{number(screws[0][1])}", "lower bracket screws", ""), (f"*{number(screws[1][1])}", "upper bracket screws", ""), (f"*{number(stove['high'][2])}", "top of the heater", ""), (f"*{number(sensor['high'][2])}", "top of the sensor", "")], "Heights")

    # ------------------------------------------------------------ 18 to 21 benches
    cabin = [p for p in lining]
    upper = step(18, "Build the upper bench", select(lambda p: p["name"].startswith("Upper") and p["group"] == "Benches"))
    bench_pages(m, 18, "upper", upper, so_far, [
        f"Mark the underside of the wall supports: {number(find(upper, 'Upper rear wall ledger')['low'][2])} mm above height 0, on the back wall and both side walls. The blocks are behind them.",
        "Screw the three wall supports on: one screw at every stud, two at every packing piece. Everywhere else there is only air behind the boards.",
        "! The supports are 74 mm deep, and 38 mm of boards and battens follow. Use the screws 8 x 180 mm and pre-drill 5 mm. They carry the whole bench.",
        "Put the frame together on the supports: long rails at the front and back, five cross rails between them. Screw it to the supports.",
        "Screw the trim to the front rail from behind.",
        "Lay the boards with 12 mm gaps. Start with the front one: it covers the trim. The narrow strip goes to the back.",
        "Screw the boards on from below: drill a 10 mm hole 35 mm deep into the rail, then a 5 x 60 mm screw holds 21 mm in the board.",
    ])
    rest = step(19, "Fit the backrest and its light", select(lambda p: p["name"].startswith("Backrest")))
    backrest_pages(m, rest, so_far)
    lower = step(20, "Build the lower bench", select(lambda p: p["name"].startswith("Lower") and p["group"] == "Benches"))
    bench_pages(m, 20, "lower", lower, so_far, [
        f"Mark the underside of the two wall supports: {number(find(lower, 'Lower left wall ledger')['low'][2])} mm above height 0. They start {number(D - 1034)} mm from the back wall.",
        "Screw them on like those of the upper bench: one screw at the stud, two at each packing piece.",
        "Put the frame together on the supports and screw it to them.",
        "This bench spans the whole width between its two side supports. With three people on it, the long rails bend by about 8 mm, by a simple calculation. If it feels too springy, add a post under the middle of each rail.",
        "Lay the boards with 12 mm gaps and screw them on from below, as on the upper bench.",
        "Round all front edges and sand the boards.",
    ])
    stair = step(21, "Build the step", select(lambda p: p["name"].startswith("Step") and p["group"] == "Benches"))
    m.picture_page(21, "Build the step", "In the corner to the right of the door. Front wall and left wall are left out.", stair, m.without([p for p in cabin + lower + upper], "Front", "Left", "Top"), (-128, 26), [
        "Screw the wall support to the right wall: two screws at the packing piece, one at the second stud.",
        "Put the frame together and rest it on the support.",
        "Hold the legs beside the frame, level it, and cut each leg to the floor, less 20 mm for the pad.",
        "Seal the lower ends of the legs and stand them on rubber pads.",
        "Screw on the boards from below, then the trim from behind, through the cross rail. Round its top edge.",
        "Check that the door opening stays completely free.",
    ], screws_for(21) + ["2 rubber pads, 2 layers of 10 mm each"])
    page = m.page_of("Step: sizes and positions", "Left: seen from above. Right: seen from the door, looking at the right wall.", 21)
    drawing = Drawing(page, (8, 11, 100, 178), PLAN, stair, stair, margins=(14, 14, 14, 16), caption="From above", bounds=(1653, 0, W, 434))
    drawing.run_h([1664, 1692], zero=W)
    drawing.run_v([p["low"][1] for p in stair if "board" in p["name"]] + [422], zero=0)
    for part in stair:
        if "board" in part["name"] or "trim" in part["name"]:
            r = PLAN.rectangle(part)
            drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"])
    drawing.text((1653 + W) / 2, -45, "front wall", colour=m.INK, size=7)
    drawing.text((1653 + W) / 2, 434 + 35, "", colour=m.INK)
    drawing.text(W + 45, 217, "right wall", colour=m.INK, size=7, rotation=90)
    view = INSIDE["Right"]
    bare = [p for p in stair if "trim" not in p["name"]]
    drawing = Drawing(page, (109, 11, 100, 178), view, bare, bare, margins=(16, 14, 14, 16), caption="From the door, without the trim", bounds=(-434, 0, 0, 275))
    drawing.run_h([-26, -422], zero=0)
    drawing.run_v([129, 173, 247, 275], left=True)
    for name in ("Step front leg", "Step rear leg", "Step wall ledger", "Step free cross rail", "Step top board 01"):
        r = view.rectangle(find(stair, name))
        drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, find(stair, name)["code"])
    y = m.parts_table(page, 186, stair)
    m.side_panel_notes(page, y, ["From above: 0 is the finished face of the right wall, and of the front wall.", "From the door: 0 is the front wall, on the right.", "The wall support lies flat, 44 mm high and 74 mm deep.", "The trim covers the ends of the boards, flush with their top."])

    # ------------------------------------------------------------ 22 guard
    guard = step(22, "Build the heater guard", group("HeaterGuard"))
    m.picture_page(22, "Build the heater guard", "Make it last. Seen from the bench side; back wall and right wall are left out.", guard, m.without(cabin, "Back", "Right", "Top") + [stove, sensor], (52, 26), [
        "! First check the safety distances in the manual that came with the heater. The wood starts exactly at this limit.",
        "Saw the rails from bench boards, two strips from each, and round their edges.",
        "Screw one upright to the left wall, into the stud, and one to the front wall, into the short batten and the two noggings.",
        "Screw the five short rails to the front wall upright and to the loose upright at the corner, flat on the outside.",
        "Screw on the five long rails. They cover the ends of the short ones.",
        "The guard does not touch the floor and is not a seat.",
    ], screws_for(22))
    page = m.page_of("Heater guard: sizes and positions", "Left: seen from the benches. Right: seen from the door.", 22)
    for index, (view, caption, low, high, zero) in enumerate(((INSIDE["Front"], "From the benches", 0, 621, 0), (OUTSIDE["Right"], "From the door", 0, 423, 0))):
        rect = (8 + index * 108, 11, (107, 95)[index], 178)
        drawing = Drawing(page, rect, view, guard + [stove], guard, margins=(14, 8, 14, 20), caption=caption, bounds=(-621, 0, 0, 880) if index == 0 else (0, 0, 423, 880))
        if index == 0:
            drawing.run_h([-44, -549, -593, -621], zero=0)
            drawing.run_v(sorted({p["low"][2] for p in guard} | {800}), left=False)
        else:
            drawing.run_h([44, 351, 395, 423], zero=0)
            drawing.run_v(sorted({p["low"][2] for p in guard} | {800}), left=True)
        for part in guard:
            r = view.rectangle(part)
            visible = ("front rail" in part["name"]) if index == 0 else ("door-side rail" in part["name"])
            if visible:
                drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"])
        wall_name = ("left wall", "front wall")[index]
        drawing.text(0 + (4 if index == 0 else -4) * drawing.mm * 1.8, 60, wall_name, colour=m.INK, size=7, rotation=90)
    y = m.parts_table(page, 186, guard)
    m.side_panel_notes(page, y, ["0 is the finished face of the left wall (left drawing) and of the front wall (right drawing).", "The uprights are 620 mm long and hang 180 mm above height 0.", "The uprights stand beside the safety zone; only the front rails are in front of the heater.", "The guard must not be higher than the heater."])

    # ------------------------------------------------------------ 23 check
    step(23, "Check and heat up", [])
    page = m.page_of("Check and heat up", "Before the first sauna", 23)
    Drawing(page, DRAW, View.around(-52, 28), hidden, hidden, margins=(4, 4, 4, 4))
    y = page.heading(PANEL[0], 186, "Check")
    page.steps(PANEL[0], y, PANEL[1], [
        "! The electrician has tested the heater, its safety cut-out, the sensor, the light and the protective conductor, and has given you a record.",
        "The door opens with a light push from inside, every time. There is no lock.",
        "The distances between the heater and all wood are those in its manual. Nothing hangs above it.",
        "Sit and stand on the benches and the step, in the middle too.",
        "Both air openings are free. Never close the openings and the gap at the floor at the same time while the heater is on.",
        "No screw head is where skin can touch it. Metal gets very hot.",
        "Heat the empty sauna to 90 °C for about an hour with the door a little open. It smells of new wood and of the heater at first.",
        "Let it cool down, then look for warm or damp places on the outside and at the back.",
        "Tighten all screws after a few weeks: the wood shrinks.",
        "Air the basement after every sauna and leave the door of the sauna open.",
    ], size=7.3)
    CONTENTS[:] = contents


def cutting_pages(m):
    """Cutting lists by timber, and cutting plans that fit the timber on the shopping list."""
    counted = [p for p in m.PARTS if p["code"]]
    pieces = {key: [] for key in m.STOCK}
    for part in counted:
        letter = part["code"][0]
        if part["section"] == "44x118":  # two pieces side by side
            pieces["F"].append((part["length"], part["code"]))
            pieces["K"].append((part["length"], part["code"]))
        elif letter in pieces:
            pieces[letter].append((part["length"], part["code"]))
    others = [p for p in counted if p["code"][0] == "Z"]
    strips = [p for p in others if p["section"] == "14x40"]
    for length, count in Counter((p["length"], p["code"]) for p in strips).items():
        pieces["P"] += [(length[0], "2 x " + length[1])] * ((count + 1) // 2)
    for length, count in Counter((p["length"], p["code"]) for p in others if p["section"] == "17.5x60").items():
        pieces["D"] += [length] * count
    plans = {key: m.pack(pieces[key], stock) for key, (_, stock) in m.STOCK.items()}

    def rows(letters, parts=counted):
        chosen = [p for p in parts if p["code"][0] in letters]
        return m.parts_rows(chosen)

    page = m.page_of("Cutting list: frame, benches and battens", "Cut the long pieces first. Studs and everything that stands on the floor: measure first, then cut.")
    columns = [("No.", 0, "left"), ("Qty", 12, "right"), ("What", 14, "left"), ("Section", 51, "left"), ("Length", 88, "right")]
    columns_short = [(t, o, a) for t, o, a in columns]
    timber = rows("F")
    half = (len(timber) + 1) // 2 + 3
    for x, title, chosen in ((9, "F: planed timber 44 x 74", timber[:half]), (105, "F, continued", timber[half:])):
        y = page.heading(x, 187, title)
        y = page.table(x, y, columns_short, chosen, size=6.5)
    for title, letters in (("B, W: battens 24 mm thick", "BW"),):
        y = page.heading(105, y - 1, title)
        y = page.table(105, y, columns_short, rows(letters), size=6.5)
    y = 187
    for title, letters in (("A, S: aspen", "AS"), ("K: timber 44 x 44", "K"), ("D: bracing boards", "D"), ("T: door stops", "T"), ("Z: other small parts", "Z")):
        y = page.heading(201, y, title)
        y = page.table(201, y, columns_short, rows(letters), size=6.5) - 1
    page.paragraph(201, y, 88, "Z: the strips of 14 x 40 mm are sawn from profile boards, the glass beads of 23 x 44 mm from leftovers of 44 x 74 mm, and the hinge bars from the fourth bracing board.", size=6.5)

    page = m.page_of("Cutting list: profile boards", "14 x 121 mm, used inside, outside and on the door. Every board covers 111 mm.")
    for x, title, groups in ((9, "Walls and ceiling, inside", ("InternalCladding",)), (105, "Outside", ("ExternalCladding",)), (201, "Door", ("Door",))):
        y = page.heading(x, 187, title)
        chosen = [p for p in counted if p["group"] in groups and p["code"][0] == "P"]
        y = page.table(x, y, [("No.", 0, "left"), ("Qty", 12, "right"), ("What", 14, "left"), ("Section", 36, "left"), ("Length", 88, "right")], rows("P", chosen), size=6.5)
    page.paragraph(201, y - 3, 88, "A number that appears in two lists is the same piece. \"Sawn to cover\" is the visible height: for the top board of a wall, measure the gap before you saw.", size=7)
    page.paragraph(201, y - 20, 88, "Put the best boards aside for the inside before you start cutting.", size=7)

    def plan_page(title, subtitle, blocks):
        page = m.page_of(title, subtitle)
        for x, y, width, key, height in blocks:
            name, stock = m.STOCK[key]
            bars, spare = plans[key]
            bought = ", ".join(f"{count} x {length / 1000:g} m" for length, count in sorted(stock.items()))
            left = ", ".join(f"{count} x {length / 1000:g} m" for length, count in sorted(spare.items()))
            y = page.heading(x, y, f"{name}: {bought}")
            page.paper.text(x + width, y + 4.0, f"left over: {left or 'none'}", size=6.4, ha="right", va="top", color="#555555")
            y = m.cut_bars(page, x, y, width, bars, max(stock), height=height)
            if y < 8:
                raise SystemExit(f"{title}: the cutting plan does not fit on the page")

    note = "One bar is one piece of timber; the hatched end is left over. The saw takes 4 mm at each cut. It is only one way to do it: longer studs for a sloping floor change the plan."
    plan_page("Cutting plan: timber 44 x 74 mm", note, [(9, 188, 279, "F", 4.0)])
    plan_page("Cutting plan: battens, aspen and small timber", note, [(9, 188, 135, "B", 4.4), (9, 84, 135, "W", 4.4), (9, 70, 135, "K", 4.4), (9, 48, 135, "D", 4.4), (9, 24, 135, "T", 4.4), (153, 188, 135, "A", 4.4), (153, 120, 135, "S", 4.4)])
    plan_page("Cutting plan: profile boards", note, [(9, 188, 279, "P", 4.0)])


def brace_dimensions(m, drawing, brace, view):
    """A brace goes from corner to corner; only the heights of its ends are needed."""
    r = view.rectangle(brace)
    points = view.project(brace["points"])
    at_top = points[points[:, 1] > r[3] - 1]
    top_right = at_top[:, 0].max() > (r[0] + r[2]) / 2
    drawing.run_v([r[1], r[3]], left=not top_right)
    drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, brace["code"])
    drawing.dim_h(r[0], r[2], drawing.v0 - 5 * drawing.mm, extend=drawing.v0)


def section(parts, height):
    """Parts cut at a height, seen from above."""
    result = []
    for part in parts:
        if part["low"][2] < height < part["high"][2]:
            piece = copy.copy(part)
            if "triangles" not in part:
                piece["high"] = [*part["high"][:2], height]
            result.append(piece)
    return result


def door_pages(m, step, so_far, opening):
    Drawing, number, find, OUTSIDE, PANEL = m.Drawing, m.number, m.find, m.OUTSIDE, m.PANEL
    door = m.P["door"]
    parts = step(16, "Build and hang the door", m.group("Door"))
    shell = [p for p in so_far(16) if p["group"] in ("ExternalCladding",) and "membrane" not in p["name"]]
    m.picture_page(16, "Build and hang the door", "The door opens outwards and closes against strips with a seal.", parts, shell, (-62, 16), [
        "! Have the hinges, the latch and the seal in your hand before you cut anything.",
        "Build the door frame lying flat and check both diagonals. Glue and screw the joints, through the uprights into the ends of the rails; pre-drill. Use straight, dry wood.",
        "Add the outside boards. They reach 8 mm past the frame.",
        "Turn the door over. Fill in the 44 mm wool, staple the foil on and tape it, then add the inside boards and the flat strips round the edge.",
        "Measure the window opening and only then order the glass. Lay it in with glazing tape and hold it with the beads.",
        "Screw on the bars and the hinges, and hang the door with 4 mm of air on both sides.",
        "Screw the strips of the door stop into the opening last, and push in the seal.",
        "Mount the latch and make its strike fit, so that a light push from inside opens the door.",
    ], ["Glass 340 x 520 x 8 mm, tempered; glazing tape", "Hinge set, roller latch, 4.4 m of seal, 2 handles", "44 mm wool, foil, tape, clips"] + screws_in(m, 16), table=False)

    frame = [p for p in parts if p["category"] == "Door frame member"]
    view = OUTSIDE["Front"]
    page = m.page_of("Door: frame and boards", "Heights on this page are measured from the lower edge of the door frame, not from the floor.", 16)
    low_x = min(p["low"][0] for p in frame)
    bottom = min(p["low"][2] for p in frame)
    glass = find(parts, "Door window glass")
    for index, (new, caption) in enumerate(((frame, "Frame"), ([p for p in parts if "outer board" in p["name"]], "Outside boards"), ([p for p in parts if "inner board" in p["name"] or "edge strip" in p["name"]], "Inside boards and strips"))):
        drawing = Drawing(page, (7 + (0, 76, 141)[index], 11, (76, 65, 65)[index], 178), view if index < 2 else OUTSIDE["Back"], new, new, margins=(13, 10, 8, 16) if index == 0 else (10, 10, 5, 16), caption=caption)
        v = drawing.view
        outlines = [v.rectangle(p) for p in new]
        if index == 0:
            drawing.run_h([r[k] for r in outlines for k in (0, 2)], zero=low_x)
            drawing.run_v([r[k] for r in outlines for k in (1, 3)], zero=bottom)
            m.tag_parts(drawing, new, at=0.35, minimum=6)
        else:
            zero = drawing.u0
            hole = (1153, 1140, 1453, 1620) if index == 1 else None
            if index == 1:
                drawing.run_h([hole[0], hole[2], drawing.u1], zero=zero)
                drawing.run_v([hole[1], hole[3], drawing.v1], zero=bottom)
            else:
                inner = [v.rectangle(p) for p in new if "window" in p["name"]]
                edges = sorted({round(r[k], 1) for r in inner for k in (0, 2)})
                drawing.run_h([edges[1], edges[2], drawing.u1], zero=zero)
                drawing.run_v([1117, 1643, drawing.v1], zero=bottom)
            for name, pieces in m.boards(new).items():
                for part in pieces:
                    if part["code"]:
                        r = v.rectangle(part)
                        drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"], size=5.0)
    y = m.parts_table(page, 186, parts)
    m.side_panel_notes(page, y, ["The bottom rail is a piece of 44 x 74 and one of 44 x 44 mm, side by side.", "The frame and the outside boards are seen from outside, the inside boards and strips from inside."])

    page = m.page_of("Door: hinges, stops and latch", "Cut through the closed door, seen from above. Outside is at the bottom, inside at the top.", 16)
    wall = [p for p in so_far(16) if p["group"] in ("Framing", "ExternalCladding", "InternalCladding", "Battens", "Insulation") and m.side_of(p) == "Front"]
    upper = section(parts + wall, 1300)
    new = [p for p in upper if p["group"] == "Door"]
    drawing = Drawing(page, (8, 102, 100, 87), m.PLAN, upper, new, bounds=(905, -135, 1165, 8), margins=(3, 14, 3, 10), caption="Latch side, at the height of the window")
    d = drawing.mm
    drawing.dim_h(953, 957, -135 - 3 * d, extend=-126, above=True)
    drawing.dim_h(957, 965, -135 - 8 * d, extend=-112, above=True)
    drawing.dim_h(953, 983, 8 + 3 * d, extend=-10)
    drawing.dim_h(965, 1039, -90)
    drawing.dim_v(-55, -10, 990, extend=983)
    drawing.callout(968, -50, "seal", (14, 9))
    drawing.callout(1135, -72, "glass", (0, 12))
    drawing.callout(930, -75, "door post", (0, 0))
    lower_cut = section(parts + wall, 106)
    drawing = Drawing(page, (109, 102, 100, 87), m.PLAN, lower_cut, [p for p in lower_cut if p["group"] == "Door"], bounds=(1500, -175, 1760, 8), margins=(3, 10, 3, 10), caption="Hinge side, at the lower hinge")
    drawing.callout(1697, -155, "pin", (14, -2))
    drawing.callout(1560, -146, "strap", (0, -8))
    drawing.callout(1530, -135, "bar", (-6, 9))
    drawing.dim_h(1649, 1653, 8 + 3 * drawing.mm, extend=-112, above=True)
    drawing.callout(1675, -75, "two posts", (0, 0))
    hardware = [p for p in parts if any(w in p["name"] for w in ("hinge", "latch b", "latch s", "latch r", "handle", "outer board"))]
    drawing = Drawing(page, (8, 11, 201, 89), view, hardware, [p for p in hardware if "board" not in p["name"]], bounds=(880, 0, 1740, 1900), margins=(18, 3, 18, 9), caption="Heights of the fittings, seen from outside")
    fittings = {n: view.rectangle(find(parts, n)) for n in ("Door hinge bar 1", "Door hinge bar 2", "Door latch base", "Door outer handle", "Door hinge 1 strap", "Door hinge 2 strap", "Door hinge 1 pin plate", "Door hinge 2 pin plate")}
    drawing.run_v([fittings[n][k] for n in ("Door latch base", "Door outer handle") for k in (1, 3)], left=True)
    drawing.run_v([(fittings[n][1] + fittings[n][3]) / 2 for n in ("Door hinge 1 strap", "Door hinge 2 strap")] + [fittings[n][k] for n in ("Door hinge 1 pin plate", "Door hinge 2 pin plate") for k in (1, 3)], left=False)
    drawing.callout(fittings["Door latch base"][0], 800, "roller latch", (-38, -6))
    drawing.callout(fittings["Door outer handle"][2], 1100, "handle", (-38, 6))
    drawing.callout(fittings["Door hinge 2 strap"][0] + 60, 1853, "middle of the strap", (-36, 0))
    drawing.callout(fittings["Door hinge 1 pin plate"][2], 95, "plate of the pin", (24, 12))
    y = page.heading(PANEL[0], 186, "Remarks")
    page.steps(PANEL[0], y, PANEL[1], [
        "These heights are measured from height 0, like in the rest of the manual.",
        f"The opening is {number(door['width'])} mm wide. The outside boards of the door leave 4 mm at each side, its frame 12 mm.",
        "Door stops: 30 x 45 mm strips at both sides and at the top, sawn from 34 x 54 mm. They get a step of 20 x 8 mm and a groove of 5 x 5 mm for the seal.",
        "The seal is 9.5 mm wide and should be pressed to about 7 mm. Fix the stops with slotted holes so that you can move them.",
        "The pin stands 43 mm off its plate and can be turned 15 mm in and out. That sets the pressure on the seal.",
        "The plates of the hinges sit directly on the timber, on the joint between the two posts. The bars pack the straps out to the pins: plane them to fit.",
        "The strike of the latch is a piece of hardwood with a slope of about 25 degrees. Make it flatter if the door is hard to push open: 30 to 50 N is right.",
        "! No lock and no catch that can jam. People must always get out by pushing.",
    ], size=7.1)


def bench_pages(m, number_, tier, parts, so_far, instructions):
    Drawing, number, PLAN, PANEL, D, W = m.Drawing, m.number, m.PLAN, m.PANEL, m.D, m.W
    cabin = [p for p in m.group("InternalCladding")] + [p for n in m.STEP_PARTS if 17 <= n < number_ for p in m.STEP_PARTS[n]]
    title = f"Build the {tier} bench"
    m.picture_page(number_, title, f"The top is {number(max(p['high'][2] for p in parts))} mm high. Front wall, right wall and ceiling are left out.", parts, m.without(cabin, "Front", "Right", "Top"), (-58, 26), instructions, screws_in(m, number_))
    page = m.page_of(f"{tier.capitalize()} bench: sizes and positions", "Above: the frame without the boards, seen from above. Below: seen from the right end. 0 is the finished face of the back wall, or of the left wall.", number_)
    boards = [p for p in parts if "board" in p["name"] or "fascia" in p["name"]]
    frame = [p for p in parts if p not in boards]
    drawing = Drawing(page, (8, 96, 203, 93), PLAN, frame, frame, margins=(16, 5, 16, 16), caption="Frame, seen from above", bounds=(0, min(p["low"][1] for p in parts), W, D))
    cross = [p for p in frame if "cross" in p["name"]]
    drawing.run_h([p["low"][0] for p in cross] + [W], zero=0)
    drawing.run_v(sorted({r[k] for r in map(PLAN.rectangle, [p for p in frame if "rail" in p["name"]]) for k in (1, 3)}), zero=D)
    m.tag_parts(drawing, [p for p in frame if "ledger" not in p["name"]], minimum=0)
    for part in frame:
        if "left wall ledger" in part["name"] or "right wall ledger" in part["name"]:
            r = PLAN.rectangle(part)
            drawing.tag(r[2] - 15 if "left" in part["name"] else r[0] + 15, (r[1] + r[3]) / 2, part["code"], (9 if "left" in part["name"] else -9, 5))
        elif "rear wall ledger" in part["name"]:
            r = PLAN.rectangle(part)
            drawing.tag(770, r[1] + 15, part["code"], (0, -6))
    view = m.OUTSIDE["Right"]
    drawing = Drawing(page, (8, 11, 203, 84), view, parts, parts, margins=(22, 10, 20, 18), caption="From the right end", bounds=(min(p["low"][1] for p in parts), min(p["low"][2] for p in parts), D, max(p["high"][2] for p in parts)))
    drawing.run_h(sorted({p["low"][1] for p in boards}), zero=D)
    drawing.text(D + 4 * drawing.mm, (drawing.v0 + drawing.v1) / 2, "back wall", colour=m.INK, size=7, rotation=90)
    drawing.run_v(sorted({round(r[k], 1) for r in map(view.rectangle, parts) for k in (1, 3)}), left=True)
    for part in parts:
        r = view.rectangle(part)
        if "board" in part["name"]:
            drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"])
        elif "fascia" in part["name"]:
            drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"], (-9, 0))
        elif "right wall ledger" in part["name"]:
            drawing.tag((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, part["code"])
    y = m.parts_table(page, 186, parts)
    m.side_panel_notes(page, y, [
        "The wall supports lie flat: 44 mm high and 74 mm deep. The frame stands on edge, 74 mm high.",
        "The boards overlap the front rail and cover the trim." if tier == "upper" else "The front board is flush with the front rail.",
        "The gaps between the boards are 12 mm.",
        "The rails are as long as the cabin is wide. Measure the real width and cut them 2 mm shorter.",
    ])


def backrest_pages(m, parts, so_far):
    Drawing, number, PANEL, D, W = m.Drawing, m.number, m.PANEL, m.D, m.W
    light = m.P["benches"]["backrest_light"]
    cabin = m.group("InternalCladding") + m.STEP_PARTS[18] + [p for p in m.STEP_PARTS[17] if "power" not in p["name"]]
    boards = [p for p in parts if "board" in p["name"]]
    frame = [p for p in parts if "rail" in p["name"] or "support" in p["name"]]
    strip = [p for p in parts if "light" in p["name"]]
    m.picture_page(19, "Fit the backrest and its light", "Front wall, right wall and ceiling are left out.", parts, m.without(cabin, "Front", "Right", "Top"), (-58, 22), [
        "Put the frame together flat on a table: two rails, seven uprights.",
        f"Rout the groove round the outer edge: {light['groove_width']} mm wide, {light['groove_depth']} mm deep, corners with a radius of {light['groove_corner_radius']} mm. Keep screws out of its path.",
        f"Test the strip before you cut it. Cut one section off the end without the cable, so that {number(light['strip_length'])} mm are left, and seal the end with a silicone cap.",
        "Screw the boards on from behind, with 12 mm gaps.",
        "Lay the strip in the groove. Both ends meet at the lower left corner, where the cable goes through the back wall. Seal the foil there.",
        "Hold the backrest 50 mm above the bench. Screw the five middle uprights to the studs, through the lowest and the highest gap between the boards.",
    ], screws_in(m, 19) + ["LED strip, silicone end cap"])
    view = m.INSIDE["Back"]
    page = m.page_of("Backrest: sizes and positions", "Seen from the bench. 0 is the finished face of the left wall. Heights on this page are measured from the top of the upper bench.", 19)
    drawing = Drawing(page, (8, 98, 203, 91), view, frame + strip, frame + strip, margins=(14, 5, 14, 18), caption="Frame with the light, without the boards", bounds=(0, 1000, W, 1548))
    drawing.run_h([p["low"][0] for p in frame if "support" in p["name"]] + [frame[0]["high"][0], W], zero=0)
    drawing.run_v(sorted({r[k] for r in map(view.rectangle, [p for p in frame if "rail" in p["name"]]) for k in (1, 3)}) + [1000], left=True, zero=1000)
    m.tag_parts(drawing, frame, minimum=0)
    for part in frame:
        x = (part["low"][0] + part["high"][0]) / 2
        if "support" in part["name"] and part["name"][-2:] not in ("01", "07"):
            for z in (1146, 1452):
                drawing.ax.plot(x, z, "x", color=m.RED, ms=5, mew=1.2, zorder=9)
    drawing.callout(1325, 1452, "screws into the studs", (22, -9))
    drawing.callout(104, 1079, "cable", (10, 9))
    drawing = Drawing(page, (8, 11, 135, 85), view, boards, boards, margins=(14, 10, 6, 6), caption="Boards", bounds=(0, 1000, W, 1548))
    drawing.run_v([p["low"][2] for p in boards] + [1548, 1000], zero=1000)
    drawing.dim_h(0, boards[0]["low"][0], drawing.v0 - 4 * drawing.mm, extend=1050)
    drawing.dim_h(boards[0]["low"][0], boards[0]["high"][0], drawing.v0 - 4 * drawing.mm)
    m.tag_parts(drawing, boards)
    side = m.OUTSIDE["Right"]
    drawing = Drawing(page, (144, 11, 66, 85), side, parts, parts, margins=(12, 6, 14, 14), caption="From the right end", bounds=(1470, 1000, D, 1560))
    drawing.run_h([1496, 1524], zero=D)
    drawing.text(D + 5 * drawing.mm, 1280, "back wall", colour=m.INK, size=7, rotation=90)
    drawing.callout(1536, 1300, "groove with the strip", (-14, 2))
    y = m.parts_table(page, 186, parts)
    m.side_panel_notes(page, y, [
        "! Add 1000 mm to the heights on this page to get the height above the floor.",
        "The five uprights in the middle stand in front of the studs of the back wall. Use the marks that you made on the foil and check them on the real wall.",
        f"The groove is about {number(light['strip_length'] + 22)} mm long. Test with the strip before you rout: 1 mm of depth changes the length by 8 mm.",
        "The boards reach 18 mm past the frame on all sides, so the light shines onto the wall and not into your eyes.",
    ])
