# Shape Studio — Primer

*Built from source. For Mr. Chuck.*

---

## What It Is

Shape Studio is a Python/Tkinter desktop application for generating and exploring procedurally created polygon shapes. The current primary use is producing interesting forms that serve as inspiration for painting composition. It runs by typing commands; existing shapes can also be moved, scaled, rotated, mirrored and deformed with the mouse (see **Mouse & Keyboard Manipulation**), which generates the same commands. There is no freehand drawing.

The canvas is **768×768 pixels**. Output PNGs are 768×768.

---

## The Interface

Three panels:

- **Left** — command log (everything typed and its result)
- **Center** — canvas display
- **Right** — integrated help browser

The app opens as a normal window, centred and sized to 97% of the screen above the taskbar. **F11** or **Esc** toggles fullscreen. In `config.json` → `ui`, `window_scale` sets the size (0.5–1.0), and `"start_fullscreen": true` brings back the old fullscreen start.

Type commands at the bottom prompt. Use **↑ / ↓** to scroll command history (history is persisted across sessions). The **status box** to the right of the command prompt shows results, the active canvas and any WORKWITH context currently set.

---

## Two Canvases: WIP and MAIN

There are always two independent canvases in memory.

| Canvas | Role |
|--------|------|
| `WIP`  | Work in progress — your scratch space |
| `MAIN` | The output canvas — what gets saved |

At startup, WIP is active. Every drawing command acts on whichever canvas is currently active. Switch with:

```
SWITCH WIP
SWITCH MAIN
```

Shapes on WIP and MAIN are entirely separate. A shape named `s1` on WIP is a different object from a shape named `s1` on MAIN.

---

## Getting Help In-App

```
HELP                   # Compact index of all commands
HELP <command>         # Full usage for a specific command
INFO <shapename>       # Details about a shape on the active canvas
INFO PROC dynamic_polygon   # Full parameter reference for the PROC method
LIST PROC              # List available procedural methods
```

---

## Basic Shape Commands

### LINE
```
LINE <name> <x1>,<y1> <x2>,<y2>

LINE horizon 50,400 718,400
```

### POLY
Three or more points, space-separated.
```
POLY <name> <x1>,<y1> <x2>,<y2> <x3>,<y3> [...]

POLY tri 100,600 400,100 700,600
```

---

## Styling

All style commands accept an optional shape name. If you have a WORKWITH context active (see below), the name can be omitted.

### COLOR — outline/stroke color
```
COLOR [<name>] <color>

COLOR s1 black
COLOR s1 #2C3E50
COLOR s1 rgb(52,152,219)
COLOR s1 hsv(200,80,90)
```

Accepted color formats: named colors (`red`, `black`, `white`…), `#rrggbb` hex, `#rgb` short hex, `rgb(r,g,b)`, `hsv(h,s,v)` (H: 0–360, S/V: 0–100).

### WIDTH — stroke width
```
WIDTH [<name>] <pixels>     # integer, minimum 1

WIDTH s1 3
```

### FILL — fill color, or none
```
FILL [<name>] <color|NONE>

FILL s1 white
FILL s1 #F0F0F0
FILL s1 NONE           # removes fill
```

### ALPHA — opacity
```
ALPHA [<name>] <0.0–1.0>    # 0=invisible, 1=fully opaque

ALPHA s1 0.6
```

### ZORDER — drawing order
```
ZORDER [<name>] <integer>   # lower = further back

ZORDER s1 10
```

Shapes are auto-assigned z-order on creation (incrementing counter). `RESET_ZORDER` resets the counter if it drifts:
```
RESET_ZORDER           # reset to 0
RESET_ZORDER 10        # reset to specific value
```

---

## WORKWITH — Implicit Shape Context

When exploring a shape interactively, repeatedly typing its name gets tedious. WORKWITH sets an implicit target for all style and transform commands.

```
WORKWITH <name>        # set context
WORKWITH OFF           # clear context (also bare WORKWITH)
```

With WORKWITH set, the name argument becomes optional:
```
WORKWITH shape1
COLOR black            # targets shape1
WIDTH 3                # targets shape1
FILL NONE              # targets shape1
WORKWITH OFF
```

An explicit name in a command always overrides WORKWITH. WORKWITH is ignored during RUN and BATCH execution.

---

## Transforms

All transforms accept an optional shape name; WORKWITH applies if name is omitted.

```
MOVE   [<name>] <dx>,<dy>          # translate by delta pixels
ROTATE [<name>] <degrees>           # rotate around centroid
SCALE  [<name>] <factor>            # uniform scale (1.5 = 50% larger)
RESIZE [<name>] <xfactor> [yfactor] # per-axis scale; omit y for uniform
```

> **Group restriction:** if a shape is a member of a group, transforms must be applied to the group, not the individual shape. EXTRACT the shape first if you need to transform it independently.

---

## Mouse & Keyboard Manipulation

Shapes on the active canvas can be manipulated directly. Every gesture runs an ordinary command — `MOVE`, `SCALE`, `RESIZE`, `ROTATE`, `REFLECT`, `DEFORM` or `DELETE` — which appears in the command log and in ↑/↓ history exactly as if you had typed it, so interactive work can be copied into scripts. While you drag, an orange outline previews the result and the status box shows the command that will run; nothing changes until you release the mouse.

The blue hint at the right of the bar above the canvas always lists what you can do with the current selection (for example `3 shapes, not grouped — G to group …`), and adds *(click canvas for keys)* when the keyboard is still in the command box. The **Keys** button above the canvas prints `HELP MOUSE` to the log.

