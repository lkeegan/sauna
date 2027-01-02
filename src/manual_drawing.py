"""Pictures with hidden lines removed, dimensions, labels and page layout for the assembly manual."""

from __future__ import annotations

import math
import multiprocessing

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
from matplotlib.textpath import TextToPath

PAGE = (297.0, 210.0)  # A4 landscape, mm
PICTURE_DPI = 200
OVERSAMPLING = 2
INK, GREY, BLUE, RED = "#1a1a1a", "#8a8a8a", "#1558a6", "#b3261e"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.stretch": "condensed", "pdf.fonttype": 42})

COLOURS = {
    "timber": (0.95, 0.75, 0.44), "batten": (0.86, 0.60, 0.34), "board": (0.97, 0.86, 0.64), "aspen": (0.98, 0.91, 0.74),
    "wool": (0.98, 0.89, 0.45), "foil": (0.78, 0.84, 0.91), "membrane": (0.60, 0.68, 0.80), "rubber": (0.30, 0.30, 0.32),
    "heater": (0.42, 0.43, 0.46), "metal": (0.62, 0.66, 0.70), "light": (0.45, 0.78, 1.00), "glass": (0.74, 0.88, 0.94),
    "brace": (0.90, 0.52, 0.34), "unit": (0.86, 0.87, 0.90),
}


def text_width(text: str, size: float, bold: bool = False) -> float:
    """Width in mm."""
    font = FontProperties(size=size, weight="bold" if bold else "normal")
    return TextToPath().get_text_width_height_descent(text, font, False)[0] * 25.4 / 72


def wrap(text: str, size: float, width: float, bold: bool = False) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and text_width(trial, size, bold) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def number(value: float) -> str:
    """Millimetres, to the nearest half."""
    return f"{round(value * 2) / 2:g}"


def spread(targets: list[float], gap: float) -> list[float]:
    """Positions close to the targets (sorted) that are at least a gap apart."""
    blocks = []
    for target in targets:
        blocks.append([target, 1])
        while len(blocks) > 1 and blocks[-1][0] - blocks[-2][0] < gap * (blocks[-1][1] + blocks[-2][1]) / 2:
            centre, count = blocks.pop()
            previous, before = blocks.pop()
            blocks.append([(centre * count + previous * before) / (count + before), count + before])
    return [centre + gap * (i - (count - 1) / 2) for centre, count in blocks for i in range(count)]


class View:
    """Parallel projection. `toward` points from the scene to the viewer."""

    def __init__(self, toward, up=(0, 0, 1)):
        self.toward = np.array(toward, float) / np.linalg.norm(toward)
        self.right = np.cross(up, self.toward)
        self.right /= np.linalg.norm(self.right)
        self.up = np.cross(self.toward, self.right)

    @classmethod
    def around(cls, azimuth: float, elevation: float):
        a, e = math.radians(azimuth), math.radians(elevation)
        return cls((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))

    def project(self, points):
        points = np.asarray(points, float)
        return np.stack((points @ self.right, points @ self.up), axis=-1)

    def rectangle(self, part):
        """Outline (u low, v low, u high, v high) of a part's bounding box."""
        corners = [[(part["low"], part["high"])[(i >> axis) & 1][axis] for axis in range(3)] for i in range(8)]
        flat = self.project(corners)
        return (*flat.min(axis=0), *flat.max(axis=0))


BOX_FACES = [
    ((axis, sign), [[(0, 1)[sign] if k == axis else (a if k == (axis + 1) % 3 else b) for k in range(3)] for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))])
    for axis in range(3) for sign in (0, 1)
]


def faces(part):
    """Yield (normal, corner points)."""
    if "triangles" in part:
        points = np.array(part["points"], float)
        for triangle in part["triangles"]:
            corners = points[triangle]
            normal = np.cross(corners[1] - corners[0], corners[2] - corners[0])
            size = np.linalg.norm(normal)
            if size > 1e-6:
                yield normal / size, corners
        return
    bounds = np.array([part["low"], part["high"]])
    for (axis, sign), corners in BOX_FACES:
        normal = np.zeros(3)
        normal[axis] = 1 if sign else -1
        yield normal, np.array([[bounds[bit][k] for k, bit in enumerate(corner)] for corner in corners], float)


