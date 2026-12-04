use super::*;
use crate::views;
use reliquary_memory::{
    ConfiguredRuntime, Cva, EpisodePolicy, InsomniaWorkerConfig, InteractionRole,
    InteractionRuntime, ModelSwitchboard, Phylactery, ReliquaryConfig, ReliquaryRuntimeHost,
};
use serde_json::json;
use std::collections::HashMap;
use std::fs;
use std::path::Path;
use std::time::{SystemTime, UNIX_EPOCH};
use uuid::Uuid;

impl Bridge {
    pub(super) fn init(
        &mut self,
        config_path: &str,
        rel_path: &str,
        phy_path: &str,
    ) -> Result<Value, String> {
        if self.runtime.is_some() {
            return Err("bridge is already initialized".into());
        }
        ensure_parent(rel_path)?;
        ensure_parent(phy_path)?;
        let rel_exists = Path::new(rel_path).exists();
        let phy_exists = Path::new(phy_path).exists();
        if rel_exists != phy_exists {
            return Err("benchmark REL/PHY must either both exist or both be absent".into());
        }
        let config =
            ReliquaryConfig::open(Path::new(config_path)).map_err(|error| error.to_string())?;
        let embedding = config.models.embedding.as_ref().ok_or_else(|| {
            "benchmark agent requires the configured OpenRouter embedding route".to_string()
        })?;
        let agent_chat_url = agent_chat_url(
            embedding
                .url
                .as_deref()
                .ok_or_else(|| "configured embedding route has no URL".to_string())?,
        )?;
        let switchboard = ModelSwitchboard::new(config.models.clone(), config.credentials.clone())
            .map_err(|error| error.to_string())?;
        let agent_auth = switchboard
            .embedding_auth()
            .ok_or_else(|| "configured embedding route has no API-key auth".to_string())?;
        let configured =
            ConfiguredRuntime::open(Path::new(config_path)).map_err(|error| error.to_string())?;
        let routes = configured
            .runtime_routes()
            .map_err(|error| error.to_string())?;
        let rel = if rel_exists {
            Cva::open_project(rel_path).map_err(|error| error.to_string())?
        } else {
            Cva::create_project(rel_path).map_err(|error| error.to_string())?
        };
        let conversations = rel
            .conversation_summaries()
            .into_iter()
            .map(|summary| {
                json!({
                    "conversationId": summary.conversation_id,
                    "leafNodeIds": summary.leaf_node_ids,
                    "turnCount": summary.turn_count,
                    "latestTimestampNs": summary.latest_timestamp_ns,
                })
            })
            .collect::<Vec<_>>();
        let phy = if phy_exists {
            Phylactery::open(phy_path).map_err(|error| error.to_string())?
        } else {
            Phylactery::create(phy_path).map_err(|error| error.to_string())?
        };
        let policy = EpisodePolicy::default();
        let host = ReliquaryRuntimeHost::start_with_phylactery(
            InteractionRuntime::new(rel),
            phy,
            routes.clone(),
            InsomniaWorkerConfig::default(),
            policy,
        );
        let rel_owner = host.owner_id().map_err(|error| error.to_string())?;
        let phy_owner = host
            .phylactery_owner_id()
            .map_err(|error| error.to_string())?;
        self.runtime = Some(RuntimeState {
            host,
            routes,
            policy,
            leaves: HashMap::new(),
            agent_auth,
            agent_chat_url,
        });
        Ok(json!({
            "relPath": rel_path,
            "phyPath": phy_path,
            "relOwnerId": rel_owner,
            "phyOwnerId": phy_owner,
            "resumed": rel_exists,
            "conversations": conversations,
        }))
    }

    pub(super) fn open_session(
        &mut self,
        session_id: String,
        resume_from: Option<String>,
    ) -> Result<Value, String> {
        let state = self.state_mut()?;
        let session = state
            .host
            .open_session(session_id.clone(), resume_from)
            .map_err(|error| error.to_string())?;
        if let Some(leaf) = session.leaf_message_id.clone() {
            state.leaves.insert(session_id.clone(), leaf);
        }
        Ok(json!({
            "sessionId": session_id,
            "leafMessageId": session.leaf_message_id,
        }))
    }

    pub(super) fn append_message(
        &mut self,
        session_id: &str,
        message_id: Option<String>,
        role: &str,
        content: &str,
        timestamp_ns: Option<i64>,
    ) -> Result<Value, String> {
        if content.trim().is_empty() {
            return Err("message content is required".into());
        }
        let timestamp = timestamp_ns.unwrap_or(now_ns()?);
        let message_id = message_id.unwrap_or_else(|| Uuid::new_v4().to_string());
        let role = match role {
            "user" => InteractionRole::User,
            "assistant" => InteractionRole::Agent,
            _ => return Err("role must be 'user' or 'assistant'".into()),
        };
        let state = self.state_mut()?;
        state
            .host
            .begin_message(session_id, message_id.clone(), role, timestamp)
            .map_err(|error| error.to_string())?;
        state
            .host
            .append_text(session_id, &message_id, content)
            .map_err(|error| error.to_string())?;
        let completion = state
            .host
            .complete_live_message(session_id, &message_id, state.policy, timestamp)
            .map_err(|error| error.to_string())?;
        if let Err(error) = completion.scheduling {
            return Err(error.to_string());
        }
        let leaf = completion.receipt.turn.node.id;
        state.leaves.insert(session_id.to_owned(), leaf.clone());
        Ok(json!({
            "messageId": message_id,
            "leafMessageId": leaf,
            "archiveVersion": completion.receipt.archive_version,
        }))
    }

    pub(super) fn finalize_explicit(&self, session_id: &str) -> Result<Value, String> {
        let result = self
            .state()?
            .host
            .finalize_explicit_session(session_id, now_ns()?)
            .map_err(|error| error.to_string())?;
        Ok(json!({
            "episodes": result.episodes.created.len(),
            "queued": result.queued.len(),
        }))
    }

    pub(super) fn background_status(&self) -> Result<Value, String> {
        self.state()?
            .host
            .background_status()
            .map(views::background_status)
            .map_err(|error| error.to_string())
    }

    pub(super) fn close_session(&mut self, session_id: &str) -> Result<Value, String> {
        let state = self.state_mut()?;
        let session = state
            .host
            .close_session(session_id)
            .map_err(|error| error.to_string())?;
        state.leaves.remove(session_id);
        Ok(json!({
            "sessionId": session.session_id,
            "leafMessageId": session.leaf_message_id,
        }))
    }
}

pub(super) fn now_ns() -> Result<i64, String> {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| error.to_string())?
        .as_nanos();
    i64::try_from(nanos).map_err(|_| "system timestamp exceeds i64 nanoseconds".into())
}

fn agent_chat_url(embedding_url: &str) -> Result<String, String> {
    let trimmed = embedding_url.trim().trim_end_matches('/');
    if trimmed.is_empty() {
        return Err("configured embedding URL is empty".into());
    }
    let base = trimmed.strip_suffix("/embeddings").unwrap_or(trimmed);
    Ok(format!("{base}/chat/completions"))
}

fn ensure_parent(path: &str) -> Result<(), String> {
    if let Some(parent) = Path::new(path).parent() {
        fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    }
    Ok(())
}
