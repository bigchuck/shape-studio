#!/usr/bin/env python3
"""
IMPORT tests: building a polygon from an interface point list, and
re-importing the same name, which replaces the outline in place (style,
zorder, layer and group membership kept). Writes its input files to
interface/_test_import/ and removes them afterwards.

Run:  venv\\Scripts\\python test_import.py
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.ui.undo import UndoStack

DIR = '_test_import'
# A 768x768 source frame maps 1:1 onto the canvas
SQUARE = [[100, 100], [300, 100], [300, 300], [100, 300]]
SQUARE2 = [[400, 400], [600, 400], [600, 600], [400, 600]]
HOLE = [[150, 150], [250, 150], [250, 250], [150, 250]]


def make():
    return CommandExecutor(Canvas(), Canvas())


def write(ex, name, points, holes=None):
    folder = ex.interface_dir / DIR
    folder.mkdir(parents=True, exist_ok=True)
    data = {'source': {'w': 768, 'h': 768}, 'points': points}
    if holes:
        data['holes'] = holes
    with open(folder / f"{name}.json", 'w') as f:
        json.dump(data, f)


def pts(shape):
    return [tuple(p) for p in shape.attrs['geometry']['points']]


def refuses(ex, cmd, expect):
    try:
        ex.execute(cmd)
    except Exception as e:
        assert expect in str(e), (cmd, str(e))
        return
    raise AssertionError(f"expected an error from: {cmd}")


def test_first_import():
    ex = make()
    write(ex, 'E', SQUARE)
    out = ex.execute(f"IMPORT {DIR}/E")
    assert "Imported 4 points" in out and "as 'E' on WIP" in out, out
    e = ex.wip_shapes['E']
    assert pts(e) == [tuple(p) for p in SQUARE]
    assert e.canonical_name == 'E'
    print("first import ok")


def test_reimport_replaces_in_place():
    ex = make()
    write(ex, 'E', SQUARE)
    ex.execute(f"IMPORT {DIR}/E")
    e = ex.wip_shapes['E']
    ex.execute("COLOR E red")
    ex.execute("FILL E blue")
    ex.execute("WIDTH E 5")
    ex.execute("ALPHA E 0.5")
    ex.execute("ZORDER E 42")
    ex.execute("POLY other 0,0 50,0 50,50")
    ex.execute("GROUP g E other")

    write(ex, 'E', SQUARE2, holes=[[[450, 450], [550, 450], [550, 550], [450, 550]]])
    out = ex.execute(f"IMPORT {DIR}/E")
    assert out.startswith("Replaced 'E' on WIP with 4 points and 1 hole(s)"), out
    assert set(ex.wip_shapes) == {'E', 'other', 'g'}          # no E_1
    assert ex.wip_shapes['E'] is e                           # same object
    assert pts(e) == [tuple(p) for p in SQUARE2]
    assert len(e.get_holes()) == 1
    style = e.attrs['style']
    assert (style['color'], style['fill'], style['width'], style['transparency'],
            style['z_coord']) == ('red', 'blue', 5, 0.5, 42), style
    assert e.attrs['relationships']['group'] == 'g'
    assert any(m is e for m in ex.wip_shapes['g'].get_members())
    imports = [h for h in e.attrs['history'] if h[0] == 'IMPORT']
    assert len(imports) == 2
    # the canvas draws the new outline
    assert e in ex.wip_canvas.get_shapes() or ex.wip_shapes['g'] in ex.wip_canvas.get_shapes()

    # re-import without holes drops them
    write(ex, 'E', SQUARE)
    ex.execute(f"IMPORT {DIR}/E")
    assert e.get_holes() == [] and pts(e) == [tuple(p) for p in SQUARE]
    print("re-import replaces in place ok")


def test_reimport_clears_hollow_state():
    ex = make()
    write(ex, 'E', SQUARE)
    ex.execute(f"IMPORT {DIR}/E")
    ex.wip_shapes['E'].attrs['hollow'] = {'original': {'points': SQUARE, 'holes': []}}
    write(ex, 'E', SQUARE2)
    ex.execute(f"IMPORT {DIR}/E")
    assert 'hollow' not in ex.wip_shapes['E'].attrs
    refuses(ex, "UNHOLLOW E", "")
    print("re-import clears hollow state ok")


def test_name_taken_by_non_polygon():
    ex = make()
    ex.execute("POLY a 0,0 50,0 50,50")
    ex.execute("POLY b 100,0 150,0 150,50")
    ex.execute("GROUP E a b")
    write(ex, 'E', SQUARE)
    refuses(ex, f"IMPORT {DIR}/E", "is a ShapeGroup, not a polygon")
    ex.execute("LINE L 0,0 10,10")
    write(ex, 'L', SQUARE)
    refuses(ex, f"IMPORT {DIR}/L", "is a Line")
    print("non-polygon name ok")


def test_layers():
    ex = make()
    ex.execute("SWITCH MAIN")
    write(ex, 'E', SQUARE)
    ex.execute(f"IMPORT {DIR}/E")
    base_e = ex.main_layers.get('base').shapes['E']
    ex.execute("LAYER NEW paint")
    # a different layer: a new E, base's untouched
    out = ex.execute(f"IMPORT {DIR}/E")
    assert "Imported" in out and "MAIN layer 'paint'" in out, out
    paint_e = ex.main_layers.get('paint').shapes['E']
    assert paint_e is not base_e
    write(ex, 'E', SQUARE2)
    out = ex.execute(f"IMPORT {DIR}/E")
    assert out.startswith("Replaced 'E' on MAIN layer 'paint'"), out
    assert pts(paint_e) == [tuple(p) for p in SQUARE2]
    assert pts(base_e) == [tuple(p) for p in SQUARE]
    # locked target layer
    ex.execute("LAYER LOCK paint")
    refuses(ex, f"IMPORT {DIR}/E", "layer 'paint' is locked")
    print("layers ok")


def test_undo():
    ex = make()
    write(ex, 'E', SQUARE)
    ex.execute(f"IMPORT {DIR}/E")
    undo = UndoStack(ex)
    write(ex, 'E', SQUARE2)
    before = undo.snapshot()
    ex.execute(f"IMPORT {DIR}/E")
    undo.record(before, "IMPORT")
    undo.do_undo()
    assert pts(ex.wip_shapes['E']) == [tuple(p) for p in SQUARE]
    print("undo ok")


def test_bad_files_leave_shape_alone():
    ex = make()
    write(ex, 'E', SQUARE)
    ex.execute(f"IMPORT {DIR}/E")
    write(ex, 'E', [[0, 0], [100, 100], [100, 0], [0, 100]])   # bow-tie
    refuses(ex, f"IMPORT {DIR}/E", "self-intersecting")
    assert pts(ex.wip_shapes['E']) == [tuple(p) for p in SQUARE]
    print("bad files ok")


if __name__ == '__main__':
    try:
        test_first_import()
        test_reimport_replaces_in_place()
        test_reimport_clears_hollow_state()
        test_name_taken_by_non_polygon()
        test_layers()
        test_undo()
        test_bad_files_leave_shape_alone()
    finally:
        shutil.rmtree(make().interface_dir / DIR, ignore_errors=True)
    print("ALL PASSED")
