import json

from context_agent import ContextAgent
from context_gate import (
    CONTEXT_RETRIEVAL,
    INITIAL_CONTEXT_RETRIEVAL,
    combined_context,
    context_payload,
    context_stats,
)
from formal_context import FORMAL_CONTEXT_PROMPT
from required_tool_client import RequiredToolBridgeClient


SUBMIT_ANSWER = {
    "type": "function",
    "function": {
        "name": "submit_answer",
        "description": "Submit the final solution to the current formal-reasoning problem.",
        "parameters": {
            "type": "object",
            "properties": {
                "answer": {
                    "type": "string",
                    "description": "The complete final answer needed for benchmark verification.",
                }
            },
            "required": ["answer"],
            "additionalProperties": False,
        },
    },
}


TASK_SYSTEM_PROMPT = """
You are the Task Agent for exactly one formal-reasoning problem in a sequential paper.

The Context Agent owns historical retrieval. You do not search memory or plan memory queries.
At the start, context_retrieval is your only tool and MUST be called immediately with no arguments.
After the first context package returns, solve only the current problem using:
- the current problem and supplied background,
- grounded historical context returned by the Context Agent,
- your own mathematical reasoning.

If solving exposes a genuinely new missing historical dependency, call context_retrieval again with a short reason describing only the missing information. Do not provide search terms.

Do not defer the actual mathematical reasoning to the Context Agent. When ready, call submit_answer.
Never finish with free-form assistant text; submit_answer is the terminal answer.
"""


class FormalReasoningAgent:
    def __init__(
        self,
        model_name="z-ai/glm-5.3-flash",
        context_model=None,
        query_model=None,
        max_steps=8,
        query_candidate_limit=6,
    ):
        context_model = context_model or model_name
        query_model = query_model or context_model
        self.client = RequiredToolBridgeClient(model_name=model_name, max_completion_tokens=8192)
        self.context_client = RequiredToolBridgeClient(
            model_name=context_model,
            max_completion_tokens=4096,
            reasoning_effort=None,
        )
        self.query_client = RequiredToolBridgeClient(
            model_name=query_model,
            max_completion_tokens=4096,
            reasoning_effort=None,
        )
        self.context_agent = ContextAgent(
            self.context_client,
            self.query_client,
            max_queries=0,
            query_candidate_limit=query_candidate_limit,
            system_prompt=FORMAL_CONTEXT_PROMPT,
        )
        self.max_steps = max_steps

    def run_problem(self, question, background, label, session_id, adapter):
        self._bind(adapter)
        task = render_task(question, background)
        adapter.append_message(session_id, "user", task)
        messages = [
            {"role": "system", "content": TASK_SYSTEM_PROMPT},
            {"role": "user", "content": task},
        ]
        rounds = []
        steps = []

        response = self.client.chat_with_tools(messages, [INITIAL_CONTEXT_RETRIEVAL])
        calls = response.tool_calls
        print(f"[{label}] task gate: {', '.join(call.name for call in calls)}", flush=True)
        steps.append(_step(response, calls))
        messages.append(self.client.format_assistant_tool_calls(calls))
        initial = next((call for call in calls if call.name == "context_retrieval"), None)
        if initial is None:
            raise RuntimeError("Task Agent did not call mandatory context_retrieval")

        context = self.context_agent.run(task, label, adapter, session_id)
        rounds.append(context)
        print(
            f"[{label}] context: {len(context['queries'])} queries, "
            f"{sum(item.get('retrieval_calls', 0) for item in context['queries'])} retrieval calls",
            flush=True,
        )
        for call in calls:
            payload = context_payload(context) if call.id == initial.id else {
                "error": "Initial context retrieval already completed."
            }
            result = _json(payload)
            steps[-1]["tool_results"].append({"name": call.name, "result": result})
            messages.append(self.client.format_tool_result(call.id, result, name=call.name))

        tools = [SUBMIT_ANSWER, CONTEXT_RETRIEVAL]
        for _ in range(1, self.max_steps):
            response = self.client.chat_with_tools(messages, tools)
            calls = response.tool_calls
            print(f"[{label}] task: {', '.join(call.name for call in calls)}", flush=True)
            current = _step(response, calls)
            steps.append(current)
            messages.append(self.client.format_assistant_tool_calls(calls))

            if len(calls) == 1 and calls[0].name == "submit_answer":
                answer = str(calls[0].arguments.get("answer", "")).strip()
                if not answer:
                    result = _json({"error": "answer must not be empty"})
                    current["tool_results"].append({"name": "submit_answer", "result": result})
                    messages.append(self.client.format_tool_result(calls[0].id, result, name="submit_answer"))
                    continue
                accepted = _json({"accepted": True})
                current["tool_results"].append({"name": "submit_answer", "result": accepted})
                adapter.append_message(session_id, "assistant", answer)
                return {
                    "answer": answer,
                    "context_search": context_stats(rounds),
                    "steps": steps,
                }

            for call in calls:
                if call.name == "context_retrieval":
                    reason = str(call.arguments.get("reason", "")).strip()
                    if not reason:
                        payload = {"error": "Supplemental context_retrieval requires a reason."}
                    else:
                        context = self.context_agent.run(
                            task,
                            label,
                            adapter,
                            session_id,
                            focus=reason,
                            prior_context=combined_context(rounds),
                        )
                        rounds.append(context)
                        print(
                            f"[{label}] supplemental context: {len(context['queries'])} queries, "
                            f"{sum(item.get('retrieval_calls', 0) for item in context['queries'])} retrieval calls",
                            flush=True,
                        )
                        payload = context_payload(context)
                elif call.name == "submit_answer":
                    payload = {
                        "error": "submit_answer cannot be finalized in the same round as another tool call."
                    }
                else:
                    payload = {"error": f"Unknown tool: {call.name}"}
                result = _json(payload)
                current["tool_results"].append({"name": call.name, "result": result})
                messages.append(self.client.format_tool_result(call.id, result, name=call.name))

        raise RuntimeError(f"Task Agent reached max steps ({self.max_steps}) without submit_answer")

    def _bind(self, adapter):
        self.client.bind(adapter)
        self.context_client.bind(adapter)
        self.query_client.bind(adapter)

    def usage(self):
        stats = [
            self.client.get_usage_stats(),
            self.context_client.get_usage_stats(),
            self.query_client.get_usage_stats(),
        ]
        return {
            "total_input_tokens": sum(item["total_input_tokens"] for item in stats),
            "total_output_tokens": sum(item["total_output_tokens"] for item in stats),
            "total_cost": sum(item["total_cost"] for item in stats),
            "task_agent": stats[0],
            "context_agent": stats[1],
            "query_agent": stats[2],
        }


def render_task(question, background):
    background = (background or "").strip()
    return (
        "### BACKGROUND\n"
        + (background if background else "No background is supplied for this problem.")
        + "\n\n### PROBLEM\n"
        + str(question).strip()
    )


def _step(response, calls):
    return {
        "content": response.content,
        "tool_calls": [
            {"id": call.id, "name": call.name, "arguments": call.arguments}
            for call in calls
        ],
        "tool_results": [],
    }


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
