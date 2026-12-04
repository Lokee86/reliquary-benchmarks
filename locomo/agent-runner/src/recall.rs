use crate::archive::Archive;
use crate::chat::{ChatClient, assistant_message, content};
use anyhow::{Result, anyhow};
use serde_json::{Value, json};

const SYSTEM: &str = "You are a dedicated memory retrieval controller. Find authoritative evidence needed to answer the information need. Use memory_search to locate candidate fragments, reformulating queries when useful. Use memory_read on relevant fragments before relying on details. If a tool returns an error, correct the call and continue rather than giving up. Return a concise evidence packet containing the facts, source node IDs, and any uncertainty. Do not invent evidence and do not answer from general knowledge.";

pub struct RecallResult {
    pub evidence: String,
    pub trace: Vec<Value>,
    pub usage: Vec<Value>,
}

pub fn recall(
    client: &ChatClient,
    archive: &mut Archive,
    model: &str,
    need: &str,
) -> Result<RecallResult> {
    let tools = tools();
    let mut messages = vec![
        json!({"role":"system","content":SYSTEM}),
        json!({"role":"user","content":need}),
    ];
    let mut trace = Vec::new();
    let mut usage = Vec::new();
    for index in 1..=50 {
        let reply = client
            .complete_usable(model, &messages, Some(&tools), 2048, false, 2)
            .map_err(|error| anyhow!("retrieval agent chat failed: {error}"))?;
        usage.push(reply.usage.clone());
        let calls = reply
            .message
            .get("tool_calls")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        messages.push(assistant_message(&reply.message));
        if calls.is_empty() {
            return Ok(RecallResult {
                evidence: content(&reply.message)?,
                trace,
                usage,
            });
        }
        for call in calls {
            let id = call
                .get("id")
                .and_then(Value::as_str)
                .ok_or_else(|| anyhow!("tool call missing id"))?;
            let name = call
                .pointer("/function/name")
                .and_then(Value::as_str)
                .ok_or_else(|| anyhow!("tool call missing function name"))?;
            let args_text = call
                .pointer("/function/arguments")
                .and_then(Value::as_str)
                .unwrap_or("{}");
            let args: Value = match serde_json::from_str(args_text) {
                Ok(value) => value,
                Err(error) => {
                    let result = json!({
                        "error": format!("invalid {name} arguments: {error}"),
                        "retryable": true,
                        "hint": "Issue the tool call again with valid JSON arguments."
                    });
                    trace.push(json!({"index":index,"name":name,"arguments_raw":args_text,"result":result}));
                    messages.push(json!({
                        "role":"tool",
                        "tool_call_id":id,
                        "content":serde_json::to_string(&result)?
                    }));
                    continue;
                }
            };
            let result = match name {
                "memory_search" => match args.get("query").and_then(Value::as_str) {
                    Some(query) => archive.search(query).unwrap_or_else(|error| {
                        json!({
                            "error": error.to_string(),
                            "retryable": true,
                            "hint": "Retry memory_search; reformulate the query if useful."
                        })
                    }),
                    None => json!({
                        "error": "memory_search missing query",
                        "retryable": true
                    }),
                },
                "memory_read" => match args.get("fragment_handle").and_then(Value::as_str) {
                    Some(handle) => archive.read(handle).unwrap_or_else(|error| {
                        json!({
                            "error": error.to_string(),
                            "retryable": true,
                            "hint": "Call memory_search again, then retry memory_read with the returned handle."
                        })
                    }),
                    None => json!({
                        "error": "memory_read missing fragment_handle",
                        "retryable": true
                    }),
                },
                _ => json!({"error": format!("unknown tool {name}"), "retryable": true}),
            };
            trace.push(json!({"index":index,"name":name,"arguments":args,"result":result}));
            messages.push(
                json!({"role":"tool","tool_call_id":id,"content":serde_json::to_string(&result)?}),
            );
        }
    }
    Err(anyhow!("retrieval agent exceeded 50 tool-call rounds"))
}

fn tools() -> Vec<Value> {
    vec![
        json!({"type":"function","function":{"name":"memory_search","description":"Search Reliquary archive fragments. Results are navigational summaries; read relevant fragments for authoritative source turns.","parameters":{"type":"object","additionalProperties":false,"properties":{"query":{"type":"string"}},"required":["query"]}}}),
        json!({"type":"function","function":{"name":"memory_read","description":"Read authoritative source turns from a fragment returned by memory_search. Copy fragment_handle exactly from a memory_search result.","parameters":{"type":"object","additionalProperties":false,"properties":{"fragment_handle":{"type":"string"}},"required":["fragment_handle"]}}}),
    ]
}
