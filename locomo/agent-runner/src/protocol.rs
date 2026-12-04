use crate::archive::Archive;
use crate::chat::{ChatClient, assistant_message, content};
use crate::recall::recall;
use crate::types::{Args, Question};
use anyhow::{Result, anyhow};
use reliquary_memory::{
    GeneralModelEndpoint, ModelProvider, ModelSwitchboard, ModelSwitchboardConfig, ReliquaryConfig,
};
use serde_json::{Value, json};

const CHAT_URL: &str = "https://openrouter.ai/api/v1/chat/completions";
const READER_SYSTEM: &str = "Use memory_recall before answering anything that could depend on stored conversation history. Treat returned evidence as authoritative and do not invent unavailable details. For temporal questions, use the conversation date as context to resolve relative expressions such as yesterday, last week, or next month; answer the date of the event actually asked about, not automatically the conversation date. After recalling enough evidence, output ONLY the short answer phrase requested by the benchmark. Use exact words from the conversation whenever possible. Never explain, justify, hedge, add parentheses, give alternatives, or repeat the question. If the information is not established, output exactly: No information available.";

pub fn chat_client(args: &Args) -> Result<ChatClient> {
    let config = ReliquaryConfig::open(&args.config)?;
    let embedding = config
        .models
        .embedding
        .as_ref()
        .ok_or_else(|| anyhow!("embedding route is not configured"))?;
    if !embedding
        .url
        .as_deref()
        .unwrap_or("")
        .contains("openrouter.ai")
    {
        return Err(anyhow!("embedding credential is not an OpenRouter route"));
    }
    let route = GeneralModelEndpoint {
        provider: ModelProvider::OpenAiReady,
        model: "credential-probe".into(),
        url: Some(CHAT_URL.into()),
        credential_id: embedding.credential_id.clone(),
        reasoning_effort: None,
    };
    let switchboard = ModelSwitchboard::new(
        ModelSwitchboardConfig {
            general: Some(route),
            insomnia: None,
            embedding: None,
        },
        config.credentials,
    )?;
    let auth = switchboard
        .general_auth()
        .ok_or_else(|| anyhow!("OpenRouter auth unavailable"))?
        .authorization_header()
        .to_owned();
    ChatClient::new(auth, CHAT_URL.into())
}

pub fn benchmark_question(question: &Question) -> String {
    match question.category {
        2 => format!(
            "{} Use DATE of CONVERSATION to answer with an approximate date.",
            question.question
        ),
        5 if question.question_index % 2 == 0 => format!(
            "{} Select the correct answer: (a) Not mentioned in the conversation (b) {}. Reply with the selected answer text, not the option letter.",
            question.question, question.answer
        ),
        5 => format!(
            "{} Select the correct answer: (a) {} (b) Not mentioned in the conversation. Reply with the selected answer text, not the option letter.",
            question.question, question.answer
        ),
        _ => question.question.clone(),
    }
}

pub fn answer(
    client: &ChatClient,
    archive: &mut Archive,
    args: &Args,
    question: &str,
) -> Result<(String, Vec<Value>, Vec<Value>)> {
    let tools = vec![
        json!({"type":"function","function":{"name":"memory_recall","description":"Retrieve memories relevant to an information need. A dedicated retrieval agent searches and reads Reliquary, then returns source-grounded evidence for you to reason over.","parameters":{"type":"object","additionalProperties":false,"properties":{"query":{"type":"string","description":"the complete memory information need to retrieve"}},"required":["query"]}}}),
    ];
    let mut messages = vec![
        json!({"role":"system","content":READER_SYSTEM}),
        json!({"role":"user","content":question}),
    ];
    let mut calls_out = Vec::new();
    let mut usage = Vec::new();
    for index in 1..=8 {
        let reader_budget = if calls_out.is_empty() { 256 } else { 64 };
        let reply = client
            .complete_usable(
                &args.reader,
                &messages,
                Some(&tools),
                reader_budget,
                true,
                3,
            )
            .map_err(|error| anyhow!("reader chat failed: {error}"))?;
        usage.push(json!({"stage":"reader","usage":reply.usage}));
        let calls = reply
            .message
            .get("tool_calls")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        messages.push(assistant_message(&reply.message));
        if calls.is_empty() {
            if calls_out.is_empty() {
                messages.push(json!({
                    "role":"user",
                    "content":"Call memory_recall before answering."
                }));
                continue;
            }
            return Ok((content(&reply.message)?, calls_out, usage));
        }
        for call in calls {
            let id = call
                .get("id")
                .and_then(Value::as_str)
                .ok_or_else(|| anyhow!("memory_recall missing call id"))?;
            let name = call
                .pointer("/function/name")
                .and_then(Value::as_str)
                .unwrap_or("");
            if name != "memory_recall" {
                return Err(anyhow!("reader requested unknown tool {name}"));
            }
            let raw = call
                .pointer("/function/arguments")
                .and_then(Value::as_str)
                .unwrap_or("{}");
            let parsed: Value = match serde_json::from_str(raw) {
                Ok(value) => value,
                Err(error) => {
                    messages.push(json!({
                        "role":"tool",
                        "tool_call_id":id,
                        "content":serde_json::to_string(&json!({
                            "error": format!("invalid memory_recall arguments: {error}"),
                            "retryable": true,
                            "hint": "Issue memory_recall again with valid JSON arguments."
                        }))?
                    }));
                    continue;
                }
            };
            let Some(need) = parsed.get("query").and_then(Value::as_str) else {
                messages.push(json!({
                    "role":"tool",
                    "tool_call_id":id,
                    "content":serde_json::to_string(&json!({
                        "error": "memory_recall missing query",
                        "retryable": true
                    }))?
                }));
                continue;
            };
            let result = recall(client, archive, &args.retriever, need)?;
            usage.extend(
                result
                    .usage
                    .iter()
                    .cloned()
                    .map(|item| json!({"stage":"retrieval_agent","usage":item})),
            );
            calls_out.push(json!({"index":index,"query":need,"evidence":result.evidence,"nested_tool_calls":result.trace}));
            messages.push(json!({"role":"tool","tool_call_id":id,"content":result.evidence}));
        }
    }
    Err(anyhow!("reader exceeded 8 memory_recall rounds"))
}
