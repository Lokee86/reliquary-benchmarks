use super::*;
use crate::views;
use reliquary_memory::{
    EmbeddingMode, MAX_ARCHIVE_SEARCH_RESULTS, MAX_MEMORY_SEARCH_QUERY_BYTES, MemoryId,
    MemoryRetrievalConfig,
};
use serde_json::json;
use std::collections::HashMap;

const DEFAULT_MEMORY_SEARCH_RESULTS: usize = 5;
const MAX_MEMORY_SEARCH_RESULTS: usize = 10;
const DEFAULT_MEMORY_SEARCH_DEPTH: usize = 3;
const MAX_MEMORY_SEARCH_DEPTH: usize = 8;

impl Bridge {
    pub(super) fn memory_search(
        &self,
        query: &str,
        limit: Option<usize>,
        depth: Option<usize>,
    ) -> Result<Value, String> {
        let query = query.trim();
        if query.is_empty() || query.len() > MAX_MEMORY_SEARCH_QUERY_BYTES {
            return Err(format!(
                "memory search requires a query of at most {MAX_MEMORY_SEARCH_QUERY_BYTES} bytes"
            ));
        }
        let limit = limit.unwrap_or(DEFAULT_MEMORY_SEARCH_RESULTS);
        if !(1..=MAX_MEMORY_SEARCH_RESULTS).contains(&limit) {
            return Err(format!(
                "memory search limit must be between 1 and {MAX_MEMORY_SEARCH_RESULTS}"
            ));
        }
        let depth = depth.unwrap_or(DEFAULT_MEMORY_SEARCH_DEPTH);
        if !(1..=MAX_MEMORY_SEARCH_DEPTH).contains(&depth) {
            return Err(format!(
                "memory search depth must be between 1 and {MAX_MEMORY_SEARCH_DEPTH}"
            ));
        }
        let state = self.state()?;
        let endpoint = state
            .routes
            .embedding()
            .ok_or_else(|| "memory search requires an embedding route".to_string())?;
        let vector = endpoint
            .embed(EmbeddingMode::Query, &[query.to_owned()])
            .map_err(|error| error.to_string())?
            .into_iter()
            .next()
            .ok_or_else(|| "embedding route returned no query vector".to_string())?;
        let config = MemoryRetrievalConfig {
            max_depth: depth,
            ..MemoryRetrievalConfig::default()
        };
        let rel_owner = state
            .host
            .owner_id()
            .map_err(|error| error.to_string())?
            .unwrap_or_else(|| "reliquary".into());
        let phy_owner = state
            .host
            .phylactery_owner_id()
            .map_err(|error| error.to_string())?;
        let rel = state.host.retrieve_reliquary_memories(&vector, config);
        let phy = state.host.retrieve_phylactery_memories(&vector, config);
        let mut owners = vec![match rel {
            Ok(lane) => views::memory_lane(lane, limit, "project"),
            Err(error) => views::memory_lane_error(rel_owner, "project", error.to_string()),
        }];
        if let Some(owner_id) = phy_owner {
            owners.push(match phy {
                Ok(Some(lane)) => views::memory_lane(lane, limit, "user"),
                Ok(None) => {
                    views::memory_lane_error(owner_id, "user", "Phylactery is not attached".into())
                }
                Err(error) => views::memory_lane_error(owner_id, "user", error.to_string()),
            });
        }
        Ok(json!({"owners": owners, "traversalDepth": depth}))
    }

    pub(super) fn memory_provenance(&self, memory_id: &str) -> Result<Value, String> {
        let state = self.state()?;
        let owner_id = state
            .host
            .owner_id()
            .map_err(|error| error.to_string())?
            .ok_or_else(|| "Reliquary has no owner identity".to_string())?;
        let value = state
            .host
            .read_reliquary_memory_provenance(parse_memory_id(memory_id)?)
            .map_err(|error| error.to_string())?;
        Ok(views::provenance(owner_id, value))
    }