def draw_picture(job):
    """Depth-buffered picture as an RGB array; lines are drawn where the visible face changes."""
    parts, new, view, (u0, v0, u1, v1), scale = job
    width, height = max(2, math.ceil((u1 - u0) * scale)), max(2, math.ceil((v1 - v0) * scale))
    depth = np.full((height, width), -1e18)
    face_map = np.full((height, width), 0, np.int32)
    normals, owners, colours, is_new = [np.zeros(3)], [-1], [(1.0, 1.0, 1.0)], [False]
    lamp = np.array((0.25, -0.45, 0.86))
    for index, part in enumerate(parts):
        highlighted = index in new
        base = np.array(COLOURS[part["look"]]) if highlighted else np.array((0.92, 0.92, 0.92)) * (0.80 if part["look"] in ("heater", "rubber") else 1)
        for normal, corners in faces(part):
            facing = normal @ view.toward
            if "triangles" in part and facing < 0:
                normal, facing = -normal, -facing
            if facing < 1e-4:
                continue
            flat = (view.project(corners) - (u0, v0)) * scale
            low = np.maximum(np.floor(flat.min(axis=0)).astype(int), 0)
            high = np.minimum(np.ceil(flat.max(axis=0)).astype(int) + 1, (width, height))
            if (high <= low).any():
                continue
            us, vs = np.arange(low[0], high[0]) + 0.5, np.arange(low[1], high[1]) + 0.5
            inside = np.ones((len(vs), len(us)), bool)
            turn = np.sign(np.cross(flat[1] - flat[0], flat[2] - flat[0]))
            for a, b in zip(flat, np.roll(flat, -1, axis=0)):
                edge = b - a
                inside &= turn * (edge[0] * (vs[:, None] - a[1]) - edge[1] * (us[None, :] - a[0])) >= 0
            if not inside.any():
                continue
            # Depth along `toward` over the plane of the face.
            constant = normal @ corners[0]
            plane = (constant - (us[None, :] / scale + u0) * (normal @ view.right) - (vs[:, None] / scale + v0) * (normal @ view.up)) / facing
            window = (slice(low[1], high[1]), slice(low[0], high[0]))
            nearer = inside & (plane > depth[window] + 0.02)
            depth[window][nearer] = plane[nearer]
            face_map[window][nearer] = len(owners)
            light = 0.74 + 0.26 * max(0, normal @ lamp) + (0.10 if abs(facing) > 0.999 else 0)
            normals.append(normal)
            owners.append(index)
            colours.append(tuple(np.clip(base * min(light, 1.04), 0, 1)))
            is_new.append(highlighted)
    normals, owners, colours, is_new = np.array(normals), np.array(owners), np.array(colours), np.array(is_new)
    picture = colours[face_map]
    ink = np.zeros((height, width), np.uint8)
    for axis in (0, 1):
        first = face_map[:-1] if axis == 0 else face_map[:, :-1]
        second = face_map[1:] if axis == 0 else face_map[:, 1:]
        differs = first != second
        differs &= (owners[first] != owners[second]) | (np.einsum("...k,...k", normals[first], normals[second]) < 0.86)
        strength = np.where(is_new[first] | is_new[second], 2, 1) * differs
        for target in ((ink[:-1], ink[1:]) if axis == 0 else (ink[:, :-1], ink[:, 1:])):
            np.maximum(target, strength.astype(np.uint8), out=target)
    picture[ink == 1] = 0.62
    picture[ink == 2] = 0.10
    size = OVERSAMPLING
    height, width = height // size * size, width // size * size
    small = picture[:height, :width].reshape(height // size, size, width // size, size, 3).mean(axis=(1, 3))
    return (np.round(small * 31) / 31 * 255).astype(np.uint8)


class Pictures:
    """Pages are drawn twice: the first pass collects the pictures needed, which are then made in parallel."""

    def __init__(self):
        self.jobs, self.results, self.position = [], None, 0

    def get(self, job):
        if self.results is None:
            self.jobs.append(job)
            return np.full((2, 2, 3), 255, np.uint8)
        self.position += 1
        return self.results[self.position - 1]

    def make(self):
        with multiprocessing.get_context("fork").Pool(max(1, multiprocessing.cpu_count() - 2)) as pool:
            self.results = pool.map(draw_picture, self.jobs, chunksize=1)


PICTURES = Pictures()


class Page:
    def __init__(self, title: str, subtitle: str = "", step: int | None = None):
        self.figure = plt.figure(figsize=(PAGE[0] / 25.4, PAGE[1] / 25.4))
        self.paper = self.figure.add_axes((0, 0, 1, 1), zorder=5)
        self.paper.set(xlim=(0, PAGE[0]), ylim=(0, PAGE[1]))
        self.paper.axis("off")
        self.paper.patch.set_alpha(0)
        x = 9
        if step is not None:
            self.paper.add_patch(Circle((16, 198), 7.2, color=INK))
            self.paper.text(16, 197.8, str(step), color="white", size=19, weight="bold", ha="center", va="center")
            x = 27
        self.paper.text(x, 200.5, title, size=15, weight="bold", va="center", color=INK)
        self.paper.text(x, 194, subtitle, size=8.2, va="center", color="#444444")
        self.title = title

    def finish(self, sheet: int, sheets: int, stamp: str):
        self.paper.plot((9, 288), (7.6, 7.6), color=GREY, lw=0.4)
        self.paper.text(9, 4.6, f"All sizes in mm. Heights from the highest point of the floor. Generated from the model, {stamp}. Concept: measure on site before cutting.", size=5.8, color="#555555", va="center")
        self.paper.text(288, 4.6, f"{sheet} / {sheets}", size=7.5, weight="bold", ha="right", va="center")

    def heading(self, x, y, text, size=8.6):
        self.paper.text(x, y, text, size=size, weight="bold", va="top", color=INK)
        return y - size * 0.3528 * 1.25 - 1.0

    def paragraph(self, x, y, width, text, size=7.2, colour=INK, bullet="", bold=False):
        indent = (4.2 if len(bullet) < 2 else 5.4) if bullet else 0
        if bullet:
            self.paper.text(x, y, bullet, size=size, weight="bold", va="top", color=colour)
        for line in wrap(text, size, width - indent, bold):
            self.paper.text(x + indent, y, line, size=size, va="top", color=colour, weight="bold" if bold else "normal")
            y -= size * 0.3528 * 1.27
        return y - 1.1

    def steps(self, x, y, width, texts, size=7.2, first=1):
        for index, text in enumerate(texts, start=first):
            warning = text.startswith("!")
            y = self.paragraph(x, y, width, text.lstrip("! "), size, RED if warning else INK, "!" if warning else f"{index}")
        return y

    def table(self, x, y, columns, rows, size=6.8, leading=1.42, header=True):
        """Columns are (title, x offset, alignment). Returns the y below the table."""
        step = size * 0.3528 * leading
        right = x + max(offset for _, offset, _ in columns)
        if header:
            for title, offset, align in columns:
                self.paper.text(x + offset, y, title, size=size - 0.8, va="top", ha=align, color="#555555")
            y -= step
        for row in rows:
            self.paper.plot((x, right), (y + 0.6, y + 0.6), color="#cccccc", lw=0.3)
            for (_, offset, align), value in zip(columns, row):
                bold = isinstance(value, str) and value.startswith("*")
                self.paper.text(x + offset, y, str(value).lstrip("*"), size=size, va="top", ha=align, weight="bold" if bold else "normal")
            y -= step
        return y - 1

    def compass(self, x, y, looking: str | None, size=26.0):
        """Small plan of the sauna with an arrow for the direction of view."""
        width, depth = size, size * 0.78
        self.paper.add_patch(Rectangle((x, y), width, depth, fc="#f4f4f4", ec=INK, lw=1.2))
        self.paper.plot((x + width * 0.47, x + width * 0.78), (y, y), color="white", lw=2.4)
        self.paper.add_patch(Rectangle((x + width * 0.07, y + depth * 0.04), width * 0.17, depth * 0.2, fc="#6b6d75", ec="none"))
        for name, u, v, angle in (("FRONT", 0.5, 0.33, 0), ("BACK", 0.5, 0.86, 0), ("LEFT", 0.08, 0.6, 90), ("RIGHT", 0.92, 0.6, 90)):
            self.paper.text(x + width * u, y + depth * v, name, size=5, ha="center", va="center", rotation=angle, color="#555555")
        arrows = {
            "front outside": ((0.62, -0.42), (0, 1)), "back outside": ((0.5, 1.42), (0, -1)), "left outside": ((-0.36, 0.5), (1, 0)), "right outside": ((1.36, 0.5), (-1, 0)),
            "front inside": ((0.76, 0.66), (0, -1)), "back inside": ((0.5, 0.40), (0, 1)), "left inside": ((0.55, 0.5), (-1, 0)), "right inside": ((0.45, 0.5), (1, 0)),
        }
        if looking in arrows:
            (u, v), (du, dv) = arrows[looking]
            start = (x + width * u, y + depth * v)
            self.paper.annotate("", (start[0] + du * 6.5, start[1] + dv * 6.5), start, arrowprops={"arrowstyle": "-|>", "lw": 2.2, "color": RED, "shrinkA": 0, "shrinkB": 0})


class Drawing:
    """A picture of some parts at a true scale, with dimensions in model millimetres on top."""

    def __init__(self, page: Page, rect, view: View, parts, new=(), bounds=None, margins=(14, 12, 14, 14), caption="", zero=0.0):
        x, y, width, height = rect
        if caption:
            page.paper.text(x + width / 2, y + height - 1, caption, size=7.6, weight="bold", ha="center", va="top")
            height -= 5
        self.view, self.page, self.zero = view, page, zero
        outlines = [view.rectangle(part) for part in parts]
        if bounds is None:
            bounds = (min(o[0] for o in outlines), min(o[1] for o in outlines), max(o[2] for o in outlines), max(o[3] for o in outlines))
        self.u0, self.v0, self.u1, self.v1 = bounds
        left, bottom, right, top = margins
        self.scale = min((width - left - right) / (self.u1 - self.u0), (height - bottom - top) / (self.v1 - self.v0))
        self.mm = 1 / self.scale  # model length of one millimetre on paper
        spare_u = (width - left - right) * self.mm - (self.u1 - self.u0)
        spare_v = (height - bottom - top) * self.mm - (self.v1 - self.v0)
        low_u, low_v = self.u0 - left * self.mm - spare_u / 2, self.v0 - bottom * self.mm - (spare_v if caption else spare_v / 2)
        self.ax = page.figure.add_axes((x / PAGE[0], y / PAGE[1], width / PAGE[0], height / PAGE[1]))
        self.ax.set(xlim=(low_u, low_u + width * self.mm), ylim=(low_v, low_v + height * self.mm))
        self.ax.axis("off")
        chosen = {id(part) for part in new}
        line = 0.4 * self.mm
        area = (self.u0 - line, self.v0 - line, self.u1 + line, self.v1 + line)
        job = (parts, {i for i, part in enumerate(parts) if id(part) in chosen}, view, area, self.scale * PICTURE_DPI / 25.4 * OVERSAMPLING)
        self.ax.imshow(PICTURES.get(job), extent=(area[0], area[2], area[1], area[3]), origin="lower", interpolation="none", aspect="auto", zorder=1)
        self.ax.set(xlim=(low_u, low_u + width * self.mm), ylim=(low_v, low_v + height * self.mm))

    def line(self, us, vs, colour=BLUE, lw=0.45, style="-", zorder=3):
        self.ax.plot(us, vs, color=colour, lw=lw, ls=style, zorder=zorder, solid_capstyle="butt")

    def text(self, u, v, text, size=6.3, colour=BLUE, rotation=0, ha="center", va="center", box=True, bold=False):
        background = {"boxstyle": "square,pad=0.08", "fc": "white", "ec": "none", "alpha": 0.9} if box else None
        self.ax.text(u, v, text, size=size, color=colour, rotation=rotation, ha=ha, va=va, bbox=background, zorder=6, rotation_mode="anchor" if rotation and ha != "center" else "default", weight="bold" if bold else "normal")

    def origin(self, u, v):
        self.ax.add_patch(Circle((u, v), 1.6 * self.mm, fc="white", ec=BLUE, lw=0.8, zorder=7))
        self.ax.text(u, v, "0", size=6, color=BLUE, weight="bold", ha="center", va="center_baseline", zorder=8)

    def run_h(self, positions, zero=None, top=True, offset=5.0, reach=None):
        """Running dimensions from one zero, like reading a tape measure."""
        zero = self.zero if zero is None else zero
        sign, edge = (1, self.v1) if top else (-1, self.v0)
        if not self.ax.get_xlim()[0] < zero < self.ax.get_xlim()[1]:
            raise ValueError("The zero point of a horizontal dimension is outside the drawing")
        base = edge + sign * offset * self.mm
        positions = sorted({round(p, 1) for p in positions} - {round(zero, 1)})
        places = spread(positions, 2.75 * self.mm)
        self.line((min(positions + [zero]), max(positions + [zero])), (base, base))
        self.line((zero, zero), (edge, base), lw=0.3)
        self.origin(zero, base)
        for position, place in zip(positions, places):
            self.line((position, position), (reach if reach is not None else edge, base), lw=0.3)
            self.ax.plot(position, base, ".", ms=2.6, color=BLUE, zorder=4)
            self.line((position, place), (base, base + sign * 1.6 * self.mm), lw=0.3)
            self.text(place, base + sign * 2.0 * self.mm, number(abs(position - zero)), rotation=90, ha="left" if top else "right", va="center", box=False)

    def run_v(self, positions, zero=0.0, left=True, offset=5.0, labels=None):
        sign, edge = (-1, self.u0) if left else (1, self.u1)
        base = edge + sign * offset * self.mm
        positions = sorted({round(p, 1) for p in positions} - {round(zero, 1)})
        places = spread(positions, 2.75 * self.mm)
        lowest = self.ax.get_ylim()[0]
        if zero > lowest:
            self.line((base, base), (min(positions + [zero]), max(positions + [zero])))
            self.line((edge, base), (zero, zero), lw=0.3)
            self.origin(base, zero)
        else:  # the zero point is further down than the drawing reaches
            end = min(positions) - 5 * self.mm
            self.line((base, base), (end, max(positions)))
            self.ax.annotate("", (base, end - 2.5 * self.mm), (base, end), arrowprops={"arrowstyle": "-|>,head_length=0.3,head_width=0.12", "lw": 0.45, "color": BLUE, "shrinkA": 0, "shrinkB": 0})
            self.text(base + 1.2 * self.mm, end - 1.5 * self.mm, "from height 0", size=5.6, ha="left", box=False)
        for position, place in zip(positions, places):
            self.line((edge, base), (position, position), lw=0.3)
            self.ax.plot(base, position, ".", ms=2.6, color=BLUE, zorder=4)
            self.line((base, base + sign * 1.6 * self.mm), (position, place), lw=0.3)
            self.text(base + sign * 2.0 * self.mm, place, number(abs(position - zero)), ha="right" if left else "left", box=False)

    def _arrows(self, a, b):
        long = math.dist(a, b) * self.scale > 5
        self.ax.annotate("", b, a, arrowprops={"arrowstyle": "<|-|>,head_length=0.28,head_width=0.11" if long else "|-|,widthA=0.1,widthB=0.1", "lw": 0.45, "color": BLUE, "shrinkA": 0, "shrinkB": 0}, zorder=4)

    def dim_h(self, a, b, v, extend=None, text=None, above=False):
        """Single dimension from a to b at height v, with extension lines from `extend`."""
        for u in (a, b):
            if extend is not None:
                self.line((u, u), (extend, v), lw=0.3)
        self._arrows((a, v), (b, v))
        label = text or number(abs(b - a))
        fits = text_width(label, 6.3) + 1 < abs(b - a) * self.scale
        self.text((a + b) / 2, v + (0 if fits and not above else 1.9 * self.mm), label, size=6.3 if fits else 5.6)

    def dim_v(self, a, b, u, extend=None, text=None):
        for v in (a, b):
            if extend is not None:
                self.line((extend, u), (v, v), lw=0.3)
        self._arrows((u, a), (u, b))
        label = text or number(abs(b - a))
        fits = text_width(label, 6.3) + 1 < abs(b - a) * self.scale
        if fits:
            self.text(u, (a + b) / 2, label, rotation=90)
        else:
            self.text(u + 1.2 * self.mm, (a + b) / 2, label, size=5.6, ha="left")

    def tag(self, u, v, code, shift=(0, 0), size=5.6):
        """Part number in a small frame; shift in paper millimetres adds a leader line."""
        place = (u + shift[0] * self.mm, v + shift[1] * self.mm)
        if shift != (0, 0):
            self.line((u, place[0]), (v, place[1]), colour=INK, lw=0.4, zorder=5)
            self.ax.plot(u, v, ".", ms=2.2, color=INK, zorder=5)
        self.ax.text(*place, code, size=size, weight="bold", color=INK, ha="center", va="center", zorder=8, bbox={"boxstyle": "round,pad=0.16", "fc": "white", "ec": INK, "lw": 0.45})

    def callout(self, u, v, text, shift, size=6.2, colour=INK):
        place = (u + shift[0] * self.mm, v + shift[1] * self.mm)
        self.ax.annotate(text, (u, v), place, size=size, color=colour, ha="center", va="center", zorder=8, arrowprops={"arrowstyle": "-|>,head_length=0.25,head_width=0.1", "lw": 0.5, "color": colour, "shrinkA": 0, "shrinkB": 0}, bbox={"boxstyle": "round,pad=0.2", "fc": "#fffbe8", "ec": colour, "lw": 0.4})

    def outline(self, u0, v0, u1, v1, colour=RED, lw=0.9, style="--", fill="none"):
        self.ax.add_patch(Rectangle((u0, v0), u1 - u0, v1 - v0, fc=fill, ec=colour, lw=lw, ls=style, zorder=4))

    def polygon(self, points, colour=RED, lw=0.9, style="--"):
        self.ax.add_patch(Polygon(points, closed=True, fc="none", ec=colour, lw=lw, ls=style, zorder=4))


def panel(page, x, y, width, height, colour="#f7f7f7"):
    page.paper.add_patch(FancyBboxPatch((x, y), width, height, boxstyle="round,pad=0,rounding_size=1.5", fc=colour, ec="#dddddd", lw=0.6, zorder=-1))
