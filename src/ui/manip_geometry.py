"""
Geometry helpers for interactive canvas manipulation.

Pure functions (no Tk) so the hit-testing, handle maths and command
building can be tested on their own. Coordinates are canvas pixels
unless a name says otherwise.
"""
import math

from src.core.shape import Line, Polygon, ShapeGroup
from src.composition.deform import _compute_centroid, _compute_principal_axis

MIN_FACTOR = 0.05          # smallest scale factor a handle drag may produce


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------

def leaf_shapes(shape):
    """Lines and polygons that make up a shape (groups flattened)."""
    if isinstance(shape, ShapeGroup):
        return shape.get_members(recursive=True)
    return [shape]


def shape_rings(shape):
    """Outline rings of a shape as [(points, closed), ...]."""
    rings = []
    for leaf in leaf_shapes(shape):
        geom = leaf.attrs['geometry']
        if isinstance(leaf, Line):
            rings.append(([tuple(geom['start']), tuple(geom['end'])], False))
        elif isinstance(leaf, Polygon):
            rings.append(([tuple(p) for p in geom['points']], True))
            for hole in leaf.get_holes():
                rings.append(([tuple(p) for p in hole], True))
    return rings


def bbox(shapes):
    """Axis-aligned (x0, y0, x1, y1) around the given shapes, or None."""
    xs, ys = [], []
    for shape in shapes:
        for points, _closed in shape_rings(shape):
            xs.extend(p[0] for p in points)
            ys.extend(p[1] for p in points)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def top_level_name(shapes, name):
    """Climb from a shape to the outermost group that contains it."""
    seen = set()
    while name in shapes and name not in seen:
        seen.add(name)
        parent = shapes[name].attrs['relationships'].get('group')
        if not parent or parent not in shapes:
            break
        name = parent
    return name


# ---------------------------------------------------------------------------
# Hit testing
# ---------------------------------------------------------------------------

def point_in_ring(pt, ring):
    """Even-odd point-in-polygon test."""
    x, y = pt
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xi:
                inside = not inside
    return inside


def dist_to_segment(pt, a, b):
    """Distance from pt to the segment a-b."""
    px, py = pt
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def hit_leaf(leaf, pt, tol):
    """True if pt is on a line, or inside / on the outline of a polygon."""
    geom = leaf.attrs['geometry']
    reach = tol + leaf.attrs['style'].get('width', 1) / 2
    if isinstance(leaf, Line):
        return dist_to_segment(pt, geom['start'], geom['end']) <= reach
    points = [tuple(p) for p in geom['points']]
    if len(points) < 2:
        return False
    rings = [points] + [[tuple(p) for p in h] for h in leaf.get_holes()]
    for ring in rings:
        for i in range(len(ring)):
            if dist_to_segment(pt, ring[i], ring[(i + 1) % len(ring)]) <= reach:
                return True
    if len(points) < 3 or not point_in_ring(pt, points):
        return False
    return not any(point_in_ring(pt, h) for h in rings[1:])


def pick(shapes, pt, tol, open_group=None):
    """Top-level shape names under pt, topmost first (no duplicates).

    open_group names a group whose direct members are reported instead
    of the group itself (used to add/remove members of a selection group).
    """
    best = {}                                   # candidate name -> highest z hit
    for name, shape in shapes.items():
        if top_level_name(shapes, name) != name:
            continue
        if name == open_group and isinstance(shape, ShapeGroup):
            candidates = [(m.name, m) for m in shape.get_members()]
        else:
            candidates = [(name, shape)]
        for cand_name, cand in candidates:
            for leaf in leaf_shapes(cand):
                if hit_leaf(leaf, pt, tol):
                    z = leaf.attrs['style']['z_coord']
                    if cand_name not in best or z > best[cand_name]:
                        best[cand_name] = z
    return sorted(best, key=lambda n: best[n], reverse=True)



