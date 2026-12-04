import json
from dataclasses import dataclass, field

from reliquary_tool_schemas import history_tools


@dataclass
class ReliquaryToolAccess:
    compacted: bool = False
    memory_search_enabled: bool = True
    archive_unlocked: bool = False
    archive_search_enabled: bool = True
    provenance_refs: set = field(default_factory=set)
    echo_source_refs: set = field(default_factory=set)

    def schemas(self):
        return history_tools(
            compacted=self.compacted,
            memory_search=self.memory_search_enabled,
            provenance=bool(self.provenance_refs),
            archive=self.archive_unlocked,
            archive_search=self.archive_search_enabled,
            echo=bool(self.echo_source_refs),
        )

    def saturate(self, tool_name):
        if tool_name == "memory_search":
            self.memory_search_enabled = False
        elif tool_name == "archive_search":
            self.archive_search_enabled = False


class ReliquaryToolRuntime:
    def __init__(self, adapter, session_id, compacted=False):
        self.adapter = adapter
        self.session_id = session_id
        self.access = ReliquaryToolAccess(compacted=compacted)

    def execute(self, name, args):
        try:
            if name == "memory_search":
                return self._memory_search(args)
            if name == "memory_provenance":
                return self._memory_provenance(args)
            if name == "archive_search":
                return self._archive_search(args)
            if name == "live_transcript_search":
                return self._live_transcript_search(args)
            if name == "echo_read":
                return self._echo_read(args)
            return None
        except Exception as error:
            return json.dumps({"error": str(error)}, ensure_ascii=False)

    def _memory_search(self, args):
        queries = args.get("queries") or []
        if not 1 <= len(queries) <= 4:
            raise ValueError("memory_search requires between 1 and 4 queries")
        results = []
        for query in queries:
            result = self.adapter.memory_search(
                query, limit=args.get("limit", 5), depth=args.get("depth", 3)
            )
            results.append({"query": query, "owners": result.get("owners", [])})
            for owner in result.get("owners", []):
                if owner.get("scope") == "user":
                    continue
                owner_id = owner.get("ownerId")
                for item in owner.get("items", []):
                    self.access.provenance_refs.add((owner_id, item["memoryId"]))
        return _json({"results": results})

    def _memory_provenance(self, args):
        requested = (args["owner_id"], args["memory_id"])
        if requested not in self.access.provenance_refs:
            raise ValueError(
                "memory_provenance may only read a Memory returned by memory_search in this task"
            )
        result = self.adapter.memory_provenance(args["memory_id"])
        if result.get("ownerId") != args["owner_id"]:
            raise ValueError("memory provenance owner does not match requested Reliquary")
        self.access.archive_unlocked = True
        self._add_echo_refs(result.get("echoRefs", []))
        return _json(result)

    def _archive_search(self, args):
        owner = self.adapter.archive_search(args["query"], args.get("limit", 5))
        result = {"owners": [owner]}
        self._add_echo_refs(
            item["echoRef"] for item in owner.get("items", []) if item.get("echoRef")
        )
        return _json(result)

    def _live_transcript_search(self, args):
        if not self.access.compacted:
            raise ValueError(
                "live_transcript_search is only available after conversation compaction"
            )
        result = self.adapter.live_transcript_search(
            self.session_id, args["query"], args.get("limit", 5)
        )
        self._add_echo_refs(
            item["echoRef"] for item in result.get("items", []) if item.get("echoRef")
        )
        return _json(result)

    def _echo_read(self, args):
        source = (
            args["owner_id"],
            args["conversation_id"],
            args["start_message_id"],
            args["end_message_id"],
        )
        if source not in self.access.echo_source_refs:
            raise ValueError(
                "echo_read may only read an exact source fragment returned earlier in this task"
            )
        return _json(
            self.adapter.echo_read(
                args["owner_id"],
                args["conversation_id"],
                args["start_message_id"],
                args["end_message_id"],
            )
        )

    def _add_echo_refs(self, refs):
        for ref in refs:
            self.access.echo_source_refs.add(
                (
                    ref["ownerId"],
                    ref["conversationId"],
                    ref["startMessageId"],
                    ref["endMessageId"],
                )
            )


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
