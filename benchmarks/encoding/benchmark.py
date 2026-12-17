"""Measure encoder latency and incremental traced memory on deterministic inputs."""

from __future__ import annotations

import argparse
import gc
import json
import platform
import statistics
import time
import tracemalloc
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from importlib.metadata import version
from io import StringIO
from pathlib import Path
from typing import Any

import jsongreipr as js


@dataclass(frozen=True)
class Case:
    name: str
    value: object
    options: dict[str, Any] = field(default_factory=dict)
    allow_duplicates: bool = False


class DiscardWriter:
    """Count characters without keeping any of the serialized document."""

    def __init__(self) -> None:
        self.characters = 0

    def write(self, chunk: str, /) -> None:
        self.characters += len(chunk)


def cases() -> Iterator[Case]:
    yield Case("scalar", 42)
    yield Case("array-1000", list(range(1000)))
    yield Case("array-100000", list(range(100_000)))
    for width in (1000, 10_000, 100_000):
        value = {f"k{i:08d}": i for i in reversed(range(width))}
        for sort in (False, True):
            for allow in (False, True):
                yield Case(
                    f"dict-{width}-sort-{int(sort)}-allow-{int(allow)}",
                    value,
                    {"sort_keys": sort},
                    allow,
                )
    for depth in (20, 80):
        nested: object = 0
        for _ in range(depth):
            nested = [nested]
        yield Case(f"depth-{depth}", nested)
    for length in (1000, 100_000):
        yield Case(f"ascii-{length}", "a" * length)
        text = ("雪😀\n" * ((length + 2) // 3))[:length]
        for ascii_only in (False, True):
            yield Case(
                f"unicode-{length}-ascii-{int(ascii_only)}", text, {"ensure_ascii": ascii_only}
            )
    yield Case("pretty", [{"a": [1, 2, 3], "b": "雪"}] * 500, {"indent": 2})


def workload(case: Case, engine: str, mode: str) -> Callable[[], object]:
    library = js if engine == "jsongreipr" else json
    options = {"allow_nan": False, **case.options}
    if engine == "jsongreipr":
        options["allow_duplicate_keys"] = case.allow_duplicates

    def dump() -> int:
        sink = DiscardWriter()
        library.dump(case.value, sink, **options)
        return sink.characters

    if mode == "dump":
        return dump

    def dumps() -> str:
        return (
            js.dumps(case.value, **options)
            if engine == "jsongreipr"
            else json.dumps(case.value, **options)
        )

    return dumps


def verify(case: Case) -> int:
    """Check both output routes outside the measured region."""
    options = {"allow_nan": False, **case.options}
    expected = json.dumps(case.value, **options)
    actual_options = {**options, "allow_duplicate_keys": case.allow_duplicates}
    assert js.dumps(case.value, **actual_options) == expected
    for library, opts in ((js, actual_options), (json, options)):
        sink = StringIO()
        library.dump(case.value, sink, **opts)
        assert sink.getvalue() == expected
    return len(expected)


def measure(call: Callable[[], object], repeats: int) -> tuple[int, list[float], int]:
    """Warm up, calibrate batches, then trace a separate single invocation."""
    call()
    start = time.perf_counter()
    call()
    elapsed = time.perf_counter() - start
    count = max(1, min(10_000, int(0.03 / max(elapsed, 1e-9))))
    samples = []
    for _ in range(repeats):
        gc.collect()
        start = time.perf_counter()
        for _ in range(count):
            call()
        samples.append((time.perf_counter() - start) / count)
    gc.collect()
    tracemalloc.start()
    try:
        result = call()
        _, peak = tracemalloc.get_traced_memory()
        del result
    finally:
        tracemalloc.stop()
    return count, samples, peak


def run(repeats: int) -> dict[str, Any]:
    rows = []
    for case in cases():
        characters = verify(case)
        for mode in ("dumps", "dump"):
            # Alternate the engine order to reduce systematic timing bias.
            engines = ("jsongreipr", "json") if mode == "dumps" else ("json", "jsongreipr")
            for engine in engines:
                count, samples, peak = measure(workload(case, engine, mode), repeats)
                rows.append(
                    {
                        "case": case.name,
                        "options": case.options,
                        "allow_duplicate_keys": case.allow_duplicates
                        if engine == "jsongreipr"
                        else None,
                        "engine": engine,
                        "mode": mode,
                        "characters": characters,
                        "calls_per_sample": count,
                        "seconds_per_call": samples,
                        "median_seconds": statistics.median(samples),
                        "peak_traced_bytes": peak,
                    }
                )
        print(case.name, flush=True)
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "jsongreipr": version("jsongreipr"),
        "repeats": repeats,
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 3:
        parser.error("At least three timing samples are required")
    result = run(args.repeats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
