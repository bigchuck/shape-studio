#!/usr/bin/env python3
"""
Stale tracking for derived MAIN layers: LAYER COPY records sources, any
geometry change or deletion of a source makes the copy stale, style
changes don't, FUSE keeps the records, LAYER ACCEPT clears them, and the
records survive RENAME, undo and project save/load.

Run:  venv\\Scripts\\python test_stale.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.core import lineage
from src.ui.undo import UndoStack


def make():
    ex = CommandExecutor(Canvas(), Canvas())
    ex.execute("SWITCH MAIN")
    return ex


def setup(ex):
    """base: g = (a, b), f; gray: a copy"""
    ex.execute("POLY a 100,100 300,100 300,300 100,300")
    ex.execute("POLY b 200,200 400,200 400,400 200,400")
    ex.execute("POLY f 500,500 600,500 600,600")
    ex.execute("LINE ln 10,10 60,60")
    ex.execute("GROUP g a b")
    ex.execute("LAYER COPY base gray")


def problems(ex, layer='gray'):
    return lineage.layer_problems(ex.main_layers.get(layer),
                                  lineage.build_index(ex.main_layers))


def is_stale(ex, layer='gray'):
    return ex.layer_is_stale(layer)


def test_copy_records_sources():
    ex = make()
    setup(ex)
    base, gray = ex.main_layers.get('base'), ex.main_layers.get('gray')
    for name in ('a', 'b', 'f', 'ln', 'g'):
        assert base.shapes[name].attrs['uid'] != gray.shapes[name].attrs['uid'], name
    for name in ('a', 'b', 'f', 'ln'):
        rec, = gray.shapes[name].attrs['sources']
        assert rec['uid'] == base.shapes[name].attrs['uid']
        assert rec['layer'] == 'base' and rec['name'] == name
    assert 'sources' not in gray.shapes['g'].attrs          # groups go by members
    assert not is_stale(ex)
    assert "stale" not in ex.execute("LAYER").split('\n', 1)[1]
    print("copy records sources ok")


def test_geometry_changes_make_stale():
    for cmd, expect in [
        ("MOVE base:g 10,0", ['base:a', 'base:b']),
        ("ROTATE base:f 30", ['base:f']),
        ("SCALE base:g 1.5", ['base:a', 'base:b']),
        ("RESIZE base:g 2 1", ['base:a', 'base:b']),
        ("MOVE base:ln 5,5", ['base:ln']),
        ("REFLECT base:f AXIS=vertical", ['base:f']),
    ]:
        ex = make()
        setup(ex)
        ex.execute(cmd)
        p = problems(ex)
        assert p == {'changed': expect, 'deleted': []}, (cmd, p)
    print("geometry changes make stale ok")


def test_style_changes_dont():
    ex = make()
    setup(ex)
    for cmd in ("COLOR base:a red", "FILL base:b blue", "WIDTH base:f 5",
                "ALPHA base:a 0.5", "ZORDER base:f 50", "RENAME base:f ff"):
        ex.execute(cmd)
    assert not is_stale(ex), problems(ex)
    # a renamed source is still found, under its new name
    ex.execute("MOVE base:ff 1,1")
    assert problems(ex) == {'changed': ['base:ff'], 'deleted': []}
    # moving back to where it was is no change at all
    ex.execute("MOVE base:ff -1,-1")
    assert not is_stale(ex)
    print("style changes don't ok")


def test_deleted_and_moved_sources():
    ex = make()
    setup(ex)
    ex.execute("DELETE base:f")
    assert problems(ex) == {'changed': [], 'deleted': ['base:f']}
    # a source moved to another layer is still the same shape
    ex.execute("LAYER NEW other")
    ex.execute("LAYER MOVE base:ln other")
    assert problems(ex) == {'changed': [], 'deleted': ['base:f']}
    ex.execute("MOVE other:ln 3,3")
    assert problems(ex) == {'changed': ['other:ln'], 'deleted': ['base:f']}
    print("deleted and moved sources ok")


def test_derived_changes_dont_matter():
    ex = make()
    setup(ex)
    ex.execute("MOVE gray:g 40,40")             # editing the copy is the point
    ex.execute("ROTATE gray:f 15")
    assert not is_stale(ex)
    print("derived changes don't matter ok")


def test_fuse_keeps_sources():
    ex = make()
    setup(ex)
    ex.execute("FUSE gray:g")
    fused = ex.main_layers.get('gray').shapes['g']
    assert sorted(r['name'] for r in fused.attrs['sources']) == ['a', 'b']
    assert not is_stale(ex)
    ex.execute("UNGROUP base:g")
    ex.execute("MOVE base:a 0,5")
    assert problems(ex)['changed'] == ['base:a']
    info = ex.execute("INFO gray:g")
    assert "Copied from: base:a, base:b" in info and "Stale: base:a changed" in info, info
    print("FUSE keeps sources ok")


def test_chain_and_any_layer_as_source():
    ex = make()
    setup(ex)
    ex.execute("LAYER COPY gray fuse1")
    ex.execute("MOVE base:f 1,0")
    # gray is stale (its source moved); fuse1's source is gray, which didn't
    assert is_stale(ex, 'gray') and not is_stale(ex, 'fuse1')
    ex.execute("MOVE gray:f 1,0")
    assert problems(ex, 'fuse1') == {'changed': ['gray:f'], 'deleted': []}
    print("chain ok")


def test_accept():
    ex = make()
    setup(ex)
    ex.execute("MOVE base:g 10,0")
    ex.execute("DELETE base:f")
    out = ex.execute("LAYER ACCEPT gray")
    assert "base:a, base:b changed; base:f deleted" in out, out
    assert not is_stale(ex)
    assert 'sources' in ex.main_layers.get('gray').shapes['a'].attrs
    assert ex.main_layers.get('gray').shapes['f'].attrs['sources'] == []
    # tracking goes on after accepting
    ex.execute("MOVE base:g 1,0")
    assert problems(ex)['changed'] == ['base:a', 'base:b']
    assert "nothing to accept" in ex.execute("LAYER ACCEPT base")
    # works on a locked layer (it reviews, it doesn't edit shapes)
    ex.execute("LAYER LOCK gray")
    ex.execute("LAYER ACCEPT gray")
    assert not is_stale(ex)
    print("ACCEPT ok")


def test_list_use_and_info():
    ex = make()
    setup(ex)
    ex.execute("MOVE base:f 2,2")
    out = ex.execute("LAYER")
    assert "gray*" in out and "stale: base:f changed" in out, out
    assert "stale" in ex.execute("LAYER USE gray")
    info = ex.execute("INFO f")
    assert "Copied from: base:f" in info and "Stale: base:f changed" in info
    info = ex.execute("INFO a")
    assert "Stale: no" in info
    assert "Copied from" not in ex.execute("INFO base:f")
    print("LIST / USE / INFO ok")


def test_copies_and_load_get_new_ids():
    ex = make()
    setup(ex)
    ex.execute("SWITCH WIP")
    ex.execute("UNPROMOTE COPY base:f")
    assert ex.wip_shapes['f'].attrs['uid'] != ex.main_layers.get('base').shapes['f'].attrs['uid']
    ex.execute("PROMOTE f AS base:f2")             # a move keeps its id...
    ex.execute("SWITCH MAIN")
    f2 = ex.main_layers.get('base').shapes['f2']
    # ...and a fresh copy is not mistaken for the source: gray:f still
    # tracks base:f only
    ex.execute("MOVE base:f2 50,50")
    assert not is_stale(ex)
    # STORE + LOAD starts fresh: no sources, new ids
    name = "_test_stale_shape"
    path = ex.project_store_dir / f"{name}.json"
    try:
        # written directly (not via STORE) so no user shape file is touched
        with open(path, 'w') as f:
            json.dump(ex._serialize_for_store(ex.main_layers.get('gray').shapes['a']), f)
        ex.execute(f"LOAD {name} AS loaded")
        loaded = ex.main_shapes['loaded']
        assert 'sources' not in loaded.attrs
        assert loaded.attrs['uid'] != ex.main_layers.get('gray').shapes['a'].attrs['uid']
    finally:
        if path.exists():
            os.remove(path)
    print("copies and LOAD get new ids ok")


def test_undo_and_project():
    ex = make()
    setup(ex)
    undo = UndoStack(ex)
    before = undo.snapshot()
    ex.execute("MOVE base:f 9,9")
    undo.record(before, "MOVE")
    assert is_stale(ex)
    undo.do_undo()
    assert not is_stale(ex)
    undo.do_redo()
    assert is_stale(ex)

    name = "_test_stale_project.shapestudio"
    path = ex.projects_dir / name
    try:
        ex.execute(f"SAVE_PROJECT {name}")
        ex2 = make()
        ex2.execute(f"LOAD_PROJECT {name}")
        assert problems(ex2) == {'changed': ['base:f'], 'deleted': []}
        ex2.execute("LAYER ACCEPT gray")
        assert not is_stale(ex2)
    finally:
        if path.exists():
            os.remove(path)
    print("undo and project ok")


def test_old_shapes_without_ids():
    ex = make()
    setup(ex)
    # a shape from before ids existed gets one when first needed
    shape = ex.main_layers.get('base').shapes['f']
    del shape.attrs['uid']
    assert problems(ex) == {'changed': [], 'deleted': ['base:f']}
    assert shape.attrs.get('uid')
    print("old shapes ok")


if __name__ == '__main__':
    test_copy_records_sources()
    test_geometry_changes_make_stale()
    test_style_changes_dont()
    test_deleted_and_moved_sources()
    test_derived_changes_dont_matter()
    test_fuse_keeps_sources()
    test_chain_and_any_layer_as_source()
    test_accept()
    test_list_use_and_info()
    test_copies_and_load_get_new_ids()
    test_undo_and_project()
    test_old_shapes_without_ids()
    print("ALL PASSED")
