from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from run_batch import Batch, read_json, write_json
from summarize import lookup_tools


class BatchTests(unittest.TestCase):
    def test_counts_tools_inside_a_context_lookup_batch(self):
        self.assertEqual(
            lookup_tools({"output": {"action": "look_up", "lookups": [
                {"tool": "search_memories"}, {"tool": "graph_neighbors"}, {"tool": None}
            ]}}),
            ["search_memories", "graph_neighbors"],
        )
        self.assertEqual(lookup_tools({"output": {"action": "traverse"}}), ["traverse"])
        self.assertEqual(lookup_tools({"output": {"action": "look_up"}}), [])
        self.assertEqual(lookup_tools({"output": None}), [])

    def test_backpressure_switch_and_retry_preserve_probe_order(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            history = "beam-100k-01"
            model = "gpt-6.1-terra"
            question_model = "gpt-5.6-luna"
            owners = {}
            for owner in ("rel", "phy"):
                path = root / f"fixture.{owner}"
                path.write_bytes(owner.encode())
                owners.update({owner: str(path), f"{owner}_sha256": sha256(owner.encode()).hexdigest()})
            probes = [{"id": f"abstention-{index}", "index": index, "category": "abstention",
                       "question": f"Probe {index}?"} for index in range(3)]
            plan = root / history / "plan.json"
            write_json(plan, {"history": history, "conversation_id": 1, "context_models": [model],
                              "answer_model": question_model, "credentials": ["codex-alt", "codex"],
                              "probes": probes, **owners})
            index = root / "batch.json"
            write_json(index, {"workers": 2, "probe_count": 3, "plans": [f"{history}/plan.json"]})
            invocations = []
            checked = []
            clock = [0.0]

            def runner(args, **_):
                active = read_json(Path(args[1]))
                if args[2:] == ["--check-archive"]:
                    checked.append(active["history"])
                    return SimpleNamespace(returncode=0)
                self.assertTrue(checked)
                invocations.append((active["credentials"], [probe["id"] for probe in active["probes"]]))
                for probe in active["probes"]:
                    attempt = {"credential": active["credentials"][0], "elapsed_ms": 1000,
                               "memory_calls": [{"package": {"package_id": probe["id"], "evidence": {}},
                                                 "question": probe["question"], "elapsed_ms": 300,
                                                 "model_requests": [{"output": None}]}]}
                    answer = "Insufficient evidence."
                    error = None
                    if len(invocations) == 1 and probe["index"] in (0, 1):
                        answer = None
                        error = "provider response exceeded the 1 MiB limit"
                        attempt["memory_calls"] = []
                    attempts = [attempt]
                    if len(invocations) == 1 and probe["index"] == 0:
                        attempt["provider_status"] = 429
                        attempts.append({"credential": "codex", "provider_status": 429,
                                         "error": "provider HTTP 429", "memory_calls": []})
                    else:
                        attempt["error"] = error
                    write_json(plan.parent / "records" / model / f"{probe['id']}.json", {
                        "history": history, "context_model": model, "answer_model": question_model,
                        "probe_id": probe["id"], "question": probe["question"],
                        "llm_response": answer, "error": error, "attempts": attempts,
                    })
                return SimpleNamespace(returncode=0)

            def sleep(seconds):
                clock[0] += seconds

            with patch("run_batch.subprocess.run", runner), patch("run_batch.time.time", lambda: clock[0]), \
                    patch("run_batch.time.sleep", sleep), patch.object(Batch, "event"):
                Batch(index, root / "runner").run()
                Batch(index, root / "runner").run()

            self.assertEqual(invocations, [
                (["codex-alt", "codex"], ["abstention-0", "abstention-1", "abstention-2"]),
                (["codex"], ["abstention-0"]), (["codex"], ["abstention-1"]),
            ])
            self.assertEqual(checked, [history, history])
            self.assertEqual(clock[0], 60)
            self.assertEqual(read_json(root / "state.json")["answered"], 3)
            self.assertEqual(len(list((root / "retry-attempts").glob("*/*/*.json"))), 2)
            answers = read_json(root / "answers" / "1" / "reliquary-answers.json")["abstention"]
            self.assertEqual([answer["question"] for answer in answers], [probe["question"] for probe in probes])

    def test_missing_archive_stops_before_answering(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan_path = root / "plan.json"
            write_json(plan_path, {"history": "beam-100k-01", "credentials": ["codex"],
                                   "probes": [{"id": "probe"}]})
            index = root / "batch.json"
            write_json(index, {"workers": 1, "probe_count": 1, "plans": ["plan.json"]})
            unavailable = SimpleNamespace(returncode=1, stderr="Archive vectors are missing")
            with patch("run_batch.verify_owner_files"), patch("run_batch.subprocess.run", return_value=unavailable) as runner:
                with self.assertRaisesRegex(RuntimeError, "Archive preflight failed.*Archive vectors are missing"):
                    Batch(index, root / "runner").run()
            runner.assert_called_once_with([str(root / "runner"), str(plan_path), "--check-archive"],
                                           capture_output=True, text=True, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
