#!/usr/bin/env python3
"""
Interactive manipulation tests: geometry helpers, gesture -> command
translation through the real UI (events simulated), preview/result
agreement, and undo/redo.

Run:  venv\\Scripts\\python test_manipulation.py
"""
import os
import sys
import copy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.ui import manip_geometry as geo
from src.ui.interface import ShapeStudioUI


class Ev:
    """Minimal stand-in for a Tk event."""
    def __init__(self, x=0, y=0, state=0, keysym='', char=''):
        self.x, self.y, self.state, self.keysym, self.char = x, y, state, keysym, char


_last_ui = []


def make_ui():
    # One Tk root at a time, or PhotoImage binds to a dead interpreter
    while _last_ui:
        _last_ui.pop().root.destroy()
    import tkinter
    tkinter._default_root = None
    ex = CommandExecutor(Canvas(), Canvas())
    ShapeStudioUI._save_command_history = lambda self: None   # keep history.json clean
    ShapeStudioUI._load_command_history = lambda self: setattr(self, 'command_history', [])
    ui = ShapeStudioUI(ex)
    ui.root.withdraw()
    _last_ui.append(ui)
    return ui


def screen(ui, x, y):
    """Widget coordinates of canvas point (x, y)."""
    return ui.manipulator._to_widget((x, y))


def drag(ui, start, end, shift=False):
    m = ui.manipulator
    state = 0x0001 if shift else 0
    sx, sy = screen(ui, *start)
    ex, ey = screen(ui, *end)
    (m._on_press(Ev(sx, sy, state), shift=shift))
    m._on_drag(Ev((sx + ex) / 2, (sy + ey) / 2, state))
    m._on_drag(Ev(ex, ey, state))
    m._on_release(Ev(ex, ey, state))


def points(ui, name):
    return ui.executor.get_active_shapes()[name].attrs['geometry']['points']


def last_cmds(ui, n=1):
    return ui.generated_history[-n:]


def test_geometry():
    assert geo.fmt(40, 0) == '40' and geo.fmt(1.0) == '1' and geo.fmt(1.25) == '1.25'
    assert geo.fmt(-0.0001) == '0'
    sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
    assert geo.point_in_ring((5, 5), sq) and not geo.point_in_ring((15, 5), sq)
    assert abs(geo.rotation_angle((0, 0), (10, 0), (0, 10)) - 90) < 1e-9
    assert geo.rotation_angle((0, 0), (10, 0), (10, 2), snap=15) == 15
    assert geo.scale_factor((0, 0), (10, 0), (20, 0)) == 2
    print("geometry ok")


def test_select_and_move():
    ui = make_ui()
    ui.executor.execute("POLY a 100,100 200,100 200,200 100,200")
    ui.executor.execute("POLY b 300,300 400,300 400,400 300,400")
    ui._update_canvas_display()
    m = ui.manipulator

    drag(ui, (150, 150), (180, 130))
    assert last_cmds(ui) == ["MOVE a 30,-20"], last_cmds(ui)
    assert points(ui, 'a')[0] == (130, 80)
    assert m.selection == ['a']

    # Box-select both: a loose selection - no command; a drag moves each
    drag(ui, (50, 50), (450, 450))
    assert sorted(m.selection) == ['a', 'b']
    assert last_cmds(ui) == ["MOVE a 30,-20"]
    assert m._handles() == []                     # no scale/rotate handles
    drag(ui, (350, 350), (360, 360))
    assert last_cmds(ui, 2) == ["MOVE a 10,10", "MOVE b 10,10"], last_cmds(ui, 2)
    ui._undo_redo('UNDO')                         # one step for both
    assert points(ui, 'b')[0] == (300, 300) and points(ui, 'a')[0] == (130, 80)
    ui._undo_redo('UNDO')
    assert points(ui, 'a')[0] == (100, 100)
    ui._undo_redo('REDO')
    assert points(ui, 'a')[0] == (130, 80)
    print("select/move/undo ok")


def shift_click(ui, x, y):
    sx, sy = screen(ui, x, y)
    ui.manipulator._on_press(Ev(sx, sy, 1), shift=True)
    ui.manipulator._on_release(Ev(sx, sy, 1))


def click(ui, x, y):
    drag(ui, (x, y), (x, y))