| Mouse | Does |
|-------|------|
| click | select the topmost shape (clicking a group member selects the whole group) |
| shift+click | group a shape with the selection (see below) |
| alt+click | select the next shape underneath (for stacked shapes) |
| drag empty area | box-select shapes wholly inside the box (a loose set, not grouped) |
| drag a shape | `MOVE` the selection (one command per selected shape or group) |
| corner handle | `SCALE` about the centroid; with shift, free `RESIZE` |
| side handle | `RESIZE` along one axis |
| round handle above | `ROTATE`; with shift, 15° steps |

| Key (canvas focused) | Does |
|-----|------|
| arrows / shift+arrows | nudge 1 / 10 px — a run of nudges becomes one `MOVE` |
| R / shift+R | `ROTATE` +15° / −15° |
| H / V | mirror left-right / top-bottom (`REFLECT AXIS=vertical` / `AXIS=horizontal`, polygons only) |
| D | toggle **DEFORM handles** for one polygon: a purple box on its principal axes. Drag an end handle to stretch along that axis, a corner to change both → `DEFORM <name> AXIS=major ALONG=a ACROSS=b` |
| G | `GROUP` a box-selected (loose) set |
| U | `UNGROUP` the selected group |
| Del | `DELETE` the selection — a group goes with its members |
| ctrl+A / Esc | select all / clear selection |
| ctrl+Z / ctrl+Y | undo / redo |
| any other key | jumps to the command prompt |

Scaling and rotating pivot on the shape's centroid, just like the typed commands. Generated commands always name the shape, so WORKWITH isn't involved.

### Groups with the mouse

Shift+click is the group constructor. These are ordinary groups: they stay until you ungroup them, so you can build several, and deselecting changes nothing.

| You do | Runs |
|--------|------|
| click `a`, shift+click `b` | `GROUP grp1 a b` |
| with `grp1` selected, shift+click `c` | `UNGROUP grp1` then `GROUP grp1 a b c` (same name) |
| with `grp1` selected, shift+click member `b` | `EXTRACT b FROM grp1` (the group dissolves if one member would remain) |
| U on a selected group | `UNGROUP grp1` — the members stay selected as a loose set |
| G on a box-selected set | `GROUP grp2 ...` |
| Del on a selected group | `UNGROUP grp1`, then `DELETE` each member |

Clicking any member selects its whole group. A selected group scales and rotates about its common centre; H/V mirror each polygon in it in place. To nest a group inside a new one, select the plain shape first and shift+click the group. `RENAME grp1 <name>` gives it a proper name.

A box selection that isn't grouped is **loose**: it moves, nudges, rotates and mirrors shape by shape (one undo step) and has no scale/rotate handles — press G to group it first. A group that was LOADed as one piece can be moved and transformed but not edited member by member.

### UNDO / REDO

`UNDO` (ctrl+Z) restores the shapes on both canvases and the stash to how they were before the last command that changed them; `REDO` (ctrl+Y) re-applies it. A multi-shape drag is one step; up to 50 steps are kept. They work for typed commands too, but only for shapes — files already written by `SAVE`, `STORE` or `BATCH` stay, and the active canvas isn't switched back. Interactive only; not for scripts.

---

## Grouping

```
GROUP   <group_name> <shape1> <shape2> [...]
UNGROUP <group_name>                    # dissolves group; members stay on canvas
EXTRACT <member> FROM <group_name>      # removes one member from group
```

GROUP, MOVE, ROTATE, SCALE, RESIZE all work on group names.

---

## Other Shape Management

### DELETE
```
DELETE <name> CONFIRM      # CONFIRM flag required to actually delete
```

### RENAME
```
RENAME <old_name> <new_name>
```
The shape's original (canonical) name is preserved internally; the display name changes.

---

## Canvas Management

```
CLEAR [WIP|MAIN|STASH] ALL   # ALL flag required; omit target to use active canvas
CLEAR ALL                     # clear active canvas
CLEAR MAIN ALL                # clear MAIN specifically
CLEAR STASH ALL               # clear the stash

LIST                   # shapes on active canvas
LIST WIP               # shapes on WIP
LIST MAIN              # shapes on MAIN
LIST STASH             # shapes in stash
LIST STORE             # shapes in project store (disk)
LIST GLOBAL            # shapes in global library (disk)
LIST PROC              # available procedural methods
LIST PRESET dynamic_polygon   # built-in presets for dynamic_polygon
LIST EXECUTABLES <file>       # executables defined in a script file
```

---

## Moving Shapes Between Canvases

### PROMOTE — WIP → MAIN
```
PROMOTE <name>           # move (shape leaves WIP)
PROMOTE COPY <name>      # copy (shape stays in WIP too)
```

### UNPROMOTE — MAIN → WIP
```
UNPROMOTE <name>         # move
UNPROMOTE COPY <name>    # copy
```

Name collisions are resolved automatically with a suffix.

---

## Temporary Storage: STASH

The stash is in-memory, session-only holding. Useful for temporarily getting a shape out of the way.

```
STASH <name>       # removes shape from active canvas to stash
UNSTASH <name>     # copies shape from stash back to active canvas
UNSTASH MOVE <name>  # moves (removes from stash after restoring)
```

---

## Permanent Storage: STORE / LOAD

STORE saves a shape as a JSON file on disk. It persists across sessions.

```
STORE <name>           # save to project store (shapes/ directory)
STORE sa227/<name>     # save to shapes/sa227/<name>.json (directory created)
STORE GLOBAL <name>    # save to global library (~/.shapestudio/shapes)

LOAD <name>            # load onto active canvas (project store searched first, then global)
LOAD <name> AS <new>   # ... and call it <new> on the canvas
```

