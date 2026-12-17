"""Flag potential encoder regressions against a same-environment benchmark."""

import argparse
import json
from pathlib import Path
from typing import Any


def rows(data: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    selected = [row for row in data["rows"] if row["engine"] == "jsongreipr"]
    indexed = {(row["case"], row["mode"]): row for row in selected}
    if not indexed or len(indexed) != len(selected):
        raise ValueError("Missing or repeated benchmark cases")
    return indexed


def compare(baseline: dict[str, Any], current: dict[str, Any]) -> list[str]:
    for name in ("python", "implementation", "platform", "machine", "processor", "repeats"):
        if baseline[name] != current[name]:
            raise ValueError(f"Benchmark environment differs: {name}")
    previous, latest = rows(baseline), rows(current)
    if previous.keys() != latest.keys():
        raise ValueError("Benchmark case sets differ")
    warnings = []
    for key, old in sorted(previous.items()):
        new = latest[key]
        for name in ("options", "allow_duplicate_keys", "characters"):
            if new[name] != old[name]:
                raise ValueError(f"Benchmark input differs: {key} {name}")
        before, after = old["median_seconds"], new["median_seconds"]
        if after > max(before * 1.25, before + 0.0001):
            warnings.append(f"{key}: latency {after / before:.2f}x")
        before, after = old["peak_traced_bytes"], new["peak_traced_bytes"]
        if after > max(before * 1.25, before + 64 * 1024):
            warnings.append(f"{key}: peak memory {after} > {before} bytes")
    return warnings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    warnings = compare(
        json.loads(args.baseline.read_text(encoding="utf-8")),
        json.loads(args.current.read_text(encoding="utf-8")),
    )
    if warnings:
        print("\n".join(warnings))
        raise SystemExit(1)
    print("No regression above the provisional thresholds")


if __name__ == "__main__":
    main()
