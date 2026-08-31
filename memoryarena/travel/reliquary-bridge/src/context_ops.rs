use reliquary_memory::{EchoEventKind, ReliquaryRuntimeHost, ResolvedInteractionTurn};
use std::collections::HashMap;
use warlock_context::{
    CompactionCheckpoint, ContextEvidence, ContextRole, ContextTurn, ContextView, EvidenceKind,
};

pub fn context_view(
    host: &ReliquaryRuntimeHost,
    session_id: &str,
    leaf: &str,
) -> Result<ContextView, String> {
    let turns = host
        .conversation_transcript(session_id, leaf)
        .map_err(|error| error.to_string())?;
    turns
        .into_iter()
        .map(|turn| context_turn(host, session_id, turn))
        .collect::<Result<Vec<_>, _>>()
        .map(|turns| ContextView { turns })
}

pub fn checkpoint_for_view(
    host: &ReliquaryRuntimeHost,
    session_id: &str,
    view: &ContextView,
) -> Result<Option<CompactionCheckpoint>, String> {
    let positions = view
        .turns
        .iter()
        .enumerate()
        .map(|(index, turn)| (turn.message_id.as_str(), index))
        .collect::<HashMap<_, _>>();
    Ok(host
        .conversation_compactions(session_id)
        .map_err(|error| error.to_string())?
        .into_iter()
        .filter_map(|record| {
            positions
                .get(record.through_message_id.as_str())
                .map(|position| (*position, record))
        })
        .max_by_key(|(position, record)| (*position, record.generation))
        .map(|(_, record)| CompactionCheckpoint {
            through_message_id: record.through_message_id,
            summary: record.summary,
        }))
}

fn context_turn(
    host: &ReliquaryRuntimeHost,
    session_id: &str,
    turn: ResolvedInteractionTurn,
) -> Result<ContextTurn, String> {
    let role = match turn.role.as_str() {
        "user" => ContextRole::User,
        "assistant" => ContextRole::Assistant,
        other => return Err(format!("unsupported durable conversation role '{other}'")),
    };
    let content = if role == ContextRole::Assistant {
        let evidence = host
            .echo_events(session_id, &turn.message_id)
            .map_err(|error| error.to_string())?
            .into_iter()
            .map(|event| ContextEvidence {
                kind: evidence_kind(event.kind),
                model_round: event.model_round,
                correlation_id: event.correlation_id,
                name: event.name,
                content: event.content,
            })
            .collect::<Vec<_>>();
        warlock_context::render_assistant_content(&turn.content, &evidence)
    } else {
        turn.content
    };
    Ok(ContextTurn {
        message_id: turn.message_id,
        role,
        content,
    })
}

fn evidence_kind(kind: EchoEventKind) -> EvidenceKind {
    match kind {
        EchoEventKind::ReasoningSummary => EvidenceKind::ReasoningSummary,
        EchoEventKind::Commentary => EvidenceKind::Commentary,
        EchoEventKind::ReasoningTrace => EvidenceKind::ReasoningTrace,
        EchoEventKind::ToolCall => EvidenceKind::ToolCall,
        EchoEventKind::ToolResult => EvidenceKind::ToolResult,
        EchoEventKind::ActivityStarted
        | EchoEventKind::ActivityCompleted
        | EchoEventKind::ActivityFailed => EvidenceKind::Activity,
    }
}