`<name>` is a path under `shapes/`, e.g. `LOAD sa227/LCH/run3_0043 AS 3-43`. Without `AS`, the shape is named after the last part of the path (`run3_0043`). Name collisions on load are resolved automatically with a suffix.

---

## Saving PNGs

```
SAVE <filename>        # saves MAIN canvas as PNG to output/ directory
                       # .png extension added automatically if omitted
```

Note: SAVE always saves **MAIN**, regardless of which canvas is active.

---

## Project Save/Load

Saves the full session state: both canvases, stash.

```
SAVE_PROJECT <filename>      # saves to projects/ directory (.shapestudio extension auto-added)
LOAD_PROJECT <filename>      # restores full session
```

---

## VIEWPORT — Composition Guide

VIEWPORT draws a centered border on the canvas display to help you frame a composition — useful when you have a physical canvas of a specific aspect ratio in mind. It appears on both WIP and MAIN displays. **It does not affect saved PNGs.**

```
VIEWPORT 538,768       # absolute pixels (width, height), centered on 768×768
VIEWPORT 0.7,1.0       # ratio shorthand (same result — 0.7×768 = 538)
VIEWPORT 1.0,1.0       # full canvas border
VIEWPORT OFF           # remove the guide
```

Any value containing a decimal point is treated as a ratio multiplier against 768.

---

## The PROC System — Procedural Generation

PROC is how interesting shapes get made. It algorithmically builds a polygon by placing initial vertices, connecting them, and then iteratively applying evolution operations to the edges.

### Basic syntax
```
PROC dynamic_polygon <name> PARAM=value [PARAM=value ...]
```

### Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `VERTICES` | int or `min,max` | Number of starting vertices, or a random range |
| `BOUNDS` | `x1,y1,x2,y2` | Bounding box — shape will stay inside this area |
| `ITERATIONS` | int | How many evolution steps to apply |
| `CONNECT` | `angle_sort` or `convex_hull` | How initial vertices are wired into a polygon |
| `OPERATIONS` | list | Which operations to use (see below) |
| `BREAK_MARGIN` | float 0.0–0.5 | Minimum distance from segment endpoints for insertions |
| `BREAK_WIDTH_MAX` | float 0.0–1.0 | Maximum insertion width as fraction of segment length |
| `PROJECTION_MAX` | float | Maximum projection distance multiplier |
| `MIN_SEGMENT_LENGTH` | int (pixels) | Segments shorter than this are skipped |
| `DIRECTION_BIAS` | `inward`, `outward`, or `random` | Preferred projection direction |
| `SQUAREWAVE_INDEPENDENT_DIRECTIONS` | bool | Each squarewave step can go a different direction |
| `SQUAREWAVE_OPPOSITE_DIRECTION_PROB` | float 0.0–1.0 | Probability of reversing direction in squarewave |
| `LEAN_RATIO_MIN` / `LEAN_RATIO_MAX` | float | Leaning sawtooth: long flank ÷ short flank length (default 3–5). Tooth height follows from base width and ratio; `PROJECTION_MAX` does not apply |
| `LEAN_SLANT_MAX` | float (degrees) | Leaning sawtooth: random tilt of the short flank from upright, either way (default 15) |
| `LEAN_EXTEND_PROB` | float 0.0–1.0 | `lean_sawtooth`: chance a flank continues past the peak into an overhanging protrusion (default 0.3) |
| `LEAN_PAIR_EXTEND_PROB_INWARD` / `_OUTWARD` | float 0.0–1.0 | Pair: per-tooth extension chance by facing (defaults 0.3 / 0.1); each tooth rolls separately, so 0, 1 or 2 extensions |
| `LEAN_EXTEND_MIN` / `LEAN_EXTEND_MAX` | float | Extension length past the peak, fraction of the long flank (default 0.3–0.5) |
| `LEAN_CAP_MIN` / `LEAN_CAP_MAX` | float | Extension end cap length, fraction of the short flank (default 0.8–1.2) |
| `LEAN_EXTEND_FLANK` | `long`, `short`, or `random` | Which flank is extended (default `long`); `random` picks per tooth. Length units are the same either way |
| `LEAN_PAIR_FACING` | `inward`, `outward`, or `random` | Pair: long flanks face the gap between the teeth (`inward`) or short flanks do (`outward`) |
| `LEAN_PAIR_GAP_MIN` / `LEAN_PAIR_GAP_MAX` | float 0.0–1.0 | Pair: gap between teeth as fraction of the pair's span (0 = teeth share a base point) |
| `CROOK_ANGLE_MIN` / `CROOK_ANGLE_MAX` | float (degrees) | Knee bend angle range (default 30–90) |
| `CROOK_LIMB_RATIO` | float | Minimum limb length ÷ width to be bent (default 3.0) |
| `CROOK_MIN_WIDTH` | float (pixels) | Ignore limbs narrower than this (default 20) |
| `CROOK_MIN_LENGTH` | float (pixels) | Ignore limbs shorter than this, whatever their ratio (default 80) — keeps squarewave/sawtooth teeth from counting as limbs |
| `CROOK_CENTER_JITTER` | float 0.0–0.5 | Random offset of the knee from the limb center, as fraction of limb length (default 0.15) |
| `MIN_ANGLE` | float (degrees) | Validation: smallest vertex angle allowed, for this PROC only (default from config, 20) |
| `MIN_CLEARANCE` | float (pixels) | Validation: smallest gap between non-adjacent segments, for this PROC only (default from config, 15) |
| `VERBOSE` | int | Debug verbosity; 0 = off |

### Operations

