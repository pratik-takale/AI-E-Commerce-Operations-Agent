"""Run an agent function with a time limit."""
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Callable, TypeVar

T = TypeVar("T")


class AgentTimeout(Exception):
    pass


# A thread cannot be killed. After a timeout the worker may still finish in the background,
# so every worker uses its own database session (see orchestrator._run_step).
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="agent")


def run_with_timeout(fn: Callable[[], T], seconds: float) -> T:
    future = _executor.submit(fn)
    try:
        return future.result(timeout=seconds)
    except FutureTimeout:
        future.cancel()
        raise AgentTimeout(f"agent did not finish within {seconds} seconds")