"""Generate Markdown tables from checked raw requests and the pinned answer keys."""

import argparse
import hashlib
import json
import math
from collections import Counter
from itertools import combinations
from pathlib import Path

from timings import flatten, metrics, timings

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "study/raw"
MODES = {"fast": "Fast", "balanced": "Balanced", "enhanced": "Enhanced Thinking"}


def load(path):
    return json.loads(path.read_text())


def exact(wins, losses):
    """Two-sided exact McNemar p-value, conditional on discordant pairs."""
    n = wins + losses
    return min(1, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def answer(record, size):
    if record["status"] != 200:
        assert 400 <= record["status"] < 600 and "error" in record
        return None
    probs = record["probabilities"]
    assert len(probs) == size and math.isclose(sum(probs), 1)
    assert all(0 <= p <= 1 for p in probs)
    index = record["index"]
    assert 0 <= index < size and probs[index] == max(probs)
    escalate = record["mode"] == "enhanced" and max(probs) < 0.90
    if record.get("escalationError") is not None:
        assert escalate and record["second"] is None
        return None
    assert (record["second"] is not None) == escalate
    if escalate:
        index = record["second"]
        assert 0 <= index < size
    return index


def keys():
    original = load(RAW / "decision-results.json")
    questions, outcomes = ROOT / "inputs/hard.jsonl", ROOT / "inputs/jev.json"
    for path, key in [(questions, "dataset"), (outcomes, "jev")]:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == original[key]["sha256"]
    tasks = [json.loads(line) for line in questions.read_text().splitlines()]
    published = load(outcomes)
    reference = published["systems"]["jev-1.13.0"]["public_tasks"]
    ids = {t["id"] for t in published["tasks"] if t["public"] and t["tier"] == "hard"}
    assert ids == {t["id"] for t in tasks}
    assert len(ids) == len(tasks) == len(original["items"]) == 111
    for task, row in zip(tasks, original["items"], strict=True):
        assert task["id"] == row["id"]
        labels = list(map(str, task["labels"]))
        assert len(set(labels)) == len(labels)
        assert labels.index(str(task["expected"])) == row["expected_index"]
        outcome = reference[row["id"]][0]
        assert outcome in ("c", "w") and row["jev_correct"] == (outcome == "c")
        row["size"] = len(labels)
    return original["items"]


def decisions(path, archived):
    rows, records = keys(), load(path)
    assert len(records) == 3 * len(rows)
    print("## Public JevBench-Hard\n")
    print(
        f"Jev 1.13.0 had {sum(r['jev_correct'] for r in rows)}/{len(rows)} correct. "
        "HTTP and escalation failures count as incorrect.\n"
    )
    print("| Mode | Correct | Accuracy | Errors | Wins vs Jev | Losses | Exact p | Adjusted p |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    changes = Counter()
    for mode, name in MODES.items():
        subset = [r for r in records if r["mode"] == mode]
        assert [r["i"] for r in subset] == list(range(len(rows)))
        wins = losses = correct = failed = 0
        for row, record in zip(rows, subset, strict=True):
            result = answer(record, row["size"])
            assert record["ms"] >= 0
            if archived and mode != "fast":
                old = row[mode]
                assert result == old["final_index" if mode == "enhanced" else "index"]
                if result is None:
                    assert record["status"] == old["http_status"]
                    assert record["error"]["error"]["kind"] == old["error"]
            ok = result == row["expected_index"]
            correct += ok
            failed += result is None
            wins += ok and not row["jev_correct"]
            losses += not ok and row["jev_correct"]
            if mode == "enhanced":
                if result is None:
                    changes["failed"] += 1
                elif record["second"] is None:
                    changes["direct correct" if ok else "direct wrong"] += 1
                elif record["index"] == row["expected_index"]:
                    changes["kept correct" if ok else "regressed"] += 1
                else:
                    changes["fixed" if ok else "kept wrong"] += 1
        p = exact(wins, losses)
        print(
            f"| {name} | {correct}/{len(rows)} | {correct / len(rows):.1%} | {failed} | "
            f"{wins} | {losses} | {p:.5g} | {min(1, len(MODES) * p):.5g} |"
        )
    print(
        "\nEnhanced Thinking outcomes include "
        + ", ".join(f"{n} {label}" for label, n in sorted(changes.items()))
        + ".\n"
    )


def serving(protocol):
    suffix = "results" if protocol == "original" else "repeat"
    names = ["mist", "vllm", "vllm-mtp"]
    if protocol == "original":
        names.append("basalt")
    runs = {n: timings(load(RAW / f"{n}-{suffix}.json"), n, protocol) for n in names}
    mist = runs["mist"]
    for run in runs.values():
        assert flatten(run, "input") == flatten(mist, "input")
    print(f"## Streaming completions · {protocol}\n")
    print(
        f"{len(flatten(mist, 'input')):,} timed requests per configuration. "
        "Rates are median output tokens/s. Changes compare Mist with the faster "
        "vLLM median at each load. Ranges cover paired trials against that same configuration.\n"
    )
    print("| Clients | " + " | ".join(names) + " | Change | Paired range |")
    print("| ---: |" + " ---: |" * (len(names) + 2))
    for n, trials in mist.items():
        rates = {name: metrics(group[n])[0] for name, group in runs.items()}
        best = max(("vllm", "vllm-mtp"), key=rates.get)
        delta = rates["mist"] / rates[best] - 1
        paired = [a["tps"] / b["tps"] - 1 for a, b in zip(trials, runs[best][n], strict=True)]
        values = " | ".join(f"{v:,.1f}" for v in rates.values())
        print(f"| {n} | {values} | {delta:+.1%} | {min(paired):+.1%} to {max(paired):+.1%} |")
    print()
    if protocol == "repeat":
        for a, b in combinations(names, 2):
            left, right = (flatten(runs[k], "textHash") for k in (a, b))
            same = sum(x == y for x, y in zip(left, right, strict=True))
            print(f"- {a} and {b} produced byte-identical text for {same}/{len(left)} requests.")
        print()
    print("| Server | Clients | Median ms | Median first text ms | p95 ms |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for name, group in runs.items():
        for n, trials in group.items():
            _, latency, first, tail = metrics(trials)
            print(f"| {name} | {n} | {latency:,.1f} | {first:,.1f} | {tail:,.1f} |")
    print()


def runtime_control():
    """Compare two native and two container starts of the identical historical build."""
    print("## Mist runtime check\n")
    print("| Start | 1 client | 8 clients | 32 clients | 64 clients | Matched texts |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    reference = None
    for name in ("1-native", "2-container", "3-container", "4-native"):
        data = load(RAW.parent / "control" / f"{name}.json")
        groups = timings(data, "mist", "quick")
        if reference is None:
            reference = groups
        assert flatten(reference, "input") == flatten(groups, "input")
        hashes = flatten(groups, "textHash")
        same = sum(a == b for a, b in zip(flatten(reference, "textHash"), hashes, strict=True))
        rates = " | ".join(f"{metrics(g)[0]:,.1f}" for g in groups.values())
        print(f"| {name} | {rates} | {same}/{len(hashes)} |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decisions", type=Path, help="Score new decisions without requiring identical answers"
    )
    args = parser.parse_args()
    if args.decisions:
        decisions(args.decisions, False)
    else:
        print("# Recomputed results\n")
        decisions(RAW / "decision-repeat.json", True)
        serving("original")
        serving("repeat")
        runtime_control()