Operations are what reshape the polygon each iteration. You specify which ones to use and can weight them.

| Operation | Effect |
|-----------|--------|
| `split_offset` | Splits a segment and offsets the new point perpendicularly |
| `sawtooth` | Inserts a V-shaped bump on a segment |
| `squarewave` | Inserts a rectangular step on a segment |
| `remove_point` | Removes an existing vertex (simplification) |
| `distort_original` | Shifts an existing vertex |
| `lean_sawtooth` | Low ramp tooth — long flank 3–5× the short flank — optionally extended past the peak into an overhanging protrusion. See note below |
| `lean_sawtooth_pair` | Pair of leaning teeth on one segment, same direction/ratio/slant, mirrored; each tooth may be extended independently |
| `crook` | Bends a limb (a narrow run of the shape) at a knee near its center; sharp outside corner, limb width kept. Needs a shape that already has limbs — see note below |

**Specifying operations — three formats:**

Equal weight (any will be chosen with equal probability):
```
OPERATIONS=split_offset,sawtooth
```

Weighted (colon-delimited weight after each name):
```
OPERATIONS=split_offset:10,sawtooth:5,squarewave:3,remove_point:1,distort_original:1
```

Higher number = more likely to be chosen each iteration.

**Note on leaning sawtooth extensions:** the notch under an overhang is sharper than the default 20° angle limit, and low ramps sit close to their own base, so at default validation extensions are almost always rejected. Loosen validation for the PROC that uses them, e.g. `MIN_ANGLE=12 MIN_CLEARANCE=8`. Teeth are sized automatically to clear `MIN_CLEARANCE`, so short segments may be skipped.

**Note on `crook`:** it only acts on limbs — stretches of the shape at least `CROOK_LIMB_RATIO` times as long as they are wide. Freshly generated shapes rarely have them, so in a normal run most crook attempts find nothing and the iteration passes unchanged. It is most effective on a DERIVE from a stored shape that already has limbs (`source_shape`). To use it in fresh runs, lower `CROOK_LIMB_RATIO` to about 2.0; `CROOK_MIN_LENGTH` (default 80px) keeps it from treating squarewave/sawtooth teeth as limbs.

### Built-in presets

Presets provide a shorthand for known-good parameter sets:
```
LIST PRESET dynamic_polygon

PROC dynamic_polygon s1 PRESET=organic BOUNDS=100,100,668,668
```

Available presets: `simple`, `complex`, `organic`.

### Examples

```
# Simple, low-complexity shape
PROC dynamic_polygon s1 VERTICES=5,7 BOUNDS=100,100,668,668 ITERATIONS=8 OPERATIONS=split_offset

# Organic, flowing form — inward bias, moderate complexity
PROC dynamic_polygon s1 VERTICES=6,10 BOUNDS=100,100,668,668 ITERATIONS=15 OPERATIONS=sawtooth DIRECTION_BIAS=inward BREAK_WIDTH_MAX=0.4 PROJECTION_MAX=1.5

# Angular, outward-reaching form
PROC dynamic_polygon s1 VERTICES=4,6 BOUNDS=100,100,668,668 ITERATIONS=12 OPERATIONS=squarewave DIRECTION_BIAS=outward PROJECTION_MAX=2.0

# Full variety — weighted mix of all operations
PROC dynamic_polygon s1 VERTICES=6,10 BOUNDS=150,150,618,618 ITERATIONS=20 OPERATIONS=split_offset:10,sawtooth:5,squarewave:4,remove_point:1,distort_original:1 DIRECTION_BIAS=random BREAK_WIDTH_MAX=0.15 PROJECTION_MAX=4.0
```

### Typical single-image workflow

```
SWITCH MAIN
CLEAR MAIN ALL
PROC dynamic_polygon s1 VERTICES=6,10 BOUNDS=100,100,668,668 ITERATIONS=15 OPERATIONS=split_offset:5,sawtooth:3,squarewave:2 DIRECTION_BIAS=random BREAK_WIDTH_MAX=0.15 PROJECTION_MAX=4.0
COLOR s1 black
WIDTH s1 3
FILL s1 NONE
SAVE myshape
```

---

## HOLLOW — Brush-Stroke Hollows

HOLLOW cuts one or more hollows into a finished polygon, leaving a rim that follows the outline like a brush stroke. The rim width varies smoothly along the edge, and the hollow's own edge is angular and rough.

```
HOLLOW [<name>] [RIM=min,max] [HOLLOWS=min,max] [WALL=min,max] [SPREAD=s] [BREAKOUT=p] [PLUG=p] [GAP=min,max] [ROUGH=px] [ROUGH_SPACING=px] [SIMPLIFY=px]
```

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `RIM` | 12,28 | Rim width range (px), varying smoothly along the edge |
| `HOLLOWS` | 1,1 | Number of hollows; walls are cut between them |
| `WALL` | 8,20 | Wall width range between hollows (px); each wall tapers |
| `SPREAD` | 0.3 | Hollow size variation, 0–1: 0 = equal sizes, 1 = walls at fully random positions, between blends the two. Walls stay within 5–95% of the hollow area |
| `BREAKOUT` | 0.3 | Chance each hollow breaks out to the outside, leaving a gap in the rim |
| `PLUG` | 0 | Plug some holes, leaving solid chunks, 0–1. Plugging k holes has weight PLUG^k, so low counts are favoured: 0 = never, 1 = any count equally likely. Broken-out hollows are never plugged, and at least one hollow always remains |
| `GAP` | 12,30 | Break-out channel width range (px) |
| `ROUGH` | 6 | Angular roughness of hollow edges (px); 0 = smooth |
| `ROUGH_SPACING` | 40 | About one roughness jog per this much hollow edge (px) |
| `SIMPLIFY` | 3 | Hollow outline simplification (px) — larger = fewer, longer edges |