def test_explicit_groups():
    ui = make_ui()
    ex = ui.executor
    ex.execute("POLY a 100,100 200,100 200,200 100,200")
    ex.execute("POLY b 300,100 400,100 400,200 300,200")
    ex.execute("POLY c 100,400 200,400 200,500 100,500")
    ex.execute("POLY d 300,400 400,400 400,500 300,500")
    ex.execute("POLY e 550,400 650,400 650,500 550,500")
    ui._update_canvas_display()
    m = ui.manipulator
    shapes = ex.get_active_shapes()

    # shift+click is the group constructor
    click(ui, 150, 150)
    assert m.selection == ['a'] and not ui.generated_history
    shift_click(ui, 350, 150)
    assert last_cmds(ui) == ["GROUP grp1 a b"] and m.selection == ['grp1']

    # Corner-scale the group as one unit; preview matches the result
    se = {k: pt for k, pt, _ in m._handles()}['se']
    m._start_handle_drag(('se', se, None), se)
    preview, make = m._transform_preview(m.drag, (se[0] + 50, se[1] + 20), False)
    m.drag = None
    drag(ui, se, (se[0] + 50, se[1] + 20))
    assert last_cmds(ui) == [make('grp1')] and make('grp1').startswith('SCALE grp1')
    got = [p for n in ('a', 'b') for p in shapes[n].attrs['geometry']['points']]
    want = [p for mem in preview.get_members() for p in mem.attrs['geometry']['points']]
    assert all(abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6 for p, q in zip(got, want))

    # A second group alongside; deselecting keeps both
    click(ui, 150, 450)
    shift_click(ui, 350, 450)
    assert last_cmds(ui) == ["GROUP grp2 c d"]
    click(ui, 740, 740)
    assert m.selection == [] and last_cmds(ui) == ["GROUP grp2 c d"]
    assert 'grp1' in shapes and 'grp2' in shapes

    # Clicking a member selects its group; shift+click outside adds to it
    cx, cy = shapes['c'].get_centroid()
    click(ui, cx, cy)
    assert m.selection == ['grp2']
    shift_click(ui, 600, 450)
    assert last_cmds(ui, 2) == ["UNGROUP grp2", "GROUP grp2 c d e"], last_cmds(ui, 2)
    assert m.selection == ['grp2']
    # ...and shift+click on a member takes it out
    shift_click(ui, *shapes['d'].get_centroid())
    assert last_cmds(ui) == ["EXTRACT d FROM grp2"] and m.selection == ['grp2']
    shift_click(ui, *shapes['e'].get_centroid())
    assert last_cmds(ui) == ["EXTRACT e FROM grp2"]
    assert 'grp2' not in shapes and m.selection == ['c']   # dissolved at one member

    # U ungroups; the members stay selected as a loose set; G regroups
    click(ui, *shapes['a'].get_centroid())
    assert m.selection == ['grp1']
    m._on_key(Ev(keysym='u', char='u'))
    assert last_cmds(ui) == ["UNGROUP grp1"] and sorted(m.selection) == ['a', 'b']
    m._on_key(Ev(keysym='g', char='g'))
    assert last_cmds(ui) == ["GROUP grp1 a b"] and m.selection == ['grp1']

    # Undo of a GROUP leaves its members selected
    ui._undo_redo('UNDO')
    assert 'grp1' not in shapes and sorted(m.selection) == ['a', 'b']
    ui._undo_redo('REDO')
    assert m.selection == ['a', 'b'] or m.selection == ['grp1']

    # R rotates the group as a unit; H mirrors each polygon in it
    m.select(['grp1'])
    m._on_key(Ev(keysym='r', char='r'))
    assert last_cmds(ui) == ["ROTATE grp1 15"]
    m._on_key(Ev(keysym='h', char='h'))
    assert last_cmds(ui, 2) == ["REFLECT a AXIS=vertical", "REFLECT b AXIS=vertical"]

    # Del removes the group and its members
    m._on_key(Ev(keysym='Delete'))
    assert last_cmds(ui, 3) == ["UNGROUP grp1", "DELETE a", "DELETE b"]
    assert set(shapes) == {'c', 'd', 'e'}
    log = ui.command_log.get("1.0", "end")
    assert "!!" not in log, log
    print("explicit groups ok")


