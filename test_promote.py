#!/usr/bin/env python3
"""
PROMOTE / UNPROMOTE tests, including the AS <newname> clause: the new name
replaces the old one outright (name and canonical_name), a clash with AS is
an error, and the plain forms keep their suffix behaviour.

Run:  venv\\Scripts\\python test_promote.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.ui.undo import UndoStack

SQ = "100,100 200,100 200,200 100,200"


def make():
    ex = CommandExecutor(Canvas(), Canvas())
    ex.execute("SWITCH WIP")
    return ex


def names(registry):
    return set(registry)


def refuses(ex, cmd, expect):
    try:
        ex.execute(cmd)
    except Exception as e:
        assert expect in str(e), (cmd, str(e))
        return
    raise AssertionError(f"expected an error from: {cmd}")


def test_plain_forms_unchanged():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    ex.execute("PROMOTE COPY a")
    assert names(ex.wip_shapes) == {'a'} and names(ex.main_shapes) == {'a'}
    # second copy collides on MAIN -> suffix, canonical keeps 'a'
    ex.execute("PROMOTE COPY a")
    assert names(ex.main_shapes) == {'a', 'a_1'}
    assert ex.main_shapes['a_1'].name == 'a_1'
    assert ex.main_shapes['a_1'].canonical_name == 'a'
    ex.execute("PROMOTE a")
    assert names(ex.wip_shapes) == set()
    assert names(ex.main_shapes) == {'a', 'a_1', 'a_2'}
    print("plain forms unchanged ok")


def test_promote_copy_as():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    msg = ex.execute("PROMOTE COPY a AS hero")
    assert "as 'hero'" in msg and "copied" in msg, msg
    assert names(ex.wip_shapes) == {'a'}
    assert names(ex.main_shapes) == {'hero'}
    hero = ex.main_shapes['hero']
    assert hero.name == 'hero' and hero.canonical_name == 'hero'
    assert hero is not ex.wip_shapes['a']
    assert hero.attrs['geometry']['points'] == ex.wip_shapes['a'].attrs['geometry']['points']
    # no link back: a canonical lookup of 'a' on MAIN finds nothing
    assert ex._find_by_canonical('a', ex.main_shapes) == []
    # a later plain copy of 'a' lands as 'a', not 'a_1'
    ex.execute("PROMOTE COPY a")
    assert names(ex.main_shapes) == {'hero', 'a'}
    print("PROMOTE COPY AS ok")


def test_promote_move_as():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    ex.execute("PROMOTE a AS b")
    assert names(ex.wip_shapes) == set()
    assert names(ex.main_shapes) == {'b'}
    assert ex.main_shapes['b'].canonical_name == 'b'
    # shape is drawn on MAIN, gone from WIP's canvas list
    assert [s.name for s in ex.main_canvas.get_shapes()] == ['b']
    assert ex.wip_canvas.get_shapes() == []
    print("PROMOTE AS (move) ok")


def test_unpromote_as():
    ex = make()
    ex.execute("SWITCH MAIN")
    ex.execute(f"POLY m {SQ}")
    ex.execute("UNPROMOTE COPY m AS w")
    assert names(ex.main_shapes) == {'m'} and names(ex.wip_shapes) == {'w'}
    assert ex.wip_shapes['w'].canonical_name == 'w'
    ex.execute("UNPROMOTE m AS w2")
    assert names(ex.main_shapes) == set()
    assert names(ex.wip_shapes) == {'w', 'w2'}
    print("UNPROMOTE AS ok")


def test_clash_with_as_is_error():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    ex.execute(f"POLY b {SQ}")
    ex.execute("PROMOTE COPY b")
    refuses(ex, "PROMOTE a AS b", "'b' already exists on MAIN")
    # nothing changed: a still on WIP, MAIN still only b
    assert names(ex.wip_shapes) == {'a', 'b'}
    assert names(ex.main_shapes) == {'b'}
    print("clash with AS ok")


def test_syntax_errors():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    refuses(ex, "PROMOTE", "PROMOTE requires")
    refuses(ex, "PROMOTE COPY", "requires shape name")
    refuses(ex, "PROMOTE a AS", "expected PROMOTE [COPY] <shape> [AS <newname>]")
    refuses(ex, "PROMOTE a TO b", "expected")
    refuses(ex, "PROMOTE COPY a AS b extra", "expected")
    refuses(ex, "UNPROMOTE COPY", "requires shape name")
    refuses(ex, "PROMOTE nope AS x", "not found on WIP")
    assert names(ex.main_shapes) == set()
    # AS keyword is case-insensitive
    ex.execute("promote copy a as lower")
    assert names(ex.main_shapes) == {'lower'}
    print("syntax errors ok")


def test_group_as_and_history():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    ex.execute("POLY b 300,300 400,300 400,400 300,400")
    ex.execute("GROUP g a b")
    ex.execute("PROMOTE COPY g AS comp")
    comp = ex.main_shapes['comp']
    assert comp.attrs['type'] == 'ShapeGroup'
    assert comp.name == 'comp' and comp.canonical_name == 'comp'
    assert names(ex.wip_shapes) >= {'g'}
    assert any('PROMOTE COPY g AS comp' in str(h) for h in comp.attrs['history']), comp.attrs['history']
    print("group AS + history ok")


def test_from_dict_and_undo():
    ex = make()
    ex.execute(f"POLY a {SQ}")
    ex._execute_from_dict({'command': 'PROMOTE', 'name': 'a', 'mode': 'copy',
                           'new_name': 'd'})
    assert names(ex.main_shapes) == {'d'}
    # old-style dict without new_name still works
    ex._execute_from_dict({'command': 'PROMOTE', 'name': 'a', 'mode': 'copy'})
    assert names(ex.main_shapes) == {'d', 'a'}

    undo = UndoStack(ex)
    before = undo.snapshot()
    ex.execute("PROMOTE a AS z")
    undo.record(before, "PROMOTE a AS z")
    assert names(ex.wip_shapes) == set()
    undo.do_undo()
    assert names(ex.wip_shapes) == {'a'}
    assert names(ex.main_shapes) == {'d', 'a'}
    print("from dict + undo ok")


if __name__ == '__main__':
    test_plain_forms_unchanged()
    test_promote_copy_as()
    test_promote_move_as()
    test_unpromote_as()
    test_clash_with_as_is_error()
    test_syntax_errors()
    test_group_as_and_history()
    test_from_dict_and_undo()
    print("ALL PASSED")
