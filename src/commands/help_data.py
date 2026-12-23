"""
Help data for Shape Studio commands.
Each entry has:
  synopsis  - one-line description (used in HELP index)
  usage     - full usage block (used in HELP <command>)
"""

HELP = {
    'LINE': {
        'synopsis': 'Create a line segment between two points',
        'usage': (
            "LINE <name> <x1>,<y1> <x2>,<y2>\n"
            "\n"
            "  name       Shape name\n"
            "  x1,y1     Start point (pixels)\n"
            "  x2,y2     End point (pixels)\n"
            "\n"
            "Example:\n"
            "  LINE myline 100,100 400,400"
        ),
    },
    'POLY': {
        'synopsis': 'Create a polygon from three or more points',
        'usage': (
            "POLY <name> <x1>,<y1> <x2>,<y2> <x3>,<y3> ...\n"
            "\n"
            "  name       Shape name\n"
            "  x,y        Vertex points (pixels) — minimum 3 required\n"
            "\n"
            "Example:\n"
            "  POLY tri 100,100 400,100 250,400"
        ),
    },
    'MOVE': {
        'synopsis': 'Translate a shape by a delta offset',
        'usage': (
            "MOVE [<name>] <dx>,<dy>\n"
            "\n"
            "  name       Shape name (optional if WORKWITH is set)\n"
            "  dx,dy     Pixel offset (negative values move left/up)\n"
            "\n"
            "Examples:\n"
            "  MOVE tri 50,0\n"
            "  MOVE 50,0          (uses WORKWITH context)"
        ),
    },
    'ROTATE': {
        'synopsis': 'Rotate a shape about its centroid',
        'usage': (
            "ROTATE [<name>] <angle>\n"
            "\n"
            "  name       Shape name (optional if WORKWITH is set)\n"
            "  angle      Degrees (positive = clockwise)\n"
            "\n"
            "Examples:\n"
            "  ROTATE tri 45\n"
            "  ROTATE 45          (uses WORKWITH context)"
        ),
    },
    'SCALE': {
        'synopsis': 'Scale a shape uniformly about its centroid',
        'usage': (
            "SCALE [<name>] <factor>\n"
            "\n"
            "  name       Shape name (optional if WORKWITH is set)\n"
            "  factor     Multiplier (e.g. 2.0 doubles, 0.5 halves)\n"
            "\n"
            "Examples:\n"
            "  SCALE tri 1.5\n"
            "  SCALE 1.5          (uses WORKWITH context)"
        ),
    },
    'RESIZE': {
        'synopsis': 'Scale a shape independently on each axis',
        'usage': (
            "RESIZE [<name>] <x_factor> [y_factor]\n"
            "\n"
            "  name        Shape name (optional if WORKWITH is set)\n"
            "  x_factor    Horizontal scale multiplier\n"
            "  y_factor    Vertical scale multiplier (defaults to x_factor)\n"
            "\n"
            "Examples:\n"
            "  RESIZE tri 2.0 0.5\n"
            "  RESIZE 2.0         (uses WORKWITH context, uniform scale)"
        ),
    },
    'COLOR': {
        'synopsis': 'Set the outline color of a shape',
        'usage': (
            "COLOR [<name>] <color>\n"
            "\n"
            "  name    Shape name (optional if WORKWITH is set);\n"
            "          a group name colors every member\n"
            "  color   Named color, #rrggbb hex, RGB(r,g,b), or HSV(h,s,v)\n"
            "\n"
            "Examples:\n"
            "  COLOR tri red\n"
            "  COLOR tri #ff4400\n"
            "  COLOR red          (uses WORKWITH context)"
        ),
    },
    'FILL': {
        'synopsis': 'Set the fill color of a shape (or NONE to clear)',
        'usage': (
            "FILL [<name>] <color|NONE>\n"
            "\n"
            "  name    Shape name (optional if WORKWITH is set);\n"
            "          a group name fills every member\n"
            "  color   Any color format, or NONE to remove fill\n"
            "\n"
            "Examples:\n"
            "  FILL tri blue\n"
            "  FILL tri NONE\n"
            "  FILL blue          (uses WORKWITH context)"
        ),
    },
    'WIDTH': {
        'synopsis': 'Set the outline stroke width of a shape',
        'usage': (
            "WIDTH [<name>] <pixels>\n"
            "\n"
            "  name      Shape name (optional if WORKWITH is set);\n"
            "            a group name sets every member\n"
            "  pixels    Integer >= 1\n"
            "\n"
            "Examples:\n"
            "  WIDTH tri 3\n"
            "  WIDTH 3            (uses WORKWITH context)"
        ),
    },
    'ALPHA': {
        'synopsis': 'Set the opacity of a shape (0.0 transparent – 1.0 opaque)',
        'usage': (
            "ALPHA [<name>] <value>\n"
            "\n"
            "  name    Shape name (optional if WORKWITH is set);\n"
            "          a group name sets every member\n"
            "  value   Float 0.0 to 1.0\n"
            "\n"
            "Examples:\n"
            "  ALPHA tri 0.5\n"
            "  ALPHA 0.5          (uses WORKWITH context)"
        ),
    },
    'ZORDER': {
        'synopsis': 'Set the z-order (draw depth) of a shape',
        'usage': (
            "ZORDER [<name>] <value>\n"
            "\n"
            "  name    Shape name (optional if WORKWITH is set)\n"
            "  value   Integer — lower values drawn first (further back)\n"
            "\n"
            "Examples:\n"
            "  ZORDER tri 5\n"
            "  ZORDER 5           (uses WORKWITH context)"
        ),
    },
    'RESET_ZORDER': {
        'synopsis': 'Reset the canvas z-order counter',
        'usage': (
            "RESET_ZORDER [value]\n"
            "\n"
            "  value   Starting counter value (defaults to config setting)\n"
            "\n"
            "Use when z-order counter has drifted and new shapes need\n"
            "to be placed in front of existing ones.\n"
            "\n"
            "Example:\n"
            "  RESET_ZORDER\n"
            "  RESET_ZORDER 100"
        ),
    },
    'GROUP': {
        'synopsis': 'Combine shapes into a named group',
        'usage': (
            "GROUP <group_name> <shape1> <shape2> ...\n"
            "\n"
            "  group_name   Name for the new group\n"
            "  shape1...    Two or more existing shape names\n"
            "\n"
            "Example:\n"
            "  GROUP mygroup tri rect bg"
        ),
    },
    'UNGROUP': {
        'synopsis': 'Dissolve a group back into individual shapes',
        'usage': (
            "UNGROUP <group_name>\n"
            "\n"
            "  group_name   Name of the group to dissolve\n"
            "\n"
            "Example:\n"
            "  UNGROUP mygroup"
        ),
    },
    'FUSE': {
        'synopsis': 'Merge a group of overlapping polygons into one polygon',
        'usage': (
            "FUSE [<group>]\n"
            "\n"
            "  group      Group to merge (optional if WORKWITH is set)\n"
            "\n"
            "The group and its members are replaced by one polygon with\n"
            "the group's name: the outline around all of them. Corners stay\n"
            "exact - original vertices and the points where edges cross.\n"
            "Gaps enclosed between members become holes, as do member holes\n"
            "nothing covers. Nested groups are merged too.\n"
            "\n"
            "Style comes from the group (COLOR/FILL/WIDTH the group first);\n"
            "the z-order is the lowest member's. UNDO brings the group back.\n"
            "\n"
            "Refused when the group holds lines, or when the members don't\n"
            "all overlap into one piece (touching along an edge or at a\n"
            "point is not overlapping).\n"
            "\n"
            "A fused shape with holes can still be hollowed (once).\n"
            "\n"
            "Example:\n"
            "  GROUP g s1 s2 s3\n"
            "  FILL g black\n"
            "  FUSE g"
        ),
    },
    'EXTRACT': {
        'synopsis': 'Remove a single member from a group',
        'usage': (
            "EXTRACT <member> FROM <group>\n"
            "\n"
            "  member   Shape to extract\n"
            "  group    Group it currently belongs to\n"
            "\n"
            "Example:\n"
            "  EXTRACT tri FROM mygroup"
        ),
    },
    'DELETE': {
        'synopsis': 'Delete a shape from the active canvas',
        'usage': (
            "DELETE <shape> [CONFIRM]\n"
            "\n"
            "  shape     Shape name\n"
            "  CONFIRM   Required flag to actually delete\n"
            "\n"
            "Example:\n"
            "  DELETE tri CONFIRM"
        ),
    },
    'SWITCH': {
        'synopsis': 'Switch the active canvas between WIP and MAIN',
        'usage': (
            "SWITCH WIP|MAIN\n"
            "\n"
            "Example:\n"
            "  SWITCH MAIN\n"
            "  SWITCH WIP"
        ),
    },
    'LAYER': {
        'synopsis': 'Layers on the MAIN canvas: order, show/hide, lock, style',
        'usage': (
            "LAYER [LIST]\n"
            "LAYER NEW <name> [ABOVE|BELOW <layer>]\n"
            "LAYER COPY <src> <new>\n"
            "LAYER USE <name>\n"
            "LAYER SHOW|HIDE <name>\n"
            "LAYER LOCK|UNLOCK <name>\n"
            "LAYER ORDER <name> TOP|BOTTOM|UP|DOWN|ABOVE <layer>|BELOW <layer>\n"
            "LAYER STYLE <name> ASIS|WIRE|GRAY [value]\n"
            "LAYER RENAME <old> <new>\n"
            "LAYER DELETE <name> [CONFIRM]\n"
            "LAYER MOVE <shape> <layer>\n"
            "LAYER RESET\n"
            "LAYER ACCEPT <name>\n"
            "\n"
            "MAIN always has at least one layer; 'base' exists at startup.\n"
            "One layer is active: new shapes go there and bare names are\n"
            "looked up there. Layers draw bottom to top; inside a layer,\n"
            "shapes draw by ZORDER.\n"
            "\n"
            "  LIST     Layers top first: > active, * stale, shape count, style,\n"
            "           flags, and what a stale layer's sources are\n"
            "  NEW      Empty layer, just above the active one unless placed;\n"
            "           it becomes active\n"
            "  COPY     Full copy of a layer (same names, new shapes), placed\n"
            "           above it; the copy becomes active\n"
            "  USE      Make a layer active\n"
            "  SHOW/HIDE  Hidden layers aren't drawn or saved, and the mouse\n"
            "           ignores them\n"
            "  LOCK     Protect a layer: commands that would change its shapes\n"
            "           are refused and the mouse clicks through it. LIST, INFO,\n"
            "           STORE, SAVE, LAYER COPY from it, SHOW/HIDE, ORDER and\n"
            "           STYLE still work\n"
            "  STYLE    How the layer draws, without changing its shapes:\n"
            "           ASIS (as styled), WIRE (outlines only), GRAY [value]\n"
            "           (one flat gray, faint member outlines on top; value is\n"
            "           0-255 or a color, default #dddddd)\n"
            "  DELETE   CONFIRM needed when the layer has shapes; not the last\n"
            "           layer, not a locked one\n"
            "  MOVE     Move a shape (a group with its members) to another\n"
            "           layer; <shape> may be layer:name\n"
            "  RESET    Back to one empty 'base' layer (unlock layers first)\n"
            "  ACCEPT   Mark a stale layer current again (works when locked)\n"
            "\n"
            "Stale: LAYER COPY remembers which shape each copy came from (also\n"
            "kept by RENAME, and by FUSE for the fused shape). When a source's\n"
            "geometry changes (MOVE, ROTATE, DEFORM, HOLLOW, IMPORT ...) or it\n"
            "is deleted, the copy's layer is stale: LAYER LIST shows 'gray*'\n"
            "and which sources changed or went; INFO shows it per shape.\n"
            "Style changes (COLOR, FILL, WIDTH, ALPHA, ZORDER) don't count,\n"
            "and nothing updates by itself - redo your edits, then ACCEPT.\n"
            "\n"
            "layer:name - any command that takes a shape name accepts it, e.g.\n"
            "MOVE gray:g 10,0. The whole command runs in that layer and the\n"
            "active layer is unchanged afterwards (WORKWITH layer:name does\n"
            "switch). One command uses one layer. ':' can't be used in names\n"
            "otherwise. Names only need to be unique inside their layer.\n"
            "\n"
            "CLEAR MAIN ALL empties every unlocked layer and keeps the layers.\n"
            "BATCH onto MAIN works in the active layer and its images show only\n"
            "that layer. PROMOTE puts shapes in the active layer.\n"
            "\n"
            "Examples:\n"
            "  LAYER COPY base gray\n"
            "  LAYER STYLE gray GRAY 200\n"
            "  LAYER LOCK base\n"
            "  LAYER NEW paint\n"
            "  LAYER HIDE base\n"
            "  LAYER MOVE gray:g paint\n"
            "  LAYER ACCEPT gray"
        ),
    },
    'PROMOTE': {
        'synopsis': 'Move or copy a shape from WIP to MAIN',
        'usage': (
            "PROMOTE [COPY] <shape> [AS <newname>]\n"
            "\n"
            "  COPY    Copy instead of move (shape stays in WIP)\n"
            "  shape   Shape name on WIP canvas\n"
            "  AS      Give the shape a new name on MAIN. The new name\n"
            "          fully replaces the old one (no link back to it).\n"
            "          Error if <newname> already exists on MAIN.\n"
            "\n"
            "The shape goes into MAIN's active layer (refused if it is\n"
            "locked). AS may name a layer: PROMOTE w AS paint:w.\n"
            "\n"
            "Without AS the shape keeps its name; a clash on MAIN is\n"
            "resolved automatically with a suffix (_1, _2, ...).\n"
            "\n"
            "Examples:\n"
            "  PROMOTE tri\n"
            "  PROMOTE COPY tri\n"
            "  PROMOTE COPY tri AS tri_v2\n"
            "  PROMOTE tri AS hero"
        ),
    },
    'UNPROMOTE': {
        'synopsis': 'Move or copy a shape from MAIN back to WIP',
        'usage': (
            "UNPROMOTE [COPY] <shape> [AS <newname>]\n"
            "\n"
            "  COPY    Copy instead of move (shape stays in MAIN)\n"
            "  shape   Shape name on MAIN canvas (layer:name for another layer)\n"
            "  AS      Give the shape a new name on WIP. The new name\n"
            "          fully replaces the old one (no link back to it).\n"
            "          Error if <newname> already exists on WIP.\n"
            "\n"
            "Without AS the shape keeps its name; a clash on WIP is\n"
            "resolved automatically with a suffix (_1, _2, ...).\n"
            "\n"
            "Examples:\n"
            "  UNPROMOTE tri\n"
            "  UNPROMOTE COPY tri\n"
            "  UNPROMOTE COPY tri AS tri_v2\n"
            "  UNPROMOTE tri AS hero"
        ),
    },
    'STASH': {
        'synopsis': 'Temporarily store a shape out of the active canvas',
        'usage': (
            "STASH <shape>\n"
            "\n"
            "  shape   Shape to move into the stash\n"
            "\n"
            "Example:\n"
            "  STASH tri"
        ),
    },
    'UNSTASH': {
        'synopsis': 'Restore a shape from the stash to the active canvas',
        'usage': (
            "UNSTASH [MOVE] <shape>\n"
            "\n"
            "  MOVE    Remove from stash after restoring (default: copy)\n"
            "  shape   Shape name in stash\n"
            "\n"
            "Examples:\n"
            "  UNSTASH tri\n"
            "  UNSTASH MOVE tri"
        ),
    },
    'STORE': {
        'synopsis': 'Save a shape to the project store, global library, or interface',
        'usage': (
            "STORE [GLOBAL] [<dir>/]<shape>\n"
            "STORE POINTS <shape> [w h]\n"
            "\n"
            "  GLOBAL   Save to global library instead of project store\n"
            "  POINTS   Export point list only to the interface directory\n"
            "  dir      Optional store subdirectory (created if needed)\n"
            "  shape    Shape name to persist\n"
            "  w h      Source frame dimensions in pixels (default 768 768)\n"
            "\n"
            "POINTS writes interface/<shape>.json in the exchange format:\n"
            "  {\"source\": {\"w\": W, \"h\": H}, \"points\": [[x, y], ...]}\n"
            "\n"
            "The canvas is scaled by a single uniform factor and centered\n"
            "in the w x h frame - no distortion. Polygons only.\n"
            "\n"
            "Storing a group saves its members inside the same file, so\n"
            "LOAD brings back the whole group.\n"
            "\n"
            "Examples:\n"
            "  STORE tri\n"
            "  STORE sa227/tri     (-> shapes/sa227/tri.json)\n"
            "  STORE xfer/pair     (a group, members included)\n"
            "  STORE GLOBAL tri\n"
            "  STORE POINTS tri\n"
            "  STORE POINTS tri 1017 1515"
        ),
    },
    'LOAD': {
        'synopsis': 'Load a shape from the project store or global library',
        'usage': (
            "LOAD <shape> [AS <name>]\n"
            "\n"
            "  shape   Shape to load, a path under shapes/ (project store\n"
            "          searched first, then the global library)\n"
            "  name    Name on the canvas (default: last part of the path)\n"
            "\n"
            "Name collisions are resolved automatically with a suffix.\n"
            "\n"
            "A stored group comes back with its members, under their stored\n"
            "names; AS renames the group only.\n"
            "\n"
            "Examples:\n"
            "  LOAD tri\n"
            "  LOAD sa227/LCH/run3_0043            (named run3_0043)\n"
            "  LOAD sa227/LCH/run3_0043 AS 3-43"
        ),
    },
    'IMPORT': {
        'synopsis': 'Build a polygon from a point list in the interface directory',
        'usage': (
            "IMPORT <path>\n"
            "\n"
            "  path   File under interface/, .json optional.\n"
            "         Subdirectories allowed: IMPORT sa225/drawing_1\n"
            "\n"
            "Reads the exchange format written by STORE POINTS:\n"
            "  {\"source\": {\"w\": W, \"h\": H}, \"points\": [[x, y], ...]}\n"
            "\n"
            "Both source w and h are required. The source frame is scaled\n"
            "by a single uniform factor and centered on the canvas, so the\n"
            "whole frame lands on-canvas with no distortion.\n"
            "\n"
            "The shape goes on the active canvas (on MAIN: the active layer)\n"
            "and is named after the file; use RENAME to change it.\n"
            "\n"
            "Re-importing a name that is already there REPLACES that shape's\n"
            "outline (and holes) in place: its color, fill, width, alpha,\n"
            "zorder, layer and group stay. Use this for a new PaintScan export\n"
            "of the same shape. A saved pre-HOLLOW outline is dropped. If the\n"
            "name belongs to a group or line, IMPORT is refused - RENAME or\n"
            "DELETE it first. Refused on a locked layer.\n"
            "\n"
            "Self-intersecting point lists are rejected (the existing shape is\n"
            "left as it was).\n"
            "\n"
            "Examples:\n"
            "  IMPORT tri\n"
            "  IMPORT sa225/drawing_1"
        ),
    },
    'CLEAR': {
        'synopsis': 'Clear shapes from a canvas or stash',
        'usage': (
            "CLEAR [WIP|MAIN|STASH] [ALL]\n"
            "\n"
            "  WIP|MAIN|STASH   Target (defaults to active canvas)\n"
            "  ALL              Required confirmation flag\n"
            "\n"
            "Typed at the prompt, clearing a canvas also resets it to the\n"
            "startup look: VIEWPORT (and SIZE), TICKS and MARKERS removed,\n"
            "grid back on at the default spacing. Only that canvas is\n"
            "reset. Inside RUN, BATCH or a template, CLEAR removes the\n"
            "shapes only, so your grid/viewport setup survives the run.\n"
            "\n"
            "On MAIN every layer is emptied except locked ones; the layers\n"
            "themselves stay (LAYER RESET removes them).\n"
            "\n"
            "Examples:\n"
            "  CLEAR ALL\n"
            "  CLEAR WIP ALL\n"
            "  CLEAR STASH ALL"
        ),
    },
    'LIST': {
        'synopsis': 'List shapes, stores, or procedural methods',
        'usage': (
            "LIST [WIP|MAIN|STASH|STORE|GLOBAL|PROC]\n"
            "LIST STORE|GLOBAL <dir>\n"
            "LIST PRESET <method>\n"
            "\n"
            "  WIP|MAIN   Shapes on that canvas\n"
            "  STASH      Shapes in stash\n"
            "  STORE      Project store contents\n"
            "  GLOBAL     Global library contents\n"
            "  dir        Subfolder of the store to list\n"
            "  PROC       Available procedural methods\n"
            "  PRESET     Presets for a procedural method\n"
            "\n"
            "STORE and GLOBAL list one folder: its subfolders (ending in /)\n"
            "and its shapes, shown as the path LOAD takes.\n"
            "\n"
            "Examples:\n"
            "  LIST\n"
            "  LIST MAIN\n"
            "  LIST STORE sa227/LCH\n"
            "  LIST PROC\n"
            "  LIST PRESET dynamic_polygon"
        ),
    },
    'INFO': {
        'synopsis': 'Show detailed information about a shape or proc method',
        'usage': (
            "INFO <shape>\n"
            "INFO PROC <method>\n"
            "\n"
            "Examples:\n"
            "  INFO tri\n"
            "  INFO PROC dynamic_polygon"
        ),
    },
    'SAVE': {
        'synopsis': 'Save the active canvas to a PNG file',
        'usage': (
            "SAVE <filename>\n"
            "\n"
            "  filename   Output path (.png added if missing)\n"
            "\n"
            "Saves whichever canvas is active, WIP or MAIN. The grid and\n"
            "viewport border are included, and viewport TICKS too, with\n"
            "the image padded where they need room.\n"
            "\n"
            "Example:\n"
            "  SAVE output/myshape.png"
        ),
    },
    'SAVE_PROJECT': {
        'synopsis': 'Save the entire session to a project file',
        'usage': (
            "SAVE_PROJECT <filename>\n"
            "\n"
            "  filename   Project filename (.shapestudio added if missing)\n"
            "\n"
            "Example:\n"
            "  SAVE_PROJECT mysession"
        ),
    },
    'LOAD_PROJECT': {
        'synopsis': 'Load a previously saved session',
        'usage': (
            "LOAD_PROJECT <filename>\n"
            "\n"
            "  filename   Project filename (.shapestudio added if missing)\n"
            "\n"
            "Example:\n"
            "  LOAD_PROJECT mysession"
        ),
    },
    'PROC': {
        'synopsis': 'Generate a shape using a procedural method',
        'usage': (
            "PROC <method> <name> [PARAM=value ...]\n"
            "\n"
            "  method   Procedural method name (see LIST PROC)\n"
            "  name     Name for the generated shape\n"
            "  PARAM    Method-specific parameters\n"
            "\n"
            "Use INFO PROC <method> for full parameter reference.\n"
            "\n"
            "Example:\n"
            "  PROC dynamic_polygon shape1 vertices=6 bounds=100,100,668,668"
        ),
    },
    'RUN': {
        'synopsis': 'Execute a script file or named section',
        'usage': (
            "RUN <scriptfile> [label|executable_name|--ALL]\n"
            "\n"
            "  scriptfile   .json or .txt script in scripts directory\n"
            "  label        Named section (@label) in .txt file\n"
            "  executable   Named executable in .json file\n"
            "  --ALL        Run all sections/executables\n"
            "\n"
            "Examples:\n"
            "  RUN myscript.json gen1\n"
            "  RUN myscript.txt setup"
        ),
    },
    'BATCH': {
        'synopsis': 'Generate multiple outputs from a script',
        'usage': (
            "BATCH <count> <scriptfile> [executable] <output_prefix> [WIP|MAIN] [STORE]\n"
            "      [ON <shape>]\n"
            "\n"
            "  count          Number of iterations\n"
            "  scriptfile     .json script in scripts directory\n"
            "  executable     Named executable (required for JSON)\n"
            "  output_prefix  Path prefix for output PNGs\n"
            "  WIP|MAIN       Canvas to save (default MAIN)\n"
            "  STORE          Also save shape JSON alongside each PNG\n"
            "  ON <shape>     Work on one existing shape: every image starts\n"
            "                 from a fresh copy of it, as it was when BATCH\n"
            "                 started. Looked up on the current canvas, then\n"
            "                 in the store (as LOAD). Groups work too.\n"
            "                 Templates get its name as ${on}. The target\n"
            "                 canvas is put back as it was afterwards.\n"
            "\n"
            "On MAIN, BATCH works in the active layer (refused if locked):\n"
            "that layer is cleared between images and each PNG shows only\n"
            "that layer.\n"
            "\n"
            "Each run is logged to runs.jsonl in the output folder\n"
            "(settings, seeds, resolved commands). See LOG and NOTE.\n"
            "\n"
            "Examples:\n"
            "  BATCH 50 myscript.json gen1 output/run1\n"
            "  BATCH 20 rework.json rehollow s1/rh MAIN ON s1"
        ),
    },
    'LOG': {
        'synopsis': 'Show BATCH run log: settings and what changed',
        'usage': (
            "LOG LIST    [--exec X] [--last N]\n"
            "LOG SHOW    [<run>] [--image N]\n"
            "LOG DIFF    [<run> [<run>]]\n"
            "LOG VARYING [--exec X] [--last N]\n"
            "LOG REPORT  [--exec X] [--last N] [-o file]\n"
            "\n"
            "  LIST     One line per run: images, changes, note\n"
            "  SHOW     All settings of a run (default: latest)\n"
            "           and where each came from; --image N gives\n"
            "           that image's seed, draws and commands\n"
            "  DIFF     Latest run vs previous run of the same\n"
            "           executable; or <run> vs its previous;\n"
            "           or two runs\n"
            "  VARYING  Settings that changed across runs\n"
            "  REPORT   Write runs_report.html and open it\n"
            "\n"
            "  run        r0004, r4 or 4\n"
            "  --exec X   Only runs of executable X\n"
            "  --last N   Only the last N runs\n"
            "  --all      Include _disabled keys\n"
            "  --full     Don't truncate long values\n"
            "  -d dir     Output folder (default: last BATCH)\n"
            "\n"
            "Same as: python tools/runlog.py <subcommand> ...\n"
            "\n"
            "Examples:\n"
            "  LOG DIFF\n"
            "  LOG SHOW r12 --image 0105\n"
            "  LOG VARYING --exec gen226_lean_one\n"
            "  LOG REPORT -d sa226"
        ),
    },
    'REGEN': {
        'synopsis': 'Rebuild the shapes of a BATCH image from its run log',
        'usage': (
            "REGEN <path> [AS <name>]\n"
            "\n"
            "  path   The image's PNG path under output/, without .png\n"
            "  name   Name on the canvas (default: last part of the path)\n"
            "\n"
            "Finds the image in runs.jsonl in that output folder and reruns it\n"
            "exactly as BATCH did: the executable and templates as logged (not\n"
            "the current script), the image's seed, draws and commands. For\n"
            "images batched without STORE.\n"
            "\n"
            "The result is checked against the logged draws and commands and\n"
            "the saved PNG. If they differ (e.g. the generator code changed)\n"
            "you get a WARNING, but the shapes are still placed.\n"
            "\n"
            "Shapes go on the active canvas; several shapes get name, name_1, ...\n"
            "STORE the shape to keep it. The run log report's image viewer has\n"
            "a Copy button for the REGEN line.\n"
            "\n"
            "Examples:\n"
            "  REGEN sa227/LCH/run1_0057\n"
            "  REGEN sa227/LCH/run1_0057 AS 1-57\n"
            "  STORE 1-57"
        ),
    },
    'NOTE': {
        'synopsis': 'Attach a note to a BATCH run in the run log',
        'usage': (
            "NOTE [<run>] <text>\n"
            "\n"
            "  run    r0004 (default: last run of the last BATCH)\n"
            "  text   Note text; replaces any existing note\n"
            "\n"
            "Notes show in LOG LIST, LOG SHOW and LOG REPORT.\n"
            "\n"
            "Examples:\n"
            "  NOTE slant 45 looks better, keep\n"
            "  NOTE r0003 too spiky"
        ),
    },
    'ANIMATE': {
        'synopsis': 'Preview dynamic_polygon iteration frames as animation',
        'usage': (
            "ANIMATE <base_name> [FPS=n] [LOOP=true|false]\n"
            "\n"
            "  base_name   Shape name prefix for iteration snapshots\n"
            "  FPS         Frames per second, 1-10 (default 2)\n"
            "  LOOP        Loop the animation (default false)\n"
            "\n"
            "Example:\n"
            "  ANIMATE shape1 FPS=3 LOOP=true"
        ),
    },
    'ENHANCE': {
        'synopsis': 'Apply an enhancement method to a shape',
        'usage': (
            "ENHANCE <method> <shape> [key=value ...]\n"
            "\n"
            "  method   Enhancement method name\n"
            "  shape    Target shape name\n"
            "  key=val  Intent parameters for the method\n"
            "\n"
            "Example:\n"
            "  ENHANCE color_balance tri target_hue=120"
        ),
    },
    'VALIDATE': {
        'synopsis': 'Validate a script file without executing it',
        'usage': (
            "VALIDATE <scriptfile>\n"
            "\n"
            "  scriptfile   Script to validate (in scripts directory)\n"
            "\n"
            "Example:\n"
            "  VALIDATE myscript.json"
        ),
    },
    'RENAME': {
        'synopsis': 'Rename a shape on the active canvas',
        'usage': (
            "RENAME <old_name> <new_name>\n"
            "\n"
            "  old_name   Current name (canonical aliases accepted)\n"
            "  new_name   New unique name (must not already exist)\n"
            "\n"
            "The shape's canonical_name (origin name) is preserved.\n"
            "\n"
            "Example:\n"
            "  RENAME shape1 background"
        ),
    },
    'WORKWITH': {
        'synopsis': 'Set implicit shape context for style/transform commands [interactive]',
        'usage': (
            "WORKWITH [<shape>|OFF]\n"
            "\n"
            "  shape   Set this shape as the implicit target\n"
            "  OFF     Clear the context\n"
            "  (bare)  Also clears context\n"
            "\n"
            "When set, COLOR, FILL, WIDTH, ALPHA, ZORDER, MOVE,\n"
            "ROTATE, SCALE, RESIZE all use this shape if no name\n"
            "is given. An explicit name always overrides.\n"
            "\n"
            "Ignored during RUN and BATCH execution.\n"
            "Active context shown in the status box beside the prompt.\n"
            "\n"
            "Examples:\n"
            "  WORKWITH shape1\n"
            "  COLOR red          (targets shape1)\n"
            "  COLOR blue shape2  (targets shape2 explicitly)\n"
            "  WORKWITH OFF"
        ),
    },
    'GRID': {
        'synopsis': 'Show/hide the background grid or set its spacing [interactive]',
        'usage': (
            "GRID | GRID ON | GRID OFF | GRID <spacing>\n"
            "\n"
            "  (none)    Report grid state and spacing\n"
            "  ON/OFF    Show or hide the grid (same as the Grid button)\n"
            "  spacing   Line spacing; decimals allowed; also turns grid on.\n"
            "            Counts VIEWPORT SIZE units when the viewport has a\n"
            "            SIZE, pixels otherwise (at least 4px either way)\n"
            "\n"
            "With a viewport the grid starts at its top-left corner, so\n"
            "lines fall on whole units of the real canvas; without one it\n"
            "starts at the canvas corner. Each line is placed from the\n"
            "origin, so a decimal spacing like 19.2 doesn't drift.\n"
            "\n"
            "Applies to both WIP and MAIN canvases. The grid is drawn into\n"
            "the canvas, so SAVE output includes it; use GRID OFF first for\n"
            "a clean PNG. Startup spacing comes from\n"
            "canvas.grid_spacing in config.json (default 128). Spacing is\n"
            "saved with SAVE_PROJECT.\n"
            "\n"
            "Examples:\n"
            "  GRID 32\n"
            "  GRID 19.2\n"
            "  VIEWPORT .7,1. SIZE 28,40  then  GRID 1   (1-inch grid)\n"
            "  GRID OFF"
        ),
    },
    'TICKS': {
        'synopsis': 'Tick marks outward from the viewport border, saved in the PNG [interactive]',
        'usage': (
            "TICKS | TICKS ON | TICKS OFF\n"
            "TICKS <spacing> [MAJOR <n>] [LABELS] [ALL]\n"
            "\n"
            "  (none)     Report tick settings\n"
            "  ON/OFF     Show or hide (same as the Ticks button)\n"
            "  spacing    Distance between ticks; decimals allowed. Counts\n"
            "             VIEWPORT SIZE units when the viewport has a SIZE,\n"
            "             pixels otherwise\n"
            "  MAJOR n    Every nth tick is long (8px), the rest short\n"
            "             (4px), like the pixel rulers; without MAJOR\n"
            "             every tick is long\n"
            "  LABELS     Number the (major) ticks in units: 0, 4, 8 ...\n"
            "  ALL        Ticks on all four edges (default: top and left)\n"
            "\n"
            "Needs a VIEWPORT. Ticks start at the viewport's top-left\n"
            "corner and always point outward. Where the border is too close\n"
            "to the canvas edge, SAVE pads the PNG (equally on both sides,\n"
            "so the viewport stays centred); the display shows the same\n"
            "padded image. Shapes keep their coordinates. BATCH output\n"
            "never includes ticks.\n"
            "\n"
            "Applies to both canvases. Once ticks are set, the panel's\n"
            "Rulers button becomes a Ticks button, and the pixel rulers\n"
            "are hidden while ticks show. Saved with SAVE_PROJECT.\n"
            "\n"
            "Examples:\n"
            "  VIEWPORT .7,1. SIZE 28,40\n"
            "  TICKS 1 MAJOR 4 LABELS   (inch ticks, numbered every 4)\n"
            "  TICKS .5 ALL\n"
            "  TICKS OFF"
        ),
    },
    'MARKERS': {
        'synopsis': 'Small crosses where major ticks meet inside the viewport [interactive]',
        'usage': (
            "MARKERS | MARKERS ON | MARKERS TOP | MARKERS OFF\n"
            "\n"
            "  (none)   Report the marker mode and count\n"
            "  ON       Draw markers under shapes - a shape covering\n"
            "           a marker hides it\n"
            "  TOP      Draw markers over shapes - every marker shows\n"
            "  OFF      No markers\n"
            "\n"
            "Markers are 5px crosses in the border's muted red, placed\n"
            "where major TICKS cross, strictly inside the viewport\n"
            "(with no MAJOR, every tick counts as major). They need a\n"
            "VIEWPORT and TICKS, and follow any change to either.\n"
            "Markers are drawn into the canvas like the grid, so SAVE\n"
            "(and BATCH output) includes them; MARKERS OFF for a clean\n"
            "PNG. Applies to both canvases. Saved with SAVE_PROJECT.\n"
            "\n"
            "Examples:\n"
            "  VIEWPORT .7,1. SIZE 28,40\n"
            "  TICKS 1 MAJOR 4\n"
            "  MARKERS ON     (a marker every 4\")\n"
            "  MARKERS TOP"
        ),
    },
    'VIEWPORT': {
        'synopsis': 'Draw a centered border guide for physical canvas framing [interactive]',
        'usage': (
            "VIEWPORT <width>,<height> [SIZE <w>,<h>] | VIEWPORT OFF\n"
            "\n"
            "  width,height   Pixel dimensions (integers) or\n"
            "                 ratio multipliers (floats, e.g. 0.7,1.0)\n"
            "  SIZE w,h       Physical size the viewport stands for, in any\n"
            "                 unit (e.g. inches). GRID and TICKS spacing\n"
            "                 then count these units\n"
            "  OFF            Remove the viewport border\n"
            "\n"
            "Float values (any number containing a decimal point)\n"
            "are multiplied by 768 to get pixel dimensions.\n"
            "The border appears on both WIP and MAIN canvases and is drawn\n"
            "into the canvas, so SAVE includes it. With SIZE the label\n"
            "reads e.g. 28×40 (538×768px). Dropping SIZE turns unit\n"
            "spacings back into the pixels they were. Saved with\n"
            "SAVE_PROJECT.\n"
            "\n"
            "Examples:\n"
            "  VIEWPORT 538,768\n"
            "  VIEWPORT 0.7,1.0    (same as above)\n"
            "  VIEWPORT .7,1. SIZE 28,40   (28x40 in: 19.2 px per inch)\n"
            "  VIEWPORT OFF"
        ),
    },
    'DEFORM': {
        'synopsis': 'Stretch or compress a polygon along its principal axis',
        'usage': (
            "DEFORM <name> AXIS=major|minor ALONG=<factor> ACROSS=<factor>\n"
            "\n"
            "  name    Polygon shape to deform\n"
            "  AXIS    Reference axis: major (longest) or minor (shortest)\n"
            "  ALONG   Scale factor along the named axis (1.0 = no change)\n"
            "  ACROSS  Scale factor perpendicular to named axis (1.0 = no change)\n"
            "\n"
            "Factors > 1.0 stretch, < 1.0 compress.\n"
            "\n"
            "Examples:\n"
            "  DEFORM shape1 AXIS=major ALONG=1.25 ACROSS=0.85\n"
            "  DEFORM shape1 AXIS=minor ALONG=0.9 ACROSS=1.1"
        ),
    },
    'CONFIG': {
        'synopsis': 'Read or set a runtime configuration value',
        'usage': (
            "CONFIG <path> [value]\n"
            "\n"
            "  path    Dot-separated config path\n"
            "  value   New value (omit to read current value)\n"
            "\n"
            "Type is preserved from the existing config value.\n"
            "\n"
            "Examples:\n"
            "  CONFIG procedural.validation.min_aspect_ratio\n"
            "  CONFIG procedural.validation.min_aspect_ratio 0.05\n"
            "  CONFIG procedural.validation.min_segment_clearance 8.0\n"
            "  CONFIG procedural.validation.min_angle 5.0"
        ),
    },
    'COMPOSE': {
        'synopsis': 'Load and combine shapes into a composition',
        'usage': (
            "COMPOSE is used inside executable JSON only:\n"
            "\n"
            "  {\n"
            "    \"command\": \"COMPOSE\",\n"
            "    \"compose_parameters\": {\n"
            "      \"shapes\": {\n"
            "        \"specified\": [\"sa224/gen1_0033\", \"sa224/gen4_0050\"]\n"
            "      }\n"
            "    }\n"
            "  }\n"
            "\n"
            "Shapes are loaded under working names compose_shape_1, compose_shape_2, ...\n"
            "and remain on canvas for subsequent commands.\n"
            "Saves a construction JSON alongside each output PNG.\n"
            "\n"
            "LOAD <composition_name> reloads a saved composition."
        ),
    },
    'REFLECT': {
        'synopsis': 'Mirror a polygon across an axis through its centroid',
        'usage': (
            "REFLECT <name> AXIS=horizontal|vertical|major|minor\n"
            "\n"
            "  name   Polygon shape to reflect\n"
            "  AXIS   Mirror axis:\n"
            "           horizontal — reflect top/bottom (across horizontal line)\n"
            "           vertical   — reflect left/right (across vertical line)\n"
            "           major      — reflect across the shape's major principal axis\n"
            "           minor      — reflect across the shape's minor principal axis\n"
            "\n"
            "Examples:\n"
            "  REFLECT shape1 AXIS=horizontal\n"
            "  REFLECT shape1 AXIS=major"
        ),
    },
    'HOLLOW': {
        'synopsis': 'Cut brush-stroke hollows into a polygon, optionally breaking out',
        'usage': (
            "HOLLOW [<name>] [RIM=min,max] [HOLLOWS=min,max] [WALL=min,max] [SPREAD=s]\n"
            "       [ALONG=p] [TILT=lo,hi] [DOOR=p] [DOOR_GAP=min,max]\n"
            "       [DOOR_POS=any|end|middle] [BREAKOUT=p] [PLUG=p] [GAP=min,max]\n"
            "       [ROUGH=px] [ROUGH_SPACING=px] [SIMPLIFY=px]\n"
            "\n"
            "  name           Polygon to hollow (optional if WORKWITH is set)\n"
            "  RIM            Rim width range, px - varies smoothly along the edge\n"
            "  HOLLOWS        Number of hollows; walls are cut between them. Each\n"
            "                 wall cuts the largest piece across its own long\n"
            "                 axis, so walls run in varied directions\n"
            "  WALL           Wall width range between hollows, px\n"
            "  SPREAD         Hollow size variation (0-1). 0 = each wall halves\n"
            "                 the piece it cuts, 1 = cuts anywhere from 25-75%\n"
            "                 of the piece; between blends the two\n"
            "  ALONG          Chance a wall runs along its piece's long axis\n"
            "                 instead of across it (0-1), scaled by how round\n"
            "                 the piece is: long thin pieces are still cut\n"
            "                 across. 0 = always across\n"
            "  TILT           Wall tilt range off its direction, degrees (0-90),\n"
            "                 to a random side. A single value t means 0,t.\n"
            "                 Applies to every wall\n"
            "  DOOR           Chance each wall gets a doorway (0-1): a gap that\n"
            "                 keeps the two sides one hollow, leaving square-\n"
            "                 tipped spurs or stubs. Doorways mean fewer hollows\n"
            "                 than HOLLOWS (it still counts walls + 1)\n"
            "  DOOR_GAP       Doorway width range, fraction of the wall's length\n"
            "                 (0-1). Never narrower than roughening can pinch\n"
            "  DOOR_POS       any = random, end = one spur, middle = two stubs.\n"
            "                 Stubs are at least 25% of the wall, else the gap\n"
            "                 moves to an end\n"
            "  BREAKOUT       Chance each hollow breaks out to the outside (0-1).\n"
            "                 At most one break-out per hollow, so the shape\n"
            "                 always stays in one piece\n"
            "  PLUG           Plug some holes, leaving solid chunks (0-1).\n"
            "                 Plugging k holes has weight PLUG^k, so low counts\n"
            "                 are favoured; 0 = never, 1 = any count equally\n"
            "                 likely. Broken-out hollows are never plugged, and\n"
            "                 at least one hollow always remains\n"
            "  GAP            Break-out channel width range, px\n"
            "  ROUGH          Angular roughness of hollow edges, px (0 = smooth)\n"
            "  ROUGH_SPACING  About one roughness jog per this much edge, px\n"
            "  SIMPLIFY       Hollow outline simplification tolerance, px\n"
            "\n"
            "Defaults come from config.json 'hollow'. Hollows that do not break\n"
            "out become holes. A shape can be hollowed only once -\n"
            "UNHOLLOW it to hollow it again. Holes the shape already has\n"
            "(e.g. from FUSE) are kept, with a rim around them too.\n"
            "\n"
            "Examples:\n"
            "  HOLLOW s1\n"
            "  HOLLOW s1 RIM=10,24 HOLLOWS=2,3 BREAKOUT=0.5\n"
            "  HOLLOW s1 HOLLOWS=3 BREAKOUT=1 GAP=15,40\n"
            "  HOLLOW s1 HOLLOWS=3 SPREAD=0.8\n"
            "  HOLLOW s1 HOLLOWS=4 ALONG=0.7 TILT=10,40\n"
            "  HOLLOW s1 HOLLOWS=5 DOOR=0.5 DOOR_GAP=0.2,0.5\n"
            "  HOLLOW s1 HOLLOWS=4 PLUG=0.5"
        ),
    },
    'UNHOLLOW': {
        'synopsis': 'Undo HOLLOW: restore the solid outline, removing the holes',
        'usage': (
            "UNHOLLOW [<name>]\n"
            "\n"
            "  name       Hollowed polygon (optional if WORKWITH is set)\n"
            "\n"
            "HOLLOW saves the outline it started from; it follows the shape\n"
            "through MOVE, ROTATE, SCALE, RESIZE, REFLECT, DEFORM and\n"
            "STORE/LOAD, and UNHOLLOW restores it exactly.\n"
            "\n"
            "Without a saved outline (shapes hollowed before UNHOLLOW\n"
            "existed, or reshaped by RIGID after hollowing) it is a best\n"
            "guess: the holes HOLLOW made are removed (holes from before,\n"
            "e.g. FUSE, stay) and each break-out channel is closed with a\n"
            "straight line across its mouth.\n"
            "\n"
            "Style is left as it is. Afterwards the shape can be hollowed\n"
            "again.\n"
            "\n"
            "Examples:\n"
            "  UNHOLLOW s1\n"
            "  UNHOLLOW            (uses WORKWITH context)"
        ),
    },
    'RIGID': {
        'synopsis': 'Put polygon edges on a fixed set of directions (elbows/staircases)',
        'usage': (
            "RIGID [<name>] [DIRS=ortho|hex|octo|random|a,b,...] [COUNT=n|min,max]\n"
            "      [TILT=deg|min,max] [STEPS=n|min,max | STEP=px]\n"
            "      [ELBOW=out|in|alt|out:w,in:w] [EDGES=p] [MIN_EDGE=px] [HOLES=on|off]\n"
            "\n"
            "  name      Polygon to reshape (optional if WORKWITH is set)\n"
            "  DIRS      Allowed edge directions in degrees. 0 is always\n"
            "            included, so list only the others: DIRS=70 means\n"
            "            0 and 70. Directions are lines (0 also means 180).\n"
            "            ortho = 90, hex = 60,120, octo = 45,90,135.\n"
            "            Angles may be separated by , or /\n"
            "            random = draw COUNT directions (besides 0), at least\n"
            "            config rigid.sep degrees apart\n"
            "  COUNT     How many random directions besides 0 (DIRS=random only).\n"
            "            n or min,max (inclusive)\n"
            "  TILT      Turn the whole direction set, degrees (or a random\n"
            "            range). Without it, 0 means horizontal\n"
            "  STEPS     Corners per edge: 1 = one elbow, more = a staircase.\n"
            "            min,max picks per edge\n"
            "  STEP      Instead of STEPS: about one corner per this many px,\n"
            "            so the grain is even all round\n"
            "  ELBOW     Which side each corner goes: out = adds material\n"
            "            (bulges), in = removes it (bites), alt = alternates,\n"
            "            or weights like out:3,in:1 picked per edge\n"
            "  EDGES     Chance each edge is reshaped (0-1); the rest stay free\n"
            "  MIN_EDGE  Leave edges shorter than this alone, px\n"
            "  HOLES     Also reshape hole outlines (from HOLLOW)\n"
            "\n"
            "Original vertices stay where they are. Where a corner would make\n"
            "the outline cross itself or a hole, only that step is changed:\n"
            "its corner is flipped, then split into shallower steps, and as a\n"
            "last resort that piece keeps its original angle. The result line\n"
            "shows the directions used and how many fixes were needed.\n"
            "Outward corners can push the shape past the canvas edge; it is\n"
            "then moved back inside (shrunk first if too big), keeping\n"
            "config rigid.fit_margin px clear. Set rigid.fit false to turn\n"
            "this off.\n"
            "Defaults come from config.json 'rigid'.\n"
            "\n"
            "Examples:\n"
            "  RIGID s1\n"
            "  RIGID s1 STEPS=4 ELBOW=in\n"
            "  RIGID s1 DIRS=70 TILT=15\n"
            "  RIGID s1 DIRS=random COUNT=1,3 TILT=0,90\n"
            "  RIGID s1 DIRS=octo STEP=10 ELBOW=out:3,in:1 EDGES=0.7"
        ),
    },
    'HELP': {
        'synopsis': 'Show command help in the log',
        'usage': (
            "HELP [<command>]\n"
            "\n"
            "  (bare)    Print compact index of all commands\n"
            "  command   Print full usage for that command\n"
            "\n"
            "Examples:\n"
            "  HELP\n"
            "  HELP COLOR\n"
            "  HELP WORKWITH"
        ),
    },
    'MOUSE': {
        'synopsis': 'Move, scale, rotate, mirror and deform shapes with mouse and keys',
        'usage': (
            "Canvas gestures run ordinary commands; each one is shown in the\n"
            "command log (not in up/down recall). Applies to the active canvas.\n"
            "The blue hint above the canvas lists what you can do with the\n"
            "current selection; the Keys button beside it shows this help.\n"
            "\n"
            "Mouse:\n"
            "  click            Select the topmost shape (a group selects whole)\n"
            "  shift+click      Group a shape with the selection (see Groups)\n"
            "  alt+click        Select the next shape underneath\n"
            "  drag empty area  Box-select shapes wholly inside the box (loose)\n"
            "  drag a shape     MOVE the selection. A selected shape under the\n"
            "                   pointer is dragged even if others lie on top\n"
            "                   (alt+click down to it, then drag)\n"
            "  corner handle    SCALE about the centroid (shift: free RESIZE)\n"
            "  side handle      RESIZE along one axis\n"
            "  round handle     ROTATE (shift: 15 degree steps)\n"
            "\n"
            "Keys (click the canvas first):\n"
            "  arrows           Nudge 1px (shift: 10px); a run becomes one MOVE\n"
            "  R / shift+R      ROTATE +15 / -15 degrees\n"
            "  H / V            Mirror left-right / top-bottom (REFLECT, polygons)\n"
            "  D                Toggle DEFORM handles (one polygon): a box on the\n"
            "                   principal axes; drag its ends or corners\n"
            "  G                GROUP a box-selected (loose) set\n"
            "  U                UNGROUP the selected group\n"
            "  Del              DELETE the selection (a group with its members)\n"
            "  ctrl+A           Select all     Esc  Clear selection\n"
            "  ctrl+Z / ctrl+Y  UNDO / REDO\n"
            "  other keys       Go to the command prompt\n"
            "\n"
            "Groups (they stay until ungrouped - deselecting changes nothing):\n"
            "  click a, shift+click b      GROUP grp1 a b\n"
            "  group selected, shift+click another shape\n"
            "                              UNGROUP grp1 + GROUP grp1 a b c\n"
            "  group selected, shift+click a member\n"
            "                              EXTRACT b FROM grp1\n"
            "  To nest a group in a new one, select the plain shape first and\n"
            "  shift+click the group. RENAME grp1 to give it a proper name.\n"
            "A selected group scales/rotates about its common centre; H/V\n"
            "mirror each polygon in it in place. A loose box selection moves,\n"
            "nudges, rotates and mirrors shape by shape and has no handles.\n"
            "\n"
            "While dragging, the status box shows the command that will run;\n"
            "nothing changes until the mouse is released.\n"
            "Generated commands always name the shape - WORKWITH is not used.\n"
            "\n"
            "MAIN layers: a click finds shapes in every visible, unlocked\n"
            "layer, topmost layer first. A shape in another layer is reached\n"
            "by running LAYER USE <layer> first. alt+click steps down through\n"
            "the layers too. Box-select, shift+click and ctrl+A work in the\n"
            "active layer only, and select nothing there if it is hidden or\n"
            "locked."
        ),
    },
    'UNDO': {
        'synopsis': 'Undo the last change to the shapes (ctrl+Z)',
        'usage': (
            "UNDO\n"
            "\n"
            "Restores the shapes on both canvases and the stash to how they\n"
            "were before the last command that changed them. A multi-shape\n"
            "drag counts as one step. Up to 50 steps.\n"
            "\n"
            "Interactive only - not for scripts. Files a command wrote (SAVE,\n"
            "STORE, BATCH output) are not removed, and the active canvas is not\n"
            "switched back.\n"
            "\n"
            "See also: REDO, HELP MOUSE"
        ),
    },
    'REDO': {
        'synopsis': 'Re-apply the last undone change (ctrl+Y)',
        'usage': (
            "REDO\n"
            "\n"
            "Re-applies what the last UNDO took back. Any new change clears\n"
            "the redo list. Interactive only.\n"
            "\n"
            "See also: UNDO"
        ),
    },
}