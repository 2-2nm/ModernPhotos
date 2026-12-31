import os
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

MEMORY_SHARE = 0.8
FALLBACK_MEMORY = 2 * 1024**3


def available_memory() -> int:
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (name, ctypes.c_ulonglong)
                    for name in ("total", "available", "page_total", "page_free", "virtual", "free", "extended")
                ]

            status = Status()
            status.length = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.available
            return FALLBACK_MEMORY
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return FALLBACK_MEMORY


def run_parallel(items, work, cost, should_cancel=None, workers=None):
    workers = workers or os.cpu_count() or 1
    budget = available_memory() * MEMORY_SHARE
    queue = iter(items)
    waiting = None
    running = {}
    used = 0
    cancelled = False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while True:
            while not cancelled and len(running) < workers:
                if should_cancel is not None and should_cancel():
                    cancelled = True
                    break
                if waiting is None:
                    item = next(queue, None)
                    if item is None:
                        break
                    waiting = item, cost(item)
                item, size = waiting
                if running and used + size > budget:
                    break
                waiting = None
                used += size
                running[pool.submit(work, item)] = item, size
            if not running:
                return
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                item, size = running.pop(future)
                used -= size
                yield item, future
