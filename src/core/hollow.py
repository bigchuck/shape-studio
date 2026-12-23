"""
Hollow geometry for Shape Studio - brush-stroke hollows inside a polygon

A hollow is a region cut out of a polygon, set in from its outline by a rim
of varying width, like a brush stroke following the edge. Several hollows
may sit side by side, separated by walls. Each hollow may break out to the
outside through a channel; at most one break-out per hollow keeps the
result in one piece.

Hollow regions are found in pixels (Pillow only), then turned back into
vectors:
    1. Rasterize the polygon into a mask with a small border.
    2. Depth map: repeated erosion, alternating square and cross kernels
       (an octagonal approximation of distance from the outline).
    3. Hollow = pixels deeper than a smoothly varying rim width.
    4. Walls: straight bands of varying width, each cutting the largest
       piece so far across its own principal axis, so walls run in varied
       directions; connected pieces are the hollows. A doorway wall leaves
       a gap, so the hollow it would split stays one hollow with spurs.
    5. Trace each hollow's outline along pixel edges, simplify it to a few
       angular points, and roughen it with small angular jogs kept inside
       an allowed region (rim and walls never drop below a floor).
    6. Break-outs: a straight channel from a hollow to the outside splices
       the hollow's ring into the outer ring. The outer ring is otherwise
       kept exactly. Hollows that do not break out become holes.
    7. Plug: optionally plug some holes, leaving solid chunks.
"""
import math
from collections import deque

from PIL import Image, ImageDraw, ImageChops, ImageFilter

PAD = 4                         # empty border around the raster
_UNIT_LUT = [0] + [1] * 255     # 0 -> 0, anything else -> 1
_BINARY_LUT = [0] + [255] * 255


# ---------------------------------------------------------------------------
# Raster helpers
# ---------------------------------------------------------------------------

