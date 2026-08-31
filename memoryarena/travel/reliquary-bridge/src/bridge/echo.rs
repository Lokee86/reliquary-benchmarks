use super::lifecycle::now_ns;
use super::*;
use reliquary_memory::{EchoEvent, EchoEventKind};
use serde_json::json;

impl Bridge {
    #[allow(clippy::too_many_arguments)]
    pub(super) fn put_echo(
        &self,
        conversation_id: String,
        message_id: String,
        sequence: u64,
        kind: &str,
        content: String,
        model_round: Option<u32>,
        correlation_id: Option<String>,
        name: Option<String>,
        timestamp_ns: Option<i64>,
    ) -> Result<Value, String> {
        let event = EchoEvent {
            conversation_id,
            message_id,
            sequence,
            timestamp_ns: timestamp_ns.unwrap_or(now_ns()?),
            model_round,
            kind: echo_kind(kind)?,
            correlation_id,
            name,
            content,
        };
        let changed = self
            .state()?
            .host
            .put_echo_event(event)
            .map_err(|error| error.to_string())?;
        Ok(json!({"changed": changed}))
    }

    pub(super) fn echo_read(
        &self,
        owner_id: &str,
        conversation_id: &str,
        start_message_id: &str,
        end_message_id: &str,
    ) -> Result<Value, String> {
        let state = self.state()?;
        let actual_owner = state
            .host
            .owner_id()
            .map_err(|error| error.to_string())?
            .ok_or_else(|| "Reliquary has no owner identity".to_string())?;
        if owner_id != actual_owner {
            return Err("Echo source owner is not the benchmark Reliquary".into());
        }
        let turns = state
            .host
            .conversation_transcript(conversation_id, end_message_id)
            .map_err(|error| error.to_string())?;
        let start = turns
            .iter()
            .position(|turn| turn.message_id == start_message_id)
            .ok_or_else(|| {
                "Echo source start is not on the returned transcript path".to_string()
            })?;
        if turns.last().map(|turn| turn.message_id.as_str()) != Some(end_message_id) {
            return Err("Echo source end is not the requested transcript leaf".into());
        }
        let mut echo_turns = Vec::new();
        for turn in &turns[start..] {
            let events = state
                .host
                .echo_events(conversation_id, &turn.message_id)
                .map_err(|error| error.to_string())?;
            if !events.is_empty() {
                echo_turns.push(json!({
                    "messageId": turn.message_id,
                    "events": events.into_iter().map(echo_event).collect::<Vec<_>>(),
                }));
            }
        }
        Ok(json!({
            "source": {
                "ownerId": owner_id,
                "conversationId": conversation_id,
                "startMessageId": start_message_id,
                "endMessageId": end_message_id,
            },
            "turns": echo_turns,
        }))
    }

    pub(super) fn echo_events(
        &self,
        conversation_id: &str,
        message_id: &str,
    ) -> Result<Value, String> {
        let events = self
            .state()?
            .host
            .echo_events(conversation_id, message_id)
            .map_err(|error| error.to_string())?;
        Ok(json!({
            "events": events.into_iter().map(echo_event).collect::<Vec<_>>()
        }))
    }
}

fn echo_event(event: EchoEvent) -> Value {
    json!({
        "sequence": event.sequence,
        "timestampNs": event.timestamp_ns.to_string(),
        "modelRound": event.model_round,
        "kind": format_echo_kind(event.kind),
        "correlationId": event.correlation_id,
        "name": event.name,
        "content": event.content,
    })
}

fn echo_kind(value: &str) -> Result<EchoEventKind, String> {
    match value {
        "reasoning_summary" => Ok(EchoEventKind::ReasoningSummary),
        "commentary" => Ok(EchoEventKind::Commentary),
        "reasoning_trace" => Ok(EchoEventKind::ReasoningTrace),
        "tool_call" => Ok(EchoEventKind::ToolCall),
        "tool_result" => Ok(EchoEventKind::ToolResult),
        "activity_started" => Ok(EchoEventKind::ActivityStarted),
        "activity_completed" => Ok(EchoEventKind::ActivityCompleted),
        "activity_failed" => Ok(EchoEventKind::ActivityFailed),
        _ => Err(format!("unsupported Echo event kind '{value}'")),
    }
}

fn format_echo_kind(kind: EchoEventKind) -> &'static str {
    match kind {
        EchoEventKind::ReasoningSummary => "reasoning_summary",
        EchoEventKind::Commentary => "commentary",
        EchoEventKind::ReasoningTrace => "reasoning_trace",
        EchoEventKind::ToolCall => "tool_call",
        EchoEventKind::ToolResult => "tool_result",
        EchoEventKind::ActivityStarted => "activity_started",
        EchoEventKind::ActivityCompleted => "activity_completed",
        EchoEventKind::ActivityFailed => "activity_failed",
    }
}
