use super::*;
use serde_json::{Value, json};
use std::thread;
use std::time::Duration;

const MAX_ATTEMPTS: usize = 3;

impl Bridge {
    pub(super) fn agent_chat(
        &self,
        model: &str,
        messages: Value,
        tools: Value,
        max_completion_tokens: Option<u32>,
        reasoning_effort: Option<&str>,
    ) -> Result<Value, String> {
        if model.trim().is_empty() {
            return Err("agent model is required".into());
        }
        if !messages.is_array() || !tools.is_array() {
            return Err("agent messages and tools must be arrays".into());
        }
        let state = self.state()?;
        let mut body = json!({
            "model": model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "required",
            "max_completion_tokens": max_completion_tokens.unwrap_or(32_768),
        });
        if let Some(effort) = reasoning_effort.filter(|value| !value.trim().is_empty()) {
            body.as_object_mut()
                .expect("agent body is an object")
                .insert("reasoning".into(), json!({"effort": effort}));
        }
        let client = reqwest::blocking::Client::builder()
            .connect_timeout(Duration::from_secs(15))
            .timeout(Duration::from_secs(600))
            .build()
            .map_err(|error| format!("OpenRouter agent client failed: {error}"))?;
        let mut last_error = String::new();

        for attempt in 0..MAX_ATTEMPTS {
            let response = match client
                .post(&state.agent_chat_url)
                .header("Authorization", state.agent_auth.authorization_header())
                .header("Content-Type", "application/json")
                .header("Accept-Encoding", "identity")
                .json(&body)
                .send()
            {
                Ok(response) => response,
                Err(error) => {
                    last_error = format!("OpenRouter agent request failed: {error}");
                    if retry(attempt) {
                        backoff(attempt);
                        continue;
                    }
                    return Err(last_error);
                }
            };
            let status = response.status();
            let bytes = match response.bytes() {
                Ok(bytes) => bytes,
                Err(error) => {
                    last_error = format!("OpenRouter agent response body failed: {error}");
                    if retry(attempt) {
                        backoff(attempt);
                        continue;
                    }
                    return Err(last_error);
                }
            };
            let value = match serde_json::from_slice::<Value>(&bytes) {
                Ok(value) => value,
                Err(error) => {
                    let preview = body_preview(&bytes);
                    last_error = format!(
                        "OpenRouter agent HTTP {status} returned invalid JSON: {error}; body={preview}"
                    );
                    if status.is_success() && retry(attempt) {
                        backoff(attempt);
                        continue;
                    }
                    if transient_status(status) && retry(attempt) {
                        backoff(attempt);
                        continue;
                    }
                    return Err(last_error);
                }
            };
            if !status.is_success() {
                let message = value
                    .pointer("/error/message")
                    .and_then(Value::as_str)
                    .unwrap_or("unknown error");
                last_error = format!("OpenRouter agent HTTP {status}: {message}");
                if transient_status(status) && retry(attempt) {
                    backoff(attempt);
                    continue;
                }
                return Err(last_error);
            }
            match parse_response(value) {
                Ok(parsed) => return Ok(parsed),
                Err(error) => {
                    last_error = error;
                    if retry(attempt) {
                        backoff(attempt);
                        continue;
                    }
                    return Err(last_error);
                }
            }
        }
        Err(last_error)
    }
}

fn parse_response(value: Value) -> Result<Value, String> {
    let message = value
        .pointer("/choices/0/message")
        .ok_or_else(|| "OpenRouter agent response has no choice message".to_string())?;
    let calls = message
        .get("tool_calls")
        .and_then(Value::as_array)
        .ok_or_else(|| "OpenRouter agent response has no tool call".to_string())?;
    if calls.is_empty() {
        return Err("OpenRouter agent response has no tool call".to_string());
    }
    let mut parsed_calls = Vec::with_capacity(calls.len());
    for call in calls {
        let id = required_str(call, "/id", "agent tool call has no id")?;
        let name = required_str(
            call,
            "/function/name",
            "agent tool call has no function name",
        )?;
        let raw_arguments = required_str(
            call,
            "/function/arguments",
            "agent tool call has no function arguments",
        )?;
        let arguments = serde_json::from_str::<Value>(raw_arguments)
            .map_err(|error| format!("agent tool arguments are invalid JSON: {error}"))?;
        parsed_calls.push(json!({"id": id, "name": name, "arguments": arguments}));
    }
    Ok(json!({
        "content": message.get("content").cloned().unwrap_or(Value::Null),
        "toolCalls": parsed_calls,
        "usage": {
            "promptTokens": value.pointer("/usage/prompt_tokens").and_then(Value::as_u64).unwrap_or_default(),
            "completionTokens": value.pointer("/usage/completion_tokens").and_then(Value::as_u64).unwrap_or_default(),
        },
    }))
}

fn required_str<'a>(value: &'a Value, pointer: &str, error: &str) -> Result<&'a str, String> {
    value
        .pointer(pointer)
        .and_then(Value::as_str)
        .ok_or_else(|| error.to_string())
}

fn transient_status(status: reqwest::StatusCode) -> bool {
    matches!(status.as_u16(), 408 | 409 | 429) || status.is_server_error()
}

fn retry(attempt: usize) -> bool {
    attempt + 1 < MAX_ATTEMPTS
}

fn backoff(attempt: usize) {
    thread::sleep(Duration::from_millis(250 * (attempt as u64 + 1)));
}

fn body_preview(bytes: &[u8]) -> String {
    let end = bytes.len().min(512);
    String::from_utf8_lossy(&bytes[..end]).replace(['\r', '\n'], " ")
}
