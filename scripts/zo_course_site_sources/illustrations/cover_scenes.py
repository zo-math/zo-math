"""Common drawing primitives and individual cover constructions."""
from contextlib import contextmanager
from html import escape
from math import asin, copysign, cos, hypot, log2, pi, radians, sin, sqrt, tan

RED = "#EF5350"
RED_TEXT = "#BF4240"
RED_SOFT = "#D9817F"
RED_FILL = "#F9D6D5"
INK = "#3E3A35"
MID = "#625C54"
GUIDE = "#8A8177"
GRID = "#C7BEB2"
FACE_LIGHT = "#EFEBE6"
FACE_DARK = "#D8D2CA"
FRAME = 480
STROKE = 4.5
POINT = 8
WIDTHS = {RED: STROKE, RED_SOFT: 3.4, INK: STROKE, MID: STROKE, GUIDE: 2.4, GRID: 1.4}


class Scene:
    def __init__(self, *, canvas=(480, 270)):
        self.canvas = canvas
        self.scale = canvas[0] / FRAME
        self.parts = []
        self.open_points = []
        self.clips = 0

    def stroke_width(self, color):
        return WIDTHS.get(color, 0) * self.scale

    def curve(self, commands, color=INK, *, fill="none", opacity=1, dash=None, dash_offset=0):
        attrs = f' stroke-dasharray="{dash}"' if dash else ""
        if dash and dash_offset:
            attrs += f' stroke-dashoffset="{dash_offset:g}"'
        self.parts.append(
            f'<path d="{commands}" stroke="{color}" stroke-width="{self.stroke_width(color):g}" '
            f'fill="{fill}" opacity="{opacity:g}"{attrs}/>'
        )

    def path(self, points, color=INK, *, fill="none", opacity=1, dash=None, dash_offset=0, closed=False):
        coords = " L ".join(f"{x:.3f} {y:.3f}" for x, y in points)
        self.curve(f'M {coords}{" Z" if closed else ""}', color,
                   fill=fill, opacity=opacity, dash=dash, dash_offset=dash_offset)

    def hidden_pattern(self, color):
        # Compensate for the round caps so visible dashes and gaps keep the same lengths.
        width = self.stroke_width(color)
        return 11*self.scale-width, 8*self.scale+width

    def hidden_dash(self, color):
        length, gap = self.hidden_pattern(color)
        return f'{length:g} {gap:g}'

    def mark_clearance(self, mark_color, side_color):
        """Convert the 1 pt edge gap to a distance between stroke centers."""
        return 4/3 * self.scale + (self.stroke_width(mark_color) + self.stroke_width(side_color))/2

    def angle_limits(self, radius, start, end, color, side_color=INK):
        trim = copysign(asin(self.mark_clearance(color, side_color) / radius), end-start)
        return start+trim, end-trim

    @contextmanager
    def clipped_to(self, polygon):
        self.clips += 1
        name = f'aperture-{self.clips}'
        points = ' '.join(f'{x:g},{y:g}' for x, y in polygon)
        self.parts.append(f'<defs><clipPath id="{name}"><polygon points="{points}"/></clipPath></defs>')
        self.parts.append(f'<g clip-path="url(#{name})">')
        try:
            yield
        finally:
            self.parts.append('</g>')

    def bezier(self, start, *segments, color=RED, dash=None):
        commands = f'M {start[0]:g} {start[1]:g}'
        for segment in segments:
            commands += ' C ' + ' '.join(f'{value:g}' for point in segment for value in point)
        self.curve(commands, color, dash=dash)

    def ellipse(self, center, rx, ry, color=INK, *, fill="none", opacity=1):
        x, y = center
        self.parts.append(
            f'<ellipse cx="{x:g}" cy="{y:g}" rx="{rx:g}" ry="{ry:g}" fill="{fill}" '
            f'stroke="{color}" stroke-width="{self.stroke_width(color):g}" opacity="{opacity:g}"/>'
        )

    def arc(self, center, rx, ry, start, end, color=INK, *, dash=None):
        x, y = center
        start_x, start_y = x + rx*cos(radians(start)), y + ry*sin(radians(start))
        end_x, end_y = x + rx*cos(radians(end)), y + ry*sin(radians(end))
        large = int(end - start > 180)
        self.curve(f'M {start_x:g} {start_y:g} A {rx:g} {ry:g} 0 {large} 1 {end_x:g} {end_y:g}',
                   color, dash=dash)

    def dot(self, *points, color=INK):
        radius = POINT * self.scale
        for point in points:
            Scene.ellipse(self, point, radius, radius, "none", fill=color)

    def ring(self, point, color=RED):
        width = self.stroke_width(color)
        radius = POINT * self.scale - width / 2
        self.open_points.append((point, radius, color))

    def guide(self, start, end):
        dash = f'{5*self.scale:g} {5*self.scale:g}'
        self.path((start, end), GUIDE, dash=dash)

    def label(self, x, y, text, color=INK, *, size=24):
        size *= self.scale
        ink = RED_TEXT if color == RED else color
        self.parts.append(
            f'<text x="{x:g}" y="{y:g}" fill="{ink}" text-anchor="middle" '
            f'font-family="Arial,sans-serif" font-size="{size:g}">{escape(text)}</text>'
        )

    def arrow(self, start, end, color=INK, *, head=None):
        head = head or 12 * self.scale
        dx, dy = end[0] - start[0], end[1] - start[1]
        distance = hypot(dx, dy)
        ux, uy = dx / distance, dy / distance
        x, y = end[0] - head * ux, end[1] - head * uy
        side = head * .43
        self.path((start, (x + head * .15 * ux, y + head * .15 * uy)), color)
        self.path((end, (x - side * uy, y + side * ux), (x + side * uy, y - side * ux)),
                  "none", fill=color, closed=True)

    def save(self, output, text):
        width, height = self.canvas
        scale = FRAME / width
        top = (FRAME - height * scale) / 2
        shape = "\n".join(self.parts)
        if self.open_points:
            holes = []
            outlines = []
            for (x, y), radius, color in self.open_points:
                coordinates = f'cx="{x:g}" cy="{y:g}"'
                holes.append(f'<circle {coordinates} r="{radius:g}" fill="black"/>')
                outlines.append(f'<circle {coordinates} r="{radius:g}" fill="none" '
                                f'stroke="{color}" stroke-width="{self.stroke_width(color):g}"/>')
            mask = (f'<defs><mask id="open-points" maskUnits="userSpaceOnUse" '
                    f'x="0" y="0" width="{width}" height="{height}">'
                    f'<rect width="{width}" height="{height}" fill="white"/>'
                    + "".join(holes) + '</mask></defs>')
            shape = mask + f'<g mask="url(#open-points)">{shape}</g>' + "\n".join(outlines)
        output.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1600" '
            f'viewBox="0 0 {FRAME} {FRAME}" role="img"><title>{escape(text)}</title>\n'
            f'<g transform="translate(0 {top:g}) scale({scale:.12g})" '
            'stroke-linecap="round" stroke-linejoin="round">\n'
            + shape + "\n</g></svg>\n", encoding="utf-8", newline="\n",
        )