- A hollow that does not break out becomes a **hole**: the background and anything behind shows through it, and its outline is drawn.
- Each hollow breaks out at most once, so the shape always stays in one piece. With several hollows all breaking out, the walls become fingers reaching from the rim.
- Hollowing is one level only: a hollowed shape cannot be hollowed again.
- Holes move with the shape under MOVE, ROTATE, SCALE, RESIZE, DEFORM and REFLECT, and are kept by STORE/LOAD, STORE POINTS (`"holes"` key) and IMPORT.
- A break-out reshapes the outer outline only at the channel mouth; the rest of the outline is unchanged.

```
HOLLOW s1
HOLLOW s1 HOLLOWS=2,3 BREAKOUT=0.5
HOLLOW s1 HOLLOWS=3 BREAKOUT=1 GAP=15,40
HOLLOW s1 HOLLOWS=3 SPREAD=0.8
HOLLOW s1 HOLLOWS=4 PLUG=0.5
```

---

## RIGID — Edges on Fixed Directions

RIGID makes a polygon's edges run along a small set of allowed directions. An edge that is off-direction becomes an elbow (two legs meeting at a new corner) or a staircase of elbows, built from the two allowed directions on either side of it. The original vertices stay where they are, so the shape keeps its overall form while its angles become rigid.

```
RIGID [<name>] [DIRS=ortho|hex|octo|random|a,b,...] [COUNT=n|min,max] [TILT=deg|min,max] [STEPS=n|min,max | STEP=px] [ELBOW=out|in|alt|out:w,in:w] [EDGES=p] [MIN_EDGE=px] [HOLES=on|off]
```

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `DIRS` | ortho | Allowed directions in degrees. **0 is always included**, so list only the others: `DIRS=70` means 0 and 70. Presets: `ortho` = 90, `hex` = 60,120, `octo` = 45,90,135. `random` draws COUNT directions. Angles may be separated by `,` or `/` |
| `COUNT` | 1 | `DIRS=random` only: how many directions besides 0, `n` or `min,max` (inclusive). They are kept at least `rigid.sep` degrees apart (config, default 15) |
| `TILT` | 0 | Turn the whole direction set (degrees, or a random `min,max`). `ortho TILT=23` gives 23 and 113 |
| `STEPS` | 1 | Corners per edge: 1 = one elbow, more = a staircase. `min,max` picks per edge |
| `STEP` | — | Instead of STEPS: about one corner per this many px, for an even grain all round |
| `ELBOW` | out | Which side corners go: `out` adds material (outline bulges, holes shrink), `in` removes it, `alt` alternates, or weights such as `out:3,in:1` picked per edge |
| `EDGES` | 1 | Chance each edge is reshaped, 0–1; the rest keep their angle |
| `MIN_EDGE` | 0 | Leave edges shorter than this alone (px) |
| `HOLES` | off | Also reshape hole outlines (from HOLLOW) |

- Directions are lines, so 0 also means 180. Two directions do not need to be at right angles: `DIRS=70` gives a slanted grid, and wide gaps (e.g. `DIRS=30`) give long, lopsided corners.
- Where a corner would make the outline cross itself or a hole, only that step changes: its corner is flipped, then split into shallower steps, and as a last resort that short piece keeps its original angle. The result line reports these fixes.
- Outward corners can push the shape past the canvas edge. RIGID then moves it back inside, shrinking it first if it no longer fits, and keeps `rigid.fit_margin` px (config, default 20) clear of the edge. The result line ends with e.g. `kept on canvas (scaled 0.94, moved +0,-40)`. Set config `rigid.fit` to false to turn this off.
- The result line shows the directions actually used (e.g. `DIRS=random COUNT=1,3` → `DIRS=0,62,141`), and they are stored on the shape.
- Typical order is `PROC → RIGID → HOLLOW`: a rigid outline with organic hollows. Running RIGID after HOLLOW with `HOLES=on` makes the holes rigid too.
- RIGID replaces the angles earlier operations made: with `ortho`, a leaning sawtooth tooth becomes a staircase.
- In templates, randomise DIRS with a weighted list such as `[["ortho", 4], ["octo", 2], ["70", 1], ["50/110", 1]]`.

```
RIGID s1
RIGID s1 STEPS=4 ELBOW=in
RIGID s1 DIRS=70 TILT=15
RIGID s1 DIRS=random COUNT=1,3 TILT=0,90
RIGID s1 DIRS=octo STEP=10 ELBOW=out:3,in:1 EDGES=0.7
```

---

## RAND() — Inline Randomization

`RAND(min,max)` and `RANDBOOL()` can appear anywhere in a command. They are evaluated once at parse time (before the command runs). In a BATCH loop they re-evaluate on every iteration, which is how you get variety across a run.

```
PROC dynamic_polygon s1 VERTICES=RAND(5,10) BOUNDS=100,100,668,668 ITERATIONS=RAND(10,25) OPERATIONS=sawtooth
WIDTH s1 RAND(2,4)
```

If both bounds are integers, the result is an integer. If either is a float, the result is a float.

`RANDBOOL()` returns 0 or 1.

---

## Script Files

Instead of typing commands one at a time, put them in a file and run them. Script files live in the `scripts/` directory.

### RUN — execute a script once

```
RUN <scriptfile> [section_or_executable]
```

### Text scripts (.txt)

One command per line. Lines starting with `#` are comments.

