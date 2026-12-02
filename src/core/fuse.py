"""
FUSE geometry for Shape Studio - overlapping polygons merged into one

The outline is built from the members' own edges, so every corner of the
result is either an original vertex or an exact crossing point - nothing is
traced from pixels, nothing is rounded off:

    1. Take every ring (outline and holes) of every member, oriented so the
       member's material lies on the left of each edge (outlines get a
       positive signed area, holes a negative one).
    2. Split each edge where it crosses, or runs along, an edge of another
       member.
    3. Keep a piece if the point just to its right - outside its own
       member - is outside every other member too: then the piece is on
       the boundary of the union. Pieces lying on top of each other in the
       same direction are kept once; pieces running opposite ways (two
       members touching along an edge) both drop out.
    4. Chain the kept pieces into rings: the one with positive area is the
       outline, those with negative area are holes - gaps enclosed between
       members, or member holes nothing covers.

Pixels (Pillow only) do the checks either side: whether the members overlap
into one connected piece before, and whether the result covers the same
area as the members after.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from src.core.hollow import point_in_ring, validate_rings
from src.core.rigid import merge_collinear

EPS = 1e-9          # parameter tolerance along an edge
SIDE = 1e-3         # px: how far beside a piece its outside point is tested
PAD = 3             # px border around the check rasters


def _area2(ring):
    """Twice the signed area"""
    n = len(ring)
    return sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]
               for i in range(n))


def _key(p):
    return (round(p[0], 6), round(p[1], 6))


class _Member:
    """One polygon: outline + holes, oriented material-on-the-left"""

    def __init__(self, name, points, holes):
        self.name = name
        outer = [tuple(map(float, p)) for p in points]
        if _area2(outer) < 0:
            outer.reverse()
        self.outer = outer
        self.holes = []
        for hole in holes or []:
            h = [tuple(map(float, p)) for p in hole]
            if _area2(h) > 0:
                h.reverse()
            self.holes.append(h)
        xs = [p[0] for p in outer]
        ys = [p[1] for p in outer]
        self.bbox = (min(xs), min(ys), max(xs), max(ys))

    def rings(self):
        return [self.outer] + self.holes

    def contains(self, pt):
        """Strictly inside the material (holes excluded)"""
        x0, y0, x1, y1 = self.bbox
        if not (x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1):
            return False
        if not point_in_ring(pt, self.outer):
            return False
        return not any(point_in_ring(pt, h) for h in self.holes)


# ---------------------------------------------------------------------------
# Pixel checks
# ---------------------------------------------------------------------------

def _frame(members):
    x0 = math.floor(min(m.bbox[0] for m in members)) - PAD
    y0 = math.floor(min(m.bbox[1] for m in members)) - PAD
    x1 = math.ceil(max(m.bbox[2] for m in members)) + PAD
    y1 = math.ceil(max(m.bbox[3] for m in members)) + PAD
    return x0, y0, x1 - x0 + 1, y1 - y0 + 1


def _mask(outer, holes, frame):
    x0, y0, w, h = frame
    img = Image.new('L', (w, h), 0)
    draw = ImageDraw.Draw(img)
    draw.polygon([(x - x0, y - y0) for x, y in outer], fill=255)
    for hole in holes:
        draw.polygon([(x - x0, y - y0) for x, y in hole], fill=0)
    return img


def _count(img):
    return sum(img.point([0] + [1] * 255).histogram()[1:])


def check_overlap(members, frame=None):
    """Raise ValueError unless the members overlap into one connected piece.

    Two members overlap when they share area: each member's pixels are
    shrunk by one first, so touching along an edge or at a point does not
    count.
    """
    frame = frame or _frame(members)
    cores = [_mask(m.outer, m.holes, frame).filter(ImageFilter.MinFilter(3))
             for m in members]
    for m, core in zip(members, cores):
        if not core.getbbox():
            raise ValueError(f"FUSE: '{m.name}' is too thin to overlap anything")
    parent = list(range(len(members)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(members)):
        for j in range(i + 1, len(members)):
            a, b = members[i].bbox, members[j].bbox
            if a[0] > b[2] or b[0] > a[2] or a[1] > b[3] or b[1] > a[3]:
                continue
            if find(i) != find(j) and ImageChops.multiply(cores[i], cores[j]).getbbox():
                parent[find(i)] = find(j)

    groups = {}
    for i, m in enumerate(members):
        groups.setdefault(find(i), []).append(m.name)
    if len(groups) > 1:
        pieces = sorted(groups.values(), key=len, reverse=True)
        lone = [p[0] for p in pieces if len(p) == 1]
        if len(pieces) == 2 and lone:
            raise ValueError(f"FUSE: '{lone[-1]}' does not overlap the other members")
        text = ' | '.join(', '.join(p) for p in pieces)
        raise ValueError(f"FUSE: the members do not all overlap - separate pieces: {text}")


def check_result(members, outer, holes, frame=None):
    """Raise ValueError if the fused shape covers a different area than the
    members. Hole edges rasterize a pixel or so differently depending on
    which polygon draws them, so only differences wider than 2 px count."""
    frame = frame or _frame(members)
    union = Image.new('L', frame[2:], 0)
    for m in members:
        union = ImageChops.lighter(union, _mask(m.outer, m.holes, frame))
    result = _mask(outer, holes, frame)
    grow = ImageFilter.MaxFilter(5)
    extra = _count(ImageChops.subtract(result, union.filter(grow)))
    missing = _count(ImageChops.subtract(union, result.filter(grow)))
    if extra > 8 or missing > 8:
        raise ValueError(
            f"FUSE: internal check failed - the outline differs from the members "
            f"({extra} px extra, {missing} px missing)")


# ---------------------------------------------------------------------------
# Edge splitting
# ---------------------------------------------------------------------------

def _edges(members):
    """[(member index, a, b)] for every edge of every ring"""
    out = []
    for mi, m in enumerate(members):
        for ring in m.rings():
            n = len(ring)
            for k in range(n):
                a, b = ring[k], ring[(k + 1) % n]
                if _key(a) != _key(b):
                    out.append((mi, a, b))
    return out


def _cross(ax, ay, bx, by):
    return ax * by - ay * bx


def _split_points(edges):
    """For each edge, the (t, point) places where it must be split"""
    splits = [[] for _ in edges]
    boxes = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
             for _, a, b in edges]
    for i, (mi, a, b) in enumerate(edges):
        rx, ry = b[0] - a[0], b[1] - a[1]
        rr = rx * rx + ry * ry
        bi = boxes[i]
        for j in range(i + 1, len(edges)):
            mj, c, d = edges[j]
            if mj == mi:
                continue
            bj = boxes[j]
            if bi[0] > bj[2] + 1e-6 or bj[0] > bi[2] + 1e-6 or \
               bi[1] > bj[3] + 1e-6 or bj[1] > bi[3] + 1e-6:
                continue
            sx, sy = d[0] - c[0], d[1] - c[1]
            denom = _cross(rx, ry, sx, sy)
            qx, qy = c[0] - a[0], c[1] - a[1]
            scale = math.sqrt(rr * (sx * sx + sy * sy))
            if abs(denom) > 1e-12 * scale:
                t = _cross(qx, qy, sx, sy) / denom
                u = _cross(qx, qy, rx, ry) / denom
                if -EPS <= t <= 1 + EPS and -EPS <= u <= 1 + EPS:
                    # One point object for both edges, so the pieces meet
                    # exactly; an end of either edge is used as is
                    if t <= EPS:
                        p = a
                    elif t >= 1 - EPS:
                        p = b
                    elif u <= EPS:
                        p = c
                    elif u >= 1 - EPS:
                        p = d
                    else:
                        p = (a[0] + rx * t, a[1] + ry * t)
                    splits[i].append((min(max(t, 0.0), 1.0), p))
                    splits[j].append((min(max(u, 0.0), 1.0), p))
            elif abs(_cross(qx, qy, rx, ry)) <= 1e-9 * max(rr, 1.0):
                # Collinear: split each at the other's ends that lie on it
                ss = sx * sx + sy * sy
                for p in (c, d):
                    t = ((p[0] - a[0]) * rx + (p[1] - a[1]) * ry) / rr
                    if EPS < t < 1 - EPS:
                        splits[i].append((t, p))
                for p in (a, b):
                    u = ((p[0] - c[0]) * sx + (p[1] - c[1]) * sy) / ss
                    if EPS < u < 1 - EPS:
                        splits[j].append((u, p))
    return splits


def _boundary_pieces(members):
    """Pieces of member edges that lie on the union's boundary, as (p, q)
    with the union's material on the left"""
    edges = _edges(members)
    splits = _split_points(edges)
    pieces = []
    seen = set()
    for (mi, a, b), cuts in zip(edges, splits):
        points = [a] + [p for _, p in sorted(cuts, key=lambda c: c[0])] + [b]
        for p, q in zip(points, points[1:]):
            kp, kq = _key(p), _key(q)
            if kp == kq or (kp, kq) in seen:
                continue
            dx, dy = q[0] - p[0], q[1] - p[1]
            length = math.hypot(dx, dy)
            # Just outside the member, to the right of the piece
            mx = (p[0] + q[0]) / 2 + dy / length * SIDE
            my = (p[1] + q[1]) / 2 - dx / length * SIDE
            if any(m.contains((mx, my)) for k, m in enumerate(members) if k != mi):
                continue
            seen.add((kp, kq))
            pieces.append((p, q))
    return pieces


