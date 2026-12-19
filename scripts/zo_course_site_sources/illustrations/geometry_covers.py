from math import atan2, cos, degrees, hypot, radians, sin, sqrt
from .cover_scenes import GRID, GUIDE, INK, MID, RED, RED_SOFT, Scene

SIZE = (1440, 810)
MIST = (199, 190, 178, 60)
NEAR_FACE = (118, 111, 102, 61)


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def sides(face):
    return zip(face, face[1:] + face[:1])


def hidden_interval(start, end, face):
    """Clip a projected segment to the part behind a convex projected face."""
    a, b, c = face[:3]
    area = cross(a, b, c)
    sign = 1 if area > 0 else -1

    def depth_margin(p):
        u = cross(a, p, c) / area
        v = cross(a, b, p) / area
        depth = a[2] + u*(b[2]-a[2]) + v*(c[2]-a[2])
        return depth-p[2]-1e-8

    tests = [(sign*cross(a, b, start), sign*cross(a, b, end)) for a, b in sides(face)]
    tests.append((depth_margin(start), depth_margin(end)))
    lo, hi = 0., 1.
    for left, right in tests:
        if left < 0 and right < 0:
            return None
        if left < 0:
            lo = max(lo, left/(left-right))
        if right < 0:
            hi = min(hi, left/(left-right))
    return (lo, hi) if hi-lo > 1e-7 else None


def combine_intervals(intervals):
    combined = []
    for lo, hi in sorted(intervals):
        if combined and lo <= combined[-1][1]+1e-7:
            combined[-1] = (combined[-1][0], max(hi, combined[-1][1]))
        else:
            combined.append((lo, hi))
    return combined