```
# myscript.txt
SWITCH MAIN
CLEAR MAIN ALL
PROC dynamic_polygon s1 VERTICES=6,9 BOUNDS=100,100,668,668 ITERATIONS=15 OPERATIONS=sawtooth DIRECTION_BIAS=inward
COLOR s1 black
WIDTH s1 3
```

Run it:
```
RUN myscript.txt
```

Text scripts support labeled sections using `@label` / `EOF` markers:

```
@setup
SWITCH MAIN
CLEAR MAIN ALL
EOF

@organic
PROC dynamic_polygon s1 VERTICES=6,10 BOUNDS=100,100,668,668 ITERATIONS=15 OPERATIONS=sawtooth DIRECTION_BIAS=inward
COLOR s1 black
EOF
```

```
RUN myscript.txt organic
LIST EXECUTABLES myscript.txt      # lists available labels
```

### JSON executable scripts

The format you use in practice. A JSON file with a `template_libraries` list and an `executables` dictionary. Each executable is a named set of template calls with parameters.

```
RUN myscript.json gen1             # run executable 'gen1'
RUN myscript.json --ALL            # run all executables in sequence
LIST EXECUTABLES myscript.json     # list what's available
```

---

## The Template System

Templates are parameterized, reusable command blueprints stored in JSON library files. Executables call templates with specific parameter values.

### Template library file

```json
{
  "version": "1.0",
  "templates": {
    "my_template": {
      "description": "...",
      "commands": [
        "CLEAR MAIN ALL",
        "PROC dynamic_polygon ${name} vertices=${verts} bounds=${bounds} iterations=${iters} operations=${ops} direction_bias=inward",
        "COLOR ${name} ${color}",
        "WIDTH ${name} ${width}"
      ],
      "required_params": ["name", "ops"],
      "optional_params": {
        "verts": "6,10",
        "bounds": "100,100,668,668",
        "iters": "15",
        "color": "black",
        "width": "2"
      }
    }
  }
}
```

- `${varname}` — substitution token
- `required_params` — must be supplied by the caller
- `optional_params` — defaults used when caller doesn't supply them

### proc_params — keeping long PROC commands short

Instead of writing every parameter into the PROC string, a template can list them in a `proc_params` block keyed by the real PROC parameter name. Values may use `${...}` tokens. They are appended to every PROC command in the template.

```json
"commands": ["PROC dynamic_polygon ${name}", "COLOR ${name} ${color}"],
"proc_params": {
  "vertices": "${verts}",
  "operations": "${ops}",
  "lean_pair_facing": "random"
}
```

An executable command can add or override entries with its own `proc_params` block (executable wins over template):

```json
{ "template": "nofill_leaning",
  "params": { "name": "shape1", "ops": "lean_sawtooth_pair" },
  "proc_params": { "lean_pair_facing": "outward", "lean_cap_max": "0.5" } }
```

Leave out any PROC parameter you don't want to change; it falls back to its `config.json` default. Values can't contain spaces.

### proc_passthrough — forwarding params by name

When a template param already has the real PROC parameter name, list a pattern in `proc_passthrough` instead of writing `"x": "${x}"` lines. Every param matching a pattern (`*` is a wildcard) is sent to PROC under its own name, whether it comes from `optional_params`, randomization or the executable's `params`.

```json
"proc_passthrough": ["lean_*", "crook_*"],
"optional_params": {
  "lean_ratio_min": "3",
  "lean_ratio_max": "",
  "crook_angle_min": "30"
}
```

- A param with an empty value (`""`) is not sent, so PROC uses its `config.json` default. Handy for keeping a key in place while testing.
- An explicit `proc_params` entry for the same name wins over pass-through.

### if / then / else — optional commands

A template command can be a conditional entry. Its `then` (or `else`) list of commands runs in place of the entry:

```json
"commands": [
  "PROC dynamic_polygon ${name}",
  { "if": "${hollow}", "then": ["HOLLOW ${name} BREAKOUT=${hollow_breakout}"] },
  { "if": "${color}",  "then": ["COLOR ${name} ${color}"], "else": ["COLOR ${name} gray"] },
  { "if": "${lean} == pair", "then": ["..."] }
],
"optional_params": { "hollow": "no", "color": "", "lean": "none", "hollow_breakout": "0.3" }
```

