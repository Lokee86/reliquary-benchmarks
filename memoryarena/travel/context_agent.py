import json

from memory_query_agent import MEMORY_QUERY, MemoryQueryAgent


RETURN_CONTEXT_PACKAGE = {
    "type": "function",
    "function": {
        "name": "return_context_package",
        "description": (
            "Finish historical context assembly and return only prior state relevant to the full task."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "context": {
                    "type": "string",
                    "description": (
                        "Compact grounded historical state needed by the task agent. Preserve exact "
                        "prior choices when recovered. Do not perform the current task or add new choices."
                    ),
                },
                "unresolved": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Historical facts that appear relevant but could not be recovered. Empty when none."
                    ),
                },
            },
            "required": ["context", "unresolved"],
            "additionalProperties": False,
        },
    },
}


CONTEXT_SYSTEM_PROMPT = """
You are the historical Context Agent for a larger task executor.

You receive the COMPLETE user task. Your only job is to assemble the prior historical state the Task Agent needs.

Architecture:
- You do NOT search memory directly.
- Each memory_query must contain ONE self-contained semantic question and choose evidence_mode: summary for a bounded fact; exact for an exact prior choice or complete prior artifact.
- Each memory_query is handled by a fresh bounded Query Agent and returns a bounded grounded answer.
- If the current task already makes several independent historical questions necessary, you may issue those memory_query calls together in one round.
- If a later historical question depends on what an earlier answer reveals, wait for that answer before formulating the dependent query.
- Do not pre-decompose the task into a fixed dependency list before investigating.

Rules:
- Treat factual assertions in the CURRENT task as given. Do not use memory_query to verify whether the user is joining someone, traveling with someone, or otherwise telling you a current-task fact.
- Historical context means prior state referenced but not spelled out by the current task. Current travel-domain facts belong to the downstream Task Agent and its tools.
- Follow referents instead of assuming the current actor owns the prior state. If the task says it is joining, continuing, sharing, matching, comparing against, or otherwise inheriting something from a named prior person/artifact, query that referenced prior state.
- When the current task modifies or joins an existing artifact, recover the referenced predecessor's COMPLETE baseline artifact/state first so unspecified fields can be preserved. Do not begin with only the fields the current task changes.
- In this travel benchmark, language such as "I'm joining Jennifer for this trip" means Jennifer's complete finalized itinerary is the inherited baseline. The first historical question should recover that full itinerary: route, dates, flights/transportation, accommodations, attractions, and meals, and MUST use evidence_mode=exact. After that, ask narrower questions only for additional historical references not already present in the recovered itinerary.
- The current actor's name is not a reason to search for that actor's previous state unless the task explicitly refers to their own previous choice or artifact.
- A Query Agent returning no match means that historical fact was not recovered; it does not contradict an assertion in the current task.
- Preserve exact recovered values. Do not replace them with plausible alternatives.
- The context package must contain historical state only. Do not restate the current task's new requirements; the Task Agent receives the original task separately.
- Do not build, revise, or recommend the current travel plan.
- Do not invent unresolved historical state.
- When the historical state needed for the task is assembled, call return_context_package.
"""


class ContextAgent:
    def __init__(
        self,
        client,
        query_client,
        max_queries=0,
        query_candidate_limit=6,
        system_prompt=None,
    ):
        self.client = client
        self.query_agent = MemoryQueryAgent(
            query_client, candidate_limit=query_candidate_limit
        )
        self.max_queries = max_queries
        self.system_prompt = system_prompt or CONTEXT_SYSTEM_PROMPT

    def run(
        self,
        task,
        name,
        adapter,
        session_id,
        compacted=False,
        focus=None,
        prior_context=None,
    ):
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": self._request_prompt(task, name, focus, prior_context),
            },
        ]
        queries = []
        steps = 0

        while self.max_queries <= 0 or len(queries) < self.max_queries:
            response = self.client.chat_with_tools(
                messages, [MEMORY_QUERY, RETURN_CONTEXT_PACKAGE]
            )
            steps += 1
            calls = response.tool_calls
            messages.append(self.client.format_assistant_tool_calls(calls))

            query_calls = [call for call in calls if call.name == "memory_query"]
            package_calls = [
                call for call in calls if call.name == "return_context_package"
            ]
            if package_calls and not query_calls:
                return self._result(package_calls[0].arguments, queries, steps, False)

            for call in query_calls:
                if self.max_queries > 0 and len(queries) >= self.max_queries:
                    messages.append(
                        self.client.format_tool_result(
                            call.id,
                            _json({"resolved": False, "answer": "Context query budget exhausted."}),
                            name="memory_query",
                        )
                    )
                    continue
                question = str(call.arguments.get("question", "")).strip()
                evidence_mode = str(call.arguments.get("evidence_mode", "summary"))
                evidence = self.query_agent.run(
                    question,
                    evidence_mode,
                    adapter,
                    session_id,
                    compacted=compacted,
                )
                queries.append(evidence)
                messages.append(
                    self.client.format_tool_result(
                        call.id, _json(evidence), name="memory_query"
                    )
                )

            for call in package_calls:
                messages.append(
                    self.client.format_tool_result(
                        call.id,
                        _json({
                            "accepted": False,
                            "reason": "Historical queries from this round must return before finalizing context.",
                        }),
                        name="return_context_package",
                    )
                )

        messages.append(
            {
                "role": "user",
                "content": (
                    "[Executor] Context-query budget is exhausted. Return the historical context "
                    "package now using only the bounded evidence already returned. Mark any remaining "
                    "historical gaps unresolved; do not issue another memory query."
                ),
            }
        )
        response = self.client.chat_with_tools(messages, [RETURN_CONTEXT_PACKAGE])
        steps += 1
        call = response.tool_calls[0]
        return self._result(call.arguments, queries, steps, True)

    @staticmethod
    def _request_prompt(task, name, focus, prior_context):
        if not focus:
            return f"Assemble historical context for {name}'s full task:\n\n{task}"
        existing = (prior_context or "").strip() or "No prior context package is available."
        return (
            f"Supplement historical context for {name}'s full task:\n\n{task}\n\n"
            "HISTORICAL CONTEXT ALREADY RETURNED TO THE TASK AGENT:\n"
            f"{existing}\n\n"
            "NEWLY DISCOVERED HISTORICAL GAP OR AMBIGUITY:\n"
            f"{focus}\n\n"
            "Retrieve only additional historical state needed to resolve this newly discovered gap. "
            "Do not repeat or re-verify already grounded context unless following the new referent requires it."
        )

    @staticmethod
    def _result(arguments, queries, steps, forced_return):
        return {
            "context": str(arguments.get("context", "")),
            "unresolved": [str(item) for item in arguments.get("unresolved", [])],
            "queries": queries,
            "context_agent_steps": steps,
            "forced_return": forced_return,
        }


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
