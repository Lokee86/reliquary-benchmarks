import json

from agent.base import BaseAgent
from agent.travel_planner import AgentResult, AgentStep, TravelPlannerAgent
from env.env_systems.travel_planner_env.prompts import AGENT_SYSTEM_PROMPT
from env.env_systems.travel_planner_env.tool_executor import ToolExecutor
from env.env_systems.travel_planner_env.tool_schemas import TOOLS as TRAVEL_TOOLS

from context_agent import ContextAgent
from context_gate import (
    CONTEXT_RETRIEVAL,
    INITIAL_CONTEXT_RETRIEVAL,
    TASK_CONTEXT_PROTOCOL,
    combined_context,
    context_payload,
    context_stats,
    initial_task_prompt,
    print_context,
)
from required_tool_client import RequiredToolBridgeClient
from submit_plan import SUBMIT_TRAVEL_PLAN, render_plan, validate_plan

OUTPUT_OVERRIDE = """
BENCHMARK PROTOCOL OVERRIDE:
- You are the Task Agent. Historical retrieval is delegated to a separate Context Agent.
- You have no memory-search tools and must not reconstruct historical state by guessing.
- Every new requirement in the current request replaces the corresponding inherited field.
- Preserve inherited fields that the current request does not change.
- A cuisine, price, or rating requirement requires a matching domain-tool result unless already grounded by the task/context.
""" + TASK_CONTEXT_PROTOCOL

