"""Pages that show how the timber is screwed together, and the table of all screws."""

from __future__ import annotations

import math

from matplotlib.patches import Polygon, Rectangle

from manual_drawing import BLUE, INK, RED
from manual_screws import SCREWS, TOE_ANGLE, TOE_START, totals

WOOD, LIGHT, BATTEN, BOARD, AIR = "#e5b36a", "#f0d3a4", "#c98a4f", "#f3e2b8", "white"


class Sketch:
    """A drawing at a fixed scale with its zero point at (x, y) on the paper, in mm."""

    def __init__(self, page, x, y, scale):
        self.ax, self.x, self.y, self.s = page.paper, x, y, scale

    def at(self, u, v):
        return self.x + u * self.s, self.y + v * self.s

    def box(self, u, v, width, height, colour=WOOD, text="", size=6.4, rotation=0, edge=INK):
        self.ax.add_patch(Rectangle(self.at(u, v), width * self.s, height * self.s, fc=colour, ec=edge, lw=0.6, zorder=2))
        if text:
            self.ax.text(*self.at(u + width / 2, v + height / 2), text, size=size, ha="center", va="center", rotation=rotation, zorder=6)

    def screw(self, u, v, length, angle, colour=RED, head=9):
        """A screw with its head at (u, v); the angle is measured from the right."""
        du, dv = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        end = (u + du * length, v + dv * length)
        self.ax.plot(*zip(self.at(u, v), self.at(*end)), color=colour, lw=1.5, zorder=5, solid_capstyle="butt")
        self.ax.add_patch(Polygon([self.at(u - dv * head / 2, v + du * head / 2), self.at(u + dv * head / 2, v - du * head / 2), self.at(u + du * 5, v + dv * 5)], fc=colour, ec="none", zorder=5))

    def dim(self, u0, v0, u1, v1, text, shift=(0, 2)):
        self.ax.annotate("", self.at(u0, v0), self.at(u1, v1), arrowprops={"arrowstyle": "<|-|>,head_length=0.25,head_width=0.1", "lw": 0.5, "color": BLUE, "shrinkA": 0, "shrinkB": 0}, zorder=6)
        x, y = self.at((u0 + u1) / 2, (v0 + v1) / 2)
        self.ax.text(x + shift[0], y + shift[1], text, size=6.4, color=BLUE, ha="center", va="center", zorder=7)

    def label(self, u, v, text, colour=INK, size=6.4, ha="center", rotation=0):
        self.ax.text(*self.at(u, v), text, size=size, color=colour, ha=ha, va="center", rotation=rotation, zorder=7)


