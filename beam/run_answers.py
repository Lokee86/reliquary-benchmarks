#!/usr/bin/env python3
"""Answer staged BEAM probes with Reliquary's local Context Agent."""

import argparse
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


MEMORY_TOOL = "memory_context_retrieval"
MAX_MODEL_TURNS = 8
MODEL_TIMEOUT = 240
CONTEXT_TIMEOUT = 600
RESULT_NAME = "reliquary-answers.json"
SYSTEM_PROMPT = (
    "Answer the user's question about their conversation history. "
    "Call memory_context_retrieval before answering. Use the conversation evidence "
    "it returns and say when the evidence is insufficient."
)


class RecallError(RuntimeError):
    pass


class LocalContext:
    def __init__(self, process):
        self.process = process
        self.request_id = 0
        self.tool = None

    @classmethod
    @asynccontextmanager
    async def open(cls, cli, config, rel, phy):
        process = await asyncio.create_subprocess_exec(
            str(cli), "mcp", "--read-only", "--config", str(config),
            "--rel", str(rel), "--phy", str(phy),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            limit=4 * 1024 * 1024,
        )
        client = cls(process)
        try:
            await client.request("initialize", {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "reliquary-beam", "version": "1"},
            })
            await client.send({"method": "notifications/initialized"})
            listing = await client.request("tools/list", {})
            native = next((tool for tool in listing["tools"] if tool["name"] == MEMORY_TOOL), None)
            if native is None:
                raise RuntimeError(f"The Reliquary CLI does not expose {MEMORY_TOOL}")
            client.tool = {"type": "function", "function": {
                "name": MEMORY_TOOL,
                "description": native["description"],
                "parameters": native["inputSchema"],
            }}
            yield client
        finally:
            process.stdin.close()
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except TimeoutError:
                process.kill()
                await process.wait()

    async def send(self, message):
        payload = json.dumps({"jsonrpc": "2.0", **message}) + "\n"
        self.process.stdin.write(payload.encode("utf-8"))
        await self.process.stdin.drain()

    async def request(self, method, params, *, timeout=30):
        self.request_id += 1
        request_id = self.request_id
        try:
            async with asyncio.timeout(timeout):
                await self.send({"id": request_id, "method": method, "params": params})
                while line := await self.process.stdout.readline():
                    reply = json.loads(line)
                    if reply.get("id") == request_id:
                        if "error" in reply:
                            raise RuntimeError(f"Reliquary {method} failed ({reply['error']['code']})")
                        return reply["result"]
        except TimeoutError as error:
            raise RuntimeError(f"Reliquary {method} timed out after {timeout}s") from error
        raise RuntimeError(f"Reliquary exited during {method}")

    async def retrieve(self, arguments):
        reply = await self.request("tools/call", {
            "name": MEMORY_TOOL, "arguments": arguments,
        }, timeout=CONTEXT_TIMEOUT)
        package = reply.get("structuredContent", {})
        if reply.get("isError"):
            error = package.get("error", {})
            raise RecallError(error.get("message", "Reliquary memory retrieval failed"))
        if not isinstance(package.get("package_id"), str) or not package["package_id"]:
            raise RecallError("Reliquary did not return a memory context package")
        return package


async def answer_question(question, complete, context):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    memory_calls = []
    last_error = None
    for _ in range(MAX_MODEL_TURNS):
        reply = await complete(messages, context.tool, require_memory=not memory_calls)
        calls = reply.get("tool_calls") or []
        content = reply.get("content")
        if not calls:
            if memory_calls and isinstance(content, str) and content.strip():
                return {"question": question, "llm_response": content, "memory_calls": memory_calls}
            continue

        messages.append({
            **reply, "role": "assistant", "content": content if memory_calls else None,
        })
        for call in calls:
            call_id = call.get("id")
            if not isinstance(call_id, str) or not call_id:
                raise RuntimeError("Answering model returned a tool call without an ID")
            try:
                function = call["function"]
                arguments = json.loads(function["arguments"])
                if function["name"] != MEMORY_TOOL or not isinstance(arguments, dict):
                    raise RecallError(f"Call {MEMORY_TOOL} with an object containing the question")
                query = arguments.get("question")
                earlier = arguments.get("earlier_packages", [])
                package_ids = {entry["package_id"] for entry in memory_calls}
                if (set(arguments) - {"question", "earlier_packages"}
                        or not isinstance(query, str) or not query.strip()
                        or not isinstance(earlier, list)
                        or any(not isinstance(ref, str) or ref not in package_ids for ref in earlier)):
                    raise RecallError("Supply a question and only package IDs from this probe")
                result = await context.retrieve(arguments)
                memory_calls.append({"question": query, "package_id": result["package_id"]})
            except (RecallError, json.JSONDecodeError, KeyError, TypeError) as error:
                last_error = str(error)
                result = {"error": last_error}
            messages.append({"role": "tool", "tool_call_id": call_id,
                             "content": json.dumps(result, ensure_ascii=False)})

    detail = f" ({last_error})" if last_error else ""
    if not memory_calls:
        raise RuntimeError(f"No successful {MEMORY_TOOL} call before the turn limit{detail}")
    raise RuntimeError(f"The answering model returned no final answer{detail}")