    pub(super) fn archive_search(
        &self,
        query: &str,
        limit: Option<usize>,
    ) -> Result<Value, String> {
        let limit = limit.unwrap_or(DEFAULT_MEMORY_SEARCH_RESULTS);
        if !(1..=MAX_ARCHIVE_SEARCH_RESULTS).contains(&limit) {
            return Err(format!(
                "archive search limit must be between 1 and {MAX_ARCHIVE_SEARCH_RESULTS}"
            ));
        }
        let state = self.state()?;
        let owner_id = state
            .host
            .owner_id()
            .map_err(|error| error.to_string())?
            .ok_or_else(|| "Reliquary has no owner identity".to_string())?;
        let summaries = state
            .host
            .conversation_summaries()
            .map_err(|error| error.to_string())?;
        let mut unique = HashMap::new();
        for summary in summaries {
            for leaf in summary.leaf_node_ids {
                let hits = state
                    .host
                    .search_conversation_branch(&summary.conversation_id, &leaf, query, limit)
                    .map_err(|error| error.to_string())?;
                for hit in hits {
                    let key = (
                        hit.fragment.conversation_id.clone(),
                        hit.fragment.start_node_id.clone(),
                        hit.fragment.end_node_id.clone(),
                    );
                    unique.entry(key).or_insert(hit);
                }
            }
        }
        let mut hits = unique.into_values().collect::<Vec<_>>();
        hits.sort_by(|left, right| {
            right
                .score
                .total_cmp(&left.score)
                .then_with(|| {
                    left.fragment
                        .conversation_id
                        .cmp(&right.fragment.conversation_id)
                })
                .then_with(|| {
                    left.fragment
                        .start_node_id
                        .cmp(&right.fragment.start_node_id)
                })
                .then_with(|| left.fragment.end_node_id.cmp(&right.fragment.end_node_id))
        });
        hits.truncate(limit);
        Ok(json!({
            "ownerId": owner_id,
            "items": hits.into_iter().map(|hit| source_hit(
                &owner_id,
                hit.fragment.conversation_id,
                hit.fragment.start_node_id,
                hit.fragment.end_node_id,
                hit.text,
                hit.score,
            )).collect::<Vec<_>>(),
        }))
    }

    pub(super) fn live_transcript_search(
        &self,
        session_id: &str,
        query: &str,
        limit: Option<usize>,
    ) -> Result<Value, String> {
        let query = query.trim();
        if query.is_empty() || query.len() > 512 {
            return Err("live transcript search requires a query of at most 512 bytes".into());
        }
        let limit = limit.unwrap_or(DEFAULT_MEMORY_SEARCH_RESULTS);
        if !(1..=10).contains(&limit) {
            return Err("live transcript search limit must be between 1 and 10".into());
        }
        let state = self.state()?;
        let owner_id = state
            .host
            .owner_id()
            .map_err(|error| error.to_string())?
            .ok_or_else(|| "Reliquary has no owner identity".to_string())?;
        let hits = state
            .host
            .search_open_session(session_id, query, limit)
            .map_err(|error| error.to_string())?;
        Ok(json!({
            "items": hits.into_iter().map(|hit| source_hit(
                &owner_id,
                hit.fragment.conversation_id,
                hit.fragment.start_node_id,
                hit.fragment.end_node_id,
                hit.text,
                hit.score,
            )).collect::<Vec<_>>(),
        }))
    }
}

fn source_hit(
    owner_id: &str,
    conversation_id: String,
    start_message_id: String,
    end_message_id: String,
    text: String,
    score: f64,
) -> Value {
    json!({
        "conversationId": conversation_id,
        "startMessageId": start_message_id,
        "endMessageId": end_message_id,
        "echoRef": {
            "ownerId": owner_id,
            "conversationId": conversation_id,
            "startMessageId": start_message_id,
            "endMessageId": end_message_id,
        },
        "text": text,
        "score": score,
    })
}

fn parse_memory_id(value: &str) -> Result<MemoryId, String> {
    if value.len() != 64 {
        return Err("memory_id must be 64 hexadecimal characters".into());
    }
    let mut bytes = [0_u8; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        let offset = index * 2;
        *byte = u8::from_str_radix(&value[offset..offset + 2], 16)
            .map_err(|_| "memory_id must be hexadecimal".to_string())?;
    }
    Ok(MemoryId(bytes))
}