class Plot:
    def __init__(self, art, xlim, ylim, frame=(66, 33, 414, 237)):
        self.art = art
        self.xmin, self.xmax = xlim
        self.ymin, self.ymax = ylim
        self.left, self.top, self.right, self.bottom = frame

    def at(self, x, y):
        return (self.left + (self.right - self.left) * (x - self.xmin) / (self.xmax - self.xmin),
                self.bottom - (self.bottom - self.top) * (y - self.ymin) / (self.ymax - self.ymin))

    def graph(self, function, lo, hi, color=RED, *, dash=None):
        self.art.path((self.at(x, function(x)) for x in sample(lo, hi)), color, dash=dash)

    def line(self, start, end, color=INK, *, dash=None):
        self.art.path((self.at(*start), self.at(*end)), color, dash=dash)

    def fill(self, upper, lower, lo, hi, color):
        xs = sample(lo, hi)
        polygon = [self.at(x, upper(x)) for x in xs] + [self.at(x, lower(x)) for x in reversed(xs)]
        self.art.path(polygon, "none", fill=color, closed=True)


def sample(lo, hi):
    return [lo + (hi - lo) * index / 120 for index in range(121)]


def r1_g01(a):
    center = (238, 137)
    a.bezier(center, ((324, 137), (389, 171), (431, 217)), color=INK, dash="6 6")
    a.bezier((55, 221), ((114, 152), (160, 137), center),
             ((300, 137), (385, 135), (427, 52)))
    a.dot(center, color=RED)


def r1_g02(a):
    p = Plot(a, (6.2, 9.15), (85.2, 90.4))
    def profit(x):
        return -2*x*x + 31*x - 30
    p.graph(profit, 6.25, 9.15)
    a.dot(p.at(7, profit(7)), p.at(8, profit(8)), color=RED)
    a.ring(p.at(7.75, profit(7.75)))