def _rasterize(points, holes=()):
    """Polygon mask (holes left empty) with a PAD border. Returns (mask, (x0, y0))."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0 = int(math.floor(min(xs))) - PAD
    y0 = int(math.floor(min(ys))) - PAD
    w = int(math.ceil(max(xs))) - x0 + PAD + 1
    h = int(math.ceil(max(ys))) - y0 + PAD + 1
    mask = Image.new('L', (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon([(x - x0, y - y0) for x, y in points], fill=255)
    for hole in holes:
        draw.polygon([(x - x0, y - y0) for x, y in hole], fill=0)
    return mask, (x0, y0)


def _erode_cross(img):
    """Erode by a plus-shaped kernel. Relies on a zero border (offset wraps)."""
    out = img
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        out = ImageChops.darker(out, ImageChops.offset(img, dx, dy))
    return out


def _dilate(img, radius):
    """Dilate a binary mask by about radius pixels."""
    if radius <= 0:
        return img
    size = 2 * int(round(radius)) + 1
    return img.filter(ImageFilter.MaxFilter(size))


def depth_map(mask, limit):
    """Approximate distance from the outside for each inside pixel.

    Repeated erosion alternating square and cross kernels gives an
    octagonal distance. Values are capped at limit.
    """
    depth = mask.point(_UNIT_LUT)
    current = mask
    for k in range(1, limit):
        if k % 2:
            current = current.filter(ImageFilter.MinFilter(3))
        else:
            current = _erode_cross(current)
        if not current.getbbox():
            break
        depth = ImageChops.add(depth, current.point(_UNIT_LUT))
    return depth


def smooth_field(size, lo, hi, wavelength, rng):
    """Smoothly varying values in [lo, hi] over an image of size."""
    w, h = size
    cells_x = max(2, int(round(w / wavelength)) + 1)
    cells_y = max(2, int(round(h / wavelength)) + 1)
    small = Image.new('L', (cells_x, cells_y))
    small.putdata([rng.randint(0, 255) for _ in range(cells_x * cells_y)])
    field = small.resize(size, Image.BICUBIC)
    lut = [int(round(lo + (hi - lo) * v / 255)) for v in range(256)]
    return field.point(lut)


# ---------------------------------------------------------------------------
# Components and tracing
# ---------------------------------------------------------------------------

def label_components(mask, min_area):
    """4-connected components of a binary mask.

    Returns:
        List of sets of (x, y) pixels, largest first, each >= min_area
    """
    w, h = mask.size
    data = bytearray(mask.tobytes())
    comps = []
    for start in range(w * h):
        if not data[start]:
            continue
        pixels = []
        queue = deque([start])
        data[start] = 0
        while queue:
            i = queue.popleft()
            x, y = i % w, i // w
            pixels.append((x, y))
            for j in ((i - 1) if x > 0 else -1, (i + 1) if x < w - 1 else -1,
                      (i - w) if y > 0 else -1, (i + w) if y < h - 1 else -1):
                if j >= 0 and data[j]:
                    data[j] = 0
                    queue.append(j)
        if len(pixels) >= min_area:
            comps.append(set(pixels))
    comps.sort(key=len, reverse=True)
    return comps


def trace_outline(pixels):
    """Outer outline of a pixel set, along pixel edges.

    Each pixel side facing outside becomes a directed unit edge, clockwise
    in screen coordinates (inside on the right). Edges are chained into
    loops, turning right first at pinch points so loops never touch
    themselves. The loop with the largest area is the outer outline; inner
    loops (islands) are dropped.

    Returns:
        List of (x, y) grid-corner points
    """
    out_edges = {}
    for x, y in pixels:
        if (x, y - 1) not in pixels:
            out_edges.setdefault((x, y), []).append((x + 1, y))
        if (x + 1, y) not in pixels:
            out_edges.setdefault((x + 1, y), []).append((x + 1, y + 1))
        if (x, y + 1) not in pixels:
            out_edges.setdefault((x + 1, y + 1), []).append((x, y + 1))
        if (x - 1, y) not in pixels:
            out_edges.setdefault((x, y + 1), []).append((x, y))

    loops = []
    while out_edges:
        start = next(iter(out_edges))
        loop = [start]
        cur = start
        nxt = out_edges[cur].pop()
        if not out_edges[cur]:
            del out_edges[cur]
        while True:
            d_in = (nxt[0] - cur[0], nxt[1] - cur[1])
            cur = nxt
            if cur == start and cur not in out_edges:
                break
            loop.append(cur)
            options = out_edges.get(cur)
            if not options:
                break
            if len(options) == 1:
                nxt = options.pop()
            else:
                # Prefer right turn, then straight, then left
                right = (-d_in[1], d_in[0])
                order = [right, d_in, (d_in[1], -d_in[0])]
                ranked = sorted(options, key=lambda p: order.index(
                    (p[0] - cur[0], p[1] - cur[1]))
                    if (p[0] - cur[0], p[1] - cur[1]) in order else 3)
                nxt = ranked[0]
                options.remove(nxt)
            if not options:
                del out_edges[cur]
        if len(loop) >= 4:
            loops.append(loop)

    if not loops:
        return []
    return max(loops, key=lambda l: abs(ring_area(l)))


def _dp(points, tol):
    """Douglas-Peucker on an open polyline (keeps both ends)."""
    if len(points) < 3:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        seg = math.hypot(dx, dy)
        best, best_i = -1.0, None
        for i in range(a + 1, b):
            px, py = points[i]
            if seg == 0:
                d = math.hypot(px - ax, py - ay)
            else:
                d = abs(dy * px - dx * py + bx * ay - by * ax) / seg
            if d > best:
                best, best_i = d, i
        if best_i is not None and best > tol:
            keep[best_i] = True
            stack.append((a, best_i))
            stack.append((best_i, b))
    return [p for p, k in zip(points, keep) if k]


def simplify_ring(ring, tol):
    """Douglas-Peucker on a closed ring."""
    if len(ring) < 4:
        return list(ring)
    far = max(range(len(ring)), key=lambda i: math.dist(ring[0], ring[i]))
    a = _dp(ring[:far + 1], tol)
    b = _dp(ring[far:] + [ring[0]], tol)
    return a[:-1] + b[:-1]


# ---------------------------------------------------------------------------
# Vector helpers
# ---------------------------------------------------------------------------

def ring_area(ring):
    n = len(ring)
    return sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]
               for i in range(n)) / 2


def point_in_ring(pt, ring):
    x, y = pt
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


def _segment_hit(p1, p2, q1, q2):
    """Proper intersection of segments p1p2 and q1q2.

    Returns:
        (t, u) parameters along each segment, or None
    """
    rx, ry = p2[0] - p1[0], p2[1] - p1[1]
    sx, sy = q2[0] - q1[0], q2[1] - q1[1]
    denom = rx * sy - ry * sx
    if abs(denom) < 1e-12:
        return None
    qpx, qpy = q1[0] - p1[0], q1[1] - p1[1]
    t = (qpx * sy - qpy * sx) / denom
    u = (qpx * ry - qpy * rx) / denom
    if 0 <= t <= 1 and 0 <= u <= 1:
        return t, u
    return None


def _segments_cross(p1, p2, q1, q2):
    """Segments intersect (including touching)."""
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def on_seg(a, b, c):
        return (min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9 and
                min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9)

    o1, o2 = orient(p1, p2, q1), orient(p1, p2, q2)
    o3, o4 = orient(q1, q2, p1), orient(q1, q2, p2)
    if o1 != o2 and o3 != o4:
        return True
    if o1 == 0 and on_seg(p1, p2, q1):
        return True
    if o2 == 0 and on_seg(p1, p2, q2):
        return True
    if o3 == 0 and on_seg(q1, q2, p1):
        return True
    if o4 == 0 and on_seg(q1, q2, p2):
        return True
    return False


def ring_is_simple(ring):
    """No two non-adjacent edges touch, and no repeated vertices."""
    n = len(ring)
    if n < 3 or len(set(ring)) != n:
        return False
    for i in range(n):
        a1, a2 = ring[i], ring[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _segments_cross(a1, a2, ring[j], ring[(j + 1) % n]):
                return False
    return True


def rings_disjoint(ring_a, ring_b):
    """No edge of one ring touches an edge of the other."""
    for i in range(len(ring_a)):
        a1, a2 = ring_a[i], ring_a[(i + 1) % len(ring_a)]
        for j in range(len(ring_b)):
            if _segments_cross(a1, a2, ring_b[j], ring_b[(j + 1) % len(ring_b)]):
                return False
    return True


def validate_rings(outer, holes):
    """Check an outer ring with holes is a valid hollowed polygon.

    Returns:
        None if valid, else a reason string
    """
    if not ring_is_simple(outer):
        return "outer outline intersects itself"
    for k, hole in enumerate(holes):
        if not ring_is_simple(hole):
            return f"hollow {k + 1} intersects itself"
        if not rings_disjoint(outer, hole):
            return f"hollow {k + 1} touches the outer outline"
        if not point_in_ring(hole[0], outer):
            return f"hollow {k + 1} lies outside the shape"
        for m in range(k):
            if not rings_disjoint(hole, holes[m]):
                return f"hollows {m + 1} and {k + 1} touch"
            if point_in_ring(hole[0], holes[m]) or point_in_ring(holes[m][0], hole):
                return f"hollows {m + 1} and {k + 1} overlap"
    return None


# ---------------------------------------------------------------------------
# Hollow construction
# ---------------------------------------------------------------------------

def _principal_axis(pts):
    """Centroid, unit principal (long) axis and roundness of a set of points.

    Roundness is the ratio of spread across the long axis to spread along
    it: 0 for points on a line, 1 for a circle or square.
    """
    n = len(pts)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - cx) ** 2 for p in pts)
    syy = sum((p[1] - cy) ** 2 for p in pts)
    sxy = sum((p[0] - cx) * (p[1] - cy) for p in pts)
    angle = 0.5 * math.atan2(2 * sxy, sxx - syy)
    mid = (sxx + syy) / 2
    rad = math.hypot((sxx - syy) / 2, sxy)
    roundness = math.sqrt(max(mid - rad, 0) / (mid + rad)) if mid + rad > 0 else 1.0
    return cx, cy, math.cos(angle), math.sin(angle), roundness


def _split_cell(cell, p, d):
    """Split a convex polygon by the line through p along d.

    Returns:
        (left, right) polygons, either possibly empty
    """
    def side(v):
        return d[0] * (v[1] - p[1]) - d[1] * (v[0] - p[0])

    left, right = [], []
    n = len(cell)
    for i in range(n):
        u, v = cell[i], cell[(i + 1) % n]
        su, sv = side(u), side(v)
        (left if su >= 0 else right).append(u)
        if (su >= 0) != (sv >= 0):
            t = su / (su - sv)
            x = (u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t)
            left.append(x)
            right.append(x)
    return left, right


def _sample(mask, step=3):
    """Pixels of a binary mask on a step grid."""
    box = mask.getbbox()
    if not box:
        return []
    bx, by = box[0], box[1]
    crop = mask.crop(box)
    w, h = crop.size
    data = crop.tobytes()
    return [(x + bx, y + by) for y in range(0, h, step) for x in range(0, w, step)
            if data[y * w + x]]


_STUB_MIN = 0.25     # a doorway stub is at least this fraction of its wall


def _door_segments(mask, px, py, dx, dy, t0, t1, gap_frac, gap_floor, pos, rng):
    """Parts of a wall to keep when it gets a doorway.

    The doorway is a gap of gap_frac of the wall's length (at least
    gap_floor px) where the wall's centre line runs through the piece.
    pos 'end' puts it at one end, leaving a single spur; 'middle' leaves
    two stubs; 'any' places it at random. Every kept stub is at least
    _STUB_MIN of the wall; where that can't be met the gap moves to an end,
    and a wall too short for any stub is left out.

    Returns:
        List of (ta, tb) ranges along the centre line to draw
    """
    data, w, h = mask.tobytes(), mask.size[0], mask.size[1]
    inside = []
    t = t0
    while t <= t1:
        x, y = int(px + dx * t), int(py + dy * t)
        if 0 <= x < w and 0 <= y < h and data[y * w + x]:
            inside.append(t)
        t += 1.0
    if not inside:
        return [(t0, t1)]
    lo, hi = inside[0], inside[-1]
    length = hi - lo
    gap = max(gap_frac * length, gap_floor)
    stub = _STUB_MIN * length
    if gap > length - stub:
        return []
    mode = pos
    if mode == 'any':
        g0 = rng.uniform(lo, hi - gap)
        if g0 - lo < stub or hi - (g0 + gap) < stub:
            mode = 'end'
        else:
            return [(t0, g0), (g0 + gap, t1)]
    if mode == 'middle':
        if length - gap < 2 * stub:
            mode = 'end'
        else:
            g0 = rng.uniform(lo + stub, hi - stub - gap)
            return [(t0, g0), (g0 + gap, t1)]
    if rng.random() < 0.5:
        return [(lo + gap, t1)]
    return [(t0, hi - gap)]


def _drop_islands(region, original, wall_px):
    """Open wall bits that touch neither rim nor outside back into the hollow.

    A wall that ends in other walls' doorways at both ends would float
    inside the hollow, which a ring with holes cannot describe.
    """
    wall_px = ImageChops.multiply(wall_px, original)
    box = wall_px.getbbox()
    if not box:
        return region
    outside = original.point(lambda v: 0 if v else 255)
    for comp in label_components(wall_px.crop(box), 1):
        comp_mask = Image.new('L', region.size, 0)
        ImageDraw.Draw(comp_mask).point([(x + box[0], y + box[1]) for x, y in comp], fill=255)
        if not ImageChops.multiply(_dilate(comp_mask, 1), outside).getbbox():
            region = ImageChops.lighter(region, comp_mask)
    return region


def _walls(region, count, wall_min, wall_max, spread, rng,
           along=0.0, tilt_min=0.0, tilt_max=25.0,
           door=0.0, door_gap=(0.2, 0.5), door_pos='any', gap_floor=0.0):
    """Cut count straight walls of varying width into a hollow region.

    The region is split recursively: each wall cuts the largest piece so far
    across that piece's own principal axis, tilted at random and tapering
    from one end to the other. Since every piece has its own axis, the walls
    run in varied directions. Pieces are convex cells bounded by earlier
    walls' centre lines, and a wall is clipped to its cell, so later walls
    end on earlier ones. The cut position is an area fraction along the
    axis: the middle blended with a random point by spread (0 = halve the
    piece, 1 = anywhere from 25% to 75%).

    along: chance, scaled by the piece's roundness, that a wall runs along
        the piece's long axis instead of across it (0 = always across).
    tilt_min, tilt_max: each wall is tilted by an angle in this range
        (degrees), to a random side. The defaults draw the same random
        numbers as before these options existed.
    door: chance each wall gets a doorway (see _door_segments), so the
        hollow it would split stays one hollow. The wall still splits the
        piece for later walls. Doorway tips are square.
    door_gap: (min, max) doorway width as a fraction of the wall's length
    door_pos: 'any', 'end' (one spur) or 'middle' (two stubs)
    gap_floor: narrowest doorway, px, so roughening can't pinch it shut
    """
    if count <= 0:
        return region
    box = region.getbbox()
    if not box:
        return region
    original = region
    wall_px = None

    def piece(cell):
        cell_mask = Image.new('L', region.size, 0)
        ImageDraw.Draw(cell_mask).polygon(cell, fill=255)
        mask = ImageChops.multiply(region, cell_mask)
        return [mask.histogram()[255], cell, cell_mask, mask]

    x0, y0, x1, y1 = box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2
    pieces = [piece([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])]
    for _ in range(count):
        best = max(pieces, key=lambda pc: pc[0])
        area, cell, cell_mask, mask = best
        pts = _sample(mask)
        if len(pts) < 10:
            break
        pieces.remove(best)
        cx, cy, ax, ay, roundness = _principal_axis(pts)
        # Cutting along the long axis = cutting across the short one
        if along > 0 and rng.random() < along * roundness:
            ax, ay = -ay, ax
        proj = sorted((p[0] - cx) * ax + (p[1] - cy) * ay for p in pts)
        q = 0.5 + spread * rng.uniform(-0.25, 0.25)
        s = proj[int(q * (len(proj) - 1))]
        px, py = cx + ax * s, cy + ay * s
        if tilt_min <= 0:
            tilt = rng.uniform(-tilt_max, tilt_max)
        else:
            tilt = rng.uniform(tilt_min, tilt_max) * rng.choice((-1, 1))
        tilt = math.radians(tilt)
        # Wall direction: perpendicular to the axis, tilted
        dx = -ay * math.cos(tilt) - ax * math.sin(tilt)
        dy = ax * math.cos(tilt) - ay * math.sin(tilt)
        nx, ny = -dy, dx
        # Extent of the piece along the wall direction
        extent = [(p[0] - px) * dx + (p[1] - py) * dy for p in pts]
        t0, t1 = min(extent) - 6, max(extent) + 6
        w0 = rng.uniform(wall_min, wall_max) / 2
        w1 = rng.uniform(wall_min, wall_max) / 2
        segments = [(t0, t1)]
        if door > 0 and rng.random() < door:
            segments = _door_segments(mask, px, py, dx, dy, t0, t1,
                                      rng.uniform(*door_gap), gap_floor, door_pos, rng)
        # The wall is clipped to this cell, never reaching other pieces
        wall = Image.new('L', region.size, 0)
        draw = ImageDraw.Draw(wall)
        for ta, tb in segments:
            # Width tapers along the whole wall; a doorway leaves square tips
            wa = w0 if ta == t0 else w0 + (w1 - w0) * (ta - t0) / (t1 - t0)
            wb = w1 if tb == t1 else w0 + (w1 - w0) * (tb - t0) / (t1 - t0)
            a = (px + dx * ta, py + dy * ta)
            b = (px + dx * tb, py + dy * tb)
            draw.polygon(
                [(a[0] + nx * wa, a[1] + ny * wa), (b[0] + nx * wb, b[1] + ny * wb),
                 (b[0] - nx * wb, b[1] - ny * wb), (a[0] - nx * wa, a[1] - ny * wa)], fill=255)
        cut = ImageChops.multiply(wall, cell_mask)
        region = ImageChops.subtract(region, cut)
        if door > 0:
            wall_px = cut if wall_px is None else ImageChops.lighter(wall_px, cut)
        for half in _split_cell(cell, (px, py), (dx, dy)):
            if len(half) >= 3:
                pieces.append(piece(half))
    if wall_px is not None:
        region = _drop_islands(region, original, wall_px)
    return region


def _roughen(ring, allowed, spacing, amplitude, rng):
    """Add small angular jogs to a ring, staying inside allowed pixels.

    Each jog splits an edge and offsets the new point along the edge normal,
    in or out. A jog is kept only if both new edges stay in allowed pixels
    and the ring stays simple.
    """
    if amplitude <= 0 or spacing <= 0:
        return ring
    w, h = allowed.size
    data = allowed.tobytes()

    def ok(pt):
        x, y = int(round(pt[0])), int(round(pt[1]))
        return 0 <= x < w and 0 <= y < h and data[y * w + x] != 0

    def edge_ok(p, q):
        n = max(2, int(math.dist(p, q) / 2))
        return all(ok((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n))
                   for i in range(n + 1))

    ring = list(ring)
    perimeter = sum(math.dist(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring)))
    jogs = int(perimeter / spacing)
    for _ in range(jogs * 3):
        if jogs <= 0:
            break
        n = len(ring)
        lengths = [math.dist(ring[i], ring[(i + 1) % n]) for i in range(n)]
        i = rng.choices(range(n), weights=lengths)[0]
        a, b = ring[i], ring[(i + 1) % n]
        if lengths[i] < 3 * amplitude:
            continue
        t = rng.uniform(0.25, 0.75)
        off = rng.uniform(amplitude / 3, amplitude) * rng.choice((-1, 1))
        ux, uy = (b[0] - a[0]) / lengths[i], (b[1] - a[1]) / lengths[i]
        p = (round(a[0] + (b[0] - a[0]) * t - uy * off),
             round(a[1] + (b[1] - a[1]) * t + ux * off))
        if p in ring or not (edge_ok(a, p) and edge_ok(p, b)):
            continue
        candidate = ring[:i + 1] + [p] + ring[i + 1:]
        if ring_is_simple(candidate):
            ring = candidate
            jogs -= 1
    return ring


def _nearest_on_ring(pt, ring):
    """Nearest point on a ring to pt. Returns (point, edge_index, t)."""
    best = None
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / l2))
        q = (a[0] + dx * t, a[1] + dy * t)
        d = math.dist(pt, q)
        if best is None or d < best[0]:
            best = (d, q, i, t)
    return best[1], best[2], best[3]


def _crossings(p, q, ring):
    """All crossings of segment pq with a ring, as (t_along_pq, ring_pos, point)."""
    hits = []
    n = len(ring)
    for i in range(n):
        hit = _segment_hit(p, q, ring[i], ring[(i + 1) % n])
        if hit:
            t, u = hit
            hits.append((t, i + u, (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)))
    return sorted(hits)


def _forward_contains(start, end, q, n):
    """Ring position q lies on the forward walk from start to end."""
    span = (end - start) % n
    return (q - start) % n <= span


def _arc(ring, start, end):
    """Ring vertices strictly between positions start and end, walking forward.

    Positions are edge_index + t along that edge.
    """
    n = len(ring)
    span = (end - start) % n
    first = math.floor(start) + 1
    out = []
    m = 0
    while first + m - start < span - 1e-9:
        out.append(ring[(first + m) % n])
        m += 1
    return out


def breakout(outer, hollow, gap_in, gap_out, rng, original, others):
    """Splice a hollow into the outer ring through a straight channel.

    A point is chosen on the hollow's edge; the channel runs from there to
    the nearest point of the original outline, gap_in wide at the hollow
    and gap_out wide at the mouth. The new outer ring walks the outer
    outline up to the channel, along one channel side into the hollow,
    around the hollow, and back out along the other side.

    Args:
        outer: Current outer ring (may already hold spliced hollows)
        hollow: Hollow ring to break out
        gap_in, gap_out: Channel width at the hollow and at the mouth
        rng: random.Random-like source
        original: The polygon's original outline - channels aim here
        others: Other hollow rings the channel must not cross

    Returns:
        New outer ring

    Raises:
        ValueError: If the channel cannot be spliced cleanly
    """
    n_h = len(hollow)
    lengths = [math.dist(hollow[i], hollow[(i + 1) % n_h]) for i in range(n_h)]
    i = rng.choices(range(n_h), weights=lengths)[0]
    t = rng.uniform(0.2, 0.8)
    a, b = hollow[i], hollow[(i + 1) % n_h]
    h = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    h_pos = i + t

    o, _, _ = _nearest_on_ring(h, original)
    _, o_edge, o_t = _nearest_on_ring(o, outer)
    o_pos = o_edge + o_t
    depth = math.dist(h, o)
    if depth < 1:
        raise ValueError("hollow touches the outline")
    ux, uy = (o[0] - h[0]) / depth, (o[1] - h[1]) / depth
    nx, ny = -uy, ux
    # Start a little inside the hollow (enough for an oblique hollow edge
    # to meet the channel sides) and end a little outside the outline
    reach_in = 1.5 * gap_in + 4
    reach_out = 0.5 * depth + 6
    start = (h[0] - ux * reach_in, h[1] - uy * reach_in)
    end = (o[0] + ux * reach_out, o[1] + uy * reach_out)

    sides = []
    for sign in (1, -1):
        p = (start[0] + sign * nx * gap_in / 2, start[1] + sign * ny * gap_in / 2)
        q = (end[0] + sign * nx * gap_out / 2, end[1] + sign * ny * gap_out / 2)
        hollow_hits = _crossings(p, q, hollow)
        if not hollow_hits:
            raise ValueError("channel side misses the hollow")
        # The crossing nearest the channel's inner end, not some far side
        # of a thin or concave hollow
        h_hit = min(hollow_hits, key=lambda c: math.dist(c[2], h))
        outer_hits = [c for c in _crossings(p, q, outer) if c[0] > h_hit[0]]
        if not outer_hits:
            raise ValueError("channel side misses the outline")
        o_hit = min(outer_hits, key=lambda c: math.dist(c[2], o))
        for other in others:
            if _crossings(h_hit[2], o_hit[2], other):
                raise ValueError("channel crosses another hollow")
        sides.append((h_hit, o_hit))

    (h1, o1), (h2, o2) = sides
    n_o = len(outer)

    # Outer part: the arc between the mouth crossings that avoids the mouth
    if _forward_contains(o1[1], o2[1], o_pos, n_o):
        outer_part = [o2[2]] + _arc(outer, o2[1], o1[1]) + [o1[2]]
    else:
        outer_part = list(reversed([o1[2]] + _arc(outer, o1[1], o2[1]) + [o2[2]]))
    # Hollow part: the arc that avoids the channel's inner end
    if _forward_contains(h1[1], h2[1], h_pos, n_h):
        hollow_part = list(reversed([h2[2]] + _arc(hollow, h2[1], h1[1]) + [h1[2]]))
    else:
        hollow_part = [h1[2]] + _arc(hollow, h1[1], h2[1]) + [h2[2]]

    ring = [(round(x), round(y)) for x, y in outer_part + hollow_part]
    # Drop consecutive duplicates introduced by rounding
    cleaned = []
    for p in ring:
        if not cleaned or cleaned[-1] != p:
            cleaned.append(p)
    if len(cleaned) > 1 and cleaned[0] == cleaned[-1]:
        cleaned.pop()
    if not ring_is_simple(cleaned):
        raise ValueError("break-out channel crosses the outline")
    # A splice that kept the wrong arc leaves the hollow filled - still a
    # valid ring, so check the hollow's area really left the shape
    if abs(ring_area(cleaned)) > abs(ring_area(outer)) - 0.8 * abs(ring_area(hollow)):
        raise ValueError("break-out did not open the hollow")
    return cleaned


def hollow_polygon(points, params, rng, holes=None):
    """Hollow a polygon.

    A polygon that already has holes (e.g. a FUSE result) keeps them: the
    hollows keep a rim from them as from the outline, break-out channels
    don't cross them, and they come first in the returned holes.

    Args:
        points: Outer ring of the polygon
        holes: Holes the polygon already has (optional)
        params: Dict with rim_min, rim_max, hollows_min, hollows_max,
                wall_min, wall_max, spread, breakout_prob, gap_min, gap_max,
                rough, rough_spacing, simplify, wavelength, and optional
                plug (see plug_holes), along, tilt_min, tilt_max, door,
                door_gap_min, door_gap_max, door_pos (see _walls)
        rng: random.Random-like source

    Returns:
        (outer_ring, holes, info) - info describes what was built

    Raises:
        ValueError: If no valid hollow could be made in this attempt
    """
    points = [tuple(p) for p in points]
    existing = [[tuple(p) for p in h] for h in holes or []]
    rim_min, rim_max = params['rim_min'], params['rim_max']
    rough = params['rough']

    mask, (x0, y0) = _rasterize(points, existing)
    limit = int(math.ceil(rim_max)) + 2
    depth = depth_map(mask, limit)

    # Hollow region: deeper than a smoothly varying rim width
    rim = smooth_field(mask.size, rim_min, rim_max, params['wavelength'], rng)
    region = ImageChops.subtract(depth, rim).point(_BINARY_LUT)
    if not region.getbbox():
        raise ValueError("shape is too narrow for the rim width")

    count = rng.randint(params['hollows_min'], params['hollows_max'])
    region = _walls(region, count - 1, params['wall_min'], params['wall_max'],
                    params['spread'], rng, params.get('along', 0.0),
                    params.get('tilt_min', 0.0), params.get('tilt_max', 25.0),
                    params.get('door', 0.0),
                    (params.get('door_gap_min', 0.2), params.get('door_gap_max', 0.5)),
                    params.get('door_pos', 'any'),
                    2 * (rough + params['simplify']) + 6)

    min_area = max(16, int((2 * rim_min) ** 2 / 4))
    comps = label_components(region, min_area)
    if not comps:
        raise ValueError("no hollow large enough")

    # Allowed area for roughening: never thinner than these floors
    rim_floor = max(2, int(rim_min * 0.5))
    wall_floor = max(2, int(params['wall_min'] * 0.5))
    deep_enough = depth.point([0 if v < rim_floor else 255 for v in range(256)])

    rings = []
    for idx, comp in enumerate(comps):
        outline = trace_outline(comp)
        ring = simplify_ring(outline, params['simplify'])
        if len(ring) < 3:
            continue
        comp_mask = Image.new('L', mask.size, 0)
        ImageDraw.Draw(comp_mask).point(list(comp), fill=255)
        others = Image.new('L', mask.size, 0)
        for jdx, other in enumerate(comps):
            if jdx != idx:
                ImageDraw.Draw(others).point(list(other), fill=255)
        allowed = ImageChops.multiply(_dilate(comp_mask, rough + 1), deep_enough)
        allowed = ImageChops.subtract(allowed, _dilate(others, wall_floor))
        ring = _roughen(ring, allowed, params['rough_spacing'], rough, rng)
        rings.append([(x + x0, y + y0) for x, y in ring])

    if not rings:
        raise ValueError("no hollow survived tracing")

    outer = list(points)
    holes = []
    broke = 0
    for k, ring in enumerate(rings):
        if rng.random() < params['breakout_prob']:
            gap_in = rng.uniform(params['gap_min'], params['gap_max'])
            gap_out = rng.uniform(params['gap_min'], params['gap_max'])
            others = rings[:k] + rings[k + 1:] + existing
            # A poor channel point (e.g. an edge running along the channel)
            # only needs another pick, not a whole new hollow
            for attempt in range(8):
                try:
                    outer = breakout(outer, ring, gap_in, gap_out, rng, points, others)
                    break
                except ValueError:
                    if attempt == 7:
                        raise
            broke += 1
        else:
            holes.append(ring)

    holes, plugged = plug_holes(holes, len(rings), params.get('plug', 0.0), rng)
    holes = existing + holes

    reason = validate_rings(outer, holes)
    if reason:
        raise ValueError(reason)

    info = {'hollows': len(rings), 'breakouts': broke, 'plugged': plugged}
    return outer, holes, info


def plug_holes(holes, total, plug, rng):
    """Plug some holes, leaving those parts of the shape solid.

    Only holes can be plugged - a broken-out hollow is part of the outline.
    At least one hollow always remains, so at most total - 1 are plugged.
    The number plugged, k, is drawn with weight plug**k: plug = 0 never
    plugs, plug = 1 makes every count equally likely, and values between
    favour low counts.

    Returns:
        (remaining_holes, plugged_count)
    """
    max_plug = min(len(holes), total - 1)
    if plug <= 0 or max_plug <= 0:
        return holes, 0
    k = rng.choices(range(max_plug + 1), weights=[plug ** k for k in range(max_plug + 1)])[0]
    if k == 0:
        return holes, 0
    drop = set(rng.sample(range(len(holes)), k))
    return [h for i, h in enumerate(holes) if i not in drop], k


# ---------------------------------------------------------------------------
# UNHOLLOW best guess: close break-out channels
# ---------------------------------------------------------------------------

def close_breakouts(ring, gap_max, count=None):
    """Best-guess removal of break-out channels from an outer ring.

    Used by UNHOLLOW when the outline from before HOLLOW was not saved. A
    break-out (see breakout) splices a hollow into the outline through a
    straight channel at most about gap_max wide. Bridging the channel's
    mouth with a straight line and dropping the hollow side of the ring
    gives back the outline, with the mouth flattened.

    Args:
        ring: Outer ring of a hollowed polygon
        gap_max: Widest channel HOLLOW may have made, px
        count: Number of break-outs to close (None = as many as found)

    Returns:
        (new_ring, closed_count)
    """
    ring = [tuple(p) for p in ring]
    closed = 0
    while count is None or closed < count:
        new = _close_channel(ring, gap_max) or _close_pinch(ring, 1.5 * gap_max + 3)
        if new is None:
            break
        ring = new
        closed += 1
    return ring, closed


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _area_prefix(ring):
    """prefix[k] = twice the signed area contribution of edges 0..k-1"""
    n = len(ring)
    prefix = [0.0]
    for k in range(n):
        prefix.append(prefix[-1] + _cross(ring[k], ring[(k + 1) % n]))
    return prefix


def _bridged_area(ring, prefix, a, b):
    """Area of the ring with the vertices strictly between a and b (walking
    forward) removed, i.e. with a bridge from vertex a to vertex b"""
    n = len(ring)
    total = prefix[n]
    arc = prefix[b] - prefix[a] if a <= b else total - (prefix[a] - prefix[b])
    return abs(total - arc + _cross(ring[a], ring[b])) / 2


def _bridge(ring, a, b):
    """The ring walked from vertex b forward to vertex a (drops a+1 .. b-1)"""
    n = len(ring)
    return [ring[(b + k) % n] for k in range((a - b) % n + 1)]


def _line_dist(pt, p, q):
    """Distance from pt to the line through p and q"""
    length = math.dist(p, q)
    if length == 0:
        return math.dist(pt, p)
    return abs((q[0] - p[0]) * (pt[1] - p[1]) - (q[1] - p[1]) * (pt[0] - p[0])) / length


def _close_channel(ring, gap_max):
    """Close the break-out channel that opens the most area, or None.

    A channel shows on the ring as two straight sides: an edge from a
    mouth point in towards the hollow, then (after going round the hollow)
    an edge from the hollow back out to the other mouth point. The two run
    in roughly opposite directions, side by side, no more than about
    gap_max apart - however obliquely the channel meets the outline. The
    bridge joins the outer ends of the two sides.

    A narrow notch in the original outline can look the same, and one
    next to a mouth would be bridged together with it. A mouth that lies on
    one outline edge leaves its two points in line with the outline on
    either side, which a notch's lips are not. So the bridge gaining the
    most area is used, unless it encloses an in-line one that still gains
    at least half as much.
    """
    n = len(ring)
    if n < 6:
        return None
    prefix = _area_prefix(ring)
    current = abs(prefix[n]) / 2
    width = 1.2 * gap_max + 3

    edges = []
    for k in range(n):
        p, q = ring[k], ring[(k + 1) % n]
        length = math.dist(p, q)
        edges.append((p, q, length,
                      ((q[0] - p[0]) / length, (q[1] - p[1]) / length) if length else None))

    cands = []
    for a in range(n):
        p1, q1, len1, u = edges[a]          # side in: ring[a] -> ring[a+1]
        if u is None:
            continue
        for b in range(n):
            if (b - a) % n < 3:             # need at least 2 vertices between
                continue
            p2, q2, len2, v = edges[(b - 1) % n]    # side out: ring[b-1] -> ring[b]
            if v is None or u[0] * v[0] + u[1] * v[1] > -0.7:
                continue
            # Side by side: the out side lies within width of the in side's
            # line, and the two overlap along it
            d_p = abs((p2[0] - p1[0]) * u[1] - (p2[1] - p1[1]) * u[0])
            d_q = abs((q2[0] - p1[0]) * u[1] - (q2[1] - p1[1]) * u[0])
            if d_p > width or d_q > width:
                continue
            t_p = (p2[0] - p1[0]) * u[0] + (p2[1] - p1[1]) * u[1]
            t_q = (q2[0] - p1[0]) * u[0] + (q2[1] - p1[1]) * u[1]
            overlap = min(len1, max(t_p, t_q)) - max(0.0, min(t_p, t_q))
            if overlap < 0.3 * min(len1, len2):
                continue
            gain = _bridged_area(ring, prefix, a, b) - current
            if gain > gap_max:
                # A mouth on one outline edge leaves its two points in line
                # with their outer neighbours; a notch's lips are not
                line_a, line_b = ring[(a - 1) % n], ring[(b + 1) % n]
                off = max(_line_dist(ring[a], line_a, line_b),
                          _line_dist(ring[b], line_a, line_b))
                cands.append((gain, a, b, off <= 3))

    cands.sort(reverse=True)
    for gain, a, b, inline in cands:
        if not inline:
            # Prefer an in-line mouth nested inside this bridge that still
            # opens most of the same area: this one also spans a notch
            span = (b - a) % n
            nested = [c for c in cands if c[3] and c[0] >= 0.5 * gain
                      and 0 <= (c[1] - a) % n < (c[2] - a) % n <= span]
            if nested:
                gain, a, b, inline = nested[0]
        new = _bridge(ring, a, b)
        if len(new) >= 3 and ring_is_simple(new):
            return new
    return None


def _close_pinch(ring, reach):
    """Fallback when no channel is recognisable (e.g. RIGID reshaped it):
    bridge the pinch - two vertices at most reach apart - that adds the
    most area; of those adding nearly that much, the shortest. Returns the
    new ring or None.
    """
    n = len(ring)
    if n < 6:
        return None
    prefix = _area_prefix(ring)
    current = abs(prefix[n]) / 2
    reach2 = reach * reach
    cands = []
    for a in range(n):
        for b in range(n):
            if (b - a) % n < 2 or (a - b) % n < 2:
                continue
            d2 = (ring[b][0] - ring[a][0]) ** 2 + (ring[b][1] - ring[a][1]) ** 2
            if d2 > reach2:
                continue
            gain = _bridged_area(ring, prefix, a, b) - current
            if gain > reach:
                cands.append((gain, d2, a, b))
    if not cands:
        return None
    best = max(c[0] for c in cands)
    near = sorted((c for c in cands if c[0] >= best - reach), key=lambda c: c[1])
    others = sorted((c for c in cands if c[0] < best - reach), key=lambda c: -c[0])
    for gain, _, a, b in near + others:
        new = _bridge(ring, a, b)
        if len(new) >= 3 and ring_is_simple(new):
            return new
    return None
