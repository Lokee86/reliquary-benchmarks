MEMORY_SEARCH = {
    "type": "function",
    "function": {
        "name": "memory_search",
        "description": "Search Memories across the currently open Reliquary and Phylactery scopes. Results are grouped by owner scope and are not a cross-owner global ranking. Graph depth controls how far retrieval traverses relationships between Memories.",
        "parameters": {
            "type": "object",
            "properties": {
                "queries": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 4,
                    "items": {"type": "string", "maxLength": 512},
                    "description": (
                        "One to four focused semantic Memory search queries. Use distinct semantic "
                        "angles when the task may refer to several pieces of prior state."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 10,
                    "description": "Maximum Memories returned per owner. Use 5 normally.",
                },
                "depth": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 8,
                    "description": "Maximum Memory-Web graph traversal depth. Use 3 normally.",
                },
            },
            "required": ["queries", "limit", "depth"],
            "additionalProperties": False,
        },
    },
}

MEMORY_PROVENANCE = {
    "type": "function",
    "function": {
        "name": "memory_provenance",
        "description": "Read the authoritative source evidence for a Reliquary Memory returned by memory_search. Use when the Memory summary does not contain enough detail or exact source context is required.",
        "parameters": {
            "type": "object",
            "properties": {
                "owner_id": {
                    "type": "string",
                    "description": "Reliquary owner ID from the memory_search result.",
                },
                "memory_id": {
                    "type": "string",
                    "description": "64-character Memory ID from the memory_search result.",
                },
            },
            "required": ["owner_id", "memory_id"],
            "additionalProperties": False,
        },
    },
}

LIVE_TRANSCRIPT_SEARCH = {
    "type": "function",
    "function": {
        "name": "live_transcript_search",
        "description": "Search only the currently active conversation's exact root-to-current-leaf transcript branch. Use to recover earlier details from the live conversation that are no longer present in the current provider context. This does not search sibling branches or other conversations.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Focused lexical query over the active transcript branch, at most 512 UTF-8 bytes.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 10,
                    "description": "Maximum matching transcript windows returned. Use 5 normally.",
                },
            },
            "required": ["query", "limit"],
            "additionalProperties": False,
        },
    },
}

ARCHIVE_SEARCH = {
    "type": "function",
    "function": {
        "name": "archive_search",
        "description": "Search raw historical source material across the currently open Reliquary scopes. Use as a fallback when Memory retrieval does not expose the required source facts, or when exact historical wording is useful.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Focused lexical query over historical source fragments, at most 512 UTF-8 bytes.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 10,
                    "description": "Maximum matching source fragments returned per owner. Use 5 normally.",
                },
            },
            "required": ["query", "limit"],
            "additionalProperties": False,
        },
    },
}

ECHO_READ = {
    "type": "function",
    "function": {
        "name": "echo_read",
        "description": "Read the durable Echo execution evidence attached to assistant turns inside an exact source fragment returned earlier in this task. This can include reasoning summaries, commentary, raw reasoning traces, tool calls/results, and deterministic activity. Only returned source fragments are readable.",
        "parameters": {
            "type": "object",
            "properties": {
                "owner_id": {"type": "string"},
                "conversation_id": {"type": "string"},
                "start_message_id": {"type": "string"},
                "end_message_id": {"type": "string"},
            },
            "required": [
                "owner_id",
                "conversation_id",
                "start_message_id",
                "end_message_id",
            ],
            "additionalProperties": False,
        },
    },
}


def history_tools(
    compacted=False,
    memory_search=True,
    provenance=False,
    archive=False,
    archive_search=True,
    echo=False,
):
    tools = []
    if memory_search:
        tools.append(MEMORY_SEARCH)
    if compacted:
        tools.append(LIVE_TRANSCRIPT_SEARCH)
    if provenance:
        tools.append(MEMORY_PROVENANCE)
    if archive and archive_search:
        tools.append(ARCHIVE_SEARCH)
    if echo:
        tools.append(ECHO_READ)
    return tools