def test_group_not_drawn_twice():
    ex = CommandExecutor(Canvas(), Canvas())
    ex.execute("POLY a 10,10 50,10 50,50")
    ex.execute("POLY b 60,10 90,10 90,50")
    ex.execute("GROUP g a b")
    ex.execute("POLY c 200,200 250,200 250,250")
    ex.execute("DELETE c")                        # forces a canvas sync
    names = [s.name for s in ex.active_canvas.shapes]
    assert sorted(names) == ['a', 'b'], names
    print("sync ok")


def test_handles_match_preview():
    ui = make_ui()
    ex = ui.executor
    ex.execute("POLY p 100,100 300,120 280,260 120,240")
    ui._update_canvas_display()
    m = ui.manipulator
    sx, sy = screen(ui, 200, 180)
    m._on_press(Ev(sx, sy)); m._on_release(Ev(sx, sy))
    assert m.selection == ['p']

    handles = {k: pt for k, pt, _ in m._handles()}
    for kind, offset, shift, verb in (('se', (40, 30), False, 'SCALE'),
                                      ('e', (50, 0), False, 'RESIZE'),
                                      ('ne', (20, -40), True, 'RESIZE'),
                                      ('rot', (80, 20), False, 'ROTATE')):
        handles = {k: pt for k, pt, _ in m._handles()}
        hx, hy = handles[kind]
        # Compute the preview the drag would show, then compare with the result
        m._start_handle_drag((kind, handles[kind], None), (hx, hy))
        preview, make = m._transform_preview(m.drag, (hx + offset[0], hy + offset[1]), shift)
        cmd = make('p')
        m.drag = None
        drag(ui, (hx, hy), (hx + offset[0], hy + offset[1]), shift=shift)
        got = last_cmds(ui)[0]
        assert got == cmd and got.startswith(verb), (got, cmd)
        for p, q in zip(points(ui, 'p'), preview.attrs['geometry']['points']):
            assert abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6
    print("handles ok:", last_cmds(ui, 4))


def test_deform_and_keys():
    ui = make_ui()
    ex = ui.executor
    ex.execute("POLY p 100,100 300,140 290,200 110,170")
    ex.execute("LINE ln 400,400 500,450")
    ui._update_canvas_display()
    m = ui.manipulator
    m.select(['p'])
    m._on_key(Ev(keysym='d', char='d'))
    assert m.deform_mode
    kind, pt, info = m._handles()[0]          # major-axis end handle
    frame = info['frame']
    target = geo.frame_point(frame, frame[3][1] * 1.5, 0)
    drag(ui, pt, target)
    cmd = last_cmds(ui)[0]
    assert cmd.startswith("DEFORM p AXIS=major ALONG=1.5") and cmd.endswith("ACROSS=1"), cmd

    m.select(['p'])
    m._on_key(Ev(keysym='h', char='h'))
    assert last_cmds(ui)[0] == "REFLECT p AXIS=vertical"
    m._on_key(Ev(keysym='R', char='R', state=0x0001))
    assert last_cmds(ui)[0] == "ROTATE p -15"

    # Nudges coalesce into one MOVE
    m.select(['ln'])
    for _ in range(3):
        m._on_key(Ev(keysym='Right'))
    m._on_key(Ev(keysym='Down', state=0x0001))
    m.flush_nudge()
    assert last_cmds(ui)[0] == "MOVE ln 3,10", last_cmds(ui)
    assert ex.get_active_shapes()['ln'].attrs['geometry']['start'] == (403, 410)

    m.select(['ln'])
    m._on_key(Ev(keysym='Delete'))
    assert 'ln' not in ex.get_active_shapes()
    ui._undo_redo('UNDO')
    assert 'ln' in ex.get_active_shapes()
    print("deform/keys ok")


def test_groups_and_zoom():
    ui = make_ui()
    ex = ui.executor
    ex.execute("POLY a 100,100 200,100 200,200 100,200")
    ex.execute("POLY b 220,100 320,100 320,200 220,200")
    ex.execute("GROUP g a b")
    ui.zoom_level = 2.0
    ex.active_canvas.show_rulers = False
    ui._update_canvas_display()
    drag(ui, (150, 150), (160, 150))
    assert last_cmds(ui) == ["MOVE g 10,0"], last_cmds(ui)
    assert points(ui, 'b')[0] == (230, 100)
    print("groups/zoom ok")


