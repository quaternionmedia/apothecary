"""Run one engine invocation at a time in the background and keep its log.

Compiles and uploads take seconds to minutes and the GUI wants to show the
output as it arrives, so each command runs on a thread, appending lines to a
``FirmwareTask`` the API serves incrementally (``?since=N``). One task at a
time: two uploads racing for the same serial port is never what anyone
wanted, and serialising everything is simpler to reason about than a
per-port lock.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from ..stays_local import subprocess_env
from .models import FirmwareTask, TaskStatus
from .toolchains import runnable

MAX_TASKS = 50
CANCEL_GRACE_SECONDS = 5.0

# arduino-cli spawns the real flasher (avrdude, esptool, ...) as a grandchild,
# so a cancel has to reach the whole process group, not just the direct child.
_POSIX = sys.platform != "win32"


def _popen(argv, env, cwd, group: bool) -> subprocess.Popen:
    """``argv`` with stdout and stderr on one line-buffered text pipe; ``group``
    starts it in a session of its own, so a cancel can signal the whole group."""
    return subprocess.Popen(
        runnable(argv),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=subprocess_env(env),
        cwd=cwd,
        bufsize=1,
        start_new_session=group and _POSIX,
    )


def _signal_group(proc: subprocess.Popen, sig: int) -> None:
    if proc.poll() is not None:
        return
    try:
        if _POSIX:
            os.killpg(proc.pid, sig)
        elif sig == signal.SIGKILL:
            proc.kill()
        else:
            proc.terminate()
    except (ProcessLookupError, PermissionError, OSError):
        pass


def stream(
    argv: List[str],
    log: Callable[[str], None],
    env: Optional[dict] = None,
    cwd: Optional[str] = None,
) -> int:
    """Run ``argv`` to completion, feeding each output line to ``log``; return its exit code.

    The synchronous building block both the CLI (log = click.echo) and the
    background runner (log = task.lines.append) use, so the two never drift.
    """
    log("$ " + " ".join(argv))
    try:
        proc = _popen(argv, env, cwd, group=False)
    except OSError as exc:
        log(f"ERROR: {exc}")
        return 127
    assert proc.stdout is not None
    for line in proc.stdout:
        log(line.rstrip("\n"))
    return proc.wait()


class TaskBusy(RuntimeError):
    """Another firmware task is still running."""


class Cancelled(RuntimeError):
    """A staged task's work was cancelled between or during its processes."""


class Running:
    """What a staged task's work is handed (``TaskRunner.run_staged``): the task's
    log, and a way to run a process that a cancel of the task reaches."""

    def __init__(self, runner: "TaskRunner", task: FirmwareTask):
        self._runner = runner
        self.task = task

    def log(self, line: str) -> None:
        self.task.lines.append(line)

    @property
    def cancelled(self) -> bool:
        return self.task.id in self._runner._cancel_requested

    def run(
        self,
        argv: List[str],
        env: Optional[dict] = None,
        cwd: Optional[str] = None,
        hear: Optional[Callable[[str], None]] = None,
    ) -> int:
        """Run ``argv`` to completion, each line it prints into the log and handed to
        ``hear``; its exit code. A cancel signals its process group, as ``run``'s
        steps are signalled, and raises ``Cancelled`` here; one asked for before it
        starts never starts it."""
        runner = self._runner
        with runner._lock:
            if self.cancelled:
                raise Cancelled()
            self.log("$ " + " ".join(argv))
            try:
                proc = _popen(argv, env, cwd, group=True)
            except OSError as exc:
                self.log(f"ERROR: {exc}")
                return 127
            runner._procs[self.task.id] = proc
        assert proc.stdout is not None
        for line in proc.stdout:
            self.log(line.rstrip("\n"))
            if hear is not None:
                hear(line.rstrip("\n"))
        proc.wait()
        with runner._lock:
            runner._procs.pop(self.task.id, None)
        if self.cancelled:
            raise Cancelled()
        return proc.returncode