def r1_g03(a):
    # Ví dụ 04 của R1-G03: đồ thị cắt chính tiệm cận ngang.
    p = Plot(a, (-10.8, 10.8), (1.44, 2.56), (38, 68, 442, 202))
    p.line((-10.8, 2), (10.8, 2), GUIDE, dash="7 6")
    p.graph(lambda x: 2 + x / (x*x + 1), -10.5, 10.5)
    a.dot(p.at(0, 2), color=RED)


def r1_g04(a):
    p = Plot(a, (-3.4, 3.4), (-4.5, 4.5), (43, 30, 437, 240))
    p.line((p.xmin, p.xmin), (p.xmax, p.xmax), GUIDE, dash="7 6")
    p.line((0, -4.5), (0, 4.5), dash="6 6")
    p.graph(lambda x: x + 1/x, -3.35, -.24)
    p.graph(lambda x: x + 1/x, .24, 3.35)
    a.dot(p.at(-1, -2), p.at(1, 2), color=RED)


def open_box(a, center, cut, color):
    x, ground = center
    side = 24 - 2*cut
    half_width, half_depth = 3.8*side, 1.75*side
    height = 7*cut
    rim_y = ground - height - half_depth
    back, right, front, left = ((x, rim_y-half_depth), (x+half_width, rim_y),
                                (x, rim_y+half_depth), (x-half_width, rim_y))
    rim = back, right, front, left

    def bottom(point):
        return point[0], point[1] + height

    with a.clipped_to(rim):
        a.path(tuple(map(bottom, rim)), "none", fill=FACE_LIGHT, closed=True)
        a.path((left, back, bottom(back), bottom(left)), "none", fill=FACE_DARK, closed=True)
        a.path((back, right, bottom(right), bottom(back)), "none", fill=MID, opacity=.55, closed=True)
        a.path((bottom(left), bottom(back), bottom(right)), color)
        a.path((back, bottom(back)), color)
    a.path((left, front, bottom(front), bottom(left)), "none", fill=FACE_LIGHT, closed=True)
    a.path((front, right, bottom(right), bottom(front)), "none", fill=FACE_DARK, closed=True)
    a.path((left, bottom(left), bottom(front), bottom(right), right), color)
    a.path((front, bottom(front)), color)
    a.path(rim, color, closed=True)


def r1_g05(a):
    for x, cut in ((119, 2), (288, 5), (409, 10)):
        color = RED if cut == 5 else INK
        open_box(a, (x, 181), cut, color)
        a.label(x, 220, f'{cut} cm', color)


def r2_g01(a):
    watches = ((2, 62), (3, 145), (3, 228), (4, 311), (28, 405))
    y = 126
    for minutes, x in watches:
        color = RED if minutes == 28 else INK
        a.path(((x, y-32), (x, y-44)), color)
        a.path(((x-11, y-44), (x+11, y-44)), color)
        a.ellipse((x, y), 32, 32, color)
        a.label(x, y+8, str(minutes), color)
    a.label(228, 187, 'Trung vị vẫn là 3', size=20)
    a.label(399, 187, '8 → 28 phút', RED)
    a.label(240, 232, 'Trung bình 4 → 8', RED)


def draw_scale(a, x, readings):
    body = ((x-63, 129), (x+63, 129), (x+79, 203), (x-79, 203))
    a.path(body, INK, fill=FACE_DARK, closed=True)
    display = ((x-44, 149), (x+44, 149), (x+44, 184), (x-44, 184))
    a.path(display, INK, fill="#FFFFFF", closed=True)
    a.label(x, 175, str(readings[1]), RED if readings[1] == 100 else INK)
    a.path(((x-72, 122), (x+72, 122)))
    weight = ((x-42, 115), (x-35, 75), (x+35, 75), (x+42, 115))
    a.ellipse((x, 73), 11, 12, INK)
    a.path(weight, INK, fill=FACE_LIGHT, closed=True)
    a.label(x, 106, '100 g')
    a.label(x, 244, ' · '.join(map(str, readings)))


def r2_g02(a):
    draw_scale(a, 124, (103, 103, 103))
    draw_scale(a, 356, (99, 100, 101))


def r4_g01(a):
    root = (65, 135)
    branches = (
        (52, ((34, 'A1'), (70, 'A2'))),
        (120, ((120, 'B2'),)),
        (207, ((171, 'C1'), (207, 'C2'), (243, 'C3'))),
    )
    for y, leaves in branches:
        node = (230, y)
        a.path((root, node), RED if any(code == 'C3' for _, code in leaves) else INK)
        for end_y, code in leaves:
            color = RED if code == 'C3' else INK
            a.path((node, (402, end_y)), color)
            a.label(442, end_y+8, code, color)