def names_in_rect(shapes, rect):
    """Top-level shape names lying wholly inside rect (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = rect
    result = []
    for name in shapes:
        top = top_level_name(shapes, name)
        if top != name:
            continue
        box = bbox([shapes[name]])
        if box and box[0] >= x0 and box[1] >= y0 and box[2] <= x1 and box[3] <= y1:
            result.append(name)
    return result


# ---------------------------------------------------------------------------
# Handle maths
# ---------------------------------------------------------------------------

def _ratio(center_val, start_val, cur_val):
    """Factor that maps start_val to cur_val about center_val."""
    span = start_val - center_val
    if abs(span) < 1.0:
        return 1.0
    return max(MIN_FACTOR, (cur_val - center_val) / span)


def scale_factor(center, start, cur):
    """Uniform factor from the drag's distance to the centre."""
    d0 = math.hypot(start[0] - center[0], start[1] - center[1])
    if d0 < 1.0:
        return 1.0
    d1 = math.hypot(cur[0] - center[0], cur[1] - center[1])
    return max(MIN_FACTOR, d1 / d0)


def resize_factors(center, start, cur, use_x=True, use_y=True):
    """Per-axis factors from a drag about the centre."""
    fx = _ratio(center[0], start[0], cur[0]) if use_x else 1.0
    fy = _ratio(center[1], start[1], cur[1]) if use_y else 1.0
    return fx, fy


def rotation_angle(center, start, cur, snap=None):
    """Degrees swept from start to cur about center (clockwise on screen
    is positive, matching ROTATE). snap rounds to a multiple of snap."""
    a0 = math.atan2(start[1] - center[1], start[0] - center[0])
    a1 = math.atan2(cur[1] - center[1], cur[0] - center[0])
    angle = math.degrees(a1 - a0)
    angle = (angle + 180.0) % 360.0 - 180.0
    if snap:
        angle = round(angle / snap) * snap
    return angle


def principal_frame(points):
    """(centroid, major_u, minor_u, extents) of a polygon, using the same
    axes as DEFORM. extents = (major_min, major_max, minor_min, minor_max)
    as projections relative to the centroid."""
    c = _compute_centroid(points)
    major_u, minor_u = _compute_principal_axis(points, c)
    pm = [(p[0] - c[0]) * major_u[0] + (p[1] - c[1]) * major_u[1] for p in points]
    pn = [(p[0] - c[0]) * minor_u[0] + (p[1] - c[1]) * minor_u[1] for p in points]
    return c, major_u, minor_u, (min(pm), max(pm), min(pn), max(pn))


def frame_point(frame, a, b):
    """Canvas point at major projection a, minor projection b."""
    c, mu, nu, _ext = frame
    return (c[0] + a * mu[0] + b * nu[0], c[1] + a * mu[1] + b * nu[1])


def frame_coords(frame, pt):
    """(major, minor) projections of pt relative to the frame centroid."""
    c, mu, nu, _ext = frame
    rx, ry = pt[0] - c[0], pt[1] - c[1]
    return rx * mu[0] + ry * mu[1], rx * nu[0] + ry * nu[1]


def deform_factors(frame, start, cur, use_major=True, use_minor=True):
    """(major_factor, minor_factor) from a drag in the principal frame."""
    s = frame_coords(frame, start)
    e = frame_coords(frame, cur)
    fa = _ratio(0.0, s[0], e[0]) if use_major else 1.0
    fb = _ratio(0.0, s[1], e[1]) if use_minor else 1.0
    return fa, fb


# ---------------------------------------------------------------------------
# Command text
# ---------------------------------------------------------------------------

def fmt(value, places=3):
    """Compact number: 1.0 -> '1', 1.2500 -> '1.25', -0.0 -> '0'."""
    text = f"{value:.{places}f}"
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return '0' if text in ('-0', '') else text


def move_cmd(name, dx, dy):
    return f"MOVE {name} {fmt(dx, 0)},{fmt(dy, 0)}"


def scale_cmd(name, factor):
    return f"SCALE {name} {fmt(factor)}"


def resize_cmd(name, fx, fy):
    return f"RESIZE {name} {fmt(fx)} {fmt(fy)}"


def rotate_cmd(name, angle):
    return f"ROTATE {name} {fmt(angle, 1)}"


def reflect_cmd(name, axis):
    return f"REFLECT {name} AXIS={axis}"


def deform_cmd(name, major_factor, minor_factor):
    return f"DEFORM {name} AXIS=major ALONG={fmt(major_factor)} ACROSS={fmt(minor_factor)}"
