"""Tiny headless runtime used by the Web presentation adapter.

It intentionally models only the variable/widget operations ClientController
uses. It is not a Tk emulator and never creates a window. A single scheduler
thread owns controller calls, matching the original UI-thread rule without
requiring Tk or a display server.
"""

from __future__ import annotations

import heapq
import itertools
import threading
import time
import traceback


class WebVar:
    def __init__(self, value=None):
        self._value = value
        self._lock = threading.Lock()

    def get(self):
        with self._lock:
            return self._value

    def set(self, value):
        with self._lock:
            self._value = value

    def trace_add(self, _mode, callback):
        # Controller form traces are convenience hints, not state authorities.
        # Web forms call the same commit actions explicitly.
        return str(id(callback))


class WebWidget:
    """State-only counterpart of the small widget surface the controller uses."""

    def __init__(self, **options):
        self.options = dict(options)
        self._exists = True
        self._manager = ""

    def configure(self, **options):
        self.options.update(options)

    config = configure

    def cget(self, key):
        if key == "textvariable":
            return self.options.get(key)
        if key == "text" and self.options.get("textvariable") is not None:
            return self.options["textvariable"].get()
        return self.options.get(key, "")

    def get(self, *args):
        if self.options.get("textvariable") is not None:
            return self.options["textvariable"].get()
        return self.options.get("text", "")

    def set(self, value):
        if self.options.get("textvariable") is not None:
            self.options["textvariable"].set(value)
        else:
            self.options["text"] = value

    def winfo_exists(self):
        return self._exists

    def destroy(self):
        self._exists = False

    def pack(self, **_kwargs):
        self._manager = "pack"

    pack_configure = pack

    def grid(self, **_kwargs):
        self._manager = "grid"

    grid_configure = grid

    def grid_forget(self):
        self._manager = ""

    def pack_forget(self):
        self._manager = ""

    def winfo_manager(self):
        return self._manager

    def grid_info(self):
        return {"row": self.options.get("row", 0)}

    def bind(self, *_args, **_kwargs):
        return None

    def tag_config(self, *_args, **_kwargs):
        return None

    tag_configure = tag_config

    def see(self, *_args):
        return None

    def focus_set(self):
        return None

    def lift(self):
        return None

    def deiconify(self):
        return None

    def __getattr__(self, name):
        # Geometry/style calls are deliberately harmless in the headless view.
        if name.startswith(("winfo_", "after", "grid_", "pack_")):
            def ignored(*_args, **_kwargs):
                return None
            return ignored
        raise AttributeError(name)


class LogWidget(WebWidget):
    def __init__(self):
        super().__init__()
        self.text = ""

    def get(self, *_args):
        return self.text

    def insert(self, _index, text, *_args):
        self.text += str(text)

    def delete(self, start="1.0", end="end", *_args):
        if end == "end" or end is None:
            self.text = ""
            return
        # Controller log trimming deletes 1.0 -> N.0, i.e. the first N-1 rows.
        try:
            rows = max(0, int(str(end).split(".")[0]) - 1)
            self.text = "".join(self.text.splitlines(keepends=True)[rows:])
        except (TypeError, ValueError):
            return

    def index(self, _index="end-1c"):
        # A line count is all the controller needs for its 500-line bound.
        return f"{max(1, len(self.text.splitlines()) + 1)}.0"

    def replace(self, text):
        self.text = str(text)


class RoomTree(WebWidget):
    def __init__(self):
        super().__init__()
        self.rows = {}
        self.selected = ()

    def get_children(self):
        return list(self.rows)

    def insert(self, _parent, _where, iid, **_kwargs):
        self.rows[str(iid)] = True
        return str(iid)

    def delete(self, iid):
        self.rows.pop(str(iid), None)
        self.selected = tuple(item for item in self.selected if item != str(iid))

    def selection(self):
        return self.selected

    def selection_set(self, iid):
        self.selected = (str(iid),)


class WebRoot:
    """Single-thread scheduler with a Tk-like, thread-safe after() surface."""

    def __init__(self):
        self._condition = threading.Condition()
        self._tasks = []
        self._cancelled = set()
        self._sequence = itertools.count(1)
        self._running = True
        self._destroyed = threading.Event()
        self._clipboard = ""
        self._title = "CraftLink"
        self._close_callback = None
        self._on_destroy = None
        self._thread = threading.Thread(
            target=self._loop, name="craftlink-controller", daemon=True,
        )
        self._thread.start()

    def after(self, delay_ms, callback):
        task_id = next(self._sequence)
        run_at = time.monotonic() + max(0, int(delay_ms)) / 1000
        with self._condition:
            if not self._running:
                return str(task_id)
            heapq.heappush(self._tasks, (run_at, task_id, callback))
            self._condition.notify()
        return str(task_id)

    def after_cancel(self, task_id):
        with self._condition:
            self._cancelled.add(int(task_id))
            self._condition.notify()

    def _loop(self):
        while True:
            callback = None
            with self._condition:
                while self._running and callback is None:
                    now = time.monotonic()
                    if not self._tasks:
                        self._condition.wait()
                        continue
                    run_at, task_id, candidate = self._tasks[0]
                    if task_id in self._cancelled:
                        heapq.heappop(self._tasks)
                        self._cancelled.discard(task_id)
                        continue
                    delay = run_at - now
                    if delay > 0:
                        self._condition.wait(timeout=min(delay, 0.5))
                        continue
                    heapq.heappop(self._tasks)
                    callback = candidate
                if not self._running:
                    break
            try:
                callback()
            except Exception:  # noqa: BLE001 - scheduler must survive view errors
                traceback.print_exc()

        if self._on_destroy is not None:
            try:
                self._on_destroy()
            except Exception:
                traceback.print_exc()
        # WebService.wait_closed also waits for the separate cleanup worker.
        self._destroyed.set()

    def protocol(self, _name, callback):
        self._close_callback = callback

    def destroy(self):
        with self._condition:
            self._running = False
            self._tasks.clear()
            self._condition.notify_all()
        # The scheduler publishes _destroyed after this callback returns.
        if threading.current_thread() is not self._thread:
            self._destroyed.wait(timeout=3)

    def wait_closed(self):
        self._destroyed.wait()

    def state(self):
        return "normal" if self._running else "destroyed"

    def title(self, value=None):
        if value is not None:
            self._title = str(value)
        return self._title

    def configure(self, **_options):
        return None

    def winfo_children(self):
        return []

    def focus_get(self):
        return None

    def update_idletasks(self):
        return None

    def clipboard_clear(self):
        self._clipboard = ""

    def clipboard_append(self, text):
        self._clipboard += str(text)

    def clipboard_get(self):
        return self._clipboard

    def join(self, timeout=None):
        self._thread.join(timeout=timeout)
