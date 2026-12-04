use anyhow::{Result, anyhow};
use reqwest::blocking::Client;
use reqwest::header::{AUTHORIZATION, CONTENT_TYPE};
use serde_json::{Value, json};
use std::thread;
use std::time::Duration;

pub struct ChatClient {
    client: Client,
    auth: String,
    url: String,
}
pub struct Reply {
    pub message: Value,
    pub usage: Value,
}

impl ChatClient {
    pub fn new(auth: String, url: String) -> Result<Self> {
        Ok(Self {
            client: Client::builder()
                .timeout(Duration::from_secs(240))
                .build()?,
            auth,
            url,
        })
    }

    pub fn complete_usable(
        &self,
        model: &str,
        messages: &[Value],
        tools: Option<&[Value]>,
        max_tokens: usize,
        reasoning: bool,
        empty_attempts: usize,
    ) -> Result<Reply> {
        let attempts = empty_attempts.max(1);
        let mut attempt_messages = messages.to_vec();
        for attempt in 0..attempts {
            let reply = self.complete(model, &attempt_messages, tools, max_tokens, reasoning)?;
            let has_content = reply
                .message
                .get("content")
                .and_then(Value::as_str)
                .map(str::trim)
                .is_some_and(|value| !value.is_empty());
            let has_calls = reply
                .message
                .get("tool_calls")
                .and_then(Value::as_array)
                .is_some_and(|calls| !calls.is_empty());
            if has_content || has_calls {
                return Ok(reply);
            }
            if attempt + 1 < attempts {
                attempt_messages.push(json!({
                    "role":"user",
                    "content":"Continue. Return the required tool call or a usable response."
                }));
                thread::sleep(Duration::from_millis(250));
            }
        }
        Err(anyhow!(
            "model returned neither usable content nor tool calls after {attempts} attempts"
        ))
    }

    pub fn complete(
        &self,
        model: &str,
        messages: &[Value],
        tools: Option<&[Value]>,
        max_tokens: usize,
        reasoning: bool,
    ) -> Result<Reply> {
        let mut body =
            json!({"model":model,"temperature":0,"messages":messages,"max_tokens":max_tokens});
        if let Some(tools) = tools {
            body["tools"] = json!(tools);
            body["tool_choice"] = json!("auto");
        }
        if reasoning {
            body["reasoning"] = json!({"effort":"high"});
        }
        let mut last = String::new();
        for attempt in 0..=5 {
            match self
                .client
                .post(&self.url)
                .header(AUTHORIZATION, &self.auth)
                .header(CONTENT_TYPE, "application/json")
                .json(&body)
                .send()
            {
                Ok(response) => {
                    let status = response.status();
                    let bytes = response
                        .bytes()
                        .map_err(|e| anyhow!("chat response body: {e}"))?;
                    if status.is_success() {
                        let value: Value = serde_json::from_slice(&bytes)
                            .map_err(|e| anyhow!("chat response JSON: {e}"))?;
                        let message = value
                            .pointer("/choices/0/message")
                            .cloned()
                            .ok_or_else(|| anyhow!("chat response missing choices[0].message"))?;
                        return Ok(Reply {
                            message,
                            usage: value.get("usage").cloned().unwrap_or(Value::Null),
                        });
                    }
                    last = format!(
                        "HTTP {status}: {}",
                        truncate(&String::from_utf8_lossy(&bytes), 1200)
                    );
                    if !matches!(status.as_u16(), 408 | 409 | 429 | 500 | 502 | 503 | 504) {
                        break;
                    }
                }
                Err(error) => last = error.to_string(),
            }
            if attempt < 5 {
                thread::sleep(Duration::from_secs(1u64 << attempt.min(4)));
            }
        }
        Err(anyhow!("chat request failed after retries: {last}"))
    }
}

pub fn assistant_message(reply: &Value) -> Value {
    let mut message =
        json!({"role":"assistant","content":reply.get("content").cloned().unwrap_or(Value::Null)});
    if let Some(calls) = reply.get("tool_calls") {
        message["tool_calls"] = calls.clone();
    }
    message
}

pub fn content(reply: &Value) -> Result<String> {
    reply
        .get("content")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .map(str::to_owned)
        .ok_or_else(|| anyhow!("model returned neither usable content nor tool calls"))
}

fn truncate(value: &str, max: usize) -> &str {
    value.get(..value.len().min(max)).unwrap_or(value)
}
