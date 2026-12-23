"""
Command parser for Shape Studio - Phase 5
Parses text commands with persistence support, RUN, and BATCH
"""
import re
import random


class MissingParamsError(ValueError):
    """Raised when a command is invoked without its required parameters.
    
    Caught by the interface to trigger automatic help display.
    """
    pass


class CommandParser:
    """Parse text commands into structured command dictionaries"""
    
    def __init__(self):
        self.commands = {
            'LINE': self._parse_line,
            'POLY': self._parse_poly,
            'MOVE': self._parse_move,
            'ROTATE': self._parse_rotate,
            'SCALE': self._parse_scale,
            'RESIZE': self._parse_resize,
            'GROUP': self._parse_group,
            'UNGROUP': self._parse_ungroup,
            'EXTRACT': self._parse_extract,
            'DELETE': self._parse_delete,
            'SWITCH': self._parse_switch,
            'PROMOTE': self._parse_promote,
            'UNPROMOTE': self._parse_unpromote,
            'STASH': self._parse_stash,
            'UNSTASH': self._parse_unstash,
            'STORE': self._parse_store,
            'LOAD': self._parse_load,
            'SAVE_PROJECT': self._parse_save_project,
            'LOAD_PROJECT': self._parse_load_project,
            'CLEAR': self._parse_clear,
            'LIST': self._parse_list,
            'INFO': self._parse_info,
            'SAVE': self._parse_save,
            'RUN': self._parse_run,
            'BATCH': self._parse_batch,
            'PROC': self._parse_proc,
            'ANIMATE': self._parse_animate,
            'COLOR': self._parse_color,
            'WIDTH': self._parse_width,
            'FILL': self._parse_fill,
            'ALPHA': self._parse_alpha,
            'ZORDER': self._parse_zorder,
            'EXIT': self._parse_exit,
            'QUIT': self._parse_exit,
            'VALIDATE': self._parse_validate,        
            'RESET_ZORDER': self._parse_reset_zorder,
            'ENHANCE': self._parse_enhance,
            'RENAME': self._parse_rename,
            'WORKWITH': self._parse_workwith,
            'VIEWPORT': self._parse_viewport,
            'GRID': self._parse_grid,
            'TICKS': self._parse_ticks,
            'MARKERS': self._parse_markers,
            'DEFORM': self._parse_deform,
            'CONFIG': self._parse_config,
            'COMPOSE': self._parse_compose,
            'REFLECT': self._parse_reflect,
            'REPLAY': self._parse_replay,
            'REGEN': self._parse_regen,
            'HIGH':   self._parse_high,
            'IMPORT': self._parse_import,
            'HOLLOW': self._parse_hollow,
            'FUSE': self._parse_fuse,
            'LAYER': self._parse_layer,
            'UNHOLLOW': self._parse_unhollow,
            'RIGID': self._parse_rigid,
            'LOG': self._parse_log,
            'NOTE': self._parse_note,
            'HELP': self._parse_help,
        }
        
    def parse(self, command_text):
        """Parse a command string into a command dictionary"""
        command_text = command_text.strip()
        
        if not command_text:
            raise ValueError("Empty command")
        
        # Process RAND() and RANDBOOL() functions first
        command_text = self._process_rand_functions(command_text)
        
        # Split into tokens
        parts = command_text.split()
        cmd = parts[0].upper()
        
        if cmd not in self.commands:
            raise ValueError(f"Unknown command: {cmd}")
        
        return self.commands[cmd](parts)
        
    def _process_rand_functions(self, text):
        """Replace RAND(min,max) and RANDBOOL() with random values"""
        # First process RANDBOOL() - simpler pattern
        def replace_randbool(match):
            return str(random.randint(0, 1))
        
        text = re.sub(r'RANDBOOL\(\)', replace_randbool, text)
        
        # Then process RAND(min,max)
        pattern = r'RAND\((-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)\)'
        
        def replace_rand(match):
            min_val = float(match.group(1))
            max_val = float(match.group(2))
            value = random.uniform(min_val, max_val)
            # Return as int if both bounds are integers
            if min_val == int(min_val) and max_val == int(max_val):
                return str(int(value))
            return str(value)
        
        return re.sub(pattern, replace_rand, text)
        
    def _parse_line(self, parts):
        """Parse LINE command: LINE <n> <x1>,<y1> <x2>,<y2>"""
        if len(parts) < 4:
            raise MissingParamsError("LINE requires: LINE <n> <x1>,<y1> <x2>,<y2>")
        
        name = parts[1]
        
        # Parse start point
        start_parts = parts[2].split(',')
        if len(start_parts) != 2:
            raise ValueError("Invalid start point format")
        x1, y1 = float(start_parts[0]), float(start_parts[1])
        
        # Parse end point
        end_parts = parts[3].split(',')
        if len(end_parts) != 2:
            raise ValueError("Invalid end point format")
        x2, y2 = float(end_parts[0]), float(end_parts[1])
        
        return {
            'command': 'LINE',
            'name': name,
            'start': (x1, y1),
            'end': (x2, y2)
        }
        
    def _parse_poly(self, parts):
        """Parse POLY command: POLY <n> <x1>,<y1> <x2>,<y2> ..."""
        if len(parts) < 4:
            raise MissingParamsError("POLY requires at least 3 points")
        
        name = parts[1]
        points = []
        
        for i in range(2, len(parts)):
            point_parts = parts[i].split(',')
            if len(point_parts) != 2:
                raise ValueError(f"Invalid point format: {parts[i]}")
            x, y = float(point_parts[0]), float(point_parts[1])
            points.append((x, y))
        
        if len(points) < 3:
            raise ValueError("POLY requires at least 3 points")
        
        return {
            'command': 'POLY',
            'name': name,
            'points': points
        }
        
    def _parse_move(self, parts):
        """Parse MOVE command: MOVE [<n>] <dx>,<dy>"""
        if len(parts) < 2:
            raise MissingParamsError("MOVE requires: MOVE [<name>] <dx>,<dy>")
        
        # WW mode: MOVE <dx,dy> — first arg contains a comma
        if ',' in parts[1]:
            delta_parts = parts[1].split(',')
            if len(delta_parts) != 2:
                raise ValueError("Invalid delta format")
            dx, dy = float(delta_parts[0]), float(delta_parts[1])
            return {'command': 'MOVE', 'name': None, 'delta': (dx, dy)}
        
        if len(parts) < 3:
            raise ValueError("MOVE requires: MOVE [<name>] <dx>,<dy>")
        
        name = parts[1]
        delta_parts = parts[2].split(',')
        if len(delta_parts) != 2:
            raise ValueError("Invalid delta format")
        dx, dy = float(delta_parts[0]), float(delta_parts[1])
        return {'command': 'MOVE', 'name': name, 'delta': (dx, dy)}
        
    def _parse_rotate(self, parts):
        """Parse ROTATE command: ROTATE [<n>] <angle>"""
        if len(parts) < 2:
            raise MissingParamsError("ROTATE requires: ROTATE [<name>] <angle>")
        
        # WW mode: ROTATE <angle> — first arg is numeric
        try:
            angle = float(parts[1])
            return {'command': 'ROTATE', 'name': None, 'angle': angle}
        except ValueError:
            pass
        
        if len(parts) < 3:
            raise ValueError("ROTATE requires: ROTATE [<name>] <angle>")
        return {'command': 'ROTATE', 'name': parts[1], 'angle': float(parts[2])}
        
    def _parse_scale(self, parts):
        """Parse SCALE command: SCALE [<n>] <factor>"""
        if len(parts) < 2:
            raise MissingParamsError("SCALE requires: SCALE [<name>] <factor>")
        
        try:
            factor = float(parts[1])
            return {'command': 'SCALE', 'name': None, 'factor': factor}
        except ValueError:
            pass
        
        if len(parts) < 3:
            raise ValueError("SCALE requires: SCALE [<name>] <factor>")
        return {'command': 'SCALE', 'name': parts[1], 'factor': float(parts[2])}
        
    def _parse_resize(self, parts):
        """Parse RESIZE command: RESIZE [<n>] <x_factor> [y_factor]"""
        if len(parts) < 2:
            raise MissingParamsError("RESIZE requires: RESIZE [<name>] <x_factor> [y_factor]")
        
        # WW mode: first arg is numeric
        try:
            x_factor = float(parts[1])
            y_factor = float(parts[2]) if len(parts) >= 3 else x_factor
            return {'command': 'RESIZE', 'name': None,
                    'x_factor': x_factor, 'y_factor': y_factor}
        except ValueError:
            pass
        
        if len(parts) < 3:
            raise ValueError("RESIZE requires: RESIZE [<name>] <x_factor> [y_factor]")
        x_factor = float(parts[2])
        y_factor = float(parts[3]) if len(parts) >= 4 else x_factor
        return {'command': 'RESIZE', 'name': parts[1],
                'x_factor': x_factor, 'y_factor': y_factor}
    
    def _parse_deform(self, parts):
        """Parse DEFORM command: DEFORM <name> AXIS=major|minor ALONG=<f> ACROSS=<f>"""
        if len(parts) < 2:
            raise MissingParamsError("DEFORM requires: DEFORM <name> AXIS=major|minor ALONG=<f> ACROSS=<f>")

        name = parts[1]
        axis = 'major'
        along = 1.0
        across = 1.0

        for part in parts[2:]:
            if '=' not in part:
                raise ValueError(f"DEFORM: expected KEY=value, got '{part}'")
            key, val = part.split('=', 1)
            key = key.upper()
            if key == 'AXIS':
                if val.lower() not in ('major', 'minor'):
                    raise ValueError(f"DEFORM AXIS must be 'major' or 'minor', got '{val}'")
                axis = val.lower()
            elif key == 'ALONG':
                along = float(val)
            elif key == 'ACROSS':
                across = float(val)
            else:
                raise ValueError(f"DEFORM: unknown parameter '{key}'")

        return {
            'command': 'DEFORM',
            'name': name,
            'axis': axis,
            'along': along,
            'across': across,
        }
        
    def _parse_group(self, parts):
        """Parse GROUP command: GROUP <group_name> <shape1> <shape2> ..."""
        if len(parts) < 3:
            raise MissingParamsError("GROUP requires: GROUP <group_name> <shape1> [shape2 ...]")
        
        group_name = parts[1]
        member_names = parts[2:]
        
        return {
            'command': 'GROUP',
            'name': group_name,
            'members': member_names
        }
        
    def _parse_ungroup(self, parts):
        """Parse UNGROUP command: UNGROUP <group_name>"""
        if len(parts) < 2:
            raise ValueError("UNGROUP requires: UNGROUP <group_name>")
        
        group_name = parts[1]
        
        return {
            'command': 'UNGROUP',
            'name': group_name
        }
        
    def _parse_extract(self, parts):
        """Parse EXTRACT command: EXTRACT <member> FROM <group>"""
        if len(parts) < 4:
            raise MissingParamsError("EXTRACT requires: EXTRACT <member> FROM <group>")
        
        if parts[2].upper() != 'FROM':
            raise ValueError("EXTRACT syntax: EXTRACT <member> FROM <group>")
        
        member_name = parts[1]
        group_name = parts[3]
        
        return {
            'command': 'EXTRACT',
            'member': member_name,
            'group': group_name
        }
        
    def _parse_delete(self, parts):
        """Parse DELETE command: DELETE <shape_name> [CONFIRM]"""
        if len(parts) < 2:
            raise MissingParamsError("DELETE requires: DELETE <shape>")
        
        shape_name = parts[1]
        
        # Check for CONFIRM flag
        confirm = False
        if len(parts) >= 3 and parts[2].upper() == 'CONFIRM':
            confirm = True
        
        return {
            'command': 'DELETE',
            'name': shape_name,
            'confirm': confirm
        }
    
    def _parse_rename(self, parts):
        """Parse RENAME command: RENAME <old_name> <new_name>"""
        if len(parts) < 3:
            raise MissingParamsError("RENAME requires: RENAME <old_name> <new_name>")
        
        return {
            'command': 'RENAME',
            'old_name': parts[1],
            'new_name': parts[2]
        }
    
    def _parse_workwith(self, parts):
        """Parse WORKWITH command: WORKWITH [<shape>|OFF]
        
        WORKWITH <shape>  - Set implicit shape context
        WORKWITH OFF      - Clear context
        WORKWITH          - Clear context
        """
        if len(parts) < 2 or parts[1].upper() == 'OFF':
            return {'command': 'WORKWITH', 'name': None}
        return {'command': 'WORKWITH', 'name': parts[1]}

    def _parse_grid(self, parts):
        """Parse GRID command: GRID | GRID ON | GRID OFF | GRID <spacing>

        Bare GRID reports the current state. A spacing also turns the grid
        on; it may be a decimal, and counts viewport units when the
        viewport has a SIZE (pixels otherwise) - the executor decides.
        """
        if len(parts) < 2:
            return {'command': 'GRID', 'show': None, 'spacing': None}
        if len(parts) > 2:
            raise ValueError("GRID takes one argument: GRID ON | OFF | <spacing>")
        arg = parts[1].upper()
        if arg == 'ON':
            return {'command': 'GRID', 'show': True, 'spacing': None}
        if arg == 'OFF':
            return {'command': 'GRID', 'show': False, 'spacing': None}
        try:
            spacing = float(parts[1])
        except ValueError:
            raise ValueError("GRID requires ON, OFF, or a spacing (px, or units with VIEWPORT SIZE)")
        if spacing <= 0:
            raise ValueError("GRID spacing must be positive")
        return {'command': 'GRID', 'show': True, 'spacing': spacing}

    def _parse_ticks(self, parts):
        """Parse TICKS command:
            TICKS                                   - report state
            TICKS ON | OFF                          - show/hide
            TICKS <spacing> [MAJOR <n>] [LABELS] [ALL]

        Spacing counts viewport units when the viewport has a SIZE,
        pixels otherwise (the executor decides).
        """
        if len(parts) < 2:
            return {'command': 'TICKS', 'show': None, 'spacing': None}
        arg = parts[1].upper()
        if arg in ('ON', 'OFF'):
            if len(parts) > 2:
                raise ValueError(f"TICKS {arg} takes no further arguments")
            return {'command': 'TICKS', 'show': arg == 'ON', 'spacing': None}
        try:
            spacing = float(parts[1])
        except ValueError:
            raise ValueError("TICKS requires ON, OFF, or a spacing: TICKS <n> [MAJOR <m>] [LABELS] [ALL]")
        if spacing <= 0:
            raise ValueError("TICKS spacing must be positive")
        result = {'command': 'TICKS', 'show': True, 'spacing': spacing,
                  'major': None, 'labels': False, 'all': False}
        i = 2
        while i < len(parts):
            word = parts[i].upper()
            if word == 'MAJOR':
                if i + 1 >= len(parts):
                    raise ValueError("MAJOR needs a count: MAJOR <n>")
                try:
                    major = int(parts[i + 1])
                except ValueError:
                    raise ValueError("MAJOR must be a whole number of ticks")
                if major < 2:
                    raise ValueError("MAJOR must be 2 or more")
                result['major'] = major
                i += 2
            elif word == 'LABELS':
                result['labels'] = True
                i += 1
            elif word == 'ALL':
                result['all'] = True
                i += 1
            else:
                raise ValueError(f"Unknown TICKS option '{parts[i]}' (MAJOR <n>, LABELS, ALL)")
        return result

    def _parse_markers(self, parts):
        """Parse MARKERS command: MARKERS | MARKERS ON | MARKERS TOP | MARKERS OFF

        ON draws the markers under shapes (a shape covering one hides it),
        TOP draws them over shapes so every marker shows.
        """
        if len(parts) < 2:
            return {'command': 'MARKERS', 'mode': None}
        if len(parts) > 2:
            raise ValueError("MARKERS takes one argument: MARKERS ON | TOP | OFF")
        arg = parts[1].upper()
        modes = {'ON': 'under', 'UNDER': 'under', 'TOP': 'top', 'OFF': 'off'}
        if arg not in modes:
            raise ValueError("MARKERS requires ON (under shapes), TOP (over shapes) or OFF")
        return {'command': 'MARKERS', 'mode': modes[arg]}

    def _parse_viewport(self, parts):
        """Parse VIEWPORT command: VIEWPORT <w>,<h> [SIZE <uw>,<uh>] | VIEWPORT OFF

        Values >= 1 are treated as absolute pixels.
        Values 0 < v < 1 are treated as ratio multipliers against 768.
        SIZE gives the physical size the viewport stands for (any unit),
        which GRID and TICKS spacing then count in.
        VIEWPORT OFF or bare VIEWPORT clears the border.
        """
        CANVAS_SIZE = 768

        if len(parts) < 2 or parts[1].upper() == 'OFF':
            return {'command': 'VIEWPORT', 'width': None, 'height': None, 'size': None}

        size = None
        if len(parts) > 2:
            if parts[2].upper() != 'SIZE' or len(parts) != 4 or ',' not in parts[3]:
                raise ValueError("VIEWPORT requires: VIEWPORT <w>,<h> [SIZE <width>,<height>]")
            try:
                size = tuple(float(v) for v in parts[3].split(',', 1))
            except ValueError:
                raise ValueError("VIEWPORT SIZE width and height must be numbers")
            if size[0] <= 0 or size[1] <= 0:
                raise ValueError("VIEWPORT SIZE must be positive")

        raw = parts[1]
        if ',' not in raw:
            raise ValueError("VIEWPORT requires: VIEWPORT <w>,<h> or VIEWPORT OFF")

        w_str, h_str = raw.split(',', 1)
        try:
            w_val = float(w_str)
            h_val = float(h_str)
        except ValueError:
            raise ValueError("VIEWPORT width and height must be numbers")

        # Ratio mode: any value that is a float with fractional part, or explicitly < 1
        def resolve(v):
            if v < 1.0:
                # Ratio — multiply against canvas size
                return int(round(v * CANVAS_SIZE))
            else:
                return int(round(v))

        # Treat as ratio if either value was written as a float < 1
        # (detect by checking the original string for a decimal point AND value < 1)
        def is_ratio(s, v):
            return '.' in s

        w_px = int(round(w_val * CANVAS_SIZE)) if is_ratio(w_str, w_val) else int(round(w_val))
        h_px = int(round(h_val * CANVAS_SIZE)) if is_ratio(h_str, h_val) else int(round(h_val))

        if w_px <= 0 or h_px <= 0:
            raise ValueError("VIEWPORT dimensions must be positive")
        if w_px > CANVAS_SIZE or h_px > CANVAS_SIZE:
            raise ValueError(
                f"VIEWPORT dimensions cannot exceed canvas size ({CANVAS_SIZE}px)"
            )

        return {'command': 'VIEWPORT', 'width': w_px, 'height': h_px, 'size': size}

    LOG_SUBCOMMANDS = ('LIST', 'SHOW', 'DIFF', 'VARYING', 'REPORT')

    def _parse_log(self, parts):
        """Parse LOG command: LOG LIST|SHOW|DIFF|VARYING|REPORT [args...]"""
        if len(parts) < 2:
            raise MissingParamsError("LOG requires: LOG LIST|SHOW|DIFF|VARYING|REPORT [args...]")
        sub = parts[1].upper()
        if sub not in self.LOG_SUBCOMMANDS:
            raise ValueError(f"LOG subcommand must be one of {', '.join(self.LOG_SUBCOMMANDS)}")
        return {'command': 'LOG', 'subcommand': sub.lower(), 'args': parts[2:]}

    def _parse_note(self, parts):
        """Parse NOTE command: NOTE [<run>] <text>"""
        if len(parts) < 2:
            raise MissingParamsError("NOTE requires: NOTE [<run>] <text>")
        run_id = None
        if len(parts) > 2 and re.fullmatch(r'r\d+', parts[1], re.IGNORECASE):
            run_id = parts[1]
            parts = parts[1:]
        return {'command': 'NOTE', 'run': run_id, 'text': ' '.join(parts[1:])}

    def _parse_help(self, parts):
        """Parse HELP command: HELP [<command>]"""
        topic = parts[1].upper() if len(parts) >= 2 else None
        return {'command': 'HELP', 'topic': topic}

    def _parse_switch(self, parts):
        """Parse SWITCH command: SWITCH WIP|MAIN"""
        if len(parts) < 2:
            raise MissingParamsError("SWITCH requires: SWITCH WIP|MAIN")
        
        target = parts[1].upper()
        
        if target not in ['WIP', 'MAIN']:
            raise ValueError("SWITCH target must be WIP or MAIN")
        
        return {
            'command': 'SWITCH',
            'target': target
        }
        
    def _parse_promote(self, parts):
        """Parse PROMOTE command: PROMOTE [COPY] <shape> [AS <newname>]"""
        return self._parse_transfer('PROMOTE', parts)

    def _parse_unpromote(self, parts):
        """Parse UNPROMOTE command: UNPROMOTE [COPY] <shape> [AS <newname>]"""
        return self._parse_transfer('UNPROMOTE', parts)

    def _parse_transfer(self, command, parts):
        """Shared PROMOTE/UNPROMOTE syntax: <CMD> [COPY] <shape> [AS <newname>]"""
        syntax = f"{command} [COPY] <shape> [AS <newname>]"
        if len(parts) < 2:
            raise MissingParamsError(f"{command} requires: {syntax}")

        rest = parts[1:]
        mode = 'move'
        if rest[0].upper() == 'COPY':
            mode = 'copy'
            rest = rest[1:]
            if not rest:
                raise ValueError(f"{command} COPY requires shape name")

        shape_name = rest[0]
        new_name = None
        if len(rest) > 1:
            if rest[1].upper() != 'AS' or len(rest) != 3:
                raise ValueError(f"{command}: expected {syntax}")
            new_name = rest[2]

        return {
            'command': command,
            'name': shape_name,
            'mode': mode,
            'new_name': new_name,
        }

    def _parse_layer(self, parts):
        """Parse LAYER command (MAIN canvas layers):

            LAYER [LIST]
            LAYER NEW <name> [ABOVE|BELOW <layer>]
            LAYER COPY <src> <new>
            LAYER USE <name>
            LAYER SHOW|HIDE|LOCK|UNLOCK <name>
            LAYER ORDER <name> TOP|BOTTOM|UP|DOWN|ABOVE <layer>|BELOW <layer>
            LAYER STYLE <name> ASIS|WIRE|GRAY [value]
            LAYER RENAME <old> <new>
            LAYER DELETE <name> [CONFIRM]
            LAYER MOVE <shape> <layer>
            LAYER RESET
            LAYER ACCEPT <name>
        """
        args = parts[1:]
        if not args:
            return {'command': 'LAYER', 'action': 'LIST'}
        action = args[0].upper()
        rest = args[1:]

        def need(n, syntax):
            if len(rest) != n:
                raise ValueError(f"Usage: LAYER {syntax}")

        if action in ('LIST', 'RESET'):
            need(0, action)
            return {'command': 'LAYER', 'action': action}
        if action == 'NEW':
            if len(rest) == 1:
                return {'command': 'LAYER', 'action': 'NEW', 'name': rest[0],
                        'where': None, 'ref': None}
            need(3, "NEW <name> [ABOVE|BELOW <layer>]")
            where = rest[1].upper()
            if where not in ('ABOVE', 'BELOW'):
                raise ValueError("Usage: LAYER NEW <name> [ABOVE|BELOW <layer>]")
            return {'command': 'LAYER', 'action': 'NEW', 'name': rest[0],
                    'where': where, 'ref': rest[2]}
        if action == 'COPY':
            need(2, "COPY <src> <new>")
            return {'command': 'LAYER', 'action': 'COPY', 'name': rest[0],
                    'new_name': rest[1]}
        if action in ('USE', 'SHOW', 'HIDE', 'LOCK', 'UNLOCK', 'ACCEPT'):
            need(1, f"{action} <name>")
            return {'command': 'LAYER', 'action': action, 'name': rest[0]}
        if action == 'ORDER':
            syntax = "ORDER <name> TOP|BOTTOM|UP|DOWN|ABOVE <layer>|BELOW <layer>"
            if len(rest) < 2:
                raise ValueError(f"Usage: LAYER {syntax}")
            where = rest[1].upper()
            if where in ('TOP', 'BOTTOM', 'UP', 'DOWN'):
                need(2, syntax)
                ref = None
            elif where in ('ABOVE', 'BELOW'):
                need(3, syntax)
                ref = rest[2]
            else:
                raise ValueError(f"Usage: LAYER {syntax}")
            return {'command': 'LAYER', 'action': 'ORDER', 'name': rest[0],
                    'where': where, 'ref': ref}
        if action == 'STYLE':
            syntax = "STYLE <name> ASIS|WIRE|GRAY [value]"
            if len(rest) < 2:
                raise ValueError(f"Usage: LAYER {syntax}")
            style = rest[1].upper()
            if style not in ('ASIS', 'WIRE', 'GRAY'):
                raise ValueError(f"Usage: LAYER {syntax}")
            if style != 'GRAY':
                need(2, syntax)
            elif len(rest) > 3:
                raise ValueError(f"Usage: LAYER {syntax}")
            return {'command': 'LAYER', 'action': 'STYLE', 'name': rest[0],
                    'style': style, 'value': rest[2] if len(rest) == 3 else None}
        if action == 'RENAME':
            need(2, "RENAME <old> <new>")
            return {'command': 'LAYER', 'action': 'RENAME', 'name': rest[0],
                    'new_name': rest[1]}
        if action == 'DELETE':
            if len(rest) == 2 and rest[1].upper() == 'CONFIRM':
                confirm = True
            else:
                need(1, "DELETE <name> [CONFIRM]")
                confirm = False
            return {'command': 'LAYER', 'action': 'DELETE', 'name': rest[0],
                    'confirm': confirm}
        if action == 'MOVE':
            need(2, "MOVE <shape> <layer>")
            return {'command': 'LAYER', 'action': 'MOVE', 'shape': rest[0],
                    'layer': rest[1]}
        raise ValueError(
            f"Unknown LAYER action '{args[0]}'. Use LIST, NEW, COPY, USE, SHOW, HIDE, "
            "LOCK, UNLOCK, ORDER, STYLE, RENAME, DELETE, MOVE, RESET or ACCEPT"
        )

    def _parse_stash(self, parts):
        """Parse STASH command: STASH <shape>"""
        if len(parts) < 2:
            raise MissingParamsError("STASH requires: STASH <shape>")
        
        shape_name = parts[1]
        
        return {
            'command': 'STASH',
            'name': shape_name
        }
        
    def _parse_unstash(self, parts):
        """Parse UNSTASH command: UNSTASH [MOVE] <shape>"""
        if len(parts) < 2:
            raise MissingParamsError("UNSTASH requires: UNSTASH [MOVE] <shape>")
        
        # Check for MOVE modifier
        if parts[1].upper() == 'MOVE':
            if len(parts) < 3:
                raise ValueError("UNSTASH MOVE requires shape name")
            mode = 'move'
            shape_name = parts[2]
        else:
            mode = 'copy'  # Default: keep in stash
            shape_name = parts[1]
        
        return {
            'command': 'UNSTASH',
            'name': shape_name,
            'mode': mode
        }
        
    def _parse_store(self, parts):
        """Parse STORE command: STORE [GLOBAL|POINTS] <shape> [w h]
        
        STORE <shape> - Save to project store
        STORE GLOBAL <shape> - Save to global library
        STORE POINTS <shape> [w h] - Export point list to interface directory
        """
        if len(parts) < 2:
            raise MissingParamsError("STORE requires: STORE [GLOBAL|POINTS] <shape> [w h]")
        
        # Check for POINTS modifier - mutually exclusive with GLOBAL
        if parts[1].upper() == 'POINTS':
            if len(parts) < 3:
                raise ValueError("STORE POINTS requires shape name")
            if parts[2].upper() == 'GLOBAL':
                raise ValueError("STORE POINTS and GLOBAL are mutually exclusive")
            
            shape_name = parts[2]
            
            if len(parts) == 3:
                source_w, source_h = 768, 768
            elif len(parts) == 5:
                try:
                    source_w = int(parts[3])
                    source_h = int(parts[4])
                except ValueError:
                    raise ValueError("STORE POINTS w and h must be integers")
                if source_w < 1 or source_h < 1:
                    raise ValueError("STORE POINTS w and h must be positive")
            else:
                raise ValueError("STORE POINTS requires both w and h, or neither")
            
            return {
                'command': 'STORE',
                'name': shape_name,
                'scope': 'points',
                'source_w': source_w,
                'source_h': source_h
            }
        
        # Check for GLOBAL modifier
        if parts[1].upper() == 'GLOBAL':
            if len(parts) < 3:
                raise ValueError("STORE GLOBAL requires shape name")
            if parts[2].upper() == 'POINTS':
                raise ValueError("STORE GLOBAL and POINTS are mutually exclusive")
            scope = 'global'
            shape_name = parts[2]
        else:
            scope = 'project'
            shape_name = parts[1]
        
        return {
            'command': 'STORE',
            'name': shape_name,
            'scope': scope
        }
        
    def _parse_as_name(self, parts, usage):
        """Parse '<cmd> <path> [AS <name>]'; return (path, as_name or None)"""
        if len(parts) == 2:
            return parts[1], None
        if len(parts) == 4 and parts[2].upper() == 'AS':
            return parts[1], parts[3]
        raise ValueError(f"Usage: {usage}")

    def _parse_load(self, parts):
        """Parse LOAD command: LOAD <shape> [AS <name>]

        Searches project store first, then global library
        """
        if len(parts) < 2:
            raise MissingParamsError("LOAD requires: LOAD <shape> [AS <name>]")

        shape_name, as_name = self._parse_as_name(parts, "LOAD <shape> [AS <name>]")

        return {
            'command': 'LOAD',
            'name': shape_name,
            'as_name': as_name,
        }

    def _parse_regen(self, parts):
        """Parse REGEN command: REGEN <output path> [AS <name>]"""
        if len(parts) < 2:
            raise MissingParamsError("REGEN requires: REGEN <output path> [AS <name>]")
        path, as_name = self._parse_as_name(parts, "REGEN <output path> [AS <name>]")
        return {
            'command': 'REGEN',
            'path': path,
            'as_name': as_name,
        }
        
    def _parse_import(self, parts):
        """Parse IMPORT command: IMPORT <path>
        
        Path is relative to the interface directory. Subdirectories are
        allowed (e.g. sa225/drawing_1). The .json extension is optional.
        """
        if len(parts) < 2:
            raise MissingParamsError("IMPORT requires: IMPORT <path>")
        
        rel_path = parts[1]
        
        # Containment: no absolute paths, no parent traversal
        if rel_path.startswith('/') or rel_path.startswith('\\'):
            raise ValueError("IMPORT path must be relative to the interface directory")
        if '..' in rel_path.replace('\\', '/').split('/'):
            raise ValueError("IMPORT path may not contain '..'")
        
        return {
            'command': 'IMPORT',
            'path': rel_path
        }
        
    def _parse_save_project(self, parts):
        """Parse SAVE_PROJECT command: SAVE_PROJECT <filename>"""
        if len(parts) < 2:
            raise MissingParamsError("SAVE_PROJECT requires: SAVE_PROJECT <filename>")
        
        filename = parts[1]
        if not filename.endswith('.shapestudio'):
            filename += '.shapestudio'
        
        return {
            'command': 'SAVE_PROJECT',
            'filename': filename
        }
        
    def _parse_load_project(self, parts):
        """Parse LOAD_PROJECT command: LOAD_PROJECT <filename>"""
        if len(parts) < 2:
            raise MissingParamsError("LOAD_PROJECT requires: LOAD_PROJECT <filename>")
        
        filename = parts[1]
        if not filename.endswith('.shapestudio'):
            filename += '.shapestudio'
        
        return {
            'command': 'LOAD_PROJECT',
            'filename': filename
        }
        
    def _parse_clear(self, parts):
        """Parse CLEAR command: CLEAR [WIP|MAIN|STASH] [ALL]"""
        target = None
        require_all = False
        
        if len(parts) >= 2:
            token = parts[1].upper()
            if token in ['WIP', 'MAIN', 'STASH']:
                target = token
                # Check for ALL in third position
                if len(parts) >= 3 and parts[2].upper() == 'ALL':
                    require_all = True
            elif token == 'ALL':
                # CLEAR ALL - clears active canvas
                require_all = True
        
        return {
            'command': 'CLEAR',
            'target': target,  # None means active canvas
            'all': require_all
        }
        
    def _parse_list(self, parts):
        """Parse LIST command: LIST [WIP|MAIN|STASH|STORE|GLOBAL|PROC|PRESET]
        
        LIST PROC - List available procedural methods
        LIST PRESET <method> - List presets for a method
        """
        target = None
        method_name = None
        
        if len(parts) >= 2:
            target = parts[1].upper()
            
            # Handle LIST PRESET <method>
            if target == 'PRESET':
                if len(parts) < 3:
                    raise ValueError("LIST PRESET requires method name")
                method_name = parts[2]
                return {
                    'command': 'LIST_PRESET',
                    'method': method_name
                }
            
            # Validate target
            if target not in ['WIP', 'MAIN', 'STASH', 'STORE', 'GLOBAL', 'PROC']:
                raise ValueError("LIST target must be WIP, MAIN, STASH, STORE, GLOBAL, PROC, or PRESET <method>")
        
        return {
            'command': 'LIST',
            'target': target  # None means active canvas
        }
        
    def _parse_info(self, parts):
        """Parse INFO command: INFO <shape> or INFO PROC <method>"""
        if len(parts) < 2:
            raise MissingParamsError("INFO requires: INFO <shape> or INFO PROC <method>")
        
        # Check for INFO PROC <method>
        if parts[1].upper() == 'PROC':
            if len(parts) < 3:
                raise ValueError("INFO PROC requires method name")
            return {
                'command': 'INFO_PROC',
                'method': parts[2]
            }
        
        # Regular shape info
        shape_name = parts[1]
        
        return {
            'command': 'INFO',
            'name': shape_name
        }
        
    def _parse_save(self, parts):
        """Parse SAVE command: SAVE <filename>"""
        if len(parts) < 2:
            raise MissingParamsError("SAVE requires: SAVE <filename>")
        
        filename = parts[1]
        if not filename.endswith('.png'):
            filename += '.png'
        
        return {
            'command': 'SAVE',
            'filename': filename
        }
    
    def _parse_run(self, parts):
        """Parse RUN command: RUN <scriptfile> [label|executable_name|--ALL]"""
        if len(parts) < 2:
            raise MissingParamsError("RUN requires: RUN <scriptfile> [label|executable_name|--ALL]")
        
        scriptfile = parts[1]
        label = parts[2] if len(parts) > 2 else None
        
        return {
            'command': 'RUN',
            'scriptfile': scriptfile,
            'executable': label  # Used for both JSON sections and .txt labels
        }
    
    def _parse_batch(self, parts):
        """Parse BATCH command:
        BATCH <count> <scriptfile> [executable_name] <output_prefix> [WIP|MAIN] [STORE] [ON <shape>]"""
        if len(parts) < 4:
            raise MissingParamsError("BATCH requires: BATCH <count> <scriptfile> [executable_name] <output_prefix> [WIP|MAIN]")
        
        try:
            count = int(parts[1])
        except ValueError:
            raise ValueError("BATCH count must be an integer")
        
        if count < 1:
            raise ValueError("BATCH count must be at least 1")
        
        scriptfile = parts[2]
        
        # Pre-scan for optional STORE flag and ON <shape> (position-independent)
        store_shapes = False
        on_shape = None
        filtered_parts = []
        k = 0
        while k < len(parts):
            p = parts[k]
            if k > 0 and p.upper() == 'ON':
                if k + 1 >= len(parts):
                    raise ValueError("BATCH ON needs a shape name: ... ON <shape>")
                if on_shape is not None:
                    raise ValueError("BATCH ON can be given only once")
                on_shape = parts[k + 1]
                k += 2
                continue
            if p.upper() == 'STORE':
                store_shapes = True
            else:
                filtered_parts.append(p)
            k += 1
        parts = filtered_parts
        if len(parts) < 4:
            raise MissingParamsError("BATCH requires: BATCH <count> <scriptfile> [executable_name] <output_prefix> [WIP|MAIN]")

        # Determine if executable name is provided (for new format)
        # If 4th param is all caps, it's the canvas target (old format)
        # Otherwise it's either executable name or output prefix
        if len(parts) == 4:
            # BATCH count script prefix
            # Old format - no executable
            output_prefix = parts[3]
            executable = None
            target_canvas = 'MAIN'
        elif len(parts) == 5:
            # Could be:
            # BATCH count script prefix canvas (old)
            # BATCH count script executable prefix (new)
            if parts[4].upper() in ['WIP', 'MAIN']:
                # Old format with canvas
                output_prefix = parts[3]
                executable = None
                target_canvas = parts[4].upper()
            else:
                # New format: executable + prefix
                executable = parts[3]
                output_prefix = parts[4]
                target_canvas = 'MAIN'
        else:  # len >= 6
            # BATCH count script executable prefix canvas
            executable = parts[3]
            output_prefix = parts[4]
            target_canvas = parts[5].upper() if len(parts) >= 6 else 'MAIN'
            if target_canvas not in ['WIP', 'MAIN']:
                raise ValueError("BATCH target canvas must be WIP or MAIN")
        
        return {
            'command': 'BATCH',
            'count': count,
            'scriptfile': scriptfile,
            'executable': executable,
            'output_prefix': output_prefix,
            'target_canvas': target_canvas,
            'store_shapes': store_shapes,
            'on_shape': on_shape,
        }
        
    def _parse_proc(self, parts):
        """Parse PROC command: PROC <method> <name> [PARAM=value ...]
        
        Example: PROC dynamic_polygon shape1 VERTICES=5 BOUNDS=100,100,600,600
        """
        if len(parts) < 3:
            raise MissingParamsError("PROC requires: PROC <method> <name> [PARAM=value ...]")
        
        method_name = parts[1]
        shape_name = parts[2]
        
        # Parse parameter assignments
        params = {}
        for i in range(3, len(parts)):
            part = parts[i]
            if '=' not in part:
                raise ValueError(f"Invalid parameter format: '{part}'. Expected PARAM=value")
            
            key, value = part.split('=', 1)
            params[key.strip().upper()] = value.strip()
        
        return {
            'command': 'PROC',
            'method': method_name,
            'name': shape_name,
            'params': params
        }
    
    def _parse_animate(self, parts):
        """Parse ANIMATE command: ANIMATE <base_name> [FPS=<n>] [LOOP=<true|false>]"""
        if len(parts) < 2:
            raise MissingParamsError("ANIMATE requires: ANIMATE <base_name> [FPS=n] [LOOP=true|false]")
        
        base_name = parts[1]
        fps = 2  # default
        loop = False  # default
        
        # Parse optional parameters
        for i in range(2, len(parts)):
            part = parts[i]
            if '=' not in part:
                raise ValueError(f"Invalid parameter format: '{part}'. Expected PARAM=value")
            
            key, value = part.split('=', 1)
            key = key.strip().upper()
            value = value.strip()
            
            if key == 'FPS':
                try:
                    fps = int(value)
                    if fps < 1 or fps > 10:
                        raise ValueError("FPS must be between 1 and 10")
                except ValueError as e:
                    raise ValueError(f"Invalid FPS value: '{value}'. Must be integer 1-10")
            
            elif key == 'LOOP':
                loop = value.upper() in ['TRUE', '1', 'YES', 'ON']
            
            else:
                raise ValueError(f"Unknown parameter: {key}")
        
        return {
            'command': 'ANIMATE',
            'base_name': base_name,
            'fps': fps,
            'loop': loop
        }

    def _parse_width(self, parts):
        """Parse WIDTH command: WIDTH [<n>] <width>"""
        if len(parts) < 2:
            raise MissingParamsError("WIDTH requires: WIDTH [<name>] <width>")
        
        if len(parts) == 2:
            width = int(parts[1])
            if width < 1:
                raise ValueError("Width must be at least 1")
            return {'command': 'WIDTH', 'name': None, 'width': width}
        
        width = int(parts[2])
        if width < 1:
            raise ValueError("Width must be at least 1")
        return {'command': 'WIDTH', 'name': parts[1], 'width': width}

    def _parse_color_value(self, color_str):
        """Parse color from various formats to hex or named color
        
        Supports:
            - Named: 'red', 'blue', etc.
            - Hex: '#FF0000' or '#F00'
            - RGB: 'rgb(255,0,0)' or '255,0,0'
            - HSV: 'hsv(360,100,100)' or '360,100,100'
        
        Returns hex string or named color
        """
        import colorsys
        
        color = color_str.strip()
        
        # Hex color
        if color.startswith('#'):
            # Validate hex format
            if len(color) == 4:  # #RGB
                return '#' + ''.join([c*2 for c in color[1:]])  # Convert to #RRGGBB
            elif len(color) == 7:  # #RRGGBB
                return color
            else:
                raise ValueError(f"Invalid hex color format: {color}")
        
        # RGB format: rgb(255,0,0) or 255,0,0
        if color.lower().startswith('rgb(') or (',' in color and not color.lower().startswith('hsv')):
            # Extract numbers
            if color.lower().startswith('rgb('):
                color = color[4:-1]  # Remove 'rgb(' and ')'
            
            parts = [int(x.strip()) for x in color.split(',')]
            if len(parts) != 3:
                raise ValueError("RGB requires 3 values: r,g,b")
            
            r, g, b = parts
            if not all(0 <= v <= 255 for v in [r, g, b]):
                raise ValueError("RGB values must be 0-255")
            
            return f'#{r:02x}{g:02x}{b:02x}'
        
        # HSV format: hsv(360,100,100) or 360,100,100
        if color.lower().startswith('hsv('):
            color = color[4:-1]  # Remove 'hsv(' and ')'
            parts = [float(x.strip()) for x in color.split(',')]
            if len(parts) != 3:
                raise ValueError("HSV requires 3 values: h,s,v")
            
            h, s, v = parts
            if not (0 <= h <= 360):
                raise ValueError("Hue must be 0-360")
            if not (0 <= s <= 100 and 0 <= v <= 100):
                raise ValueError("Saturation and Value must be 0-100")
            
            # Convert to RGB (colorsys expects 0-1 range)
            r, g, b = colorsys.hsv_to_rgb(h/360, s/100, v/100)
            r, g, b = int(r*255), int(g*255), int(b*255)
            
            return f'#{r:02x}{g:02x}{b:02x}'
        
        # Named color - return as-is (PIL will validate)
        return color

    def _parse_color(self, parts):
        """Parse COLOR command: COLOR [<n>] <color>"""
        if len(parts) < 2:
            raise MissingParamsError("COLOR requires: COLOR [<name>] <color>")
        
        if len(parts) == 2:
            # WW mode: COLOR <color>
            return {'command': 'COLOR', 'name': None,
                    'color': self._parse_color_value(parts[1])}
        
        color = self._parse_color_value(parts[2])
        return {'command': 'COLOR', 'name': parts[1], 'color': color}

    def _parse_fill(self, parts):
        """Parse FILL command: FILL [<n>] <color|NONE>"""
        if len(parts) < 2:
            raise MissingParamsError("FILL requires: FILL [<name>] <color|NONE>")
        
        if len(parts) == 2:
            raw = parts[1]
            fill = None if raw.upper() == 'NONE' else self._parse_color_value(raw)
            return {'command': 'FILL', 'name': None, 'fill': fill}
        
        raw = parts[2]
        fill = None if raw.upper() == 'NONE' else self._parse_color_value(raw)
        return {'command': 'FILL', 'name': parts[1], 'fill': fill}

    def _parse_alpha(self, parts):
        """Parse ALPHA command: ALPHA [<n>] <value>"""
        if len(parts) < 2:
            raise MissingParamsError("ALPHA requires: ALPHA [<name>] <value>")
        
        if len(parts) == 2:
            alpha = float(parts[1])
            if alpha < 0 or alpha > 1:
                raise ValueError("Alpha must be between 0 and 1")
            return {'command': 'ALPHA', 'name': None, 'alpha': alpha}
        
        alpha = float(parts[2])
        if alpha < 0 or alpha > 1:
            raise ValueError("Alpha must be between 0 and 1")
        return {'command': 'ALPHA', 'name': parts[1], 'alpha': alpha}

    def _parse_zorder(self, parts):
        """Parse ZORDER command: ZORDER [<n>] <value>"""
        if len(parts) < 2:
            raise MissingParamsError("ZORDER requires: ZORDER [<name>] <value>")
        
        if len(parts) == 2:
            return {'command': 'ZORDER', 'name': None, 'z_coord': int(parts[1])}
        
        return {'command': 'ZORDER', 'name': parts[1], 'z_coord': int(parts[2])}

    def _parse_exit(self, parts):
        """Parse EXIT or QUIT command: EXIT or QUIT"""
        return {
            'command': 'EXIT'
        }
    
    def _parse_validate(self, parts):
        """Parse VALIDATE command: VALIDATE <scriptfile>"""
        if len(parts) < 2:
            raise MissingParamsError("VALIDATE requires: VALIDATE <scriptfile>")
        
        scriptfile = parts[1]
        
        return {
            'command': 'VALIDATE',
            'scriptfile': scriptfile
        }
    
    def _parse_list(self, parts):
        """Parse LIST command: LIST [WIP|MAIN|STASH|STORE|GLOBAL|PROC|PRESET|EXECUTABLES]
        
        LIST PROC - List available procedural methods
        LIST PRESET <method> - List presets for a method  
        LIST EXECUTABLES <scriptfile> - List executables in template script
        """
        target = None
        method_name = None
        scriptfile = None
        
        if len(parts) >= 2:
            target = parts[1].upper()
            
            # Handle LIST PRESET <method>
            if target == 'PRESET':
                if len(parts) < 3:
                    raise ValueError("LIST PRESET requires method name")
                method_name = parts[2]
                return {
                    'command': 'LIST_PRESET',
                    'method': method_name
                }
            
            # Handle LIST EXECUTABLES <scriptfile>
            if target == 'EXECUTABLES':
                if len(parts) < 3:
                    raise ValueError("LIST EXECUTABLES requires scriptfile")
                scriptfile = parts[2]
                return {
                    'command': 'LIST',
                    'target': target,
                    'scriptfile': scriptfile
                }
            
            # Validate target
            if target not in ['WIP', 'MAIN', 'STASH', 'STORE', 'GLOBAL', 'PROC']:
                raise ValueError("LIST target must be WIP, MAIN, STASH, STORE, GLOBAL, PROC, or EXECUTABLES <file>")

            # LIST STORE|GLOBAL <subdir>
            if len(parts) >= 3:
                if target not in ('STORE', 'GLOBAL'):
                    raise ValueError(f"LIST {target} takes no further arguments")
                return {
                    'command': 'LIST',
                    'target': target,
                    'scriptfile': None,
                    'subdir': parts[2],
                }

        return {
            'command': 'LIST',
            'target': target,  # None means active canvas
            'scriptfile': scriptfile
        }

    def _parse_reset_zorder(self, parts):
        """Parse RESET_ZORDER command: RESET_ZORDER [value]
        
        Resets the canvas z-order counter to initial value (or specified value)
        
        Examples:
            RESET_ZORDER        # Reset to config default (0)
            RESET_ZORDER 10     # Reset to 10
        """
        value = None
        
        if len(parts) > 1:
            # Explicit value provided
            try:
                value = int(parts[1])
            except ValueError:
                raise ValueError(f"RESET_ZORDER value must be an integer, got: {parts[1]}")
        
        return {
            'command': 'RESET_ZORDER',
            'value': value  # None means use config default
        }
    
    def _parse_enhance(self, parts):
        """Parse ENHANCE command"""
        if len(parts) < 3:
            raise MissingParamsError("ENHANCE requires: ENHANCE <method> <shape> INTENT=\"...\"")
        
        method = parts[1].lower()
        shape_name = parts[2]
        
        # Parse INTENT parameter
        intent_str = None
        for part in parts[3:]:
            if part.upper().startswith('INTENT='):
                intent_str = part[7:]
                if intent_str.startswith('"') and intent_str.endswith('"'):
                    intent_str = intent_str[1:-1]
                elif intent_str.startswith("'") and intent_str.endswith("'"):
                    intent_str = intent_str[1:-1]
                break
        
        if intent_str is None:
            raise ValueError("ENHANCE requires INTENT parameter")
        
        intent_dict = {}
        if intent_str.strip():
            for pair in intent_str.split(','):
                if ':' not in pair:
                    raise ValueError(f"Invalid intent: '{pair}' (expected key:value)")
                key, value = pair.split(':', 1)
                intent_dict[key.strip()] = value.strip()
        
        return {
            'command': 'ENHANCE',
            'method': method,
            'shape': shape_name,
            'intent': intent_dict
        }
    
    def _parse_config(self, parts):
        """Parse CONFIG command: CONFIG <path> <value>  |  CONFIG <path>  (read)"""
        if len(parts) < 2:
            raise MissingParamsError("CONFIG requires: CONFIG <path> [value]")
        
        path = parts[1]
        value = parts[2] if len(parts) > 2 else None
        
        return {
            'command': 'CONFIG',
            'path': path,
            'value': value,
        }
    
    def _parse_compose(self, parts):
        """Parse COMPOSE command: only valid as a JSON dict command,
        not as a typed string. Raises if invoked from command bar."""
        raise MissingParamsError(
            "COMPOSE is only valid inside an executable JSON command list.\n"
            "Use: {\"command\": \"COMPOSE\", \"compose_parameters\": {...}}"
        )
    
    def _parse_reflect(self, parts):
        """Parse REFLECT command: REFLECT <name> AXIS=horizontal|vertical|major|minor"""
        if len(parts) < 2:
            raise MissingParamsError(
                "REFLECT requires: REFLECT <name> AXIS=horizontal|vertical|major|minor"
            )

        name = parts[1]
        axis = 'horizontal'

        for part in parts[2:]:
            if '=' not in part:
                raise ValueError(f"REFLECT: expected KEY=value, got '{part}'")
            key, val = part.split('=', 1)
            key = key.upper()
            if key == 'AXIS':
                if val.lower() not in ('horizontal', 'vertical', 'major', 'minor'):
                    raise ValueError(
                        f"REFLECT AXIS must be horizontal|vertical|major|minor, got '{val}'"
                    )
                axis = val.lower()
            else:
                raise ValueError(f"REFLECT: unknown parameter '{key}'")

        return {
            'command': 'REFLECT',
            'name': name,
            'axis': axis,
        }
    
    def _parse_hollow(self, parts):
        """Parse HOLLOW command: HOLLOW [<name>] [KEY=value ...]

        Ranges are min,max or a single value:
            RIM=12,28 HOLLOWS=1,3 WALL=8,20 GAP=12,30 TILT=0,25 DOOR_GAP=0.2,0.5
        Single values:
            SPREAD=0.3 ALONG=0.5 DOOR=0.5 BREAKOUT=0.3 PLUG=0.5 ROUGH=6
            ROUGH_SPACING=40 SIMPLIFY=3
        Words: DOOR_POS=any|end|middle
        A single TILT value t means 0,t. The name may be omitted when
        WORKWITH is set.
        """
        ranges = {'RIM': 'rim', 'HOLLOWS': 'hollows', 'WALL': 'wall', 'GAP': 'gap',
                  'TILT': 'tilt', 'DOOR_GAP': 'door_gap'}
        singles = {'SPREAD': 'spread', 'ALONG': 'along', 'DOOR': 'door',
                   'BREAKOUT': 'breakout_prob',
                   'ROUGH': 'rough',
                   'ROUGH_SPACING': 'rough_spacing', 'SIMPLIFY': 'simplify',
                   'PLUG': 'plug'}

        name = None
        args = parts[1:]
        if args and '=' not in args[0]:
            name = args[0]
            args = args[1:]

        overrides = {}
        for part in args:
            if '=' not in part:
                raise ValueError(f"HOLLOW: expected KEY=value, got '{part}'")
            key, val = part.split('=', 1)
            key = key.upper()
            if key in ranges:
                values = [float(v) for v in val.split(',')]
                if len(values) == 1:
                    values = [0.0] + values if key == 'TILT' else values * 2
                if len(values) != 2 or values[0] > values[1]:
                    raise ValueError(f"HOLLOW {key} must be min,max or a single value, got '{val}'")
                base = ranges[key]
                if key == 'HOLLOWS':
                    values = [int(v) for v in values]
                    if values[0] < 1:
                        raise ValueError("HOLLOW HOLLOWS must be at least 1")
                overrides[f'{base}_min'], overrides[f'{base}_max'] = values
            elif key in singles:
                overrides[singles[key]] = float(val)
            elif key == 'DOOR_POS':
                if val.lower() not in ('any', 'end', 'middle'):
                    raise ValueError(f"HOLLOW DOOR_POS must be any, end or middle, got '{val}'")
                overrides['door_pos'] = val.lower()
            else:
                raise ValueError(f"HOLLOW: unknown parameter '{key}'")

        if 'breakout_prob' in overrides and not 0 <= overrides['breakout_prob'] <= 1:
            raise ValueError("HOLLOW BREAKOUT must be between 0 and 1")
        if 'spread' in overrides and not 0 <= overrides['spread'] <= 1:
            raise ValueError("HOLLOW SPREAD must be between 0 and 1")
        if 'plug' in overrides and not 0 <= overrides['plug'] <= 1:
            raise ValueError("HOLLOW PLUG must be between 0 and 1")
        if 'along' in overrides and not 0 <= overrides['along'] <= 1:
            raise ValueError("HOLLOW ALONG must be between 0 and 1")
        if 'tilt_min' in overrides and not 0 <= overrides['tilt_min'] <= overrides['tilt_max'] <= 90:
            raise ValueError("HOLLOW TILT must be lo,hi degrees with 0 <= lo <= hi <= 90")
        if 'door' in overrides and not 0 <= overrides['door'] <= 1:
            raise ValueError("HOLLOW DOOR must be between 0 and 1")
        if 'door_gap_min' in overrides and not 0 < overrides['door_gap_min'] <= overrides['door_gap_max'] < 1:
            raise ValueError("HOLLOW DOOR_GAP must be fractions of the wall with 0 < min <= max < 1")

        return {
            'command': 'HOLLOW',
            'name': name,
            'overrides': overrides,
        }

    def _parse_fuse(self, parts):
        """Parse FUSE command: FUSE [<group>]

        The name may be omitted when WORKWITH is set.
        """
        if len(parts) > 2:
            raise ValueError("Usage: FUSE [<group>]")
        return {'command': 'FUSE', 'name': parts[1] if len(parts) == 2 else None}

    def _parse_unhollow(self, parts):
        """Parse UNHOLLOW command: UNHOLLOW [<name>]

        The name may be omitted when WORKWITH is set.
        """
        if len(parts) > 2:
            raise ValueError("Usage: UNHOLLOW [<name>]")
        return {'command': 'UNHOLLOW', 'name': parts[1] if len(parts) == 2 else None}

    def _parse_rigid(self, parts):
        """Parse RIGID command: RIGID [<name>] [KEY=value ...]

            DIRS=ortho|hex|octo|random|a,b,...   (0 always included)
            COUNT=n|min,max   (with DIRS=random)
            TILT=deg|min,max
            STEPS=n|min,max  or  STEP=px
            ELBOW=out|in|alt|out:3,in:1
            EDGES=p  MIN_EDGE=px  HOLES=on|off
        The name may be omitted when WORKWITH is set.
        """
        from src.core.rigid import parse_dirs, parse_elbow

        def number_range(key, val, cast=float):
            try:
                values = [cast(float(v)) for v in val.split(',')]
            except ValueError:
                raise ValueError(f"RIGID {key} must be a number or min,max, got '{val}'")
            if len(values) == 1:
                values = values * 2
            if len(values) != 2 or values[0] > values[1]:
                raise ValueError(f"RIGID {key} must be a number or min,max, got '{val}'")
            return values

        name = None
        args = parts[1:]
        if args and '=' not in args[0]:
            name = args[0]
            args = args[1:]

        overrides = {}
        for part in args:
            if '=' not in part:
                raise ValueError(f"RIGID: expected KEY=value, got '{part}'")
            key, val = part.split('=', 1)
            key = key.upper()
            if key == 'DIRS':
                overrides['dirs'] = parse_dirs(val)
            elif key == 'COUNT':
                lo, hi = number_range(key, val, int)
                if lo < 1:
                    raise ValueError("RIGID COUNT must be at least 1")
                overrides['count_min'], overrides['count_max'] = lo, hi
            elif key == 'TILT':
                overrides['tilt_min'], overrides['tilt_max'] = number_range(key, val)
            elif key == 'STEPS':
                lo, hi = number_range(key, val, int)
                if lo < 1:
                    raise ValueError("RIGID STEPS must be at least 1")
                overrides['steps_min'], overrides['steps_max'] = lo, hi
            elif key == 'STEP':
                overrides['step'] = float(val)
                if overrides['step'] <= 0:
                    raise ValueError("RIGID STEP must be greater than 0")
            elif key == 'ELBOW':
                overrides['elbow'] = parse_elbow(val)
            elif key == 'EDGES':
                overrides['edges'] = float(val)
                if not 0 <= overrides['edges'] <= 1:
                    raise ValueError("RIGID EDGES must be between 0 and 1")
            elif key == 'MIN_EDGE':
                overrides['min_edge'] = float(val)
                if overrides['min_edge'] < 0:
                    raise ValueError("RIGID MIN_EDGE must not be negative")
            elif key == 'HOLES':
                if val.lower() not in ('on', 'off'):
                    raise ValueError(f"RIGID HOLES must be on or off, got '{val}'")
                overrides['holes'] = val.lower() == 'on'
            else:
                raise ValueError(f"RIGID: unknown parameter '{key}'")

        if 'steps_min' in overrides and 'step' in overrides:
            raise ValueError("RIGID: use STEPS or STEP, not both")

        return {
            'command': 'RIGID',
            'name': name,
            'overrides': overrides,
        }

    def _parse_replay(self, parts):
        """Parse REPLAY command: REPLAY <composition_name>"""
        if len(parts) < 2:
            raise MissingParamsError("REPLAY requires: REPLAY <composition_name>")
        return {
            'command': 'REPLAY',
            'name':    parts[1],
        }
    
    def _parse_high(self, parts):
        """Parse HIGH command: HIGH [<color>]
        Activates highlight mode during REPLAY. Optional color defaults to red."""
        color = parts[1] if len(parts) >= 2 else 'red'
        return {
            'command': 'HIGH',
            'color':   color,
        }