- `"${x}"` is true unless the value is `no`, `false`, `0`, `none`, `off`, empty, or a number equal to zero (case doesn't matter). So `"color": "black"` is true and `"color": ""` is false.
- `"${x} == value"` compares as text, ignoring case.
- Every `${x}` used in a condition must be declared in `optional_params` or `required_params`; a misspelled name is reported when the library loads.
- Conditions are checked after randomization, so a flag can be randomized per run: `"randomization": { "hollow": ["yes", "no"] }`.
- `else` is optional. `if` entries can't be nested.

### ops_add — adding operations by flag

`ops_add` extends the `ops` param with the operations of every entry whose condition holds. Conditions follow the same rules as `if`. The template must declare `ops`.

```json
"ops_add": [
  { "if": "${lean} == single", "then": "lean_sawtooth:${lean_weight}" },
  { "if": "${lean} == pair",   "then": "lean_sawtooth_pair:${lean_weight}" },
  { "if": "${crook}",          "then": "crook:${crook_weight}" }
],
"optional_params": { "lean": "none", "crook": "no", "lean_weight": "1", "crook_weight": "1" }
```

With `"ops": "sawtooth:1,squarewave:1", "lean": "pair", "crook": "yes", "crook_weight": "3"` the PROC command gets `sawtooth:1,squarewave:1,lean_sawtooth_pair:1,crook:3`.

- Don't write a leading comma; the pieces are joined for you.
- An added op that is already in `ops` replaces its weight there (e.g. `crook:1` becomes `crook:3`).
- An executable command can supply its own `ops_add` list, which replaces the template's list completely. Its conditions may only use params the template declares.

### Executable script file

```json
{
  "version": "1.0",
  "template_libraries": ["library.json"],
  "executables": {
    "gen1": {
      "description": "...",
      "randomization": {
        "iters": [10, 25],
        "projection": {"type": "normal", "min": 0.5, "max": 1.5, "mean": 1.0, "std": 0.3}
      },
      "commands": [
        {
          "template": "my_template",
          "params": {
            "name": "shape1",
            "ops": "split_offset:10,sawtooth:5,squarewave:4,remove_point:1,distort_original:1",
            "bounds": "150,150,618,618",
            "projection": "4.0",
            "width": "3"
          }
        }
      ]
    }
  }
}
```

### The `_` prefix convention — commenting out parameters

Any parameter key starting with `_` (one or more underscores) is **silently ignored**. This is how you keep alternative values in the file without deleting them:

```json
"params": {
  "verts": "6,10",          ← active
  "_verts": "4",            ← disabled (ignored)
  "__verts": "8,12"         ← also disabled
}
```

This is the standard way to preserve experiments while using a different value.

### Executable `optional_params` — defaults for every command

An executable can carry its own `optional_params`. They apply to every command in the executable, which is handy for template flags such as `lean` or `crook`:

```json
"gen226_lean_one": {
  "optional_params": { "lean": "single", "weight_lean": 10 },
  "commands": [ { "template": "organic_outline_nofill", "params": { ... } } ]
}
```

Precedence, lowest to highest: template `optional_params` → script `global_params` → executable `optional_params` → `randomization` → command `params`. So a flag set here can still be randomized, and a command's own `params` always win.

### Randomization in executables

The `randomization` block in an executable specifies how certain parameters are randomized on each BATCH iteration. Four formats:

**Uniform range** (two numbers):
```json
"iters": [10, 25]
```
Produces a random integer between 10 and 25.

**Simple list** (random choice):
```json
"color": ["black", "red", "blue"]
```
Picks one uniformly at random.

**Weighted list** (list of `[value, weight]` pairs):
```json
"color": [["black", 70], ["red", 20], ["blue", 10]]
```
Higher weight = more likely.

**Normal distribution:**
```json
"projection": {"type": "normal", "min": 0.5, "max": 1.5, "mean": 1.0, "std": 0.3}
```
Samples from a normal distribution with rejection sampling to stay within `[min, max]`.

Randomized values become parameters available for template substitution via `${varname}`.

---

## BATCH — Generating Many Images

BATCH runs an executable repeatedly, saving a PNG from each iteration. Randomization re-fires every iteration, producing variety.

```
BATCH <count> <scriptfile> <executable> <output_prefix> [WIP|MAIN] [STORE]
```

- `count` — number of images to generate
- `scriptfile` — JSON file in `scripts/`
- `executable` — which executable to run (or comma-separated list, or `--ALL`)
- `output_prefix` — path prefix for output files (relative to `output/`)
- `WIP|MAIN` — which canvas to save (default: MAIN)
- `STORE` — optional flag: also save shape JSON to `shapes/` alongside each PNG

### Output naming

Files are named `<prefix>_NNNN.png`. Numbering **continues from where it left off** — if `output/run1_0023.png` already exists, the next run starts at `_0024`. You can re-run BATCH on the same prefix to extend a set.

When running multiple executables (comma-separated or `--ALL`), the executable name is appended to the prefix: `<prefix>_<execname>_NNNN.png`.

### Examples

```
# 50 images from a single executable
BATCH 50 sa224.json gen1 sa224/run1 MAIN

# 100 images, also saving shape JSON
BATCH 100 generate_02.json gen02a results/organic MAIN STORE

# All executables in the file
BATCH 20 generate_02.json --ALL results/explore MAIN

# Multiple specific executables
BATCH 30 generate_02.json gen02a,gen02b results/both MAIN
```

### Run log — what made which image

Every BATCH appends one record per executable to `runs.jsonl` in its output folder (e.g. `output/sa226/runs.jsonl`). Each record gets a run id (`r0001`, `r0002`, ...) and holds a copy of the executable and templates as they were at that moment, plus for each image its seed, randomization draws and the exact commands it ran. So you can keep editing one executable in place, and the log remembers every version.

```
LOG LIST                       # one line per run
LOG DIFF                       # latest run vs the previous run of the same executable
LOG DIFF r3 r7                 # any two runs
LOG SHOW r7                    # every setting, and where it came from
LOG SHOW r7 --image 0105       # seed, draws and resolved PROC for one image
LOG VARYING --exec gen226_lean_one   # only the settings that changed across runs
LOG REPORT                     # HTML report with thumbnails, opens in the browser
NOTE slant 45 looks better     # note on the last run
```

- `LOG` and `NOTE` use the log of your last BATCH; `-d sa226` picks another output folder.
- `ops` strings are compared op by op (`ops[sawtooth]`), and `".4"`, `"0.4"` and `0.4` count as the same value.
- Keys disabled with `_` are hidden unless you add `--all`.
- `git 9e38add*` is the commit the run was made on. The `*` means the code had uncommitted changes, and `LOG SHOW` lists which files. Changes in `scripts/` and `templates/` don't count, because the log already keeps a copy of the executable and templates.
- A randomized param shows as `~ min..max`. If `params` also sets it, `LOG SHOW` warns that the draw is ignored.
- Outside the app: `python tools/runlog.py list|show|diff|varying|report ...` with the same arguments.
- In the report, click a thumbnail to open the image viewer. **Prev / Next** (or the ← → keys) step through the visible images, and **Copy** copies that image's `REGEN` line.

### REGEN — getting back shapes you didn't STORE

```
REGEN sa227/LCH/run1_0057              # rebuild that image's shapes on the active canvas
REGEN sa227/LCH/run1_0057 AS 1-57      # ... named 1-57
STORE 1-57                             # keep it
```

The path is the PNG's path under `output/`, without `.png`. REGEN reruns that one image exactly as BATCH did, from the run log: the executable and templates as they were then (so later edits to the script don't matter), the image's seed, draws and commands. It then checks the result against the logged draws and commands and the saved PNG, and says `Exact match`. If something differs, for example because the generator code has changed since, you get a `WARNING` but still see what was generated.