def r4_g02(a):
    positions = (91, 240, 389)
    for y, order in ((63, 'ABC'), (131, 'BAC')):
        for index, (x, letter) in enumerate(zip(positions, order)):
            a.label(x, y+8, letter, RED if order == 'BAC' and index < 2 else INK)
        for start, end in zip(positions, positions[1:]):
            a.arrow((start+26,y),(end-26,y), RED_SOFT)
    for x, letter in zip(positions, 'ABC'):
        a.label(x, 203, letter)
    a.path(((68,218),(68,232),(412,232),(412,218)))


def r4_g03(a):
    for x in (96, 384):
        a.label(x, 72, '1', MID)
    for x, end in ((192, 227), (288, 253)):
        a.label(x, 72, '3')
        a.arrow((x, 91), (end, 178), RED)
    for x, text in ((48, '1'), (144, '4'), (240, '6'), (336, '4'), (432, '1')):
        a.label(x, 220, text, RED if x == 240 else MID)


def r4_g04(a):
    for index in range(6):
        a.label(153+36*index, 32, str(index+1))
        a.label(113, 66+32*index, str(index+1))
    for row in range(6):
        for col in range(6):
            a.dot((153+36*col, 58+32*row), color=RED if col+row == 5 else GRID)
    a.label(243, 258, 'Tổng bằng 7', RED)


def r4_g05(a):
    a.ellipse((183, 135), 92, 79, INK, fill=RED, opacity=.23)
    a.ellipse((297, 135), 92, 79, INK, fill=RED, opacity=.23)
    a.ellipse((183, 135), 92, 79)
    a.ellipse((297, 135), 92, 79)
    a.label(149, 142, 'A')
    a.label(331, 142, 'B')


def r4_g06(a):
    root = (64, 134)
    for y, branch, main_y, other_y in ((62, 'A', 90, 30), (206, 'Ā', 177, 235)):
        a.path((root, (195, y)))
        a.label(216, y+8, branch)
        a.path(((240, y), (363, other_y)))
        a.arrow((240, y), (363, main_y), RED)
        a.label(395, other_y+8, 'B̄')
        a.label(395, main_y+8, 'B', RED)


def r5_g01(a):
    # Ví dụ 06: ở tuần 6 vừa đạt ngưỡng, sang tuần 7 mới vượt.
    p = Plot(a, (4.5, 8.5), (1740, 2320), (52, 30, 427, 234))
    target = 1950
    p.line((p.xmin, target), (p.xmax, target), GUIDE, dash="6 6")
    for week, amount in enumerate((1800, 1950, 2100, 2250), 5):
        a.dot(p.at(week, amount), color=RED if week == 7 else INK)
    a.label(118, p.at(6, target)[1]-5.5, 'Mức 1 950', size=20)
    for week, amount, text, color in ((6, 1950, 'Tuần 6 · đạt', INK),
                                      (7, 2100, 'Tuần 7 · vượt', RED)):
        x, y = p.at(week, amount)
        a.label(x+11, y+36, text, color, size=21)


def r5_g02(a):
    p = Plot(a, (1, 6), (1.6, 7.4))
    for n in (2, 4):
        a.path((p.at(n,n+1), p.at(n+1,n+1), p.at(n+1,n+2)), RED)
    a.dot(*(p.at(n,n+1) for n in range(1,7)))


def r5_g03(a):
    for start, values, color, fill, operation in (
        (52, (10,20,30,40), INK, FACE_DARK, '+10'),
        (267, (10,20,40,80), RED, RED_FILL, '×2'),
    ):
        for i, value in enumerate(values):
            x, y = start+43*i, 206-2*value
            a.path(((x,206),(x,y),(x+23,y),(x+23,206)), color, fill=fill, closed=True)
        a.label(start+76, 249, operation, color)


def r5_g04(a):
    p = Plot(a, (1.75, 10.4), (1.51, 2.61), (55, 30, 401, 236))
    p.line((2, 2), (10.4, 2), INK, dash="6 6")
    for n in range(2, 11):
        a.dot(p.at(n, 2+(-1)**n/n), color=RED)
    a.label(425, p.at(10.4, 2)[1]+8, '2')


