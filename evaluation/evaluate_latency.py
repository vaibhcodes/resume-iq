"""Latency measurement helper supporting repeated runs."""
import time
from typing import Callable, List, Dict, Any

from evaluation.metrics import latency_summary


def measure_call_latencies(fn: Callable[[], Any], repeats: int = 3) -> Dict[str, Any]:
    """Executes fn `repeats` times and returns median/p95/mean latency in ms."""
    samples_ms: List[float] = []
    last_result = None
    for _ in range(max(1, repeats)):
        t0 = time.perf_counter()
        last_result = fn()
        samples_ms.append((time.perf_counter() - t0) * 1000.0)
    return {
        "summary": latency_summary(samples_ms),
        "samples_ms": [round(s, 4) for s in samples_ms],
        "last_result": last_result,
    }
