import json
from dataclasses import asdict

from agent.travel_planner import AgentStep

from reliquary_tool_runtime import ReliquaryToolRuntime


SUBMIT_CONTEXT_NEEDS = {
    "type": "function",
    "function": {
        "name": "submit_context_needs",
        "description": "Submit the minimal historical context requirements that must be resolved before executing the task.",
        "parameters": {
            "type": "object",
            "properties": {
                "needs": {
                    "type": "array",
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "properties": {
                            "description": {
                                "type": "string",
                                "description": "One coarse prior artifact or person's finalized state needed by the task.",
                            },
                            "exact": {
                                "type": "boolean",
                                "description": "True when exact prior choices or values from that artifact must be preserved.",
                            },
                        },
                        "required": ["description", "exact"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["needs"],
            "additionalProperties": False,
        },
    },
}

SUBMIT_CONTEXT_RESULT = {
    "type": "function",
    "function": {
        "name": "submit_context_result",
        "description": "Finish one context-resolution task with a grounded answer or declare it unresolved.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["resolved", "unresolved"]},
                "context": {
                    "type": "string",
                    "description": "Resolved historical context. Preserve the complete relevant prior artifact or finalized state when the dependency is artifact-level; do not reduce it to isolated scalar facts.",
                },
                "evidence": {
                    "type": "string",
                    "description": "Concise identification of the retrieved source supporting this context. Leave empty when unresolved.",
                },
            },
            "required": ["status", "context", "evidence"],
            "additionalProperties": False,
        },
    },
}

DISCOVERY_SYSTEM = """You are the context-dependency discovery stage of a deterministic task executor.
Do not execute, solve, or complete the task. Identify only prior artifacts or prior people's finalized state that the task explicitly depends on.

Keep dependencies coarse and minimal:
- If someone joins an existing trip, project, plan, or other prior effort, retrieve ONE prior finalized artifact that represents that existing state. Do not split it into city, date, party size, preferences, or other fields.
- If the task joins, copies, compares against, or modifies a specific person's prior choice, retrieve that person's finalized prior artifact/state. One person's artifact must satisfy every field referenced from that person.
- Do not invent prerequisites merely because they could help execute the task. Do not ask for dietary restrictions, timing preferences, rating systems, locations, or other unspecified inputs.
- Merge multiple references to the same prior person/artifact into one dependency.
- Prefer the fewest dependencies that preserve the existing state needed by the task. At most four are allowed.

Mark exact=true when exact prior choices or finalized values must be preserved.
When finished, call submit_context_needs. If no prior state is required, submit an empty needs list."""

RESOLUTION_SYSTEM = """You are a bounded historical-context retrieval worker inside a deterministic executor.
Resolve exactly one prior-artifact dependency. Do not execute the user's main task and do not invent missing facts.
Use the available history tools as needed. Memory summaries are useful for discovery; when they do not expose the required finalized artifact or exact choices, follow provenance or search the raw archive.
Preserve the dependency at its natural granularity. If the requirement is a person's finalized plan or other artifact, return the complete relevant artifact/state, including fields the current task does not modify. Do not collapse it into city/date/other scalar summaries.
When finished, call submit_context_result. Use status=resolved only when the returned context is supported by retrieved evidence; otherwise use status=unresolved."""


class ExecutePreflight:
    def __init__(self, client, max_resolution_steps=6):
        self.client = client
        self.max_resolution_steps = max_resolution_steps

    def run(self, query, name, adapter, session_id):
        needs, discovery = self._discover(query, name)
        resolutions = []
        for need in needs:
            resolutions.append(self._resolve(need, adapter, session_id))
        return {
            "needs": needs,
            "discovery": discovery,
            "resolutions": resolutions,
        }

    def _discover(self, query, name):
        messages = [
            {"role": "system", "content": DISCOVERY_SYSTEM},
            {
                "role": "user",
                "content": f"Task for {name}:\n\n{query}\n\nIdentify the historical context requirements only.",
            },
        ]
        response = self.client.chat_with_tools(messages, [SUBMIT_CONTEXT_NEEDS])
        call = response.tool_calls[0]
        if call.name != "submit_context_needs":
            raise RuntimeError(f"context discovery returned unexpected tool {call.name}")
        needs = call.arguments.get("needs")
        if not isinstance(needs, list):
            raise RuntimeError("context discovery did not return a needs list")
        if len(needs) > 4:
            raise RuntimeError("context discovery exceeded four coarse dependencies")
        for need in needs:
            if not isinstance(need, dict) or not str(need.get("description", "")).strip():
                raise RuntimeError("context discovery returned an invalid dependency")
        return needs, _step(0, response, call, {"accepted": True})

    def _resolve(self, need, adapter, session_id):
        runtime = ReliquaryToolRuntime(adapter, session_id)
        messages = [
            {"role": "system", "content": RESOLUTION_SYSTEM},
            {
                "role": "user",
                "content": (
                    "Resolve this historical context requirement:\n\n"
                    f"{need['description']}\n\n"
                    f"Exact prior value required: {str(bool(need.get('exact'))).lower()}"
                ),
            },
        ]
        steps = []
        for step_idx in range(self.max_resolution_steps):
            tools = runtime.access.schemas()
            if steps:
                tools = tools + [SUBMIT_CONTEXT_RESULT]
            response = self.client.chat_with_tools(messages, tools)
            call = response.tool_calls[0]
            messages.append(self.client.format_assistant_tool_calls([call]))
            if call.name == "submit_context_result":
                result = _validate_resolution(call.arguments)
                steps.append(_step(step_idx, response, call, {"accepted": True}))
                return {"need": need, **result, "steps": steps}
            tool_result = runtime.execute(call.name, call.arguments)
            if tool_result is None:
                tool_result = json.dumps({"error": f"unsupported retrieval tool: {call.name}"})
            steps.append(_step(step_idx, response, call, tool_result))
            messages.append(self.client.format_tool_result(call.id, tool_result, name=call.name))
        return {
            "need": need,
            "status": "unresolved",
            "context": "",
            "evidence": "",
            "steps": steps,
            "error": f"resolution exceeded {self.max_resolution_steps} steps",
        }


def assemble_context(preflight):
    lines = []
    for item in preflight["resolutions"]:
        label = item["need"]["description"]
        if item["status"] == "resolved":
            lines.append(f"## {label}\n{item['context']}")
        else:
            lines.append(f"## {label}\n[UNRESOLVED]")
    return "\n".join(lines) if lines else "- No historical context requirements were identified."


def _validate_resolution(arguments):
    status = arguments.get("status")
    context = arguments.get("context", "")
    evidence = arguments.get("evidence", "")
    if status not in {"resolved", "unresolved"}:
        raise RuntimeError(f"invalid context resolution status: {status}")
    if status == "resolved" and not context.strip():
        raise RuntimeError("resolved context result requires context")
    return {"status": status, "context": context, "evidence": evidence}


def _step(step_idx, response, call, result):
    if not isinstance(result, str):
        result = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    step = AgentStep(
        step_idx=step_idx,
        thought=response.content,
        tool_calls=[{"id": call.id, "name": call.name, "args": call.arguments}],
        tool_results=[{"tool_call_id": call.id, "name": call.name, "result": result}],
        final_output=None,
        raw_response=_raw_dict(response.raw_response),
    )
    return asdict(step)


def _raw_dict(response):
    if isinstance(response, dict):
        return response
    try:
        return response.model_dump()
    except Exception:
        return None
