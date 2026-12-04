use serde::Deserialize;

#[derive(Debug, Deserialize)]
pub struct Envelope {
    pub id: Option<u64>,
    #[serde(flatten)]
    pub command: Command,
}

#[derive(Debug, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case")]
pub enum Command {
    Ping,
    AgentChat {
        model: String,
        messages: serde_json::Value,
        tools: serde_json::Value,
        max_completion_tokens: Option<u32>,
        reasoning_effort: Option<String>,
    },
    Init {
        config_path: String,
        rel_path: String,
        phy_path: String,
    },
    OpenSession {
        session_id: String,
        resume_from: Option<String>,
    },
    AppendMessage {
        session_id: String,
        message_id: Option<String>,
        role: String,
        content: String,
        timestamp_ns: Option<i64>,
    },
    PutEcho {
        conversation_id: String,
        message_id: String,
        sequence: u64,
        kind: String,
        content: String,
        model_round: Option<u32>,
        correlation_id: Option<String>,
        name: Option<String>,
        timestamp_ns: Option<i64>,
    },
    FinalizeExplicit {
        session_id: String,
    },
    BackgroundStatus,
    MemorySearch {
        query: String,
        limit: Option<usize>,
        depth: Option<usize>,
    },
    MemoryProvenance {
        memory_id: String,
    },
    ArchiveSearch {
        query: String,
        limit: Option<usize>,
    },
    LiveTranscriptSearch {
        session_id: String,
        query: String,
        limit: Option<usize>,
    },
    EchoRead {
        owner_id: String,
        conversation_id: String,
        start_message_id: String,
        end_message_id: String,
    },
    EchoEvents {
        conversation_id: String,
        message_id: String,
    },
    Transcript {
        session_id: String,
    },
    ContextRequest {
        session_id: String,
    },
    CompactionPlan {
        session_id: String,
        context_limit: u64,
        resume_pending: bool,
        trigger_percent: Option<u8>,
    },
    CommitCompaction {
        session_id: String,
        through_message_id: String,
        summary: String,
        context_limit: u64,
    },
    CloseSession {
        session_id: String,
    },
    Shutdown,
}