def _chain(pieces):
    """Join pieces into closed rings. Where several pieces leave one point
    (members touching at a corner), take the one turning furthest left,
    which keeps each ring tight."""
    outgoing = {}
    for idx, (p, q) in enumerate(pieces):
        outgoing.setdefault(_key(p), []).append(idx)
    used = [False] * len(pieces)
    rings = []
    for start in range(len(pieces)):
        if used[start]:
            continue
        ring = []
        idx = start
        start_key = _key(pieces[start][0])
        while True:
            used[idx] = True
            p, q = pieces[idx]
            ring.append(p)
            if _key(q) == start_key:
                break
            options = [k for k in outgoing.get(_key(q), []) if not used[k]]
            if not options:
                raise ValueError("FUSE: could not join the outline into a closed ring")
            if len(options) == 1:
                idx = options[0]
            else:
                dx, dy = q[0] - p[0], q[1] - p[1]

                def turn(k):
                    ex = pieces[k][1][0] - pieces[k][0][0]
                    ey = pieces[k][1][1] - pieces[k][0][1]
                    return math.atan2(_cross(dx, dy, ex, ey), dx * ex + dy * ey)
                idx = max(options, key=turn)
        rings.append(ring)
    return rings


# ---------------------------------------------------------------------------
# Main entry
# ---------------------------------------------------------------------------

