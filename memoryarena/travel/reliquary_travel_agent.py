import json

from agent.travel_planner import AgentResult, AgentStep, TravelPlannerAgent
from env.env_systems.travel_planner_env.prompts import AGENT_SYSTEM_PROMPT
from env.env_systems.travel_planner_env.tool_schemas import TOOLS as TRAVEL_TOOLS

from reliquary_tool_runtime import ReliquaryToolRuntime
from required_tool_client import RequiredToolOpenAIClient
from submit_plan import SUBMIT_TRAVEL_PLAN, render_plan, validate_plan


OUTPUT_OVERRIDE = """
BENCHMARK PROTOCOL OVERRIDE:
- Never finish with free-form assistant text.
- Use exactly one tool call per round.
- When the current traveller's plan is complete, call submit_travel_plan.
- submit_travel_plan is the only terminal action. Its three structured day objects are the final answer.
- Do not output plans for previous travellers; retrieve their relevant state through the memory tools when needed.
"""


class ReliquaryTravelAgent(TravelPlannerAgent):
    def __init__(
        self,
        model_name="openai/gpt-5-mini",
        max_steps=30,
        db_path=None,
        api_key=None,
        base_url=None,
    ):
        super().__init__(model_name=model_name, max_steps=max_steps, db_path=db_path)
        self.client = RequiredToolOpenAIClient(
            model_name=model_name, api_key=api_key, base_url=base_url
        )
        self.system_prompt = AGENT_SYSTEM_PROMPT + OUTPUT_OVERRIDE

    def run_person(self, query, name, session_id, adapter, compacted=False):
        result = AgentResult(name=name, query=query, final_plan="")
        result.structured_plan = None
        runtime = ReliquaryToolRuntime(adapter, session_id, compacted=compacted)
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"Create a travel plan for {name}.\n\nQuery: {query}\n\n"
                    "Use the available tools to gather required information and historical context. "
                    "When complete, call submit_travel_plan."
                ),
            },
        ]
        adapter.append_message(session_id, "user", query)
        echo = []

        for step_idx in range(self.max_steps):
            tools = TRAVEL_TOOLS + runtime.access.schemas() + [SUBMIT_TRAVEL_PLAN]
            response = self.client.chat_with_tools(messages, tools)
            call = response.tool_calls[0]
            step = AgentStep(
                step_idx=step_idx,
                thought=response.content,
                tool_calls=[{"id": call.id, "name": call.name, "args": call.arguments}],
                tool_results=[],
                final_output=None,
                raw_response=_raw_dict(response.raw_response),
            )
            if response.content:
                echo.append(("commentary", response.content, step_idx + 1, None, None))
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
            messages.append(self.client.format_assistant_tool_calls([call]))

            if call.name == "submit_travel_plan":
                try:
                    days = validate_plan(call.arguments)
                except ValueError as error:
                    tool_result = json.dumps({"error": str(error)}, ensure_ascii=False)
                    self._continue_tool(messages, step, call, tool_result, echo, step_idx)
                    result.scratchpad.append(step)
                    continue
                tool_result = json.dumps({"accepted": True}, separators=(",", ":"))
                step.tool_results.append(
                    {"tool_call_id": call.id, "name": call.name, "result": tool_result}
                )
                echo.append(("tool_result", tool_result, step_idx + 1, call.id, call.name))
                result.structured_plan = days
                result.final_plan = render_plan(name, days)
                step.final_output = result.final_plan
                result.scratchpad.append(step)
                result.total_steps = step_idx + 1
                self._persist_assistant(adapter, session_id, result.final_plan, echo)
                self._last_result = result
                return result

            tool_result = runtime.execute(call.name, call.arguments)
            if tool_result is None:
                tool_result = self.executor.execute(call.name, call.arguments)
            self._continue_tool(messages, step, call, tool_result, echo, step_idx)
            result.scratchpad.append(step)

        result.success = False
        result.error_message = f"Max steps ({self.max_steps}) reached without submit_travel_plan"
        result.total_steps = self.max_steps
        self._last_result = result
        return result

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


def _raw_dict(response):
    try:
        return response.model_dump()
    except Exception:
        return None
