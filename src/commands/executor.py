"""
Command executor for Shape Studio - Phase 5
Adds RUN and BATCH commands for script execution and dataset generation
Plus PROC system for procedural generation
"""
import os
import re
import json
import copy
import random
from pathlib import Path
from datetime import datetime
from src.core.layers import LayerStack, Layer, check_layer_name, parse_gray
from src.core import lineage
from src.core.shape import Line, Polygon, ShapeGroup
from src.commands.parser import CommandParser
from src.core.procedural import ProceduralGenerators
from src.core.templates import TemplateLibrary, TemplateExecutor
from src.core import run_log
from src.config import config
from src.core.enhancement import EnhancementRegistry
from src.commands.help_data import HELP as HELP_DATA

class CommandExecutor:
    """Execute commands on WIP or Main canvas"""
    
    def __init__(self, wip_canvas, main_canvas):
        self.wip_canvas = wip_canvas
        self.main_canvas = main_canvas
        self.active_canvas = wip_canvas  # Start with WIP active
        self.active_canvas_name = 'WIP'
        
        self.parser = CommandParser()
        self.procedural_gen = ProceduralGenerators() 
        self.template_library = TemplateLibrary(project_root='.')
        self.template_executor = TemplateExecutor(self.template_library, self)
        self.enhancement_registry = EnhancementRegistry()
        
        # Separate shape registries for each canvas. MAIN's registry is
        # split into layers; main_shapes is the active layer's registry.
        self.wip_shapes = {}
        self.main_layers = LayerStack()
        self.main_canvas.layer_provider = lambda: self.main_layers
        
        # Global stash for temporary storage
        self.stash = {}
        # Batch index - set during batch execution so STORE can coincide with PNG name
        self._batch_index = None
        # How many execute() calls are running (nested by RUN/BATCH)
        self._exec_depth = 0
        # Last storage name assigned by _execute_proc (may differ from requested
        # name after collision resolution); read by template executor to patch params
        self._last_storage_name = None
        # WORKWITH context: storage name of the implicitly targeted shape, or None
        self.workwith = None
        # REPLAY mode state — None when inactive
        self.replay_state = None
        # runs.jsonl written by the last BATCH; default log for LOG and NOTE
        self._last_run_log = None

        # Persistence directories
        self.project_store_dir = Path(config.paths.shapes)
        self.global_store_dir = Path(config.paths.global_library).expanduser()
        self.projects_dir = Path(config.paths.projects)
        self.scripts_dir = Path(config.paths.scripts)
        self.interface_dir = Path(config.paths.interface)
        
        # Create directories
        os.makedirs(config.paths.output, exist_ok=True)
        os.makedirs(self.project_store_dir, exist_ok=True)
        os.makedirs(self.global_store_dir, exist_ok=True)
        os.makedirs(self.projects_dir, exist_ok=True)
        os.makedirs(self.scripts_dir, exist_ok=True)
        os.makedirs(self.interface_dir, exist_ok=True)
        
        
    @property
    def main_shapes(self):
        """Registry of MAIN's active layer"""
        return self.main_layers.active_layer.shapes

    def get_active_shapes(self):
        """Get the shapes dictionary for the active canvas"""
        if self.active_canvas_name == 'WIP':
            return self.wip_shapes
        else:
            return self.main_shapes
            
    def _sync_active_canvas(self):
        """Sync active canvas's shape list with executor's registry"""
        if self.active_canvas_name == 'WIP':
            self.wip_canvas.sync_shapes(self.wip_shapes)
        else:
            self.main_canvas.sync_shapes(self.main_shapes)
            
    def execute(self, command_text):
        """Execute a command string"""
        # Parse the command
        cmd_dict = self.parser.parse(command_text)
        command = cmd_dict['command']

        # Route to handler
        handlers = {
            'LINE': self._execute_line,
            'POLY': self._execute_poly,
            'MOVE': self._execute_move,
            'ROTATE': self._execute_rotate,
            'SCALE': self._execute_scale,
            'RESIZE': self._execute_resize,
            'GROUP': self._execute_group,
            'UNGROUP': self._execute_ungroup,
            'EXTRACT': self._execute_extract,
            'DELETE': self._execute_delete,
            'SWITCH': self._execute_switch,
            'PROMOTE': self._execute_promote,
            'UNPROMOTE': self._execute_unpromote,
            'STASH': self._execute_stash,
            'UNSTASH': self._execute_unstash,
            'STORE': self._execute_store,
            'LOAD': self._execute_load,
            'SAVE_PROJECT': self._execute_save_project,
            'LOAD_PROJECT': self._execute_load_project,
            'CLEAR': self._execute_clear,
            'LIST': self._execute_list,
            'INFO': self._execute_info,
            'SAVE': self._execute_save,
            'RUN': self._execute_run,
            'BATCH': self._execute_batch_layered,
            'PROC': self._execute_proc,
            'LIST_PRESET': self._execute_list_preset,
            'INFO_PROC': self._execute_info_proc,
            'ANIMATE': self._execute_animate,
            'COLOR': self._execute_color,
            'WIDTH': self._execute_width,
            'FILL': self._execute_fill,
            'ALPHA': self._execute_alpha,
            'ZORDER': self._execute_zorder,
            'EXIT': self._execute_exit,
            'VALIDATE': self._execute_validate,
            'RESET_ZORDER': self._execute_reset_zorder,
            'ENHANCE': self._execute_enhance,
            'RENAME': self._execute_rename,
            'WORKWITH': self._execute_workwith,
            'VIEWPORT': self._execute_viewport,
            'GRID': self._execute_grid,
            'TICKS': self._execute_ticks,
            'MARKERS': self._execute_markers,
            'CONFIG': self._execute_config,
            'DEFORM': self._execute_deform,
            'COMPOSE': self._execute_compose,
            'REFLECT': self._execute_reflect,
            'REPLAY': self._execute_replay,
            'REGEN':  self._execute_regen,
            'HIGH':   self._execute_high,
            'IMPORT': self._execute_import,
            'HOLLOW': self._execute_hollow,
            'UNHOLLOW': self._execute_unhollow,
            'FUSE': self._execute_fuse,
            'LAYER': self._execute_layer,
            'RIGID': self._execute_rigid,
            'LOG': self._execute_log,
            'NOTE': self._execute_note,
            'HELP': self._execute_help,
        }

        if command in handlers:
            # Depth > 0 means the command came from RUN/BATCH/a template,
            # not straight from the user
            self._exec_depth += 1
            try:
                return self._run_handler(handlers[command], cmd_dict, command_text)
            finally:
                self._exec_depth -= 1
        else:
            raise ValueError(f"Unknown command: {command}")

    # ------------------------------------------------------------------
    # Layers: layer:name references and locked layers
    # ------------------------------------------------------------------

    # Parsed-command keys that hold shape names (where layer:name is allowed)
    _SHAPE_KEYS = ('name', 'members', 'group', 'old_name', 'new_name',
                   'as_name', 'shape', 'base_name')
    _SHAPE_KEYS_BY_COMMAND = {
        'PROMOTE': ('new_name',),       # name is a WIP shape
        'UNPROMOTE': ('name',),         # new_name is a WIP name
        'LOAD': ('as_name',),           # name is a stored shape path
        'REGEN': ('as_name',),
    }
    # Commands whose arguments are not shape names
    _NO_SHAPE_NAMES = {
        'LAYER', 'HELP', 'CONFIG', 'LOG', 'NOTE', 'RUN', 'BATCH', 'SAVE',
        'SAVE_PROJECT', 'LOAD_PROJECT', 'LIST', 'VIEWPORT', 'GRID', 'TICKS',
        'MARKERS', 'SWITCH', 'EXIT', 'VALIDATE', 'LIST_PRESET', 'INFO_PROC',
        'REPLAY', 'HIGH', 'IMPORT', 'CLEAR', 'RESET_ZORDER', 'COMPOSE',
    }
    # Commands that may run while MAIN's active layer is locked: they don't
    # change its shapes, or they check the lock themselves
    _LOCK_SAFE = {
        'LAYER', 'HELP', 'CONFIG', 'LOG', 'NOTE', 'RUN', 'SAVE', 'SAVE_PROJECT',
        'LOAD_PROJECT', 'LIST', 'VIEWPORT', 'GRID', 'TICKS', 'MARKERS', 'SWITCH',
        'EXIT', 'VALIDATE', 'LIST_PRESET', 'INFO_PROC', 'INFO', 'STORE',
        'WORKWITH', 'ANIMATE', 'CLEAR', 'BATCH', 'PROMOTE', 'UNPROMOTE',
    }

    def _run_handler(self, handler, cmd_dict, command_text):
        """Run a command handler with MAIN's layers taken into account.

        A layer:name argument runs the whole command in that layer (the
        active layer is switched for the command and switched back after;
        WORKWITH keeps the switch). On MAIN, a command that would change a
        locked layer's shapes is refused.
        """
        command = cmd_dict['command']
        layer = self._qualify_names(cmd_dict)
        stack = self.main_layers
        saved = stack.active
        if layer is not None:
            stack.active = layer
        try:
            if (self.active_canvas_name == 'MAIN' and command not in self._LOCK_SAFE
                    and stack.active_layer.locked):
                raise ValueError(self._locked_msg(command, stack.active))
            return handler(cmd_dict, command_text)
        finally:
            if layer is not None and command != 'WORKWITH' and stack.find(saved):
                stack.active = saved

    @staticmethod
    def _locked_msg(command, layer_name):
        return (f"{command}: layer '{layer_name}' is locked "
                f"(LAYER UNLOCK {layer_name} to change it)")

    def _split_layer_name(self, value):
        """'layer:name' -> ('layer', 'name'); a name without ':' -> (None, name).
        ':' is reserved for this, so anything else with ':' is an error."""
        if ':' not in value:
            return None, value
        prefix, _, bare = value.partition(':')
        if not bare or ':' in bare or self.main_layers.find(prefix) is None:
            raise ValueError(
                f"'{value}': ':' is only allowed as <layer>:<name>, with an existing "
                f"MAIN layer (layers: {', '.join(self.main_layers.names())})"
            )
        return prefix, bare

    def _qualify_names(self, cmd_dict):
        """Strip layer: prefixes from a command's shape names (in place).
        Returns the one layer they named, or None."""
        command = cmd_dict['command']
        if command in self._NO_SHAPE_NAMES:
            return None
        found = set()

        def strip(value):
            if not isinstance(value, str):
                return value
            layer, bare = self._split_layer_name(value)
            if layer is not None:
                found.add(layer)
            return bare

        for key in self._SHAPE_KEYS_BY_COMMAND.get(command, self._SHAPE_KEYS):
            if key not in cmd_dict:
                continue
            value = cmd_dict[key]
            if isinstance(value, list):
                cmd_dict[key] = [strip(v) for v in value]
            else:
                cmd_dict[key] = strip(value)

        if not found:
            return None
        if len(found) > 1:
            raise ValueError(
                f"{command}: one command can only use shapes from one layer "
                f"(got {', '.join(sorted(found))})"
            )
        if self.active_canvas_name != 'MAIN' and command not in ('PROMOTE', 'UNPROMOTE'):
            raise ValueError(f"{command}: layer:name refers to a MAIN layer - SWITCH MAIN first")
        return found.pop()

    def _execute_batch_layered(self, cmd_dict, command_text):
        """BATCH onto MAIN works in the active layer only: each image shows
        just that layer, and a locked active layer is refused."""
        if cmd_dict.get('target_canvas') != 'MAIN':
            return self._execute_batch(cmd_dict, command_text)
        layer = self.main_layers.active_layer
        if layer.locked:
            raise ValueError(self._locked_msg('BATCH', layer.name))
        self.main_canvas.solo_layer = layer.name
        try:
            return self._execute_batch(cmd_dict, command_text)
        finally:
            self.main_canvas.solo_layer = None
            self.main_canvas.sync_shapes(None)

    # ------------------------------------------------------------------
    # LAYER
    # ------------------------------------------------------------------

    def _execute_layer(self, cmd_dict, command_text):
        """Execute LAYER command - manage MAIN canvas layers"""
        stack = self.main_layers
        action = cmd_dict['action']

        if action == 'LIST':
            return self._layer_list()

        before_active = stack.active
        result = getattr(self, f'_layer_{action.lower()}')(stack, cmd_dict)

        # A different active layer means WORKWITH's shape name no longer
        # points where it did
        if stack.active != before_active or (
                self.workwith and self.active_canvas_name == 'MAIN'
                and self.workwith not in self.main_shapes):
            if self.active_canvas_name == 'MAIN':
                self.workwith = None
        self.main_canvas.sync_shapes(None)
        return result

    def _layer_list(self):
        stack = self.main_layers
        width = max(len(n) for n in stack.names())
        index = lineage.build_index(stack)
        lines = ["MAIN layers (top first, > = active, * = stale):"]
        for layer in reversed(stack.layers):
            mark = '>' if layer.name == stack.active else ' '
            count = sum(1 for s in layer.shapes.values()
                        if not s.attrs['relationships']['group'])
            stale = lineage.describe(lineage.layer_problems(layer, index))
            star = '*' if stale else ' '
            lines.append(f"  {mark} {layer.name:<{width}}{star} {count:>3} shape(s)  "
                         f"[{layer.flags()}]" + (f"  stale: {stale}" if stale else ""))
        return "\n".join(lines)

    def layer_is_stale(self, name):
        """True if a MAIN layer has shapes whose sources changed or went."""
        stack = self.main_layers
        problems = lineage.layer_problems(stack.get(name), lineage.build_index(stack))
        return bool(problems['changed'] or problems['deleted'])

    def _layer_accept(self, stack, cmd_dict):
        layer = stack.get(cmd_dict['name'])
        index = lineage.build_index(stack)
        before = lineage.describe(lineage.layer_problems(layer, index))
        if not before:
            return f"Layer '{layer.name}' is not stale - nothing to accept"
        lineage.accept(layer, index)
        return f"Layer '{layer.name}' accepted as current (was stale: {before})"

    def _layer_new(self, stack, cmd_dict):
        name = cmd_dict['name']
        if cmd_dict['where'] is None:
            pos = stack.index(stack.active) + 1
        else:
            ref = stack.index(cmd_dict['ref'])
            pos = ref + 1 if cmd_dict['where'] == 'ABOVE' else ref
        stack.add(Layer(name), pos)
        stack.active = name
        return f"Layer '{name}' created and active"

    def _layer_copy(self, stack, cmd_dict):
        src = stack.get(cmd_dict['name'])
        new = Layer(cmd_dict['new_name'])
        # One deepcopy of the whole registry keeps group/member links intact
        memo = {}
        new.shapes = copy.deepcopy(src.shapes, memo)
        # Each copy gets its own id and, for polygons and lines, a record
        # of the shape it came from (stale tracking; groups go by members)
        done = set()
        for top in src.shapes.values():
            for original in lineage.walk(top):
                if id(original) in done:
                    continue
                done.add(id(original))
                twin = memo[id(original)]
                twin.attrs['uid'] = lineage.new_uid()
                if isinstance(twin, ShapeGroup):
                    twin.attrs.pop('sources', None)
                else:
                    twin.attrs['sources'] = [lineage.source_record(original, src.name)]
        for shape in new.shapes.values():
            shape.add_history('LAYER', f"LAYER COPY {src.name} {new.name}")
        new.style, new.gray = src.style, src.gray
        stack.add(new, stack.index(src.name) + 1)
        stack.active = new.name
        count = sum(1 for sh in new.shapes.values()
                    if not sh.attrs['relationships']['group'])
        return (f"Layer '{src.name}' copied to '{new.name}' "
                f"({count} shape(s)); '{new.name}' is active")

    def _layer_use(self, stack, cmd_dict):
        layer = stack.get(cmd_dict['name'])
        stack.active = layer.name
        notes = [n for n, on in (('hidden', not layer.visible),
                                 ('locked', layer.locked),
                                 ('stale - see LAYER LIST', self.layer_is_stale(layer.name)))
                 if on]
        return f"Active layer: {layer.name}" + (f" ({', '.join(notes)})" if notes else "")

    def _layer_show(self, stack, cmd_dict):
        stack.get(cmd_dict['name']).visible = True
        return f"Layer '{cmd_dict['name']}' shown"

    def _layer_hide(self, stack, cmd_dict):
        stack.get(cmd_dict['name']).visible = False
        return f"Layer '{cmd_dict['name']}' hidden"

    def _layer_lock(self, stack, cmd_dict):
        stack.get(cmd_dict['name']).locked = True
        return f"Layer '{cmd_dict['name']}' locked"

    def _layer_unlock(self, stack, cmd_dict):
        stack.get(cmd_dict['name']).locked = False
        return f"Layer '{cmd_dict['name']}' unlocked"

    def _layer_order(self, stack, cmd_dict):
        layer = stack.get(cmd_dict['name'])
        where, ref = cmd_dict['where'], cmd_dict['ref']
        if ref is not None:
            stack.get(ref)
            if ref == layer.name:
                raise ValueError(f"LAYER ORDER: can't place '{ref}' relative to itself")
        old = stack.index(layer.name)
        stack.layers.remove(layer)
        if where == 'TOP':
            pos = len(stack.layers)
        elif where == 'BOTTOM':
            pos = 0
        elif where == 'UP':
            pos = min(old + 1, len(stack.layers))
        elif where == 'DOWN':
            pos = max(old - 1, 0)
        elif where == 'ABOVE':
            pos = stack.index(ref) + 1
        else:
            pos = stack.index(ref)
        stack.layers.insert(pos, layer)
        order = ' < '.join(stack.names())
        return f"Layer '{layer.name}' moved {where.lower()}{' ' + ref if ref else ''} (bottom to top: {order})"

    def _layer_style(self, stack, cmd_dict):
        layer = stack.get(cmd_dict['name'])
        layer.style = cmd_dict['style']
        if layer.style == 'GRAY':
            layer.gray = parse_gray(cmd_dict['value'])
        return f"Layer '{layer.name}' style: {layer.flags().split(',')[0]}"

    def _layer_rename(self, stack, cmd_dict):
        layer = stack.get(cmd_dict['name'])
        new = cmd_dict['new_name']
        check_layer_name(new)
        if stack.find(new):
            raise ValueError(f"Layer '{new}' already exists")
        if stack.active == layer.name:
            stack.active = new
        layer.name = new
        return f"Layer '{cmd_dict['name']}' renamed to '{new}'"

    def _layer_delete(self, stack, cmd_dict):
        layer = stack.get(cmd_dict['name'])
        if len(stack.layers) == 1:
            raise ValueError("LAYER DELETE: can't delete the only layer")
        if layer.locked:
            raise ValueError(self._locked_msg('LAYER DELETE', layer.name))
        if layer.shapes and not cmd_dict['confirm']:
            raise ValueError(
                f"Layer '{layer.name}' has {len(layer.shapes)} shape(s): "
                f"use LAYER DELETE {layer.name} CONFIRM"
            )
        idx = stack.index(layer.name)
        stack.layers.remove(layer)
        if stack.active == layer.name:
            stack.active = stack.layers[max(idx - 1, 0)].name
        return f"Layer '{layer.name}' deleted; active layer: {stack.active}"

    def _layer_move(self, stack, cmd_dict):
        src_name, bare = self._split_layer_name(cmd_dict['shape'])
        src = stack.get(src_name) if src_name else stack.active_layer
        dst = stack.get(cmd_dict['layer'])
        if src is dst:
            raise ValueError(f"'{bare}' is already in layer '{dst.name}'")
        for layer in (src, dst):
            if layer.locked:
                raise ValueError(self._locked_msg('LAYER MOVE', layer.name))
        if bare not in src.shapes:
            raise ValueError(f"Shape '{bare}' not found in layer '{src.name}'")
        shape = src.shapes[bare]
        parent = shape.attrs['relationships']['group']
        if parent:
            raise ValueError(f"'{bare}' is a member of group '{parent}': move the group")
        # A group moves with its registered members
        moving = set()
        pending = [shape]
        while pending:
            s = pending.pop()
            moving.add(id(s))
            if isinstance(s, ShapeGroup):
                pending.extend(s.get_members())
        keys = [k for k, v in src.shapes.items() if id(v) in moving]
        clash = [k for k in keys if k in dst.shapes]
        if clash:
            raise ValueError(
                f"LAYER MOVE: layer '{dst.name}' already has {', '.join(clash)}"
            )
        for k in keys:
            dst.shapes[k] = src.shapes.pop(k)
        if src is stack.active_layer and self.workwith in keys:
            self.workwith = None
        extra = f" (with {len(keys) - 1} member(s))" if len(keys) > 1 else ""
        return f"Moved '{bare}'{extra} from layer '{src.name}' to '{dst.name}'"

    def _layer_reset(self, stack, cmd_dict):
        locked = [l.name for l in stack.layers if l.locked]
        if locked:
            raise ValueError(f"LAYER RESET: unlock {', '.join(locked)} first")
        stack.reset()
        if self.active_canvas_name == 'MAIN':
            self.workwith = None
        return "MAIN layers reset: one empty layer 'base'"

    def _typed_by_user(self):
        """True for a command the user typed (or a panel button ran) -
        not one run by RUN, BATCH, a template or REPLAY"""
        return self._exec_depth <= 1 and self.replay_state is None
            
    def _execute_line(self, cmd_dict, command_text):
        """Execute LINE command on active canvas"""
        name = cmd_dict['name']
        start = cmd_dict['start']
        end = cmd_dict['end']
        
        shapes = self.get_active_shapes()
        
        if name in shapes:
            raise ValueError(f"Shape '{name}' already exists on {self.active_canvas_name} canvas")
        
        line = Line(name, start, end)
        line.add_history('CREATE', command_text)
        self.active_canvas.add_shape(line)
        shapes[name] = line
        
        return f"Created line '{name}' on {self.active_canvas_name}"
        
    def _execute_poly(self, cmd_dict, command_text):
        """Execute POLY command on active canvas"""
        name = cmd_dict['name']
        points = cmd_dict['points']
        
        shapes = self.get_active_shapes()
        
        if name in shapes:
            raise ValueError(f"Shape '{name}' already exists on {self.active_canvas_name} canvas")
        
        poly = Polygon(name, points)
        poly.add_history('CREATE', command_text)
        self.active_canvas.add_shape(poly)
        shapes[name] = poly
        
        return f"Created polygon '{name}' on {self.active_canvas_name} ({len(points)} points)"
        
    def _execute_move(self, cmd_dict, command_text):
        """Execute MOVE command on active canvas"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        delta = cmd_dict['delta']
        
        shapes = self.get_active_shapes()
        
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        
        if shape.attrs['relationships']['group']:
            raise ValueError(f"Shape '{name}' is in group '{shape.attrs['relationships']['group']}'. "
                           "Transform the group, EXTRACT it, or UNGROUP first.")
        
        shape.move(delta[0], delta[1])
        shape.add_history('TRANSFORM', command_text)
        self.active_canvas.redraw()
        
        return f"Moved '{name}' by {delta}"
        
    def _execute_rotate(self, cmd_dict, command_text):
        """Execute ROTATE command on active canvas"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        angle = cmd_dict['angle']
        
        shapes = self.get_active_shapes()
        
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        
        if shape.attrs['relationships']['group']:
            raise ValueError(f"Shape '{name}' is in group '{shape.attrs['relationships']['group']}'. "
                           "Transform the group, EXTRACT it, or UNGROUP first.")
        
        shape.rotate(angle)
        shape.add_history('TRANSFORM', command_text)
        self.active_canvas.redraw()
        
        return f"Rotated '{name}' by {angle}°"
        
    def _execute_scale(self, cmd_dict, command_text):
        """Execute SCALE command on active canvas"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        factor = cmd_dict['factor']
        
        shapes = self.get_active_shapes()
        
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        
        if shape.attrs['relationships']['group']:
            raise ValueError(f"Shape '{name}' is in group '{shape.attrs['relationships']['group']}'. "
                           "Transform the group, EXTRACT it, or UNGROUP first.")
        
        shape.scale(factor)
        shape.add_history('TRANSFORM', command_text)
        self.active_canvas.redraw()
        
        return f"Scaled '{name}' by {factor}x"
        
    def _execute_resize(self, cmd_dict, command_text):
        """Execute RESIZE command on active canvas"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        x_factor = cmd_dict['x_factor']
        y_factor = cmd_dict['y_factor']
        
        shapes = self.get_active_shapes()
        
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        
        if shape.attrs['relationships']['group']:
            raise ValueError(f"Shape '{name}' is in group '{shape.attrs['relationships']['group']}'. "
                           "Transform the group, EXTRACT it, or UNGROUP first.")
        
        shape.resize(x_factor, y_factor)
        shape.add_history('TRANSFORM', command_text)
        self.active_canvas.redraw()
        
        if x_factor == y_factor:
            return f"Resized '{name}' by {x_factor}x"
        else:
            return f"Resized '{name}' by {x_factor}x, {y_factor}x"

    def _execute_deform(self, cmd_dict, command_text):
        """Execute DEFORM command - principal axis stretch/compress of a polygon"""
        from src.composition.deform import deform_points

        name = self._resolve_shape_name(cmd_dict.get('name'))
        axis = cmd_dict['axis']
        along = cmd_dict['along']
        across = cmd_dict['across']

        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")

        shape = shapes[name]
        if shape.attrs['type'] != 'Polygon':
            raise ValueError(f"DEFORM only supports Polygon shapes, '{name}' is {shape.attrs['type']}")

        shape.reshape(lambda pts, holes: deform_points(pts, axis=axis, along=along,
                                                       across=across, holes=holes))
        shape.add_history('DEFORM', command_text)
        self.active_canvas.redraw()

        return f"Deformed '{name}': axis={axis} along={along} across={across}"

    def _execute_group(self, cmd_dict, command_text):
        """Execute GROUP command on active canvas"""
        group_name = cmd_dict['name']
        member_names = cmd_dict['members']
        
        shapes = self.get_active_shapes()
        
        if group_name in shapes:
            raise ValueError(f"Shape '{group_name}' already exists on {self.active_canvas_name} canvas")
        
        # Collect member shapes
        members = []
        for member_name in member_names:
            if member_name not in shapes:
                raise ValueError(f"Shape '{member_name}' not found on {self.active_canvas_name} canvas")
            
            shape = shapes[member_name]
            
            if shape.attrs['relationships']['group']:
                raise ValueError(f"Shape '{member_name}' is already in group "
                               f"'{shape.attrs['relationships']['group']}'")
            
            members.append(shape)
        
        # Create the group
        group = ShapeGroup(group_name, members)
        group.add_history('CREATE', command_text)
        shapes[group_name] = group
        
        self.active_canvas.redraw()
        
        return f"Created group '{group_name}' with {len(members)} members on {self.active_canvas_name}"
        
    def _execute_ungroup(self, cmd_dict, command_text):
        """Execute UNGROUP command on active canvas"""
        group_name = cmd_dict['name']
        
        shapes = self.get_active_shapes()
        
        if group_name not in shapes:
            raise ValueError(f"Group '{group_name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[group_name]
        
        if not isinstance(shape, ShapeGroup):
            raise ValueError(f"'{group_name}' is not a group")
        
        # Get members and clear their group relationship
        members = shape.attrs['geometry']['members']
        for member in members:
            member.attrs['relationships']['group'] = None
            member.add_history('UNGROUP', command_text)
        
        # Remove the group from registry
        del shapes[group_name]
        
        # SYNC: Rebuild canvas shape list from registry
        self._sync_active_canvas()
        
        return f"Ungrouped '{group_name}' ({len(members)} members now independent)"
        
    def _execute_extract(self, cmd_dict, command_text):
        """Execute EXTRACT command - remove single member from group"""
        member_name = cmd_dict['member']
        group_name = cmd_dict['group']
        
        shapes = self.get_active_shapes()
        
        # Check group exists
        if group_name not in shapes:
            raise ValueError(f"Group '{group_name}' not found on {self.active_canvas_name} canvas")
        
        group = shapes[group_name]
        
        if not isinstance(group, ShapeGroup):
            raise ValueError(f"'{group_name}' is not a group")
        
        # Check member exists in group
        if member_name not in shapes:
            raise ValueError(f"Shape '{member_name}' not found on {self.active_canvas_name} canvas")
        
        member = shapes[member_name]
        
        if member.attrs['relationships']['group'] != group_name:
            raise ValueError(f"Shape '{member_name}' is not in group '{group_name}'")
        
        # Remove member from group
        members = group.attrs['geometry']['members']
        members.remove(member)
        
        # Clear member's group relationship
        member.attrs['relationships']['group'] = None
        member.add_history('EXTRACT', command_text)
        
        # If group is now empty or has only 1 member, delete it
        if len(members) == 0:
            del shapes[group_name]
            self._sync_active_canvas()
            return f"Extracted '{member_name}' from '{group_name}' (group now empty, deleted)"
        elif len(members) == 1:
            last_member = members[0]
            last_member.attrs['relationships']['group'] = None
            del shapes[group_name]
            self._sync_active_canvas()
            return f"Extracted '{member_name}' from '{group_name}' (group dissolved, '{last_member.name}' now independent)"
        
        self.active_canvas.redraw()
        return f"Extracted '{member_name}' from '{group_name}' ({len(members)} members remaining)"
        
    def _execute_delete(self, cmd_dict, command_text):
        """Execute DELETE command - remove shape from active canvas"""
        shape_name = cmd_dict['name']
        confirm = cmd_dict['confirm']
        
        shapes = self.get_active_shapes()
        
        if shape_name not in shapes:
            raise ValueError(f"Shape '{shape_name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[shape_name]
        
        # Check if shape is in a group
        if shape.attrs['relationships']['group']:
            raise ValueError(f"Shape '{shape_name}' is in group '{shape.attrs['relationships']['group']}'. "
                           "EXTRACT it first or UNGROUP the group.")
        
        # Safety check: If it's a group with members, require CONFIRM
        if isinstance(shape, ShapeGroup):
            members = shape.attrs['geometry']['members']
            if len(members) > 0 and not confirm:
                raise ValueError(f"'{shape_name}' is a group with {len(members)} members. "
                               f"Use 'DELETE {shape_name} CONFIRM' to delete it and free its members.")
            
            # Free all members
            for member in members:
                member.attrs['relationships']['group'] = None
        
        # Remove from registry
        del shapes[shape_name]

        # Auto-clear WORKWITH if the deleted shape was the context
        if self.workwith == shape_name:
            self.workwith = None

        # SYNC FIX: Rebuild canvas shape list from registry
        self._sync_active_canvas()
        
        return f"Deleted '{shape_name}' from {self.active_canvas_name}"
    
    def _execute_rename(self, cmd_dict, command_text):
        """Execute RENAME command - rename a shape on the active canvas"""
        old_name = cmd_dict['old_name']
        new_name = cmd_dict['new_name']
        
        shapes = self.get_active_shapes()
        
        # Resolve old_name — handles canonical aliases from collision resolution
        try:
            storage_name, shape = self._get_shape(old_name, shapes)
        except ValueError:
            raise ValueError(
                f"Shape '{old_name}' not found on {self.active_canvas_name} canvas"
            )
        
        # New name must be free
        if new_name in shapes:
            raise ValueError(
                f"Cannot rename to '{new_name}': name already exists on "
                f"{self.active_canvas_name} canvas"
            )
        
        # Swap the dict entry
        shapes[new_name] = shape
        del shapes[storage_name]
        
        # Update the shape's own name attribute
        shape.name = new_name
        
        # canonical_name is intentionally left unchanged — it reflects the
        # shape's origin name, not its current user-assigned label
        
        shape.add_history('RENAME', command_text)
        self._sync_active_canvas()
        
        if storage_name != old_name:
            # User used a canonical alias to find it
            return (f"Renamed '{storage_name}' (canonical: '{old_name}') "
                    f"to '{new_name}' on {self.active_canvas_name}")
        return f"Renamed '{old_name}' to '{new_name}' on {self.active_canvas_name}"
    
    def _resolve_shape_name(self, explicit_name):
        """Return effective shape name for single-shape commands.
        
        Uses explicit_name if provided (not None), otherwise falls back to
        the WORKWITH context. Raises ValueError if neither is set.
        WORKWITH is intentionally ignored during RUN/BATCH because templates
        always supply explicit names via substitution.
        """
        if explicit_name is not None:
            return explicit_name
        if self.workwith is None:
            raise ValueError(
                "No shape name given and no WORKWITH context set. "
                "Provide a shape name or use WORKWITH <shape> first."
            )
        return self.workwith

    def _execute_workwith(self, cmd_dict, command_text):
        """Execute WORKWITH command - set or clear implicit shape context"""
        name = cmd_dict.get('name')

        if name is None:
            self.workwith = None
            return "WORKWITH cleared"

        # Verify shape exists on the active canvas
        shapes = self.get_active_shapes()
        try:
            storage_name, _ = self._get_shape(name, shapes)
        except ValueError:
            raise ValueError(
                f"Shape '{name}' not found on {self.active_canvas_name} canvas"
            )

        self.workwith = storage_name
        display = f"'{storage_name}'" if storage_name == name else f"'{storage_name}' (via '{name}')"
        return f"WORKWITH set to {display} on {self.active_canvas_name}"

    def _execute_help(self, cmd_dict, command_text):
        """Execute HELP command - print help to the log panel"""
        topic = cmd_dict.get('topic')

        def emit(text):
            if hasattr(self, 'ui_instance') and self.ui_instance:
                self.ui_instance._log_output(text)
            else:
                print(text)

        if topic is None:
            # Compact index — all commands, synopsis only
            emit("=" * 52)
            emit("  SHAPE STUDIO — COMMAND REFERENCE")
            emit("=" * 52)
            for cmd in sorted(HELP_DATA.keys()):
                synopsis = HELP_DATA[cmd]['synopsis']
                emit(f"  {cmd:<16} {synopsis}")
            emit("-" * 52)
            emit("  HELP <command> for full usage")
            emit("=" * 52)
        else:
            entry = HELP_DATA.get(topic.upper())
            if entry is None:
                raise ValueError(
                    f"No help entry for '{topic}'. "
                    f"Type HELP for the full command list."
                )
            emit("=" * 52)
            emit(f"  {topic.upper()}")
            emit("=" * 52)
            for line in entry['usage'].splitlines():
                emit(f"  {line}")
            emit("=" * 52)

        return None

    def _execute_grid(self, cmd_dict, command_text):
        """Execute GRID command - show/hide grid or set spacing on both canvases"""
        show = cmd_dict['show']
        spacing = cmd_dict['spacing']
        canvases = (self.wip_canvas, self.main_canvas)

        if show is None:
            c = self.active_canvas
            state = 'ON' if c.show_grid else 'OFF'
            return f"Grid {state}, spacing {self._spacing_text(c, c.grid_spacing, c.grid_unit)}"

        if spacing is not None:
            unit = 'unit' if self.active_canvas.px_per_unit() else 'px'
            step = self.active_canvas.step_px(spacing, unit)
            if min(step) < 4:
                raise ValueError(f"GRID spacing is only {min(step):.1f}px - use 4px or more")
            if unit == 'px' and spacing > 768:
                raise ValueError("GRID spacing must be 768 pixels or less")

        for c in canvases:
            c.show_grid = show
            if spacing is not None:
                c.grid_spacing = spacing
                c.grid_unit = unit
            c.redraw()

        if not show:
            return "Grid off on both canvases"
        c = self.active_canvas
        return f"Grid on, spacing {self._spacing_text(c, c.grid_spacing, c.grid_unit)} on both canvases"

    @staticmethod
    def _spacing_text(canvas, spacing, unit):
        """'1 unit (19.2px)' or '19.2px'"""
        num = f"{round(spacing, 4):g}"
        if unit == 'unit':
            step = canvas.step_px(spacing, unit)
            if step is None:
                return f"{num} unit(s) (needs VIEWPORT SIZE)"
            px = f"{round(step[0], 2):g}" if abs(step[0] - step[1]) < 0.05 \
                else f"{round(step[0], 2):g}×{round(step[1], 2):g}"
            return f"{num} unit{'s' if spacing != 1 else ''} ({px}px)"
        return f"{num}px"

    def _execute_ticks(self, cmd_dict, command_text):
        """Execute TICKS command - tick marks outward from the viewport
        border, on both canvases. Spacing counts viewport units when the
        viewport has a SIZE, pixels otherwise. Ticks are saved by SAVE."""
        show = cmd_dict['show']
        spacing = cmd_dict.get('spacing')
        canvases = (self.wip_canvas, self.main_canvas)
        c = self.active_canvas

        if show is None:
            if not c.ticks:
                return "Ticks not set - TICKS <spacing> [MAJOR <n>] [LABELS] [ALL]"
            return f"Ticks {'ON' if c.show_ticks else 'OFF'}, {self._ticks_text(c)}"

        if spacing is None:
            if show and not c.ticks:
                raise ValueError("No ticks set yet - use TICKS <spacing> first")
            for cv in canvases:
                cv.show_ticks = show
            return f"Ticks {'on' if show else 'off'} on both canvases"

        if c.viewport is None:
            raise ValueError("TICKS needs a viewport - set one with VIEWPORT <w>,<h> [SIZE <w>,<h>]")
        unit = 'unit' if c.px_per_unit() else 'px'
        step = c.step_px(spacing, unit)
        if min(step) < 2:
            raise ValueError(f"TICKS spacing is only {min(step):.1f}px - use 2px or more")
        ticks = {'spacing': spacing, 'unit': unit, 'major': cmd_dict.get('major'),
                 'labels': bool(cmd_dict.get('labels')), 'all': bool(cmd_dict.get('all'))}
        for cv in canvases:
            cv.ticks = dict(ticks)
            cv.show_ticks = True
            cv.redraw()          # markers follow the tick spacing
        return f"Ticks on, {self._ticks_text(c)} on both canvases"

    def _execute_markers(self, cmd_dict, command_text):
        """Execute MARKERS command - small crosses where major ticks meet
        inside the viewport. ON = under shapes, TOP = over shapes."""
        mode = cmd_dict['mode']
        c = self.active_canvas
        names = {'under': 'ON (under shapes)', 'top': 'TOP (over shapes)', None: 'OFF'}

        if mode is None:
            n = len(c.marker_points())
            extra = f", {n} markers" if c.markers else ""
            if c.markers and not n:
                extra = " - set VIEWPORT and TICKS to place them"
            return f"Markers {names[c.markers]}{extra}"

        value = None if mode == 'off' else mode
        for cv in (self.wip_canvas, self.main_canvas):
            cv.markers = value
            cv.redraw()
        if value is None:
            return "Markers off on both canvases"
        n = len(c.marker_points())
        if not n:
            return (f"Markers {names[value]} on both canvases - none placed yet: "
                    f"they need a VIEWPORT and TICKS")
        return f"Markers {names[value]} on both canvases, {n} markers"

    def _ticks_text(self, c):
        t = c.ticks
        parts = [f"every {self._spacing_text(c, t['spacing'], t['unit'])}"]
        if t.get('major'):
            parts.append(f"major every {t['major']}")
        if t.get('labels'):
            parts.append("labels")
        parts.append("all edges" if t.get('all') else "top+left")
        if c.viewport is None:
            parts.append("hidden until a VIEWPORT is set")
        return ', '.join(parts)

    def _execute_viewport(self, cmd_dict, command_text):
        """Execute VIEWPORT command - set or clear viewport border on both canvases.

        SIZE <w>,<h> gives the physical size the viewport stands for; GRID
        and TICKS spacing then count those units. When the units go away
        (no SIZE, or OFF), unit spacings turn into the pixels they were,
        so the grid looks the same."""
        w = cmd_dict['width']
        h = cmd_dict['height']
        size = cmd_dict.get('size')
        if size is not None:
            size = tuple(size)

        for c in (self.wip_canvas, self.main_canvas):
            ppu = c.px_per_unit()
            if ppu is not None and size is None:
                if c.grid_unit == 'unit':
                    c.grid_spacing = round(c.grid_spacing * ppu[0], 3)
                    c.grid_unit = 'px'
                if c.ticks and c.ticks['unit'] == 'unit':
                    c.ticks['spacing'] = round(c.ticks['spacing'] * ppu[0], 3)
                    c.ticks['unit'] = 'px'
            c.viewport = None if w is None else (w, h)
            c.viewport_size = None if w is None else size
            c.redraw()

        if w is None:
            return "Viewport border cleared"
        msg = f"Viewport set to {w}×{h}px on both canvases"
        if size is not None:
            ppu = self.active_canvas.px_per_unit()
            fmt = lambda v: f"{round(v, 4):g}"
            msg += (f", size {fmt(size[0])}×{fmt(size[1])} "
                    f"({fmt(round(ppu[0], 3))} px/unit across, {fmt(round(ppu[1], 3))} down)")
        return msg

    def _execute_switch(self, cmd_dict, command_text):
        """Execute SWITCH command - change active canvas"""
        target = cmd_dict['target']
        
        if target == 'WIP':
            self.active_canvas = self.wip_canvas
            self.active_canvas_name = 'WIP'
        else:  # MAIN
            self.active_canvas = self.main_canvas
            self.active_canvas_name = 'MAIN'
        
        return f"Switched to {self.active_canvas_name} canvas"
        
    def _execute_promote(self, cmd_dict, command_text):
        """Execute PROMOTE command - move/copy shape from WIP to Main"""
        return self._transfer_shape(cmd_dict, command_text, 'PROMOTE',
                                    'WIP', 'MAIN', 'Promoted')

    def _execute_unpromote(self, cmd_dict, command_text):
        """Execute UNPROMOTE command - move/copy shape from Main to WIP"""
        return self._transfer_shape(cmd_dict, command_text, 'UNPROMOTE',
                                    'MAIN', 'WIP', 'Unpromoted')

    def _transfer_shape(self, cmd_dict, command_text, command,
                        src_name, dst_name, verb):
        """Move or copy a shape between the WIP and MAIN registries.

        Without AS the copy keeps its name; a clash on the target is
        resolved with a _N suffix and canonical_name keeps the original.
        With AS <newname> the new name becomes both name and
        canonical_name (no link back to the source name), and a clash on
        the target is an error instead of a suffix.
        """
        canvases = {
            'WIP': (self.wip_shapes, self.wip_canvas),
            'MAIN': (self.main_shapes, self.main_canvas),
        }
        src_shapes, src_canvas = canvases[src_name]
        dst_shapes, dst_canvas = canvases[dst_name]

        shape_name = cmd_dict['name']
        mode = cmd_dict['mode']
        new_name = cmd_dict.get('new_name')

        if shape_name not in src_shapes:
            raise ValueError(f"Shape '{shape_name}' not found on {src_name} canvas")

        main_layer = self.main_layers.active_layer
        if main_layer.locked and (dst_name == 'MAIN' or mode == 'move'):
            raise ValueError(self._locked_msg(command, main_layer.name))

        if new_name is not None and new_name in dst_shapes:
            raise ValueError(
                f"{command}: '{new_name}' already exists on {dst_name} canvas"
            )

        moved = copy.deepcopy(src_shapes[shape_name])
        moved.add_history(command, command_text)
        if mode == 'copy':
            lineage.renew_uids(moved)

        if new_name is not None:
            storage_name = new_name
            moved.name = new_name
            moved.canonical_name = new_name
        else:
            storage_name = self._resolve_collision(shape_name, dst_shapes)
            moved.canonical_name = shape_name
            if storage_name != shape_name:
                moved.name = storage_name
                self._log_collision(shape_name, storage_name, dst_name)

        dst_canvas.add_shape(moved)
        dst_shapes[storage_name] = moved

        if mode == 'move':
            del src_shapes[shape_name]
            if src_name == 'WIP' and self.workwith == shape_name:
                self.workwith = None
            src_canvas.sync_shapes(src_shapes)

        what = 'moved' if mode == 'move' else 'copied'
        if storage_name != shape_name:
            return (f"{verb} '{shape_name}' from {src_name} to {dst_name} "
                    f"as '{storage_name}' ({what})")
        return f"{verb} '{shape_name}' from {src_name} to {dst_name} ({what})"

    def _execute_stash(self, cmd_dict, command_text):
        """Execute STASH command - move shape to temporary storage"""
        shape_name = cmd_dict['name']
        
        shapes = self.get_active_shapes()
        
        if shape_name not in shapes:
            raise ValueError(f"Shape '{shape_name}' not found on {self.active_canvas_name} canvas")
        
        if shape_name in self.stash:
            raise ValueError(f"Shape '{shape_name}' already in stash")
        
        shape = shapes[shape_name]
        
        # Check if shape is in a group
        if shape.attrs['relationships']['group']:
            raise ValueError(f"Shape '{shape_name}' is in group '{shape.attrs['relationships']['group']}'. "
                           "EXTRACT it first or UNGROUP the group.")
        
        # Deep copy and add to stash
        stashed_shape = copy.deepcopy(shape)
        stashed_shape.add_history('STASH', command_text)
        self.stash[shape_name] = stashed_shape
        
        # Remove from active canvas
        del shapes[shape_name]
        
        # SYNC FIX: Rebuild canvas shape list from registry
        self._sync_active_canvas()
        
        return f"Stashed '{shape_name}' from {self.active_canvas_name}"
        
    def _execute_unstash(self, cmd_dict, command_text):
        """Execute UNSTASH command - restore shape from stash to active canvas"""
        shape_name = cmd_dict['name']
        mode = cmd_dict['mode']
        
        if shape_name not in self.stash:
            raise ValueError(f"Shape '{shape_name}' not found in stash")
        
        shapes = self.get_active_shapes()
        
        # Deep copy from stash
        unstashed_shape = copy.deepcopy(self.stash[shape_name])
        unstashed_shape.add_history('UNSTASH', command_text)
        
        # Resolve name collision; set canonical_name
        storage_name = self._resolve_collision(shape_name, shapes)
        unstashed_shape.canonical_name = shape_name
        if storage_name != shape_name:
            unstashed_shape.name = storage_name
            self._log_collision(shape_name, storage_name, self.active_canvas_name)
        
        # Add to active canvas
        self.active_canvas.add_shape(unstashed_shape)
        shapes[storage_name] = unstashed_shape
        
        # Only remove from stash if MOVE mode
        if mode == 'move':
            del self.stash[shape_name]
            return f"Unstashed '{shape_name}' to {self.active_canvas_name} (removed from stash)"
        else:
            return f"Unstashed '{shape_name}' to {self.active_canvas_name} (kept in stash)"
        
    def _execute_clear(self, cmd_dict, command_text):
        """Execute CLEAR command on specified or active canvas"""
        target = cmd_dict['target']
        all_flag = cmd_dict['all']
        
        if target is None:
            target = self.active_canvas_name
        
        # STASH doesn't require ALL (it's meant for temporary storage)
        if target == 'STASH':
            self.stash.clear()
            return "Stash cleared"
        
        # Canvas clearing requires ALL for safety
        if not all_flag:
            raise ValueError(f"Clearing {target} canvas requires ALL keyword for safety. "
                           f"Use: CLEAR {target} ALL")
        
        # Typed by the user, the canvas also returns to its startup
        # overlays (viewport, SIZE, ticks and markers removed, default
        # grid). Inside RUN/BATCH/templates only the shapes go, so a
        # template's CLEAR doesn't undo the user's GRID/VIEWPORT setup.
        reset = self._typed_by_user()
        canvas = self.wip_canvas if target == 'WIP' else self.main_canvas
        canvas.clear()
        kept = ''
        if target == 'WIP':
            self.wip_shapes.clear()
        else:
            # Every layer is emptied except locked ones; the layers stay
            locked = []
            for layer in self.main_layers.layers:
                if layer.locked:
                    if layer.shapes:
                        locked.append(layer.name)
                else:
                    layer.shapes.clear()
            if self.workwith and self.workwith not in self.main_shapes:
                self.workwith = None
            canvas.sync_shapes(None)
            if locked:
                kept = f"; locked layer(s) kept: {', '.join(locked)}"
        if reset:
            canvas.reset_overlays()
            return f"{target} canvas cleared (viewport, ticks and markers removed, default grid){kept}"
        canvas.redraw()
        return f"{target} canvas cleared{kept}"
        
    def _execute_info(self, cmd_dict, command_text):
        """Execute INFO command - show detailed shape information"""
        shape_name = cmd_dict['name']
        
        # Search for shape in WIP, MAIN, and stash
        shape = None
        location = None
        
        if shape_name in self.wip_shapes:
            shape = self.wip_shapes[shape_name]
            location = 'WIP'
        elif shape_name in self.main_shapes:
            shape = self.main_shapes[shape_name]
            location = 'MAIN'
            if len(self.main_layers.layers) > 1:
                location = f"MAIN (layer {self.main_layers.active})"
        elif shape_name in self.stash:
            shape = self.stash[shape_name]
            location = 'STASH'
        else:
            raise ValueError(f"Shape '{shape_name}' not found on any canvas or stash")
        
        # Build info string
        info = [f"Shape: {shape_name}"]
        info.append(f"Location: {location}")
        info.append(f"Type: {shape.attrs['type']}")
        
        # Geometry info
        geom = shape.attrs['geometry']
        if shape.attrs['type'] == 'Line':
            info.append(f"Start: {geom['start']}")
            info.append(f"End: {geom['end']}")
        elif shape.attrs['type'] == 'Polygon':
            info.append(f"Vertices: {len(geom['points'])}")
            info.append(f"Points: {geom['points']}")
            for i, hole in enumerate(geom.get('holes') or []):
                info.append(f"Hole {i + 1}: {len(hole)} vertices {hole}")
        elif shape.attrs['type'] == 'ShapeGroup':
            members = geom['members']
            info.append(f"Members ({len(members)}): {[m.name for m in members]}")
        
        # Style info
        style = shape.attrs['style']
        info.append(f"Color: {style['color']}")
        info.append(f"Width: {style['width']}")
        info.append(f"Z-Order: {style['z_coord']}")

        # Relationships
        rel = shape.attrs['relationships']
        if rel['group']:
            info.append(f"In group: {rel['group']}")

        # Where a copied/fused shape came from, and whether that changed
        sources = lineage.merged_sources(shape)
        if sources and location.startswith('MAIN'):
            index = lineage.build_index(self.main_layers)
            checked = [lineage.check(rec, index) for rec in sources]
            names = sorted({where for _, where in checked})
            shown = ', '.join(names[:6]) + (f" +{len(names) - 6} more" if len(names) > 6 else "")
            info.append(f"Copied from: {shown}")
            problems = {'changed': sorted({w for st, w in checked if st == 'changed'}),
                        'deleted': sorted({w for st, w in checked if st == 'deleted'})}
            stale = lineage.describe(problems)
            info.append(f"Stale: {stale}" if stale else "Stale: no")
        
        # Procedural info
        proc = shape.attrs.get('procedure')
        if proc:
            info.append("")
            info.append("Procedural Generation:")
            info.append(f"  Method: {proc.get('method', 'unknown')}")
            
            # Statistics
            stats = proc.get('statistics', {})
            if stats:
                info.append(f"  Successful: {stats.get('successful_modifications', 0)}")
                info.append(f"  Failed: {stats.get('failed_attempts', 0)}")
            
            # Debug log
            debug_log = proc.get('debug_log')
            if debug_log:
                info.append("")
                info.append(self._format_debug_log(debug_log))

        # History (last 5 commands)
        history = shape.attrs['history']
        if history:
            info.append(f"History (last 5):")
            for action_type, command, timestamp in history[-5:]:
                info.append(f"  [{action_type}] {command}")
        
        return "\n".join(info)
        
    def _execute_save(self, cmd_dict, command_text):
        """Execute SAVE command - saves the active canvas (WIP or MAIN),
        viewport ticks included"""
        filename = cmd_dict['filename']
        filepath = os.path.join(config.paths.output, filename)

        self.active_canvas.save(filepath)

        return f"Saved {self.active_canvas_name} canvas to {filepath}"
    
    def _execute_store(self, cmd_dict, command_text):
        """Execute STORE command - save shape to object store"""
        scope = cmd_dict['scope']

        # Optional store subdirectory: STORE sa227/tri stores shape 'tri'
        # to <store>/sa227/tri.json (mirrors LOAD's path convention)
        parts = [p for p in re.split(r'[\\/]', cmd_dict['name']) if p]
        if not parts:
            raise ValueError("STORE requires a shape name")
        if '..' in parts or re.match(r'^([\\/]|[A-Za-z]:)', cmd_dict['name']):
            raise ValueError("STORE path must be relative and may not contain '..'")
        shape_name = parts[-1]
        subdir = Path(*parts[:-1]) if len(parts) > 1 else Path()
        if subdir.parts and scope == 'points':
            raise ValueError("STORE POINTS does not take a directory")

        # Find shape in WIP, MAIN, or stash
        shape = None
        if shape_name in self.wip_shapes:
            shape = self.wip_shapes[shape_name]
        elif shape_name in self.main_shapes:
            shape = self.main_shapes[shape_name]
        elif shape_name in self.stash:
            shape = self.stash[shape_name]
        else:
            raise ValueError(f"Shape '{shape_name}' not found")
        
        # POINTS export - point list only, no shape wrapper, no batch suffix
        if scope == 'points':
            return self._store_points(shape, shape_name,
                                      cmd_dict['source_w'],
                                      cmd_dict['source_h'])
        
        # Serialize shape (a group carries its members with it)
        shape_data = self._serialize_for_store(shape)

        # Determine save directory
        if scope == 'global':
            save_dir = self.global_store_dir / subdir
        else:
            save_dir = self.project_store_dir / subdir
        
        # Save to file
        if self._batch_index is not None:
            shape_name = f"{shape_name}_{self._batch_index}"
        filepath = save_dir / f"{shape_name}.json"
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w') as f:
            json.dump(shape_data, f, indent=2)
        
        scope_name = "global library" if scope == 'global' else "project store"
        return f"Stored '{shape_name}' to {scope_name}: {filepath}"
    
    def _store_points(self, shape, shape_name, source_w, source_h):
        """Export a Polygon's points to interface/<shape>.json
        
        The full canvas is scaled by a single uniform factor and centered
        within the source_w x source_h frame, so the transform is exactly
        invertible from the recorded source dimensions. No distortion.
        
        Args:
            shape: Shape object (must be a Polygon)
            shape_name: Name used for the output filename
            source_w: Target frame width in pixels
            source_h: Target frame height in pixels
        
        Returns:
            Result string
        
        Raises:
            ValueError: If shape is not a Polygon
        """
        if shape.attrs['type'] != 'Polygon':
            raise ValueError(
                f"STORE POINTS requires a Polygon, '{shape_name}' is "
                f"{shape.attrs['type']}"
            )
        
        # Coerce - structured JSON commands may deliver these as strings
        source_w = int(source_w)
        source_h = int(source_h)
        
        canvas_w = config.canvas.width
        canvas_h = config.canvas.height
        
        scale = min(source_w / canvas_w, source_h / canvas_h)
        offset_x = (source_w - canvas_w * scale) / 2
        offset_y = (source_h - canvas_h * scale) / 2
        
        def to_frame(ring):
            return [[x * scale + offset_x, y * scale + offset_y] for x, y in ring]

        points = to_frame(shape.attrs['geometry']['points'])

        data = {
            'source': {'w': source_w, 'h': source_h},
            'points': points
        }
        # Holes only when present, so plain exports are unchanged
        holes = shape.get_holes()
        if holes:
            data['holes'] = [to_frame(hole) for hole in holes]
        
        filepath = self.interface_dir / f"{shape_name}.json"
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        return (f"Exported {len(points)} points from '{shape_name}' "
                f"at {source_w}x{source_h}: {filepath}")
    
    def _execute_load(self, cmd_dict, command_text):
        """Execute LOAD command - load shape from object store"""
        shape_name = cmd_dict['name']
        
        shapes = self.get_active_shapes()
        
        # Search project store first, then global
        filepath = self.project_store_dir / f"{shape_name}.json"
        source = "project store"
        
        if not filepath.exists():
            filepath = self.global_store_dir / f"{shape_name}.json"
            source = "global library"
        
        if not filepath.exists():
            raise ValueError(f"Shape '{shape_name}' not found in project store or global library")
        
        # Load and deserialize — detect composition JSON by key
        with open(filepath, 'r') as f:
            shape_data = json.load(f)

        if 'composition_id' in shape_data:
            if cmd_dict.get('as_name'):
                raise ValueError("LOAD ... AS is not supported for compositions")
            return self._load_composition(shape_data, command_text)

        # Name on the canvas: AS name, else the last part of the store path
        name = cmd_dict.get('as_name') or re.split(r'[\\/]', shape_name)[-1]

        if shape_data.get('type') == 'ShapeGroup':
            group = self._place_stored_group(shape_data, name, shapes, command_text)
            lineage.fresh_start(group)
            self._sync_active_canvas()
            members = ', '.join(m.name for m in group.attrs['geometry']['members'])
            return (f"Loaded group '{shape_name}' as '{group.name}' ({members}) "
                    f"from {source} to {self.active_canvas_name}")

        shape = self._deserialize_shape(shape_data)
        shape.add_history('LOAD', command_text)
        lineage.fresh_start(shape)
        storage_name = self._add_named_shape(shape, name, shapes)

        named = f" as '{storage_name}'" if storage_name != shape_name else ''
        return f"Loaded '{shape_name}'{named} from {source} to {self.active_canvas_name}"

    def _serialize_for_store(self, shape):
        """Serialize a shape for STORE; a group embeds its members (recursively)
        under 'member_shapes' so LOAD can rebuild it without them on the canvas."""
        data = self._serialize_shape(shape)
        if isinstance(shape, ShapeGroup):
            data['member_shapes'] = [self._serialize_for_store(m)
                                     for m in shape.attrs['geometry']['members']]
        return data

    def _place_stored_group(self, data, name, shapes, command_text):
        """Rebuild a STOREd group and its members on the active canvas.

        Members go on the canvas under their stored names (collision-suffixed);
        the group goes in the registry only, as GROUP does. Returns the group.
        """
        if 'member_shapes' not in data:
            raise ValueError(
                f"Stored group '{name}' was saved without its member shapes "
                f"(stored before groups kept their members). REGEN or LOAD the "
                f"members, GROUP them and STORE the group again.")
        members = []
        for member_data in data['member_shapes']:
            if member_data['type'] == 'ShapeGroup':
                members.append(self._place_stored_group(
                    member_data, member_data['name'], shapes, command_text))
            else:
                member = self._deserialize_shape(member_data)
                member.add_history('LOAD', command_text)
                self._add_named_shape(member, member_data['name'], shapes)
                members.append(member)

        storage_name = self._resolve_collision(name, shapes)
        if storage_name != name:
            self._log_collision(name, storage_name, self.active_canvas_name)
        group = ShapeGroup(storage_name, members)
        group.attrs = copy.deepcopy(data['attrs'])
        group.attrs['geometry']['members'] = members
        group.attrs['relationships']['group'] = None
        group.canonical_name = name
        group.add_history('LOAD', command_text)
        shapes[storage_name] = group
        return group

    def _add_named_shape(self, shape, name, shapes):
        """Add shape to the active canvas as name (collision-suffixed); return storage name"""
        storage_name = self._resolve_collision(name, shapes)
        shape.canonical_name = name
        shape.name = storage_name
        if storage_name != name:
            self._log_collision(name, storage_name, self.active_canvas_name)
        self.active_canvas.add_shape(shape)
        shapes[storage_name] = shape
        return storage_name
    
    def _execute_import(self, cmd_dict, command_text):
        """Execute IMPORT command - build a Polygon from an interface point list.
        
        Reads interface/<path>.json in the exchange format written by
        STORE POINTS:
            {"source": {"w": W, "h": H}, "points": [[x, y], ...]}
        
        The source frame is mapped onto the canvas by a single uniform
        factor and centered, so the entire frame lands on the canvas and
        no distortion occurs. For a square source frame this is the exact
        inverse of the STORE POINTS transform.
        """
        rel_path = cmd_dict['path']
        if not rel_path.endswith('.json'):
            rel_path += '.json'
        
        filepath = self.interface_dir / rel_path
        
        # Containment re-check after path resolution
        try:
            filepath.resolve().relative_to(self.interface_dir.resolve())
        except ValueError:
            raise ValueError(
                f"IMPORT path escapes the interface directory: {rel_path}"
            )
        
        if not filepath.exists():
            raise ValueError(f"IMPORT: file not found: {filepath}")
        
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        if not isinstance(data, dict):
            raise ValueError(f"IMPORT: {filepath} must contain a JSON object")
        
        # --- source frame (mandatory) ---
        source = data.get('source')
        if not isinstance(source, dict):
            raise ValueError(f"IMPORT: {filepath} missing required 'source' block")
        if 'w' not in source or 'h' not in source:
            raise ValueError("IMPORT: 'source' must contain both 'w' and 'h'")
        try:
            source_w = float(source['w'])
            source_h = float(source['h'])
        except (TypeError, ValueError):
            raise ValueError("IMPORT: source w and h must be numeric")
        if source_w <= 0 or source_h <= 0:
            raise ValueError("IMPORT: source w and h must be positive")
        
        # --- points (mandatory) ---
        raw_points = data.get('points')
        if not isinstance(raw_points, list):
            raise ValueError(f"IMPORT: {filepath} missing required 'points' list")
        if len(raw_points) < 3:
            raise ValueError(
                f"IMPORT: need at least 3 points, found {len(raw_points)}"
            )
        
        canvas_w = config.canvas.width
        canvas_h = config.canvas.height

        scale = min(canvas_w / source_w, canvas_h / source_h)
        offset_x = (canvas_w - source_w * scale) / 2
        offset_y = (canvas_h - source_h * scale) / 2

        def to_canvas(ring, label):
            out = []
            for i, p in enumerate(ring):
                if not isinstance(p, (list, tuple)) or len(p) != 2:
                    raise ValueError(
                        f"IMPORT: {label} point {i} is malformed (expected [x, y]): {p!r}"
                    )
                try:
                    x = float(p[0])
                    y = float(p[1])
                except (TypeError, ValueError):
                    raise ValueError(f"IMPORT: {label} point {i} has non-numeric values: {p!r}")
                out.append((x * scale + offset_x, y * scale + offset_y))
            return out

        points = to_canvas(raw_points, 'outline')

        # --- holes (optional) ---
        raw_holes = data.get('holes') or []
        if not isinstance(raw_holes, list):
            raise ValueError(f"IMPORT: {filepath} 'holes' must be a list of point lists")
        holes = []
        for k, raw_hole in enumerate(raw_holes):
            if not isinstance(raw_hole, list) or len(raw_hole) < 3:
                raise ValueError(f"IMPORT: hole {k + 1} needs at least 3 points")
            holes.append(to_canvas(raw_hole, f"hole {k + 1}"))

        # --- geometry validation: self-intersection is a hard reject ---
        if not self.procedural_gen._is_valid_polygon(points):
            raise ValueError(
                f"IMPORT: '{rel_path}' is self-intersecting - not imported"
            )
        if holes:
            from src.core.hollow import validate_rings
            reason = validate_rings(points, holes)
            if reason:
                raise ValueError(f"IMPORT: '{rel_path}' has invalid holes ({reason}) - not imported")
        
        # --- build and place on the active canvas ---
        shape_name = Path(rel_path).stem
        shapes = self.get_active_shapes()
        where = self.active_canvas_name
        if where == 'MAIN' and len(self.main_layers.layers) > 1:
            where = f"MAIN layer '{self.main_layers.active}'"
        source_note = (f"from {filepath} (source {source_w:g}x{source_h:g}, "
                       f"scale {scale:g})")

        # Same name already here: a re-export of the same PaintScan shape.
        # The outline is replaced in place, so style, zorder, layer and
        # group membership stay as they were.
        existing = shapes.get(shape_name)
        if existing is not None:
            if not isinstance(existing, Polygon):
                raise ValueError(
                    f"IMPORT: '{shape_name}' on {where} is a {existing.attrs['type']}, "
                    f"not a polygon - RENAME or DELETE it first"
                )
            existing.attrs['geometry']['points'] = points
            existing._set_holes(holes)
            # A pre-HOLLOW outline belongs to the old shape
            existing.attrs.pop('hollow', None)
            existing.add_history('IMPORT', command_text)
            self._sync_active_canvas()
            return (
                f"Replaced '{shape_name}' on {where} with {len(points)} points"
                + (f" and {len(holes)} hole(s)" if holes else "")
                + f" {source_note} (style and zorder kept)"
            )

        polygon = Polygon(shape_name, points, holes or None)
        polygon.add_history('IMPORT', command_text)
        
        polygon.canonical_name = shape_name
        self.active_canvas.add_shape(polygon)
        shapes[shape_name] = polygon
        
        return (
            f"Imported {len(points)} points"
            + (f" and {len(holes)} hole(s)" if holes else "")
            + f" {source_note} as '{shape_name}' on {where}"
        )
    
    def _execute_save_project(self, cmd_dict, command_text):
        """Execute SAVE_PROJECT command - save entire session"""
        filename = cmd_dict['filename']
        filepath = self.projects_dir / filename
        
        # Build project data
        project_data = {
            'version': '1.0',
            'created': datetime.now().isoformat(),
            'wip_shapes': {name: self._serialize_shape(shape) 
                          for name, shape in self.wip_shapes.items()},
            'main_layers': {
                'active': self.main_layers.active,
                'layers': [
                    {
                        'name': layer.name,
                        'visible': layer.visible,
                        'locked': layer.locked,
                        'style': layer.style,
                        'gray': layer.gray,
                        'shapes': {name: self._serialize_shape(shape)
                                   for name, shape in layer.shapes.items()},
                    }
                    for layer in self.main_layers.layers
                ],
            },
            'stash': {name: self._serialize_shape(shape) 
                     for name, shape in self.stash.items()},
            'canvas_settings': {
                'show_grid': self.wip_canvas.show_grid,
                'grid_spacing': self.wip_canvas.grid_spacing,
                'grid_unit': self.wip_canvas.grid_unit,
                'show_rulers': self.wip_canvas.show_rulers,
                'viewport': list(self.wip_canvas.viewport) if self.wip_canvas.viewport else None,
                'viewport_size': (list(self.wip_canvas.viewport_size)
                                  if self.wip_canvas.viewport_size else None),
                'ticks': self.wip_canvas.ticks,
                'show_ticks': self.wip_canvas.show_ticks,
                'markers': self.wip_canvas.markers,
            },
            'active_canvas': self.active_canvas_name
        }
        
        # Save to file
        with open(filepath, 'w') as f:
            json.dump(project_data, f, indent=2)
        
        return f"Saved project to {filepath}"
    
    def _execute_load_project(self, cmd_dict, command_text):
        """Execute LOAD_PROJECT command - load entire session"""
        filename = cmd_dict['filename']
        filepath = self.projects_dir / filename
        
        if not filepath.exists():
            raise ValueError(f"Project file not found: {filepath}")
        
        # Load project data
        with open(filepath, 'r') as f:
            project_data = json.load(f)
        
        # Clear current state
        self.wip_shapes.clear()
        self.main_layers.reset()
        self.stash.clear()
        self.wip_canvas.clear()
        self.main_canvas.clear()
        
        # Restore WIP shapes
        for name, shape_data in project_data['wip_shapes'].items():
            self.wip_shapes[name] = self._deserialize_shape(shape_data)
        self._relink_group_members(self.wip_shapes)
        for shape in self.wip_shapes.values():
            self.wip_canvas.add_shape(shape)
        
        # Restore MAIN layers (a project saved before layers: all in 'base')
        saved_layers = project_data.get('main_layers')
        if saved_layers:
            layers = []
            for data in saved_layers['layers']:
                layer = Layer(data['name'])
                layer.visible = data.get('visible', True)
                layer.locked = data.get('locked', False)
                layer.style = data.get('style', 'ASIS')
                layer.gray = data.get('gray', layer.gray)
                for name, shape_data in data.get('shapes', {}).items():
                    layer.shapes[name] = self._deserialize_shape(shape_data)
                self._relink_group_members(layer.shapes)
                layers.append(layer)
            if layers:
                self.main_layers.layers = layers
                active = saved_layers.get('active')
                self.main_layers.active = (active if self.main_layers.find(active)
                                           else layers[-1].name)
        else:
            base = self.main_layers.active_layer
            for name, shape_data in project_data.get('main_shapes', {}).items():
                base.shapes[name] = self._deserialize_shape(shape_data)
            self._relink_group_members(base.shapes)
        for shape in self.main_layers.all_shapes():
            self.main_canvas.add_shape(shape)
        self.main_canvas.sync_shapes(None)
        
        # Restore stash
        for name, shape_data in project_data['stash'].items():
            self.stash[name] = self._deserialize_shape(shape_data)
        self._relink_group_members(self.stash)
        
        # Restore canvas settings
        settings = project_data.get('canvas_settings', {})
        # (older projects have no viewport/ticks keys - defaults apply)
        spacing = float(settings.get('grid_spacing', config.canvas.grid_spacing))
        viewport = settings.get('viewport')
        vp_size = settings.get('viewport_size')
        ticks = settings.get('ticks')
        for c in (self.wip_canvas, self.main_canvas):
            c.show_grid = settings.get('show_grid', True)
            c.show_rulers = settings.get('show_rulers', True)
            c.grid_spacing = spacing
            c.grid_unit = settings.get('grid_unit', 'px')
            c.viewport = tuple(viewport) if viewport else None
            c.viewport_size = tuple(vp_size) if vp_size else None
            c.ticks = dict(ticks) if ticks else None
            c.show_ticks = settings.get('show_ticks', True)
            c.markers = settings.get('markers')
            c.redraw()
        
        # Restore active canvas
        active = project_data.get('active_canvas', 'WIP')
        if active == 'MAIN':
            self.active_canvas = self.main_canvas
            self.active_canvas_name = 'MAIN'
        else:
            self.active_canvas = self.wip_canvas
            self.active_canvas_name = 'WIP'
        
        # Redraw both canvases
        self.wip_canvas.redraw()
        self.main_canvas.redraw()
        
        wip_count = len(self.wip_shapes)
        main_count = len(self.main_layers.all_shapes())
        layer_count = len(self.main_layers.layers)
        layers = f" in {layer_count} layers" if layer_count > 1 else ""
        stash_count = len(self.stash)
        
        return f"Loaded project from {filepath} (WIP: {wip_count}, MAIN: {main_count}{layers}, Stash: {stash_count})"
    
    def _execute_run(self, cmd_dict, command_text):
        """Execute RUN command - routes to text or JSON handlers"""
        scriptfile = cmd_dict['scriptfile']
        filepath = self.scripts_dir / scriptfile
        
        if not filepath.exists():
            raise ValueError(f"Script file not found: {filepath}")
        
        
        # Route based on file extension
        if scriptfile.endswith('.txt'):
            # Plain text file - execute line by line
            label = cmd_dict.get('executable')
            return self._execute_run_text(scriptfile, label)
        
        elif scriptfile.endswith('.json'):
            # JSON template file
            section_name = cmd_dict.get('executable')  # May be None
            return self._execute_run_json(scriptfile, section_name)
        
        else:
            # Unknown extension - try to detect format by content
            try:
                with open(filepath, 'r') as f:
                    first_char = f.read(1)
                
                if first_char == '[' or first_char == '{':
                    # Looks like JSON
                    section_name = cmd_dict.get('executable')
                    return self._execute_run_json(scriptfile, section_name)
                else:
                    # Treat as text
                    return self._execute_run_text(scriptfile)
                    
            except Exception as e:
                raise ValueError(f"Could not determine format of {scriptfile}: {e}")

    def _execute_run_text(self, scriptfile, label=None):
        """Execute plain text script file, optionally jumping to a labeled section
        
        Args:
            scriptfile: Name of script file (e.g., 'test.txt')
            label: Optional label to jump to (e.g., 'test2')
            
        File format:
            @label_name       # Label marker (line must start with @)
            command1          # Commands for this section
            command2
            EOF               # End of section marker
            
            @another_label
            command3
            EOF
            
        If no label specified: Executes from start until first EOF or end of file
        If label specified: Executes only that labeled section
        """
        filepath = self.scripts_dir / scriptfile
        
        with open(filepath, 'r') as f:
            lines = f.readlines()
        
        # Parse file into sections
        sections = self._parse_text_sections(lines)
        
        if label:
            # Execute specific labeled section
            if label not in sections:
                available = list(sections.keys())
                raise ValueError(
                    f"Label '{label}' not found in {scriptfile}\n"
                    f"Available labels: {', '.join(available) if available else '(none)'}\n"
                    f"Use: RUN {scriptfile} <label>"
                )
            
            commands = sections[label]
            section_desc = f"section '{label}'"
        else:
            # Execute default section (unlabeled commands or first section)
            if '' in sections:
                # There are unlabeled commands at the start
                commands = sections['']
                section_desc = "unlabeled section"
            elif sections:
                # Use first labeled section
                first_label = list(sections.keys())[0]
                commands = sections[first_label]
                section_desc = f"section '{first_label}' (first section)"
            else:
                return f"Script '{scriptfile}' contains no commands"
        
        # Execute commands
        results = []
        for i, cmd in enumerate(commands, 1):
            try:
                result = self.execute(cmd)
                results.append(f"  [{i}] {cmd[:60]}{'...' if len(cmd) > 60 else ''} -> {result}")
            except Exception as e:
                results.append(f"  [{i}] {cmd[:60]}{'...' if len(cmd) > 60 else ''} -> ERROR: {str(e)}")
        
        header = f"Executed {len(commands)} commands from '{scriptfile}' ({section_desc}):"
        return header + "\n" + "\n".join(results)

    def _execute_run_json(self, scriptfile, section_name=None):
        """Execute RUN command with JSON script file.
        
        Handles two JSON formats:
        - Executables format: top-level 'executables' key -> routes through TemplateExecutor
        - Sections format: top-level keys are sections with 'commands' arrays
        """
        filepath = self.scripts_dir / scriptfile
        
        if not filepath.exists():
            raise ValueError(f"Script file not found: {filepath}")
        
        json_data = self._load_json_file(filepath)
        
        # Executables-format files have a top-level 'executables' key.
        if 'executables' in json_data:
            executable_name = section_name
            if executable_name is None:
                available = ', '.join(json_data['executables'].keys())
                raise ValueError(
                    f"'{scriptfile}' is an executables-format script. "
                    f"Specify an executable name.\n"
                    f"Usage: RUN {scriptfile} <executable_name>\n"
                    f"Available: {available}"
                )
            results = self.template_executor.execute_script(
                filepath, executable_name, batch_mode=False
            )
            header = f"RUN {scriptfile} [{executable_name}]"
            return header + "\n" + "\n".join(results)
        
        # Sections format (original behaviour)
        section_data, actual_section_name = self._select_section(json_data, section_name, scriptfile)
        self._validate_section(section_data, actual_section_name)
        commands = section_data['commands']
        results = []
        results.append(f"Running section '{actual_section_name}' from {scriptfile}")
        if 'description' in section_data:
            results.append(f"Description: {section_data['description']}")
        results.append("")
        for i, cmd in enumerate(commands, 1):
            try:
                if isinstance(cmd, str):
                    result = self.execute(cmd)
                    results.append(f"  [{i}] {cmd} -> {result}")
                elif isinstance(cmd, dict):
                    cmd_display = self._format_structured_command(cmd)
                    result = self._execute_structured_command(cmd)
                    results.append(f"  [{i}] {cmd_display} -> {result}")
                else:
                    results.append(f"  [{i}] ERROR: Command must be string or dict, got {type(cmd).__name__}")
            except Exception as e:
                if isinstance(cmd, str):
                    results.append(f"  [{i}] {cmd} -> ERROR: {str(e)}")
                else:
                    cmd_display = self._format_structured_command(cmd)
                    results.append(f"  [{i}] {cmd_display} -> ERROR: {str(e)}")
        return "\n".join(results)

    def _execute_batch(self, cmd_dict, command_text):
        """Execute BATCH command - supports templated executables with randomization"""
        count = cmd_dict['count']
        scriptfile = cmd_dict['scriptfile']
        output_prefix = cmd_dict['output_prefix']
        target_canvas = cmd_dict['target_canvas']
        executable_name = cmd_dict.get('executable')
        
        filepath = self.scripts_dir / scriptfile
        
        if not filepath.exists():
            raise ValueError(f"Script file not found: {filepath}")
        
        # Check if this is templated script
        with open(filepath, 'r') as f:
            first_char = f.read(1)
        
        if first_char == '{':
            # Templated format
            if not executable_name:
                raise ValueError(
                    f"Script {scriptfile} uses template format.\n"
                    f"Specify executable: BATCH <count> {scriptfile} <executable_name> <prefix>"
                )
            
            store_shapes = cmd_dict.get('store_shapes', False)
            return self._execute_batch_templated(
                count, filepath, executable_name, output_prefix, target_canvas,
                store_shapes=store_shapes, command_text=command_text,
                on_shape=cmd_dict.get('on_shape')
            )
        else:
            if cmd_dict.get('on_shape'):
                raise ValueError("BATCH ON needs a templated (JSON) script")
            # Old format - existing behavior
            return self._execute_batch_legacy(
                count, filepath, output_prefix, target_canvas
            )

    def _execute_batch_templated(self, count, filepath, executable_name,
                                output_prefix, target_canvas, store_shapes=False,
                                command_text=None, on_shape=None):
        """Execute BATCH with templated script

        Supports:
        - Single executable: BATCH 100 script.json exec1 prefix
        - Multiple executables: BATCH 100 script.json exec1,exec2,exec3 prefix
        - All executables: BATCH 100 script.json --ALL prefix
        - ON <shape>: every image starts from a copy of that shape as it was
          when BATCH started (see _resolve_on_shape); templates get its name
          as ${on}. The target canvas is put back as it was afterwards.
        """
        # Load script to get executables
        import json
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        executables = data.get('executables', {})
        if not executables:
            raise ValueError(f"No executables found in {filepath}")
        
        # Determine which executables to run (copied from execute_script logic)
        if executable_name is None or executable_name == '--ALL':
            exec_names = list(executables.keys())
        elif ',' in executable_name:
            # Multiple executables specified
            exec_names = [n.strip() for n in executable_name.split(',')]
        else:
            exec_names = [executable_name]
        
        # Validate all executables exist before starting
        for name in exec_names:
            if name not in executables:
                available = ', '.join(executables.keys())
                raise ValueError(
                    f"Executable '{name}' not found in {filepath}\n"
                    f"Available: {available}"
                )
        
        on = None
        if on_shape:
            for name in exec_names:
                if executables[name].get('source_shape'):
                    raise ValueError(
                        f"BATCH ON can't be used with executable '{name}': it has a "
                        f"source_shape (DERIVE), which loads its own starting shape")
            # Resolved before switching: a canvas shape is looked up on the
            # canvas the user is working on
            on = self._resolve_on_shape(on_shape)

        # Switch to target canvas
        original_canvas = self.active_canvas_name
        if target_canvas != original_canvas:
            self.execute(f"SWITCH {target_canvas}")

        save_canvas = self.wip_canvas if target_canvas == 'WIP' else self.main_canvas
        target_shapes = self.wip_shapes if target_canvas == 'WIP' else self.main_shapes

        results = []

        # ON: set the target canvas aside (restored at the end) and tell the
        # templates which shape to work on
        kept_shapes = None
        if on:
            kept_shapes = dict(target_shapes)
            self._clear_batch_canvas(target_shapes, save_canvas)
            self.template_executor.context_params = {'on': on['name']}
        try:
            successful = self._run_batch_executables(
                count, filepath, data, executables, exec_names, output_prefix,
                target_canvas, save_canvas, target_shapes, store_shapes,
                command_text, on, results)
        finally:
            if on:
                self.template_executor.context_params = {}
                self._clear_batch_canvas(target_shapes, save_canvas)
                target_shapes.update(kept_shapes)
                self._sync_active_canvas()

        # Switch back to original canvas
        if target_canvas != original_canvas:
            self.execute(f"SWITCH {original_canvas}")

        # Build summary — always include any error lines
        if len(exec_names) > 1:
            total_expected = count * len(exec_names)
            summary = f"BATCH completed: {successful}/{total_expected} successful across {len(exec_names)} executables"
        else:
            summary = f"BATCH completed: {successful}/{count} successful"
        if on:
            summary += f" (each image from '{on['name']}', {on['from']})"

        if results:
            return summary + "\n" + "\n".join(results)
        return summary

    def _run_batch_executables(self, count, filepath, data, executables, exec_names,
                               output_prefix, target_canvas, save_canvas, target_shapes,
                               store_shapes, command_text, on, results):
        """The image loop of a templated BATCH, run on the target canvas.
        Appends error/log lines to results; returns the number of good images."""
        import json
        successful = 0
        # Outer loop over executables
        for exec_name in exec_names:
            executable = executables[exec_name]
            
            # Add executable name to prefix if running multiple
            if len(exec_names) > 1:
                exec_prefix = f"{output_prefix}_{exec_name}"
            else:
                exec_prefix = output_prefix
            
            # Inner loop over iterations
            output_dir = Path(config.paths.output) / Path(exec_prefix).parent
            start_i = self._scan_batch_start(output_dir, Path(exec_prefix).name)
            run_images = []
            for i in range(start_i, start_i + count):
                # Seed each image so it can be regenerated from the run log
                seed = random.SystemRandom().getrandbits(32)
                random.seed(seed)
                image = {'index': i, 'seed': seed}
                run_images.append(image)
                self.template_executor.trace = []
                try:
                    # Generate randomization values for this iteration
                    randomization = self.template_executor.generate_randomization(executable)
                    image['draws'] = randomization
                    self._batch_index = f"{i:04d}"
                    self._current_exec_name = exec_name
                    self._current_output_prefix = exec_prefix

                    # ON: start from a fresh copy of the base shape (a
                    # failed image may have left shapes behind)
                    if on:
                        self._clear_batch_canvas(target_shapes, save_canvas)
                        self._place_on_shape(on, command_text)

                    # DERIVE: load source shape before executing if specified
                    source_shape = executable.get('source_shape')
                    if source_shape:
                        self._derive_seed_points = None
                        self._derive_source_name = None
                        self.template_executor._load_source_shape(source_shape)

                    # Execute the script with randomization
                    self.template_executor.execute_script(
                        filepath, exec_name,
                        batch_mode=True,
                        randomization_values=randomization
                    )
                    
                    # Save output PNG
                    output_file = output_dir / f"{Path(exec_prefix).name}_{i:04d}.png"
                    output_file.parent.mkdir(parents=True, exist_ok=True)
                    save_canvas.save(str(output_file), ticks=False)
                    self._batch_index = None
                    image['png'] = output_file.name
                    successful += 1
                    
                    # Optionally store shapes under the PNG base name
                    if store_shapes:
                        output_base = output_file.relative_to(config.paths.output).with_suffix('')
                        shapes_on_canvas = list(
                            self.wip_shapes.values() if target_canvas == 'WIP'
                            else self.main_shapes.values()
                        )
                        for shape in shapes_on_canvas:
                            if len(shapes_on_canvas) == 1:
                                store_name = output_base
                            else:
                                store_name = Path(f"{output_base}_{shape.name}")
                            shape_data = self._serialize_shape(shape)
                            shape_data['name'] = str(store_name)
                            filepath_out = self.project_store_dir / f"{store_name}.json"
                            filepath_out.parent.mkdir(parents=True, exist_ok=True)
                            with open(filepath_out, 'w') as f:
                                json.dump(shape_data, f, indent=2)
                    
                    # Clear for next iteration
                    if target_canvas == 'WIP':
                        self.wip_shapes.clear()
                    else:
                        self.main_shapes.clear()
                    save_canvas.clear()
                    self._sync_active_canvas()

                    # Clear transient DERIVE state
                    self._derive_seed_points = None
                    self._derive_source_name = None
                    self._current_exec_name = None
                    self._current_output_prefix = None
                    
                except Exception as e:
                    import traceback
                    image['error'] = str(e)
                    results.append(f"  [{exec_name}] Iteration {i} FAILED: {e}")
                    results.append(f"    Detail: {traceback.format_exc().strip().splitlines()[-1]}")
                finally:
                    image['steps'] = self.template_executor.trace
                    self.template_executor.trace = None

            run_id = self._log_batch_run(
                output_dir, command_text, filepath, data, exec_name,
                executable, exec_prefix, run_images, on=on
            )
            results.append(f"  [{exec_name}] logged as {run_id}")
        return successful

    def _resolve_on_shape(self, name):
        """Snapshot the base shape for BATCH ON.

        Looks on the active canvas first, then in the project store and the
        global library (as LOAD does). Groups come with their members.
        Returns {'name': name on the canvas, 'from': where it was found,
        'shape': serialized shape (JSON-safe, as STORE writes it)}.
        """
        shapes = self.get_active_shapes()
        if name in shapes:
            data = self._serialize_for_store(shapes[name])
            source = f"{self.active_canvas_name} canvas"
            canvas_name = name
        else:
            filepath = self.project_store_dir / f"{name}.json"
            source = "project store"
            if not filepath.exists():
                filepath = self.global_store_dir / f"{name}.json"
                source = "global library"
            if not filepath.exists():
                raise ValueError(
                    f"BATCH ON: '{name}' is not on the {self.active_canvas_name} canvas "
                    f"or in the project store or global library")
            with open(filepath, 'r') as f:
                data = json.load(f)
            if 'composition_id' in data:
                raise ValueError(f"BATCH ON: '{name}' is a composition, not a shape")
            if data.get('type') == 'ShapeGroup' and 'member_shapes' not in data:
                raise ValueError(
                    f"BATCH ON: stored group '{name}' was saved without its member "
                    f"shapes; LOAD its members, GROUP them and STORE it again")
            canvas_name = re.split(r'[\\/]', name)[-1]
            source = f"{source}: {name}"
        # Through JSON so the copies placed now and by REGEN (from the run
        # log) are built from exactly the same data
        data = json.loads(json.dumps(data, default=list))
        return {'name': canvas_name, 'from': source, 'shape': data}

    def _place_on_shape(self, on, command_text):
        """Put a fresh copy of the BATCH ON base shape on the active canvas"""
        data = copy.deepcopy(on['shape'])
        shapes = self.get_active_shapes()
        if data.get('type') == 'ShapeGroup':
            self._place_stored_group(data, on['name'], shapes, command_text)
            self._sync_active_canvas()
        else:
            shape = self._deserialize_shape(data)
            shape.add_history('BATCH ON', command_text)
            self._add_named_shape(shape, on['name'], shapes)

    def _clear_batch_canvas(self, target_shapes, save_canvas):
        """Empty the BATCH target canvas (registry and drawing)"""
        target_shapes.clear()
        save_canvas.clear()
        self._sync_active_canvas()

    def _log_batch_run(self, output_dir, command_text, filepath, script_data,
                       exec_name, executable, exec_prefix, images, on=None):
        """Append this executable's BATCH run to output_dir/runs.jsonl; return the run id"""
        template_names = []
        for image in images:
            for step in image.get('steps') or []:
                if step['template'] not in template_names:
                    template_names.append(step['template'])
        record = {
            'command': command_text,
            'git': run_log.git_info(),
            'script': Path(filepath).name,
            'executable': exec_name,
            'prefix': exec_prefix,
            'global_params': script_data.get('global_params', {}),
            'exec_spec': executable,
            'templates': {
                name: self.template_library.get_template(name)
                for name in template_names
            },
            'note': None,
            'images': images,
        }
        if on:
            record['on'] = on
        log_path = Path(output_dir) / run_log.LOG_NAME
        try:
            run_id = run_log.append_run(log_path, record)
        except OSError as e:
            return f"(not logged: {e})"
        self._last_run_log = log_path
        return run_id

    def _execute_regen(self, cmd_dict, command_text):
        """REGEN <output path> [AS <name>] - rebuild a BATCH image's shapes from its run log.

        Looks up the image in <output>/<folder>/runs.jsonl, then reruns it exactly
        as BATCH did: the logged executable and templates (not the current script),
        the image seed, the draws, the commands. It runs on a private executor so
        the template's shape names can't clash with shapes on the canvas. The
        result is checked against the logged draws and commands and the saved PNG;
        a mismatch is reported but the shapes are still placed.
        """
        import tempfile
        from src.core.canvas import Canvas
        from PIL import Image, ImageChops

        rel = Path(re.sub(r'\.png$', '', cmd_dict['path'], flags=re.IGNORECASE))
        png_name = rel.name + '.png'
        output_dir = Path(config.paths.output) / rel.parent
        log_path = output_dir / run_log.LOG_NAME
        if not log_path.exists():
            raise ValueError(f"REGEN: no run log at {log_path}")
        run, image, matches = run_log.find_image(log_path, png_name)
        if image is None:
            raise ValueError(f"REGEN: {png_name} not found in {log_path}")

        exec_name, executable = run['executable'], run['exec_spec']
        try:
            target = self.parser.parse(run.get('command') or '').get('target_canvas', 'MAIN')
        except Exception:
            target = 'MAIN'

        # Private executor: same code, logged templates, empty canvases
        sub = CommandExecutor(Canvas(), Canvas())
        sub.template_library.templates.update(run.get('templates') or {})
        if target != sub.active_canvas_name:
            sub.execute(f"SWITCH {target}")
        sub.template_executor.trace = []
        on = run.get('on')
        if on:
            sub.template_executor.context_params = {'on': on['name']}

        # Same sequence as one BATCH iteration; leave the session's random stream as it was
        state = random.getstate()
        try:
            random.seed(image['seed'])
            draws = sub.template_executor.generate_randomization(executable)
            sub._batch_index = f"{image['index']:04d}"
            sub._current_exec_name = exec_name
            sub._current_output_prefix = run.get('prefix')
            if on:
                sub._place_on_shape(on, command_text)
            if executable.get('source_shape'):
                sub.template_executor._load_source_shape(executable['source_shape'])
            sub.template_executor._execute_one(
                exec_name, executable, run.get('global_params', {}), True, draws)
        finally:
            random.setstate(state)

        # Check against the log and the saved PNG
        def as_logged(value):
            return json.loads(json.dumps(value, default=str))
        problems = []
        if matches > 1:
            problems.append(f"{png_name} appears {matches} times in the log; used the latest ({run['run']})")
        if as_logged(draws) != image.get('draws'):
            problems.append("draws differ from the log")
        logged_cmds = [c for step in image.get('steps') or [] for c in step['commands']]
        new_cmds = [c for step in sub.template_executor.trace for c in step['commands']]
        if as_logged(new_cmds) != logged_cmds:
            problems.append("resolved commands differ from the log")
        original_png = output_dir / png_name
        if not original_png.exists():
            problems.append(f"saved PNG {original_png} not found, image not compared")
        else:
            save_canvas = sub.wip_canvas if target == 'WIP' else sub.main_canvas
            fd, tmp = tempfile.mkstemp(suffix='.png')
            os.close(fd)
            try:
                save_canvas.save(tmp, ticks=False)
                with Image.open(original_png) as a, Image.open(tmp) as b:
                    a, b = a.convert('RGB'), b.convert('RGB')
                    if a.size != b.size or ImageChops.difference(a, b).getbbox() is not None:
                        problems.append("image differs from the saved PNG")
            finally:
                os.remove(tmp)

        # Copy the shapes onto the active canvas, first under the name, the rest suffixed
        new_shapes = list((sub.wip_shapes if target == 'WIP' else sub.main_shapes).values())
        if not new_shapes:
            raise ValueError(f"REGEN: {run['run']} image {png_name} produced no shapes")
        name = cmd_dict.get('as_name') or rel.name
        shapes = self.get_active_shapes()
        placed = []
        for made in new_shapes:
            shape = self._deserialize_shape(sub._serialize_shape(made))
            shape.add_history('REGEN', command_text)
            placed.append(self._add_named_shape(shape, name, shapes))

        lines = [f"Regenerated {rel.as_posix()} ({run['run']}, seed {image['seed']}) "
                 f"as {', '.join(repr(p) for p in placed)} on {self.active_canvas_name}"]
        if problems:
            lines.append("WARNING: not an exact match to the batch image:")
            lines.extend(f"  - {p}" for p in problems)
        else:
            lines.append("Exact match: draws, commands and image")
        return '\n'.join(lines)

    def _execute_log(self, cmd_dict, command_text):
        """Execute LOG command - run log analysis (tools/runlog.py) into the log panel"""
        import webbrowser
        from tools import runlog

        sub = cmd_dict['subcommand']
        args = list(cmd_dict['args'])
        if self._last_run_log and not {'-d', '--dir'} & set(args):
            args = ['-d', str(self._last_run_log)] + args
        try:
            text = runlog.run_command([sub] + args)
        except SystemExit as e:
            raise ValueError(str(e))

        if sub == 'report' and text.startswith('Report written to '):
            webbrowser.open(Path(text[len('Report written to '):]).resolve().as_uri())
        for line in text.splitlines():
            self._emit(line)
        return None

    def _execute_note(self, cmd_dict, command_text):
        """Execute NOTE command - attach a note to the last (or given) BATCH run"""
        from tools import runlog

        try:
            log_path = self._last_run_log or runlog.find_log()
        except SystemExit as e:
            raise ValueError(str(e))
        run_id, previous = run_log.set_note(log_path, cmd_dict['run'], cmd_dict['text'])
        if previous:
            return f"Note on {run_id} replaced (was: {previous})"
        return f"Note added to {run_id}"

    def _emit(self, text):
        """Write one line to the UI log panel, or stdout when there is no UI"""
        if hasattr(self, 'ui_instance') and self.ui_instance:
            self.ui_instance._log_output(text)
        else:
            print(text)

    def _execute_batch_legacy(self, count, filepath, output_prefix, target_canvas):
        """Execute BATCH with old-style script (existing behavior)"""
        # This is the original BATCH implementation for backwards compatibility
        with open(filepath, 'r') as f:
            lines = f.readlines()
        
        commands = []
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            if line and not line.startswith('#'):
                commands.append((line_num, line))
        
        if not commands:
            raise ValueError(f"Script '{filepath}' contains no commands")
        
        original_canvas = self.active_canvas_name
        if target_canvas != original_canvas:
            self.execute(f"SWITCH {target_canvas}")
        
        save_canvas = self.wip_canvas if target_canvas == 'WIP' else self.main_canvas
        
        results = []
        successful = 0
        
        output_dir = Path(config.paths.output) / Path(output_prefix).parent
        start_i = self._scan_batch_start(output_dir, Path(output_prefix).name)
        for i in range(start_i, start_i + count):
            try:
                self._batch_index = f"{i:04d}"
                for line_num, cmd in commands:
                    try:
                        self.execute(cmd)
                    except Exception as e:
                        half_point = len(commands) // 2
                        if half_point > 0:
                            recovery_idx = random.randint(0, half_point - 1)
                            recovery_line_num, recovery_cmd = commands[recovery_idx]
                            for j in range(recovery_idx, len(commands)):
                                try:
                                    _, cmd_to_run = commands[j]
                                    self.execute(cmd_to_run)
                                except:
                                    pass
                
                output_path = output_dir / f"{Path(output_prefix).name}_{i:04d}.png"
                output_path.parent.mkdir(parents=True, exist_ok=True)
                save_canvas.save(str(output_path), ticks=False)
                self._batch_index = None
                
                successful += 1
                results.append(f"  [{i}/{count}] Generated {output_path}")
                
            except Exception as e:
                results.append(f"  [{i}/{count}] FAILED: {str(e)}")
        
        if target_canvas != original_canvas:
            self.execute(f"SWITCH {original_canvas}")
        
        summary = f"BATCH complete: {successful}/{count} successful\n" + "\n".join(results)
        return summary


    def _execute_batch_json(self, count, scriptfile, section_name, output_prefix, target_canvas):
        """Execute BATCH command with JSON script file"""
        filepath = self.scripts_dir / scriptfile
        
        if not filepath.exists():
            raise ValueError(f"Script file not found: {filepath}")
        
        # Section name is required for JSON batch
        if not section_name:
            raise ValueError(f"Section name required for BATCH with JSON files")
        
        # Load and validate JSON file
        json_data = self._load_json_file(filepath)
        
        # Select section
        section_data, actual_section_name = self._select_section(json_data, section_name, scriptfile)
        
        # Validate section
        self._validate_section(section_data, actual_section_name)
        
        # Switch to target canvas for the batch
        original_canvas = self.active_canvas_name
        if target_canvas != original_canvas:
            self.execute(f"SWITCH {target_canvas}")
        
        # Get the canvas to save from
        if target_canvas == 'WIP':
            save_canvas = self.wip_canvas
        else:
            save_canvas = self.main_canvas
        
        # Execute batch iterations
        commands = section_data['commands']
        results = []
        successful = 0
        
        results.append(f"Running section '{actual_section_name}' from {scriptfile} ({count} iterations)")
        
        if 'description' in section_data:
            results.append(f"Description: {section_data['description']}")
        
        results.append("")
        
        output_dir = Path(config.paths.output) / Path(output_prefix).parent
        start_i = self._scan_batch_start(output_dir, Path(output_prefix).name)
        for i in range(start_i, start_i + count):
            try:
                self._batch_index = f"{i:04d}"
                # Execute all commands in section (string or dict)
                for cmd in commands:
                    try:
                        if isinstance(cmd, str):
                            self.execute(cmd)
                        elif isinstance(cmd, dict):
                            self._execute_structured_command(cmd)
                    except Exception as e:
                        # On error: randomly branch to a line in first 50% of script
                        half_point = len(commands) // 2
                        if half_point > 0:
                            recovery_idx = random.randint(0, half_point - 1)
                            
                            # Continue from there
                            for j in range(recovery_idx, len(commands)):
                                try:
                                    cmd_to_run = commands[j]
                                    if isinstance(cmd_to_run, str):
                                        self.execute(cmd_to_run)
                                    else:
                                        self._execute_structured_command(cmd_to_run)
                                except:
                                    pass  # Best effort recovery
                        # If recovery fails or not possible, just continue with save
                
                # Save the current state
                output_path = output_dir / f"{Path(output_prefix).name}_{i:04d}.png"
                output_path.parent.mkdir(parents=True, exist_ok=True)
                save_canvas.save(str(output_path), ticks=False)
                self._batch_index = None
                
                successful += 1
                results.append(f"  [{i}/{count}] Generated {str(output_path)}")
                
            except Exception as e:
                results.append(f"  [{i}/{count}] FAILED: {str(e)}")
        
        # Restore original canvas if changed
        if target_canvas != original_canvas:
            self.execute(f"SWITCH {original_canvas}")
        
        summary = f"\nBATCH complete: {successful}/{count} successful"
        return "\n".join(results) + summary

    def _load_json_file(self, filepath):
        """Load and parse JSON file with basic validation"""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {filepath.name}: {str(e)}")
        
        # Validate top level structure
        if not isinstance(data, dict):
            raise ValueError(f"JSON file must contain a dictionary at top level")
        
        if len(data) == 0:
            raise ValueError(f"JSON file contains no sections")
        
        return data

    def _select_section(self, json_data, section_name, scriptfile):
        """Select a section from JSON data
        
        Args:
            json_data: Loaded JSON dictionary
            section_name: Name of section to select (None for auto-select)
            scriptfile: Name of script file (for error messages)
            
        Returns:
            Tuple of (section_data, actual_section_name)
        """
        available_sections = list(json_data.keys())
        
        # If no section specified
        if section_name is None:
            if len(available_sections) == 1:
                # Auto-run single section
                section_name = available_sections[0]
                return json_data[section_name], section_name
            else:
                # Multiple sections - require explicit selection
                sections_list = "\n     - ".join(available_sections)
                raise ValueError(
                    f"Multiple sections found. Specify which to run.\n"
                    f"   Available sections:\n"
                    f"     - {sections_list}\n"
                    f"   Usage: RUN {scriptfile} <section_name>"
                )
        
        # Section name specified - validate it exists
        if section_name not in json_data:
            sections_list = "\n     - ".join(available_sections)
            raise ValueError(
                f"Section '{section_name}' not found in {scriptfile}\n"
                f"   Available sections:\n"
                f"     - {sections_list}"
            )
        
        return json_data[section_name], section_name

    def _validate_section(self, section_data, section_name):
        """Validate section structure (Phase 2: supports string and dict commands)
        
        Args:
            section_data: Section dictionary
            section_name: Name of section (for error messages)
        """
        if not isinstance(section_data, dict):
            raise ValueError(f"Section '{section_name}' must be a dictionary")
        
        # Check for required 'commands' key
        if 'commands' not in section_data:
            raise ValueError(f"Section '{section_name}' missing required 'commands' array")
        
        commands = section_data['commands']
        
        # Validate commands is an array
        if not isinstance(commands, list):
            raise ValueError(f"Section '{section_name}' - 'commands' must be an array")
        
        # Validate array is not empty
        if len(commands) == 0:
            raise ValueError(f"Section '{section_name}' has empty commands array")
        
        # Phase 2: Validate commands are strings or dicts
        for i, cmd in enumerate(commands):
            if not isinstance(cmd, (str, dict)):
                raise ValueError(
                    f"Section '{section_name}' - command {i+1} must be a string or dict "
                    f"(got {type(cmd).__name__})"
                )
            
            # If dict, validate basic structure
            if isinstance(cmd, dict):
                # Skip underscore fields (comments)
                if not any(k for k in cmd.keys() if not k.startswith('_')):
                    raise ValueError(
                        f"Section '{section_name}' - command {i+1} has only underscore fields "
                        f"(all fields ignored)"
                    )
                
                # Must have 'command' field
                if 'command' not in cmd:
                    raise ValueError(
                        f"Section '{section_name}' - command {i+1} (dict) missing 'command' field"
                    )

    def _resolve_collision(self, name, target_shapes):
        """Return a collision-free storage name for target_shapes dict.
        
        If name is free, returns it unchanged.
        If taken, appends _1, _2, ... until a free slot is found and logs it.
        Always sets shape.canonical_name at the call site — this method
        only computes the storage name.
        """
        if name not in target_shapes:
            return name
        counter = 1
        while True:
            candidate = f"{name}_{counter}"
            if candidate not in target_shapes:
                return candidate
            counter += 1

    def _find_by_canonical(self, canonical_name, shapes):
        """Return list of (storage_name, shape) whose canonical_name matches.
        
        Falls back to shape.name when canonical_name is not set (legacy shapes).
        """
        matches = []
        for storage_name, shape in shapes.items():
            if getattr(shape, 'canonical_name', shape.name) == canonical_name:
                matches.append((storage_name, shape))
        return matches

    def _get_shape(self, name, shapes):
        """Resolve a user-supplied name to (storage_name, shape).
        
        Fast path: direct key lookup.
        Slow path: canonical_name scan (handles redirected collision names).
        When multiple canonical matches exist, returns the most recently
        inserted one and logs the ambiguity.
        
        Raises ValueError if not found.
        """
        if name in shapes:
            return name, shapes[name]

        matches = self._find_by_canonical(name, shapes)
        if not matches:
            raise ValueError(f"Shape '{name}' not found")

        storage_name, shape = matches[-1]
        if len(matches) > 1:
            all_storage = ', '.join(sn for sn, _ in matches)
            # Surface via return value context — caller logs as needed
            # Returning most-recent (last inserted) match
            _ = f"Ambiguous canonical name '{name}' — matches: {all_storage}. Using '{storage_name}'."
        return storage_name, shape

    def _relink_group_members(self, registry):
        """Second pass after deserialization: convert ShapeGroup member
        name strings back into live Shape objects from the registry.

        _serialize_shape() flattens members to names; without this pass
        ShapeGroup.draw() receives strings and raises AttributeError.
        """
        missing = []
        for group_name, shape in registry.items():
            if not isinstance(shape, ShapeGroup):
                continue
            resolved = []
            for member in shape.attrs['geometry']['members']:
                if not isinstance(member, str):
                    resolved.append(member)
                    continue
                target = registry.get(member)
                if target is None:
                    missing.append(f"{group_name}:{member}")
                    continue
                target.attrs['relationships']['group'] = group_name
                resolved.append(target)
            shape.attrs['geometry']['members'] = resolved
        if missing:
            raise ValueError(
                "LOAD_PROJECT: unresolved group members — " + ", ".join(missing)
            )

    def _serialize_shape(self, shape):
        """Convert shape to JSON-serializable dict"""
        data = {
            'name': shape.name,
            'type': shape.attrs['type'],
            'attrs': {}
        }
        
        # Deep copy attrs to avoid modifying original
        attrs = copy.deepcopy(shape.attrs)
        
        # Handle geometry - convert ShapeGroup members to names only
        if isinstance(shape, ShapeGroup):
            members = attrs['geometry']['members']
            attrs['geometry']['members'] = [m.name for m in members]
        
        data['attrs'] = attrs
        # Persist canonical_name if set (runtime attribute, not in attrs)
        if hasattr(shape, 'canonical_name'):
            data['canonical_name'] = shape.canonical_name
        # Persist derived_from if set (DERIVE ancestry breadcrumb)
        if hasattr(shape, 'derived_from'):
            data['derived_from'] = shape.derived_from
        return data
    
    def _deserialize_shape(self, data):
        """Recreate shape from JSON data"""
        shape_type = data['type']
        name = data['name']
        attrs = data['attrs']
        geom = attrs['geometry']
        
        if shape_type == 'Line':
            shape = Line(name, tuple(geom['start']), tuple(geom['end']))
        elif shape_type == 'Polygon':
            points = [tuple(p) for p in geom['points']]
            shape = Polygon(name, points)
        elif shape_type == 'ShapeGroup':
            # For groups, we'll handle member reconstruction later
            # For now, create empty group (members will be linked in second pass)
            shape = ShapeGroup(name, [])
        else:
            raise ValueError(f"Unknown shape type: {shape_type}")
        
        # Restore attrs
        shape.attrs = attrs
        if shape_type == 'Polygon':
            # JSON stores points as lists - keep the in-memory tuple form
            geom['points'] = [tuple(p) for p in geom['points']]
            if geom.get('holes'):
                geom['holes'] = [[tuple(p) for p in hole] for hole in geom['holes']]

        # Restore canonical_name if present (set by collision resolver)
        if 'canonical_name' in data:
            shape.canonical_name = data['canonical_name']

        # Restore derived_from if present
        if 'derived_from' in data:
            shape.derived_from = data['derived_from']
        
        return shape
    
    def _execute_list(self, cmd_dict, command_text):
        """Execute LIST command - extended to include stores and PROC"""
        """Execute LIST command - extended to include EXECUTABLES"""
        target = cmd_dict['target']
        
        if target is None:
            target = self.active_canvas_name
        
        if target == 'EXECUTABLES':
            scriptfile = cmd_dict.get('scriptfile')
            if not scriptfile:
                raise ValueError("LIST EXECUTABLES requires scriptfile")
            
            filepath = self.scripts_dir / scriptfile
            if not filepath.exists():
                raise ValueError(f"Script file not found: {filepath}")
            
            return self.template_executor.list_executables(filepath)
        
        if target == 'WIP':
            shapes = self.wip_shapes
        elif target == 'MAIN':
            shapes = self.main_shapes
        elif target == 'STASH':
            shapes = self.stash
        elif target == 'STORE':
            return self._list_store(self.project_store_dir, "project store",
                                    cmd_dict.get('subdir'))
        elif target == 'GLOBAL':
            return self._list_store(self.global_store_dir, "global library",
                                    cmd_dict.get('subdir'))
        elif target == 'PROC':
            # List available procedural methods
            methods = self.procedural_gen.list_methods()
            return "Available procedural methods:\n  " + "\n  ".join(methods)
        elif target == 'ENHANCE':
            return self._list_enhance_methods()
        else:
            raise ValueError(f"Unknown LIST target: {target}")
        
        where = target
        if target == 'MAIN' and len(self.main_layers.layers) > 1:
            where = f"MAIN layer '{self.main_layers.active}'"
        if not shapes:
            return f"No shapes in {where}"
        
        shapes_info = []
        for name, shape in shapes.items():
            shape_type = shape.attrs['type']
            
            if isinstance(shape, ShapeGroup):
                member_count = len(shape.attrs['geometry']['members'])
                shapes_info.append(f"{name} (Group: {member_count} members)")
            else:
                group = shape.attrs['relationships']['group']
                if group:
                    shapes_info.append(f"{name} ({shape_type}, in group '{group}')")
                else:
                    shapes_info.append(f"{name} ({shape_type})")
        
        if target == 'MAIN' and where != 'MAIN':
            return f"{where} shapes:\n  " + "\n  ".join(shapes_info)
        if target in ['WIP', 'MAIN']:
            return f"{target} canvas shapes:\n  " + "\n  ".join(shapes_info)
        else:
            return f"Stash:\n  " + "\n  ".join(shapes_info)
    
    def _list_store(self, store_dir, store_name, subdir=None):
        """List the shapes and subfolders in a store directory (or a subfolder of it).

        Shapes are shown as the path LOAD takes, folders with a trailing '/'.
        """
        parts = [p for p in re.split(r'[\\/]', subdir or '') if p]
        if '..' in parts or re.match(r'^([\\/]|[A-Za-z]:)', subdir or ''):
            raise ValueError("LIST store path must be relative and may not contain '..'")
        rel = '/'.join(parts)
        where = f"{store_name} {rel}" if rel else store_name
        list_dir = store_dir.joinpath(*parts)
        if not list_dir.is_dir():
            raise ValueError(f"No folder '{rel}' in {store_name}")
        prefix = f"{rel}/" if rel else ''

        folders = sorted(p.name for p in list_dir.iterdir() if p.is_dir())
        json_files = sorted(list_dir.glob('*.json'))
        if not folders and not json_files:
            return f"No shapes in {where}"

        lines = [f"{prefix}{name}/" for name in folders]
        for filepath in json_files:
            try:
                with open(filepath, 'r') as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError):
                lines.append(f"{prefix}{filepath.stem} (unreadable)")
                continue
            if 'composition_id' in data:
                kind = "composition"
            elif data.get('type') == 'ShapeGroup':
                kind = f"Group: {len(data['attrs']['geometry']['members'])} members"
                if 'member_shapes' not in data:
                    kind += ", members not stored"
            else:
                kind = data.get('type', '?')
            lines.append(f"{prefix}{filepath.stem} ({kind})")

        counts = f"{len(json_files)} shapes"
        if folders:
            counts += f", {len(folders)} folders"
        return f"{where[0].upper()}{where[1:]} ({counts}):\n  " + "\n  ".join(lines)
    
    def _execute_proc(self, cmd_dict, command_text):
        """Execute PROC command - call procedural generation method"""
        method_name = cmd_dict['method']
        shape_name = cmd_dict['name']
        params = cmd_dict['params']
        
        # DERIVE: inject seed_points if a source shape was loaded this iteration
        seed_points = getattr(self, '_derive_seed_points', None)
        if seed_points is not None:
            params = dict(params)  # don't mutate original
            params['_seed_points'] = seed_points
            
        # Call procedural generator
        result = self.procedural_gen.call(method_name, shape_name, params)
        
        shapes = self.get_active_shapes()
        
        # Handle different return types
        if isinstance(result, list):
            # Multiple shapes - add each individually
            snapshot_count = 0
            final_shape = None
            
            for shape in result:
                canonical = shape.name
                storage_name = self._resolve_collision(canonical, shapes)
                shape.canonical_name = canonical
                if storage_name != canonical:
                    shape.name = storage_name
                    self._log_collision(canonical, storage_name, self.active_canvas_name)
                shapes[storage_name] = shape
                self.active_canvas.add_shape(shape)
                self._last_storage_name = storage_name
                
                # Track snapshots vs final
                if shape.attrs.get('procedure', {}).get('is_snapshot'):
                    snapshot_count += 1
                elif shape.attrs.get('procedure', {}).get('is_final'):
                    snapshot_count += 1
                    final_shape = shape
                else:
                    final_shape = shape
            
            if snapshot_count > 0:
                return (f"Created {shape_name} with {snapshot_count} iteration snapshots on {self.active_canvas_name}\n"
                        f"Use 'INFO {shape_name}' to see generation details\n"
                        f"Snapshots: {shape_name}_iter_0 through {shape_name}_final")
            else:
                shape_names = ', '.join(s.name for s in result)
                return f"Created {len(result)} shapes on {self.active_canvas_name}: {shape_names}"
        
        elif isinstance(result, (Polygon, Line, ShapeGroup)):
            # Single shape
            storage_name = self._resolve_collision(shape_name, shapes)
            result.canonical_name = shape_name
            if storage_name != shape_name:
                result.name = storage_name
                self._log_collision(shape_name, storage_name, self.active_canvas_name)
            
            shapes[storage_name] = result
            self.active_canvas.add_shape(result)
            self._last_storage_name = storage_name
            
            # Transfer derived_from if this was a DERIVE run
            if getattr(self, '_derive_seed_points', None) is not None:
                result.derived_from = getattr(self, '_derive_source_name', None)
            
            # Include procedure info if available
            proc_info = result.attrs.get('procedure', {})
            if proc_info:
                method_used = proc_info.get('method', method_name)
                stats = proc_info.get('statistics', {})
                
                msg = f"Created {result.attrs['type']} '{shape_name}' using {method_used} on {self.active_canvas_name}"
                
                # Add stats summary if available
                if stats:
                    successful = stats.get('successful_modifications', 0)
                    total_attempts = successful + stats.get('failed_attempts', 0)
                    msg += f"\n  Modifications: {successful} successful"
                    if total_attempts > successful:
                        msg += f" ({total_attempts - successful} failed attempts)"
                
                # Hint about verbose info
                if proc_info.get('debug_log'):
                    msg += f"\n  Use 'INFO {shape_name}' to see detailed generation log"
                
                return msg
            else:
                return f"Created {result.attrs['type']} '{shape_name}' on {self.active_canvas_name}"
        
        else:
            raise ValueError(f"Unexpected return type from {method_name}: {type(result)}")    
    
    def _execute_list_preset(self, cmd_dict, command_text):
        """Execute LIST PRESET command - show presets for a method"""
        method_name = cmd_dict['method']
        return self.procedural_gen.list_presets(method_name)
    
    def _execute_info_proc(self, cmd_dict, command_text):
        """Execute INFO PROC command - show details about a procedural method"""
        method_name = cmd_dict['method']
        return self.procedural_gen.get_method_info(method_name)
    
    def _format_debug_log(self, debug_log):
        """Format debug log for display"""
        verbose = debug_log.get('verbose_level', 0)
        lines = []
        
        lines.append("=== PROCEDURAL GENERATION DEBUG LOG ===")
        lines.append("")
        
        # Initial state
        init = debug_log.get('initial_state', {})
        lines.append("Initial State:")
        lines.append(f"  Vertices: {init.get('vertex_count', '?')}")
        lines.append(f"  Bounds: {init.get('bounds', '?')}")
        if init.get('centroid'):
            cx, cy = init['centroid']
            lines.append(f"  Centroid: ({round(cx, 1)}, {round(cy, 1)})")
        lines.append(f"  Connection: {init.get('connection_method', '?')}")
        
        if verbose >= 3 and init.get('points'):
            lines.append(f"  Points: {init['points']}")
        
        lines.append("")
        
        # Iterations
        iterations = debug_log.get('iterations', [])
        for iter_data in iterations:
            lines.append(f"--- Iteration {iter_data['iteration']} ---")
            
            # Selection
            sel = iter_data.get('selection', {})
            lines.append("Selection:")
            lines.append(f"  Segment: {sel.get('segment_idx', '?')}")
            if sel.get('segment_endpoints') and verbose >= 3:
                lines.append(f"  Endpoints: {sel['segment_endpoints']}")
            lines.append(f"  Length: {sel.get('segment_length', '?')}px")
            if sel.get('selection_probability'):
                lines.append(f"  Probability: {sel['selection_probability']:.1%}")            
            
            lines.append("")
            
            # Operation
            op = iter_data.get('operation', {})
            lines.append(f"Operation: {op.get('name', '?')}")
            if op.get('direction'):
                lines.append(f"  Direction: {op['direction']}")
            if op.get('direction_vector') and verbose >= 3:
                lines.append(f"  Direction vector: {op['direction_vector']}")
            if op.get('new_point') and verbose >= 3:
                lines.append(f"  New point: {op['new_point']}")
            
            lines.append("")
            
            # Result
            res = iter_data.get('result', {})
            lines.append("Result:")
            lines.append(f"  Points: {res.get('points_before', '?')} -> {res.get('points_after', '?')}")
            
            # Build validation line with ASCII-safe symbols
            validation_text = f"  Validation: {res.get('validation_result', '?')}"
            if res.get('validation_result') == 'PASS':
                validation_text += " [OK]"
            else:
                validation_text += " [FAIL]"
            lines.append(validation_text)
            
            if res.get('validation_attempts', 1) > 1:
                lines.append(f"  Attempts: {res['validation_attempts']}")
            
            if res.get('intersection_count') is not None:
                lines.append(f"  Intersections: {res['intersection_count']}")
            
            if res.get('new_weights') and verbose >= 3:
                lines.append(f"  New weights: {res['new_weights']}")
            
            lines.append("")
        
        # Summary
        summary = debug_log.get('summary', {})
        lines.append("Final Statistics:")
        lines.append(f"  Successful modifications: {summary.get('successful_modifications', 0)}")
        lines.append(f"  Failed attempts: {summary.get('failed_attempts', 0)}")
        
        ops_used = summary.get('operations_used', {})
        if ops_used:
            lines.append("  Operations used:")
            for op, count in ops_used.items():
                lines.append(f"    {op}: {count}")
        
        return "\n".join(lines)
     
    def _find_snapshots(self, base_name):
        """
        Find all iteration snapshots for a base shape name
        
        Args:
            base_name: Base shape name (e.g., "demo1")
            
        Returns:
            List of snapshot shapes sorted by iteration number,
            or empty list if no snapshots found
        """
        snapshots = []
        
        # Search in WIP shapes (where SAVE_ITERATIONS creates them)
        for name, shape in self.wip_shapes.items():
            # Only check shapes that match the naming pattern
            # This is much faster than checking all shapes
            if not (name.startswith(f"{base_name}_iter_") or name == f"{base_name}_final"):
                continue
            
            proc = shape.attrs.get('procedure')
            
            # Skip shapes without procedure metadata
            if not proc:
                continue
            
            # Check if it's a snapshot (has snapshot_of matching base_name)
            is_iteration_snapshot = proc.get('snapshot_of') == base_name
            
            # Check if it's the final snapshot (name matches and has is_final flag)
            is_final_snapshot = (name == f"{base_name}_final" and proc.get('is_final'))
            
            if is_iteration_snapshot or is_final_snapshot:
                # Extract iteration number from name
                # Names like: demo1_iter_0, demo1_iter_1, ..., demo1_final
                if '_iter_' in name:
                    try:
                        iter_num = int(name.split('_iter_')[1])
                        snapshots.append((iter_num, shape))
                    except (ValueError, IndexError):
                        pass
                elif name == f"{base_name}_final":
                    # Final snapshot - use large number to sort last
                    snapshots.append((999999, shape))
        
        # Sort by iteration number
        snapshots.sort(key=lambda x: x[0])
        
        # Return just the shape objects
        return [shape for _, shape in snapshots]

    def _execute_animate(self, cmd_dict, command_text):
        """Execute ANIMATE command - launch preview window for iteration snapshots"""
        base_name = cmd_dict['base_name']
        fps = cmd_dict['fps']
        loop = cmd_dict['loop']
        
        # Find all snapshots
        snapshots = self._find_snapshots(base_name)
        
        if not snapshots:
            raise ValueError(
                f"No iteration snapshots found for '{base_name}'.\n"
                f"Did you use SAVE_ITERATIONS=true when creating it?\n"
                f"Example: PROC dynamic_polygon {base_name} ... SAVE_ITERATIONS=true"
            )
        
        if len(snapshots) < 2:
            raise ValueError(
                f"Only {len(snapshots)} snapshot(s) found for '{base_name}'.\n"
                f"Animation requires at least 2 iterations."
            )
        
        # Launch preview window
        from ui.animation_preview import AnimationPreview
        
        # Need to get the root window from UI
        # Assuming self has a reference to UI or root window
        # This will need to be passed when CommandExecutor is created
        AnimationPreview(self.ui_root, snapshots, base_name, fps, loop, self, self.ui_instance)
        
        return f"Animation preview opened for '{base_name}' ({len(snapshots)} frames, {fps} FPS)"

    @staticmethod
    def _apply_style(shape, key, value):
        """Set a style attribute on a shape; for a group, on every member too.

        A ShapeGroup draws only its members, each with its own style, so a
        style set on the group alone never shows on the canvas.
        """
        shape.attrs['style'][key] = value
        if isinstance(shape, ShapeGroup):
            for member in shape.get_members(recursive=True):
                member.attrs['style'][key] = value

    def _execute_color(self, cmd_dict, command_text):
        """Execute COLOR command - set shape outline color"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        color = cmd_dict['color']
        
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        self._apply_style(shape, 'color', color)
        shape.add_history('STYLE', command_text)
        self.active_canvas.redraw()
        
        return f"Set color of '{name}' to {color}"

    def _execute_width(self, cmd_dict, command_text):
        """Execute WIDTH command - set shape line width"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        width = cmd_dict['width']
        
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        self._apply_style(shape, 'width', width)
        shape.add_history('STYLE', command_text)
        self.active_canvas.redraw()
        
        return f"Set width of '{name}' to {width}"

    def _execute_fill(self, cmd_dict, command_text):
        """Execute FILL command - set shape fill color"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        fill = cmd_dict['fill']
        
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        self._apply_style(shape, 'fill', fill)
        shape.add_history('STYLE', command_text)
        self.active_canvas.redraw()
        
        if fill is None:
            return f"Removed fill from '{name}'"
        return f"Set fill of '{name}' to {fill}"

    def _execute_alpha(self, cmd_dict, command_text):
        """Execute ALPHA command - set shape transparency"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        alpha = cmd_dict['alpha']
        
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        self._apply_style(shape, 'transparency', alpha)
        shape.add_history('STYLE', command_text)
        self.active_canvas.redraw()
        
        return f"Set transparency of '{name}' to {alpha}"

    def _execute_zorder(self, cmd_dict, command_text):
        """Execute ZORDER command - set shape z-coordinate for layering"""
        name = self._resolve_shape_name(cmd_dict.get('name'))
        z_coord = cmd_dict['z_coord']
        
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        
        shape = shapes[name]
        shape.attrs['style']['z_coord'] = z_coord
        shape.add_history('STYLE', command_text)
        self.active_canvas.redraw()
        
        return f"Set z-order of '{name}' to {z_coord}"
    
    def _execute_exit(self, cmd_dict, command_text):
        """Execute EXIT command - quit the application"""
        # Close the UI window if available
        if hasattr(self, 'ui_root') and self.ui_root:
            self.ui_root.quit()
        return "Exiting Shape Studio..."
    
    def _execute_structured_command(self, cmd_dict):
        """Execute a structured command (dictionary format)
        
        Args:
            cmd_dict: Dictionary with command structure matching parser output
            
        Returns:
            Result string from command execution
        """
        # Filter out underscore fields (comments)
        filtered_dict = {k: v for k, v in cmd_dict.items() if not k.startswith('_')}
        
        # Normalize command name (uppercase)
        if 'command' not in filtered_dict:
            raise ValueError("Structured command missing 'command' field")
        
        filtered_dict['command'] = filtered_dict['command'].upper()
        
        # Process RAND() in all string values
        filtered_dict = self._process_rand_in_dict(filtered_dict)
        
        # Convert flexible types (arrays, numbers) to strings
        filtered_dict = self._convert_param_types(filtered_dict)
        
        # Pass to existing command handlers via execute dispatcher
        return self._execute_from_dict(filtered_dict)

    def _execute_from_dict(self, cmd_dict):
        """Execute command directly from dictionary (bypassing parser)
        
        Args:
            cmd_dict: Dictionary matching parser output format
            
        Returns:
            Result string from command execution
        """
        command = cmd_dict['command']
        
        # Create a dummy command_text for history tracking
        command_text = self._format_structured_command(cmd_dict)
        
        # Route to existing handlers (same as execute method)
        handlers = {
            'LINE': self._execute_line,
            'POLY': self._execute_poly,
            'MOVE': self._execute_move,
            'ROTATE': self._execute_rotate,
            'SCALE': self._execute_scale,
            'RESIZE': self._execute_resize,
            'GROUP': self._execute_group,
            'UNGROUP': self._execute_ungroup,
            'EXTRACT': self._execute_extract,
            'DELETE': self._execute_delete,
            'SWITCH': self._execute_switch,
            'PROMOTE': self._execute_promote,
            'UNPROMOTE': self._execute_unpromote,
            'STASH': self._execute_stash,
            'UNSTASH': self._execute_unstash,
            'STORE': self._execute_store,
            'LOAD': self._execute_load,
            'SAVE_PROJECT': self._execute_save_project,
            'LOAD_PROJECT': self._execute_load_project,
            'CLEAR': self._execute_clear,
            'LIST': self._execute_list,
            'INFO': self._execute_info,
            'SAVE': self._execute_save,
            'RUN': self._execute_run,
            'BATCH': self._execute_batch_layered,
            'PROC': self._execute_proc,
            'LIST_PRESET': self._execute_list_preset,
            'INFO_PROC': self._execute_info_proc,
            'ANIMATE': self._execute_animate,
            'COLOR': self._execute_color,
            'WIDTH': self._execute_width,
            'FILL': self._execute_fill,
            'ALPHA': self._execute_alpha,
            'ZORDER': self._execute_zorder,
            'EXIT': self._execute_exit,
            'VALIDATE': self._execute_validate,
            'RESET_ZORDER': self._execute_reset_zorder,
            'ENHANCE': self._execute_enhance,
            'RENAME': self._execute_rename,
            'WORKWITH': self._execute_workwith,
            'VIEWPORT': self._execute_viewport,
            'GRID': self._execute_grid,
            'TICKS': self._execute_ticks,
            'MARKERS': self._execute_markers,
            'CONFIG': self._execute_config,
            'DEFORM': self._execute_deform,
            'COMPOSE': self._execute_compose,
            'REFLECT': self._execute_reflect,
            'HIGH':   self._execute_high,
            'IMPORT': self._execute_import,
            'HOLLOW': self._execute_hollow,
            'UNHOLLOW': self._execute_unhollow,
            'FUSE': self._execute_fuse,
            'LAYER': self._execute_layer,
            'RIGID': self._execute_rigid,
            'HELP': self._execute_help,
        }

        if command in handlers:
            return self._run_handler(handlers[command], cmd_dict, command_text)
        else:
            raise ValueError(f"Unknown command: {command}")

    def _process_rand_in_dict(self, cmd_dict):
        """Recursively process RAND() functions in all string values
        
        Args:
            cmd_dict: Command dictionary
            
        Returns:
            Dictionary with RAND() functions evaluated
        """
        import re
        
        result = {}
        for key, value in cmd_dict.items():
            if isinstance(value, str):
                # Process RAND() in string values
                result[key] = self.parser._process_rand_functions(value)
            elif isinstance(value, dict):
                # Recurse into nested dicts
                result[key] = self._process_rand_in_dict(value)
            else:
                # Keep other types as-is
                result[key] = value
        
        return result

    def _convert_param_types(self, cmd_dict):
        """Convert flexible parameter types to proper formats
        
        Handles:
        - Nested arrays (POLY points) [[x,y], [x,y]] -> [(x,y), (x,y)]
        - Flat arrays [1,2,3] -> "1,2,3" 
        - Coordinate pairs (start, end, delta) [x, y] -> (x, y)
        - String lists (members) -> KEEP AS LIST
        - PROC params dict -> all values to strings
        - Other numbers/booleans -> KEEP AS-IS
        - Filters underscore fields (comments) at all levels
        
        Args:
            cmd_dict: Command dictionary
            
        Returns:
            Dictionary with converted values (underscore fields removed)
        """
        result = {}
        
        for key, value in cmd_dict.items():
            # Skip underscore fields (comments) at any level
            if key.startswith('_'):
                continue
                
            # Don't convert the 'command' field itself
            if key == 'command':
                result[key] = value
                continue
            
            # Special handling for PROC params - convert everything to strings
            if key == 'params' and isinstance(value, dict):
                result[key] = self._convert_params_to_strings(value)
                continue
            
            # Handle arrays
            if isinstance(value, list):
                if len(value) > 0 and isinstance(value[0], list):
                    # Nested array -> list of tuples for coordinates
                    result[key] = [tuple(coord) for coord in value]
                elif len(value) == 2 and key.lower() in ['start', 'end', 'delta']:
                    # Coordinate pair -> tuple (x, y)
                    result[key] = tuple(value)
                elif key.lower() in ['members']:
                    # String lists that should stay as lists
                    result[key] = value
                else:
                    # Flat array -> comma-separated string
                    result[key] = ','.join(str(v) for v in value)
            
            # Handle nested dicts (recurse - will filter underscores recursively)
            # compose_parameters is passed through intact — must not be converted
            elif isinstance(value, dict):
                if key == 'compose_parameters':
                    result[key] = value
                else:
                    result[key] = self._convert_param_types(value)
            
            # Keep numbers and booleans as-is for non-PROC params
            else:
                result[key] = value
        
        return result

    def _convert_params_to_strings(self, params_dict):
        """Convert all values in PROC params dict to strings
        
        PROC params go through param_converters which expect strings.
        
        Args:
            params_dict: Dictionary of PROC parameters
            
        Returns:
            Dictionary with all values as strings (underscore fields removed)
        """
        result = {}
        
        for key, value in params_dict.items():
            # Skip underscore fields
            if key.startswith('_'):
                continue
            
            # Convert booleans FIRST (before int check, since bool is subclass of int)
            if isinstance(value, bool):
                result[key] = str(value).lower()  # true/false
            # Convert arrays to comma-separated strings
            elif isinstance(value, list):
                # Round floats to integers for bounds/coordinates
                if key.upper() in ['BOUNDS', 'VERTICES']:
                    result[key] = ','.join(str(int(round(v))) if isinstance(v, float) else str(v) for v in value)
                else:
                    result[key] = ','.join(str(v) for v in value)
            # Convert floats to rounded ints for specific params
            elif isinstance(value, float) and key.upper() in ['VERTICES', 'ITERATIONS', 'MAX_RETRIES', 'SNAPSHOT_INTERVAL', 'VERBOSE']:
                result[key] = str(int(round(value)))
            # Convert numbers to strings
            elif isinstance(value, (int, float)):
                result[key] = str(value)
            # Keep strings as-is
            else:
                result[key] = value
        
        return result

    def _format_structured_command(self, cmd_dict):
        """Format structured command for display (compact representation)
        
        Args:
            cmd_dict: Command dictionary
            
        Returns:
            String representation for logging
        """
        # Filter underscore fields
        filtered = {k: v for k, v in cmd_dict.items() if not k.startswith('_')}
        
        command = filtered.get('command', '?').upper()
        
        # Format based on command type
        if command == 'PROC':
            method = filtered.get('method', '?')
            name = filtered.get('name', '?')
            params = filtered.get('params', {})
            param_str = ' '.join(f"{k}={v}" for k, v in params.items() if not k.startswith('_'))
            return f"PROC {method} {name} {param_str}"
        
        elif command == 'POLY':
            name = filtered.get('name', '?')
            points = filtered.get('points', [])
            return f"POLY {name} ({len(points)} points)"
        
        elif command == 'LINE':
            name = filtered.get('name', '?')
            start = filtered.get('start', '?')
            end = filtered.get('end', '?')
            return f"LINE {name} {start} {end}"
        
        elif command == 'COLOR':
            name = filtered.get('name', '?')
            color = filtered.get('color', '?')
            return f"COLOR {name} {color}"
        
        elif command == 'FILL':
            name = filtered.get('name', '?')
            fill = filtered.get('fill', '?')
            return f"FILL {name} {fill}"
        
        elif command == 'WIDTH':
            name = filtered.get('name', '?')
            width = filtered.get('width', '?')
            return f"WIDTH {name} {width}"
        
        elif command in ['MOVE', 'ROTATE', 'SCALE', 'RESIZE']:
            name = filtered.get('name', '?')
            return f"{command} {name} ..."
        
        else:
            # Generic format
            parts = [command]
            for k, v in filtered.items():
                if k != 'command' and not isinstance(v, dict):
                    parts.append(f"{v}")
            return ' '.join(parts)
        
    def _execute_validate(self, cmd_dict, command_text):
        """Execute VALIDATE command - validate script without executing"""
        scriptfile = cmd_dict['scriptfile']
        filepath = self.scripts_dir / scriptfile
        
        if not filepath.exists():
            raise ValueError(f"Script file not found: {filepath}")
        
        # Validate using template executor
        is_valid, messages = self.template_executor.validate_script(filepath)
        
        result = f"Validation of '{scriptfile}':\n" + '\n'.join(messages)
        
        if not is_valid:
            raise ValueError(result)
        
        return result

    def _execute_reset_zorder(self, cmd_dict, command_text):
        """Execute RESET_ZORDER command - reset canvas z-order counter
        
        Resets the active canvas's z-order counter to initial value or specified value.
        This is useful when you want to restart z-order numbering in the middle of a session.
        """
        from src.config import config
        
        value = cmd_dict.get('value')
        
        if value is None:
            # Use config default
            value = config.canvas.zorder_initial
        
        # Reset the active canvas counter
        old_value = self.active_canvas.next_z_coord
        self.active_canvas.next_z_coord = value
        
        return f"Reset z-order counter from {old_value} to {value} on {self.active_canvas_name} canvas"

    def _parse_text_sections(self, lines):
        """Parse text file lines into labeled sections
        
        Returns:
            dict mapping label -> list of commands
            
        Example:
            {
                '': ['POLY shape1 ...', 'POLY shape2 ...'],  # Unlabeled section
                'test1': ['CLEAR WIP ALL', 'POLY ...'],
                'test2': ['PROC ...', 'COLOR ...']
            }
        """
        sections = {}
        current_label = ''  # Unlabeled section (before any @label)
        current_commands = []
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            # Check for label marker
            if line.startswith('@'):
                # Save previous section if it has commands
                if current_commands:
                    sections[current_label] = current_commands
                
                # Start new section
                current_label = line[1:].strip()  # Remove @ and whitespace
                current_commands = []
                continue
            
            # Check for EOF marker (ends current section)
            if line.upper() == 'EOF':
                if current_commands:
                    sections[current_label] = current_commands
                current_label = ''  # Reset to unlabeled
                current_commands = []
                continue
            
            # Regular command line
            current_commands.append(line)
        
        # Save final section if it has commands
        if current_commands:
            sections[current_label] = current_commands
        
        return sections
    
    def _execute_enhance(self, cmd_dict, command_text):
        """Execute ENHANCE command"""
        method = cmd_dict['method']
        shape_name = cmd_dict['shape']
        intent_dict = cmd_dict['intent']
        
        canvas = self.wip_canvas if self.active_canvas_name == 'WIP' else self.main_canvas

        # Validate
        if method not in self.enhancement_registry.list_methods():
            available = ', '.join(self.enhancement_registry.list_methods())
            raise ValueError(f"Unknown method '{method}'. Available: {available}")
        
        shape = canvas.get_shape_by_name(shape_name) if shape_name.lower() != 'canvas' else None
        
        if shape_name.lower() != 'canvas' and shape is None:
            raise ValueError(f"Shape '{shape_name}' not found on {self.active_canvas_name}")
        
        # Get the enhancer instance from registry
        enhancer = self.enhancement_registry.get(method)
        if enhancer is None:
            raise ValueError(f"Unknown enhancement method: {method}")
        
        is_valid, error = enhancer.validate_intent(intent_dict)
        if not is_valid:
            raise ValueError(f"Intent validation failed: {error}")
        
        # Execute
        result = enhancer.enhance(canvas, shape, intent_dict)
        commands = result.get('commands', {})
        metadata = result.get('metadata', {})
        
        if not metadata.get('success', False):
            return f"Enhancement failed: {metadata.get('reasoning', 'Unknown error')}"
        
        # Apply commands by delegating to existing command handlers
        applied = []
        if shape and commands:
            for cmd_type, cmd_value in commands.items():
                if cmd_type == 'color':
                    color_cmd = {
                        'command': 'COLOR',
                        'name': shape_name,
                        'color': cmd_value
                    }
                    self._execute_color(color_cmd, f"COLOR {shape_name} {cmd_value}")
                    applied.append(f"color -> {cmd_value}")
                
                elif cmd_type == 'fill':
                    fill_cmd = {
                        'command': 'FILL',
                        'name': shape_name,
                        'fill': cmd_value
                    }
                    self._execute_fill(fill_cmd, f"FILL {shape_name} {cmd_value}")
                    applied.append(f"fill -> {cmd_value}")
                
                elif cmd_type == 'move':
                    dx, dy = cmd_value
                    move_cmd = {
                        'command': 'MOVE',
                        'name': shape_name,
                        'delta': (dx, dy)
                    }
                    self._execute_move(move_cmd, f"MOVE {shape_name} {dx},{dy}")
                    applied.append(f"moved ({dx:.1f}, {dy:.1f})")
        
        reasoning = metadata.get('reasoning', '')
        recommendation = metadata.get('recommendation', '')
        
        if applied:
            return f"Enhanced '{shape_name}' using {method}  Applied: {', '.join(applied)}  Reasoning: {reasoning}"
        else:
            return f"Enhancement analyzed  Recommendation: {recommendation}"

    def _list_enhance_methods(self):
        """
        List available enhancement methods
        
        Returns:
            Formatted string of method names
        """
        methods = self.enhancement_registry.list_methods()
        
        result = ["Available enhancement methods:"]
        for method in methods:
            info = self.enhancement_registry.get_method_info(method)
            if info:
                desc = info.get('description', 'No description')
                result.append(f"  {method} - {desc}")
        
        result.append("\\nUse 'INFO ENHANCE <method>' for details")
        return '\\n'.join(result)
    
    def _info_enhance_method(self, method_name):
        """
        Show detailed information about an enhancement method
        
        Args:
            method_name: Name of method
            
        Returns:
            Formatted string with method details
        """
        info = self.enhancement_registry.get_method_info(method_name)
        
        if not info:
            available = ', '.join(self.enhancement_registry.list_methods())
            return f"Unknown enhancement method '{method_name}'\\nAvailable: {available}"
        
        result = [
            f"Enhancement Method: {info['name']}",
            f"Description: {info['description']}",
            "",
            "Intent Parameters:",
        ]
        
        param_spec = info.get('param_spec', {})
        for param_name, param_config in param_spec.items():
            param_type = param_config.get('type', 'unknown')
            desc = param_config.get('description', 'No description')
            default = param_config.get('default')
            
            param_line = f"  {param_name} ({param_type})"
            if default is not None:
                param_line += f" [default: {default}]"
            param_line += f" - {desc}"
            
            # Add choices if applicable
            if param_type == 'choice':
                choices = param_config.get('choices', [])
                param_line += f"\\n    Choices: {', '.join(str(c) for c in choices)}"
            
            # Add range if applicable
            if 'min' in param_config or 'max' in param_config:
                range_info = []
                if 'min' in param_config:
                    range_info.append(f"min: {param_config['min']}")
                if 'max' in param_config:
                    range_info.append(f"max: {param_config['max']}")
                param_line += f"\\n    Range: {', '.join(range_info)}"
            
            result.append(param_line)
        
        result.append("")
        result.append("Returns:")
        returns = info.get('returns', [])
        for ret in returns:
            result.append(f"  {ret}")
        
        result.append("")
        result.append("Examples:")
        examples = info.get('examples', [])
        for example in examples:
            result.append(f"  {example}")
        
        return '\\n'.join(result)
    
    def _scan_batch_start(self, output_dir, prefix):
        """Scan output_dir for existing prefix_NNNN.png files, return max index + 1"""
        import re
        pattern = re.compile(rf"^{re.escape(prefix)}_(\d{{4}})\.png$")
        max_index = 0
        output_dir = Path(output_dir)
        if output_dir.exists():
            for f in output_dir.iterdir():
                m = pattern.match(f.name)
                if m:
                    max_index = max(max_index, int(m.group(1)))
        return max_index + 1
    
    def _log_collision(self, canonical_name, storage_name, canvas_name):
        """Emit a log-friendly message when a name collision is resolved."""
        msg = (f"Name collision on {canvas_name}: '{canonical_name}' "
               f"already exists -> stored as '{storage_name}'")
        # Surface to UI log if available, otherwise print
        if hasattr(self, 'ui_instance') and self.ui_instance:
            self.ui_instance._log_output(f"    ** {msg}")
        else:
            print(f"[COLLISION] {msg}")

    def _execute_config(self, cmd_dict, command_text):
        """Execute CONFIG command - read or set a runtime config value"""
        path = cmd_dict['path']
        value = cmd_dict.get('value')
        
        if value is None:
            # Read mode
            result = config.get(path)
            if result is None:
                raise ValueError(f"Config path '{path}' not found")
            return f"{path} = {result}"
        else:
            # Write mode - capture old value for confirmation
            old = config.get(path)
            if old is None:
                raise ValueError(f"Config path '{path}' not found")
            config.set(path, value)
            new = config.get(path)
            return f"{path}: {old} -> {new}"
        
    def _execute_compose(self, cmd_dict, command_text):
        """Execute COMPOSE command — load specified shapes under working names,
        save PNG, save construction JSON. Shapes remain on canvas for
        subsequent commands in the same executable."""
        from src.composition.compose import CompositionBuilder

        compose_params = cmd_dict.get('compose_parameters', {})
        shapes_spec = compose_params.get('shapes', {})

        if not shapes_spec:
            raise ValueError("COMPOSE: compose_parameters.shapes is empty or missing")

        builder = CompositionBuilder()

        # Load shapes under working names — supports specified, pool, wildcard
        records = builder.load_shapes(shapes_spec, self)

        # Apply on_load commands to every loaded shape immediately after arrival
        on_load = compose_params.get('on_load', [])
        on_load_applied = []
        if on_load:
            import random as _random
            for record in records:
                working_name = record['working_name']
                for cmd_spec in on_load:
                    chance = float(cmd_spec.get('chance', 1.0))
                    if chance < 1.0 and _random.random() > chance:
                        continue
                    cmd_name = cmd_spec.get('command', '').upper()
                    if cmd_name == 'REFLECT':
                        axis = self._resolve_reflect_axis(cmd_spec.get('axis', 'horizontal'))
                        cmd_str = f"REFLECT {working_name} AXIS={axis}"
                    else:
                        value = cmd_spec.get('value', '')
                        cmd_str = f"{cmd_name} {working_name} {value}".strip()
                    self.execute(cmd_str)
                    on_load_applied.append(cmd_str)
                    if hasattr(self, 'ui_instance') and self.ui_instance:
                        self.ui_instance._log_output(f"    [on_load] {cmd_str}")

        # Derive composition_id from batch index and active executable context
        batch_idx = self._batch_index or '0000'
        exec_name = getattr(self, '_current_exec_name', 'compose')
        composition_id = f"{exec_name}_{batch_idx}"

        # Build and save construction JSON to shapes/
        # commands_applied populated below after command_loop runs
        output_prefix = getattr(self, '_current_output_prefix', exec_name)
        json_path = self.project_store_dir / f"{output_prefix}_{batch_idx}.json"

        # Execute command_loop if present — collect commands_applied
        # on_load commands are first in the log so they replay in correct order
        loop_result = None
        commands_applied = list(on_load_applied)
        command_loop = compose_params.get('command_loop')
        if command_loop:
            from src.composition.command_loop import CommandLoopRunner
            working_names = [r['working_name'] for r in records]
            runner = CommandLoopRunner(self, verbose=command_loop.get('verbose', True))
            loop_result, loop_commands = runner.run(command_loop, working_names)
            commands_applied.extend(loop_commands)

        # Save construction JSON with full commands_applied log
        construction = builder.build_construction_json(
            composition_id=composition_id,
            exec_name=exec_name,
            shapes_loaded=records,
            commands_applied=commands_applied,
        )
        builder.save_construction_json(construction, json_path)

        names = ', '.join(r['working_name'] for r in records)
        msg = (
            f"COMPOSE: loaded {len(records)} shapes as {names}. "
            f"Construction JSON: {json_path.name}"
        )
        if on_load_applied:
            msg += f"\n  on_load: {len(on_load_applied)} command(s) applied"
        if loop_result:
            msg += f"\n  {loop_result}"
        return msg

    def load_as_working_name(self, source, working_name):
        """LOAD a stored shape onto the active canvas as working_name.

        Used by COMPOSE and composition reload, which refer to shapes by
        their working names (compose_shape_1, ...). Raises if the name is
        already taken, rather than ending up with a collision-suffixed name.
        """
        if working_name in self.get_active_shapes():
            raise ValueError(
                f"'{working_name}' is already on the {self.active_canvas_name} "
                f"canvas; clear it before loading a composition"
            )
        self.execute(f"LOAD {source} AS {working_name}")

    def _load_composition(self, composition_data, command_text):
        """Load a composition back onto the active canvas from its construction JSON.
        Each component shape is loaded under its original working name.

        Args:
            composition_data: Parsed construction JSON dict
            command_text:     Original LOAD command text for history

        Returns:
            Status string
        """
        composition_id = composition_data.get('composition_id', 'unknown')
        shapes_loaded = composition_data.get('shapes_loaded', [])

        if not shapes_loaded:
            raise ValueError(
                f"Composition '{composition_id}' has no shapes_loaded entries"
            )

        loaded = []
        for entry in shapes_loaded:
            source = entry['source']
            working_name = entry['working_name']

            self.load_as_working_name(source, working_name)
            loaded.append(working_name)

        # Replay commands_applied to reconstruct composition state
        commands_applied = composition_data.get('commands_applied', [])
        replayed = 0
        for cmd in commands_applied:
            try:
                self.execute(cmd)
                replayed += 1
            except Exception as e:
                if hasattr(self, 'ui_instance') and self.ui_instance:
                    self.ui_instance._log_output(
                        f"    [load_composition] replay warning: {cmd!r} -> {e}"
                    )

        return (
            f"Loaded composition '{composition_id}': "
            f"{len(loaded)} shapes ({', '.join(loaded)}) on {self.active_canvas_name}"
            + (f", {replayed} command(s) replayed" if replayed else "")
        )
    
    def _execute_reflect(self, cmd_dict, command_text):
        """Execute REFLECT command - mirror a polygon across an axis"""
        from src.composition.deform import reflect_points

        name = self._resolve_shape_name(cmd_dict.get('name'))
        axis = cmd_dict.get('axis', 'horizontal')

        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")

        shape = shapes[name]
        if shape.attrs['type'] != 'Polygon':
            raise ValueError(
                f"REFLECT only supports Polygon shapes, '{name}' is {shape.attrs['type']}"
            )

        shape.reshape(lambda pts, holes: reflect_points(pts, axis=axis, holes=holes))
        shape.add_history('REFLECT', command_text)
        self.active_canvas.redraw()

        return f"Reflected '{name}': axis={axis}"
    
    def _execute_hollow(self, cmd_dict, command_text):
        """Execute HOLLOW command - cut brush-stroke hollows into a polygon.

        Settings come from config.hollow, overridden by the command's
        parameters. Each attempt draws fresh random choices; the command
        fails only if every attempt is rejected. Hollowing is one level:
        a shape that has been hollowed cannot be hollowed again. Holes the
        shape already has (e.g. from FUSE) are kept and hollowed around.
        """
        import random as _random
        from src.core.hollow import hollow_polygon

        name = self._resolve_shape_name(cmd_dict.get('name'))
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")

        shape = shapes[name]
        if shape.attrs['type'] != 'Polygon':
            raise ValueError(f"HOLLOW only supports Polygon shapes, '{name}' is {shape.attrs['type']}")
        if shape.attrs.get('hollow'):
            raise ValueError(f"'{name}' is already hollowed - hollows are one level only "
                             f"(UNHOLLOW it first)")

        params = config.hollow.to_dict()
        max_attempts = int(params.pop('max_attempts', 12))
        params.update(cmd_dict.get('overrides', {}))
        params['hollows_min'] = int(params['hollows_min'])
        params['hollows_max'] = int(params['hollows_max'])

        points = shape.attrs['geometry']['points']
        base_holes = shape.get_holes()
        reasons = []
        for attempt in range(max_attempts):
            try:
                outer, holes, info = hollow_polygon(points, params, _random, base_holes)
                break
            except ValueError as e:
                reasons.append(str(e))
        else:
            common = max(set(reasons), key=reasons.count)
            raise ValueError(
                f"HOLLOW: no valid hollow for '{name}' after {max_attempts} attempts "
                f"(most often: {common})"
            )

        # Keep the outline from before HOLLOW so UNHOLLOW can restore it
        original = {'points': list(points), 'holes': [list(h) for h in shape.get_holes()]}
        shape.attrs['geometry']['points'] = outer
        shape._set_holes(holes)
        # base_holes: how many of the holes were there before (they come first)
        shape.attrs['hollow'] = {'params': params, **info, 'base_holes': len(base_holes),
                                 'original': original}
        shape.add_history('HOLLOW', command_text)
        self.active_canvas.redraw()

        return (
            f"Hollowed '{name}': {info['hollows']} hollow(s), "
            f"{info['breakouts']} break-out(s), {len(holes) - len(base_holes)} hole(s)"
            + (f", {info['plugged']} plugged" if info.get('plugged') else "")
            + (f" after {attempt + 1} attempts" if attempt else "")
        )

    def _execute_unhollow(self, cmd_dict, command_text):
        """Execute UNHOLLOW command - undo HOLLOW on a polygon.

        A shape hollowed since HOLLOW started saving its outline gets that
        outline back exactly (it follows any MOVE, ROTATE, SCALE, RESIZE,
        REFLECT or DEFORM since). Otherwise - an older shape, or one RIGID
        reshaped after hollowing - the holes are dropped and each break-out
        channel is closed with a straight line across its mouth: a best
        guess at the original silhouette.
        """
        from src.core.hollow import close_breakouts

        name = self._resolve_shape_name(cmd_dict.get('name'))
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")

        shape = shapes[name]
        if shape.attrs['type'] != 'Polygon':
            raise ValueError(f"UNHOLLOW only supports Polygon shapes, '{name}' is {shape.attrs['type']}")
        hollow = shape.attrs.get('hollow')
        if not hollow:
            raise ValueError(f"'{name}' has not been hollowed")

        saved = hollow.get('original')
        if saved:
            points = [tuple(p) for p in saved['points']]
            holes = [[tuple(p) for p in h] for h in saved.get('holes') or []]
            how = "restored the outline from before HOLLOW"
        else:
            expected = hollow.get('breakouts')
            gap_max = (hollow.get('params') or {}).get('gap_max', config.hollow.gap_max)
            points, closed = close_breakouts(shape.attrs['geometry']['points'],
                                             float(gap_max), expected)
            # Holes the shape had before HOLLOW come first; keep those
            holes = shape.get_holes()[:hollow.get('base_holes', 0)]
            how = f"best guess - closed {closed} break-out(s)"
            if expected is not None and closed < expected:
                how += f" of {expected}; the outline may still be open"
            dropped = len(shape.get_holes()) - len(holes)
            if dropped:
                how += f", removed {dropped} hole(s)"

        shape.attrs['geometry']['points'] = points
        shape._set_holes(holes)
        del shape.attrs['hollow']
        shape.add_history('UNHOLLOW', command_text)
        self.active_canvas.redraw()

        return f"Unhollowed '{name}': {how}"

    def _execute_fuse(self, cmd_dict, command_text):
        """Execute FUSE command - merge a group of overlapping polygons into
        one polygon (see src/core/fuse.py).

        The group and all its members are replaced by one Polygon under the
        group's name, styled as the group, at the lowest member's z-order.
        Gaps enclosed between members become holes. Refused for a group
        holding lines, or whose members don't all overlap.
        """
        from src.core.fuse import fuse_polygons

        name = self._resolve_shape_name(cmd_dict.get('name'))
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")
        group = shapes[name]
        if not isinstance(group, ShapeGroup):
            raise ValueError(f"FUSE works on groups - '{name}' is a {group.attrs['type']}. "
                             f"GROUP the shapes to merge first")
        parent = group.attrs['relationships']['group']
        if parent:
            raise ValueError(f"'{name}' is inside group '{parent}'. EXTRACT it or "
                             f"UNGROUP '{parent}' first")

        members = group.get_members(recursive=True)
        lines = [m.name for m in members if m.attrs['type'] != 'Polygon']
        if lines:
            raise ValueError(f"FUSE: group '{name}' holds lines ({', '.join(lines)}); "
                             f"only polygons can be fused. EXTRACT or DELETE them first")
        if len(members) < 2:
            raise ValueError(f"FUSE: group '{name}' needs at least two polygons")

        outer, holes = fuse_polygons(
            [(m.name, m.attrs['geometry']['points'], m.get_holes()) for m in members])

        fused = Polygon(name, outer, holes)
        fused.attrs['style'] = copy.deepcopy(group.attrs['style'])
        fused.attrs['style']['z_coord'] = min(m.attrs['style']['z_coord'] for m in members)
        fused.attrs['fused_from'] = [m.name for m in members]
        sources = lineage.merged_sources(group)
        if sources:
            fused.attrs['sources'] = sources
        fused.add_history('FUSE', command_text)

        # Drop the group, any nested groups and the members from the canvas
        gone = {id(group)} | {id(m) for m in members}
        stack = [group]
        while stack:
            g = stack.pop()
            for m in g.attrs['geometry']['members']:
                if isinstance(m, ShapeGroup):
                    gone.add(id(m))
                    stack.append(m)
        for key in [k for k, s in shapes.items() if id(s) in gone]:
            del shapes[key]
            if self.workwith == key and key != name:
                self.workwith = None
        shapes[name] = fused
        self._sync_active_canvas()

        return (f"Fused '{name}' ({len(members)} polygons) into one polygon: "
                f"{len(outer)} vertices" + (f", {len(holes)} hole(s)" if holes else ""))

    def _execute_rigid(self, cmd_dict, command_text):
        """Execute RIGID command - put a polygon's edges on fixed directions.

        Settings come from config.rigid, overridden by the command's
        parameters. Off-direction edges become elbows (or staircases);
        edges that would make the outline cross are flipped, split or
        left free. The directions actually used are reported and stored.
        """
        import random as _random
        from src.core.rigid import rigid_polygon, parse_dirs, parse_elbow, fit_to_box

        name = self._resolve_shape_name(cmd_dict.get('name'))
        shapes = self.get_active_shapes()
        if name not in shapes:
            raise ValueError(f"Shape '{name}' not found on {self.active_canvas_name} canvas")

        shape = shapes[name]
        if shape.attrs['type'] != 'Polygon':
            raise ValueError(f"RIGID only supports Polygon shapes, '{name}' is {shape.attrs['type']}")

        overrides = cmd_dict.get('overrides', {})
        params = config.rigid.to_dict()
        params.update(overrides)
        if 'steps_min' in overrides:
            params['step'] = 0.0
        params['dirs'] = parse_dirs(params['dirs'])
        params['elbow'] = parse_elbow(params['elbow'])
        for key in ('count_min', 'count_max', 'steps_min', 'steps_max', 'max_splits'):
            params[key] = int(params[key])
        params['holes'] = bool(params['holes'])
        if 'count_min' in overrides and params['dirs'] != 'random':
            raise ValueError("RIGID: COUNT only applies with DIRS=random")

        points = shape.attrs['geometry']['points']
        holes = shape.get_holes()
        outer, new_holes, info = rigid_polygon(points, holes, params, _random)

        # Outward elbows can push the outline off the canvas: move it back
        # inside, shrinking it first if it no longer fits
        fit = None
        if params['fit']:
            m = float(params['fit_margin'])
            box = (m, m, config.canvas.width - m, config.canvas.height - m)
            outer, new_holes, fit = fit_to_box(outer, new_holes, box)

        shape.attrs['geometry']['points'] = outer
        shape._set_holes(new_holes)
        # RIGID reshapes the outline, so a saved pre-HOLLOW outline no longer
        # matches it; UNHOLLOW falls back to closing the break-outs
        if shape.attrs.get('hollow'):
            shape.attrs['hollow'].pop('original', None)
        shape.attrs['rigid'] = {
            'dirs': info['dirs'], 'tilt': info['tilt'],
            'command': command_text,
        }
        shape.add_history('RIGID', command_text)
        self.active_canvas.redraw()

        dirs_text = ','.join(f"{d:g}" for d in info['dirs'])
        parts = [f"{info['edges_rigid']} edges reshaped"]
        if info['edges_aligned']:
            parts.append(f"{info['edges_aligned']} already on a direction")
        if info['edges_skipped']:
            parts.append(f"{info['edges_skipped']} left free (EDGES/MIN_EDGE)")
        fixes = [f"{info[k]} {k}" for k in ('flipped', 'split', 'freed') if info[k]]
        return (
            f"Rigid '{name}': DIRS={dirs_text}"
            + (f" TILT={info['tilt']:.1f}" if info['tilt'] else "")
            + f" - {', '.join(parts)}; "
            f"{info['vertices_before']} -> {info['vertices_after']} vertices"
            + (f" (crossings fixed: {', '.join(fixes)})" if fixes else "")
            + (self._rigid_fit_text(fit) if fit else "")
        )

    @staticmethod
    def _rigid_fit_text(fit):
        """Result-message note for a shape RIGID moved back onto the canvas"""
        moves = []
        if round(fit['scale'], 2) < 1.0:
            moves.append(f"scaled {fit['scale']:.2f}")
        if round(fit['dx']) or round(fit['dy']) or not moves:
            moves.append(f"moved {fit['dx']:+.0f},{fit['dy']:+.0f}")
        return f"; kept on canvas ({', '.join(moves)})"

    def _resolve_reflect_axis(self, axis_spec):
        """Resolve a REFLECT axis spec — no dependency on CommandLoopRunner.
        
        Fixed:    'horizontal'
        Random:   'random' — picks from all four axis types
        Dict:     {"random": "choice", "values": ["horizontal", "vertical"]}
        """
        import random as _random
        _ALL_AXES = ['horizontal', 'vertical', 'major', 'minor']

        if isinstance(axis_spec, str):
            if axis_spec.lower() == 'random':
                return _random.choice(_ALL_AXES)
            return axis_spec.lower()

        if isinstance(axis_spec, dict):
            dist = axis_spec.get('random', '').lower()
            if dist == 'choice':
                values = axis_spec.get('values', _ALL_AXES)
                return _random.choice(values).lower()
            raise ValueError(f"_resolve_reflect_axis: unsupported random type '{dist}'")

        raise ValueError(
            f"_resolve_reflect_axis: expected string or dict, "
            f"got {type(axis_spec).__name__}"
        )
    
    # -----------------------------------------------------------------------
    # REPLAY mode
    # -----------------------------------------------------------------------

    def _execute_replay(self, cmd_dict, command_text):
        """Enter REPLAY mode for a composition construction JSON.
        Pre-loads component shapes (no transforms applied), then arms
        replay_state for the UI layer to step through via NEXT/SKIP/QUIT.
        HIGH command activates highlight mode after REPLAY is armed.
        """
        composition_name = cmd_dict.get('name')
        if not composition_name:
            raise ValueError("REPLAY requires a composition name")

        json_path = self.project_store_dir / f"{composition_name}.json"
        if not json_path.exists():
            raise ValueError(f"REPLAY: composition JSON not found: {json_path}")

        with open(json_path, 'r') as f:
            composition_data = json.load(f)

        if 'composition_id' not in composition_data:
            raise ValueError(
                f"REPLAY: '{composition_name}' does not appear to be a composition JSON"
            )

        composition_id = composition_data['composition_id']
        shapes_loaded  = composition_data.get('shapes_loaded', [])
        commands       = composition_data.get('commands_applied', [])

        if not shapes_loaded:
            raise ValueError(f"REPLAY: no shapes_loaded in '{composition_name}'")

        # Pre-load shapes under working names — no transforms
        loaded = []
        for entry in shapes_loaded:
            source       = entry['source']
            working_name = entry['working_name']
            self.execute(f"LOAD {source}")
            shapes = self.get_active_shapes()
            storage_name = None
            for sname, shape in shapes.items():
                canonical = getattr(shape, 'canonical_name', shape.name)
                if canonical == source:
                    storage_name = sname
                    break
            if storage_name:
                self.execute(f"RENAME {storage_name} {working_name}")
                loaded.append(working_name)

        self.replay_state = {
            'composition_id':    composition_id,
            'commands':          commands,
            'index':             0,
            'total':             len(commands),
            # HIGH mode fields — populated by _execute_high
            'highlight_active':  False,
            'highlight_color':   'red',
            'highlight_shape':   None,
            'stored_fills':      {},
            'pending_transition': False,
        }

        names = ', '.join(loaded)
        return (
            f"REPLAY: loaded {len(loaded)} shape(s) ({names}). "
            f"{len(commands)} command(s) queued. "
            f"Use HIGH to enable highlight mode, then NEXT / SKIP / QUIT to step."
        )

    def _execute_high(self, cmd_dict, command_text):
        """Activate highlight mode for the current REPLAY session.
        Scans leading FILL commands, stores their colors, advances index
        past them, then FILLs the first target shape with the highlight color.
        Only valid at index == 0 (before any NEXT has been issued).
        """
        if self.replay_state is None:
            raise ValueError("HIGH is only valid during an active REPLAY session")

        state = self.replay_state
        if state['index'] != 0:
            raise ValueError("HIGH must be entered before the first NEXT")
        if state['highlight_active']:
            raise ValueError("Highlight mode is already active")

        color = cmd_dict.get('color', 'red')
        commands = state['commands']
        total    = state['total']

        # Scan leading contiguous FILL commands — store colors, skip execution
        stored_fills = {}
        idx = 0
        while idx < total:
            cmd = commands[idx].strip()
            tokens = cmd.split()
            if tokens and tokens[0].upper() == 'FILL' and len(tokens) >= 3:
                shape_name  = tokens[1]
                fill_color  = tokens[2]
                stored_fills[shape_name] = fill_color
                idx += 1
            else:
                break

        state['stored_fills'] = stored_fills
        state['index']        = idx

        if idx >= total:
            raise ValueError("HIGH: no non-FILL commands found in replay sequence")

        # Identify first target shape and highlight it
        first_target = self._replay_parse_target(commands[idx])
        if first_target:
            self.execute(f"FILL {first_target} {color}")
            state['highlight_shape'] = first_target

        state['highlight_active']   = True
        state['highlight_color']    = color
        state['pending_transition'] = False

        skipped = idx
        remaining = total - idx
        return (
            f"HIGH: skipped {skipped} leading FILL(s), stored {len(stored_fills)} color(s). "
            f"'{first_target}' highlighted {color}. "
            f"{remaining} command(s) remaining."
        )

    def _replay_parse_target(self, cmd_str):
        """Extract the shape name (second token) from a commands_applied string.
        Returns None if the string has fewer than 2 tokens.
        """
        tokens = cmd_str.strip().split()
        return tokens[1] if len(tokens) >= 2 else None

    def replay_next(self):
        """Execute the current replay command and advance.
        In HIGH mode: handles pending shape transitions as a separate step,
        and restores the last highlight on exhaustion.
        Returns (msg, done) — done=True when list exhausted.
        """
        if self.replay_state is None:
            return "Not in replay mode.", True

        state  = self.replay_state
        idx    = state['index']
        total  = state['total']

        # --- Exhausted ---
        if idx >= total:
            if state.get('highlight_active') and state.get('highlight_shape'):
                # Final cleanup: restore last highlighted shape
                last = state['highlight_shape']
                original = state['stored_fills'].get(last)
                if original:
                    self.execute(f"FILL {last} {original}")
                else:
                    self.execute(f"FILL {last} none")
                state['highlight_shape'] = None
                self.replay_state = None
                return "REPLAY complete — highlight cleared.", True
            self.replay_state = None
            return "REPLAY complete.", True

        # --- HIGH mode: pending transition step ---
        if state.get('highlight_active') and state.get('pending_transition'):
            new_target = self._replay_parse_target(state['commands'][idx])
            old_shape  = state['highlight_shape']
            color      = state['highlight_color']

            # Restore old shape to its stored fill
            if old_shape:
                original = state['stored_fills'].get(old_shape)
                if original:
                    self.execute(f"FILL {old_shape} {original}")
                else:
                    self.execute(f"FILL {old_shape} none")

            # Highlight new shape
            if new_target:
                self.execute(f"FILL {new_target} {color}")
                state['highlight_shape'] = new_target

            state['pending_transition'] = False
            return f"[transition] '{old_shape}' restored, '{new_target}' highlighted {color}.", False

        # --- Normal execution ---
        cmd = state['commands'][idx]
        state['index'] += 1

        try:
            result = self.execute(cmd)
        except Exception as e:
            result = f"ERROR: {e}"

        msg = f"[{idx + 1}/{total}] {cmd}"
        if result:
            msg += f"\n    >> {result}"

        # --- HIGH mode: check if next command targets a different shape ---
        if state.get('highlight_active'):
            next_idx = state['index']
            if next_idx < total:
                next_target = self._replay_parse_target(state['commands'][next_idx])
                if next_target and next_target != state.get('highlight_shape'):
                    state['pending_transition'] = True
                    msg += f"\n    [next shape: '{next_target}' — NEXT to transition]"
            else:
                # Last command just executed — one more NEXT to clean up
                msg += "\n    [end of commands — NEXT to clear highlight]"

        done = state['index'] >= total and not state.get('highlight_active')
        if done:
            self.replay_state = None
            msg += "\nREPLAY complete."

        return msg, done

    def replay_skip(self):
        """Advance index without executing.
        Returns (msg, done).
        """
        if self.replay_state is None:
            return "Not in replay mode.", True

        state = self.replay_state
        idx   = state['index']
        total = state['total']

        if idx >= total:
            self.replay_state = None
            return "REPLAY complete.", True

        cmd = state['commands'][idx]
        state['index'] += 1

        done = state['index'] >= total
        if done:
            self.replay_state = None

        msg = f"[{idx + 1}/{total}] SKIP: {cmd}"
        if done:
            msg += "\nREPLAY complete — exiting replay mode."
        return msg, done

    def replay_quit(self):
        """Exit replay mode, leave canvas as-is."""
        if self.replay_state is None:
            return "Not in replay mode."
        cid = self.replay_state['composition_id']
        idx = self.replay_state['index']
        tot = self.replay_state['total']
        self.replay_state = None
        return f"REPLAY quit at step {idx}/{tot} for '{cid}'."