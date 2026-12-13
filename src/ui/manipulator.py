"""
Interactive shape manipulation on the canvas display.

Mouse and keyboard gestures are turned into ordinary text commands
(MOVE, SCALE, RESIZE, ROTATE, REFLECT, DEFORM, DELETE, GROUP, UNGROUP)
and run through the UI exactly as if they were typed, so they appear in
the command log (not in up/down recall). While a drag is in progress the change is
previewed as a Tk outline; nothing changes until the mouse is released.

Groups are built explicitly and persist until ungrouped:
  shift+click adds a shape to the selection by grouping it
  (GROUP grp1 a b; adding to a selected group re-groups it under the
  same name; shift+clicking a member takes it out with EXTRACT).
  U ungroups the selected group; G groups a box-selected set.
A box-selected set that isn't grouped is "loose": it moves, nudges,
rotates and mirrors shape by shape and has no scale/rotate handles.

Mouse:
  click              select the topmost shape (groups select as a whole)
  shift+click        group a shape with the selection / take it out
  alt+click          select the next shape underneath
  drag shape         move the selection
  drag empty space   box-select shapes wholly inside the box
  corner handle      SCALE (shift: free RESIZE)
  side handle        RESIZE along one axis
  round handle       ROTATE (shift: 15 degree steps)
  D key              toggle DEFORM handles (principal-axis box)
"""
import copy
import tkinter as tk

from src.core.shape import Polygon, ShapeGroup
from src.composition.deform import deform_points
from src.ui import manip_geometry as geo

HIT_PX = 4            # click tolerance around outlines (screen px)
HANDLE_PX = 5         # half-size of a handle square (screen px)
ROT_OFFSET_PX = 28    # rotation handle distance above the box (screen px)
DRAG_START_PX = 3     # movement before a press becomes a drag (screen px)
NUDGE_DELAY_MS = 700  # quiet time before arrow-key nudges become one MOVE
ROTATE_STEP = 15.0    # R / shift+R rotation step (degrees)
GROUP_PREFIX = 'grp'  # names for groups made by shift+click / G

SEL_COLOR = '#1e88e5'
PREVIEW_COLOR = '#f4511e'
DEFORM_COLOR = '#8e24aa'
TAG = 'manip'

_CURSORS = {
    'move': 'fleur', 'rot': 'exchange',
    'nw': 'size_nw_se', 'se': 'size_nw_se', 'ne': 'size_ne_sw', 'sw': 'size_ne_sw',
    'n': 'sb_v_double_arrow', 's': 'sb_v_double_arrow',
    'e': 'sb_h_double_arrow', 'w': 'sb_h_double_arrow',
    'deform': 'tcross',
}