class ChatModel:
    def __init__(self, url, model, api_key):
        self.url = url
        self.model = model
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"

    async def __call__(self, messages, tool, *, require_memory):
        choice = {"type": "function", "function": {"name": MEMORY_TOOL}} if require_memory else "auto"
        payload = {"model": self.model, "messages": messages, "tools": [tool], "tool_choice": choice}
        return await asyncio.to_thread(self.request, payload)

    def request(self, payload):
        request = Request(self.url, json.dumps(payload).encode("utf-8"), self.headers, method="POST")
        for attempt in range(3):
            try:
                with urlopen(request, timeout=MODEL_TIMEOUT) as response:
                    choice = json.load(response)["choices"][0]
                if choice.get("finish_reason") == "length":
                    raise RuntimeError("The answering model response was truncated")
                return choice["message"]
            except HTTPError as error:
                reason = f"HTTP {error.code}"
                if error.code not in {408, 409, 429, 500, 502, 503, 504}:
                    break
            except (URLError, TimeoutError) as error:
                reason = type(error).__name__
            if attempt < 2:
                time.sleep(2 ** attempt)
        raise RuntimeError(f"Answering model request failed ({reason})")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_answers(path, answers):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            json.dump(answers, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def check_context_route(cli, config):
    result = subprocess.run([str(cli), "--config", str(config), "config", "show"],
                            capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError("Reliquary could not load the selected memory context configuration")
    routes = json.loads(result.stdout)["routes"]
    if not (routes.get("models.memory_context") or routes.get("models.general")):
        raise RuntimeError("The selected profile needs a Memory Context or General model route")


def pending_questions(probes, answers, model):
    if not answers.keys() <= probes.keys():
        raise RuntimeError("Existing answer categories do not match the staged BEAM probes")
    pending = []
    for category, questions in probes.items():
        completed = answers.get(category, [])
        if len(completed) > len(questions) or any(
                row["question"] != probe["question"] or row.get("answer_model") != model
                or not row.get("memory_calls") or not row.get("llm_response")
                for row, probe in zip(completed, questions)):
            raise RuntimeError(f"Existing answers for {category} do not match this gated run")
        pending.extend((category, index, probe["question"])
                       for index, probe in enumerate(questions) if index >= len(completed))
    return pending


async def run(args):
    manifest = read_json(args.corpus / "manifest.json")
    histories = {record["source_conversation_id"]: record for record in manifest["records"]}
    selected = sorted(set(args.conversation or histories))
    if not set(selected) <= histories.keys():
        raise ValueError("Requested conversation is missing from the corpus manifest")

    model = ChatModel(args.answer_url, args.answer_model, os.environ.get(args.answer_key_env))
    completed_count = 0
    route_checked = False
    for index in selected:
        case = histories[index]
        key = case["key"]
        probes = read_json(args.corpus / "probes" / f"{key}.json")
        if sum(map(len, probes.values())) != case["probes"]:
            raise RuntimeError(f"Probe count differs from the manifest for {key}")
        output = args.output / str(index) / RESULT_NAME
        checkpoint = output.with_suffix(".partial.json")
        saved = output if output.is_file() else checkpoint
        answers = read_json(saved) if saved.is_file() else {}
        pending = pending_questions(probes, answers, args.answer_model)
        if not pending:
            if saved == checkpoint and checkpoint.is_file():
                checkpoint.replace(output)
            continue
        rel = args.corpus / "rels" / f"{key}.rel"
        phy = args.corpus / "phys" / f"{key}.phy"
        for owner in (rel, phy):
            if not owner.is_file():
                raise FileNotFoundError(owner)
        if not route_checked:
            check_context_route(args.cli, args.config)
            route_checked = True
        async with LocalContext.open(args.cli, args.config, rel, phy) as context:
            for completed, (category, position, question) in enumerate(pending, 1):
                try:
                    answer = await answer_question(question, model, context)
                except (RuntimeError, TimeoutError) as error:
                    raise RuntimeError(f"{key} {category}[{position}] failed: {error}") from error
                answer["answer_model"] = args.answer_model
                answers.setdefault(category, []).append(answer)
                save_answers(checkpoint, answers)
                if completed == len(pending):
                    checkpoint.replace(output)
                completed_count += 1
                print(f"{key} {category}[{position}] answered with {len(answer['memory_calls'])} "
                      "memory call(s)", flush=True)
                if args.limit is not None and completed_count == args.limit:
                    return


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=f"A completed history publishes <output>/<conversation-id>/{RESULT_NAME} for BEAM's scorer.",
    )
    parser.add_argument("--corpus", type=Path, required=True, help="Staged BEAM corpus directory")
    parser.add_argument("--cli", type=Path, required=True, help="Reliquary CLI with local MCP support")
    parser.add_argument("--config", type=Path, required=True, help="Reliquary memory context configuration")
    parser.add_argument("--answer-url", required=True, help="Answering model Chat Completions endpoint")
    parser.add_argument("--answer-model", required=True)
    parser.add_argument("--answer-key-env", default="BEAM_ANSWER_API_KEY",
                        help="Environment variable for the answering model API key")
    parser.add_argument("--output", type=Path, required=True, help="BEAM answer directory")
    parser.add_argument("--conversation", type=int, action="append", help="Source conversation ID")
    parser.add_argument("--limit", type=int, help="Maximum new answers in this invocation")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    for label in ("cli", "config"):
        path = getattr(args, label).resolve()
        if not path.is_file():
            parser.error(f"--{label} file does not exist: {path}")
        setattr(args, label, path)
    try:
        asyncio.run(run(args))
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
