mod agent;
mod context;
mod echo;
mod lifecycle;
mod retrieval;

use crate::protocol::Command;
use reliquary_memory::{
    EpisodePolicy, ModelRequestAuth, ReliquaryRuntimeHost, ReliquaryRuntimeRoutes,
};
use serde_json::{Value, json};
use std::collections::HashMap;

#[derive(Default)]
pub struct Bridge {
    runtime: Option<RuntimeState>,
}

pub(super) struct RuntimeState {
    pub(super) host: ReliquaryRuntimeHost,
    pub(super) routes: ReliquaryRuntimeRoutes,
    pub(super) policy: EpisodePolicy,
    pub(super) leaves: HashMap<String, String>,
    pub(super) agent_auth: ModelRequestAuth,
    pub(super) agent_chat_url: String,
}

impl Bridge {
    pub fn execute(&mut self, command: Command) -> Result<Value, String> {
        match command {
            Command::Ping => Ok(json!({"protocol": 1})),
            Command::AgentChat {
                model,
                messages,
                tools,
                max_completion_tokens,
                reasoning_effort,
            } => self.agent_chat(
                &model,
                messages,
                tools,
                max_completion_tokens,
                reasoning_effort.as_deref(),
            ),
            Command::Init {
                config_path,
                rel_path,
                phy_path,
            } => self.init(&config_path, &rel_path, &phy_path),
            Command::OpenSession {
                session_id,
                resume_from,
            } => self.open_session(session_id, resume_from),
            Command::AppendMessage {
                session_id,
                message_id,
                role,
                content,
                timestamp_ns,
            } => self.append_message(&session_id, message_id, &role, &content, timestamp_ns),
            Command::PutEcho {
                conversation_id,
                message_id,
                sequence,
                kind,
                content,
                model_round,
                correlation_id,
                name,
                timestamp_ns,
            } => self.put_echo(
                conversation_id,
                message_id,
                sequence,
                &kind,
                content,
                model_round,
                correlation_id,
                name,
                timestamp_ns,
            ),
            Command::FinalizeExplicit { session_id } => self.finalize_explicit(&session_id),
            Command::BackgroundStatus => self.background_status(),
            Command::MemorySearch {
                query,
                limit,
                depth,
            } => self.memory_search(&query, limit, depth),
            Command::MemoryProvenance { memory_id } => self.memory_provenance(&memory_id),
            Command::ArchiveSearch { query, limit } => self.archive_search(&query, limit),
            Command::LiveTranscriptSearch {
                session_id,
                query,
                limit,
            } => self.live_transcript_search(&session_id, &query, limit),
            Command::EchoRead {
                owner_id,
                conversation_id,
                start_message_id,
                end_message_id,
            } => self.echo_read(
                &owner_id,
                &conversation_id,
                &start_message_id,
                &end_message_id,
            ),
            Command::EchoEvents {
                conversation_id,
                message_id,
            } => self.echo_events(&conversation_id, &message_id),
            Command::Transcript { session_id } => self.transcript(&session_id),
            Command::ContextRequest { session_id } => self.context_request(&session_id),
            Command::CompactionPlan {
                session_id,
                context_limit,
                resume_pending,
                trigger_percent,
            } => self.compaction_plan(&session_id, context_limit, resume_pending, trigger_percent),
            Command::CommitCompaction {
                session_id,
                through_message_id,
                summary,
                context_limit,
            } => self.commit_compaction(&session_id, through_message_id, summary, context_limit),
            Command::CloseSession { session_id } => self.close_session(&session_id),
            Command::Shutdown => Ok(json!({"shutdown": true})),
        }
    }

    pub(super) fn state(&self) -> Result<&RuntimeState, String> {
        self.runtime
            .as_ref()
            .ok_or_else(|| "bridge is not initialized".into())
    }

    pub(super) fn state_mut(&mut self) -> Result<&mut RuntimeState, String> {
        self.runtime
            .as_mut()
            .ok_or_else(|| "bridge is not initialized".into())
    }
}