def join_page(m):
    page = m.page_of("How to join the timber", "These four joints appear again and again. Red lines are screws.")
    stagger = m.P["wall"]["nogging_stagger"]

    y = page.heading(9, 187, "1  Free end: through the stud")
    a = Sketch(page, 38, 121, 0.35)
    a.box(0, 0, 44, 150, text="stud", rotation=90)
    a.box(44, 18, 130, 44, LIGHT)
    a.label(148, 52, "nogging")
    a.box(-44, 18 + stagger, 44, 44, LIGHT)
    a.screw(0, 40, 90, 0)
    a.dim(-56, 18, -56, 18 + stagger, number(m, stagger), (-4, 0))
    a.label(22, 158, "seen from the side")
    a.box(190, 20, 44, 74)
    a.box(234, 20, 50, 74, LIGHT)
    a.screw(190, 40, 90, 0)
    a.screw(190, 74, 90, 0)
    a.label(237, 108, "seen from above")
    a.dim(246, 20, 246, 40, "20", (3.4, 0))
    page.steps(9, 115, 126, [
        "Two screws 5 x 90 mm, side by side, through the stud into the end of the nogging.",
        "Fit the pieces of one bay before you put up the next stud, as the drill needs the room. The noggings of the upper row are staggered, so that the next one is not in the way.",
    ], size=6.8)

    page.heading(150, 187, "2  Blocked end: toe-screw")
    b = Sketch(page, 176, 121, 0.35)
    b.box(0, 0, 44, 150, text="stud", rotation=90)
    b.box(44, 40, 110, 44, LIGHT, "")
    b.box(-44, 40, 44, 44, LIGHT, "in the\nway", size=5.6)
    b.screw(44 + TOE_START, 84, 90, 180 + TOE_ANGLE)
    b.dim(44, 96, 44 + TOE_START, 96, str(TOE_START), (0, 2.2))
    b.label(118, 74, f"{TOE_ANGLE}°", RED)
    b.label(22, 158, "seen from the side")
    b.box(190, 20, 44, 74)
    b.box(234, 20, 60, 74, LIGHT)
    for v in (40, 74):
        b.screw(234 + TOE_START, v, 64, 180)
    b.label(242, 108, "seen from above")
    page.steps(150, 115, 130, [
        f"Two screws 5 x 90 mm, side by side. Start on the wide face of the nogging, {TOE_START} mm from its end, at {TOE_ANGLE}°.",
        "Drill 3 mm holes first, or the end will split. Clamp a block against the stud, as the screw pushes the nogging away.",
        "The wall drawings mark these ends with a red dot.",
    ], size=6.8)

    page.heading(9, 92, "3  Bench support: into a stud and into a block")
    c = Sketch(page, 14, 28, 0.27)
    back = 74 + 14 + 24
    c.box(0, 0, 428, 74, WOOD)
    c.label(334, 37, "bench support, 74 mm deep")
    c.box(0, 74, 428, 14, BOARD)
    for u in (0, 384):
        c.box(u - 2, 88, 48, 24, BATTEN)
        c.box(u, back, 44, 74, WOOD)
        c.label(u + 22, back + 84, "stud", size=5.8)
    c.box(44, back, 340, 74, LIGHT, "")
    c.label(110, back + 37, "block")
    c.box(154, 88, 120, 24, BATTEN)
    for u in (22, 184, 244):
        c.screw(u, 0, 180, 90)
    c.label(345, 100, "air", size=5.6)
    c.label(452, 100, "batten, 24 mm", ha="left", size=5.8)
    c.label(452, 79, "inside board, 14 mm", ha="left", size=5.8)
    c.label(214, back + 84, "packing piece in front of the block", size=5.8)
    page.steps(9, 24, 130, [
        "Seen from above. Screws 8 x 180 mm with a washer head: one at every stud, two at every packing piece. Pre-drill 5 mm.",
        "Never tighten a screw where there is only air behind the boards.",
    ], size=6.8)

    page.heading(150, 92, "4  Ceiling joist: bracket underneath")
    d = Sketch(page, 172, 30, 0.34)
    d.box(0, 0, 74, 168, WOOD, "stud", rotation=90)
    d.box(74, 66, 150, 74, LIGHT, "ceiling joist")
    d.box(74, 63.5, 60, 2.5, "#7d8ca0")
    d.box(74, 6, 2.5, 60, "#7d8ca0")
    for k in (14, 28, 46):
        d.screw(76.5, 63 - k, 35, 180, head=6)
        d.screw(78 + k, 63.5, 35, 90, head=6)
    d.screw(74 + TOE_START, 140, 90, 180 + TOE_ANGLE)
    d.dim(74, 152, 74 + TOE_START, 152, str(TOE_START), (0, 2.2))
    page.steps(150, 24, 130, [
        "Seen from the side. A bracket 60 x 60 x 40 mm under each end, 3 screws 4 x 35 mm in each leg, and one 5 x 90 mm toe-screw from above.",
        "A bracket beside the joist would hang in the air: the stud is only as wide as the joist.",
    ], size=6.8)
    return page


def number(m, value):
    return m.number(value)


def screw_page(m, table):
    page = m.page_of("All screws", "Counted from the model, without spares. Each step repeats the screws that it needs.")
    columns = [("Step", 5, "right"), ("Joint", 8, "left"), ("Screw", 84, "left"), ("Qty", 124, "right"), ("How", 128, "left"), ("", 219, "left")]
    size = min(6.3, 178 / (len(table) + 2) / 0.3528 / 1.36)
    rows = [("*" + str(j.step), j.what, SCREWS[j.screw][0], "*" + str(j.count), j.how, "") for j in table]
    for row in rows:
        if m.text_width(row[1], size) > 75 or m.text_width(row[4], size) > 90:
            raise SystemExit(f"Table of screws: a text is too long: {row[1]} / {row[4]}")
    page.table(9, 187, columns, rows, size=size, leading=1.36)
    y = page.heading(236, 187, "Together")
    found = totals(table)
    y = page.table(236, y, [("Screw", 0, "left"), ("Qty", 52, "right")], [(SCREWS[key][0], "*" + str(found[key])) for key in SCREWS if found[key]], size=6.6)
    for text in (
        "Buy about a tenth more.",
        "Stainless screws wherever it gets hot and damp: benches, backrest, guard, battens and boards.",
        "Use screws with a smooth shank below the head, so that they pull the two pieces together.",
        "Not in this table: about 1130 clips with their screws, the fittings of the door, and the screws that come with the heater and the light.",
        "! The sizes follow from the thickness of the wood and normal practice. They are not a structural calculation.",
    ):
        y = page.paragraph(236, y, 52, text.lstrip("! "), size=6.6, colour=RED if text.startswith("!") else INK)
    return page