class TaskRunner:
    def __init__(self):
        self._tasks: Dict[str, FirmwareTask] = {}
        self._order: List[str] = []
        self._lock = threading.Lock()
        self._active: Optional[str] = None
        self._procs: Dict[str, subprocess.Popen] = {}
        self._threads: Dict[str, threading.Thread] = {}
        self._cancel_requested: set = set()

    # -- read side ---------------------------------------------------------------

    def get(self, task_id: str) -> Optional[FirmwareTask]:
        return self._tasks.get(task_id)

    def list(self) -> List[FirmwareTask]:
        return [self._tasks[t] for t in reversed(self._order)]

    @property
    def active(self) -> Optional[FirmwareTask]:
        return self._tasks.get(self._active) if self._active else None

    # -- write side --------------------------------------------------------------

    def run(
        self,
        kind: str,
        title: str,
        steps: List[List[str]],
        env: Optional[dict] = None,
        cwd: Optional[str] = None,
        on_done: Optional[Callable[[FirmwareTask, TaskStatus], None]] = None,
        port: Optional[str] = None,
    ) -> FirmwareTask:
        """Start ``steps`` (argv lists) in sequence; stop at the first failure.
        ``port`` is the serial port the steps write to, if any."""
        if not steps:
            raise ValueError("no steps to run")
        return self._start(
            kind, title, steps[0], port, lambda task: self._execute(task, steps, env, cwd, on_done)
        )

    def run_callable(
        self, kind: str, title: str, fn: Callable[[Callable[[str], None]], None]
    ) -> FirmwareTask:
        """Like ``run`` but for Python work (the installer) that logs via a callback."""

        def work(task: FirmwareTask) -> None:
            try:
                fn(task.lines.append)
            except Exception as exc:  # noqa: BLE001 - surfaced to the log, not swallowed
                task.lines.append(f"ERROR: {exc}")
                self._finish(task, TaskStatus.failed, 1)
            else:
                self._finish(task, TaskStatus.succeeded, 0)

        return self._start(kind, title, [], None, work)

    def run_staged(self, kind: str, title: str, fn: Callable[[Running], None]) -> FirmwareTask:
        """Like ``run_callable``, for Python work that runs processes between its own
        steps (a slice: the model's STL, the slicer, the file kept): ``fn`` is handed
        a ``Running``, whose ``run`` a cancel reaches. It fails on an exception, and
        is cancelled when a cancel lands."""

        def work(task: FirmwareTask) -> None:
            try:
                fn(Running(self, task))
            except Cancelled:
                self._finish(task, TaskStatus.cancelled, None)
            except Exception as exc:  # noqa: BLE001 - surfaced to the log, not swallowed
                task.lines.append(f"ERROR: {exc}")
                self._finish(task, TaskStatus.failed, 1)
            else:
                self._finish(task, TaskStatus.succeeded, 0)

        return self._start(kind, title, [], None, work)

    def cancel(self, task_id: str, grace: float = CANCEL_GRACE_SECONDS) -> bool:
        """Stop a running task: kill its current process, skip any remaining steps.

        Returns once the task has actually stopped (or ``grace`` seconds have
        passed after escalating to SIGKILL), so the serial port is free by the
        time the caller sees ``cancelled`` and ``active`` is ``None``. The
        worker thread is the only thing that finalises the task; this method
        just asks it to. A callable task (the installer) cannot be interrupted
        mid-flight and is marked cancelled when it returns.
        """
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.status != TaskStatus.running:
                return False
            self._cancel_requested.add(task_id)
            proc = self._procs.get(task_id)
            thread = self._threads.get(task_id)
            task.lines.append("Cancelling...")
        if proc:
            _signal_group(proc, signal.SIGTERM)
        if thread is not None and thread is not threading.current_thread():
            thread.join(grace)
            if thread.is_alive() and proc:
                _signal_group(proc, signal.SIGKILL)
                thread.join(grace)
        return True

    # -- internals ---------------------------------------------------------------

    def _start(
        self,
        kind: str,
        title: str,
        command: List[str],
        port: Optional[str],
        work: Callable[[FirmwareTask], None],
    ) -> FirmwareTask:
        """Register a task as the active one and run ``work(task)`` on its own thread."""
        with self._lock:
            if self._active and self._tasks[self._active].status == TaskStatus.running:
                raise TaskBusy(
                    f"task {self._active} ({self._tasks[self._active].title}) is still running"
                )
            task = FirmwareTask(
                id=uuid.uuid4().hex[:12],
                kind=kind,
                title=title,
                command=command,
                port=port,
                started=datetime.now(timezone.utc),
            )
            self._tasks[task.id] = task
            self._order.append(task.id)
            self._active = task.id
            self._evict()
        thread = threading.Thread(
            target=work, args=(task,), daemon=True, name=f"firmware-{task.id}"
        )
        self._threads[task.id] = thread
        thread.start()
        return task

    def _execute(self, task: FirmwareTask, steps, env, cwd, on_done) -> None:
        status, code = TaskStatus.succeeded, 0
        for argv in steps:
            task.command = argv
            task.lines.append("$ " + " ".join(argv))
            with self._lock:
                if task.id in self._cancel_requested:
                    status, code = TaskStatus.cancelled, None
                    break
                try:
                    proc = _popen(argv, env, cwd, group=True)
                except OSError as exc:
                    task.lines.append(f"ERROR: {exc}")
                    status, code = TaskStatus.failed, 127
                    break
                self._procs[task.id] = proc
            assert proc.stdout is not None
            for line in proc.stdout:
                task.lines.append(line.rstrip("\n"))
            proc.wait()
            with self._lock:
                self._procs.pop(task.id, None)
                if task.id in self._cancel_requested:
                    status, code = TaskStatus.cancelled, proc.returncode
                    break
            if proc.returncode != 0:
                task.lines.append(f"exit {proc.returncode}")
                status, code = TaskStatus.failed, proc.returncode
                break
        self._finish(task, status, code, on_done)

    def _finish(
        self, task: FirmwareTask, status: TaskStatus, code: Optional[int], on_done=None
    ) -> None:
        """Settle the outcome, run ``on_done(task, status)``, and only then flip ``task.status``.

        ``status`` is what pollers watch: anything ``on_done`` records (a
        flash record, say) must be in place before a client can see the
        task as finished and go looking for it.
        """
        with self._lock:
            # A cancel that landed after the last step's exit check still wins:
            # the caller asked for it and is waiting on us.
            if task.id in self._cancel_requested:
                self._cancel_requested.discard(task.id)
                status = TaskStatus.cancelled
            if status == TaskStatus.cancelled:
                task.lines.append("Cancelled.")
            task.returncode = code
        if on_done:
            try:
                on_done(task, status)
            except Exception as exc:  # noqa: BLE001 - a bookkeeping failure must not hide the outcome
                task.lines.append(f"ERROR after task: {exc}")
        with self._lock:
            self._threads.pop(task.id, None)
            task.status = status
            task.finished = datetime.now(timezone.utc)
            if self._active == task.id:
                self._active = None

    def _evict(self) -> None:
        # The active task is the newest, so it is never the one dropped.
        while len(self._order) > MAX_TASKS:
            self._tasks.pop(self._order.pop(0), None)


_RUNNER: Optional[TaskRunner] = None


def get_task_runner() -> TaskRunner:
    global _RUNNER
    if _RUNNER is None:
        _RUNNER = TaskRunner()
    return _RUNNER
