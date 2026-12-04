INITIAL_CONTEXT_RETRIEVAL = {
    "type": "function",
    "function": {
        "name": "context_retrieval",
        "description": (
            "Hand the complete current task to the Context Agent for initial historical-context assembly. "
            "Do not specify what to retrieve; the Context Agent owns that reasoning."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}


CONTEXT_RETRIEVAL = {
    "type": "function",
    "function": {
        "name": "context_retrieval",
        "description": (
            "Ask the Context Agent for additional historical state after execution reveals a new gap. "
            "The reason describes only that gap or ambiguity, not memory queries or search instructions."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": (
                        "The newly discovered historical information that is missing or ambiguous. "
                        "Do not provide search terms or a query plan."
                    ),
                }
            },
            "required": ["reason"],
            "additionalProperties": False,
        },
    },
}


TASK_CONTEXT_PROTOCOL = """
BENCHMARK CONTEXT GATE:
- You are the Task Agent. You own execution of the current task, not historical retrieval planning.
- At the start, context_retrieval is your only tool. Call it immediately with no reason argument.
- Do not first decompose, enumerate, or explain what historical facts you think you need. The Context Agent receives the complete current task and owns that reasoning.
- After the first context_retrieval result, travel execution tools are unlocked and context_retrieval remains available.
- If execution later exposes a genuinely new historical gap or ambiguity, call context_retrieval again with a short reason describing only that newly discovered gap. Do not formulate memory queries or search instructions.
- If the returned context package itself marks historical state required for execution as unresolved, that unresolved item is also a valid reason for a supplemental context_retrieval call.
- Treat context_retrieval results as grounded prior evidence. Preserve exact recovered prior choices unless the current task explicitly changes them.
- Use travel execution tools for current-domain choices, comparisons, and calculations.
- Never finish with free-form assistant text. submit_travel_plan is the only terminal answer.
"""


def initial_task_prompt(name, query):
    return (
        f"You are completing {name}'s version of an existing group trip.\n\n"
        "The Context Agent will supply historical state through context_retrieval. "
        "Do not make travel choices before the mandatory first retrieval returns.\n\n"
        "CURRENT REQUEST:\n"
        f"{query}"
    )


def context_payload(context):
    return {
        "context": context["context"],
        "unresolved": context["unresolved"],
    }


def combined_context(rounds):
    packages = [item["context"].strip() for item in rounds if item["context"].strip()]
    return "\n\n".join(packages)


def context_stats(rounds):
    queries = [query for item in rounds for query in item["queries"]]
    retrieval_calls = sum(item.get("retrieval_calls", 0) for item in queries)
    assessment_calls = sum(item.get("assessment_calls", 0) for item in queries)
    forced_query_returns = sum(bool(item.get("forced_return")) for item in queries)
    unresolved = rounds[-1]["unresolved"] if rounds else []
    round_summaries = [
        {
            "context": item["context"],
            "unresolved": item["unresolved"],
            "context_agent_steps": item["context_agent_steps"],
            "memory_queries": len(item["queries"]),
            "forced_return": bool(item["forced_return"]),
        }
        for item in rounds
    ]
    return {
        "architecture": "task-agent/context-gate/context-agent/query-agent",
        "context_retrieval_rounds": len(rounds),
        "context_agent_steps": sum(item["context_agent_steps"] for item in rounds),
        "memory_queries": len(queries),
        "query_retrieval_calls": retrieval_calls,
        "query_assessment_calls": assessment_calls,
        "forced_query_returns": forced_query_returns,
        "forced_context_return": any(bool(item["forced_return"]) for item in rounds),
        "context_package": combined_context(rounds),
        "unresolved": unresolved,
        "queries": queries,
        "rounds": round_summaries,
    }


def print_context(name, context, round_count):
    retrieval_calls = sum(item.get("retrieval_calls", 0) for item in context["queries"])
    print(
        f"[{name} context {round_count}] {len(context['queries'])} queries, "
        f"{retrieval_calls} retrieval calls",
        flush=True,
    )
