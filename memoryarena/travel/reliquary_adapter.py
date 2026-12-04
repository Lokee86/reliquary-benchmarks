import json
import os
import subprocess
import time
from pathlib import Path


class ReliquaryBridgeError(RuntimeError):
    pass


class ReliquaryAdapter:
    def __init__(self, command=None):
        self._next_id = 1
        self._process = subprocess.Popen(
            command or self._default_command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=None,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

    @staticmethod
    def _default_command():
        override = os.environ.get("MEMORYARENA_RELIQUARY_BRIDGE")
        if override:
            return [override]
        manifest = Path(__file__).with_name("reliquary-bridge") / "Cargo.toml"
        return ["cargo", "run", "--quiet", "--manifest-path", str(manifest)]

    def request(self, op, **kwargs):
        if self._process.poll() is not None:
            raise ReliquaryBridgeError(
                f"Reliquary bridge exited with code {self._process.returncode}"
            )
        request_id = self._next_id
        self._next_id += 1
        payload = {"id": request_id, "op": op, **kwargs}
        self._process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._process.stdin.flush()
        line = self._process.stdout.readline()
        if not line:
            raise ReliquaryBridgeError("Reliquary bridge closed stdout")
        response = json.loads(line)
        if response.get("id") != request_id:
            raise ReliquaryBridgeError(
                f"Reliquary bridge response id mismatch: {response.get('id')} != {request_id}; response={response}"
            )
        if not response.get("ok"):
            raise ReliquaryBridgeError(response.get("error", "unknown bridge error"))
        return response.get("result")

    def initialize(self, config_path, rel_path, phy_path):
        return self.request(
            "init",
            config_path=str(config_path),
            rel_path=str(rel_path),
            phy_path=str(phy_path),
        )

    def agent_chat(
        self,
        model,
        messages,
        tools,
        max_completion_tokens=32768,
        reasoning_effort="medium",
    ):
        return self.request(
            "agent_chat",
            model=model,
            messages=messages,
            tools=tools,
            max_completion_tokens=max_completion_tokens,
            reasoning_effort=reasoning_effort,
        )

    def open_session(self, session_id, resume_from=None):
        return self.request(
            "open_session", session_id=session_id, resume_from=resume_from
        )

    def append_message(self, session_id, role, content, message_id=None, timestamp_ns=None):
        return self.request(
            "append_message",
            session_id=session_id,
            message_id=message_id,
            role=role,
            content=content,
            timestamp_ns=timestamp_ns,
        )

    def put_echo(self, conversation_id, message_id, sequence, kind, content, **kwargs):
        return self.request(
            "put_echo",
            conversation_id=conversation_id,
            message_id=message_id,
            sequence=sequence,
            kind=kind,
            content=content,
            model_round=kwargs.get("model_round"),
            correlation_id=kwargs.get("correlation_id"),
            name=kwargs.get("name"),
            timestamp_ns=kwargs.get("timestamp_ns"),
        )

    def finalize_explicit(self, session_id):
        return self.request("finalize_explicit", session_id=session_id)

    def background_status(self):
        return self.request("background_status")

    def wait_quiescent(self, timeout=300.0, poll_interval=0.25):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            last = self.background_status()
            if last["insomnia"]["terminal"]:
                raise ReliquaryBridgeError(
                    f"Reliquary background work reached terminal failure: {last}"
                )
            if last["quiescent"]:
                return last
            time.sleep(poll_interval)
        raise ReliquaryBridgeError(
            f"Reliquary background work did not quiesce before timeout: {last}"
        )

    def memory_search(self, query, limit=5, depth=3):
        return self.request("memory_search", query=query, limit=limit, depth=depth)

    def memory_provenance(self, memory_id):
        return self.request("memory_provenance", memory_id=memory_id)

    def archive_search(self, query, limit=5):
        return self.request("archive_search", query=query, limit=limit)

    def live_transcript_search(self, session_id, query, limit=5):
        return self.request(
            "live_transcript_search", session_id=session_id, query=query, limit=limit
        )

    def echo_read(self, owner_id, conversation_id, start_message_id, end_message_id):
        return self.request(
            "echo_read",
            owner_id=owner_id,
            conversation_id=conversation_id,
            start_message_id=start_message_id,
            end_message_id=end_message_id,
        )

    def echo_events(self, conversation_id, message_id):
        return self.request(
            "echo_events", conversation_id=conversation_id, message_id=message_id
        )

    def transcript(self, session_id):
        return self.request("transcript", session_id=session_id)

    def context_request(self, session_id):
        return self.request("context_request", session_id=session_id)

    def compaction_plan(self, session_id, context_limit, resume_pending, trigger_percent=50):
        return self.request(
            "compaction_plan",
            session_id=session_id,
            context_limit=context_limit,
            resume_pending=resume_pending,
            trigger_percent=trigger_percent,
        )

    def commit_compaction(self, session_id, through_message_id, summary, context_limit):
        return self.request(
            "commit_compaction",
            session_id=session_id,
            through_message_id=through_message_id,
            summary=summary,
            context_limit=context_limit,
        )

    def close_session(self, session_id):
        return self.request("close_session", session_id=session_id)

    def close(self):
        if self._process.poll() is None:
            try:
                self.request("shutdown")
            finally:
                self._process.wait(timeout=10)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
