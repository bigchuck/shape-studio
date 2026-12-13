"""
Stale tracking for derived MAIN layers.

LAYER COPY gives each copied shape a record of the shape it came from:

    attrs['sources'] = [{'uid', 'geo', 'name', 'layer'}, ...]

uid is the source shape's stable id (attrs['uid'], kept through RENAME),
geo a fingerprint of the source's geometry at copy time, name/layer what
it was called then (for messages once it is gone). Only leaves (polygons
and lines) carry records; a group is stale when a member is. FUSE gives
the fused polygon every record of the shapes it was made from.

Nothing is stored about staleness itself. A shape is stale when one of
its sources no longer exists on MAIN, or exists but its geometry
fingerprint differs from the recorded one. So any geometry change counts
(typed, mouse, UNDO, IMPORT replace), style changes don't, and moving a
shape away and back again is not a change.
"""
import hashlib

from src.core.shape import ShapeGroup, new_uid


def uid_of(shape):
    """The shape's stable id; shapes from before ids existed get one now."""
    uid = shape.attrs.get('uid')
    if not uid:
        uid = shape.attrs['uid'] = new_uid()
    return uid


def walk(shape):
    """The shape and, for a group, every member at any depth."""
    yield shape
    if isinstance(shape, ShapeGroup):
        for member in shape.get_members():
            yield from walk(member)


def renew_uids(shape):
    """New ids for a copy, so it is never mistaken for its original."""
    for s in walk(shape):
        s.attrs['uid'] = new_uid()


def fresh_start(shape):
    """A shape brought in from outside MAIN's history (LOAD): new ids and
    no source records."""
    for s in walk(shape):
        s.attrs['uid'] = new_uid()
        s.attrs.pop('sources', None)


def fingerprint(shape):
    """Short hash of a shape's geometry (coordinates rounded to 0.001)."""
    h = hashlib.sha1()

    def feed(s):
        geom = s.attrs['geometry']
        if isinstance(s, ShapeGroup):
            h.update(b'G(')
            for m in s.get_members():
                feed(m)
            h.update(b')')
        elif s.attrs['type'] == 'Line':
            h.update(b'L')
            for x, y in (geom['start'], geom['end']):
                h.update(f"{x:.3f},{y:.3f};".encode())
        else:
            rings = [geom['points']] + list(geom.get('holes') or [])
            h.update(b'P')
            for ring in rings:
                for x, y in ring:
                    h.update(f"{x:.3f},{y:.3f};".encode())
                h.update(b'|')

    feed(shape)
    return h.hexdigest()[:16]


def source_record(original, layer_name):
    return {'uid': uid_of(original), 'geo': fingerprint(original),
            'name': original.name, 'layer': layer_name}


def merged_sources(shape):
    """Every source record held by a shape or its members, without repeats."""
    seen, out = set(), []
    for s in walk(shape):
        for rec in s.attrs.get('sources') or []:
            key = (rec['uid'], rec['geo'])
            if key not in seen:
                seen.add(key)
                out.append(dict(rec))
    return out


# ----------------------------------------------------------------------
# Checking
# ----------------------------------------------------------------------

def build_index(stack):
    """uid -> [(layer name, shape)] for every shape on MAIN (members too)."""
    index, seen = {}, set()
    for layer in stack.layers:
        for top in layer.shapes.values():
            for s in walk(top):
                if id(s) in seen:
                    continue
                seen.add(id(s))
                index.setdefault(uid_of(s), []).append((layer.name, s))
    return index


def check(rec, index):
    """('ok'|'changed'|'deleted', where) for one source record. `where` is
    the source's current layer:name, or its recorded one if it's gone."""
    found = index.get(rec['uid'])
    if not found:
        return 'deleted', f"{rec['layer']}:{rec['name']}"
    for layer, s in found:
        if fingerprint(s) == rec['geo']:
            return 'ok', f"{layer}:{s.name}"
    layer, s = found[0]
    return 'changed', f"{layer}:{s.name}"


def shape_problems(shape, index):
    """[(status, where)] for the shape's (and its members') stale sources."""
    out = []
    for rec in merged_sources(shape):
        status, where = check(rec, index)
        if status != 'ok':
            out.append((status, where))
    return out


def layer_problems(layer, index):
    """Stale sources of a layer: {'changed': [...], 'deleted': [...]},
    each a sorted list of source layer:name, no repeats."""
    changed, deleted, seen = set(), set(), set()
    for top in layer.shapes.values():
        for s in walk(top):
            if id(s) in seen:
                continue
            seen.add(id(s))
            for rec in s.attrs.get('sources') or []:
                status, where = check(rec, index)
                if status == 'changed':
                    changed.add(where)
                elif status == 'deleted':
                    deleted.add(where)
    return {'changed': sorted(changed), 'deleted': sorted(deleted)}


def describe(problems, limit=6):
    """'a, b changed; f deleted' (lists cut short past `limit`), or ''."""
    parts = []
    for key in ('changed', 'deleted'):
        names = problems[key]
        if names:
            shown = ', '.join(names[:limit])
            if len(names) > limit:
                shown += f" +{len(names) - limit} more"
            parts.append(f"{shown} {key}")
    return '; '.join(parts)


def accept(layer, index):
    """Make a layer's shapes current: records of deleted sources are
    dropped, changed ones take the source's present geometry. Returns the
    number of records updated or dropped."""
    count, seen = 0, set()
    for top in layer.shapes.values():
        for s in walk(top):
            if id(s) in seen or not s.attrs.get('sources'):
                continue
            seen.add(id(s))
            kept = []
            for rec in s.attrs['sources']:
                status, _ = check(rec, index)
                if status == 'deleted':
                    count += 1
                    continue
                if status == 'changed':
                    layer_name, src = index[rec['uid']][0]
                    rec = source_record(src, layer_name)
                    count += 1
                kept.append(rec)
            s.attrs['sources'] = kept
    return count