def r5_g05(a):
    p = Plot(a, (0, 8.7), (0, 65), (66, 29, 414, 207))
    def amount(t):
        return 60 * .5**(t/4)
    times = (0, 4, 6, 8)
    p.graph(amount, 0, 8.7, RED_SOFT)
    for t in times:
        color = RED if t == 6 else INK
        x, y = p.at(t, amount(t))
        a.dot((x,y), color=color)
        a.label(x, y-17, f'{t} h', color)
    a.label(46, p.at(0, amount(0))[1]+34, '60 g', size=20)
    x, y = p.at(6, amount(6))
    a.label(x, y+36, 'mũ 6/4 = 3/2', RED, size=20)


def r5_g06(a):
    p = Plot(a, (0, 4.9), (-2, 2.5), (58, 30, 426, 235))
    p.graph(log2, .25, 4.9, RED_SOFT)
    for x, label, dx, dy in ((.5, '(½; −1)', 48, 33), (1, '(1; 0)', -32, -15),
                             (2, '(2; 1)', 27, 32), (4, '(4; 2)', 2, -20)):
        point = p.at(x, log2(x))
        a.dot(point, color=RED)
        a.label(point[0]+dx, point[1]+dy, label)


def r5_g07(a):
    p = Plot(a, (-1, 2.6), (-1, 2.6), (117, 12, 363, 258))
    p.line((-.95, -.95), (2.6, 2.6), GUIDE, dash="5 5")
    a.label(382, 53, 'y = x', size=20)
    p.graph(lambda x: 4**(-x), -log2(2.6)/2, 2.6)
    p.graph(lambda x: -log2(x)/2, 4**(-2.6), 2.6, INK)
    a.dot(p.at(0, 1), color=RED)
    a.dot(p.at(1, 0))
    x, y = p.at(0,1)
    a.label(x-37,y+31,'(0; 1)')
    x, y = p.at(1,0)
    a.label(x-20,y+45,'(1; 0)')


def r5_g08(a):
    # Mức y = 2 của đồ thị y = 8^x trong bài học.
    p = Plot(a, (-.65, 1.02), (0, 8.5), (62, 24, 422, 216))
    x = 1/3
    p.line((p.xmin, 2), (p.xmax, 2), GUIDE, dash="6 6")
    a.label(102, p.at(x, 2)[1]-13, 'y = 2')
    p.graph(lambda t: 8**t, -.65, 1.02, RED_SOFT)
    a.dot(p.at(x, 2), color=RED)
    px, py = p.at(x, 2)
    a.label(px+19, py+40, 'x = ⅓', RED)


def r5_g09(a):
    p = Plot(a, (.2, 7.4), (-4, 2.3), (47, 23, 430, 191))
    left, right, threshold = 1, 5, -2

    def log_value(x):
        return -log2(x-1)

    p.line((p.xmin, threshold), (p.xmax, threshold), GUIDE, dash="5 5")
    a.label(391, p.at(right, threshold)[1]-13, 'y = −2')
    p.graph(log_value, left+.23, right)
    p.graph(log_value, right, p.xmax, INK)

    p.line((p.xmin, p.ymin), (p.xmax, p.ymin), GUIDE)
    start, end = p.at(left, p.ymin), p.at(right, p.ymin)
    a.path((start, end), RED)
    a.ring(start)
    a.dot(end, p.at(right, threshold), color=RED)
    for x, value, reason in ((start[0], left, 'Đối số bằng 0'),
                             (end[0], right, 'Lôgarit bằng −2')):
        a.label(x, 226, str(value))
        a.label(x, 253, reason, size=20)


def unit_circle(a):
    center, radius = (240, 135), 120
    a.ellipse(center, radius, radius)
    return center, lambda t: (center[0]+radius*cos(t), center[1]-radius*sin(t))


def r6_g01(a):
    center, on = unit_circle(a)
    angle = 2*pi/3
    a.path((on(0), center, on(angle)))
    for radius, limit, color in ((100, angle, RED), (83, -4*pi/3, MID)):
        def arc(t):
            return center[0]+radius*cos(t), center[1]-radius*sin(t)
        start, end = a.angle_limits(radius, 0, limit, color)
        before = end - copysign(.18, limit)
        a.path((arc(t) for t in sample(start, before)), color)
        a.arrow(arc(before), arc(end), color, head=15)
    a.label(270, 106, '+120°', RED)
    a.label(216, 191, '−240°')


def r6_g02(a):
    center, on = unit_circle(a)
    point = on(1.05)
    foot = (point[0], center[1])
    a.path((center, point))
    a.path((center, foot, point), RED)
    a.label((center[0]+foot[0])/2, center[1]+25, 'cos', RED)
    a.label(foot[0]+22, (foot[1]+point[1])/2+6, 'sin', RED)
    a.dot(point, color=RED)


