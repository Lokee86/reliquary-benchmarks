import copy
import json
import unittest

from run_answers import MEMORY_TOOL, RecallError, answer_question, pending_questions


def tool_call(call_id, question, **arguments):
    return {"tool_calls": [{
        "id": call_id,
        "type": "function",
        "function": {
            "name": MEMORY_TOOL,
            "arguments": json.dumps({"question": question, **arguments}),
        },
    }]}


class ScriptedModel:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.requests = []

    async def __call__(self, messages, tool, *, require_memory):
        self.requests.append((copy.deepcopy(messages), require_memory))
        return next(self.replies)


class Context:
    tool = {"type": "function", "function": {"name": MEMORY_TOOL}}

    def __init__(self, *results):
        self.results = iter(results)
        self.calls = []

    async def retrieve(self, arguments):
        self.calls.append(arguments)
        result = next(self.results)
        if isinstance(result, Exception):
            raise result
        return result


class AnswerGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_final_answer_requires_a_completed_tool_call(self):
        package = {"package_id": "result-01", "claims": [], "gaps": ["No evidence"], "evidence": {}}
        model = ScriptedModel(
            {"content": "A premature answer"},
            tool_call("failed", "What happened?"),
            {"content": "Another premature answer"},
            tool_call("succeeded", "What happened?"),
            {"content": "The history doesn't establish that."},
        )
        context = Context(RecallError("temporary failure"), package)

        answer = await answer_question("What happened?", model, context)

        self.assertEqual([required for _, required in model.requests], [True, True, True, True, False])
        last_messages = model.requests[-1][0]
        self.assertNotIn("premature answer", json.dumps(last_messages))
        self.assertEqual(json.loads(last_messages[-1]["content"]), package)
        self.assertEqual(answer["memory_calls"], [{"question": "What happened?", "package_id": "result-01"}])
        self.assertEqual(answer["llm_response"], "The history doesn't establish that.")

    async def test_model_that_skips_the_tool_cannot_produce_a_prediction(self):
        model = ScriptedModel(*([{"content": "I guessed."}] * 8))
        context = Context()

        with self.assertRaisesRegex(RuntimeError, "No successful memory_context_retrieval"):
            await answer_question("What happened?", model, context)

        self.assertEqual(context.calls, [])
        self.assertTrue(all(required for _, required in model.requests))

    async def test_tool_arguments_cannot_change_scope_or_reuse_another_probe(self):
        package = {"package_id": "this-probe", "claims": [], "gaps": [], "evidence": {}}
        model = ScriptedModel(
            tool_call("other-rel", "Question", rel="another-case"),
            tool_call("other-probe", "Question", earlier_packages=["previous-probe"]),
            tool_call("valid", "Question"),
            {"content": "Answer"},
        )
        context = Context(package)

        await answer_question("Question", model, context)

        self.assertEqual(context.calls, [{"question": "Question"}])
        self.assertTrue(model.requests[2][1])
        self.assertFalse(model.requests[3][1])

    def test_resume_rejects_answers_without_a_completed_memory_call(self):
        probes = {"abstention": [{"question": "Question"}]}
        answers = {"abstention": [{"question": "Question", "llm_response": "Guess", "answer_model": "model"}]}
        with self.assertRaisesRegex(RuntimeError, "do not match this gated run"):
            pending_questions(probes, answers, "model")


if __name__ == "__main__":
    unittest.main()
