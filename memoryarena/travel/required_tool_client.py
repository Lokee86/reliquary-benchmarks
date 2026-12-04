import json

from env.env_systems.travel_planner_env.clients.base_client import (
    BaseModelClient,
    ModelResponse,
    ToolCall,
)
from env.env_systems.travel_planner_env.cost_tracker import CostTracker


class RequiredToolBridgeClient(BaseModelClient):
    """Required-tool model client backed by the benchmark Rust sidecar."""

    def __init__(
        self,
        model_name,
        max_completion_tokens=32768,
        reasoning_effort="medium",
    ):
        super().__init__(model_name)
        self.adapter = None
        self.max_completion_tokens = max_completion_tokens
        self.reasoning_effort = reasoning_effort
        self.cost_tracker = CostTracker(model_name.rsplit("/", 1)[-1])

    def bind(self, adapter):
        self.adapter = adapter

    def chat_with_tools(self, messages, tools, temperature=0.0, max_tokens=None):
        del temperature
        if max_tokens is None:
            max_tokens = self.max_completion_tokens
        if self.adapter is None:
            raise RuntimeError("required-tool bridge client is not bound to a Reliquary adapter")
        if not tools:
            raise ValueError("required-tool client requires at least one tool")
        response = self.adapter.agent_chat(
            self.model_name,
            messages,
            tools,
            max_completion_tokens=max_tokens,
            reasoning_effort=self.reasoning_effort,
        )
        calls = response.get("toolCalls") or [response["toolCall"]]
        usage = response.get("usage", {})
        prompt_tokens = int(usage.get("promptTokens", 0))
        completion_tokens = int(usage.get("completionTokens", 0))
        self.total_input_tokens += prompt_tokens
        self.total_output_tokens += completion_tokens
        self.cost_tracker.add_usage(
            input_tokens=prompt_tokens,
            output_tokens=completion_tokens,
        )
        return ModelResponse(
            content=response.get("content"),
            tool_calls=[
                ToolCall(
                    id=call["id"],
                    name=call["name"],
                    arguments=call["arguments"],
                )
                for call in calls
            ],
            raw_response=response,
        )

    def format_tool_result(self, tool_call_id, result, name=None):
        del name
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": result,
        }

    def format_assistant_tool_calls(self, tool_calls):
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": json.dumps(call.arguments),
                    },
                }
                for call in tool_calls
            ],
        }

    def get_usage_stats(self):
        cost = self.cost_tracker.get_cost()
        return {
            "total_input_tokens": cost["input_tokens"],
            "total_output_tokens": cost["output_tokens"],
            "total_cost": cost["total_cost"],
        }
