#!/usr/bin/env python3
"""
UNHOLLOW tests: exact restore of the saved pre-HOLLOW outline, the saved
outline following transforms, persistence through serialization, and the
best-guess break-out repair for shapes with no saved outline.

Run:  venv\\Scripts\\python test_unhollow.py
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


def make():
    return CommandExecutor(Canvas(), Canvas())


def make_hollowed(ex, name, seed, breakout=1.0):
    """A fresh dynamic_polygon, hollowed. Returns its points before HOLLOW."""
    random.seed(seed)
    ex.execute(f"PROC dynamic_polygon {name} VERTICES=8 BOUNDS=120,120,650,650")
    shape = ex.get_active_shapes()[name]
    before = list(shape.attrs['geometry']['points'])
    ex.execute(f"HOLLOW {name} HOLLOWS=1,3 BREAKOUT={breakout}")
    return before


def pts(ex, name):
    return ex.get_active_shapes()[name].attrs['geometry']['points']


def area(points):
    return abs(ring_area(points))


def test_exact_restore():
    ex = make()
    restored = 0
    for seed in range(10):
        name = f"s{seed}"
        try:
            before = make_hollowed(ex, name, seed)
        except ValueError:
            continue            # some random shapes can't be hollowed
        result = ex.execute(f"UNHOLLOW {name}")
        shape = ex.get_active_shapes()[name]
        assert pts(ex, name) == before, f"seed {seed}: outline not restored"
        assert not shape.get_holes()
        assert 'hollow' not in shape.attrs
        assert 'restored' in result
        # Can be hollowed again now
        ex.execute(f"HOLLOW {name}")
        restored += 1
    assert restored >= 5, f"only {restored} shapes could be hollowed"
    print(f"exact restore ok ({restored} shapes)")


def test_follows_transforms():
    ex = make()
    before = make_hollowed(ex, 's', 3)
    ex.execute("MOVE s 17,-9")
    ex.execute("UNHOLLOW s")
    assert pts(ex, 's') == [(x + 17, y - 9) for x, y in before], "MOVE not followed"

    before = make_hollowed(ex, 't', 4)
    a0 = area(before)
    for cmd in ("ROTATE t 33", "SCALE t 1.2", "RESIZE t 0.9 1.1",
                "REFLECT t AXIS=vertical", "DEFORM t AXIS=major ALONG=1.3 ACROSS=0.8"):
        ex.execute(cmd)
    ex.execute("UNHOLLOW t")
    expect = a0 * 1.2 ** 2 * 0.9 * 1.1 * 1.3 * 0.8
    got = area(pts(ex, 't'))
    assert abs(got - expect) / expect < 0.01, f"area {got:.0f} vs {expect:.0f}"
    assert ring_is_simple(pts(ex, 't'))
    print("transforms followed ok")


def test_survives_serialization():
    ex = make()
    before = make_hollowed(ex, 's', 5)
    shape = ex.get_active_shapes()['s']
    import json
    data = json.loads(json.dumps(ex._serialize_shape(shape)))
    copy_ = ex._deserialize_shape(data)
    ex.get_active_shapes()['s'] = copy_
    ex._sync_active_canvas()
    ex.execute("UNHOLLOW s")
    assert pts(ex, 's') == before
    print("serialization ok")


def test_best_guess():
    """Shapes with no saved outline: close the break-outs."""
    ex = make()
    tried = full = 0
    worst = 0.0
    for seed in range(40):
        name = f"b{seed}"
        try:
            before = make_hollowed(ex, name, 100 + seed)
        except ValueError:
            continue
        shape = ex.get_active_shapes()[name]
        expected = shape.attrs['hollow']['breakouts']
        shape.attrs['hollow'].pop('original')
        result = ex.execute(f"UNHOLLOW {name}")
        after = pts(ex, name)
        tried += 1
        assert not shape.get_holes() and 'hollow' not in shape.attrs
        assert ring_is_simple(after), f"seed {seed}: not simple"
        assert f"closed {expected} break-out" in result, f"seed {seed}: {result}"
        diff = abs(area(after) - area(before)) / area(before)
        worst = max(worst, diff)
        if diff < 0.02:
            full += 1
    assert tried >= 20, f"only {tried} shapes could be hollowed"
    assert full == tried, f"{tried - full} of {tried} repairs off by over 2% area"
    print(f"best guess ok ({tried} shapes, worst area difference {worst:.2%})")


def test_rigid_falls_back():
    ex = make()
    make_hollowed(ex, 's', 6)
    ex.execute("RIGID s DIRS=ortho")
    assert 'original' not in ex.get_active_shapes()['s'].attrs['hollow']
    result = ex.execute("UNHOLLOW s")
    assert 'best guess' in result
    assert ring_is_simple(pts(ex, 's'))
    print("RIGID fallback ok")


def test_errors_and_workwith():
    ex = make()
    random.seed(1)
    ex.execute("PROC dynamic_polygon p VERTICES=8 BOUNDS=120,120,650,650")
    try:
        ex.execute("UNHOLLOW p")
        raise AssertionError("expected an error")
    except ValueError as e:
        assert 'not been hollowed' in str(e)
    ex.execute("LINE ln 0,0 10,10")
    try:
        ex.execute("UNHOLLOW ln")
        raise AssertionError("expected an error")
    except ValueError as e:
        assert 'only supports Polygon' in str(e)
    before = make_hollowed(ex, 'w', 7)
    ex.execute("WORKWITH w")
    ex.execute("UNHOLLOW")
    assert pts(ex, 'w') == before
    print("errors and WORKWITH ok")


if __name__ == '__main__':
    test_exact_restore()
    test_follows_transforms()
    test_survives_serialization()
    test_best_guess()
    test_rigid_falls_back()
    test_errors_and_workwith()
    print("ALL PASSED")
