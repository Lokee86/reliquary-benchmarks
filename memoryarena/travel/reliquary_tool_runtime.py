import json
from dataclasses import dataclass, field

from reliquary_tool_schemas import history_tools


@dataclass
class ReliquaryToolAccess:
    compacted: bool = False
    provenance_refs: set = field(default_factory=set)
    archive_owner_ids: set = field(default_factory=set)
    echo_source_refs: set = field(default_factory=set)

    def schemas(self):
        return history_tools(
            compacted=self.compacted,
            provenance=bool(self.provenance_refs),
            archive=bool(self.archive_owner_ids),
            echo=bool(self.echo_source_refs),
        )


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
        result = self.adapter.memory_search(
            args["query"], limit=args.get("limit", 5), depth=args.get("depth", 3)
        )
        for owner in result.get("owners", []):
            if owner.get("scope") == "user":
                continue
            owner_id = owner.get("ownerId")
            for item in owner.get("items", []):
                self.access.provenance_refs.add((owner_id, item["memoryId"]))
        return _json(result)

    def _memory_provenance(self, args):
        requested = (args["owner_id"], args["memory_id"])
        if requested not in self.access.provenance_refs:
            raise ValueError(
                "memory_provenance may only read a Memory returned by memory_search in this task"
            )
        result = self.adapter.memory_provenance(args["memory_id"])
        if result.get("ownerId") != args["owner_id"]:
            raise ValueError("memory provenance owner does not match requested Reliquary")
        if result.get("hasEvidence"):
            self.access.archive_owner_ids.add(args["owner_id"])
        self._add_echo_refs(result.get("echoRefs", []))
        return _json(result)

    def _archive_search(self, args):
        owner_id = args["owner_id"]
        if owner_id not in self.access.archive_owner_ids:
            raise ValueError(
                "archive_search is only available for a Reliquary whose Memory provenance was expanded in this task"
            )
        result = self.adapter.archive_search(args["query"], args.get("limit", 5))
        if result.get("ownerId") != owner_id:
            raise ValueError("archive search owner does not match requested Reliquary")
        self._add_echo_refs(
            item["echoRef"] for item in result.get("items", []) if item.get("echoRef")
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