def r6_g03(a):
    center, on = unit_circle(a)
    angle, total = pi/4, 5*pi/12
    for t in (0, angle, total):
        a.path((center, on(t)))
    sectors = ((0, angle, '45°', MID, 70, 24), (angle, total, '30°', RED, 82, 20))
    for lo, hi, text, color, label_radius, label_size in sectors:
        start, end = a.angle_limits(104, lo, hi, color)
        a.path(((center[0]+104*cos(t), center[1]-104*sin(t)) for t in sample(start, end)), color)
        mid = (lo+hi)/2
        a.label(center[0]+label_radius*cos(mid), center[1]-label_radius*sin(mid)+7,
                text, color, size=label_size)


def r6_g04(a):
    p = Plot(a, (-pi/2, 3*pi/2), (-1.12, 1.12), (43, 77, 437, 248))
    cosine_peak = p.at(0, 1)
    sine_peak = p.at(pi/2, 1)
    arrow_y = 44
    for peak in (cosine_peak, sine_peak):
        a.guide((peak[0], arrow_y+8), peak)
    p.graph(cos, -pi/2, 3*pi/2, INK)
    p.graph(sin, -pi/2, 3*pi/2, RED_SOFT)
    a.dot(cosine_peak)
    a.dot(sine_peak, color=RED_SOFT)
    a.arrow((sine_peak[0], arrow_y), (cosine_peak[0], arrow_y), RED, head=17)
    a.label((cosine_peak[0]+sine_peak[0])/2, 32, 'π/2', RED)
    a.label(cosine_peak[0]-34, 69, 'cos', size=20)
    a.label(sine_peak[0]+34, 69, 'sin', RED, size=20)


def r6_g05(a):
    p = Plot(a, (-4.6, 4.6), (-3.5, 3.5), (66, 54, 414, 237))
    for x, text in ((-pi/2, 'x = −π/2'), (pi/2, 'x = π/2')):
        p.line((x, p.ymin), (x, p.ymax), GUIDE, dash="7 6")
        a.label(p.at(x, 0)[0], 35, text)
    for shift in (-pi, 0, pi):
        p.graph(tan, shift-1.27, shift+1.27)


def r6_g06(a):
    p = Plot(a, (0, 2*pi), (-1.18, 1.19), (67, 29, 434, 239))
    solutions = ((pi/6, 'π/6'), (5*pi/6, '5π/6'))
    p.line((0, .5), (2*pi, .5), RED_SOFT)
    p.graph(sin, 0, 2*pi, MID)
    a.label(66, p.at(0, .5)[1]-13, 'y = ½', RED, size=20)
    for (x, text), offset in zip(solutions, (16, -18)):
        a.dot(p.at(x, .5), color=RED)
        px, py = p.at(x, .5)
        a.label(px+offset, py+39, text, RED)


def r6_g07(a):
    a.label(240, 71, 'sin 2x = 0')
    a.arrow((52, 132), (428, 132), GUIDE)
    a.ring((390, 132), color=INK)
    a.dot((90, 132), (190, 132), (290, 132), color=RED)
    for x, value in ((90, '−π/2'), (190, '0'), (290, 'π/2'), (390, 'π')):
        a.label(x, 176, value)
    a.label(240, 231, '−π/2 ≤ x < π')


def r7_g01(a):
    p = Plot(a, (0, 3.6), (3, 24), (88, 24, 416, 242))
    def amount(t, initial):
        return 2*t + t*t/2 + initial
    t = 1.85
    low = p.at(t, amount(t, 5))
    high = p.at(t, amount(t, 9))
    a.guide(low, high)
    for initial, color in ((5, INK), (9, RED)):
        p.graph(lambda x: amount(x, initial), 0, 3.6, color)
    a.dot(low, high, color=RED)
    a.label(high[0]-35, (low[1]+high[1])/2+21, '+4 L', size=20)
    for initial in (5, 9):
        x, y = p.at(0, initial)
        a.label(x-33, y+7, f'{initial} L')


def r7_g02(a):
    p = Plot(a, (-.18, 3.22), (-2.3, 4.25), (46, 25, 434, 241))
    def value(x):
        return 2*x-2
    p.fill(value, lambda x: 0, 0, 1, FACE_DARK)
    p.fill(value, lambda x: 0, 1, 3, RED_FILL)
    p.line((0, -2), (0, 0), MID)
    p.line((3, 0), (3, 4), RED_SOFT)
    a.arrow(p.at(-.18, 0), p.at(3.22, 0))
    p.graph(value, 0, 3, INK)
    a.label(*p.at(.29, -.73), '−1')
    a.label(*p.at(2.53, 1.17), '+4', RED)


