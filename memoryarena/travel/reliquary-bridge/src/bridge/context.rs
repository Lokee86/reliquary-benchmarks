use super::*;
use crate::context_ops::{checkpoint_for_view, context_view};
use serde_json::json;
use warlock_context::{
    ContextMessage, ContextRole, ContextTokenCounter, DEFAULT_COMPACTION_TRIGGER_PERCENT,
};

impl Bridge {
    pub(super) fn transcript(&self, session_id: &str) -> Result<Value, String> {
        let state = self.state()?;
        let leaf = state
            .leaves
            .get(session_id)
            .ok_or_else(|| "session has no durable leaf".to_string())?;
        let turns = state
            .host
            .conversation_transcript(session_id, leaf)
            .map_err(|error| error.to_string())?;
        Ok(json!({
            "leafMessageId": leaf,
            "turns": turns.into_iter().map(|turn| json!({
                "messageId": turn.message_id,
                "role": turn.role,
                "timestampNs": turn.timestamp_ns.to_string(),
                "content": turn.content,
                "status": format!("{:?}", turn.status).to_lowercase(),
            })).collect::<Vec<_>>()
        }))
    }

    pub(super) fn context_request(&self, session_id: &str) -> Result<Value, String> {
        let state = self.state()?;
        let leaf = state
            .leaves
            .get(session_id)
            .ok_or_else(|| "session has no durable leaf".to_string())?;
        let view = context_view(&state.host, session_id, leaf)?;
        let checkpoint = checkpoint_for_view(&state.host, session_id, &view)?;
        let messages = warlock_context::request_messages(&view, checkpoint.as_ref());
        Ok(json!({
            "checkpoint": checkpoint.as_ref().map(|value| json!({
                "throughMessageId": value.through_message_id,
                "summary": value.summary,
            })),
            "messages": messages.into_iter().map(context_message).collect::<Vec<_>>()
        }))
    }

    pub(super) fn compaction_plan(
        &self,
        session_id: &str,
        context_limit: u64,
        resume_pending: bool,
        trigger_percent: Option<u8>,
    ) -> Result<Value, String> {
        let trigger = trigger_percent.unwrap_or(DEFAULT_COMPACTION_TRIGGER_PERCENT);
        if !(1..=95).contains(&trigger) {
            return Err("compaction trigger percent must be between 1 and 95".into());
        }
        let state = self.state()?;
        let leaf = state
            .leaves
            .get(session_id)
            .ok_or_else(|| "session has no durable leaf".to_string())?;
        let view = context_view(&state.host, session_id, leaf)?;
        let checkpoint = checkpoint_for_view(&state.host, session_id, &view)?;
        let counter = BridgeTokenCounter;
        let budget = warlock_context::compaction_budget(context_limit, trigger)
            .map_err(|error| error.to_string())?;
        let current_tokens = warlock_context::request_messages(&view, checkpoint.as_ref())
            .iter()
            .fold(0_u64, |sum, message| {
                sum.saturating_add(counter.count_message(message))
            });
        let current_tokens = if resume_pending {
            current_tokens.max(budget.trigger_tokens)
        } else {
            current_tokens
        };
        let plan = warlock_context::plan_session_compaction(
            &view,
            checkpoint.as_ref(),
            current_tokens,
            budget,
            &counter,
        )
        .map_err(|error| error.to_string())?;
        Ok(match plan {
            Some(plan) => json!({
                "needed": true,
                "throughMessageId": plan.through_message_id,
                "instructions": plan.instructions,
                "summaryTokenLimit": plan.summary_token_limit,
                "messages": plan.messages.into_iter().map(context_message).collect::<Vec<_>>()
            }),
            None => json!({"needed": false}),
        })
    }

    pub(super) fn commit_compaction(
        &self,
        session_id: &str,
        through_message_id: String,
        summary: String,
        context_limit: u64,
    ) -> Result<Value, String> {
        let state = self.state()?;
        let view = {
            let leaf = state
                .leaves
                .get(session_id)
                .ok_or_else(|| "session has no durable leaf".to_string())?;
            context_view(&state.host, session_id, leaf)?
        };
        let checkpoint = checkpoint_for_view(&state.host, session_id, &view)?;
        let summary =
            warlock_context::normalize_summary(summary, context_limit, &BridgeTokenCounter)?;
        let record = state
            .host
            .put_conversation_compaction(
                session_id.to_owned(),
                through_message_id.clone(),
                summary,
                checkpoint
                    .as_ref()
                    .map(|value| value.through_message_id.as_str()),
            )
            .map_err(|error| error.to_string())?;
        Ok(json!({
            "throughMessageId": through_message_id,
            "generation": record.generation,
        }))
    }
}

fn context_message(message: warlock_context::ContextMessage) -> Value {
    json!({
        "role": match message.role {
            ContextRole::User => "user",
            ContextRole::Assistant => "assistant",
        },
        "content": message.content,
    })
}

struct BridgeTokenCounter;

impl ContextTokenCounter for BridgeTokenCounter {
    fn count_text(&self, text: &str) -> u64 {
        u64::try_from(text.len()).unwrap_or(u64::MAX)
    }

    fn count_message(&self, message: &ContextMessage) -> u64 {
        self.count_text(&message.content).saturating_add(8)
    }
}
