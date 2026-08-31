import json

from env.env_systems.travel_planner_env.clients.base_client import ModelResponse, ToolCall
from env.env_systems.travel_planner_env.clients.openai_client import OpenAIClient


class RequiredToolOpenAIClient(OpenAIClient):
    """MemoryArena OpenAI-compatible client with one required tool call per round."""

    def __init__(self, model_name, api_key=None, base_url=None):
        super().__init__(model_name=model_name, api_key=api_key, base_url=base_url)
        self.cost_tracker.model_name = model_name.rsplit("/", 1)[-1]

    def chat_with_tools(self, messages, tools, temperature=0.0, max_tokens=32768):
        if not tools:
            raise ValueError("required-tool client requires at least one tool")
        kwargs = {
            "model": self.model_name,
            "messages": messages,
            "tools": tools,
            "tool_choice": "required",
            "parallel_tool_calls": False,
        }
        if _is_gpt5(self.model_name):
            kwargs["max_completion_tokens"] = max_tokens
        else:
            kwargs["temperature"] = temperature
            kwargs["max_tokens"] = max_tokens
        response = self.client.chat.completions.create(**kwargs)
        self._track(response)
        message = response.choices[0].message
        calls = message.tool_calls or []
        if len(calls) != 1:
            raise ValueError(
                f"benchmark requires exactly one tool call per model round, received {len(calls)}"
            )
        call = calls[0]
        return ModelResponse(
            content=message.content,
            tool_calls=[
                ToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=json.loads(call.function.arguments),
                )
            ],
            raw_response=response,
        )

    def _track(self, response):
        if not response.usage:
            return
        self.total_input_tokens += response.usage.prompt_tokens
        self.total_output_tokens += response.usage.completion_tokens
        self.cost_tracker.add_usage(
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
        )


def _is_gpt5(model_name):
    return model_name.rsplit("/", 1)[-1].startswith("gpt-5")