class ReliquaryTravelAgent(TravelPlannerAgent):
    def __init__(
        self,
        model_name="openai/gpt-5-mini",
        max_steps=30,
        db_path=None,
        max_context_queries=0,
        query_candidate_limit=6,
    ):
        BaseAgent.__init__(self, model_name=model_name, temperature=0.0)
        self.client = RequiredToolBridgeClient(model_name=model_name)
        self.context_client = RequiredToolBridgeClient(model_name=model_name)
        self.query_client = RequiredToolBridgeClient(model_name=model_name)
        self.context_agent = ContextAgent(
            self.context_client,
            self.query_client,
            max_queries=max_context_queries,
            query_candidate_limit=query_candidate_limit,
        )
        self.executor = ToolExecutor(db_path=db_path)
        self.max_steps = max_steps
        self.system_prompt = AGENT_SYSTEM_PROMPT + OUTPUT_OVERRIDE
        self._last_result = None

    def run_person(
        self, query, name, session_id, adapter, compacted=False, persist_user=True
    ):
        result = AgentResult(name=name, query=query, final_plan="")
        result.structured_plan = None
        self._bind_clients(adapter)
        if persist_user:
            adapter.append_message(session_id, "user", query)

        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": initial_task_prompt(name, query)},
        ]
        echo = []
        context_rounds = []

        gate_response = self.client.chat_with_tools(messages, [INITIAL_CONTEXT_RETRIEVAL])
        gate_calls = gate_response.tool_calls
        gate_names = ", ".join(call.name for call in gate_calls)
        print(f"[{name} task step 01] {gate_names}", flush=True)
        gate_step = self._step(0, gate_response, gate_calls)
        if gate_response.content:
            echo.append(("commentary", gate_response.content, 1, None, None))
        for call in gate_calls:
            self._record_call(echo, call, 0)
        messages.append(self.client.format_assistant_tool_calls(gate_calls))

        initial_call = next(
            (call for call in gate_calls if call.name == "context_retrieval"), None
        )
        if initial_call is None:
            result.success = False
            result.error_message = "Task Agent did not call mandatory context_retrieval"
            result.total_steps = 1
            return result

        context = self._retrieve_context(
            query, name, session_id, adapter, compacted, context_rounds
        )
        context_rounds.append(context)
        for call in gate_calls:
            if call.id == initial_call.id:
                tool_result = _json(context_payload(context))
            else:
                tool_result = _json({
                    "error": "Initial context retrieval already completed in this round."
                })
            self._continue_tool(messages, gate_step, call, tool_result, echo, 0)
        result.scratchpad.append(gate_step)
        result.context_search = context_stats(context_rounds)
        print_context(name, context, len(context_rounds))

        execution_tools = TRAVEL_TOOLS + [SUBMIT_TRAVEL_PLAN, CONTEXT_RETRIEVAL]
        for step_idx in range(1, self.max_steps):
            response = self.client.chat_with_tools(messages, execution_tools)
            calls = response.tool_calls
            names = ", ".join(call.name for call in calls)
            print(f"[{name} task step {step_idx + 1:02d}] {names}", flush=True)
            step = self._step(step_idx, response, calls)
            if response.content:
                echo.append(("commentary", response.content, step_idx + 1, None, None))
            for call in calls:
                self._record_call(echo, call, step_idx)
            messages.append(self.client.format_assistant_tool_calls(calls))

            if len(calls) == 1 and calls[0].name == "submit_travel_plan":
                if self._finish_plan(
                    calls[0], messages, step, result, adapter, session_id, echo, step_idx
                ):
                    result.context_search = context_stats(context_rounds)
                    return result
                result.scratchpad.append(step)
                continue

            for call in calls:
                if call.name == "submit_travel_plan":
                    tool_result = _json({
                        "error": (
                            "submit_travel_plan cannot be finalized in the same round as other "
                            "tool calls because their results have not been observed yet."
                        )
                    })
                elif call.name == "context_retrieval":
                    reason = str(call.arguments.get("reason", "")).strip()
                    if not reason:
                        tool_result = _json({
                            "error": (
                                "Supplemental context_retrieval requires a short reason describing "
                                "the newly discovered historical gap or ambiguity."
                            )
                        })
                    else:
                        context = self._retrieve_context(
                            query,
                            name,
                            session_id,
                            adapter,
                            compacted,
                            context_rounds,
                            focus=reason,
                        )
                        context_rounds.append(context)
                        result.context_search = context_stats(context_rounds)
                        print_context(name, context, len(context_rounds))
                        tool_result = _json(context_payload(context))
                else:
                    tool_result = self.executor.execute(call.name, call.arguments)
                self._continue_tool(messages, step, call, tool_result, echo, step_idx)
            result.scratchpad.append(step)

        result.success = False
        result.error_message = (
            f"Task Agent max steps ({self.max_steps}) reached without submit_travel_plan"
        )
        result.total_steps = self.max_steps
        result.context_search = context_stats(context_rounds)
        self._last_result = result
        return result

    def _retrieve_context(
        self,
        query,
        name,
        session_id,
        adapter,
        compacted,
        context_rounds,
        focus=None,
    ):
        return self.context_agent.run(
            query,
            name,
            adapter,
            session_id,
            compacted=compacted,
            focus=focus,
            prior_context=combined_context(context_rounds),
        )

    def _bind_clients(self, adapter):
        self.client.bind(adapter)
        self.context_client.bind(adapter)
        self.query_client.bind(adapter)

    @staticmethod
    def _step(step_idx, response, calls):
        return AgentStep(
            step_idx=step_idx,
            thought=response.content,
            tool_calls=[
                {"id": call.id, "name": call.name, "args": call.arguments}
                for call in calls
            ],
            tool_results=[],
            final_output=None,
            raw_response=_raw_dict(response.raw_response),
        )

    @staticmethod
    def _record_call(echo, call, step_idx):
        echo.append(
            (
                "tool_call",
                json.dumps(
                    {"name": call.name, "arguments": call.arguments},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                step_idx + 1,
                call.id,
                call.name,
            )
        )

    def _finish_plan(
        self, call, messages, step, result, adapter, session_id, echo, step_idx
    ):
        try:
            days = validate_plan(call.arguments)
        except ValueError as error:
            tool_result = _json({"error": str(error)})
            self._continue_tool(messages, step, call, tool_result, echo, step_idx)
            return False
        tool_result = _json({"accepted": True})
        step.tool_results.append(
            {"tool_call_id": call.id, "name": call.name, "result": tool_result}
        )
        echo.append(("tool_result", tool_result, step_idx + 1, call.id, call.name))
        result.structured_plan = days
        result.final_plan = render_plan(result.name, days)
        step.final_output = result.final_plan
        result.scratchpad.append(step)
        result.total_steps = step_idx + 1
        self._persist_assistant(adapter, session_id, result.final_plan, echo)
        self._last_result = result
        return True

    def _continue_tool(self, messages, step, call, tool_result, echo, step_idx):
        step.tool_results.append(
            {"tool_call_id": call.id, "name": call.name, "result": tool_result}
        )
        echo.append(("tool_result", tool_result, step_idx + 1, call.id, call.name))
        messages.append(self.client.format_tool_result(call.id, tool_result, name=call.name))

    @staticmethod
    def _persist_assistant(adapter, session_id, final_plan, echo):
        receipt = adapter.append_message(session_id, "assistant", final_plan)
        message_id = receipt["messageId"]
        for sequence, (kind, content, round_idx, correlation_id, name) in enumerate(echo):
            adapter.put_echo(
                session_id,
                message_id,
                sequence,
                kind,
                content,
                model_round=round_idx,
                correlation_id=correlation_id,
                name=name,
            )

    def get_usage_stats(self):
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

def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

def _raw_dict(response):
    if isinstance(response, dict):
        return response
    try:
        return response.model_dump()
    except Exception:
        return None