def test_typed_errors_logged_and_undo():
    ui = make_ui()
    ui.command_input.insert(0, "MOVE nosuch 1,1")
    ui._execute_command()               # must not raise
    log = ui.command_log.get('1.0', 'end')
    assert "!! Shape 'nosuch' not found" in log, log
    ui.command_input.insert(0, "POLY t 1,1 50,1 50,50")
    ui._execute_command()
    ui.command_input.insert(0, "undo")
    ui._execute_command()
    assert 't' not in ui.executor.get_active_shapes()
    print("typed path ok")


def test_hints():
    ui = make_ui()
    ex = ui.executor
    ex.execute("POLY a 100,100 200,100 200,200 100,200")
    ex.execute("POLY b 300,100 400,100 400,200 300,200")
    ex.execute("LINE ln 100,400 300,450")
    ui._update_canvas_display()
    m = ui.manipulator

    assert m.hint().startswith("Click a shape to select")
    assert "click canvas for keys" not in m.hint()        # nothing to key yet
    m.select(['a'])
    h = m.hint(focused=True)
    assert h.startswith("a — handles: scale/rotate") and "D deform" in h and "H/V mirror" in h
    assert "click canvas for keys" in m.hint(focused=False)
    assert ui.hint_label.cget('text') == m.hint()             # label follows selection
    m.select(['ln'])
    assert "D deform" not in m.hint(True) and "H/V" not in m.hint(True)
    m.select(['a', 'b'])
    assert m.hint(True).startswith("2 shapes, not grouped — G to group")
    m._on_key(Ev(keysym='g', char='g'))
    h = m.hint(True)
    assert h.startswith("grp1 (2 shapes)") and "U ungroup" in h, h
    m.select(['a'])
    m.select(['grp1'])
    ex.execute("POLY c 500,500 600,500 600,600")
    m.select(['c'])
    m._on_key(Ev(keysym='d', char='d'))
    assert m.hint(True).startswith("DEFORM c")

    ui._show_keys_help()
    log = ui.command_log.get('1.0', 'end')
    assert "HELP MOUSE" in log and "Group a shape with the selection" in log
    print("hints ok")


def test_history_recall():
    ui = make_ui()
    ex = ui.executor
    entry = ui.command_input
    for cmd in ("LOAD s1", "POLY t 1,1 50,1 50,50", "LOAD s2", "COLOR t red"):
        ui.command_history.append(cmd)
    ex.execute("POLY a 100,100 200,100 200,200")
    ui._update_canvas_display()
    ui.manipulator.select(['a'])
    ui.manipulator._on_key(Ev(keysym='r', char='r'))      # gesture command
    assert ui.command_history[-1] == "COLOR t red"         # not recalled
    assert "ROTATE a 15" in ui.command_log.get('1.0', 'end')

    # Plain up/down: every typed command, newest first
    ui._history_up(None)
    assert entry.get() == "COLOR t red"
    ui._history_up(None)
    assert entry.get() == "LOAD s2"

    # Prefix: only matching commands, case-insensitive
    entry.delete(0, 'end'); ui.history_index = -1
    entry.insert(0, "load")
    ui._history_up(None)
    assert entry.get() == "LOAD s2"
    ui._history_up(None)
    assert entry.get() == "LOAD s1"
    ui._history_up(None)
    assert entry.get() == "LOAD s1"                         # clamp at oldest
    ui._history_down(None)
    assert entry.get() == "LOAD s2"
    ui._history_down(None)
    assert entry.get() == "LOAD s2"                         # clamp at newest

    # Typing a new prefix mid-navigation starts a new search
    entry.delete(0, 'end'); entry.insert(0, "POLY")
    ui._history_up(None)
    assert entry.get() == "POLY t 1,1 50,1 50,50"
    print("history recall ok")


if __name__ == '__main__':
    test_geometry()
    test_select_and_move()
    test_explicit_groups()
    test_group_not_drawn_twice()
    test_handles_match_preview()
    test_deform_and_keys()
    test_groups_and_zoom()
    test_typed_errors_logged_and_undo()
    test_hints()
    test_history_recall()
    print("ALL PASSED")
