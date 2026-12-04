import unittest
from types import SimpleNamespace

from memory_query_agent import ASSESS_EVIDENCE, MemoryQueryAgent
from memory_query_contract import assessment_tool, validate_assessment


class ContractTests(unittest.TestCase):
    def test_tool_restricts_candidate_ids(self):
        tool = assessment_tool(ASSESS_EVIDENCE, ["memory:a", "memory:b"])
        decisions = tool["function"]["parameters"]["properties"]["decisions"]
        self.assertEqual(decisions["minItems"], 2)
        self.assertEqual(decisions["maxItems"], 2)
        self.assertEqual(
            decisions["items"]["properties"]["candidate_id"]["enum"],
            ["memory:a", "memory:b"],
        )

    def test_rejects_unknown_candidate(self):
        error = validate_assessment(
            {"decisions": [{"candidate_id": "1", "verdict": "sufficient"}], "answer": "x"},
            ["memory:a"],
        )
        self.assertIn("unknown candidate_id", error)

    def test_rejects_empty_answer_for_sufficient(self):
        error = validate_assessment(
            {
                "decisions": [{"candidate_id": "memory:a", "verdict": "sufficient"}],
                "answer": "",
            },
            ["memory:a"],
        )
        self.assertIn("non-empty answer", error)

    def test_rejects_missing_or_duplicate_decisions(self):
        error = validate_assessment(
            {
                "decisions": [
                    {"candidate_id": "memory:a", "verdict": "no"},
                    {"candidate_id": "memory:a", "verdict": "no"},
                ],
                "answer": "",
            },
            ["memory:a", "memory:b"],
        )
        self.assertIn("exactly once", error)


class RetryTests(unittest.TestCase):
    def test_assess_retries_malformed_model_output(self):
        client = _FakeClient(
            [
                {"decisions": [{"candidate_id": "1", "verdict": "sufficient"}], "answer": ""},
                {
                    "decisions": [{"candidate_id": "memory:a", "verdict": "sufficient"}],
                    "answer": "grounded answer",
                },
            ]
        )
        agent = MemoryQueryAgent(client)
        trace = []
        assessment, calls = agent._assess(
            [],
            "memory",
            [{"candidate_id": "memory:a", "evidence": "x"}],
            0,
            trace,
        )

        self.assertEqual(calls, 2)
        self.assertEqual(assessment["answer"], "grounded answer")
        self.assertFalse(trace[0]["contract_valid"])
        self.assertIn("unknown candidate_id", trace[0]["contract_error"])
        self.assertNotIn("contract_valid", trace[1])
        self.assertEqual(client.tool_results[0]["accepted"], False)
        self.assertEqual(client.tool_results[1]["accepted"], True)


class _FakeClient:
    def __init__(self, assessments):
        self.assessments = iter(assessments)
        self.tool_results = []

    def chat_with_tools(self, messages, tools):
        del messages, tools
        assessment = next(self.assessments)
        call = SimpleNamespace(id="call", name="assess_evidence", arguments=assessment)
        return SimpleNamespace(tool_calls=[call])

    def format_assistant_tool_calls(self, calls):
        del calls
        return {"role": "assistant", "content": None}

    def format_tool_result(self, call_id, result, name=None):
        del call_id, name
        import json

        payload = json.loads(result)
        self.tool_results.append(payload)
        return {"role": "tool", "content": result}


if __name__ == "__main__":
    unittest.main()