def rim_clearance(start, end, position, rims, spacing):
    """Return the parameter gap needed at a nearer projected rim crossing."""
    x, y, depth = (p+position*(q-p) for p,q in zip(start,end))
    gaps = [0.]
    for a, b in rims:
        delta = cross(a,b,end)-cross(a,b,start)
        if abs(delta) < 1e-7 or abs(cross(a,b,start)+position*delta) > 1e-7*abs(delta):
            continue
        dx, dy = b[0]-a[0], b[1]-a[1]
        fraction = ((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)
        if -1e-7 <= fraction <= 1+1e-7 and a[2]+fraction*(b[2]-a[2]) > depth+1e-7:
            gaps.append(spacing*hypot(dx,dy)/abs(delta))
    return max(gaps)


class Art(Scene):
    """Adapt the R3 constructions to the shared SVG writer."""

    def __init__(self):
        super().__init__(canvas=SIZE)

    @staticmethod
    def paint(color):
        if isinstance(color, tuple):
            r, g, b, alpha = color
            return f'#{r:02x}{g:02x}{b:02x}', alpha / 255
        return color, 1

    def line(self, *pts, color=INK):
        self.path(pts, color)

    def right_angle(self, origin, first, second, size):
        def unit(point):
            dx, dy = point[0] - origin[0], point[1] - origin[1]
            length = hypot(dx, dy)
            return dx / length, dy / length

        ux, uy = unit(first)
        vx, vy = unit(second)
        projected_sine = abs(ux*vy - uy*vx)
        inset = self.mark_clearance(GUIDE, INK) / projected_sine

        def offset(u, v):
            return origin[0]+u*ux+v*vx, origin[1]+u*uy+v*vy

        self.path((offset(size, inset), offset(size, size), offset(inset, size)), GUIDE)

    def dash(self, a, b, color=GUIDE, *, hidden=False, connect_ends=False):
        if hidden:
            self.path((a, b), color, dash=self.hidden_dash(color))
            return
        size = 5 * self.scale
        gap = 5 * self.scale
        dx, dy = b[0] - a[0], b[1] - a[1]
        distance = hypot(dx, dy)
        if connect_ends:
            count = max(2, round((distance + gap) / (size + gap)))
            stride = distance / (count - 1 + size / (size + gap))
            size, gap = stride * size / (size + gap), stride * gap / (size + gap)
        width = self.stroke_width(color)
        self.path((a, b), color, dash=f'{max(size-width,0):.3f} {gap+width:.3f}')

    def fill_face(self, pts, fill):
        color, opacity = self.paint(fill)
        self.path(pts, 'none', fill=color, opacity=opacity, closed=True)

    def plane(self, pts, fill=MIST, color=INK):
        self.fill_face(pts, fill)
        self.path(pts, color, closed=True)

    def spatial_strokes(self, faces, *segments):
        # Draw behind-face spans first so the visible strokes stay continuous at crossings.
        visible, hidden = [], []
        rims = [rim for face in faces for rim in sides(face)]
        for start, end, color in segments:
            intervals = combine_intervals(span for face in faces if (span := hidden_interval(start, end, face)))
            bounds = sorted({0., 1., *(t for span in intervals for t in span)})
            spacing = self.mark_clearance(color, GUIDE)
            clearances = {t: rim_clearance(start, end, t, rims, spacing) for t in bounds[1:-1]}
            for lo, hi in zip(bounds, bounds[1:]):
                mid = (lo+hi)/2
                layer = hidden if any(a < mid < b for a, b in intervals) else visible
                lo += clearances.get(lo, 0.)
                hi -= clearances.get(hi, 0.)
                if hi <= lo:
                    continue
                points = [tuple(p + t*(q-p) for p, q in zip(start[:2], end[:2])) for t in (lo, hi)]
                if hypot(points[1][0]-points[0][0], points[1][1]-points[0][1]) > 1e-4:
                    layer.append((*points, color))
        for start, end, color in hidden:
            self.dash(start, end, color, hidden=True)
        for start, end, color in visible:
            self.line(start, end, color=color)

    def spatial_planes(self, faces, *segments):
        # Faces include projected depth as the third coordinate.
        edges = []
        for points, fill in faces:
            self.fill_face([p[:2] for p in points], fill)
            edges.extend((p, q, GUIDE) for p, q in sides(points))
        self.spatial_strokes([points for points, _ in faces], *edges, *segments)

    def point(self, *pts):
        self.dot(*pts)

    def angle_arc(self, center, radius, start, end, color=INK, *, side_color=INK):
        lo, hi = self.angle_limits(radius, radians(start), radians(end), color, side_color)
        self.arc(center, radius, radius, degrees(lo), degrees(hi), color)

    def angle_label(self, center, text):
        self.label(*center, text)


def project(x,y,z):
    return 420+470*x+250*y, 600-124*x+113*y-360*z


def surface(z=0):
    return [project(x,y,z) for x,y in ((0,0),(1,0),(1,1),(0,1))]


def view(x, y, z):
    # The fixed view is from above, so the larger z is nearer on a common viewing ray.
    return (*project(x, y, z), z)


def view_plane(z):
    return [(*point, z) for point in surface(z)]


def g01():
    a=Art()
    def p(x,y,z=0):
        return ((370+490*x+410*y)*1440/1672, (645-120*x+145*y-540*z)*810/941)
    for t in (-.2, .5, 1.2):
        a.line(p(t,-.2),p(t,1.2),color=GRID)
        a.line(p(-.2,t),p(1.2,t),color=GRID)
    route=(p(0,0),p(0,1),p(1,1),p(1,1,1))
    for start,end in zip(route,route[1:]):
        a.arrow(start,end,head=38)
    a.arrow(route[0],route[-1],color=RED,head=67)

    return a


def g02():
    a=Art(); h=(350,420); p=(1080,420)
    upper_y=115
    for y in (upper_y,590,2*h[1]-upper_y):
        a.dash(p,(h[0],y),connect_ends=True)
    a.line(h,p,color=RED)
    a.right_angle(h, p, (h[0],754), 48)
    a.point(p)
    a.line((h[0],67),(h[0],754))
    return a


def g03():
    a=Art(); c=(630,425); t=(810,245); v=(1100,535)
    radius=sqrt(2)*180
    for angle in (178, 220):
        q = (c[0] + radius*cos(radians(angle)), c[1] + radius*sin(radians(angle)))
        a.dash(t, q, connect_ends=True)
    a.ellipse(c,radius,radius)
    a.line(c,t)
    a.line((646,81),v,color=RED)
    # The shorter sides keep the mark clear of the circle near the tangent.
    a.right_angle(t, c, v, 36)
    a.point(c,t)
    return a


def g04():
    a = Art()
    level = .45

    def cut(x, z):
        return view(x, .54+.46*(z-level), z)

    flat = view_plane(level)
    tilted = [cut(x, z) for x, z in ((.12,-.04), (.88,-.04), (.88,1.04), (.12,1.04))]
    a.spatial_planes([(flat, MIST), (tilted, NEAR_FACE)])
    a.line(cut(.12, level)[:2], cut(.88, level)[:2], color=RED)
    for x, name in ((.33, 'S'), (.67, 'O')):
        px, py, _ = cut(x, level)
        a.dot((px,py), color=RED)
        a.label(px, py-34, name, RED, size=22)
    return a


def g05():
    art = Art()
    apex, left, front, right = (620, 72), (350, 494), (805, 727), (1060, 510)
    # The two visible faces meet at the front ridge. The opposite edge is behind them.
    art.fill_face((apex, left, front), MIST)
    art.fill_face((apex, front, right), NEAR_FACE)
    art.dash(left, right, hidden=True)
    art.line(apex, front, color=GUIDE)
    art.line(apex, left, color=GUIDE)
    art.line(front, right, color=GUIDE)
    # Opposite edges on the silhouette remain distinct even at thumbnail size.
    art.line(apex, right, color=RED)
    art.line(left, front, color=RED)
    return art


def g06():
    a=Art(); lower,upper=.07,.88
    # The cutting plane crosses both gray sheets. Only the intersections are red.
    # Its end edges sit beyond the parallel projected rims, with a clear gap.
    bottom, top = lower-.37, upper+.37
    cutter=[view(x,.52,z) for x,z in ((.16,bottom),(.84,bottom),(.84,top),(.16,top))]
    a.spatial_planes([(view_plane(lower), MIST), (view_plane(upper), MIST), (cutter, NEAR_FACE)],
                     *((view(.16,.52,z),view(.84,.52,z),RED) for z in (lower,upper)))

    return a


def g07():
    a=Art()
    def origin(u,v): return 155+380*u,145+225*v
    def target(u,v):
        x,y=origin(u,v); shift=625+115*v
        return x+shift,y+.37*shift
    corners=((0,0),(1,0),(1,1),(0,1))
    for uv in ((1,0),(0,1)):
        start, end = origin(*uv), target(*uv)
        tip = tuple(p + .95*(q-p) for p, q in zip(start, end))
        tail = tuple(p + .88*(q-p) for p, q in zip(start, end))
        a.dash(start,tail,GUIDE,connect_ends=True)
        a.arrow(tail,tip,GUIDE,head=29)
    a.plane([origin(u,v) for u,v in corners])
    a.plane([target(u,v) for u,v in corners],fill=NEAR_FACE,color=RED)
    a.label(345, 108, 'Hình gốc')
    a.label(1030, 726, 'Hình chiếu')

    return a


def g08():
    a = Art()
    origin = (852, 376)
    for start, direction, label, offset, color in (
        ((161, 302), (301, -82), 'a', (15, -28), INK),
        ((166, 454), (270, 167), 'b', (18, 77), MID),
    ):
        dx, dy = direction
        for base, name in ((start, label), (origin, label+'′')):
            end = (base[0]+dx, base[1]+dy)
            a.line(base, end, color=color)
            a.label(end[0]+offset[0], end[1]+offset[1], name, color)
    a.arrow((550, 377), (737, 377), GUIDE, head=34)
    start = degrees(atan2(-82, 301)) % 360
    end = degrees(atan2(167, 270)) + 360
    a.angle_arc(origin, 143, start, end, color=RED)
    return a


def g09():
    a = Art()
    # Top view of the floor, as in the lesson's two tests in the same direction.
    a.plane([(305, 135), (1135, 135), (1135, 675), (305, 675)], fill=MIST, color=GUIDE)
    x = 720
    for y in (300, 510):
        a.line((365,y), (1075,y))
        a.right_angle((x,y), (1075,y), (x,629), 52)
    a.line((x, 181), (x, 629), color=RED)
    return a


def g10():
    a=Art(); left,right=(292,570),(1178,570); middle=(735,570)
    a.plane([left,right,(1095,700),(209,700)],fill=MIST,color=GUIDE)
    a.plane([left,right,(1088,232),(202,232)],fill=NEAR_FACE,color=GUIDE)
    a.line(left,right)
    a.line(middle,(653,262),color=RED_SOFT); a.line(middle,(661,686),color=RED_SOFT)
    angles=[degrees(atan2(y-middle[1],x-middle[0]))%360 for x,y in ((661,686),(653,262))]
    a.angle_arc(middle,111,*angles,color=RED,side_color=RED_SOFT)
    return a


def g11():
    a=Art(); a.plane(surface(0),color=GUIDE)
    a.plane([project(0,0,0),project(1,0,0),project(1,0,1.05),project(0,0,1.05)],fill=NEAR_FACE,color=GUIDE)
    o, p = project(.57,0,0), project(.57,0,.78)
    right = project(1,0,0)
    a.line(project(0,0,0),right)
    a.line(o,p,color=RED)
    a.right_angle(o,right,p,49)

    return a


def g12():
    a = Art()
    lower, upper = 0, .96
    b, t = view(.5,.5,lower), view(.5,.5,upper)
    top = view_plane(upper)
    direction = project(1,.5,upper)
    a.spatial_planes([(view_plane(lower), NEAR_FACE), (top, MIST)],
                     (view(.5,0,lower), view(.5,1,lower), INK),
                     (view(0,.5,upper), view(1,.5,upper), INK))

    # The projected front rim cuts the perpendicular. Leave 1 pt on both sides
    # of that rim after accounting for the visible widths of the rounded strokes.
    occlusion_start, _ = hidden_interval(b, t, top)
    rim_y = b[1] + occlusion_start*(t[1]-b[1])
    dx, dy = direction[0]-t[0], direction[1]-t[1]
    projected_sine = abs(dx)/hypot(dx, dy)
    rim_gap = a.mark_clearance(RED, GUIDE)/projected_sine
    foot_gap = a.mark_clearance(RED, INK)/projected_sine
    hidden_top, hidden_bottom = t[1]+foot_gap, rim_y-rim_gap
    x = t[0]
    length, gap = a.hidden_pattern(RED)
    # Center the shared gap so both dashes at the ends of the short span stay legible.
    phase = (2*length+gap-(hidden_bottom-hidden_top))/2
    a.path(((x, hidden_top), (x, hidden_bottom)), RED, dash=a.hidden_dash(RED), dash_offset=phase)
    a.line((x, rim_y+rim_gap), b[:2], color=RED)

    a.right_angle(b[:2], project(.5,1,lower), t[:2], 44)
    a.right_angle(t[:2], direction, b[:2], 44)
    return a


def g13():
    a=Art()
    def ring(y,w):
        return [(720+w*x,y+w*z) for x,z in ((-1,-.04),(.68,-.295),(1,.022),(-.68,.295))]
    bottom,mid,top=ring(634,218),ring(425,316),ring(216,414)
    for ring_points, fill in ((bottom, NEAR_FACE), (top, MIST), (mid, MIST)):
        a.fill_face(ring_points, fill)
    a.dash(bottom[1],top[1],hidden=True)
    for points, color in ((bottom, MID), (mid, RED)):
        for i in (0,1):
            a.dash(points[i],points[i+1],color,hidden=True)
    for i in (0,2,3):
        a.line(bottom[i],top[i],color=GUIDE)
    for points, color in ((bottom, MID), (mid, RED)):
        a.path((points[2],points[3],points[0]),color)
    a.path(top,MID,closed=True)
    return a


def g14():
    a = Art()
    unit = 53
    start = (398,608)
    y = start[1]
    angle = radians(30)
    c = (start[0]+8*unit*cos(angle), y-8*unit*sin(angle))
    radius = 4*sqrt(2)*unit
    off = sqrt(radius**2-(y-c[1])**2)
    l, r = (c[0]-off,y), (c[0]+off,y)
    a.ellipse(c,radius,radius,color=GUIDE)
    a.line(start,(r[0]+125,y))
    a.line(start,c)
    a.line(c,l,color=RED)
    a.line(c,r,color=RED)
    a.dot(l,r,color=RED)
    a.label(start[0], y+95, 'A')
    a.label(c[0], c[1]-38, 'C')
    a.label(l[0], y+95, 'B₁', RED)
    a.label(r[0], y+95, 'B₂', RED)
    return a


def g15():
    a = Art()
    cx, cy, unit = 720, 405, 94
    a.ellipse((cx,cy), 5*unit, 3*unit, color=RED_SOFT)
    left, right = (cx-4*unit,cy), (cx+4*unit,cy)
    upper, lower = (cx+3*unit,cy-2.4*unit), (cx,cy+3*unit)
    a.line(left,lower,right,color=MID)
    a.line(left,upper,right)
    a.point(left,right)
    a.dot(upper,lower,color=RED)
    return a


def g16():
    a=Art()
    def tilted(x,y,z): return (project(x,y,z+x*.33))
    foot=tilted(1.25,.53,0)
    for y in (0,1):a.dash(tilted(1,y,0),tilted(1.45,y,0))
    a.dash(tilted(1.45,0,0),tilted(1.45,1,0))
    a.plane([tilted(x,y,0) for x,y in ((0,0),(1,0),(1,1),(0,1))],fill=NEAR_FACE,color=GUIDE)
    # A normal to z=.33x takes the sensor above the extended plane.
    sensor=project(1.25-.33*.85,.53,.33*1.25+.85)
    edge=tilted(1,.53,0)
    a.dash(edge,foot)
    a.line(foot,sensor,color=RED); a.point(sensor)
    a.dot(foot,color=RED)
    a.right_angle(foot, edge, sensor, 47)

    return a


def g17():
    a = Art()
    # Ví dụ 05: cùng hình chiếu (1; 2), khác cao độ 1 và −1.
    center = (435, 365)
    a.line((210, 545), (660, 185), color=RED)
    a.line((210, 185), (660, 545))
    a.point(center)
    a.label(435, 519, '(1; 2)')
    a.label(435, 660, 'Nhìn từ trên')

    x, upper, lower = 945, 234, 496
    a.guide((x, upper), (x, lower))
    for y, color, text in ((upper, RED, 'z = 1'), (lower, INK, 'z = −1')):
        a.line((790, y), (x, y), color=color)
        a.dot((x, y), color=color)
        a.label(1101, y+24, text, color)
    a.label(945, 660, 'So độ cao')
    return a


def g18():
    a=Art(); o=(727,540); l=(285,540); r=(1169,540)
    p=(o[0]-360*.5,o[1]-360*sqrt(3)/2)
    a.arrow(o,l,head=40); a.arrow(o,r,head=40); a.arrow(o,p,head=40)
    a.angle_arc(o,130,180,240)
    a.angle_arc(o,188,240,360,color=RED)
    a.angle_label((507,427),'60°'); a.angle_label((864,332),'120°')

    return a


def g19():
    a=Art(); c=(674,405); r=315
    a.arc(c,r,105,180,360,color=GUIDE,dash=a.hidden_dash(GUIDE))
    a.arc(c,r,105,0,180,color=GUIDE)
    a.ellipse(c,r,r)
    def ray(ratio):
        return c[0]+.8*r*ratio,c[1]-.6*r*ratio
    ratios=(.31,1,1.53)
    inside,boundary,outside=map(ray,ratios)
    for point,ratio in zip((inside,boundary,outside),ratios):
        assert abs(hypot(point[0]-c[0],point[1]-c[1])-ratio*r)<1e-8
    a.dash(boundary,outside,connect_ends=True)
    a.dash(c,boundary,RED,hidden=True)
    a.point(c,inside,boundary,outside)
    return a
