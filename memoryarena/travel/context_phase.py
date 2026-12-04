import json


CONTEXT_READY = {
    "type": "function",
    "function": {
        "name": "context_ready",
        "description": (
            "Finish historical-context investigation when you have enough grounded prior state "
            "to execute the full task without inventing historical facts."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}

REOPEN_CONTEXT_SEARCH = {
    "type": "function",
    "function": {
        "name": "reopen_context_search",
        "description": (
            "Return to historical-context search when execution reveals that required prior "
            "state is still missing or ambiguous."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "The missing or ambiguous historical information needed.",
                }
            },
            "required": ["reason"],
            "additionalProperties": False,
        },
    },
}

SEARCH_PROTOCOL = """
EXECUTION SEARCH PROTOCOL:
- Begin in historical-context search mode. You have the full task and may choose the history searches needed to understand prior state.
- Search semantically; do not reduce the task to a fixed list of guessed facts before investigating. memory_search accepts up to four distinct semantic queries in one call, so batch related search angles instead of issuing a long sequence of single-query searches.
- Treat references such as "this", "same", "join", "previous", and comparisons to prior choices as signals that existing state may matter.
- Memory summaries are discovery aids. If the task depends on exact prior choices or a complete prior artifact, do not call context_ready from a summary alone; expand provenance first, then use raw source only if provenance is still insufficient.
- Historical tools answer what happened or was previously chosen. Do not search history for current domain metadata that belongs to execution tools.
- Search layers are bounded by the executor. When a layer stops producing new candidate evidence it will be marked saturated and its search tool removed. At that point inspect an existing candidate, move to an unlocked deeper layer, or call context_ready.
- Call context_ready only when you can execute the complete task without inventing historical state.
- Retrieved prior state is evidence or baseline for the current task, not a replacement for the current task. After context_ready, re-read and satisfy every current requirement.
- After context_ready, history tools are removed and execution tools are enabled. If execution exposes a genuine historical gap, call reopen_context_search.
"""


def evidence_keys(tool_name, tool_result):
    try:
        value = json.loads(tool_result)
    except Exception:
        return set()
    keys = set()
    if tool_name == "memory_search":
        searches = value.get("results", [])
        if not searches and value.get("owners"):
            searches = [{"owners": value.get("owners", [])}]
        for search in searches:
            for owner in search.get("owners", []):
                owner_id = owner.get("ownerId")
                for item in owner.get("items", []):
                    if item.get("memoryId"):
                        keys.add(("memory", owner_id, item["memoryId"]))
    elif tool_name == "archive_search":
        for owner in value.get("owners", []):
            owner_id = owner.get("ownerId")
            for item in owner.get("items", []):
                keys.add(
                    (
                        "archive",
                        owner_id,
                        item.get("conversationId"),
                        item.get("startMessageId"),
                        item.get("endMessageId"),
                    )
                )
    elif tool_name == "memory_provenance":
        keys.add(("provenance", value.get("ownerId"), value.get("memoryId")))
        for ref in value.get("echoRefs", []):
            keys.add(_source_key(ref))
    elif tool_name == "echo_read":
        source = value.get("source")
        if source:
            keys.add(_source_key(source))
    return {key for key in keys if any(part is not None for part in key[1:])}


def search_signature(tool_name, arguments):
    if not isinstance(arguments, dict):
        return None
    queries = arguments.get("queries")
    if queries:
        normalized = tuple(" ".join(str(query).lower().split()) for query in queries)
        return tool_name, normalized
    query = arguments.get("query")
    if query is None:
        return None
    return tool_name, " ".join(str(query).lower().split())


class LayerSaturation:
    def __init__(self, max_calls=3, max_no_growth=2):
        self.max_calls = max_calls
        self.max_no_growth = max_no_growth
        self.calls = 0
        self.no_growth_streak = 0
        self.seen = set()
        self.saturated = False

    def observe(self, evidence):
        if self.saturated:
            return True
        self.calls += 1
        new = set(evidence) - self.seen
        self.seen.update(evidence)
        self.no_growth_streak = 0 if new else self.no_growth_streak + 1
        self.saturated = (
            self.calls >= self.max_calls or self.no_growth_streak >= self.max_no_growth
        )
        return self.saturated


def _source_key(ref):
    return (
        "source",
        ref.get("ownerId"),
        ref.get("conversationId"),
        ref.get("startMessageId"),
        ref.get("endMessageId"),
    )
