#!/usr/bin/env python3
"""
MAIN canvas layers: LAYER commands, layer:name namespaces, locking,
drawing order and styles, project save/load, undo, and the mouse picking
shapes across layers.

Run:  venv\\Scripts\\python test_layers.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.ui.undo import UndoStack

SQ_A = "100,100 300,100 300,300 100,300"
SQ_B = "200,200 400,200 400,400 200,400"


def make():
    ex = CommandExecutor(Canvas(), Canvas())
    ex.execute("SWITCH MAIN")
    return ex


def layer_names(ex):
    return ex.main_layers.names()


def shapes_of(ex, layer):
    return set(ex.main_layers.get(layer).shapes)


def refuses(ex, cmd, expect):
    try:
        ex.execute(cmd)
    except Exception as e:
        assert expect in str(e), (cmd, str(e))
        return
    raise AssertionError(f"expected an error from: {cmd}")


def pixel(ex, x, y):
    return ex.main_canvas.render().getpixel((x, y))


def three_layers(ex):
    """base: group g (a, b); gray: copy of base in GRAY; paint: E"""
    ex.execute(f"POLY a {SQ_A}")
    ex.execute(f"POLY b {SQ_B}")
    ex.execute("GROUP g a b")
    ex.execute("LAYER COPY base gray")
    ex.execute("LAYER STYLE gray GRAY")
    ex.execute("LAYER NEW paint")
    ex.execute("POLY E 500,500 600,500 600,600 500,600")


# ----------------------------------------------------------------------

def test_default_layer():
    ex = make()
    assert layer_names(ex) == ['base'] and ex.main_layers.active == 'base'
    ex.execute(f"POLY a {SQ_A}")
    assert shapes_of(ex, 'base') == {'a'}
    assert ex.main_shapes is ex.main_layers.get('base').shapes
    out = ex.execute("LAYER")
    assert "> base" in out and "1 shape(s)" in out, out
    # single layer: LIST / INFO read exactly as before
    assert ex.execute("LIST").startswith("MAIN canvas shapes:")
    assert "Location: MAIN\n" in ex.execute("INFO a")
    print("default layer ok")


def test_structure_commands():
    ex = make()
    ex.execute("LAYER NEW top")
    assert layer_names(ex) == ['base', 'top'] and ex.main_layers.active == 'top'
    ex.execute("LAYER NEW under BELOW base")
    assert layer_names(ex) == ['under', 'base', 'top']
    ex.execute("LAYER NEW mid ABOVE base")
    assert layer_names(ex) == ['under', 'base', 'mid', 'top']
    ex.execute("LAYER ORDER under TOP")
    assert layer_names(ex) == ['base', 'mid', 'top', 'under']
    ex.execute("LAYER ORDER under DOWN")
    assert layer_names(ex) == ['base', 'mid', 'under', 'top']
    ex.execute("LAYER ORDER base UP")
    assert layer_names(ex) == ['mid', 'base', 'under', 'top']
    ex.execute("LAYER ORDER top BOTTOM")
    assert layer_names(ex) == ['top', 'mid', 'base', 'under']
    ex.execute("LAYER ORDER top ABOVE base")
    assert layer_names(ex) == ['mid', 'base', 'top', 'under']
    ex.execute("LAYER ORDER mid BELOW under")
    assert layer_names(ex) == ['base', 'top', 'mid', 'under']
    refuses(ex, "LAYER ORDER mid ABOVE mid", "relative to itself")

    ex.execute("LAYER USE mid")
    ex.execute("LAYER RENAME mid middle")
    assert ex.main_layers.active == 'middle' and 'middle' in layer_names(ex)
    refuses(ex, "LAYER RENAME middle base", "already exists")
    refuses(ex, "LAYER NEW base", "already exists")
    refuses(ex, "LAYER NEW a:b", "not allowed")
    refuses(ex, "LAYER USE nope", "No layer 'nope'")
    refuses(ex, "LAYER FROB x", "Unknown LAYER action")
    refuses(ex, "LAYER NEW x SIDEWAYS base", "Usage")

    ex.execute(f"POLY p {SQ_A}")
    refuses(ex, "LAYER DELETE middle", "CONFIRM")
    ex.execute("LAYER DELETE middle CONFIRM")
    # the active layer went: the one below it becomes active
    assert ex.main_layers.active == 'top', ex.main_layers.active
    ex.execute("LAYER DELETE under")
    ex.execute("LAYER DELETE top")
    refuses(ex, "LAYER DELETE base", "only layer")

    ex.execute("LAYER NEW x")
    ex.execute(f"POLY q {SQ_A}")
    ex.execute("LAYER RESET")
    assert layer_names(ex) == ['base'] and not ex.main_shapes
    print("structure commands ok")


def test_styles_and_flags():
    ex = make()
    ex.execute("LAYER STYLE base GRAY 128")
    assert ex.main_layers.get('base').gray == '#808080'
    ex.execute("LAYER STYLE base GRAY red")
    assert ex.main_layers.get('base').gray == '#ff0000'
    refuses(ex, "LAYER STYLE base GRAY 300", "0-255")
    refuses(ex, "LAYER STYLE base GRAY notacolor", "not a gray level")
    refuses(ex, "LAYER STYLE base WIRE 3", "Usage")
    ex.execute("LAYER STYLE base WIRE")
    ex.execute("LAYER HIDE base")
    ex.execute("LAYER LOCK base")
    out = ex.execute("LAYER LIST")
    assert "[WIRE, hidden, locked]" in out, out
    ex.execute("LAYER SHOW base")
    ex.execute("LAYER UNLOCK base")
    ex.execute("LAYER STYLE base ASIS")
    assert "[ASIS]" in ex.execute("LAYER")
    print("styles and flags ok")


def test_namespaces():
    ex = make()
    three_layers(ex)
    # same names in base and gray, separate objects
    assert shapes_of(ex, 'base') == shapes_of(ex, 'gray') == {'a', 'b', 'g'}
    base, gray = ex.main_layers.get('base'), ex.main_layers.get('gray')
    assert base.shapes['a'] is not gray.shapes['a']
    # the copy's group points at the copy's members
    assert all(m is gray.shapes[m.name] for m in gray.shapes['g'].get_members())

    # qualified command runs in that layer; active layer comes back
    assert ex.main_layers.active == 'paint'
    ex.execute("MOVE gray:g 10,0")
    assert ex.main_layers.active == 'paint'
    assert gray.shapes['a'].attrs['geometry']['points'][0] == (110, 100)
    assert base.shapes['a'].attrs['geometry']['points'][0] == (100, 100)
    # creating with a qualified name puts the shape in that layer
    ex.execute("POLY base:n 10,10 50,10 50,50")
    assert 'n' in shapes_of(ex, 'base') and ex.main_layers.active == 'paint'
    # bare name = active layer
    refuses(ex, "MOVE a 1,1", "not found")
    ex.execute("COLOR E red")
    # errors
    refuses(ex, "MOVE nolayer:a 1,1", "only allowed as <layer>:<name>")
    refuses(ex, "POLY x:y:z 1,1 2,2 3,1", "only allowed as <layer>:<name>")
    refuses(ex, "POLY base: 1,1 2,2 3,1", "only allowed as <layer>:<name>")
    refuses(ex, "GROUP h base:n paint:E", "one layer")
    # WORKWITH with a qualified name keeps the layer switch
    ex.execute("WORKWITH base:n")
    assert ex.main_layers.active == 'base' and ex.workwith == 'n'
    ex.execute("LAYER USE paint")
    assert ex.workwith is None
    # INFO / LIST name the layer once there are several
    assert "Location: MAIN (layer paint)" in ex.execute("INFO E")
    assert ex.execute("LIST").startswith("MAIN layer 'paint' shapes:")
    print("namespaces ok")


def test_wip_and_promote():
    ex = make()
    three_layers(ex)
    ex.execute("SWITCH WIP")
    refuses(ex, f"POLY gray:x {SQ_A}", "SWITCH MAIN first")
    refuses(ex, f"POLY nolayer:x {SQ_A}", "only allowed")
    # UNPROMOTE from a named MAIN layer while WIP is active
    ex.execute("UNPROMOTE COPY paint:E")
    assert 'E' in ex.wip_shapes and 'E' in shapes_of(ex, 'paint')
    # PROMOTE into a named layer with AS
    ex.execute(f"POLY w {SQ_A}")
    ex.execute("PROMOTE COPY w AS base:w2")
    assert 'w2' in shapes_of(ex, 'base')
    assert ex.main_layers.active == 'paint'
    # plain PROMOTE goes to the active layer
    ex.execute("PROMOTE w")
    assert 'w' in shapes_of(ex, 'paint')
    print("WIP and PROMOTE ok")


def test_locking():
    ex = make()
    three_layers(ex)
    ex.execute("LAYER LOCK base")
    ex.execute("LAYER USE base")
    for cmd in ("MOVE g 5,5", f"POLY z {SQ_A}", "COLOR a red", "DELETE n",
                "RENAME a aa", "ZORDER a 5", "UNGROUP g", "ROTATE g 10"):
        refuses(ex, cmd, "layer 'base' is locked")
    refuses(ex, "MOVE base:g 5,5", "locked")
    # read-only commands still work
    ex.execute("LIST")
    ex.execute("INFO a")
    ex.execute("LAYER ORDER base TOP")
    ex.execute("LAYER STYLE base WIRE")
    ex.execute("LAYER HIDE base")
    ex.execute("LAYER SHOW base")
    ex.execute("LAYER COPY base base2")          # copying from it is fine
    assert ex.main_layers.get('base2').locked is False
    # structure changes that would lose shapes are refused
    refuses(ex, "LAYER DELETE base CONFIRM", "locked")
    refuses(ex, "LAYER MOVE base:g paint", "locked")
    refuses(ex, "LAYER MOVE paint:E base", "locked")
    refuses(ex, "LAYER RESET", "unlock base first")
    # promote into / move out of a locked layer
    ex.execute("LAYER USE base")
    ex.execute("SWITCH WIP")
    ex.execute(f"POLY w {SQ_A}")
    refuses(ex, "PROMOTE w", "locked")
    refuses(ex, "UNPROMOTE a", "locked")
    ex.execute("UNPROMOTE COPY a")              # a copy leaves base alone
    ex.execute("SWITCH MAIN")
    # BATCH onto a locked active layer
    try:
        ex._execute_batch_layered({'command': 'BATCH', 'target_canvas': 'MAIN'}, 'BATCH')
        raise AssertionError("BATCH on a locked layer ran")
    except ValueError as e:
        assert 'locked' in str(e)
    # structured (JSON/template) commands obey the lock too
    try:
        ex._execute_from_dict({'command': 'DELETE', 'name': 'a'})
        raise AssertionError("dict DELETE on a locked layer ran")
    except ValueError as e:
        assert 'locked' in str(e)
    # CLEAR empties the other layers and keeps the locked one
    out = ex.execute("CLEAR MAIN ALL")
    assert "locked layer(s) kept: base" in out, out
    assert shapes_of(ex, 'base') == {'a', 'b', 'g'}
    assert not shapes_of(ex, 'paint') and not shapes_of(ex, 'gray')
    assert not shapes_of(ex, 'base2')
    # the layers themselves stay
    assert sorted(layer_names(ex)) == ['base', 'base2', 'gray', 'paint']
    print("locking ok")


def test_layer_move():
    ex = make()
    three_layers(ex)
    refuses(ex, "LAYER MOVE gray:a paint", "member of group 'g'")
    ex.execute("LAYER MOVE gray:g paint")
    assert shapes_of(ex, 'paint') == {'E', 'g', 'a', 'b'}
    assert not shapes_of(ex, 'gray')
    refuses(ex, "LAYER MOVE base:g paint", "already has")
    refuses(ex, "LAYER MOVE E paint", "already in layer")
    refuses(ex, "LAYER MOVE nope base", "not found")
    # nested groups move whole
    ex.execute("LAYER USE base")
    ex.execute("POLY c 500,100 600,100 600,200")
    ex.execute("GROUP outer g c")
    ex.execute("LAYER MOVE outer gray")
    assert shapes_of(ex, 'gray') == {'outer', 'g', 'a', 'b', 'c'}
    assert not shapes_of(ex, 'base')
    print("LAYER MOVE ok")


def test_drawing():
    ex = make()
    ex.execute("GRID OFF")
    ex.execute(f"POLY a {SQ_A}")
    ex.execute("FILL a blue")
    ex.execute("LAYER NEW top")
    ex.execute(f"POLY b {SQ_B}")
    ex.execute("FILL b red")
    # overlap (250,250): the top layer wins whatever the z values are
    ex.execute("ZORDER b -100")
    assert pixel(ex, 250, 250) == (255, 0, 0), pixel(ex, 250, 250)
    ex.execute("LAYER ORDER top BOTTOM")
    assert pixel(ex, 250, 250) == (0, 0, 255)
    # hidden layers don't draw, and SAVE leaves them out
    ex.execute("LAYER HIDE base")
    assert pixel(ex, 250, 250) == (255, 0, 0)
    assert pixel(ex, 150, 150) == (255, 255, 255)
    ex.execute("LAYER SHOW base")
    # WIRE: no fill, outline kept
    ex.execute("LAYER STYLE base WIRE")
    assert pixel(ex, 150, 150) == (255, 255, 255)
    assert pixel(ex, 100, 150) == (0, 0, 0)
    # GRAY: flat gray fill, faint outline, shape's own style untouched
    ex.execute("LAYER STYLE base GRAY 200")
    assert pixel(ex, 150, 150) == (200, 200, 200)
    assert pixel(ex, 100, 150) == (180, 180, 180), pixel(ex, 100, 150)
    assert ex.main_shapes.get('a') is None          # active layer is 'top'
    a = ex.main_layers.get('base').shapes['a']
    assert a.attrs['style']['fill'] == 'blue' and a.attrs['style']['color'] == 'black'
    # GRAY on a group: member outlines show inside the gray area
    ex.execute("LAYER USE base")
    ex.execute("POLY c 120,500 260,500 260,640 120,640")
    ex.execute("POLY d 200,560 340,560 340,700 200,700")
    ex.execute("GROUP cd c d")
    assert pixel(ex, 230, 600) == (200, 200, 200)
    assert pixel(ex, 260, 600) == (180, 180, 180)  # c's right edge, inside d
    # solo (BATCH): only that layer draws
    ex.main_canvas.solo_layer = 'top'
    assert pixel(ex, 150, 150) == (255, 255, 255)
    ex.main_canvas.solo_layer = None
    # SAVE writes the display image: hidden layer missing there too
    ex.execute("LAYER HIDE top")
    ex.main_canvas.redraw()
    assert ex.main_canvas.image.getpixel((350, 350))[:3] == (255, 255, 255)
    print("drawing ok")


def test_project_round_trip():
    ex = make()
    three_layers(ex)
    ex.execute("LAYER LOCK base")
    ex.execute("LAYER HIDE gray")
    ex.execute("LAYER STYLE gray GRAY 150")
    name = "_test_layers_project.shapestudio"
    path = ex.projects_dir / name
    try:
        ex.execute(f"SAVE_PROJECT {name}")
        ex2 = make()
        out = ex2.execute(f"LOAD_PROJECT {name}")
        assert "in 3 layers" in out, out
        assert layer_names(ex2) == ['base', 'gray', 'paint']
        assert ex2.main_layers.active == 'paint'
        base, gray = ex2.main_layers.get('base'), ex2.main_layers.get('gray')
        assert base.locked and not gray.visible and gray.style == 'GRAY'
        assert gray.gray == '#969696'
        assert set(gray.shapes) == {'a', 'b', 'g'}
        assert all(m is gray.shapes[m.name] for m in gray.shapes['g'].get_members())

        # a project saved before layers loads into 'base'
        with open(path) as f:
            data = json.load(f)
        data['main_shapes'] = data['main_layers']['layers'][2]['shapes']
        del data['main_layers']
        with open(path, 'w') as f:
            json.dump(data, f)
        ex3 = make()
        ex3.execute(f"LOAD_PROJECT {name}")
        assert layer_names(ex3) == ['base'] and set(ex3.main_shapes) == {'E'}
    finally:
        if path.exists():
            os.remove(path)
    print("project round trip ok")


def test_undo():
    ex = make()
    three_layers(ex)
    undo = UndoStack(ex)

    def step(cmd):
        before = undo.snapshot()
        ex.execute(cmd)
        undo.record(before, cmd)

    step("LAYER DELETE gray CONFIRM")
    assert layer_names(ex) == ['base', 'paint']
    undo.do_undo()
    assert layer_names(ex) == ['base', 'gray', 'paint']
    assert set(ex.main_layers.get('gray').shapes) == {'a', 'b', 'g'}
    step("LAYER USE base")
    step("MOVE g 10,10")
    undo.do_undo()
    assert ex.main_layers.get('base').shapes['a'].attrs['geometry']['points'][0] == (100, 100)
    undo.do_undo()
    assert ex.main_layers.active == 'paint'
    undo.do_redo()
    assert ex.main_layers.active == 'base'
    # canvas shows the restored layers
    assert len(ex.main_canvas.get_shapes()) == len(ex.main_layers.all_shapes()) - 2
    print("undo ok")


class Ev:
    """Minimal stand-in for a Tk event."""
    def __init__(self, x=0, y=0, state=0, keysym='', char=''):
        self.x, self.y, self.state, self.keysym, self.char = x, y, state, keysym, char


_last_ui = []


def make_ui():
    # One Tk root at a time, or PhotoImage binds to a dead interpreter
    import tkinter
    from src.ui.interface import ShapeStudioUI
    while _last_ui:
        _last_ui.pop().root.destroy()
    tkinter._default_root = None
    ex = CommandExecutor(Canvas(), Canvas())
    ShapeStudioUI._save_command_history = lambda self: None   # keep history.json clean
    ShapeStudioUI._load_command_history = lambda self: setattr(self, 'command_history', [])
    ui = ShapeStudioUI(ex)
    ui.root.withdraw()
    _last_ui.append(ui)
    return ui


def screen(ui, x, y):
    return ui.manipulator._to_widget((x, y))


def drag(ui, start, end):
    m = ui.manipulator
    sx, sy = screen(ui, *start)
    ex, ey = screen(ui, *end)
    m._on_press(Ev(sx, sy))
    m._on_drag(Ev((sx + ex) / 2, (sy + ey) / 2))
    m._on_drag(Ev(ex, ey))
    m._on_release(Ev(ex, ey))


def click(ui, x, y):
    drag(ui, (x, y), (x, y))


def last_cmds(ui, n=1):
    return ui.generated_history[-n:]


def test_mouse_across_layers():
    ui = make_ui()
    ex = ui.executor
    ex.execute("SWITCH MAIN")
    ex.execute("POLY low 100,100 300,100 300,300 100,300")
    ex.execute("LAYER NEW top")
    ex.execute("POLY high 500,500 600,500 600,600 500,600")
    ui._update_canvas_display()
    ui._update_canvas_indicators()
    assert "[top]" in ui.canvas_indicator.cget('text')
    m = ui.manipulator

    # dragging a shape in another layer switches to it first, then moves
    drag(ui, (150, 150), (160, 150))
    assert last_cmds(ui, 2) == ["LAYER USE base", "MOVE low 10,0"], last_cmds(ui, 2)
    assert ex.main_layers.active == 'base' and m.selection == ['low']
    ui._update_canvas_indicators()
    assert "[base]" in ui.canvas_indicator.cget('text')

    # a locked layer is passed through: the click reaches the layer below
    ex.execute("LAYER USE top")
    ex.execute("POLY cover 100,100 300,100 300,300 100,300")
    ex.execute("LAYER LOCK top")
    ui._update_canvas_display()
    drag(ui, (150, 150), (150, 160))
    assert last_cmds(ui, 2) == ["LAYER USE base", "MOVE low 0,10"], last_cmds(ui, 2)

    # hidden layers are passed through too; nothing under -> nothing selected
    ex.execute("LAYER UNLOCK top")
    ex.execute("LAYER HIDE top")
    ui._update_canvas_display()
    click(ui, 550, 550)
    assert m.selection == []

    # alt-click steps down the stack, across layers
    ex.execute("LAYER SHOW top")
    ui._update_canvas_display()
    sx, sy = screen(ui, 150, 150)
    m._on_press(Ev(sx, sy, 0x20000), alt=True)
    m._on_release(Ev(sx, sy))
    assert (ex.main_layers.active, m.selection) == ('top', ['cover'])
    m._on_press(Ev(sx, sy, 0x20000), alt=True)
    m._on_release(Ev(sx, sy))
    assert (ex.main_layers.active, m.selection) == ('base', ['low'])

    # locking the active layer drops the selection
    ex.execute("LAYER LOCK base")
    m._validate()
    assert m.selection == []
    print("mouse across layers ok")


def test_drag_after_alt_click():
    """gray (a copy) drawn over base: click picks gray's shape, alt+click
    reaches base's, and a plain drag then moves base's - not gray's."""
    ui = make_ui()
    ex = ui.executor
    ex.execute("SWITCH MAIN")
    ex.execute("POLY a 100,100 300,100 300,300 100,300")
    ex.execute("LAYER COPY base gray")              # gray is above base
    ex.execute("LAYER USE base")
    ui._update_canvas_display()
    m = ui.manipulator

    click(ui, 150, 150)
    assert (ex.main_layers.active, m.selection) == ('gray', ['a'])
    sx, sy = screen(ui, 150, 150)
    m._on_press(Ev(sx, sy, 0x20000), alt=True)
    m._on_release(Ev(sx, sy))
    assert (ex.main_layers.active, m.selection) == ('base', ['a'])

    drag(ui, (150, 150), (170, 150))
    assert last_cmds(ui) == ["MOVE a 20,0"], last_cmds(ui)
    assert ex.main_layers.active == 'base'
    base_a = ex.main_layers.get('base').shapes['a']
    gray_a = ex.main_layers.get('gray').shapes['a']
    assert base_a.attrs['geometry']['points'][0] == (120, 100)
    assert gray_a.attrs['geometry']['points'][0] == (100, 100)
    assert ex.layer_is_stale('gray')

    # nothing selected under the pointer: the topmost shape is picked again
    m.select([])
    click(ui, 150, 150)
    assert (ex.main_layers.active, m.selection) == ('gray', ['a'])
    print("drag after alt+click ok")


if __name__ == '__main__':
    test_default_layer()
    test_structure_commands()
    test_styles_and_flags()
    test_namespaces()
    test_wip_and_promote()
    test_locking()
    test_layer_move()
    test_drawing()
    test_project_round_trip()
    test_undo()
    test_mouse_across_layers()
    test_drag_after_alt_click()
    print("ALL PASSED")
