use reliquary_memory::{
    MemoryProvenance, MemoryRetrievalMode, MemorySearchLane, RuntimeBackgroundStatus,
};
use serde_json::{Value, json};

pub fn background_status(status: RuntimeBackgroundStatus) -> Value {
    json!({
        "quiescent": status.quiescent(),
        "insomnia": {
            "total": status.insomnia.total,
            "pending": status.insomnia.pending,
            "processing": status.insomnia.processing,
            "complete": status.insomnia.complete,
            "failed": status.insomnia.failed,
            "terminal": status.insomnia.terminal,
            "attempts": status.insomnia.attempts,
        },
        "reliquary": {
            "memories": status.reliquary_memories.memories,
            "vectorRows": status.reliquary_vectors.rows,
            "vectorPending": status.reliquary_vector_pending,
            "dreamPending": status.reliquary_dream_pending,
        },
        "phylactery": status.phylactery_memories.map(|memory| json!({
            "memories": memory.memories,
            "vectorRows": status.phylactery_vectors.map(|value| value.rows).unwrap_or_default(),
            "vectorPending": status.phylactery_vector_pending,
            "dreamPending": status.phylactery_dream_pending,
        })),
    })
}

pub fn memory_lane_error(owner_id: String, scope: &str, error: String) -> Value {
    json!({
        "ownerId": owner_id,
        "scope": scope,
        "items": [],
        "mode": Value::Null,
        "usedGlobalFallback": false,
        "memoryVectorsScored": 0,
        "globalMemoryVectors": 0,
        "error": error,
    })
}

pub fn memory_lane(lane: MemorySearchLane, limit: usize, scope: &str) -> Value {
    let mode = match lane.retrieval.mode_used {
        MemoryRetrievalMode::CommunityRouted => "community_routed",
        MemoryRetrievalMode::GlobalExact => "global_exact",
    };
    json!({
        "ownerId": lane.owner_id,
        "scope": scope,
        "items": lane.items.into_iter().take(limit).map(|item| json!({
            "memoryId": hex(&item.memory.id.0),
            "title": item.memory.title,
            "content": item.memory.content,
            "category": item.memory.category,
            "memoryType": item.memory.memory_type,
            "lifecycleState": item.memory.lifecycle_state,
            "sourceTimeNs": item.memory.source_time_ns.map(|value| value.to_string()),
            "seedScore": item.seed_score,
        })).collect::<Vec<_>>(),
        "mode": mode,
        "usedGlobalFallback": lane.retrieval.used_global_fallback,
        "memoryVectorsScored": lane.retrieval.memory_vectors_scored,
        "globalMemoryVectors": lane.retrieval.global_memory_vectors,
    })
}

pub fn provenance(owner_id: String, value: MemoryProvenance) -> Value {
    let has_evidence = value.has_evidence();
    let mut echo_refs = Vec::new();
    if let Some(episode) = value.source_episode.as_ref() {
        push_echo_ref(
            &mut echo_refs,
            &owner_id,
            &episode.conversation_id,
            &episode.start_node_id,
            &episode.end_node_id,
        );
    }
    if let (Some(conversation_id), Some(message_id)) = (
        value.memory.content_source_conversation_id.as_deref(),
        value.memory.content_source_node_id.as_deref(),
    ) {
        push_echo_ref(
            &mut echo_refs,
            &owner_id,
            conversation_id,
            message_id,
            message_id,
        );
    }
    if let (Some(conversation_id), Some(message_id)) = (
        value.memory.grounding_source_conversation_id.as_deref(),
        value.memory.grounding_source_node_id.as_deref(),
    ) {
        push_echo_ref(
            &mut echo_refs,
            &owner_id,
            conversation_id,
            message_id,
            message_id,
        );
    }
    json!({
        "ownerId": owner_id,
        "memoryId": hex(&value.memory.id.0),
        "title": value.memory.title,
        "content": value.memory.content,
        "sourceEpisode": value.source_episode.map(|episode| json!({
            "conversationId": episode.conversation_id,
            "startMessageId": episode.start_node_id,
            "endMessageId": episode.end_node_id,
            "origin": match episode.origin {
                reliquary_memory::EpisodeOrigin::Live => "live",
                reliquary_memory::EpisodeOrigin::Import => "import",
            },
            "boundary": match episode.boundary {
                reliquary_memory::EpisodeBoundary::Size => "size",
                reliquary_memory::EpisodeBoundary::Inactivity => "inactivity",
                reliquary_memory::EpisodeBoundary::CreateMemory => "create_memory",
                reliquary_memory::EpisodeBoundary::ImportEnd => "import_end",
                reliquary_memory::EpisodeBoundary::Explicit => "explicit",
            },
            "sourceThroughNs": episode.source_through_ns.to_string(),
            "finalizedAtNs": episode.finalized_at_ns.to_string(),
        })),
        "sourceTurn": value.source_turn.map(turn),
        "sourceEpisodeTurns": value.source_episode_turns.into_iter().map(turn).collect::<Vec<_>>(),
        "contentSourceTurn": value.content_source_turn.map(turn),
        "groundingSourceTurn": value.grounding_source_turn.map(turn),
        "hasEvidence": has_evidence,
        "echoRefs": echo_refs,
    })
}

fn push_echo_ref(
    refs: &mut Vec<Value>,
    owner_id: &str,
    conversation_id: &str,
    start_message_id: &str,
    end_message_id: &str,
) {
    let value = json!({
        "ownerId": owner_id,
        "conversationId": conversation_id,
        "startMessageId": start_message_id,
        "endMessageId": end_message_id,
    });
    if !refs.contains(&value) {
        refs.push(value);
    }
}

fn turn(value: reliquary_memory::ResolvedTurn) -> Value {
    json!({
        "messageId": value.node_id,
        "role": value.role,
        "timestampNs": value.timestamp_ns.to_string(),
        "content": value.content,
    })
}

pub fn hex(bytes: &[u8]) -> String {
    let mut value = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        use std::fmt::Write;
        let _ = write!(value, "{byte:02x}");
    }
    value
}
