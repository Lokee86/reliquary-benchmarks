use anyhow::Result;
use reliquary_memory::{
    Cva, EmbeddingEndpoint, EmbeddingEndpointError, EmbeddingMode, FragmentId, ModelSwitchboard,
    OpenAiReadyEmbeddingEndpoint, ReliquaryConfig, RetrievalConfig, VectorNormalization,
};
use serde_json::{Value, json};
use std::collections::{HashMap, HashSet};
use std::path::Path;
use std::sync::Mutex;

struct CachedEndpoint {
    base: OpenAiReadyEmbeddingEndpoint,
    cache: Mutex<HashMap<String, Vec<f32>>>,
}

impl CachedEndpoint {
    fn new(base: OpenAiReadyEmbeddingEndpoint) -> Self {
        Self {
            base,
            cache: Mutex::new(HashMap::new()),
        }
    }

    fn key(mode: EmbeddingMode, input: &str) -> String {
        let prefix = if mode == EmbeddingMode::Query {
            "Q\0"
        } else {
            "D\0"
        };
        format!("{prefix}{input}")
    }
}

impl EmbeddingEndpoint for CachedEndpoint {
    fn dimensions(&self) -> u32 {
        self.base.dimensions()
    }

    fn normalization(&self) -> VectorNormalization {
        self.base.normalization()
    }

    fn embed(
        &self,
        mode: EmbeddingMode,
        inputs: &[String],
    ) -> Result<Vec<Vec<f32>>, EmbeddingEndpointError> {
        let keys: Vec<_> = inputs.iter().map(|input| Self::key(mode, input)).collect();
        if let Some(vectors) = {
            let cache = self
                .cache
                .lock()
                .map_err(|_| EmbeddingEndpointError::Failure("embedding cache poisoned".into()))?;
            keys.iter()
                .map(|key| cache.get(key).cloned())
                .collect::<Option<Vec<_>>>()
        } {
            return Ok(vectors);
        }

        let vectors = self.base.embed(mode, inputs)?;
        let mut cache = self
            .cache
            .lock()
            .map_err(|_| EmbeddingEndpointError::Failure("embedding cache poisoned".into()))?;
        for (key, vector) in keys.into_iter().zip(vectors.iter().cloned()) {
            cache.insert(key, vector);
        }
        Ok(vectors)
    }
}

pub struct Archive {
    cva: Cva,
    endpoint: CachedEndpoint,
    profile: reliquary_memory::CompatibilityProfileId,
    retrieval: RetrievalConfig,
    handles: HashMap<String, FragmentId>,
    pub returned_nodes: HashSet<String>,
    pub read_nodes: HashSet<String>,
}

impl Archive {
    pub fn open(config_path: &Path, cva_path: &Path) -> Result<Self> {
        let config = ReliquaryConfig::open(config_path)?;
        let retrieval = config.retrieval;
        let switchboard = ModelSwitchboard::new(config.models, config.credentials)?;
        let base =
            OpenAiReadyEmbeddingEndpoint::from_switchboard(&switchboard)?.with_batching(16, 16)?;
        let endpoint = CachedEndpoint::new(base);
        let mut cva = Cva::open(cva_path)?;
        let profile = cva.establish_compatibility_profile(&endpoint)?;
        let stale = cva
            .current_vector_generation(profile.id)
            .map(|g| g.source_archive_version != cva.archive_version())
            .unwrap_or(true);
        if stale {
            cva.build_archive_vector_generation(profile.id, &endpoint)?;
            cva.sync()?;
        }
        Ok(Self {
            cva,
            endpoint,
            profile: profile.id,
            retrieval,
            handles: HashMap::new(),
            returned_nodes: HashSet::new(),
            read_nodes: HashSet::new(),
        })
    }

    pub fn reset_trace(&mut self) {
        self.handles.clear();
        self.returned_nodes.clear();
        self.read_nodes.clear();
    }

    pub fn search(&mut self, query: &str) -> Result<Value> {
        let hits =
            self.cva
                .search_with_config(self.profile, &self.endpoint, query, self.retrieval)?;
        let mut results = Vec::with_capacity(hits.len());
        for hit in hits {
            let handle = format!("fragment-{}", hex32(&hit.fragment.id.0));
            self.handles.insert(handle.clone(), hit.fragment.id);
            let turns = self.cva.fragment_turns(hit.fragment.id)?;
            for turn in &turns {
                self.returned_nodes.insert(turn.node_id.clone());
            }
            let summary = turns
                .iter()
                .map(|t| format!("{}: {}", t.role, t.content))
                .collect::<Vec<_>>()
                .join("\n");
            results.push(json!({
                "fragment_handle": handle,
                "start_node_id": hit.fragment.start_node_id,
                "end_node_id": hit.fragment.end_node_id,
                "summary": truncate_owned(&summary, 900),
                "lexical_score": hit.lexical_score,
                "semantic_score": hit.semantic_score,
                "combined_score": hit.combined_score,
            }));
        }
        Ok(json!({
            "results": results,
            "source_required": true,
            "note": "Search summaries are navigational only; call memory_read for authoritative turns before relying on details."
        }))
    }

    pub fn read(&mut self, requested: &str) -> Result<Value> {
        let normalized = if self.handles.contains_key(requested) {
            requested.to_owned()
        } else if !requested.starts_with("fragment-") {
            format!("fragment-{requested}")
        } else {
            requested.to_owned()
        };
        let Some(id) = self.handles.get(&normalized).copied() else {
            return Ok(json!({
                "error": format!("unknown fragment handle {requested}"),
                "retryable": true,
                "hint": "Call memory_search again and copy fragment_handle exactly from its result."
            }));
        };
        let turns = self.cva.fragment_turns(id)?;
        for turn in &turns {
            self.read_nodes.insert(turn.node_id.clone());
        }
        Ok(json!({
            "fragment_handle": normalized,
            "turns": turns.into_iter().map(|turn| json!({
                "node_id": turn.node_id,
                "role": turn.role,
                "timestamp_ns": turn.timestamp_ns,
                "content": turn.content,
            })).collect::<Vec<_>>()
        }))
    }
}

fn hex32(bytes: &[u8; 32]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn truncate_owned(value: &str, max: usize) -> String {
    if value.len() <= max {
        return value.to_owned();
    }
    let mut end = max;
    while !value.is_char_boundary(end) {
        end -= 1;
    }
    format!("{} …", &value[..end])
}
