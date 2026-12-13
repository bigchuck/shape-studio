"""
Undo / redo for the interactive UI.

Before a command runs, the UI takes a snapshot of the shape state (both
canvas registries (MAIN's layers), the stash and the z-order counters). If the command
changed that state, the snapshot is pushed so UNDO can restore it.
Only shapes are restored - files a command wrote (SAVE, STORE, BATCH
output) are not touched, and the active canvas stays as it is.
"""
import pickle


class UndoStack:
    def __init__(self, executor, limit=50):
        self.executor = executor
        self.limit = limit
        self.undo = []      # list of (label, snapshot bytes)
        self.redo = []

    def snapshot(self):
        """Serialized shape state, or None if it can't be pickled."""
        ex = self.executor
        state = (ex.wip_shapes, ex.main_layers, ex.stash,
                 ex.wip_canvas.next_z_coord, ex.main_canvas.next_z_coord)
        try:
            return pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception:
            return None

    def record(self, before, label):
        """Push `before` if the state has changed since it was taken."""
        if before is None:
            return
        after = self.snapshot()
        if after == before:
            return
        self.undo.append((label, before))
        if len(self.undo) > self.limit:
            self.undo.pop(0)
        self.redo.clear()

    def _restore(self, data):
        ex = self.executor
        wip, layers, stash, wip_z, main_z = pickle.loads(data)
        # Keep the dict objects themselves - other code holds references
        for target, source in ((ex.wip_shapes, wip), (ex.stash, stash)):
            target.clear()
            target.update(source)
        ex.main_layers.restore(layers)
        ex.wip_canvas.next_z_coord = wip_z
        ex.main_canvas.next_z_coord = main_z
        ex.wip_canvas.sync_shapes(ex.wip_shapes)
        ex.main_canvas.sync_shapes(ex.main_shapes)
        if ex.workwith and ex.workwith not in ex.get_active_shapes():
            ex.workwith = None

    def do_undo(self):
        """Restore the state before the last change. Returns its label."""
        if not self.undo:
            return None
        label, data = self.undo.pop()
        current = self.snapshot()
        self._restore(data)
        if current is not None:
            self.redo.append((label, current))
        return label

    def do_redo(self):
        """Re-apply the last undone change. Returns its label."""
        if not self.redo:
            return None
        label, data = self.redo.pop()
        current = self.snapshot()
        self._restore(data)
        if current is not None:
            self.undo.append((label, current))
        return label