Pasting the PROC line from the log doesn't do this: most of a shape comes from random choices inside PROC, and those depend on where the image's random sequence had got to.

---

## Your Current Scripts and Libraries

The files actively in use reference `library.json` as their template source.

### Template Libraries

| File | Key templates |
|------|--------------|
| `templates/library.json` | `clear_main_template`, `organic_outline_template`, `organic_outline_nofill`, `organic_outline` (with fill), `u_block_skinny_legs`, `bg_shape`, `focal_shape`, `textured_shape`, `accent_line` |
| `templates/library_for_lora.json` | Older set; all templates self-clear MAIN. Use for legacy reference |
| `templates/library_for_lora_1.json` | Minimal: `clear_main_template` + `organic_outline_template` only |

### Script Files

| File | Contents |
|------|---------|
| `scripts/sa224.json` | `clear_main`, `gen1`, `gen2` — for SA224 painting work |
| `scripts/generate_02.json` | `clear_main`, `gen02a`, `gen02b` — block/slab forms |
| `scripts/generate_03_u.json` | `clear_main`, `gen02a`, `gen03u` — U-block variant |
| `scripts/lora_trial_01.json` | Legacy: `clear_main`, `trial_01`, `trial_01b` |
| `scripts/lora_trial_conglomeration.json` | Legacy: larger collection of named trial executables |
| `scripts/weighted_examples.json` | Example of weighted randomization patterns |

---

## File System Layout

```
project root/
├── output/          ← PNG files land here (auto-created)
├── scripts/         ← Your .txt and .json script files
├── shapes/          ← Stored shapes (STORE command), JSON format
├── projects/        ← Saved session states (SAVE_PROJECT)
└── templates/       ← Template library JSON files

config.json          ← System configuration
```

---

## Quick Reference

```
# Shape creation
LINE  <name> x1,y1 x2,y2
POLY  <name> x1,y1 x2,y2 x3,y3 [...]
PROC  dynamic_polygon <name> VERTICES=6,10 BOUNDS=100,100,668,668 ITERATIONS=15 OPERATIONS=split_offset:5,sawtooth:3

# Style (name optional if WORKWITH set)
COLOR  [<name>] <color>          # named / #hex / rgb() / hsv()
WIDTH  [<name>] <int>
FILL   [<name>] <color|NONE>
ALPHA  [<name>] <0.0–1.0>
ZORDER [<name>] <int>
RESET_ZORDER [value]

# WORKWITH context
WORKWITH <name>
WORKWITH OFF

# Transforms (name optional if WORKWITH set)
MOVE   [<name>] dx,dy
ROTATE [<name>] <degrees>
SCALE  [<name>] <factor>
RESIZE [<name>] <xfactor> [yfactor]

# Groups
GROUP   <gname> s1 s2 [...]
UNGROUP <gname>
EXTRACT <member> FROM <gname>

# Other shape ops
DELETE  <name> CONFIRM
RENAME  <old> <new>

# Canvases
SWITCH WIP|MAIN
CLEAR [WIP|MAIN|STASH] ALL
PROMOTE      [COPY] <name>      # WIP → MAIN
UNPROMOTE    [COPY] <name>      # MAIN → WIP

# Stash (in-memory)
STASH   <name>
UNSTASH [MOVE] <name>

# Store (on disk)
STORE [GLOBAL] [<dir>/]<name>
LOAD  <name> [AS <new>]
REGEN <output path> [AS <new>]   # rebuild a BATCH image's shapes from runs.jsonl

# Saving
SAVE <filename>                  # MAIN canvas → output/ as PNG
SAVE_PROJECT <name>              # full session → projects/
LOAD_PROJECT <name>

# Inspection
LIST [WIP|MAIN|STASH|STORE|GLOBAL|PROC]
LIST PRESET dynamic_polygon
LIST EXECUTABLES <scriptfile>
INFO <name>
INFO PROC dynamic_polygon
HELP [<command>]

# Hollows (name optional if WORKWITH set)
HOLLOW [<name>] [RIM=min,max] [HOLLOWS=min,max] [WALL=min,max] [SPREAD=s] [BREAKOUT=p] [PLUG=p] [GAP=min,max] [ROUGH=px]

# Viewport guide (display only, not in PNG)
VIEWPORT <w>,<h>    # pixels or ratios (e.g. 0.7,1.0)
VIEWPORT OFF

# Scripting
RUN   <file.json> <executable>
RUN   <file.txt>  [label]
BATCH <n> <file.json> <exec|exec1,exec2|--ALL> <prefix> [MAIN|WIP] [STORE]

# Inline randomization (re-fires each BATCH iteration)
RAND(min,max)
RANDBOOL()

EXIT | QUIT
```