def r7_g03(a):
    p = Plot(a, (-1.55, 2.36), (-.8, 5.8), (49, 23, 431, 241))
    def upper(x):
        return x+2
    def lower(x):
        return x*x
    p.fill(upper, lower, -1, 2, RED_FILL)
    for curve in (upper, lower):
        p.graph(curve, p.xmin, -1, GUIDE)
        p.graph(curve, 2, p.xmax, GUIDE)
        p.graph(curve, -1, 2)
    a.dot(p.at(-1, 1), p.at(2, 4), color=RED)
    for x, text, dx in ((-1, 'x = −1', -8), (2, 'x = 2', 23)):
        px, py = p.at(x, upper(x))
        a.label(px+dx, py+38, text)


def r7_g04(a):
    def radius(t):
        return 67*sqrt(3*t+1)
    def section(t):
        return 231-190*t, radius(t)
    edges = [
        [(240+side*r, y) for y, r in map(section, sample(0, 1))]
        for side in (-1, 1)
    ]
    a.path(edges[0] + edges[1][::-1], "none", fill=FACE_LIGHT, closed=True)
    for edge in edges:
        a.path(edge, GUIDE)
    y, r = section(0)
    a.arc((240, y), r, .20*r, 180, 360, GUIDE, dash=a.hidden_dash(GUIDE))
    a.arc((240, y), r, .20*r, 0, 180, GUIDE)
    y, r = section(1)
    a.ellipse((240, y), r, .20*r, GUIDE)
    low_y, low_r = section(.46)
    top_y, top_r = section(.54)
    a.ellipse((240, low_y), low_r, .20*low_r, "none", fill=RED_FILL)
    a.path(((240-top_r, top_y), (240+top_r, top_y), (240+low_r, low_y),
            (240-low_r, low_y)), "none", fill=RED_FILL, closed=True)
    for side in (-1, 1):
        a.path(((240+side*top_r, top_y), (240+side*low_r, low_y)), RED_SOFT)
    a.arc((240, low_y), low_r, .20*low_r, 0, 180, RED_SOFT)
    a.ellipse((240, top_y), top_r, .20*top_r, "none", fill=RED_FILL)
    a.arc((240, top_y), top_r, .20*top_r, 180, 360, RED, dash=a.hidden_dash(RED))
    a.arc((240, top_y), top_r, .20*top_r, 0, 180, RED)


def r7_g05(a):
    # Ví dụ 02: từ 5 m đi tới 9 m rồi lùi về 8 m.
    start, finish, turn = 72, 312, 392
    for x, end in ((start, 224), (finish, 224), (turn, 176)):
        a.guide((x, 74), (x, end))
    a.arrow((52, 176), (428, 176), INK, head=14)
    a.arrow((start, 76), (turn, 76), RED, head=18)
    a.arrow((turn, 128), (finish, 128), INK, head=17)
    a.arrow((start, 224), (finish, 224), RED_SOFT, head=17)
    a.dot((start,176), (turn,176))
    a.dot((finish,176), color=RED)
    for x, y, value, color in ((232, 57, '+4 m', RED), (352, 117, '−1 m', INK),
                               (192, 256, '+3 m', RED), (start-14, 204, '5', INK),
                               (finish-14, 204, '8', RED), (turn+14, 204, '9', INK)):
        a.label(x, y, value, color)


def r8_g01(a):
    p = Plot(a, (0, 6.7), (0, 8.9), (66, 29, 422, 240))
    for x, y, fill in ((6, 6, FACE_DARK), (4, 8, RED_FILL)):
        a.path((p.at(0, 0), p.at(x, 0), p.at(0, y)), "none", fill=fill, closed=True)
    shared = ((0, 0), (4, 0), (2, 4), (0, 6))
    a.path((p.at(*point) for point in shared), RED, fill="#EFA7A4", closed=True)
    p.line((0, 6), (6, 0), INK)
    p.line((0, 8), (4, 0), INK)
    a.arrow(p.at(0, 0), p.at(6.7, 0), INK)
    a.arrow(p.at(0, 0), p.at(0, 8.9), INK)
    a.dot(p.at(2, 4), color=RED)


