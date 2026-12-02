#!/usr/bin/env python3
"""
FUSE tests: overlapping polygons in a group merged into one polygon with
exact corners, enclosed gaps as holes, refusals, and hollowing a fused
shape that has holes (then UNHOLLOW back to it).

Run:  venv\\Scripts\\python test_fuse.py
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.core.hollow import ring_area, ring_is_simple
from src.ui.undo import UndoStack


def make():
    return CommandExecutor(Canvas(), Canvas())


def shapes(ex):
    return ex.get_active_shapes()


def bars(ex):
    """Four bars around a square gap, grouped as g"""
    ex.execute("POLY t 100,100 400,100 400,160 100,160")
    ex.execute("POLY b 100,340 400,340 400,400 100,400")
    ex.execute("POLY l 100,100 160,100 160,400 100,400")
    ex.execute("POLY r 340,100 400,100 400,400 340,400")
    ex.execute("GROUP g t b l r")


def test_basic_union():
    ex = make()
    ex.execute("POLY a 100,100 300,100 300,300 100,300")
    ex.execute("POLY b 200,200 400,200 400,400 200,400")
    ex.execute("GROUP g a b")
    ex.execute("COLOR g red")
    ex.execute("FILL g yellow")
    z = min(shapes(ex)[n].attrs['style']['z_coord'] for n in 'ab')
    result = ex.execute("FUSE g")
    assert set(shapes(ex)) == {'g'}, set(shapes(ex))
    g = shapes(ex)['g']
    assert g.attrs['type'] == 'Polygon' and not g.get_holes()
    # Exact corners: original vertices and the two crossing points
    assert sorted(g.attrs['geometry']['points']) == sorted([
        (100, 100), (300, 100), (300, 200), (400, 200),
        (400, 400), (200, 400), (200, 300), (100, 300)]), g.attrs['geometry']['points']
    assert abs(ring_area(g.attrs['geometry']['points'])) == 70000
    style = g.attrs['style']
    assert style['color'] == 'red' and style['fill'] == 'yellow' and style['z_coord'] == z
    assert g.attrs['fused_from'] == ['a', 'b']
    assert '8 vertices' in result, result
    print("basic union ok")


def test_enclosed_gap_becomes_hole_and_hollow():
    ex = make()
    bars(ex)
    ex.execute("FUSE g")
    g = shapes(ex)['g']
    assert sorted(g.attrs['geometry']['points']) == [(100, 100), (100, 400), (400, 100), (400, 400)]
    assert len(g.get_holes()) == 1
    assert sorted(g.get_holes()[0]) == [(160, 160), (160, 340), (340, 160), (340, 340)]
    fused_points = list(g.attrs['geometry']['points'])
    fused_hole = list(g.get_holes()[0])

    # A fused shape with a hole can be hollowed; its hole is kept, first
    random.seed(4)
    ex.execute("HOLLOW g RIM=8,14 HOLLOWS=1,2 BREAKOUT=0")
    holes = g.get_holes()
    assert holes[0] == fused_hole and len(holes) >= 2, len(holes)
    assert g.attrs['hollow']['base_holes'] == 1
    try:
        ex.execute("HOLLOW g")
        raise AssertionError("second HOLLOW should be refused")
    except ValueError as e:
        assert 'already hollowed' in str(e)

    # UNHOLLOW restores the fused shape exactly
    ex.execute("UNHOLLOW g")
    assert g.attrs['geometry']['points'] == fused_points
    assert g.get_holes() == [fused_hole]

    # Best guess (no saved outline) keeps the fused hole too
    random.seed(5)
    ex.execute("HOLLOW g RIM=8,14 HOLLOWS=1,2 BREAKOUT=1")
    g.attrs['hollow'].pop('original')
    ex.execute("UNHOLLOW g")
    assert g.get_holes() == [fused_hole]
    assert ring_is_simple(g.attrs['geometry']['points'])
    print("enclosed gap -> hole, hollow and unhollow ok")


def test_nested_groups_and_undo():
    ex = make()
    ex.execute("POLY a 100,100 300,100 300,300 100,300")
    ex.execute("POLY b 200,200 400,200 400,400 200,400")
    ex.execute("POLY c 350,350 500,350 500,500 350,500")
    ex.execute("GROUP inner a b")
    ex.execute("GROUP outer inner c")
    undo = UndoStack(ex)
    before = undo.snapshot()
    ex.execute("FUSE outer")
    undo.record(before, "FUSE outer")
    assert set(shapes(ex)) == {'outer'}
    assert sorted(shapes(ex)['outer'].attrs['fused_from']) == ['a', 'b', 'c']
    undo.do_undo()
    assert set(shapes(ex)) == {'a', 'b', 'c', 'inner', 'outer'}
    assert shapes(ex)['outer'].attrs['type'] == 'ShapeGroup'
    print("nested groups and undo ok")


def test_rotated_members():
    ex = make()
    ex.execute("POLY a 100,100 300,100 300,300 100,300")
    ex.execute("POLY b 150,150 350,150 350,350 150,350")
    ex.execute("ROTATE b 30")
    ex.execute("GROUP g a b")
    ex.execute("FUSE g")
    pts = shapes(ex)['g'].attrs['geometry']['points']
    assert ring_is_simple(pts)
    assert any(isinstance(x, float) and x != int(x) for p in pts for x in p)
    print("rotated members ok")


def test_refusals():
    ex = make()
    ex.execute("POLY a 100,100 200,100 200,200 100,200")
    ex.execute("POLY e 200,100 300,100 300,200 200,200")        # shares an edge only
    ex.execute("POLY far 500,500 600,500 600,600 500,600")
    ex.execute("POLY o 150,150 250,150 250,250 150,250")
    ex.execute("LINE ln 0,0 50,50")
    cases = [
        ("FUSE a", "works on groups"),
        ("GROUP g1 a e", None), ("FUSE g1", "'e' does not overlap"),
        ("UNGROUP g1", None),
        ("GROUP g2 a o far", None), ("FUSE g2", "'far' does not overlap"),
        ("UNGROUP g2", None),
        ("GROUP g3 a o ln", None), ("FUSE g3", "holds lines (ln)"),
        ("UNGROUP g3", None),
        ("GROUP g4 a", None), ("FUSE g4", "at least two polygons"),
        ("UNGROUP g4", None),
        ("GROUP g5 a o", None), ("GROUP g6 g5 far", None), ("FUSE g5", "inside group 'g6'"),
        ("FUSE nope", "not found"),
    ]
    for cmd, expect in cases:
        if expect is None:
            ex.execute(cmd)
            continue
        try:
            ex.execute(cmd)
            raise AssertionError(f"expected an error from: {cmd}")
        except ValueError as e:
            assert expect in str(e), (cmd, str(e))
    print("refusals ok")


def test_random_unions():
    """Random overlapping polygons: FUSE succeeds (or refuses cleanly) and
    the result is a valid polygon of the right area"""
    fused = refused = 0
    for seed in range(40):
        random.seed(seed)
        ex = make()
        names = []
        for i in range(random.choice([2, 3])):
            cx, cy = random.randint(300, 460), random.randint(300, 460)
            r = random.randint(120, 180)
            ex.execute(f"PROC dynamic_polygon m{i} VERTICES={random.choice([5, 8])} "
                       f"BOUNDS={cx - r},{cy - r},{cx + r},{cy + r}")
            if random.random() < 0.3:
                ex.execute(f"ROTATE m{i} {random.uniform(0, 90):.2f}")
            names.append(f"m{i}")
        largest = max(abs(ring_area(shapes(ex)[n].attrs['geometry']['points'])) for n in names)
        total = sum(abs(ring_area(shapes(ex)[n].attrs['geometry']['points'])) for n in names)
        ex.execute("GROUP g " + " ".join(names))
        try:
            ex.execute("FUSE g")
        except ValueError as e:
            assert 'overlap' in str(e) or 'touches itself' in str(e), str(e)
            refused += 1
            continue
        g = shapes(ex)['g']
        area = abs(ring_area(g.attrs['geometry']['points'])) - sum(
            abs(ring_area(h)) for h in g.get_holes())
        assert largest - 1 <= area <= total + 1, (seed, area, largest, total)
        fused += 1
    assert fused >= 25, (fused, refused)
    print(f"random unions ok ({fused} fused, {refused} refused)")


if __name__ == '__main__':
    test_basic_union()
    test_enclosed_gap_becomes_hole_and_hollow()
    test_nested_groups_and_undo()
    test_rotated_members()
    test_refusals()
    test_random_unions()
    print("ALL PASSED")
