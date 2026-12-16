"""Small positive and negative controls for the recorded study and runner."""

import json
import signal
import unittest
from itertools import pairwise, permutations
from unittest.mock import Mock, call, patch

from compare import table, validate_baseline
from engines import MTP, command, server_environment
from report import RAW, answer, exact, load
from run import ENGINES, order, stop_server, validate_vllm, wait_for_shutdown
from timings import timings


class ScoringTests(unittest.TestCase):
    def test_exact_test(self):
        self.assertEqual(exact(0, 0), 1)
        self.assertEqual(exact(0, 6), 0.03125)
        self.assertAlmostEqual(exact(29, 1), 5.774199962615967e-8, places=14)
        self.assertEqual(exact(29, 1), exact(1, 29))

    def test_strict_threshold(self):
        row = {
            "status": 200,
            "mode": "enhanced",
            "probabilities": [0.90, 0.10],
            "index": 0,
            "second": None,
        }
        self.assertEqual(answer(row, 2), 0)
        row["probabilities"] = [0.89, 0.11]
        with self.assertRaises(AssertionError):
            answer(row, 2)
        row["second"] = 1
        self.assertEqual(answer(row, 2), 1)

    def test_failed_escalation_is_not_a_direct_answer(self):
        row = {
            "status": 200,
            "mode": "enhanced",
            "probabilities": [0.8, 0.2],
            "index": 0,
            "second": None,
            "escalationError": {"kind": "invalid"},
        }
        self.assertIsNone(answer(row, 2))
        row["second"] = 1
        with self.assertRaises(AssertionError):
            answer(row, 2)

    def test_http_failure(self):
        self.assertIsNone(answer({"status": 500, "error": {}}, 2))

    def test_reject_modified_records(self):
        for key, value in (("output", 127), ("firstMs", -1), ("input", 0), ("finish", "stop")):
            with self.subTest(key=key):
                run = load(RAW / "mist-results.json")
                run["trials"][0]["requests"][0][key] = value
                with self.assertRaises(AssertionError):
                    timings(run, "mist", "original")

    def test_reject_modified_summary(self):
        run = load(RAW / "mist-repeat.json")
        run["summary"][0]["tps"] += 1
        with self.assertRaises(AssertionError):
            timings(run, "mist", "repeat")


class RunnerTests(unittest.TestCase):
    @patch("run.time.monotonic", side_effect=[0, 1, 46])
    @patch("run.time.sleep")
    @patch("run.os.killpg")
    def test_worker_outlives_launcher(self, killpg, _sleep, _clock):
        proc = Mock(pid=101)
        proc.poll.return_value = 0
        stop_server(proc)
        self.assertEqual(
            killpg.call_args_list,
            [call(101, signal.SIGTERM), call(101, 0), call(101, signal.SIGKILL)],
        )
        proc.wait.assert_called_once_with()

    @patch("run.os.killpg", side_effect=[None, ProcessLookupError()])
    def test_graceful_shutdown(self, killpg):
        proc = Mock(pid=101)
        stop_server(proc)
        self.assertEqual(killpg.call_args_list, [call(101, signal.SIGTERM), call(101, 0)])
        proc.wait.assert_called_once_with()

    @patch("run.time.sleep")
    @patch("run.idle", side_effect=[RuntimeError("busy"), RuntimeError("busy"), None])
    def test_wait_for_lingering_workers(self, idle, sleep):
        wait_for_shutdown()
        self.assertEqual(idle.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch("run.time.monotonic", side_effect=[0, 100])
    @patch("run.idle", side_effect=RuntimeError("busy"))
    def test_never_overlap_servers(self, _idle, _clock):
        with self.assertRaisesRegex(RuntimeError, "busy"):
            wait_for_shutdown()

    def test_counterbalanced_servers(self):
        blocks = [order(i) for i in range(4)]
        for position in zip(*blocks, strict=True):
            self.assertCountEqual(position, ENGINES)
        neighbors = [pair for block in blocks for pair in pairwise(block)]
        self.assertCountEqual(neighbors, permutations(ENGINES, 2))

    @patch.dict("os.environ", {"VLLM_LOGGING_LEVEL": "DEBUG", "CUDA_LAUNCH_BLOCKING": "1"})
    def test_no_inherited_tuning(self):
        for engine in ENGINES:
            env = server_environment(engine)
            self.assertNotIn("VLLM_LOGGING_LEVEL", env)
            self.assertNotIn("CUDA_LAUNCH_BLOCKING", env)
            self.assertEqual(env["LIBRARY_PATH"], "/run/opengl-driver/lib")

    def test_reject_wrong_server_settings(self):
        logs = (
            "weight_device=cpu, pinned=True disk_offload=False\n"
            "loading tokenizer with fastokens /tokenizer-compat/tokenizer.json\n"
            "speculative_config=None, tokenizer=local"
        )
        validate_vllm("vllm", logs)
        with self.assertRaisesRegex(RuntimeError, "MTP"):
            validate_vllm("vllm-mtp", logs)
        for setting in ["disk_offload=False", "pinned=True", "tokenizer.json"]:
            with self.subTest(setting=setting), self.assertRaises(RuntimeError):
                validate_vllm("vllm", logs.replace(setting, ""))

    def test_resource_parity(self):
        commands = {e: command(e, RAW, "mist") for e in ENGINES}
        for cmd in commands.values():
            self.assertEqual(cmd[0], "bench-runtime")
            self.assertIn("64", cmd)
            self.assertIn("127.0.0.1", " ".join(cmd))
            self.assertIn("18619", " ".join(cmd))
        self.assertIn(commands["mist"][-1], commands["vllm"])
        self.assertEqual(commands["vllm"], commands["vllm-mtp"][:-2])
        self.assertEqual(json.loads(commands["vllm-mtp"][-1]), MTP)
        self.assertEqual(
            json.loads(commands["vllm"][-1]), {"cpu_offload": True, "disk_offload": False}
        )
        self.assertIn("ram", commands["basalt"])


class ComparisonTests(unittest.TestCase):
    def test_baseline_requires_matching_hardware(self):
        manifest = {
            "mode": "dev",
            "initial": {"gpu": "name, uuid, driver, power, temperature\n5090, board, 620, 540, 40"},
            "client_sha256": "same",
            "launcher_sha256": "same",
            "runner_sha256": "same",
            "kernel": "same",
            "node": "same",
            "cuda": "same",
            "rust": "same",
            "nix_sha256": "same",
            "shell_sha256": "same",
        }
        changed = dict(manifest)
        changed["initial"] = {"gpu": manifest["initial"]["gpu"].replace("board", "other")}
        with self.assertRaisesRegex(AssertionError, "GPU"):
            validate_baseline(manifest, changed)

    def test_start_medians(self):
        groups = timings(load(RAW / "mist-results.json"), "mist", "original")
        rows = table({"mist": [groups, groups]}, "mist")
        self.assertIn("4839.1, 4839.1", rows[-1])
