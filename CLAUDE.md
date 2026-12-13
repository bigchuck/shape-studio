# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Shape Studio is a Python/Tkinter desktop app driven by typed commands. It generates procedural polygon shapes on a 768×768 canvas and exports PNGs. These are used as inspiration for painting compositions and as LoRA training data. Shapes can also be manipulated with the mouse; every gesture emits the same text commands a user could type. Only dependency: Pillow (Tk ships with Python).

## Commands

Windows, project-local venv at `venv/`. Run everything from the repo root, because paths in `config.json` (`output/`, `scripts/`, `shapes/`, `templates/`, …) are relative to the working directory.

```
venv\Scripts\python main.py                     # run the app (or _run.bat)
venv\Scripts\python test_manipulation.py        # main test suite (Tk UI driven with simulated events)
venv\Scripts\python test_unhollow.py            # HOLLOW/UNHOLLOW (slow: hollows many random shapes)
venv\Scripts\python test_batch_on.py            # BATCH ... ON (temp script; writes then removes output/_test_batch_on)
venv\Scripts\python test_fuse.py                # FUSE (union geometry, holes, HOLLOW on fused shapes)
venv\Scripts\python test_layers.py              # MAIN layers: LAYER commands, layer:name, locks, drawing, project, undo, mouse
venv\Scripts\python test_promote.py             # PROMOTE/UNPROMOTE ... AS
venv\Scripts\python test_import.py              # IMPORT, re-import replaces in place (temp files in interface/_test_import)
venv\Scripts\python test_stale.py               # stale tracking of copied layers (sources, ACCEPT, FUSE, project)
venv\Scripts\python test_config.py              # config tests; set PYTHONIOENCODING=utf-8 or it crashes printing box chars
venv\Scripts\python tools/runlog.py list|show|diff|varying|report   # analyse BATCH run logs (output/<dir>/runs.jsonl)
```

There is no pytest, linter or build step. Tests are plain scripts with `test_*` functions called from `__main__`. They print progress and finish with `ALL PASSED`. To run a single test, import the module and call the function, e.g. `venv\Scripts\python -c "import test_manipulation as t; t.test_hints()"`. `test_distributions.py` is a standalone histogram CLI, not a test suite.

## Architecture

**Command pipeline** (the core of nearly every change):
1. `src/commands/parser.py`: `CommandParser.commands` maps a keyword to `_parse_<cmd>(parts)`, which returns a `cmd_dict` with `'command'`. `RAND(min,max)`/`RANDBOOL()` are substituted into the text before tokenising.
2. `src/commands/executor.py`: `CommandExecutor.execute()` dispatches `cmd_dict['command']` to `_execute_<cmd>(cmd_dict, command_text)`, which returns a result string for the log. **There are two handler tables**: one in `execute()` and one in `_execute_from_dict()`, which is used by structured/JSON commands and bypasses the parser. A new command must be added to the parser table and to both executor tables if it should work from JSON.
3. `src/commands/help_data.py`: the `HELP` dict (`synopsis` + `usage`) behind the in-app `HELP` command.

Gotcha: `parser.py` defines `_parse_list` twice. The later definition is the one that runs.

**Adding or changing a command is only done when** you have updated parser, executor, `help_data.py` and `shape_studio_primer.md` (the user-facing manual; `shape_studio_primer.pdf` is generated from it and git-ignored).

**State**: `CommandExecutor` owns two `Canvas` objects (WIP = scratch, MAIN = final) and a separate shape registry dict for each (`wip_shapes`/`main_shapes`, reached via `get_active_shapes()`), plus a global `stash`. MAIN is split into layers (`src/core/layers.py`, `executor.main_layers`): `main_shapes` is a property returning the active layer's dict, and the MAIN canvas draws every layer through its `layer_provider`. Every handler runs through `_run_handler`, which resolves `layer:name` arguments and refuses changes to a locked layer. The registries and the `Canvas` shape lists are kept in step with `_sync_active_canvas()`. `_exec_depth`/`_typed_by_user()` tell commands the user typed apart from ones run by RUN/BATCH/templates/REPLAY. Some behaviour, such as viewport resets, applies only to typed commands.

**Shapes** (`src/core/shape.py`): `Line`, `Polygon`, `ShapeGroup` (nested groups). Each shape keeps a command history (`add_history`). `src/core/canvas.py` renders with PIL: grid, viewport, ticks, markers, z-order.

**Procedural generation**: `src/core/procedural.py` (`ProceduralGenerators`, the `PROC` command) holds methods such as `dynamic_polygon` with presets and weighted "ops". Geometry operations live in their own modules: `crook.py`, `rigid.py`, `hollow.py` (polygons with holes), `shape_studies.py`. `src/composition/` holds the `COMPOSE` system: constraint solver, spatial relations, deform, and a `command_loop` spec runner.

**Templates and BATCH**: `src/core/templates.py`. Executable scripts in `scripts/*.json` define `executables` (randomization specs: ranges, normal distributions, weighted lists) that call templates from libraries in `templates/*.json`. Templates support parameter substitution, conditionals (`if`), `ops_add`, and passthrough params. `BATCH` runs an executable N times into `output/<dir>/` and appends one record per run to `runs.jsonl` (`src/core/run_log.py`). `tools/runlog.py` reads those records, and `REGEN` uses them to rebuild un-STOREd shapes. `scripts/`, `templates/`, `interface/`, `shapes/`, `projects/` and `output/` are git-ignored user data.

**UI**: `src/ui/interface.py` (`ShapeStudioUI`: command log, canvas, history recall). `manipulator.py` + `manip_geometry.py` handle mouse/keyboard selection, move/scale/rotate/deform handles and groups. Gestures are turned into commands that go through `executor.execute()`. `undo.py` holds the undo/redo stack. `ui/animation_preview.py` (top level, outside `src/`) backs `ANIMATE`.

**Config**: `src/config.py` exposes a global `config` loaded from `config.json` (`config.load()` must run before the executor is built). It is accessed with dot notation (`config.canvas.width`) and is immutable.

## Conventions

- Work lands directly on `main` (solo project).
- Many root-level `*.md` files (DEBUG_GUIDE, PHASE2_USAGE_GUIDE, etc.) are historical design notes and may be stale. `shape_studio_primer.md` and `help_data.py` are the current command references.