def r8_g02(a):
    p = Plot(a, (-.9, 7), (-4.55, 10.7), (43, 22, 435, 241))
    region = ((0, 0), (5, 0), (2, 6), (0, 8))
    boundary = [p.at(*point) for point in region]
    a.path(boundary, "none", fill=FACE_LIGHT, closed=True)
    def level(x, value):
        return x, (value-3*x)/2
    lo, hi = -.8, 6.8
    p.line(level(lo, 12), level(hi, 12), MID, dash="10 8")
    a.path(boundary, INK, closed=True)
    p.line(level(lo, 18), level(hi, 18), RED)
    a.arrow(p.at(5.62, -2.18), p.at(5.97, -.32), RED, head=14)
    a.dot(p.at(2, 6), color=RED)
    a.label(*p.at(5.36, 2.65), 'F = 18', RED)


def r8_g03(a):
    base, unit = 172, 18
    radius, half, height = 5*unit, 3*unit, 4*unit
    top = base-height
    for x, limit, result, admitted in ((124, 'Rộng ≤ 6 m', 'Đạt 24 m²', True),
                                       (356, 'Rộng < 6 m', 'Không đạt 24 m²', False)):
        rectangle = ((x-half,base), (x-half,top), (x+half,top), (x+half,base))
        if admitted:
            a.path(rectangle, "none", fill=RED_FILL, closed=True)
        a.path(((x+radius*cos(t), base-radius*sin(t)) for t in sample(0, pi)))
        a.path(((x-radius,base), (x+radius,base)))
        if admitted:
            a.path(rectangle, RED, closed=True)
            a.path(((x,base), (x+half,top)), INK)
        else:
            a.path(rectangle, RED_SOFT, dash="7 6")
        a.label(x, 215, limit)
        a.label(x, 246, result, RED if admitted else INK, size=20)


def r8_g04(a):
    p = Plot(a, (0, 6), (1.55, 6.5), (45, 63, 435, 240))
    def wave(t):
        return 4 + 2*cos((t-1)*pi/2)
    ruler_y = 42
    for t, label_offset in ((1, -31), (5, 31)):
        x, y = p.at(t, 6)
        a.guide((x, ruler_y), (x, y))
        a.label(x+label_offset, y-6, f'{t} s', size=20)
    p.graph(wave, 0, 1, MID)
    p.graph(wave, 1, 5)
    p.graph(wave, 5, 6, MID)
    a.arrow((p.at(2.25, 6)[0], ruler_y), (p.at(1, 6)[0], ruler_y), RED)
    a.arrow((p.at(3.75, 6)[0], ruler_y), (p.at(5, 6)[0], ruler_y), RED)
    a.label(p.at(3, 6)[0], ruler_y+8, 'T = 4 s', RED)
    a.dot(p.at(1, 6), p.at(5, 6), color=RED)


def r8_g05(a):
    a.label(240, 30, 'Tỉ lệ đạt')
    for x, label, values in ((97, 'Đơn giản', (90/100, 19/20)),
                             (240, 'Phức tạp', (8/20, 45/100)),
                             (383, 'Gộp', (98/120, 64/120))):
        combined = label == 'Gộp'
        if combined:
            a.path(((x-57,32),(x+57,32),(x+57,259),(x-57,259)), "none", fill=FACE_LIGHT, closed=True)
        for center, value, color, fill, text in zip((x-22, x+22), values, (INK, RED), (FACE_DARK, RED_FILL), 'AB'):
            top = 194-145*value
            a.path(((center-15,194),(center-15,top),(center+15,top),(center+15,194)),
                   color, fill=fill, closed=True)
            a.label(center, 221, text, color)
        a.label(x, 253, label)


def r8_g06(a):
    # Ví dụ 02: hai chu kì đưa mực nước vượt vạch 1,5 dm mà chưa tràn bình nón.
    base, rim, radius = 213, 45, 76
    mark_y = base-(base-rim)*.75
    a.guide((182,mark_y),(298,mark_y))
    a.label(240, mark_y-11, '1,5 dm')
    for center, height, label, color, fill in (
        (115, 1.5**(1/3), '1 chu kì', MID, FACE_DARK),
        (365, 4.5**(1/3), '2 chu kì', RED, RED_FILL),
    ):
        water_y = base-(base-rim)*height/2
        water_radius = radius*height/2
        a.path(((center-water_radius,water_y), (center+water_radius,water_y),
                (center,base)), "none", fill=fill, closed=True)
        water = (center, water_y)
        depth = .10*water_radius
        a.ellipse(water, water_radius, depth, "none", fill=fill)
        a.arc(water, water_radius, depth, 180, 360, color, dash=a.hidden_dash(color))
        a.arc(water, water_radius, depth, 0, 180, color)
        a.path(((center-radius,rim),(center,base),(center+radius,rim)))
        a.ellipse((center,rim), radius, .10*radius)
        a.label(center, 252, label, color)
