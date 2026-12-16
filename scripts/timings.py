"""Independently verify schedules, raw records and every timing statistic."""

import math
import re
from statistics import median

if not __debug__:
    raise RuntimeError("Run without -O so validation is enabled")

QUICK = [1, 8, 32, 64]
LEVELS = [1, 2, 4, 8, 16, 32, 64]
REPEAT = [1, 2, 4, 8, 16, 32, 44, 64]


def close(a, b):
    # The client reports milliseconds and rates to three decimal places.
    assert abs(a - b) <= 0.000501, (a, b)


def timings(data, name, protocol):
    repeat = protocol == "repeat"
    levels = {"quick": QUICK, "original": LEVELS, "repeat": REPEAT}[protocol]
    assert data["engine"] == name.split("-")[0]
    assert data["model"].lower() == "qwen4-35b-a3b"
    if repeat:
        order = [
            (REPEAT[(block + pos) % 8], block + 8)
            for block in range(8)
            for pos in (0, 1, 7, 2, 6, 3, 5, 4)
        ]
    else:
        order = [(level, trial) for level in levels for trial in (1, 2, 3)]
    assert [(t["clients"], t["trial"]) for t in data["trials"]] == order
    assert [s["clients"] for s in data["summary"]] == levels
    groups = {}
    for summary in data["summary"]:
        n = summary["clients"]
        trials = [t for t in data["trials"] if t["clients"] == n]
        groups[n] = trials
        for t in trials:
            requests = t["requests"]
            assert all(45 <= r["input"] <= 55 for r in requests)
            if protocol != "original":
                assert all(re.fullmatch("[0-9a-f]{64}", r["textHash"]) for r in requests)
            assert len(requests) == 2 * n
            assert all(r["output"] == 128 and r["finish"] == "length" for r in requests)
            assert all(0 < r["firstMs"] <= r["ms"] <= t["ms"] for r in requests)
            assert all(
                a["ms"] + b["ms"] <= t["ms"] + 0.002
                for a, b in zip(requests[::2], requests[1::2], strict=True)
            )
            assert t["total"] == 256 * n
            close(t["tps"], 1000 * t["total"] / t["ms"])
            close(t["medianMs"], median(r["ms"] for r in requests))
        close(summary["tps"], median(t["tps"] for t in trials))
        for key, field in [("medianMs", "ms"), ("medianFirstMs", "firstMs")]:
            close(summary[key], median(r[field] for t in trials for r in t["requests"]))
    return groups


def flatten(groups, field):
    return [r[field] for group in groups.values() for t in group for r in t["requests"]]


def metrics(trials):
    times = sorted(r["ms"] for t in trials for r in t["requests"])
    return (
        median(t["tps"] for t in trials),
        median(times),
        median(r["firstMs"] for t in trials for r in t["requests"]),
        times[math.ceil(0.95 * len(times)) - 1],
    )
