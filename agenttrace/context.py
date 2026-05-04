import threading

_local = threading.local()


def start_run(run_id: str) -> None:
    if not hasattr(_local, "run_stack"):
        _local.run_stack = []
        _local.step_counters = {}
    _local.run_stack.append(run_id)
    _local.step_counters[run_id] = 0


def end_run(run_id: str) -> None:
    if hasattr(_local, "run_stack") and run_id in _local.run_stack:
        _local.run_stack.remove(run_id)
    if hasattr(_local, "step_counters"):
        _local.step_counters.pop(run_id, None)


def get_current_run_id() -> str | None:
    if not hasattr(_local, "run_stack") or not _local.run_stack:
        return None
    return _local.run_stack[-1]


def next_step_index(run_id: str) -> int:
    if not hasattr(_local, "step_counters"):
        _local.step_counters = {}
    idx = _local.step_counters.get(run_id, 0)
    _local.step_counters[run_id] = idx + 1
    return idx