class CanvasManipulator:
    """Selection, handles and gesture-to-command translation."""

    def __init__(self, ui):
        self.ui = ui
        self.widget = ui.canvas_widget
        self.executor = ui.executor
        self.selection = []                     # top-level storage names
        self.group_cache = {}                   # selected group -> member names
        self.canvas_name = self.executor.active_canvas_name
        self.layer_name = self.executor.main_layers.active
        self.deform_mode = False
        self.drag = None
        self.nudge = None                       # {'dx', 'dy', 'after'}

        w = self.widget
        w.config(takefocus=1, highlightthickness=1)
        w.bind('<ButtonPress-1>', self._on_press)
        w.bind('<Shift-ButtonPress-1>', lambda e: self._on_press(e, shift=True))
        w.bind('<Alt-ButtonPress-1>', lambda e: self._on_press(e, alt=True))
        w.bind('<B1-Motion>', self._on_drag)
        w.bind('<ButtonRelease-1>', self._on_release)
        w.bind('<Motion>', self._on_hover)
        w.bind('<KeyPress>', self._on_key)
        # The keys only reach the canvas when it has focus - the hint says so
        w.bind('<FocusIn>', lambda e: self.update_hint())
        w.bind('<FocusOut>', lambda e: self.update_hint())

    # ------------------------------------------------------------------
    # Coordinates
    # ------------------------------------------------------------------

    @property
    def shapes(self):
        return self.executor.get_active_shapes()

    def _margin(self):
        """(x, y) offset of the canvas inside the displayed image - the
        pixel-ruler margin, or the padding made for viewport ticks"""
        return self.executor.active_canvas.display_offset()

    def _zoom(self):
        return self.ui.zoom_level

    def _to_canvas(self, event):
        z, (mx, my) = self._zoom(), self._margin()
        return (self.widget.canvasx(event.x) / z - mx,
                self.widget.canvasy(event.y) / z - my)

    def _to_widget(self, pt):
        z, (mx, my) = self._zoom(), self._margin()
        return (pt[0] + mx) * z, (pt[1] + my) * z

    def _screen_dist(self, event, pt):
        wx, wy = self._to_widget(pt)
        return max(abs(self.widget.canvasx(event.x) - wx),
                   abs(self.widget.canvasy(event.y) - wy))

    # ------------------------------------------------------------------
    # Selection state
    # ------------------------------------------------------------------

    def _validate(self):
        """Bring the selection in line with the registry after any command."""
        if self.executor.active_canvas_name != self.canvas_name:
            self.canvas_name = self.executor.active_canvas_name
            self.selection, self.group_cache = [], {}
        # A different MAIN layer, or one that can't be edited by mouse
        # (hidden or locked), drops the selection
        if self.executor.main_layers.active != self.layer_name:
            self.layer_name = self.executor.main_layers.active
            if self.canvas_name == 'MAIN':
                self.selection, self.group_cache = [], {}
        if not self._active_pickable():
            self.selection, self.group_cache = [], {}
        shapes = self.shapes
        valid = []
        for name in self.selection:
            # A selected group that vanished (UNGROUP typed, UNDO of its
            # GROUP) leaves its members selected
            found = [name] if name in shapes else \
                [m for m in self.group_cache.get(name, []) if m in shapes]
            for n in found:
                top = geo.top_level_name(shapes, n)
                if top not in valid:
                    valid.append(top)
        self.selection = valid
        self.group_cache = {n: [m.name for m in shapes[n].get_members()]
                            for n in valid if isinstance(shapes[n], ShapeGroup)}
        if self.deform_mode and not self._deform_target():
            self.deform_mode = False

    def _sel_shapes(self):
        shapes = self.shapes
        return [shapes[n] for n in self.selection if n in shapes]

    def _single(self):
        """The selected shape when exactly one is selected, else None."""
        if len(self.selection) == 1:
            return self.shapes.get(self.selection[0])
        return None

    def _selected_group(self):
        """The selected group's name when the selection is one group."""
        shape = self._single()
        return self.selection[0] if isinstance(shape, ShapeGroup) else None

    def _editable(self, group_name):
        """True if every member of the group is registered on its own, so
        UNGROUP / EXTRACT keep them (a LOADed group's members are not)."""
        shapes = self.shapes
        return all(shapes.get(m.name) is m for m in shapes[group_name].get_members())

    def _deform_target(self):
        shape = self._single()
        if isinstance(shape, Polygon) and len(shape.attrs['geometry']['points']) >= 3:
            return shape
        return None

    def select(self, names):
        """Set the selection (runs no commands)."""
        self.selection = list(names)
        self.deform_mode = False
        self.redraw()

    def _free_group_name(self):
        shapes = self.shapes
        i = 1
        while f"{GROUP_PREFIX}{i}" in shapes:
            i += 1
        return f"{GROUP_PREFIX}{i}"

    def _make_group(self, names):
        """Run GROUP on names and select the new group."""
        name = self._free_group_name()
        self.selection = [name]
        self.ui.run_generated([f"GROUP {name} " + ' '.join(names)])

    def _shift_click(self, top):
        """shift+click on top-level shape (or open-group member) `top`."""
        group = self._selected_group()
        if group:
            if not self._editable(group):
                self._status(f"'{group}' was loaded as one piece - its members "
                             "can't be added or taken out")
                return
            members = list(self.group_cache.get(group, []))
            if top in members:
                rest = [m for m in members if m != top]
                # EXTRACT dissolves the group when one member would remain
                self.selection = [group] if len(rest) >= 2 else rest
                self.ui.run_generated([f"EXTRACT {top} FROM {group}"])
            else:
                self.selection = [group]
                self.ui.run_generated([f"UNGROUP {group}",
                                       f"GROUP {group} " + ' '.join(members + [top])])
            return
        if top in self.selection:
            self.select([n for n in self.selection if n != top])
            return
        names = self.selection + [top]
        if len(names) >= 2:
            self._make_group(names)
        else:
            self.select(names)

    def _run_each(self, make):
        """Run make(name) for every selected shape, as one undo step."""
        self.ui.run_generated([make(n) for n in self.selection])

    def _delete_cmds(self, name):
        """Commands that remove a shape - a group goes with its members."""
        shape = self.shapes[name]
        if not isinstance(shape, ShapeGroup):
            return [f"DELETE {name}"]
        if not self._editable(name):
            return [f"DELETE {name} CONFIRM"]
        cmds = [f"UNGROUP {name}"]
        for m in shape.get_members():
            cmds += self._delete_cmds(m.name)
        return cmds

    # ------------------------------------------------------------------
    # Handles
    # ------------------------------------------------------------------

    def _handles(self):
        """[(kind, canvas_point, info)] for a single selected shape or
        group. A loose multi-selection has none - group it (G) first."""
        if len(self.selection) != 1:
            return []
        if self.deform_mode:
            shape = self._deform_target()
            return self._deform_handles(shape) if shape else []
        box = geo.bbox(self._sel_shapes())
        if box is None:
            return []
        x0, y0, x1, y1 = box
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        rot_y = y0 - ROT_OFFSET_PX / self._zoom()
        return [
            ('nw', (x0, y0), None), ('n', (xm, y0), None), ('ne', (x1, y0), None),
            ('e', (x1, ym), None), ('se', (x1, y1), None), ('s', (xm, y1), None),
            ('sw', (x0, y1), None), ('w', (x0, ym), None),
            ('rot', (xm, rot_y), None),
        ]

    def _deform_handles(self, shape):
        frame = geo.principal_frame(shape.attrs['geometry']['points'])
        amin, amax, bmin, bmax = frame[3]
        handles = []
        for a, b, use in (
                (amax, 0, (True, False)), (amin, 0, (True, False)),
                (0, bmax, (False, True)), (0, bmin, (False, True)),
                (amax, bmax, (True, True)), (amax, bmin, (True, True)),
                (amin, bmax, (True, True)), (amin, bmin, (True, True))):
            handles.append(('deform', geo.frame_point(frame, a, b),
                            {'frame': frame, 'use': use}))
        return handles

    def _handle_at(self, event):
        for kind, pt, info in self._handles():
            if self._screen_dist(event, pt) <= HANDLE_PX + 2:
                return kind, pt, info
        return None

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def redraw(self):
        """Redraw the overlay for the current selection (no preview)."""
        self._validate()
        self.update_hint()
        self.widget.delete(TAG)
        if self.nudge:
            self._draw_moved(self.nudge['dx'], self.nudge['dy'])
            return
        for shape in self._sel_shapes():
            self._draw_rings(geo.shape_rings(shape), SEL_COLOR)
        if not self.selection:
            return
        if self.deform_mode:
            self._draw_deform_box(self._single())
        else:
            box = geo.bbox(self._sel_shapes())
            if box:
                self._draw_box(box)
        for kind, pt, _info in self._handles():
            self._draw_handle(kind, pt)

    def _draw_rings(self, rings, color, dash=None, dx=0, dy=0):
        for points, closed in rings:
            coords = []
            for x, y in points:
                coords.extend(self._to_widget((x + dx, y + dy)))
            if len(coords) < 4:
                continue
            if closed and len(coords) >= 6:
                self.widget.create_polygon(coords, outline=color, fill='', width=1,
                                           dash=dash, tags=TAG)
            else:
                self.widget.create_line(coords, fill=color, width=1, dash=dash, tags=TAG)

    def _draw_box(self, box, dx=0, dy=0):
        x0, y0 = self._to_widget((box[0] + dx, box[1] + dy))
        x1, y1 = self._to_widget((box[2] + dx, box[3] + dy))
        self.widget.create_rectangle(x0, y0, x1, y1, outline=SEL_COLOR,
                                     dash=(4, 3), tags=TAG)

    def _draw_deform_box(self, shape):
        frame = geo.principal_frame(shape.attrs['geometry']['points'])
        amin, amax, bmin, bmax = frame[3]
        corners = [geo.frame_point(frame, a, b)
                   for a, b in ((amin, bmin), (amax, bmin), (amax, bmax), (amin, bmax))]
        coords = [v for p in corners for v in self._to_widget(p)]
        self.widget.create_polygon(coords, outline=DEFORM_COLOR, fill='',
                                   dash=(4, 3), tags=TAG)
        for a0, b0, a1, b1 in ((amin, 0, amax, 0), (0, bmin, 0, bmax)):
            p0 = self._to_widget(geo.frame_point(frame, a0, b0))
            p1 = self._to_widget(geo.frame_point(frame, a1, b1))
            self.widget.create_line(*p0, *p1, fill=DEFORM_COLOR, dash=(2, 3), tags=TAG)

    def _draw_handle(self, kind, pt):
        x, y = self._to_widget(pt)
        h = HANDLE_PX
        if kind == 'rot':
            box = geo.bbox(self._sel_shapes())
            top = self._to_widget(((box[0] + box[2]) / 2, box[1]))
            self.widget.create_line(*top, x, y, fill=SEL_COLOR, tags=TAG)
            self.widget.create_oval(x - h, y - h, x + h, y + h, outline=SEL_COLOR,
                                    fill='white', tags=TAG)
        else:
            color = DEFORM_COLOR if kind == 'deform' else SEL_COLOR
            self.widget.create_rectangle(x - h, y - h, x + h, y + h, outline=color,
                                         fill='white', tags=TAG)

    def _draw_moved(self, dx, dy):
        sel = self._sel_shapes()
        for shape in sel:
            self._draw_rings(geo.shape_rings(shape), PREVIEW_COLOR,
                             dash=(5, 3), dx=dx, dy=dy)
        box = geo.bbox(sel)
        if box:
            self._draw_box(box, dx, dy)

    def _draw_preview(self, shape):
        self.widget.delete(TAG)
        self._draw_rings(geo.shape_rings(shape), PREVIEW_COLOR, dash=(5, 3))

    # ------------------------------------------------------------------
    # Mouse
    # ------------------------------------------------------------------

    def _active_pickable(self):
        """False when the active layer is MAIN's and hidden or locked."""
        if self.executor.active_canvas_name != 'MAIN':
            return True
        layer = self.executor.main_layers.active_layer
        return layer.visible and not layer.locked

    def _pick(self, event, open_group=None):
        """Shapes under the pointer in the active layer, topmost first."""
        if not self._active_pickable():
            return []
        return geo.pick(self.shapes, self._to_canvas(event), HIT_PX / self._zoom(),
                        open_group=open_group)

    def _pick_all(self, event):
        """(layer, name) under the pointer, topmost first. On MAIN this
        looks through every visible, unlocked layer (layer None on WIP)."""
        if self.executor.active_canvas_name != 'MAIN':
            return [(None, n) for n in self._pick(event)]
        pt, tol = self._to_canvas(event), HIT_PX / self._zoom()
        hits = []
        for layer in reversed(self.executor.main_layers.layers):
            if layer.visible and not layer.locked:
                hits += [(layer.name, n) for n in geo.pick(layer.shapes, pt, tol)]
        return hits

    def _selected_under(self, hits):
        """The first selected shape among (layer, name) hits, or None."""
        key = self._layer_key()
        for layer, name in hits:
            if layer == key and name in self.selection:
                return name
        return None

    def _layer_key(self):
        """The active layer's name as _pick_all reports it (None on WIP)."""
        if self.executor.active_canvas_name != 'MAIN':
            return None
        return self.executor.main_layers.active

    def _enter_layer(self, layer):
        """Make a MAIN layer active (as a LAYER USE command) before a
        gesture works on one of its shapes."""
        if layer is None or layer == self.executor.main_layers.active:
            return
        self.selection, self.group_cache = [], {}
        self.ui.run_generated([f"LAYER USE {layer}"])
        self.layer_name = self.executor.main_layers.active

    def _on_press(self, event, shift=False, alt=False):
        self.widget.focus_set()
        self.flush_nudge()
        self._validate()
        pt = self._to_canvas(event)
        self.drag = None
        start = {'start': pt, 'event': (event.x, event.y)}

        if not alt:
            handle = self._handle_at(event)
            if handle:
                self._start_handle_drag(handle, pt)
                return

        if alt:
            hits = self._pick_all(event)
            if hits:
                current = ((self._layer_key(), self.selection[0])
                           if len(self.selection) == 1 else None)
                idx = (hits.index(current) + 1) % len(hits) if current in hits else 0
                layer, name = hits[idx]
                self._enter_layer(layer)
                self.select([name])
                self.drag = dict(start, kind='move')
            return

        if shift:
            # Group a shape with the selection, or take it out; a selected
            # group is opened up so its members can be picked individually
            hits = self._pick(event, open_group=self._selected_group())
            if hits:
                self._shift_click(hits[0])
            else:
                self.drag = dict(start, kind='band', add=True)
            return

        hits = self._pick_all(event)
        if not hits:
            self.select([])
            self.drag = dict(start, kind='band', add=False)
            return
        # A selected shape under the pointer wins over whatever lies on top
        # of it, so a shape reached with alt+click can then be dragged
        under = self._selected_under(hits)
        if under:
            top = under
        else:
            layer, top = hits[0]
            self._enter_layer(layer)
        if top not in self.selection:
            self.select([top])
        self.drag = dict(start, kind='move', clicked=top)

    def _start_handle_drag(self, handle, pt):
        kind, _hpt, info = handle
        name = self.selection[0]
        self.drag = {'kind': kind, 'start': pt, 'active': True, 'name': name,
                     'center': self.shapes[name].get_centroid(), 'info': info}

    def _on_drag(self, event):
        d = self.drag
        if d is None:
            return
        if not d.get('active'):
            ex, ey = d['event']
            if max(abs(event.x - ex), abs(event.y - ey)) < DRAG_START_PX:
                return
            d['active'] = True
        cur = self._to_canvas(event)
        shift = bool(event.state & 0x0001)
        kind = d['kind']

        if kind == 'band':
            self._preview_band(d, cur)
            return
        if kind == 'move':
            dx = round(cur[0] - d['start'][0])
            dy = round(cur[1] - d['start'][1])
            d['make'] = (lambda name: geo.move_cmd(name, dx, dy)) if (dx or dy) else None
            self.widget.delete(TAG)
            self._draw_moved(dx, dy)
        else:
            preview, d['make'] = self._transform_preview(d, cur, shift)
            self._draw_preview(preview)
        self._show_pending(d.get('make'))

    def _show_pending(self, make):
        """Status bar: the command(s) a release would run."""
        if make is None:
            self._status('no change')
            return
        self._status(' ; '.join(make(n) for n in self.selection))

    def _transform_preview(self, d, cur, shift):
        """(preview shape, command maker or None) for a handle drag.
        The maker takes the target name and returns the command text."""
        kind, center, start = d['kind'], d['center'], d['start']
        shape = copy.deepcopy(self.shapes[d['name']])

        if kind == 'rot':
            angle = geo.rotation_angle(center, start, cur, snap=ROTATE_STEP if shift else None)
            angle = float(geo.fmt(angle, 1))     # preview what the command will do
            shape.rotate(angle)
            return shape, ((lambda n: geo.rotate_cmd(n, angle)) if abs(angle) >= 0.05 else None)

        if kind == 'deform':
            use_a, use_b = d['info']['use']
            fa, fb = geo.deform_factors(d['info']['frame'], start, cur, use_a, use_b)
            fa, fb = float(geo.fmt(fa)), float(geo.fmt(fb))
            if fa == 1.0 and fb == 1.0:
                return shape, None
            pts, holes = deform_points(shape.attrs['geometry']['points'], axis='major',
                                       along=fa, across=fb, holes=shape.get_holes())
            shape.attrs['geometry']['points'] = pts
            shape._set_holes(holes)
            return shape, (lambda n: geo.deform_cmd(n, fa, fb))

        if kind in ('n', 's', 'e', 'w') or shift:
            fx, fy = geo.resize_factors(center, start, cur,
                                        use_x=kind not in ('n', 's'),
                                        use_y=kind not in ('e', 'w'))
            fx, fy = float(geo.fmt(fx)), float(geo.fmt(fy))
            if fx == 1.0 and fy == 1.0:
                return shape, None
            shape.resize(fx, fy)
            return shape, (lambda n: geo.resize_cmd(n, fx, fy))

        f = float(geo.fmt(geo.scale_factor(center, start, cur)))
        if f == 1.0:
            return shape, None
        shape.scale(f)
        return shape, (lambda n: geo.scale_cmd(n, f))

    def _preview_band(self, d, cur):
        x0, y0 = d['start']
        rect = (min(x0, cur[0]), min(y0, cur[1]), max(x0, cur[0]), max(y0, cur[1]))
        d['rect'] = rect
        self.redraw()
        p0, p1 = self._to_widget(rect[:2]), self._to_widget(rect[2:])
        self.widget.create_rectangle(*p0, *p1, outline=SEL_COLOR, dash=(2, 2), tags=TAG)

    def _on_release(self, event):
        d, self.drag = self.drag, None
        if d is None:
            return
        if not d.get('active'):
            # Plain click on a shape that was part of a multi-selection
            if d.get('clicked') and len(self.selection) > 1:
                self.select([d['clicked']])
            return
        if d['kind'] == 'band':
            found = (geo.names_in_rect(self.shapes, d.get('rect', (0, 0, 0, 0)))
                     if self._active_pickable() else [])
            names = list(self.selection) if d['add'] else []
            names += [n for n in found if n not in names]
            self.select(names)
            self._status(f"Selected {len(names)} shape(s)" +
                         (" - press G to group them" if len(names) > 1 else ""))
            return
        make = d.get('make')
        if make:
            self._run_each(make)
        else:
            self.redraw()

    def _on_hover(self, event):
        if self.drag is not None:
            return
        handle = self._handle_at(event) if self.selection else None
        if handle:
            cursor = _CURSORS.get(handle[0], '')
        else:
            hits = self._pick_all(event)
            on_selected = self._selected_under(hits) is not None
            cursor = 'fleur' if on_selected else ('hand2' if hits else '')
        if self.widget.cget('cursor') != cursor:
            self.widget.config(cursor=cursor)

    # ------------------------------------------------------------------
    # Keyboard
    # ------------------------------------------------------------------

    def _on_key(self, event):
        key = event.keysym
        shift = bool(event.state & 0x0001)
        ctrl = bool(event.state & 0x0004)

        if ctrl:
            if key in ('a', 'A'):
                shapes = self.shapes if self._active_pickable() else {}
                self.select([n for n in shapes if geo.top_level_name(shapes, n) == n])
                return 'break'
            return None                          # Ctrl+Z / Ctrl+Y handled by the UI

        arrows = {'Left': (-1, 0), 'Right': (1, 0), 'Up': (0, -1), 'Down': (0, 1)}
        if key in arrows:
            if self.selection:
                step = 10 if shift else 1
                self._nudge(arrows[key][0] * step, arrows[key][1] * step)
            return 'break'

        if key == 'Escape':
            if self.selection or self.nudge:
                self.flush_nudge()
                self.select([])
                return 'break'
            return None                          # fall through to fullscreen toggle

        if self.selection and key in ('Delete', 'BackSpace', 'h', 'H', 'v', 'V',
                                      'r', 'R', 'd', 'D', 'g', 'G', 'u', 'U'):
            self.flush_nudge()
            self._key_command(key)
            return 'break'

        # Anything else typed on the canvas goes to the command prompt
        if event.char and event.char.isprintable() or key == 'Return':
            entry = self.ui.command_input
            entry.focus_set()
            if key != 'Return':
                entry.insert(tk.END, event.char)
            return 'break'
        return None

    def _key_command(self, key):
        shapes = self.shapes
        if key in ('d', 'D'):
            if self._deform_target() is None:
                self._status("DEFORM handles need a single polygon selected")
                return
            self.deform_mode = not self.deform_mode
            self.redraw()
            self._status("DEFORM handles on - drag a purple handle (D to leave)"
                         if self.deform_mode else "DEFORM handles off")
            return
        if key in ('g', 'G'):
            if len(self.selection) < 2:
                self._status("G groups two or more selected shapes (box-select them)")
                return
            self._make_group(self.selection)
            return
        if key in ('u', 'U'):
            group = self._selected_group()
            if group is None:
                self._status("U ungroups a selected group")
                return
            if not self._editable(group):
                self._status(f"'{group}' was loaded as one piece - UNGROUP would lose its members")
                return
            self.selection = list(self.group_cache.get(group, []))
            self.ui.run_generated([f"UNGROUP {group}"])
            return
        if key in ('Delete', 'BackSpace'):
            cmds = [c for n in self.selection for c in self._delete_cmds(n)]
            self.selection = []
            self.ui.run_generated(cmds)
            return
        if key in ('r', 'R'):
            angle = -ROTATE_STEP if key == 'R' else ROTATE_STEP
            self._run_each(lambda n: geo.rotate_cmd(n, angle))
            return
        # H mirrors left/right (across a vertical line), V mirrors top/bottom.
        # REFLECT works per polygon, so each one flips about its own centre.
        axis = 'vertical' if key in ('h', 'H') else 'horizontal'
        polys = [leaf.name for s in self._sel_shapes() for leaf in geo.leaf_shapes(s)
                 if isinstance(leaf, Polygon) and shapes.get(leaf.name) is leaf]
        if not polys:
            self._status("Mirroring works on polygons only")
            return
        self.ui.run_generated([geo.reflect_cmd(n, axis) for n in polys])

    def _nudge(self, dx, dy):
        if self.nudge is None:
            self.nudge = {'dx': 0, 'dy': 0, 'after': None}
        n = self.nudge
        n['dx'] += dx
        n['dy'] += dy
        if n['after']:
            self.widget.after_cancel(n['after'])
        n['after'] = self.widget.after(NUDGE_DELAY_MS, self.flush_nudge)
        self.redraw()
        self._status(f"Nudge {n['dx']},{n['dy']} (applies after a pause)")

    def flush_nudge(self):
        """Turn pending arrow-key nudges into a MOVE now."""
        n, self.nudge = self.nudge, None
        if n is None:
            return
        if n['after']:
            try:
                self.widget.after_cancel(n['after'])
            except Exception:
                pass
        if (n['dx'] or n['dy']) and self.selection:
            dx, dy = n['dx'], n['dy']
            self._run_each(lambda name: geo.move_cmd(name, dx, dy))
        else:
            self.redraw()

    def _status(self, text):
        self.ui.status_label.config(text=text)

    # ------------------------------------------------------------------
    # Hints
    # ------------------------------------------------------------------

    def _has_focus(self):
        try:
            return self.widget.focus_get() is self.widget
        except Exception:                       # focus in a popup / no focus
            return False

    def hint(self, focused=None):
        """What can be done with the current selection, for the status bar."""
        if focused is None:
            focused = self._has_focus()
        shapes = self.shapes
        sel = [n for n in self.selection if n in shapes]
        if not sel:
            return "Click a shape to select · drag empty space to box-select · Keys = key list"

        if len(sel) > 1:
            text = (f"{len(sel)} shapes, not grouped — G to group (needed for "
                    "scale/rotate) · R rotate each · H/V mirror each · Del")
        elif self.deform_mode:
            text = (f"DEFORM {sel[0]} — drag a purple handle: ends stretch one "
                    "axis, corners both · D to leave")
        else:
            name = sel[0]
            shape = shapes[name]
            if isinstance(shape, ShapeGroup):
                count = len(shape.get_members())
                parts = [f"{name} ({count} shapes) — handles: scale/rotate",
                         "R rotate", "H/V mirror"]
                if self._editable(name):
                    parts += ["shift+click: add/remove", "U ungroup"]
                else:
                    parts += ["loaded as one piece"]
                parts += ["Del"]
            elif isinstance(shape, Polygon):
                parts = [f"{name} — handles: scale/rotate", "R rotate",
                         "H/V mirror", "D deform", "Del", "shift+click: group"]
            else:
                parts = [f"{name} — handles: scale/rotate", "R rotate",
                         "Del", "shift+click: group"]
            text = ' · '.join(parts)
        if not focused:
            text += " · (click canvas for keys)"
        return text

    def update_hint(self):
        label = getattr(self.ui, 'hint_label', None)
        if label is not None:
            label.config(text=self.hint())