def _tidy(v):
    """Whole numbers as int (as the rest of Shape Studio), else 3 decimals"""
    v = round(v, 3)
    return int(v) if v == int(v) else v


def fuse_polygons(polys):
    """Union of overlapping polygons as one outline with holes.

    Args:
        polys: [(name, points, holes)] - at least two polygons

    Returns:
        (outer, holes)

    Raises:
        ValueError: members don't all overlap, or the union can't be built
    """
    members = [_Member(name, points, holes) for name, points, holes in polys]
    if len(members) < 2:
        raise ValueError("FUSE needs at least two polygons")
    frame = _frame(members)
    check_overlap(members, frame)

    rings = [merge_collinear(r) for r in _chain(_boundary_pieces(members))]
    rings = [[(_tidy(x), _tidy(y)) for x, y in r] for r in rings]
    rings = [r for r in rings if len(r) >= 3 and abs(_area2(r)) > 1e-6]
    outers = [r for r in rings if _area2(r) > 0]
    holes = [r for r in rings if _area2(r) < 0]
    if len(outers) != 1:
        raise ValueError(f"FUSE: the union has {len(outers)} separate outlines, not one")
    outer = outers[0]

    reason = validate_rings(outer, holes)
    if reason:
        reason = reason.replace('hollows', 'holes').replace('hollow', 'hole')
        raise ValueError(
            f"FUSE: the merged shape touches itself at a point ({reason}) - "
            f"move one member slightly and try again")
    check_result(members, outer, holes, frame)
    return outer, holes
