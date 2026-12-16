"""Summarize fresh runs only after every server and workload passes validation."""

import json
from collections import defaultdict
from statistics import median

from timings import flatten, metrics, timings


def read(path):
    return json.loads(path.read_text())


def series(folder, manifest, protocol):
    results = defaultdict(list)
    inputs = None
    for i, engine in enumerate(manifest["engines"], 1):
        path = folder / f"{i}-{engine}" / (protocol + ".json")
        data = read(path)
        assert (
            data["protocol"]
            == {"repeat": "--replicate", "quick": "--quick", "original": "original"}[protocol]
        )
        groups = timings(data, engine, protocol)
        lengths = flatten(groups, "input")
        if inputs is None:
            inputs = lengths
        assert inputs == lengths, f"Prompt lengths differ in {path}"
        results[engine].append(groups)
    return results


def validate_baseline(run, previous):
    assert previous["mode"] == run["mode"] == "dev"
    for key in (
        "client_sha256",
        "launcher_sha256",
        "runner_sha256",
        "node",
        "nix_sha256",
        "shell_sha256",
        "kernel",
        "cuda",
        "rust",
    ):
        assert previous[key] == run[key], f"Different {key} in baseline"

    # First four fields are name, UUID, driver, and power limit. Skip the CSV header.
    def identity(manifest):
        return manifest["initial"]["gpu"].splitlines()[1].split(",")[:4]

    assert identity(run) == identity(previous), "Different GPU, driver or power limit"


def table(results, reference):
    """Treat fresh server starts as replications. Give each start equal weight."""
    lines = [
        f"Change is relative to {reference}. Times are in milliseconds.",
        "",
        "| Server | Clients | Tokens/s | Change | p50 | First text | p95 | Rates by start |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for n in results[reference][0]:
        base = median(metrics(group[n])[0] for group in results[reference])
        for name, starts in results.items():
            samples = [metrics(group[n]) for group in starts]
            rate, latency, first, tail = map(median, zip(*samples, strict=True))
            values = ", ".join(f"{row[0]:.1f}" for row in samples)
            lines.append(
                f"| {name} | {n} | {rate:.1f} | {rate / base - 1:+.1%} | {latency:.1f} | "
                f"{first:.1f} | {tail:.1f} | {values} |"
            )
    return lines


def compare(folder, baseline=None):
    run = read(folder / "run.json")
    protocols = ["original", "repeat"] if run["mode"] == "compare" else ["quick"]
    lines = ["# " + run["mode"] + " · " + folder.name, ""]
    for protocol in protocols:
        results = series(folder, run, protocol)
        reference = "mist"
        if baseline:
            previous = read(baseline / "run.json")
            validate_baseline(run, previous)
            reference = "baseline"
            results[reference] = series(baseline, previous, protocol)["mist"]
            old, new = results[reference][0], results["mist"][0]
            assert flatten(old, "input") == flatten(new, "input")
            pairs = zip(flatten(old, "textHash"), flatten(new, "textHash"), strict=True)
            changes = sum(a != b for a, b in pairs)
            lines.append(f"Compared with {baseline.name}, {changes} completion texts changed.\n")
        lines.extend([f"## {protocol}", "", *table(results, reference), ""])
    for path in sorted(folder.glob("*/*-conditions.json")):
        data = read(path)
        if data["before"]["swap_pages"] != data["after"]["swap_pages"]:
            lines.append(f"- Host swap activity during {path.parent.name} · {path.stem}.")
    return "\n".join(lines) + "\n"
