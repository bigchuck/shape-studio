#!/usr/bin/env python3
"""
BATCH ... ON <shape> tests: every image starts from a copy of one base
shape, the target canvas is put back afterwards, the base comes from the
canvas or the store, the run log records it and REGEN reproduces images.

Uses a throwaway script/library in a temp folder; output goes to
output/_test_batch_on and store files to shapes/_test_batch_on, both
removed at the end.

Run:  venv\\Scripts\\python test_batch_on.py
"""
import json
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config
config.load()

from src.core.canvas import Canvas
from src.commands.executor import CommandExecutor
from src.core import run_log

OUT = '_test_batch_on'

LIBRARY = {
    "templates": {
        "rehollow": {
            "required_params": ["name"],
            "optional_params": {"unhollow": "yes", "hmax": 2},
            "commands": [
                {"if": "${unhollow}", "then": ["UNHOLLOW ${name}"]},
                "HOLLOW ${name} HOLLOWS=1,${hmax} BREAKOUT=1"
            ]
        },
        "recolor": {
            "required_params": ["name"],
            "commands": ["COLOR ${name} ${color}", "ROTATE ${name} ${turn}"]
        }
    }
}

SCRIPT = {
    "template_libraries": ["lib.json"],
    "executables": {
        "rehollow": {
            "randomization": {"hmax": [1, 3]},
            "commands": [{"template": "rehollow", "params": {"name": "${on}"}}]
        },
        "restyle": {
            "randomization": {"color": ["red", "blue", "green"], "turn": [0, 90]},
            "commands": [{"template": "recolor", "params": {"name": "${on}"}}]
        },
        "derive": {
            "source_shape": "whatever",
            "commands": [{"template": "recolor", "params": {"name": "${on}"}}]
        }
    }
}


def setup():
    tmp = Path(tempfile.mkdtemp())
    (tmp / 'lib.json').write_text(json.dumps(LIBRARY))
    (tmp / 'on.json').write_text(json.dumps(SCRIPT))
    (tmp / 'plain.txt').write_text("LINE l 0,0 10,10\n")
    ex = CommandExecutor(Canvas(), Canvas())
    ex.scripts_dir = tmp
    return ex, tmp


def make_base(ex, name='b', seed=11):
    random.seed(seed)
    ex.execute(f"PROC dynamic_polygon {name} VERTICES=8 BOUNDS=150,150,620,620")
    ex.execute(f"HOLLOW {name} HOLLOWS=2 BREAKOUT=1")
    return ex.get_active_shapes()[name]


def out_dir():
    return Path(config.paths.output) / OUT


def snapshot(shape):
    return json.dumps(shape.attrs['geometry'], default=list, sort_keys=True)


def last_run():
    return run_log.read_runs(out_dir() / run_log.LOG_NAME)[-1]


def test_rehollow_on_canvas_shape():
    ex, tmp = setup()
    base = make_base(ex)
    ex.execute("LINE keep 10,10 60,60")
    before = snapshot(base)
    hollow_before = json.dumps(base.attrs['hollow'], default=list, sort_keys=True)

    # Target is the canvas the base lives on: it must be put back
    result = ex.execute(f"BATCH 4 on.json rehollow {OUT}/r WIP ON b")
    assert 'BATCH completed: 4/4' in result, result
    assert "from 'b', WIP canvas" in result, result

    shapes = ex.get_active_shapes()
    assert set(shapes) == {'b', 'keep'}, set(shapes)
    assert shapes['b'] is base and snapshot(base) == before
    assert json.dumps(base.attrs['hollow'], default=list, sort_keys=True) == hollow_before
    assert ex.template_executor.context_params == {}

    pngs = sorted(out_dir().glob('r_*.png'))
    assert len(pngs) == 4, pngs
    assert len({p.read_bytes() for p in pngs}) == 4, "images should differ"

    run = last_run()
    assert run['on']['name'] == 'b' and run['on']['from'] == 'WIP canvas'
    assert all('error' not in img for img in run['images'])
    # Every image started from the base: UNHOLLOW ran on it each time
    for img in run['images']:
        cmds = [c for step in img['steps'] for c in step['commands']]
        assert cmds[0] == 'UNHOLLOW b', cmds

    # REGEN rebuilds each image exactly from the log
    for p in pngs:
        msg = ex.execute(f"REGEN {OUT}/{p.stem} AS regen_{p.stem}")
        assert 'Exact match' in msg, msg
    print("rehollow on canvas shape ok")


def test_on_store_shape_other_canvas():
    ex, tmp = setup()
    base = make_base(ex, 'sb', seed=12)
    store = ex.project_store_dir / OUT
    store.mkdir(parents=True, exist_ok=True)
    (store / 'stored.json').write_text(json.dumps(ex._serialize_for_store(base), default=list))
    ex.execute("DELETE sb")

    result = ex.execute(f"BATCH 3 on.json restyle {OUT}/s MAIN ON {OUT}/stored")
    assert 'BATCH completed: 3/3' in result, result
    assert ex.active_canvas_name == 'WIP'
    assert not ex.main_shapes, "MAIN should be back to empty"
    run = last_run()
    assert run['on']['name'] == 'stored'
    assert run['on']['from'] == f"project store: {OUT}/stored"
    for img in run['images']:
        cmds = [c for step in img['steps'] for c in step['commands']]
        assert cmds[0].startswith('COLOR stored '), cmds
    print("ON store shape, other canvas ok")


def test_group_base():
    ex, tmp = setup()
    ex.execute("POLY p1 100,100 300,100 200,300")
    ex.execute("POLY p2 250,250 450,250 350,450")
    ex.execute("GROUP g p1 p2")
    result = ex.execute(f"BATCH 2 on.json restyle {OUT}/g WIP ON g")
    assert 'BATCH completed: 2/2' in result, result
    assert {'p1', 'p2', 'g'} <= set(ex.get_active_shapes())
    print("group base ok")


def test_errors():
    ex, tmp = setup()
    make_base(ex)
    for cmd, expect in [
        (f"BATCH 1 on.json rehollow {OUT}/e ON nope", "not on the WIP canvas"),
        (f"BATCH 1 plain.txt {OUT}/e ON b", "templated (JSON) script"),
        (f"BATCH 1 on.json derive {OUT}/e ON b", "source_shape"),
        (f"BATCH 1 on.json rehollow {OUT}/e ON", "needs a shape name"),
    ]:
        try:
            ex.execute(cmd)
            raise AssertionError(f"expected an error from: {cmd}")
        except ValueError as e:
            assert expect in str(e), (cmd, str(e))
    # Failed images don't break the restore
    ex2, _ = setup()
    ex2.execute("POLY tri 100,100 300,100 200,300")      # not hollowed: UNHOLLOW fails
    result = ex2.execute(f"BATCH 2 on.json rehollow {OUT}/f WIP ON tri")
    assert '0/2' in result and 'has not been hollowed' in result, result
    assert set(ex2.get_active_shapes()) == {'tri'}
    print("errors ok")


if __name__ == '__main__':
    try:
        test_rehollow_on_canvas_shape()
        test_on_store_shape_other_canvas()
        test_group_base()
        test_errors()
        print("ALL PASSED")
    finally:
        shutil.rmtree(out_dir(), ignore_errors=True)
        shutil.rmtree(Path(config.paths.shapes) / OUT, ignore_errors=True)
